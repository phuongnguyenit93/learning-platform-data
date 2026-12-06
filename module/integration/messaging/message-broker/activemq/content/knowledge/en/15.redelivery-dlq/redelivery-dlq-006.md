# Classic Dead Letter Queue and Individual Dead Letter Strategy

> **Chapter:** Redelivery and DLQ  
> **Focus:** Apache ActiveMQ **Classic**: when messages enter the Dead Letter Queue, differences between `SharedDeadLetterStrategy` and `IndividualDeadLetterStrategy`, configuring `destinationPolicy`, observing, handling, and verifying. Differences with Artemis are briefly noted to avoid misapplying configurations.

## 1. Why Do We Need Per-Destination DLQs?

Suppose three queues in an ordering system share a Classic broker:

- `orders.payment`: payment processing; failures may involve financial data.
- `orders.shipment`: shipment processing; failures may involve warehouse codes or shipping addresses.
- `notifications.email`: sending emails; failures may involve notification templates.

If all three queues push unprocessable messages into a single shared `ActiveMQ.DLQ`, the operations team must manually separate error sources, priorities, and owners. **Individual Dead Letter Strategy** lets you create **a dedicated DLQ per destination**, for example:

```text
orders.payment        -> DLQ.orders.payment
orders.shipment       -> DLQ.orders.shipment
notifications.email   -> DLQ.notifications.email
```

Each team can then apply separate alerts, access permissions, retention periods, and investigation workflows. This is a **way to organize failed messages**, not a mechanism that makes messages automatically succeed once inside a DLQ.

### Two Decision Layers to Keep Separate

```mermaid
flowchart LR
    P["Producer"] --> Q[("Source queue\norders.payment")]
    Q --> C["Consumer\nrollback / recover"]
    C -->|"Redeliveries remaining"| Q
    C -->|"Retry limit exceeded\nPoison ACK"| B["Classic broker"]
    B -->|"DeadLetterStrategy"| D[("DLQ.orders.payment")]
    D --> O["Inspect, fix error,\ncontrolled redrive"]
```

**Layer 1 — When is a message no longer redelivered normally?** In the standard Classic JMS/OpenWire path, the **client's redelivery policy** determines retry attempts; when exceeded, the client sends a **Poison ACK** telling the broker the message cannot be processed under that policy.

**Layer 2 — Where does that message go?** The **broker's dead-letter strategy**, usually set via `destinationPolicy`, decides which DLQ receives the message, whether to use a queue or topic, and whether expired/non-persistent messages are handled.

If a message repeatedly fails yet the client retries infinitely, **you cannot just configure `individualDeadLetterStrategy` and wait for the message to appear in the DLQ**. Conversely, if the client sends a Poison ACK while the default strategy is shared, the message enters `ActiveMQ.DLQ` rather than automatically creating `DLQ.orders.payment`.

## 2. How Do Shared DLQ and Individual DLQ Differ?

| Aspect | SharedDeadLetterStrategy | IndividualDeadLetterStrategy |
| --- | --- | --- |
| **Default DLQ** | Usually one queue `ActiveMQ.DLQ` | DLQ derived from the **original destination name** |
| **Error isolation** | Messages from many sources mixed; requires tracing origin | Separates backlog by source queue/topic |
| **Configuration** | `<sharedDeadLetterStrategy .../>` or Classic default | `<individualDeadLetterStrategy queuePrefix="..." .../>` |
| **Observability** | One total backlog; needs filters/metadata to locate source | Metrics, alerts, and consumers per DLQ |
| **Security** | Shared DLQ permissions often broader than needed | Roles can be scoped by destination group |
| **Admin overhead** | Fewer queues | More queues; requires naming conventions and cleanup |
| **Per-consumer split** | No | **Per destination**, not a separate DLQ per consumer or subscription |

Classic defaults to a **shared DLQ `ActiveMQ.DLQ`**. To switch to individual DLQs, configure the policy for the **source destination**—not by changing producer URLs or calling `session.createQueue("DLQ...")` in business code.

### Prefix/Suffix Naming Rules

Example configuring `queuePrefix="DLQ."`:

```text
Source queue              DLQ (queue)
orders.payment            DLQ.orders.payment
orders.shipment           DLQ.orders.shipment
notifications.email       DLQ.notifications.email
```

