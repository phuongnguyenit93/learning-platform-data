# Managing Durable Subscriptions, noLocal, and Unsubscribe Operations

> **Chapter:** Consumer  
> **Context:** Apache ActiveMQ Classic and Artemis, Java applications using JMS/Jakarta Messaging to consume events from topics. Focuses on **identity, lifecycle, `noLocal` configuration, shared/unshared durable subscriptions, and safe subscription removal**.

## 1. What Does a Durable Subscription Retain When the Consumer Is Not Running?

Suppose the `Billing` service must receive every `OrderPaid` event on the `orders.events` topic, even when the application temporarily stops to deploy a new version. With a **non-durable subscriber**, the ordinary subscription disappears when the consumer stops, and events published during downtime are not retained specifically for that vanished subscriber. With a **durable subscription**, the broker maintains a named subscription entity, retaining eligible messages while no consumer is active so the consumer can read them upon returning.

```mermaid
sequenceDiagram
    participant P as Order Service
    participant B as Artemis Broker
    participant C as Billing Consumer
    C->>B: createDurableConsumer(topic, "billing-sync")
    C->>B: close() consumer / disconnect
    P->>B: publish OrderPaid #1
    P->>B: publish OrderPaid #2
    Note over B: Subscription still exists, retains backlog
    C->>B: reconnect + same clientID, subscription name
    B-->>C: deliver #1, #2 (if not expired)
    C->>B: ACK / commit
```

In **Artemis**, a JMS topic maps to a **MULTICAST address**; each durable subscription is typically backed by a **durable queue bound to that address**. A message published to the topic can be routed into multiple distinct subscription queues; within **a single** subscription, messages are handled by the consumer(s) attached to that queue.

Durability is conditional:

- The subscription must **be created before the message is published**. Creating a subscription later does not replay topic history.
- Messages must match the subscription's **selector** and `noLocal` setting. Filtered-out messages are not stored in the subscription backlog.
- Messages can expire by TTL; `NON_PERSISTENT` messages or brokers lacking proper persistence are not guaranteed to survive broker crashes/restarts.
- Calling `close()` on a consumer or connection **does not delete** a durable subscription. Deleting this state requires `unsubscribe()` or an equivalent administrative action.

A durable subscription is a **broker** resource, not a Java variable living only inside the consumer JVM.

## 2. Durable Subscription Identity and Why It Must Stay Stable

For an **unshared durable subscription**, the standard JMS logical identity is:

```text
(clientID, subscriptionName)
        │           │
        │           └── Subscription name assigned by application
        └─────────────── JMS client identifier of the connection
```

Example:

```text
clientID          = billing-service-v1
subscriptionName  = order-paid-sync
topic             = orders.events
selector          = eventType = 'OrderPaid'
noLocal           = false
```

The topic name, selector, and `noLocal` form the subscription **definition**. They must stay consistent across reconnects to reopen the **same** backlog; do not generate a new name on every startup.

| Attribute | Role | Consequence if changed |
| --- | --- | --- |
| `clientID` | Part of unshared durable subscription identity | A client using a different ID creates a **different subscription**; old backlog is orphaned |
| `subscriptionName` | Subscription identifier scoped to clientID | Renaming creates a new subscription queue while the old resource remains |
| `topic` | Event source | Changing topic while no consumer is active can be treated as **deleting the old subscription and creating a new one** |
| `messageSelector` | Criteria for messages accumulated into the subscription | Changing selector can wipe the old backlog via subscription replacement |
| `noLocal` | Whether to receive messages published from the same connection/ID | Changing it can also cause the old subscription to be replaced |
| `durable / shared` | Consumption mode | Cannot use the same name/ID pair concurrently for both shared and unshared durable |

**Especially dangerous:** Per the Jakarta Messaging specification, if an unshared durable subscription already exists with **no active consumer**, and a subsequent `createDurableConsumer` call uses the same `clientID + name` with a **different topic, selector, or `noLocal`**, the behavior equates to **unsubscribing the old subscription and creating a new one**. Unprocessed backlog in the old subscription can be lost. Never treat a selector change as a harmless configuration tweak.

