# Address, queue, binding, and routing type in the Artemis model

> **Chapter:** Artemis Routing  
> **Scope:** Apache ActiveMQ Artemis, used in asynchronous Java/JMS systems with queues, topics, producers/consumers, and broker operations.

## 1. Goal: understand exactly which queue the broker sends a message to

Suppose an order system has two requirements:

- **Order processing command** `ProcessOrder` must be handled by **one worker group**; each command only needs to be delivered to one work queue.
- **Order event** `OrderCreated` must reach **both** the billing and analytics groups, even when one group temporarily has no consumer.

In Artemis, these two requirements are not decided solely by the JMS `Queue` or `Topic` name. They depend directly on the **address**, **queue binding**, and **routing type**.

```mermaid
flowchart LR
    C["Producer: ProcessOrder"] -->|"ANYCAST"| AC["Address<br/>orders.commands"]
    AC --> Q["Queue<br/>orders.commands"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    E["Producer: OrderCreated"] -->|"MULTICAST"| AE["Address<br/>orders.events"]
    AE --> B["Queue<br/>billing.events"]
    AE --> R["Queue<br/>analytics.events"]
    B --> CB["Billing consumer"]
    R --> CR["Analytics consumer"]
```

After this lesson, you should be able to answer: **Which queue will a message sent to address X be placed into, how many logical copies will be made, where will it be stored when a consumer is offline, and why might a queue not receive a message?**

## 2. Four components and responsibility boundaries

| Component | Responsibility | Key point to remember |
|---|---|---|
| **Address** | Logical destination to which a producer sends messages; the broker looks up bindings matching the address | An address does not mean a single physical queue |
| **Queue** | Resource storing messages/references for consumers to pull and ACK | A queue retains backlog even when there is temporarily no consumer, provided the queue still exists and policy allows |
| **Binding** | Relationship linking a queue to an address; the broker uses bindings to determine routable destinations | One address can bind multiple queues; it is not a consumer |
| **Routing type** | Determines how messages travel from an address to matching queues | Primarily `ANYCAST` or `MULTICAST` |

### 2.1. Address: where the producer sends

Producers typically **send to an address**. The broker does not necessarily hand the message directly to a connected consumer.

```text
Producer --send("orders.events")--> Address "orders.events"
                                      |
                                      +--> queue billing.events
                                      +--> queue analytics.events
```

An address name can match a queue name, for example `orders.commands` in both places, but this is only a **convenient naming convention**, not a mandatory rule.

An address can exist before any consumer exists, can have multiple queues, or can even have no queues yet. The fact that an **address exists** does not prove messages will be retained: a matching queue binding is required, along with checking auto-create resource settings, unrouted message handling, expiry, dead-letter, and related policies.

### 2.2. Queue: where messages wait for processing

Each queue belongs to one address and has a corresponding **routing type**. After a message is routed into a queue, the queue manages dispatching to consumers, unacknowledged state, rollback/redelivery, and backlog according to applicable policies.

Example:

```text
Address: orders.events
    +-- queue: billing.events    (MULTICAST, 4 messages pending)
    +-- queue: analytics.events  (MULTICAST, 17 messages pending)
```

Billing ACKing 13 events does not cause Analytics to automatically ACK those 13 events. The two queues have independent delivery states.

**Queue and consumer are different:** A queue can hold many messages with no consumers; conversely, many consumers can read from **one queue** to share load. The number of consumers does not by itself determine how many copies are routed from the address.

### 2.3. Binding: linking an address to a queue

A **queue binding** puts a queue into the routing destination set of an address. It does not mean "currently connected to a consumer" and does not by itself mean the queue will receive every message.

Configuration example:

```xml
<address name="orders.events">
  <multicast>
    <queue name="billing.events"/>
    <queue name="analytics.events"/>
  </multicast>
</address>
```

Corresponding diagram:

```mermaid
flowchart TB
    A["Address: orders.events"]
    A -->|"binding 1<br/>MULTICAST"| Q1["billing.events"]
    A -->|"binding 2<br/>MULTICAST"| Q2["analytics.events"]
```