Names are formed by the strategy configuration; the DLQ does not necessarily exist when the broker boots: the target queue may only appear when the broker actually needs to move a message there, depending on destination creation settings.

Choose a clear prefix such as `DLQ.`. Do not name DLQs for the same source using values that change per application version, pod, or request; doing so leaves orphaned queues behind across upgrades.

## 3. Configuring `IndividualDeadLetterStrategy` for Classic Queues

In the **ActiveMQ Classic** broker config file (usually `activemq.xml`), add a policy for the source queues whose DLQs should be separated:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="orders.>">
                <deadLetterStrategy>
                    <individualDeadLetterStrategy
                        queuePrefix="DLQ."
                        useQueueForQueueMessages="true"
                        processExpired="false"
                        processNonPersistent="false"/>
                </deadLetterStrategy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

This is an **excerpt** inside Classic's `<broker>` configuration; merge it into the existing XML location of your broker instance rather than creating a second `<destinationPolicy>` just to copy the sample.

Exact explanation:

- `<policyEntry queue="orders.>">`: applies the policy to **queues** matching the `orders.` subtree per Classic wildcard syntax. For example, `orders.payment` and `orders.shipment` match; `notifications.email` **does not match**.
- `<individualDeadLetterStrategy>`: builds a separate DLQ name from the source destination.
- `queuePrefix="DLQ."`: prepends `DLQ.` to the source queue name, e.g., `orders.payment → DLQ.orders.payment`.
- `useQueueForQueueMessages="true"`: keeps the DLQ for queue messages as a **queue**, enabling competing consumers/`QueueBrowser` operations.
- `processExpired="false"`: **TTL-expired** messages are not moved to the DLQ under this policy; useful when avoiding DLQ bloat from stale messages.
- `processNonPersistent="false"`: omits `NON_PERSISTENT` messages from the DLQ under this policy. Set to `true` to capture non-persistent messages **only after evaluating resource cost**.

**Verification example:** send a persistent message to `orders.payment`; consumer rolls back until exceeding the redelivery limit; the broker applies `orders.>` and moves the message to `DLQ.orders.payment`. For `notifications.email`, the policy above **does not apply**, so it follows another matching policy or the default shared DLQ.

### 3.1. When You Want to Separate All Queues

You can use a broad wildcard:

```xml
<policyEntry queue=">">
    <deadLetterStrategy>
        <individualDeadLetterStrategy
            queuePrefix="DLQ."
            useQueueForQueueMessages="true"/>
    </deadLetterStrategy>
</policyEntry>
```

However, `queue=">"` can also match **the DLQ queues themselves**. If expiration or ad-hoc reprocessing is applied to poison messages, DLQs can form loops or generate hard-to-manage duplicates. Prefer **explicitly scoped policies**, separate management policies for DLQs, and test behavior when DLQ messages expire or roll back.

**Design rule:** queues prefixed with `DLQ.` are error-handling resources, not ordinary work queues. Do not allow business consumers to auto-subscribe to them via `>` wildcards without dedicated handling.

### 3.2. Configuring Topics: Use a Topic Policy

Topics require their own policy; do not use `queue="orders.>"` for a JMS topic. Example:

```xml
<policyEntry topic="events.>">
    <deadLetterStrategy>
        <individualDeadLetterStrategy
            topicPrefix="DLQ.Topic."
            useQueueForTopicMessages="true"
            processExpired="false"/>
    </deadLetterStrategy>
</policyEntry>
```

Here, messages dropped from a **topic subscription's** redelivery path can move to a **queue-backed DLQ** whose name starts with `DLQ.Topic.` followed by the original topic name. That name is not automatically a separate DLQ **per subscriber**; "individual" in the strategy means **per destination**. If multiple durable subscriptions on the same topic require strict per-subscriber error isolation, design and verify the specific topology and policy rather than assuming it from the prefix.

**Classic Virtual Topic trap:** Virtual Topic consumers typically read from **queues** named like `Consumer.A.VirtualTopic.Orders`. Although events are published to a topic, messages sitting in the consumer queue belong to a **queue destination**; a `queue=...` policy governs that queue's DLQ. Do not configure `topic=...` expecting it to cover Virtual Topic consumer queues.

## 4. What Sends a Message into Classic's DLQ?

Typical sequence when a consumer uses a **transacted session**:

