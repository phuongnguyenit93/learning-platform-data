# Sending to the Wrong Queue/Topic and Confusing Anycast/Multicast

> **Chapter:** Troubleshooting  
> **Scope:** Investigating cases where a producer sends successfully but a consumer receives nothing, only one system receives when fan-out is expected, multiple consumers split messages incorrectly, or messages land in an unexpected destination. This guide compares ActiveMQ Classic **JMS Queue/Topic** with Artemis **address/queue/routing type ANYCAST/MULTICAST**. Examples use Java 17 and Jakarta Messaging; destination names and configurations must match your running broker/protocol.

## 1. Identify Symptoms Before Changing Configuration

A producer sends an `OrderConfirmed` event to `orders.events` and logs "send OK." Billing receives it, yet Analytics sees nothing; or two Billing consumers both expect the same event, yet only one receives it. Both behaviors can be **correct Queue/ANYCAST behavior**, or a **destination type misuse** when pub/sub is required.

| Symptom | First cause to check |
|---|---|
| Producer succeeds, queue builds backlog, Topic listener receives nothing | Producer uses Queue while consumer uses Topic, or vice versa |
| Only one of several systems receives the event | Producer sends to queue/ANYCAST when multicast fan-out is intended |
| Two replicas of the same service do not load-balance work | Each replica accidentally creates its own subscription instead of sharing one queue/subscription |
| Multiple systems receive, yet one system receives duplicates | Multiple subscriptions/queues for the same logical consumer, duplicate bridge/fan-out, or consumer redelivery |
| Artemis address exists, yet queue has no messages | Message routing type does not match queue binding, address lacks matching queue, or queue filter excludes message |
| Topic had no subscriber at publish time; new subscriber misses old events | Non-durable subscription does not retain messages published before subscriber existed |
| Console shows both queue and topic with same name, messages only on one side | Queue and Topic are distinct destination types; identical name strings do not merge them |

**Do not start by changing the broker-wide default routing type or purging destinations.** First identify which API, destination type, and broker the producer uses, and where consumers are registered.

## 2. Distinguish Queue, Topic, and Routing Type

### 2.1. JMS semantics

| JMS API | Model | With two consumers |
|---|---|---|
| Queue | Point-to-point / competing consumers | Two consumers on one queue split messages; a normal delivery goes to one consumer |
| Topic | Publish/subscribe | Each subscription gets a copy; two independent subscriptions can both receive the same event |
| Shared Topic subscription | One shared subscription | Multiple consumers on the same subscription compete for messages within that subscription |

If two Billing instances need to scale out and process one workload together, both should read from **one queue or one shared subscription**. If Billing and Analytics must each receive every event, each system needs an **independent subscription/queue**.

### 2.2. Artemis address, queue, and routing type

Artemis separates three concepts:

- **Address:** target where producers send messages.
- **Queue:** target where consumers pull messages; queues bind to an address.
- **Routing type:** determines whether messages route to one queue or all matching queues on the address.

| Routing type | Routing outcome | Closest equivalent model |
|---|---|---|
| ANYCAST | Routes to **one matching queue** on the address | JMS Queue / competing consumers |
| MULTICAST | Routes to **every multicast queue** on the address | JMS Topic / pub-sub |

One address can bind multiple queues. With ANYCAST, the broker selects one matching queue; multiple consumers on **that same queue** compete for messages. With MULTICAST, each queue gets an independent copy; if one queue has multiple consumers (e.g., a shared subscription), those consumers share that queue's copy.

```text
ANYCAST: producer -> address -> one queue -> consumer A OR consumer B

MULTICAST: producer -> address -> queue Billing   -> Billing consumer(s)
                           |
                           +-> queue Analytics -> Analytics consumer(s)
                           |
                           +-> queue Inventory -> Inventory consumer(s)
```

**Do not equate "two consumers" with "two subscriptions."** Two consumers on an ANYCAST queue do not receive two identical copies; two multicast subscription queues create fan-out between two groups.

## 3. How Are JMS Queues and Topics Mapped?

### 3.1. ActiveMQ Classic: same name does not mean same destination