When a MULTICAST message is sent to `orders.events`, the broker checks matching bindings; typically the message is added to **both queues**. These are **two logical copies of the distribution**, without asserting that the broker duplicates the entire payload into two separate files on disk.

A queue created from a JMS durable topic subscription is also a queue bound to a multicast address, even though the queue name may be auto-generated by the broker/client according to version rules.

### 2.4. Routing type: rule from address to queue

Artemis uses two common routing types:

- `ANYCAST`: a message is routed to **one matching queue** among the anycast queues bound to the address.
- `MULTICAST`: a message is routed to **each matching multicast queue** bound to the address.

"Matching" includes the routing type and other filters/configuration conditions. This rule occurs **before** the step where consumers compete to receive messages within a queue.

## 3. ANYCAST: one routing pass to one queue

### 3.1. One address, one anycast queue, multiple consumers

This is the common pattern for JMS Queues and worker tasks:

```mermaid
flowchart LR
    P["Producer"] --> A["Address<br/>orders.commands"]
    A -->|"ANYCAST"| Q["Queue<br/>orders.commands"]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]
    Q --> W3["Worker C"]
```

For each successful enqueue, the message resides in **one queue**; workers A/B/C compete to pull messages from that queue. One message is dispatched to one consumer per delivery attempt. If the consumer has not ACKed and fails, the message may be redelivered to another consumer.

**Consequence:** Scaling from one worker to three workers does **not** multiply each command into three copies. You increase the consumption capacity of **the same queue**.

Configuration example placed inside the `<addresses>` section of `etc/broker.xml`:

```xml
<addresses>
  <address name="orders.commands">
    <anycast>
      <queue name="orders.commands"/>
    </anycast>
  </address>
</addresses>
```

### 3.2. One address, two anycast queues: not fan-out

Suppose:

```xml
<address name="orders.jobs">
  <anycast>
    <queue name="orders.jobs.blue"/>
    <queue name="orders.jobs.green"/>
  </anycast>
</address>
```

Two bindings with the same ANYCAST type do **not** mean each message is copied to both Blue and Green.

```text
Producer sends M1, M2, M3, M4 to orders.jobs with ANYCAST
   |
   +--> orders.jobs.blue   receives a subset of messages
   |
   +--> orders.jobs.green  receives the remaining messages
```

Artemis selects **one matching anycast queue per message** according to the broker's routing mechanism. It does not guarantee each queue receives an equal count under all loads, especially when there are filters, multiple producers, clustering, or queues in different states. If two departments both need to see every event, use MULTICAST with two appropriate queues.

**Pragmatic architectural choice:** To share the load of one job type across multiple instances, **one queue + multiple consumers** is usually easier to monitor and control than creating multiple anycast queues yourself.

### 3.3. ANYCAST does not guarantee business-level exactly-once

A message is usually delivered to one consumer **in a single attempt**, but if a consumer finishes processing and the ACK/commit is lost, the broker may redeliver it. Handlers need idempotency by `eventId` or business key. Routing type does not replace acknowledgment/transactions.

## 4. MULTICAST: each matching queue receives one logical copy

Suppose billing and analytics both need the same event:

```xml
<address name="orders.events">
  <multicast>
    <queue name="billing.events"/>
    <queue name="analytics.events"/>
  </multicast>
</address>
```

When a message `E42` is sent to this address with MULTICAST:

| Destination | Result |
|---|---|
| Queue `billing.events` | Has one logical reference/copy of `E42` |
| Queue `analytics.events` | Has one logical reference/copy of `E42` |
| Billing consumer ACKs | `E42` is acknowledged **on billing.events** |
| Analytics consumer not running yet | `E42` can still wait **on analytics.events** |

MULTICAST is a fan-out mechanism **by queue binding**, not by default by the number of connected processes. If `analytics.events` has five consumers reading from that queue, the five consumers do not automatically receive five copies. They share load on **the queue's single copy**.

### 4.1. When a queue has no consumer