1. Broker delivers `M` to the consumer.
2. Processing fails; consumer calls `session.rollback()`.
3. ActiveMQ client applies the connection's **RedeliveryPolicy**: delay and redelivery limit.
4. Once `maximumRedeliveries` is exceeded, the client sends a **Poison ACK**.
5. Broker handles the Poison ACK according to the source destination's **DeadLetterStrategy**.
6. Eligible messages move to the DLQ; normal consumers no longer keep receiving that message from the source queue.

```mermaid
sequenceDiagram
    participant C as Consumer (Classic JMS client)
    participant B as Classic broker
    participant Q as orders.payment
    participant D as DLQ.orders.payment
    B->>C: Delivery #1
    C->>B: rollback
    B->>C: Redelivery #1
    C->>B: rollback
    B->>C: Redelivery #2
    C->>B: rollback
    C->>B: Poison ACK (exceeded max redeliveries)
    B->>D: Move message per individual DLQ strategy
```

The diagram shows logical interaction: exact client prefetching, ACKs, and rollback mechanics depend on transport and version.

### Understanding `maximumRedeliveries` Accurately

For example, with `maximumRedeliveries=2`:

- **Initial delivery**: first processing attempt.
- **Redelivery #1**: second processing attempt.
- **Redelivery #2**: third processing attempt.
- When the third attempt also rolls back and allowed redeliveries are exhausted, the client reports poison so the broker handles DLQ routing.

Thus `maximumRedeliveries=2` does not mean receiving the message only twice total. It means at most **two redeliveries** in addition to the initial delivery, assuming standard processing and provider policy apply as expected.

**Policy scope:** In Classic OpenWire client configs, `maximumRedeliveries`, `initialRedeliveryDelay`, `redeliveryDelay`, and exponential backoff are usually set on the **connection factory's RedeliveryPolicy**. `deadLetterStrategy` is a **broker policy**. Some deployments add a **broker redelivery plugin** and other management features, but never assume changing broker DLQ config automatically alters client retry limits.

### Other Scenarios to Separate

| Scenario | Can it enter the DLQ? | What to check |
| --- | --- | --- |
| Consumer repeatedly rolls back past client redelivery limit | **Yes**, via Poison ACK and strategy | RedeliveryPolicy, Poison ACK, policy on exact destination |
| Consumer crashes mid-processing | Unacknowledged message may be redelivered; **not necessarily in DLQ immediately** | Broker detecting dead connection and another consumer receiving |
| Message TTL expires | Depends on `processExpired`; may be **discarded** instead of DLQ | TTL value and dead-letter strategy |
| `NON_PERSISTENT` poison message | Depends on `processNonPersistent` | Classic default typically skips non-persistent messages |
| Message never routed to source queue | Cannot rely on strategy of a queue that never received it | Destination, producer, routing policy, and permissions |
| Message rolled back by a DLQ consumer | Can complicate DLQ handling or cause loops under uncontrolled policy | DLQ's own policy, retry/TTL, and read mode |

**Never use `JMSXDeliveryCount` or `JMSRedelivered` alone to conclude "the message is in the DLQ."** They reflect delivery history from the consumer's view; actual status must be verified on the broker's DLQ destination.

## 5. Java Code: Creating a Poison Message and Observing the Individual DLQ

Example using **ActiveMQ Classic 5.x** with `javax.jms` and OpenWire. Prerequisites:

- Classic broker listening on `tcp://localhost:61616`.
- Broker has loaded the `queue="orders.>"` policy from Section 3 and is running.
- Test queue `orders.payment` has no competing consumers and no stale backlog.
- JMS user has send/receive permissions on the source queue and browse access on `DLQ.orders.payment`.
- Run in a test environment; **never** roll back real business data.

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.19.0</version>
</dependency>
```

File `ClassicIndividualDlqDemo.java`:

```java
import java.util.Enumeration;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

public final class ClassicIndividualDlqDemo {
    private static final String SOURCE = "orders.payment";
    private static final String DLQ = "DLQ.orders.payment";