In Classic, queue and topic are two separate destination types. A producer creating Queue `orders.events` sends to the queue `orders.events`; a consumer creating Topic with the same name subscribes to a different topic `orders.events`. No automatic rule moves messages between the two types.

Broken example when pub/sub is intended:

```java
// Producer: point-to-point
Queue destination = context.createQueue("orders.events");
context.createProducer().send(destination, "OrderConfirmed");

// Consumer: publish/subscribe
Topic topic = context.createTopic("orders.events");
JMSConsumer consumer = context.createConsumer(topic);
```

A Topic consumer does not receive messages from a Queue merely because their name strings match. In Web Console/JMX, inspect `destinationType=Queue` and `destinationType=Topic` separately.

Correct example if Topic fan-out is the goal:

```java
Topic destination = context.createTopic("orders.events");
context.createProducer().send(destination, "OrderConfirmed");

JMSConsumer billing = context.createConsumer(destination);
JMSConsumer analytics = context.createConsumer(destination);
```

The two consumers above create two independent non-durable subscriptions per JMS semantics. In a real test, both must be registered **before publishing**; to retain events while a system is offline, create a durable subscription with a distinct identity for that system.

If queue work distribution is the goal, both producer and consumers must use Queue:

```java
Queue destination = context.createQueue("orders.work");
context.createProducer().send(destination, "RebuildOrderProjection");

JMSConsumer workerA = context.createConsumer(destination);
JMSConsumer workerB = context.createConsumer(destination);
```

`workerA` and `workerB` compete on the same queue; do not write tests expecting both to receive the same message.

### 3.2. Artemis: JMS semantics map to ANYCAST/MULTICAST

Artemis maps a JMS Queue to an address of the same name with an anycast queue of the same name. All JMS consumers of that queue share messages. A JMS Topic maps to an address of the same name; each subscription is a multicast queue. Messages sent to the Topic route to all existing subscription queues.

| JMS destination | Artemis address | Queue/routing type |
|---|---|---|
| `createQueue("orders.work")` | `orders.work` | Queue `orders.work`, ANYCAST |
| `createTopic("orders.events")` | `orders.events` | Multicast subscription queue per subscriber |

This is why a JMS Queue producer should not be paired with a JMS Topic consumer of the same name to achieve fan-out: the two sides require different routing semantics. Even if an address on the broker binds both anycast and multicast queues, a message with a non-matching routing type will not route to the other queue type.

### 3.3. Explicit Artemis configuration to prevent confusion

Place the following fragment inside the existing `addresses` section of `broker.xml`:

```xml
<addresses>
    <address name="orders.work">
        <anycast>
            <queue name="orders.work"/>
        </anycast>
    </address>

    <address name="orders.events">
        <multicast/>
    </address>
</addresses>
```

`orders.work` serves a competing worker group. `orders.events` serves subscribers; the broker creates subscription queues when Topic consumers register per JMS semantics. For Topics, durable/non-durable subscriptions determine queue lifecycle and identity. If no subscription queue exists yet on a multicast address, messages have nowhere to route and may be dropped under default behavior.

To pre-provision queues for specific groups, declare queues under the address's `multicast` element. Example of two independent subscription queues:

```xml
<address name="orders.events">
    <multicast>
        <queue name="billing.orders.events">
            <durable>true</durable>
        </queue>
        <queue name="analytics.orders.events">
            <durable>true</durable>
        </queue>
    </multicast>
</address>
```

These are explicitly configured queues; if consumers use automatically managed JMS Topic subscriptions, do not create a second queue for the same system unintentionally, because every multicast queue receives an independent copy.

## 4. Step-by-Step Investigation Workflow

### Step 1 — Record actual destination types on both producer and consumer

Do not record only the destination name. Collect:

| Information | Producer | Consumer |
|---|---|---|
| Broker endpoint and protocol | Host/port, OpenWire/Core/AMQP/STOMP | Host/port and protocol |
| Destination creation API | `createQueue` or `createTopic` | `createConsumer(queue)` or `createConsumer(topic)` |
| Physical name | Exact destination name | Destination/subscription name |
| Routing expectation | Single worker or multiple systems | Competing consumer or fan-out subscriber |
| Identity | Producer/service/version | clientID, subscription name, consumer group |
| Filter | Message properties, TTL | Selector, durable/shared subscription |