`clientID` must be set **before** the connection is used (e.g., before `createSession` and `start`), or pre-configured via the provider/JNDI per application contract. For unshared durable subscriptions, `clientID` is mandatory. Never run two active instances concurrently with the same `clientID` for an **unshared** subscription; each instance requires clear ownership design.

### One Active Consumer or Multiple Active Consumers?

| Subscription type | Concurrent consumers in same subscription | `clientID` | `noLocal` parameter on creation API? |
| --- | --- | --- | --- |
| Unshared durable | **At most one** active consumer | Required | **Yes**, overload accepting `boolean noLocal` |
| Shared durable (JMS 2.0+) | **Multiple** consumers can share one backlog | Optional; if set, must be used consistently | **No** matching `noLocal` parameter |
| Shared non-durable | Multiple consumers while subscription exists | Optional | No matching `noLocal` parameter |
| Non-durable topic consumer | Per individual consumer | Optional | Can use `createConsumer(topic, selector, noLocal)` |

With **shared durable**, the identity is `subscriptionName` plus `clientID` **if set**. Each message in the shared subscription backlog is delivered to **one of the consumers** of that subscription, not broadcast to all consumers. If multiple business groups each need every event, create **separate subscriptions** for each group.

## 3. `noLocal` Filters by Connection Origin, Not Hostname

Suppose an application both subscribes to and publishes on topic `orders.events`. To avoid receiving events it published itself, an **unshared topic consumer** can use `noLocal=true`:

```java
// Jakarta Messaging 3.x / JMS 2.0 classic Session API:
MessageConsumer subscriber = session.createDurableConsumer(
    topic,
    "order-paid-sync",
    "eventType = 'OrderPaid'",
    true // noLocal
);
```

Specification semantics: with `noLocal=true`, messages published to the topic using the **connection owning the consumer**, or another connection sharing the **same client identifier**, will **not be added** to that durable subscription. Messages published from another connection with a different client identifier (or none) can still be received if they match the selector.

```mermaid
flowchart TD
    A["Topic: orders.events"] --> S["Unshared durable subscription\nbilling-service-v1 / order-paid-sync\nnoLocal=true"]
    P1["Producer on same connection / same clientID"] -->|"Publish event"| A
    P2["Producer on different connection, different clientID"] -->|"Publish event"| A
    S --> C["Billing consumer"]
    P1 -. "This event is excluded from subscription" .-> S
    P2 -. "This event is eligible" .-> S
```

**Common misconceptions:**

- `noLocal` **does not** compare IPs, hostnames, container names, pod names, same machine, or same JVM. Two separate connections in the same process can still be treated as different origins.
- `noLocal` **is not** a JMS message property. It is a **subscription/consumer** attribute specified at creation.
- `noLocal` only applies to **topic consumption** via the corresponding APIs; do not try to skip queue messages in `Session.createConsumer(queue)`.
- `noLocal=true` **does not** replace idempotency or `eventId`: it does not filter duplicate business events re-emitted by another service.
- Do not try passing `noLocal` to `createSharedDurableConsumer`: that API overload **has no such parameter**. If you need shared workers and want to avoid self-published events, structure publish/subscribe paths or set explicit selectors/properties and test with your broker.

### Comparing `noLocal` and Selectors

| Mechanism | Filters based on | Purpose | Limitation |
| --- | --- | --- | --- |
| `noLocal=true` | Publishing connection / matching `clientID` | Ignore messages sent by this connection/ID itself | Does not filter by business logic or deployment |
| `messageSelector="origin = 'billing'"` | Typed JMS headers/properties | Filter by application tag | Producer is responsible for setting accurate metadata |
| Idempotency by `eventId` | Business processing state | Prevent duplicate side effects | Consumer must store and check state |

If multiple application instances share a connection pool, verify the actual **physical connection** and `clientID` assigned by the provider; do not infer `noLocal` from a single Java request or thread.

## 4. Lifecycle: `close`, Disconnection, Changing Definitions, and `unsubscribe`