    public static void main(String[] args) throws Exception {
        String url = System.getenv("ACTIVEMQ_URL");
        if (url == null || url.isBlank()) {
            url = "tcp://localhost:61616";
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        RedeliveryPolicy redelivery = factory.getRedeliveryPolicy();
        redelivery.setMaximumRedeliveries(2);
        redelivery.setInitialRedeliveryDelay(300L);
        redelivery.setRedeliveryDelay(300L);
        redelivery.setUseExponentialBackOff(false);

        Connection connection = factory.createConnection();
        try {
            sendPoisonTestMessage(connection);

            Session workerSession = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                MessageConsumer worker = workerSession.createConsumer(
                        workerSession.createQueue(SOURCE));
                try {
                    connection.start();
                    for (int attempt = 1; attempt <= 3; attempt++) {
                        Message m = worker.receive(5_000L);
                        if (m == null) {
                            throw new IllegalStateException(
                                    "Expected test message, attempt=" + attempt);
                        }

                        String businessId = m.getStringProperty("eventId");
                        System.out.println("Delivery attempt=" + attempt
                                + ", eventId=" + businessId
                                + ", JMSRedelivered=" + m.getJMSRedelivered());

                        // Intentionally skip processing; trigger retry policy.
                        workerSession.rollback();
                    }
                } finally {
                    worker.close();
                }
            } finally {
                workerSession.close();
            }

            // QueueBrowser only reads, never ACKs/deletes from DLQ.
            Session inspectSession = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue dlq = inspectSession.createQueue(DLQ);
                QueueBrowser browser = inspectSession.createBrowser(dlq);
                try {
                    Enumeration<?> entries = browser.getEnumeration();
                    int count = 0;
                    while (entries.hasMoreElements()) {
                        Message m = (Message) entries.nextElement();
                        count++;
                        System.out.println("DLQ eventId="
                                + m.getStringProperty("eventId")
                                + ", JMSMessageID=" + m.getJMSMessageID());
                    }
                    System.out.println("Browsable DLQ messages=" + count);
                } finally {
                    browser.close();
                }
            } finally {
                inspectSession.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void sendPoisonTestMessage(Connection connection)
            throws JMSException {
        Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue source = session.createQueue(SOURCE);
            MessageProducer producer = session.createProducer(source);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                TextMessage message =
                        session.createTextMessage("invalid-payment-event");
                message.setStringProperty(
                        "eventId", "evt-dlq-demo-001");
                producer.send(message);
                System.out.println("Test message sent");
            } finally {
                producer.close();
            }
        } finally {
            session.close();
        }
    }
}
```

**Expected result:** one message receives an initial delivery and two redeliveries, after which the broker routes it to `DLQ.orders.payment`. `QueueBrowser` sees property `eventId=evt-dlq-demo-001`. If the browser does not show it immediately, check logs, queue metrics, and Poison ACK timing instead of repeatedly sending duplicate messages.

**Points to verify when running live:**

1. `RedeliveryPolicy` is configured on the **Classic client**, not in `broker.xml`.
2. `rollback()` on a transacted session causes redelivery per policy.
3. Broker reads the policy for **`orders.payment`** and derives the DLQ name via `queuePrefix`.
4. `QueueBrowser` only browses messages without consuming/ACKing. Replacing it with `MessageConsumer.receive()` and commit will **remove** the message from the DLQ per standard JMS semantics.
5. This test uses one message and one consumer so attempt counts are deterministic; other messages, prefetch, multiple consumers, or differing policies can change observed output.

**Version/API warning:** Classic 5.x typically uses `javax.jms`, not `jakarta.jms`. This example targets ActiveMQ Classic—**do not run it with an Artemis client merely because both brokers listen on port 61616**.

## 6. Investigating a Message in the DLQ: Look Beyond Queue Name

The DLQ preserves **failure evidence** and supports recovery workflows. At minimum, record/inspect:

| Information | Purpose | Source |
| --- | --- | --- |
| **DLQ name** | Identify failing flow | Queue name per `queuePrefix` and destination policy |
| **Original destination** | Know where the message should return if redriven | Broker/provider metadata or ops log; inspect via Classic tools |
| **`JMSMessageID`** | Trace broker send | JMS header, not a fixed business ID |
| **`eventId` / `orderId`** | Prevent duplicate processing and link DB records | Application-defined property/body |
| **`JMSRedelivered` / delivery count** | Aid understanding delivery history, if available | JMS/provider metadata |
| **Exception/stack trace** | Diagnose payload, DB, or environment cause | Consumer/APM logs, correlation ID |
| **Created/sent/expired timestamps** | Assess whether the message is still valid for business | Headers, business timestamps |
| **Message body/`schemaVersion`** | Verify contract compatibility | Payload and properties |

**Do not assume** a provider-specific property always exists with the same name across every Classic version/protocol. In many setups, DLQ messages do not automatically embed full Java exceptions from the business handler; log by `eventId` or correlation ID at failure time.

Alert on **DLQ depth growth**, oldest message age, and Poison ACK rate rather than only total count in `ActiveMQ.DLQ`. Once individual DLQs are enabled, query each queue or use wildcard discovery in monitoring; watching only the shared DLQ misses errors.

### 6.1. When Expired Messages Enter the DLQ

With `processExpired=true`, expired messages can be moved to the DLQ instead of discarded. This helps when auditing expired messages, though short-TTL messages expiring en masse create noise.

If configuring a new expiration for **messages inside the DLQ**, prevent this loop: an expired message in the DLQ being moved to another DLQ or back into itself via wildcard policies. In Classic, `expiration` settings on a dead-letter strategy must target **an appropriate policy** rather than blindly applying `queue=">"` without verifying expired-message lifecycle.

**Practice:** deliberately choose one of two paths:
- Exclude expired messages from DLQ (`processExpired=false`) when TTL means "no longer needed after deadline."
- Route expired messages to DLQ for auditing (`processExpired=true`), paired with retention/cleanup policies and testing of DLQ expiration behavior.

## 7. Redriving from Individual DLQ to Source Queue: Only After Fixing the Cause

**Redrive** resends a message from a DLQ to a destination that can process it. This is a **risky business operation**, because a message that failed repeatedly can crash consumers again or create duplicates.

Safe workflow:

1. **Classify root cause:** parser bug, schema mismatch, missing data, downstream outage, or invalid payload.
2. **Fix cause and test:** otherwise, redrive simply creates a source queue → DLQ → source queue loop.
3. **Select a narrow scope:** filter by `eventId`, time window, or error type; never move the entire DLQ blindly.
4. **Preserve idempotency keys:** keep `eventId`/business key intact; resending may generate a new `JMSMessageID`.
5. **Rate-limit:** set batch sizes and watch queue depth, consumer latency, and redelivery counts.
6. **Verify business state:** after redrive, verify DB/side effects rather than just checking that the DLQ emptied.
7. **Audit:** log timestamp, operator, reason, source DLQ, target queue, and succeeded/failed counts.

### 7.1. Moving One `TextMessage` in a Local JMS Transaction

Example on the **same Classic broker**; assumes you verified the message is a valid event, fixed the bug, and hold permissions on both queues:

```java
// connection: javax.jms.Connection created from a Classic factory.
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