If `analytics.events` already exists, is bound with routing type MULTICAST, and the message is not filtered out or dropped by expiry/policy, the broker can still hold the event waiting for Analytics. An offline consumer **is not a condition that causes routing to be skipped**.

Conversely, if **no multicast queue** is bound at publish time, the broker has no destination queue to retain a backlog of that event under normal routing. Creating a new subscription **after publishing** does not automatically recover past events.

This is one reason durable topic subscriptions must be created **before** you need to guarantee message retention while consumers are offline.

### 4.2. Queue-binding filters enable conditional fan-out

Suppose Analytics only receives events for tenant A:

```xml
<address name="orders.events">
  <multicast>
    <queue name="billing.events"/>
    <queue name="analytics.events">
      <filter string="tenant = 'A'"/>
    </queue>
  </multicast>
</address>
```

With two events:

| Event | Property | `billing.events` | `analytics.events` |
|---|---|---|---|
| `E1` | `tenant = 'A'` | Receives | Receives |
| `E2` | `tenant = 'B'` | Receives | Does not receive |

A filter applied at the queue prevents non-matching messages from being placed into that queue. Distinguish this from a **JMS consumer selector**, which is a filter applied to a consumer/subscription per provider rules; in applications using shared queues and selectors, filter placement affects backlog and distribution. Do not assume queue filters and per-consumer selectors always produce the same operational result.

**Property convention:** `tenant` in the example is a JMS message property; it is **not** a string automatically parsed by the broker from a `TextMessage` body.

## 5. Mixed model: an address with both ANYCAST and MULTICAST

Artemis allows configuring both routing types under the same address:

```xml
<address name="orders.bus">
  <anycast>
    <queue name="orders.work"/>
  </anycast>
  <multicast>
    <queue name="orders.audit"/>
    <queue name="orders.metrics"/>
  </multicast>
</address>
```

Key point: **the outcome depends on the message's routing type when sent and the protocol's mapping rules**.

| Message sent with | Queue group eligible for routing | Meaning |
|---|---|---|
| `ANYCAST` | One matching anycast queue, e.g. `orders.work` | Send a command that needs one-time processing at the routing level |
| `MULTICAST` | Matching multicast queues: `orders.audit` and `orders.metrics` | Broadcast an event to multiple groups |
| Type not specified | Depends on default/protocol mechanism and broker config; must be verified in practice | Never assume it behaves as ANYCAST or MULTICAST by default |

With **JMS on Artemis**, a `Queue` destination object is typically mapped to **anycast** semantics, while a `Topic` is mapped to **multicast**. However, with OpenWire, AMQP, Core, or special destination names, check how the protocol manager assigns routing types and the resource auto-creation rules of the running broker version.

**Recommendation:** In systems with both semantics, using separate addresses `orders.commands` and `orders.events` usually helps avoid sending with the wrong type. If you intentionally share a mixed-routing address, always test the actual routing type at the entry point of each protocol.

## 6. In what order does routing occur?

A useful processing model:

```mermaid
flowchart TD
    S["Producer SEND"] --> A{"Address exists?"}
    A -->|"Yes"| RT["Determine message routing type"]
    A -->|"No"| AC{"Auto-create address allowed?"}
    AC -->|"No"| NR["No route; handle per protocol/policy"]
    AC -->|"Yes"| CR["Create address per policy"]
    CR --> RT
    RT --> B["Find matching queue bindings<br/>type + filter"]
    B --> Q{"Any destination queue?"}
    Q -->|"No"| NR2["No receiving queue:<br/>check auto-create / no-route policy"]
    Q -->|"Yes"| R{"Routing type"}
    R -->|"ANYCAST"| ONE["Select one matching queue"]
    R -->|"MULTICAST"| ALL["Select all matching queues"]
    ONE --> ENQ["Enqueue / write queue reference"]
    ALL --> ENQ
    ENQ --> C["Consumer receives, processes, ACKs/commits"]
```

This is a conceptual diagram. Artemis also has **specialized processing paths** such as diverts, cluster routing, queue filters, expiry, security, paging, and transactions; exact ordering may vary by protocol and version. Still, the responsibility boundaries are clear:

1. **Address** tells the broker the routing namespace.
2. **Binding + routing type + filter** determine destination queues.
3. **Queue** holds messages/references until processed/ACKed or another policy takes effect.
4. **Consumer** pulls from a queue; it does not directly determine how many queues Artemis replicates the message to.

Do not use the number of consumers to infer the number of copies at step 2.

### 6.1. Non-existent bindings and auto-create behavior

Some Artemis environments enable `auto-create-addresses` and `auto-create-queues`: when a client creates a JMS destination or subscribes, the broker can automatically create the resource. This is convenient for development but easily masks configuration errors.

For example, a producer expects to send to `orders.events` in multicast mode, yet a client or default setting creates an anycast queue with the same name. The broker can connect successfully while behavior fails to meet the fan-out requirement.

When a stable topology is needed:

- Explicitly declare important addresses and queues.
- Specify the correct routing type on the producer and destination side.
- Verify which address a queue is actually bound to, with which type and filter.
- Consider disabling auto-create in production to catch wrong destination names; at the same time, provide a mechanism to create valid subscription queues.
- Grant `createAddress`/`createDurableQueue`/`createNonDurableQueue` permissions in a controlled way rather than allowing all applications to create resources arbitrarily.

### 6.2. Successful send does not guarantee a receiving queue exists

A producer can receive a send success acknowledgment at the protocol/transaction layer even when the routing design did not create the expected backlog, depending on no-route configuration and broker policies. When verifying business correctness, check **message count / messages added** on the **destination queue**, not just "send successful" logs on the producer side.

## 7. FQQN: targeting a specific queue within an address

Artemis supports the **Fully Qualified Queue Name** syntax:

```text
address::queue
```

Example:

```text
orders.events::billing.events
orders.events::analytics.events
```

Here:

- `orders.events` is the **address** with routing type MULTICAST.
- `billing.events` and `analytics.events` are **two queues bound to that address**.
- FQQN lets a client specify a **specific queue** for consumption or management operations supported by the protocol.

```mermaid
flowchart LR
    A["Address: orders.events"]
    A --> B["Queue billing.events"]
    A --> C["Queue analytics.events"]
    X["Targeted consumer<br/>orders.events::analytics.events"] --> C
```

**FQQN does not create a new copy** and does not automatically turn a multicast queue into a different anycast queue. It is a notation referencing an existing queue (or a queue managed according to client/broker rules). When sending to an address, **routing type** must still be determined; when consuming via FQQN, the client explicitly identifies the receiving queue.

Do not mistake `orders.events::analytics.events` for **the name of a new topic**, and do not expect that merely using FQQN will cause the broker to automatically build whatever queues you want.

## 8. Complete configuration example in `broker.xml`

The following design serves two communication patterns:

- `orders.commands`: anycast command queue, read by multiple workers.
- `orders.events`: multicast events, two fixed subscription queues; analytics only receives tenant A.

Place the following inside the **existing `<addresses>` element** of `etc/broker.xml`; do not create a second `<addresses>` element if the configuration file already has one:

```xml
<addresses>
  <address name="orders.commands">
    <anycast>
      <queue name="orders.commands"/>
    </anycast>
  </address>

  <address name="orders.events">
    <multicast>
      <queue name="billing.events"/>
      <queue name="analytics.events">
        <filter string="tenant = 'A'"/>
      </queue>
    </multicast>
  </address>
</addresses>
```

### 8.1. Exact breakdown of each binding

| Address | Queue binding | Routing type | Filter | Effect |
|---|---|---|---|---|
| `orders.commands` | `orders.commands` | `ANYCAST` | None | Each command enters the work queue |
| `orders.events` | `billing.events` | `MULTICAST` | None | Receives all events matching the address |
| `orders.events` | `analytics.events` | `MULTICAST` | `tenant='A'` | Receives only tenant A events |

Giving queues names different from the address under multicast shows that the Artemis model **does not enforce** a 1-address = 1-queue relationship. Each queue has its own backlog, consumers, and ACKs.