| Event | Consumer | Durable subscription / backlog |
| --- | --- | --- |
| Create durable consumer first time | Becomes active | New subscription created; no history prior to creation |
| `consumer.close()` | Inactive | **Retains** subscription and eligible backlog |
| `connection.close()` | Inactive due to closed connection | **Retains** subscription and eligible backlog |
| Client crash | Broker detects dead connection via timeout/heartbeat | Subscription remains; new eligible messages keep accumulating |
| Reopen with **same identity + same config** | Active again | Resumes processing unACKed/uncommitted messages unless expired |
| Change topic/selector/noLocal while inactive | Creates consumer with new config | Can **delete and recreate** subscription: risk of losing backlog |
| `session.unsubscribe(name)` | No active consumer remains | **Deletes** subscription and unprocessed message state |
| Change `clientID` or name | Creates a different subscription | Old subscription **is not automatically cleaned up** |

Closing a consumer while messages remain unACKed or inside an active transaction can cause messages to be redelivered per provider semantics. `unsubscribe` is only valid when **no active consumer exists on the subscription** and **no unACKed or in-transaction messages remain associated with it**. The broker may throw `JMSException` if preconditions are unmet.

**Do not use `unsubscribe` as "pause subscription"**. It means **permanently deleting** the subscription at the moment of the call; events published afterward are no longer retained for that subscription. Recreating a subscription with the same name later creates a brand-new subscription.

### Intentional Deletion Procedure

1. Identify the exact `clientID`, `subscriptionName`, topic, and tenant/environment; confirm whether the subscription's backlog must be preserved.
2. Stop or drain the consumer and all instances using that subscription; complete ACK/commit or handle rollbacks cleanly.
3. Confirm zero active consumers; check remaining `messageCount`. If critical messages remain, process or export them first.
4. Open a connection with the **exact `clientID`**; create a session and call `unsubscribe(subscriptionName)`.
5. Verify the subscription queue disappeared in broker management; ensure new producers/consumers do not inadvertently recreate it.
6. Record an operations log: subscription identity, remaining message count before deletion, operator/deployment version, timestamp, and outcome.

In systems serving multiple independent groups, avoid calling `unsubscribe` automatically every time a consumer shuts down. Doing so destroys offline message retention—the entire reason for using durable subscriptions.

## 5. Artemis: Subscriptions Are Multicast Queues, Not Managed by Physical Name Directly

Minimal topic address configuration in `broker.xml` (fragment inside `<addresses>`):

```xml
<addresses>
    <address name="orders.events">
        <multicast/>
    </address>
</addresses>
```

When Java JMS creates a durable subscription on topic `orders.events`, Artemis creates or uses a **multicast queue** corresponding to the subscription identity. That queue persists when the consumer disconnects. Do not hardcode internal queue names generated by the protocol manager or delete them by guessing names; manage via `clientID + subscriptionName` in JMS or administrative tools displaying exact binding details.

Illustrative security configuration exposing only required roles on the topic address:

```xml
<security-settings>
    <security-setting match="orders.events">
        <permission type="send" roles="event-publisher"/>
        <permission type="consume" roles="billing-consumer"/>
        <permission type="createDurableQueue" roles="billing-consumer"/>
        <permission type="deleteDurableQueue" roles="billing-admin"/>
    </security-setting>
</security-settings>
```

This is a **security policy fragment**, not a complete broker configuration. An account calling `unsubscribe` needs permission to delete the corresponding durable queue. In simple labs, both create/delete permissions might be granted to a test account; in production, separate operational deletion roles from message-consuming roles. When configuring address patterns, roles, and auto-create settings, verify exact semantics for your broker version and organizational policy.

### Metrics to Monitor

- **Consumer count:** Is there an active consumer on the subscription?
- **Message count/backlog:** How many messages are waiting for the subscriber to return?
- **Messages added / acknowledged:** Accumulation rate vs. processing rate.
- **Message expiration:** Messages lost to TTL despite subscription durability.
- **Queue existence:** Durable queue stays alive after consumer disconnect, disappearing only after unsubscribe/delete.
- **Storage/disk/paging:** Abandoned durable subscriptions can accumulate vast message volumes, especially if publishers emit steadily while a consumer stays down long-term.