Queue sourceDlq = session.createQueue("DLQ.orders.payment");
Queue original = session.createQueue("orders.payment");

MessageConsumer dlqReader = session.createConsumer(sourceDlq);
MessageProducer replayProducer = session.createProducer(original);

connection.start();
try {
    Message incoming = dlqReader.receive(5_000L);
    if (incoming != null) {
        try {
            if (!(incoming instanceof TextMessage)) {
                throw new JMSException("Unsupported body type");
            }

            TextMessage copy = session.createTextMessage(
                    ((TextMessage) incoming).getText());

            // Deliberately copy allowed application fields.
            String eventId = incoming.getStringProperty("eventId");
            if (eventId == null) {
                throw new JMSException("Missing eventId");
            }
            copy.setStringProperty("eventId", eventId);

            // Send new message and ACK DLQ message together on commit.
            replayProducer.send(
                    original, copy, DeliveryMode.PERSISTENT, 4, 0L);
            session.commit();
        } catch (Exception failure) {
            session.rollback();
            throw failure;
        }
    }
} finally {
    replayProducer.close();
    dlqReader.close();
    session.close();
}
```

**Property:** because **receiving from DLQ + sending to source queue** share the same transacted session and single broker, `commit` is a local JMS transaction. If rollback succeeds, the old message stays in the DLQ and the new message is not finalized. However, if connection drops right during commit, **the outcome may be ambiguous**; the receiver must handle `eventId` idempotently.

**Do not blindly copy all JMS headers/properties from the DLQ message.** Some metadata reflects prior delivery state (destination, redelivery state, expiration, provider extensions). Create a new message, copy **allowlisted business fields**, and store audit/redrive IDs separately. This snippet only copies `eventId` and body and is not a universal redrive tool for every message type.

If the source queue and DLQ live on different brokers/sessions, or redrive must update a database simultaneously, the local transaction above **does not** provide cross-system atomicity. Use outbox/idempotency and an appropriate recovery workflow.

## 8. Distinguishing Classic Dead Letter Queues from Artemis

This lesson covers **ActiveMQ Classic**; do not paste `<individualDeadLetterStrategy>` XML into Artemis.

| Criterion | ActiveMQ Classic | ActiveMQ Artemis |
| --- | --- | --- |
| Where DLQ is defined | `<destinationPolicy>` / `<deadLetterStrategy>` | `<address-settings>` / `<dead-letter-address>` |
| Common trigger | Classic client sends **Poison ACK** after exceeding RedeliveryPolicy | Broker manages delivery attempts and dead-letters per `max-delivery-attempts`/redelivery settings |
| Default shared DLQ | Typically `ActiveMQ.DLQ` | Depends on address-settings config; do not assume Classic naming |
| Per-source DLQ separation | `IndividualDeadLetterStrategy` + prefix/suffix | Dead-letter address/queue structure; auto-create DLQ available depending on version/config |
| Config attributes | `queuePrefix`, `processExpired`, `processNonPersistent`, … | `dead-letter-address`, `max-delivery-attempts`, `redelivery-delay`, … |

Artemis has its own address/queue model and redelivery mechanics. Even though both brokers expose the Java JMS API, DLQ configuration files and client/broker responsibilities **are not directly interchangeable**.

## 9. Troubleshooting Checklist: Message Not Entering the Expected Individual DLQ

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Message goes to `ActiveMQ.DLQ` instead of `DLQ.orders.payment` | `policyEntry` doesn't match source queue, XML not reloaded, or another policy wins | Inspect active `destinationPolicy` and exact source queue name |
| Repeated rollbacks yet nothing in DLQ | Unlimited client redeliveries; Poison ACK not sent; message still redelivering | Check redelivery logs, `maximumRedeliveries` config, and client version |
| DLQ missing `NON_PERSISTENT` messages | `processNonPersistent=false` | Send a persistent test message and compare |
| Message TTL expired yet missing from DLQ | `processExpired=false` | Check policy and `JMSExpiration` |
| DLQ has many messages with unknown errors | Consumer errors not logged with `eventId` | Add correlation IDs to logs, metrics, and traces |
| Many `DLQ.*` queues go unmonitored | Individual DLQs created while monitoring watches only `ActiveMQ.DLQ` | Discover queues by prefix; alert on depth/age |
| Message loops right back to DLQ after redrive | Root cause unfixed, same poison payload, or max retries too low | Canary-redrive one message and inspect exception before bulk redrive |
| Messages in DLQ keep expiring/moving | Unsuitable expiration/redispatch policy applied to DLQ | Audit wildcard policies, retention, and expiry behavior |
| Consumer reads from DLQ and message disappears | Reader used `receive` and ACKed/committed | Use `QueueBrowser` for non-destructive inspection; restrict permissions |
| Topic poison messages miss expected DLQ | Used `queue` policy for a topic, or topic subscriber mapping differs | Check `policyEntry topic="..."`, `useQueueForTopicMessages`, and subscriptions |

## 10. Verification Labs with Classic

**Prerequisites:** test Classic broker, permission to edit `activemq.xml`, console/JMX/`QueueBrowser`, and `javax.jms` Java client. Never experiment on production DLQs.

### Lab A — Shared DLQ vs. Individual DLQ

1. Without an individual strategy on test queue `orders.payment`, set client `RedeliveryPolicy` `maximumRedeliveries=2`. Send a persistent poison message and roll back until poisoned. Observe `ActiveMQ.DLQ` while the broker uses the shared strategy.
2. Clean up the test message per test procedure, add the `queue="orders.>"` policy from Section 3, and restart/reload the broker via supported config reload.
3. Send a new message to `orders.payment` and fail it identically. Verify `DLQ.orders.payment`; `ActiveMQ.DLQ` no longer receives this message.
4. Send a poison message to `orders.shipment`; check the **separate** queue `DLQ.orders.shipment`. The two DLQs do not mix messages.
5. Send a message to `notifications.email`; without a matching policy, verify it uses the shared/default strategy rather than implicitly routing to `DLQ.notifications.email`.

### Lab B — Comparing Expired and Non-Persistent Messages

1. With `processExpired=false`, send a short-TTL persistent message with no consumer running. Wait for TTL expiration, trigger broker expiry processing, and verify it is **not dead-lettered** under this policy.
2. Change `processExpired=true` on the test broker and repeat with a new message ID. Observe the expired message entering the DLQ, noting the broker's expiry sweep timing.
3. With `processNonPersistent=false`, send a non-persistent poison message and verify it is excluded from the DLQ. Toggle to `true` and repeat to observe the difference.
4. Log/track metrics to distinguish expired, poison, and manually handled messages; do not treat every DLQ entry as a parse error.

### Lab C — Safe Redrive

1. Use `QueueBrowser` to inspect `DLQ.orders.payment` **without ACKing**; record `eventId`, `JMSMessageID`, origin, and timestamp.
2. Fix consumer logic or dependent data, then redrive **one** message using `Session.SESSION_TRANSACTED`.
3. Verify the new message appears in the source queue and the old one leaves the DLQ **after commit**.
4. Force a rollback before commit to confirm the DLQ message remains and the source message is uncommitted.
5. Reconcile database side effects by `eventId`; if the event partially ran earlier, verify idempotency.

### Self-Check Questions

1. **Who decides when a message is poison in standard Classic JMS flows?** — Client `RedeliveryPolicy`; upon exceeding the limit, the client sends a Poison ACK.
2. **Who decides the target DLQ?** — The broker's `DeadLetterStrategy` for the source destination.
3. **Where does Classic send poison messages by default?** — Shared queue `ActiveMQ.DLQ`.
4. **Does `IndividualDeadLetterStrategy` create a separate DLQ per consumer on a queue?** — No, it is per destination.
5. **What queue name does `queuePrefix="DLQ."` produce for `orders.payment`?** — `DLQ.orders.payment`.
6. **Does `maximumRedeliveries=2` mean two deliveries total?** — No; it allows one initial delivery plus two redeliveries.
7. **What does `processExpired=false` mean?** — Do not move expired messages to the DLQ under that strategy.
8. **Does a `NON_PERSISTENT` poison message always enter the DLQ?** — No; it depends on `processNonPersistent`.
9. **Does calling `QueueBrowser` delete DLQ messages?** — No; unlike `receive` followed by ACK/commit.
10. **Does redrive guarantee business effects occur only once?** — No; you need `eventId` and idempotent consumers.

## 11. Deployment Checklist

- [ ] Confirmed client uses **ActiveMQ Classic OpenWire**, not confused with Artemis configuration.
- [ ] Bounded redeliveries per business requirements and understood Poison ACK mechanics.
- [ ] `destinationPolicy` matches intended source queues/topics via deliberate wildcards.
- [ ] Decided between shared vs. individual DLQs based on operational grouping needs.
- [ ] Consistent `queuePrefix`, avoiding collisions with business queue names.
- [ ] Defined `processExpired` and `processNonPersistent` policies per SLA/audit requirements.
- [ ] Policy matching DLQs does not create unintended expiry/dead-letter loops.
- [ ] Monitoring discovers new DLQ queues and alerts on depth/age.
- [ ] Separate permissions for DLQ producers/consumers, investigators, and redrive tools.
- [ ] Selective, audited, idempotent redrive process; no infinite auto-replay.
- [ ] Tested persistent poison, non-persistent poison, expired messages, and topics/virtual topics if used.
- [ ] Correlated consumer logs, JMS message metadata, broker metrics, and business `eventId` before drawing conclusions.

## References

- [Apache ActiveMQ Classic — Message Redelivery and DLQ](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq): Shared/Individual DeadLetterStrategy, expired, and non-persistent handling.
- [Apache ActiveMQ Classic — Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): configuring `destinationPolicy` and policy entries.
- [Apache ActiveMQ Classic — Redelivery Policy](https://activemq.apache.org/components/classic/documentation/redelivery-policy): Classic client redelivery parameters.
- [Apache ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): contrasting Artemis dead-letter mechanics.