If producer and consumer run over different protocols, inspect the broker's **protocol manager** mapping. A generic STOMP/AMQP destination name does not implicitly clarify Queue vs. Topic unless acceptor/protocol mappings define it.

### Step 2 — Confirm broker and namespace

Ensure producer and consumer connect to the same cluster/broker topology, virtual host/tenant, and environment. A common mistake is the producer sending to staging while the consumer reads locally, or two apps using different hostname aliases resolving to two independent brokers.

Check:

- Broker product/version (Classic or Artemis).
- Actual endpoint/protocol from runtime config, not just YAML files.
- Address/destination name after stripping any protocol prefixes.
- Security principal permissions to send/consume on the expected destination.

### Step 3 — Use a single uniquely marked event

Send one test message carrying a unique `eventId`, `testRunId`, and `eventType`, with a non-sensitive payload. Record `JMSMessageID`, timestamp, and destination. Avoid sending multiple events at once before knowing where the first message goes.

Marker example:

```java
TextMessage message = context.createTextMessage("ROUTE_PROBE");
message.setStringProperty("eventId", "route-check-2026-001");
message.setStringProperty("testRunId", "troubleshoot-004");
message.setStringProperty("eventType", "RouteProbe");
producer.send(destination, message);
```

Send markers only into lab queues/topics or authorized environments. Never use production payment/order queues to probe routing.

### Step 4 — Locate the message on the right destination type

**ActiveMQ Classic**

- Open Web Console and check both the Queues and Topics tabs; identical names can appear under both types.
- With JMX, look for MBeans with `destinationType=Queue` or `destinationType=Topic`.
- For Queues, read `QueueSize`, `EnqueueCount`, `DequeueCount`, `ConsumerCount`, `InFlightCount`.
- For Topics, inspect subscribers/durable subscribers and each subscription's state; never use another queue's `QueueSize` as a proxy for a Topic.

**Artemis**

- Inspect the address the producer sends to.
- Inspect queue bindings on that address and the routing type of each queue.
- For ANYCAST, identify which queue was selected and which consumers compete on it.
- For MULTICAST, verify a subscription queue exists per subscriber; check message count and consumer count per queue.
- If using FQQN, verify the exact `address::queue` pair; FQQN points directly to a specific queue, which changes where the consumer reads compared to subscribing to a regular Topic.

If an address exists without a matching queue binding, the producer may succeed at the transport level without creating a delivery path to the expected consumer. Check routing type and queue bindings before concluding the message was lost.

### Step 5 — Check selectors, expiry, and subscriptions

Once the routing type is confirmed correct, check conditions preventing callbacks from receiving messages:

- Does the JMS selector match properties and data types? `eventType = 'OrderConfirmed'` will not match if the producer omitted the property or used the wrong type.
- Is a queue filter excluding the message before it enters the queue?
- Has `JMSExpiration`/TTL expired?
- Did a non-durable Topic subscriber exist **before publish**?
- Does a durable subscriber have the exact `clientID` and subscription name?
- Is the consumer subscribing to the wrong address/subscription queue or using the wrong selector?
- Does the user have consume permission on the actual queue/subscription?

Queue filters and consumer selectors sit at different points: queue filters decide whether a message routes into the queue; selectors decide which consumer sees messages already in the queue. Do not change routing types when the real cause is a non-matching selector.

## 5. Signs of Confusing ANYCAST and MULTICAST on Artemis

### 5.1. Expecting fan-out with ANYCAST configured

Example address with only an anycast queue:

```xml
<address name="events.orders">
    <anycast>
        <queue name="events.orders"/>
    </anycast>
</address>
```

Both Billing and Analytics create consumers on queue `events.orders`. They **split the work** rather than each receiving a copy. The fix depends on intent:

- If only one service should process it, keep ANYCAST and put multiple replicas on the same queue.
- If multiple systems all need the event, change the design to MULTICAST with a dedicated subscription queue per system; ensure durable subscriptions/queues exist before retaining backlog is required.

### 5.2. Expecting competing consumers with MULTICAST configured