### 8.2. Test configuration using Core/JMS protocol

For Artemis Core, the broker needs an acceptor supporting `CORE`. Example inside the `<acceptors>` section of `broker.xml`:

```xml
<acceptors>
  <acceptor name="core">
    tcp://0.0.0.0:61616?protocols=CORE
  </acceptor>
</acceptors>
```

This is an illustrative configuration. **Do not declare another listener on the same port** if Artemis already has acceptor `61616`. When the broker serves multiple protocols, an existing properly configured acceptor can be used. In production, verify TLS, accounts, roles, and network binding; do not treat the test snippet as a default security configuration.

### 8.3. Auto-create and routing defaults

Artemis provides settings in `address-settings` to control `auto-create-addresses`, `auto-create-queues`, `default-address-routing-type`, and `default-queue-routing-type`. Default values can affect resources created **when not explicitly declared**; they do not replace checking the actual queue routing type.

For example, an environment wanting to allow only pre-prepared `orders.commands` resources can set corresponding policies for that address pattern, while avoiding accidentally blocking creation of required durable subscriptions on `orders.events`. Therefore, the hands-on exercise below relies on **explicitly declared queues**, without depending on auto-create.

## 9. Java JMS hands-on: proving ANYCAST and MULTICAST

Use the **Artemis JMS client** with `javax.jms` to send a command to a JMS Queue, publish an event to a JMS Topic, and receive directly from two multicast queues via FQQN.

Observable goals:

1. Message `C1` enters `orders.commands` and is processed by one consumer of the queue.
2. Event `E1` with `tenant='A'` appears **on both** `billing.events` and `analytics.events`.
3. Billing consumer commit does not remove the pending event in analytics.
4. Changing `tenant` to `B` causes the filter to prevent analytics from receiving that event.

### 9.1. Maven

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>artemis-jms-client</artifactId>
  <version>2.33.0</version>