A topic with `N` independent durable subscriptions may retain **N message entries** per matching event (depending on implementation/storage). Therefore, never generate fresh subscription names on every deploy (e.g., appending a random UUID): the broker will accumulate "orphaned" queues.

## 6. Hands-On Java JMS: Register, Close, Catch Up, and Delete

This example uses the **Artemis Jakarta client** on Java 17+, with a broker listening at `tcp://localhost:61616` and an appropriately authorized account. Four commands—`register`, `publish`, `receive`, `unsubscribe`—demonstrate the lifecycle across **multiple JVM runs**.

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.50.0</version>
</dependency>
```

Pick the client version from your project BOM/broker. If using Classic 5.x, select a compatible `javax.jms` client and change imports to `javax.jms.*`; `createDurableSubscriber` with `noLocal` also exists in JMS 1.1. The example below uses Jakarta Messaging 3.x.

File `DurableLifecycleDemo.java`:

```java
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class DurableLifecycleDemo {
    private static final String TOPIC = "orders.events";
    private static final String CLIENT_ID = "billing-service-v1";
    private static final String SUB_NAME = "order-paid-sync";
    private static final String SELECTOR = "eventType = 'OrderPaid'";
    private static final boolean NO_LOCAL = true;

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: DurableLifecycleDemo "
                    + "register|publish|receive|unsubscribe");
        }

        try (ActiveMQConnectionFactory factory =
                     new ActiveMQConnectionFactory(required("ARTEMIS_URL"))) {
            switch (args[0]) {
                case "register" -> register(factory);
                case "publish" -> publish(factory);
                case "receive" -> receive(factory);
                case "unsubscribe" -> unsubscribe(factory);
                default -> throw new IllegalArgumentException(
                        "Unknown command: " + args[0]);
            }
        }
    }

    // Create subscription then close consumer. Broker retains subscription.
    private static void register(ActiveMQConnectionFactory factory)
            throws JMSException {
        Connection conn = connectionWithClientId(factory);
        try {
            Session session = conn.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            Topic topic = session.createTopic(TOPIC);

            MessageConsumer consumer = session.createDurableConsumer(
                    topic, SUB_NAME, SELECTOR, NO_LOCAL);
            consumer.close();
            session.close();
            System.out.println("Registered durable subscription");
        } finally {
            conn.close();
        }
    }

    // Publish from a DIFFERENT clientID connection so noLocal does not drop it.
    private static void publish(ActiveMQConnectionFactory factory)
            throws JMSException {
        Connection conn = factory.createConnection(
                required("ARTEMIS_USER"), required("ARTEMIS_PASSWORD"));
        try {
            Session session = conn.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            Topic topic = session.createTopic(TOPIC);

            MessageProducer producer = session.createProducer(topic);
            TextMessage event = session.createTextMessage("OrderPaid O-1001");
            event.setStringProperty("eventType", "OrderPaid");
            event.setStringProperty("eventId", "evt-orderpaid-1001");

            producer.send(event, DeliveryMode.PERSISTENT, 4, 0L);
            producer.close();
            session.close();
            System.out.println("Published from independent connection");
        } finally {
            conn.close();
        }
    }

    // Reopen exact identity pair, receive message published while offline.
    private static void receive(ActiveMQConnectionFactory factory)
            throws JMSException {
        Connection conn = connectionWithClientId(factory);
        try {
            Session session = conn.createSession(
                    true, Session.SESSION_TRANSACTED);
            Topic topic = session.createTopic(TOPIC);
            MessageConsumer consumer = session.createDurableConsumer(
                    topic, SUB_NAME, SELECTOR, NO_LOCAL);

            conn.start();
            Message message = consumer.receive(5_000L);
            if (message == null) {
                System.out.println("No matching message within 5 seconds");
            } else {
                try {
                    if (!(message instanceof TextMessage)) {
                        throw new JMSException("Expected TextMessage");
                    }
                    String body = ((TextMessage) message).getText();
                    System.out.println("Received: " + body);
                    session.commit(); // Mark JMS processing successful.
                } catch (JMSException | RuntimeException e) {
                    session.rollback();
                    throw e;
                }
            }

            consumer.close();
            session.close();
        } finally {
            conn.close();
        }
    }

    // Run SEPARATELY when no active consumer exists and backlog deletion is decided.
    private static void unsubscribe(ActiveMQConnectionFactory factory)
            throws JMSException {
        Connection conn = connectionWithClientId(factory);
        try {
            Session session = conn.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            session.unsubscribe(SUB_NAME);
            session.close();
            System.out.println("Subscription removed: " + SUB_NAME);
        } finally {
            conn.close();
        }
    }

    private static Connection connectionWithClientId(
            ActiveMQConnectionFactory factory) throws JMSException {
        Connection conn = factory.createConnection(
                required("ARTEMIS_USER"), required("ARTEMIS_PASSWORD"));
        try {
            // Must be set before using the connection.
            conn.setClientID(CLIENT_ID);
            return conn;
        } catch (JMSException failure) {
            conn.close();
            throw failure;
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + name);
        }
        return value;
    }
}
```

Example environment variables:

```text
ARTEMIS_URL=tcp://localhost:61616
ARTEMIS_USER=lab_user
ARTEMIS_PASSWORD=<configured secret for test broker>
```

**Verification sequence** (each line is an independent Java execution):

```text
java DurableLifecycleDemo register
java DurableLifecycleDemo publish
java DurableLifecycleDemo receive
java DurableLifecycleDemo unsubscribe
```

Expectations:

- After `register`: consumer and connection closed, yet the subscription queue still exists.
- After `publish`: the `OrderPaid` message from another connection matching the selector is retained for the offline subscription.
- After `receive`: the same `CLIENT_ID` and `SUB_NAME` reopen the backlog; `session.commit()` finalizes the receipt transactionally.
- After `unsubscribe`: the subscription is deleted. No active consumer exists at this point; if unACKed messages remain, evaluate before executing in real environments.

**Sample limitation:** `eventId` is fixed here for easy identification; running `publish` multiple times produces **separate messages**, with no automatic deduplication. The broker must have persistence and proper permissions for offline/recovery behavior to match. On Spring-managed classpaths, never generate a new `clientID` per HTTP request or per bean instantiation.

### 6.1. Verifying `noLocal` Within the Same Connection

To verify `noLocal=true`, use a **different lab subscription** with a different `clientID` so you do not affect the `order-paid-sync` backlog:

```java
// Inside a connection with clientID="billing-selftest":
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
Topic topic = session.createTopic("orders.events");
MessageConsumer selfConsumer = session.createDurableConsumer(
        topic, "selftest-no-local", "eventType = 'OrderPaid'", true);