Example address with two multicast queues `worker.a` and `worker.b`. Every message routes to **both queues**. If each queue has a worker, both workers process a copy; that is fan-out, not load balancing across one queue.

If only one worker should process each message, use a single ANYCAST queue and have both workers consume from that same queue. Do not create two separate anycast queues and assume by naming alone that consumers share one queue; verify actual queue bindings.

### 5.3. Mixing routing types on the same address

Artemis allows an address to have both anycast and multicast queues, yet the documentation notes this is generally an anti-pattern. A message with a given routing type routes only to matching queues; thus:

- A Queue/ANYCAST producer does not automatically fan out to multicast subscription queues.
- A Topic/MULTICAST producer does not automatically enter an anycast work queue.
- An address holding both queue types makes dashboards confusing and makes clients sensitive to protocol/default settings.

A cleaner operational design uses distinct addresses reflecting intent, such as `orders.work` for ANYCAST and `orders.events` for MULTICAST. If sharing an address is mandatory for compatibility, document routing types explicitly and test each protocol.

### 5.4. Check `default-address-routing-type`

Artemis can auto-create addresses/queues to support protocols. Relevant `address-setting` options include:

- `default-address-routing-type`
- `default-queue-routing-type`
- `auto-create-addresses`
- `auto-create-queues`
- `auto-delete-addresses`
- `auto-delete-queues`

Default routing type is only a **fallback when the broker cannot infer semantics from the client/protocol or explicit configuration**. JMS Queue and JMS Topic carry inherent semantics, so do not diagnose solely from global defaults. For generic destinations in other protocols, defaults can directly dictate behavior. Read the `address-setting` matching the specific address and acceptor/protocol configuration before changing it.

Example narrow `address-setting` for a lab namespace:

```xml
<address-settings>
    <address-setting match="lab.work.#">
        <default-address-routing-type>ANYCAST</default-address-routing-type>
        <default-queue-routing-type>ANYCAST</default-queue-routing-type>
    </address-setting>
    <address-setting match="lab.events.#">
        <default-address-routing-type>MULTICAST</default-address-routing-type>
        <default-queue-routing-type>MULTICAST</default-queue-routing-type>
    </address-setting>
</address-settings>
```

Place this fragment inside the existing `address-settings` of `broker.xml`. Never change the broker-wide `#` default to fix a single destination; doing so can cause other protocols/clients to auto-create queues with unexpected semantics.

## 6. FQQN and Subscription Queues: Avoid Reading from the Wrong Place

Artemis supports Fully Qualified Queue Names (FQQN) with syntax:

```text
address::queue
```

For example, address `orders.events` has two multicast queues `billing.orders.events` and `analytics.orders.events`. A JMS consumer can target a specific queue directly:

```java
Queue billingQueue =
    context.createQueue("orders.events::billing.orders.events");
JMSConsumer billing = context.createConsumer(billingQueue);
```

This reads **an already-bound queue** on the address. It is not the same as creating a new JMS Topic consumer and does not automatically register a durable subscription by `clientID`/subscription name. If an application originally used a Topic and accidentally switched to an FQQN queue, check whether that queue has the expected identity, durability, and lifecycle.

When using standard JMS Topics so Artemis manages the subscription queue automatically:

```java
context.setClientID("billing-service"); // set before using context/connection
Topic topic = context.createTopic("orders.events");
JMSConsumer billing = context.createDurableConsumer(
    topic, "billing-orders-v1");
```

This example uses a dedicated `JMSContext` for Billing; call `setClientID` before using the connection or creating consumers. Each system needs its own `clientID`/subscription identity; if two systems share the same identity by mistake, conflicts or unintended work-sharing can happen.

## 7. ActiveMQ Classic: Distinguish Topic Subscribers from Virtual Topic Queues

Classic separates JMS Queues and Topics. Beyond durable Topic subscriptions, the broker supports **Virtual Topics** so producers send to a Topic while each consumer group reads from its own physical queue.

Common default convention:

```text
Producer sends to Topic: VirtualTopic.Orders

Consumer Billing queue:   Consumer.Billing.VirtualTopic.Orders
Consumer Analytics queue: Consumer.Analytics.VirtualTopic.Orders
```