</dependency>
```

The version here is a **fixed example** from the client branch supporting `javax.jms`. In real deployments, choose a version compatible with your Java, JMS API, and running broker. Artemis also provides a client for `jakarta.jms`; the two API namespaces cannot be swapped merely by changing imports.

### 9.2. Java program

Create `ArtemisRoutingDemo.java`:

```java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisRoutingDemo {

    public static void main(String[] args) throws JMSException {
        String url = args.length > 0
                ? args[0]
                : "tcp://localhost:61616";

        try (ActiveMQConnectionFactory factory =
                     new ActiveMQConnectionFactory(url)) {

            String username = System.getenv("BROKER_USER");
            String password = System.getenv("BROKER_PASSWORD");

            Connection connection =
                    username == null || username.isEmpty()
                            ? factory.createConnection()
                            : factory.createConnection(username, password);

            try {
                publish(connection);
                consumeQueues(connection);
            } finally {
                connection.close();
            }
        }
    }

    private static void publish(Connection connection)
            throws JMSException {

        // One transacted JMS session to commit both sends.
        Session s = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue commandQueue = s.createQueue("orders.commands");
            Topic eventTopic = s.createTopic("orders.events");

            MessageProducer commands = s.createProducer(commandQueue);
            MessageProducer events = s.createProducer(eventTopic);
            try {
                TextMessage command =
                        s.createTextMessage("ProcessOrder: O-100");
                command.setStringProperty("eventId", "C1");
                commands.send(command);

                TextMessage event =
                        s.createTextMessage("OrderCreated: O-100");
                event.setStringProperty("eventId", "E1");
                event.setStringProperty("tenant", "A");
                events.send(event);

                s.commit();
                System.out.println("Committed command C1 and event E1");
            } catch (JMSException | RuntimeException ex) {
                s.rollback();
                throw ex;
            } finally {
                try {
                    commands.close();
                } finally {
                    events.close();
                }
            }
        } finally {
            s.close();
        }
    }

    private static void consumeQueues(Connection connection)
            throws JMSException {

        Session s = connection.createSession(
                true, Session.SESSION_TRANSACTED);

        try {
            // Same address and queue name for ANYCAST command.
            MessageConsumer commandConsumer =
                    s.createConsumer(s.createQueue("orders.commands"));

            // Two FQQNs pointing directly to the two bound MULTICAST queues.
            MessageConsumer billing =
                    s.createConsumer(
                            s.createQueue("orders.events::billing.events"));
            MessageConsumer analytics =
                    s.createConsumer(
                            s.createQueue("orders.events::analytics.events"));

            try {
                connection.start();

                receiveAndCommit(s, commandConsumer, "commands");
                receiveAndCommit(s, billing, "billing");
                receiveAndCommit(s, analytics, "analytics");
            } finally {
                try {
                    commandConsumer.close();
                } finally {
                    try {
                        billing.close();
                    } finally {
                        analytics.close();
                    }
                }
            }
        } finally {
            s.close();
        }
    }

    private static void receiveAndCommit(
            Session s, MessageConsumer consumer, String label)
            throws JMSException {

        Message received = consumer.receive(10_000L);
        if (!(received instanceof TextMessage)) {
            s.rollback();
            throw new IllegalStateException(
                    "No TextMessage on queue: " + label);
        }

        TextMessage text = (TextMessage) received;
        System.out.printf(
                "%s <- eventId=%s, tenant=%s, payload=%s%n",
                label,
                text.getStringProperty("eventId"),
                text.getStringProperty("tenant"),
                text.getText());

        // Commit receive on the current queue. Does not ACK on behalf of other queues.
        s.commit();
    }
}
```

**Prerequisites:** An Artemis broker is running with the exact three queues as configured in `broker.xml`, the Core acceptor is active, and the user has send/consume and required destination interaction permissions. Run the exercise on a dedicated broker without competing consumers or old data.

Illustrative output:

```text
Committed command C1 and event E1
commands <- eventId=C1, tenant=null, payload=ProcessOrder: O-100
billing <- eventId=E1, tenant=A, payload=OrderCreated: O-100
analytics <- eventId=E1, tenant=A, payload=OrderCreated: O-100
```

The output confirms that **one publish of E1** was routed to **two multicast queues** and the two consumers can commit independently. Another consumer reading `orders.commands` could compete for the command; for a stable demo, run only one command consumer.

**Important note on sessions:** The example creates three consumers in **one transacted session**, but receives and commits sequentially so the boundaries are clearly visible. In real concurrent applications, separate sessions are typically used per processing thread, because a JMS Session is generally not used concurrently by multiple threads.

### 9.3. Experimenting with routing changes

After a successful run, change the **message property value** at the producer and observe each queue:

```java
event.setStringProperty("tenant", "B");
```

As expected, the event still reaches `billing.events`; `analytics.events` does not receive the tenant B event because of the filter `tenant = 'A'`.

If you want to test multiple messages in a single run, **do not forget** leftover data from previous runs or other consumers; use clean test queues and new `eventId` values, and measure `MessagesAdded` on each queue. Queue names may stay the same, but routing/filtering does not retroactively change existing data.

## 10. Common configuration errors and how to diagnose them

| Symptom | Possible cause | How to verify/fix |
|---|---|---|
| Producer sends successfully but consumer does not receive | Address is right but no matching queue binding exists | Inspect the queue list on the address, routing type, and no-route policy |
| Only one of two groups receives the event | Using ANYCAST with two queues instead of MULTICAST | Check `<anycast>`/`<multicast>` on the queues |
| Queue A receives tenant A message, queue B does not | Filter on queue B excludes the message | Check `filter string` and JMS properties |
| Messages are in queue but no consumer processes them | Queue has no consumer, or consumer selector/prefetch/permissions differ | Check consumer count, delivering count, selector, and connection errors |
| Client receives from wrong queue name | Confusing address with queue; wrong FQQN | Verify exact `address::queue`, that queue exists, and binding is correct |
| Using JMS Topic yet message goes to command queue | Mixed-routing config, client/destination chose wrong type, or wrong auto-create | Check message routing type, protocol, and queue definitions |
| Events lost when new subscriber is created after publish | No matching subscription queue existed at publish time | Create durable subscription beforehand or declare persistent multicast queue |
| Adding workers does not replicate events to all workers | All workers read the same queue/shared subscription | If fan-out is needed, create a separate queue/subscription per group |
| Backlog of one group grows while another processes normally | Multiple multicast queues have independent ACK states | Monitor `MessageCount`, `DeliveringCount`, ACK, and DLQ per queue |
| Resources created unexpectedly | `auto-create-addresses/queues` allows clients to auto-create | Review address settings, resource creation permissions, and destination names |

### 10.1. Investigation workflow for a "misrouted" message

Given `eventId=E42` did not reach Analytics:

1. Verify **which address** the producer sent to, via which protocol, and whether it used JMS Queue or Topic.
2. Check whether the message had the expected **routing type**; this is especially critical on mixed addresses.
3. Verify that `analytics.events` **is actually a queue binding** under address `orders.events` with MULTICAST.
4. Check queue filter `tenant='A'` and the property value on the message; watch case sensitivity and data type.
5. Check **message count, messages added, delivering, acknowledged** on the destination queue, along with error logs and DLQ/expiry.
6. Verify the consumer is actually reading **the right queue**; with FQQN, avoid accidentally reading an auto-created queue with a similar name.
7. Only last should you inspect listener logic, transactions, rollbacks, prefetch, or database transactions in the application.

This sequence distinguishes whether the bug is in **routing to the queue** or **delivery/ACK from the queue to the consumer**.

## 11. Practice exercises

**Exercise 1 — Choosing routing type:** Two services `billing` and `reporting` must both receive every `PaymentCompleted` event. How should you configure one address and two queues? Can the two queues share the same name?

**Exercise 2 — Scaling workers:** A queue `image.jobs` has three workers. To double processing throughput, should you add three workers subscribing to the same queue or add three anycast queues? Analyze the impact on backlog and coordination.

**Exercise 3 — Filters:** An address has two multicast queues; queue A has no filter, queue B filters `region='VN'`. The producer sends `M1(region='VN')` and `M2(region='SG')`. Calculate how many messages enter each queue, then try changing the message property to missing/null.

**Exercise 4 — FQQN:** A multicast address `inventory.events` has queue `stock.audit`. Write the FQQN name so a consumer reads the right queue. Explain why FQQN does not create an extra copy.

**Exercise 5 — Mixed routing:** Address `business.bus` has one anycast queue and two multicast queues. Two producers use different protocols yet send to this same address. List at least four tests to verify they are not sending with the wrong routing type.

### Brief answer hints

1. One multicast address, two queues with **two different names**, each bound as MULTICAST.
2. For standard competing consumers, add workers to the same queue; then measure throughput, lock contention, and downstream capacity.
3. Queue A receives 2, queue B receives 1 for those two messages; a missing or null property usually does not satisfy an equality check against a specific string.
4. `inventory.events::stock.audit`; this is the identifier of an existing queue under the address.
5. Compare actual destination queues, message count per queue, behavior when routing type is omitted, auto-create behavior, and selectors/filters per protocol.

## 12. References

- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): address, queue, routing type, anycast, multicast, and FQQN concepts.
- [Apache ActiveMQ Artemis — Configuring Routing](https://artemis.apache.org/components/artemis/documentation/latest/using-core.html): Core client and routing via the Artemis API.
- [Apache ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): auto-create, default routing type, policies, and address management.
- [Apache ActiveMQ Artemis — Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): Queue/Topic and connection factory on the Java side.
- [Apache ActiveMQ Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): observing queues, addresses, bindings, and metrics.

**Key takeaway:** In Artemis, **producers send to an address**, **bindings connect addresses to queues**, **routing type decides whether to send to one queue (ANYCAST) or all matching queues (MULTICAST)**, and **consumers receive from a queue and then ACK**. Understanding these boundaries correctly is the foundation for avoiding lost fan-out, misplaced backlogs, and accurately diagnosing JMS behavior.