MessageProducer sameConnectionProducer =
        session.createProducer(topic);
TextMessage own = session.createTextMessage("from same connection");
own.setStringProperty("eventType", "OrderPaid");
sameConnectionProducer.send(own, DeliveryMode.PERSISTENT, 4, 0L);

connection.start();
Message received = selfConsumer.receive(1_000L);
// With a fresh subscription, no other backlog, and noLocal=true:
// expected received == null because publish came from the same connection.

selfConsumer.close();
sameConnectionProducer.close();
session.unsubscribe("selftest-no-local"); // Clean up test subscription.
session.close();
```

This snippet assumes `connection` was created and had `clientID` set **before** creating the session. If a producer on **another connection** sends the same message type to the topic, the consumer can receive it. When testing, use a brand-new subscription with no concurrent external publishers, otherwise `receive()` results may be polluted.

### 6.2. Shared Durable Consumers for Horizontal Scaling

If multiple instances must process **one backlog** without being restricted to a single active consumer, use a **shared durable subscription** from JMS 2.0+:

```java
// Jakarta JMS, using the same subscription name and clientID (if set).
Topic topic = session.createTopic("orders.events");
MessageConsumer shared = session.createSharedDurableConsumer(
        topic, "billing-shared", "eventType = 'OrderPaid'");