Billing replicas share queue `Consumer.Billing.VirtualTopic.Orders` to distribute work. Analytics consumes its own queue and receives an independent copy. This is a Classic Virtual Topic feature, **not** an ordinary JMS queue naming convention that works automatically if the broker has not enabled/configured the Virtual Topic interceptor or matching convention.

If Billing uses only a durable Topic consumer, verify:

- Are `clientID` and durable subscription name stable?
- Is the consumer connected to the right broker/topic?
- Was the durable subscription created before publishing, and does it hold backlog?
- Is the application consuming a Virtual Topic queue while the producer sends to a differently named standard Topic?

Do not bridge both consumer queues and the Virtual Topic across a network of brokers simultaneously without proper exclusions; Classic warns this can re-fan-out and cause duplicates. When investigating duplicates, check network connectors and destination interceptors before assuming the producer sent twice.

## 8. Java/JMS Lab to Verify Queue and Topic Behavior

Tests use a lab broker, queue `lab.route.work`, Topic `lab.route.events`, and unique marker event IDs. Run producer/consumer using the proper provider factory for Classic or Artemis. Do not run against business destinations.

### 8.1. Queue: two consumers split one message

```java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;

Queue queue = context.createQueue("lab.route.work");
JMSConsumer workerA = context.createConsumer(queue);
JMSConsumer workerB = context.createConsumer(queue);
context.start();

TextMessage marker = context.createTextMessage("QUEUE_PROBE");
marker.setStringProperty("eventId", "queue-probe-001");
context.createProducer().send(queue, marker);

Message a = workerA.receive(1_000L);
Message b = workerB.receive(1_000L);
int received = (a == null ? 0 : 1) + (b == null ? 0 : 1);
if (received != 1) {
    throw new AssertionError("Expected one queue delivery, got " + received);
}
```

On a test queue with no other consumers, a single marker is received by one of the two workers. Do not assert that specifically `workerA` receives it; dispatch/load balancing does not guarantee even splitting. Close consumers and context after the test.

### 8.2. Topic: two independent subscriptions both receive the marker

```java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Topic;

Topic topic = context.createTopic("lab.route.events");
JMSConsumer billing = context.createConsumer(topic);
JMSConsumer analytics = context.createConsumer(topic);
context.start();

TextMessage marker = context.createTextMessage("TOPIC_PROBE");
marker.setStringProperty("eventId", "topic-probe-001");
context.createProducer().send(topic, marker);

Message billingCopy = billing.receive(2_000L);
Message analyticsCopy = analytics.receive(2_000L);
if (billingCopy == null || analyticsCopy == null) {
    throw new AssertionError("Each topic subscription must receive a copy");
}
```

Two consumers on the same `JMSContext` create two independent non-durable subscriptions per JMS semantics. Register both before publishing. If using a shared Topic subscription, two consumers split messages of **one subscription**, and the test expectations must differ.

### 8.3. Interpreting results on each broker

| Test | Classic | Artemis |
|---|---|---|
| Queue probe | Queue MBean `lab.route.work`, two consumers on the same queue | ANYCAST address/queue `lab.route.work`, consumer count on queue |
| Topic probe | Topic MBean `lab.route.events`, two subscribers | MULTICAST address `lab.route.events`, two subscription queues |
| Only one Topic consumer receives | Check whether consumers actually formed two independent subscriptions | Check whether two multicast queues exist; if two consumers share one subscription, only one copy delivers |
| Queue probe receives nothing | Check destination type, ACL, and queue name | Check address/anycast queue binding and routing type |

If testing durable Topics, use a dedicated durable subscription identity and clean up via `unsubscribe` afterward; do not compare against non-durable subscribers and conclude the broker lost messages while offline.

## 9. Remediate by Cause Without Losing Evidence

| Verified cause | Where to fix | How to verify after fix |
|---|---|---|
| Producer creates Queue, consumer creates Topic | Fix API/destination contract on producer or consumer per business need | Send a new event ID; inspect queue/topic MBeans or Artemis bindings |
| Fan-out wanted, Queue/ANYCAST used | Switch contract to Topic/MULTICAST, provision separate subscriptions/queues | Two independent subscriptions receive the same marker |
| Load balancing wanted, each worker has own subscription | Share one queue or shared subscription with common identity | One marker processed by one worker only; total throughput scales across group |
| Artemis address lacks matching queue | Create proper anycast/multicast binding or narrow routing type fix | Inspect queue bindings and send marker after provisioning |
| FQQN points to wrong queue | Fix address or queue in FQQN | Management API shows correct queue and consumer count |
| Selector/filter drops messages | Fix property type/name or selector/filter | Send marker with explicit properties and inspect queue/filter result |
| Topic subscriber offline, non-durable | Switch to durable subscription/queue as appropriate | Create subscription first, publish while offline, then reconnect |
| Classic Virtual Topic not configured | Check destination interceptor and convention | Publish to Topic, inspect `Consumer.<group>.VirtualTopic.<name>` queue |
| Network bridge/federation causes duplicate fan-out | Inspect bridge direction, include/exclude destinations, and fan-out point | Trace single event ID hop-by-hop; confirm no forwarding loops |

**Messages already in the wrong queue do not automatically move to the right destination when configuration changes.** Changing routing types affects only messages sent after the change takes effect. For misrouted data:

1. Record source destination, event IDs, message IDs, counts, and ACK state.
2. Identify target queues and which consumers already processed part of the batch.
3. Follow a controlled move/replay process preserving event IDs and idempotency keys.
4. Only after verifying copies and ownership should you handle the source queue; never purge to "clean up a mistake."

If you cannot determine which consumers already processed messages, flag the events for reconciliation before replaying; otherwise, fixing routing can turn a missing-message incident into duplicate processing.

## 10. Checklist to Confirm Correct Routing

- [ ] Producer and consumer use the right broker, protocol, destination name, and destination type.
- [ ] Queue and Topic are distinguished; identical physical names are never assumed to be the same destination in Classic.
- [ ] On Artemis, address, queue bindings, and routing type of each queue are verified.
- [ ] ANYCAST is used for single-queue work distribution; consumers on that queue compete.
- [ ] MULTICAST is used for fan-out; each system has its own subscription queue, and consumers within a subscription share that group's copy.
- [ ] Anycast and multicast are not mixed on the same address without explicit rationale and testing.
- [ ] Default routing types are checked only when client/protocol does not supply semantics; broker-wide defaults are never changed to patch one destination.
- [ ] FQQN, selectors, queue filters, TTL, durable subscriptions, ACLs, and auto-create have been checked.
- [ ] Both a Queue marker and a Topic marker have been tested on a lab broker.
- [ ] If using Classic Virtual Topics, producer Topic and consumer queues match the convention/interceptor.
- [ ] If bridges/federation exist, duplicate fan-out or forwarding loops have been ruled out.
- [ ] Misrouted messages are never purged/replayed before capturing a manifest and verifying business side effects.

**Conclusion:** Proper diagnosis begins by confirming that **producer and consumer speak the same destination contract**. JMS Queue/Artemis ANYCAST distributes each message to one worker in a group; JMS Topic/Artemis MULTICAST delivers a copy to each subscription queue. On Classic, a Queue and Topic with the same name remain separate destinations; on Artemis, identical address names do not eliminate routing-type differences. Verify destination types, address bindings, subscription identities, filters, and protocol mappings before modifying configuration or replaying data.

## Official Documentation

1. [Apache Artemis 2.57.0 — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, queues, ANYCAST/MULTICAST, automatic configuration, FQQN, filters, and routing prefixes.
2. [Apache Artemis 2.57.0 — Mapping JMS Concepts to the Core API](https://artemis.apache.org/components/artemis/documentation/latest/jms-core-mapping.html): JMS Queue maps to an anycast queue; JMS Topic subscription maps to a multicast queue.
3. [Apache Artemis 2.57.0 — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): default routing types and auto-create/delete.
4. [ActiveMQ Classic — Virtual Destinations](https://activemq.apache.org/components/classic/documentation/virtual-destinations): Virtual Topics, consumer queue conventions, selector-aware routing, and network-of-brokers duplicate warnings.
5. [Jakarta Messaging 3.1 — JMSContext](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmscontext): creating Queues/Topics, consumers, and producers.