```

Multiple shared consumers can be created for the same subscription (across valid sessions/connections). **Each message in the subscription is delivered to only one consumer**, unlike two differently named subscriptions where each retains its own copy of topic messages.

The shared durable API **does not have** a `noLocal` parameter; do not attempt to pass `true` like the `createDurableConsumer` overload. If a shared durable subscription is created **without a `clientID`**, reuse relies on the subscription name identity and provider policy; if a `clientID` is set, accessing connections must share that `clientID` per the JMS contract. Verify how your framework/pool creates physical connections and check broker version limits before scaling.

## 7. Changing Selector, noLocal, or Topic Without Losing Backlog

Suppose currently:

```text
clientID = billing-service-v1
name     = order-paid-sync
topic    = orders.events
selector = eventType = 'OrderPaid'
noLocal  = true
backlog  = 12,000 messages
```

A new deployment changes the selector to:

```sql
eventType IN ('OrderPaid', 'OrderRefunded')
```

If the code merely calls `createDurableConsumer` with the **same `clientID`/name** and the new selector while the old consumer is stopped, JMS allows treating this as **deleting the old subscription and creating a new one**. **Those 12,000 old messages can be lost**.

Safer migration workflow:

1. **Inventory before deployment:** record topic, `clientID`, name, selector, `noLocal`, consumer count, and backlog. Document the current definition.
2. **Drain the old subscription** or plan to retain/migrate its data; never silently swap a selector on a subscription holding critical backlog.
3. **Create a versioned subscription** (e.g., `billing-service-v2 / order-paid-sync-v2`) with the new selector **before** switching producers, if you want it to start accumulating events from that point onward.
4. **Let the new consumer process** and verify idempotency if both old and new subscriptions overlap and receive the same events for a window.
5. **Unsubscribe the old subscription only after** confirming no needed data remains, zero active consumers exist, transactions are settled, and the cutover window is closed.

For `noLocal`, flipping from `false` to `true` is also a subscription definition change. Follow the same process; if publishers and subscribers share a connection or client identifier, messages entering the backlog will change drastically.

For systems intolerant of data loss, cross-subscription migrations must account for **events published in the gap between creation steps**, requiring source/outbox replay if gaps occur along with tracking actual ACK status. A new durable subscription **never reads back** messages published **before it was created**.

## 8. Common Operational Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `InvalidClientIDException` or cannot open connection | Two connections invalidly sharing the same `clientID` per provider config | Check fixed `clientID` and active instance count; use shared durable to scale |
| `JMSException` creating durable consumer a second time | Unshared subscription already has an active consumer with the same identity | Close old consumer or switch design to shared durable |
| Consumer restarts but sees no backlog | Different `clientID`/name, changed selector/`noLocal`, expired messages, or subscription didn't exist at publish time | Reconcile subscription identity and broker queue state |
| Durable queues grow endlessly after deployments | Generating new `clientID`/name from Pod UUID; old subscriptions left behind | Use stable identity; schedule cleanup for obsolete subscriptions |
| `unsubscribe` rejected | Consumer still active, unACKed messages / open transactions, or missing permission | Drain/close and check `deleteDurableQueue` ACL |
| Consumer receives events published by its own service | `noLocal=false` or producer uses a different connection/`clientID` | Inspect physical connection/`clientID`; use a filter property if needed |
| Consumer misses self-published messages | `noLocal=true` excludes same connection/ID | Verify subscription definition; avoid changing `noLocal` casually |
| Shared durable fails when created with unshared name | Same name/`clientID` pair used for two incompatible subscription types | Use a distinct name and intentional migration |
| Broker restart loses offline messages | Non-persistent messages, misconfigured persistence/storage, or TTL expired | Check delivery mode, journal/disk, and expiry policy |
| Changing selector wiped the backlog | JMS recreated subscription while inactive | Version the subscription or drain before changing |

## 9. Hands-On Verification Checklist on Artemis

**Setup:** test Artemis broker, multicast topic address `orders.events`, and a user with permissions to create/read/delete durable queues. Record queue message count and consumer count via Artemis console/JMX before/after each step.

1. **Create then close:** run `register` and verify the subscription still exists even after the client JVM exits.
2. **Publish while offline:** run `publish` after `register` finishes. Verify the message count rises in the subscription queue.
3. **Reopen exact identity:** run `receive`. Confirm `OrderPaid` is received, committed, and backlog drops; closing the consumer still leaves the subscription intact.
4. **Controlled `clientID` change:** change `billing-service-v1` to `billing-service-v2` in a test run while keeping the name. Observe the broker creating a separate subscription; it cannot read v1's backlog.
5. **`noLocal`:** run the test in Section 6.1 on a fresh subscription. Send one event via the same connection and one from another connection; compare results.
6. **Duplicate subscriber rejection:** keep an unshared consumer active and try creating a second consumer with the same `clientID`/name; verify the provider rejects it instead of allowing concurrent access.
7. **Shared durable:** create two consumers sharing the same shared subscription and send multiple messages. Each event should be handled by only one consumer of **that subscription** (watch for redeliveries if unACKed).
8. **Changing selector with backlog:** on a **separate test** subscription, send messages while offline, then reopen with the same identity and a new selector. Observe the old subscription being replaced and backlog lost; never test this on queues holding critical data.
9. **Unsubscribe:** ensure consumers are closed and transactions finished; call `unsubscribe`, verify the subscription queue vanishes, and confirm subsequent messages are no longer retained for the deleted subscription.

### Self-Check Questions

1. **Does closing `MessageConsumer` delete a durable subscription?** — No.
2. **What identifies an unshared durable subscription?** — `clientID` and `subscriptionName`.
3. **Does `noLocal=true` block messages sent by another process on the same host?** — Not host-based; it is based on connection/`clientID` per spec.
4. **Can changing the selector of an inactive subscription lose its backlog?** — Yes; it can act like unsubscribe followed by recreate.
5. **Do all workers in a shared durable subscription receive the same message?** — No; workers split work within one subscription.
6. **Is `unsubscribe` a command to pause a consumer?** — No; it deletes the durable subscription along with its state.
7. **Does a new durable subscription automatically replay yesterday's published events?** — No; it only accumulates from creation onward.
8. **Is there a `noLocal` overload in `createSharedDurableConsumer`?** — No.

## 10. Operational Checklist

- [ ] Clearly define topic and subscription name, keeping identity **stable across restarts**.
- [ ] Choose **unshared** (one active consumer) or **shared durable** (multiple consumers sharing backlog).
- [ ] Never generate random `clientID`s for subscriptions meant to persist long-term.
- [ ] Document selector and `noLocal`; review any change that risks recreating the subscription.
- [ ] Distinguish `consumer.close()` (stop reading) from `unsubscribe()` (delete state).
- [ ] Drain consumers, settle transactions/ACKs, and inspect backlog before calling `unsubscribe`.
- [ ] Grant durable queue create/consume/delete permissions to appropriate roles; verify Artemis policies.
- [ ] Monitor subscription existence, message count, consumer count, expiration, and disk/paging.
- [ ] During subscription migrations, plan to avoid event loss and handle duplicate deliveries.
- [ ] Verify in practice with client restarts, offline publishing, `noLocal`, and `unsubscribe`.

## References

1. [Jakarta Messaging 3.1 Specification — Durable/Shared Durable Subscriptions](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html).
2. [Jakarta Messaging 3.1 — `Session` API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/session).
3. [Jakarta Messaging 3.1 — `JMSContext` API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmscontext).
4. [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html).
5. [Apache ActiveMQ Artemis — Security](https://artemis.apache.org/components/artemis/documentation/latest/security.html).
6. [Apache ActiveMQ Classic — Durable Subscriber Documentation](https://activemq.apache.org/components/classic/documentation/how-do-durable-queues-and-topics-work).
