# Anycast and message distribution to queues

> **Chapter:** Artemis Routing  
> **Scope:** Apache ActiveMQ Artemis; how `ANYCAST` selects a queue, how a queue distributes to consumers, `broker.xml` configuration, and Java examples using Jakarta Messaging/JMS. Acknowledgment, transactions, redelivery, and DLQ are covered only as needed to explain the **message path**.

## 1. What does Anycast actually decide?

Suppose the order service pushes work to the order processing service. Each `OrderCreated` message only needs to be processed by one worker, rather than every worker receiving a copy. In Artemis, this is a classic **anycast routing** problem.

Two steps must be separated:

1. **Routing from address to queue:** When a message is sent to an *address* with type `ANYCAST`, the broker routes the message to **one** matching queue belonging to that address. If the address has multiple eligible anycast queues, the broker selects **one** queue to store the message.
2. **Dispatch from queue to consumer:** Once in the queue, the message is delivered to **one** eligible consumer of the queue. If there are multiple consumers on the same queue, they act as *competing consumers*.

```mermaid
flowchart LR
    P["Producer"] -->|"Send to address\norders.jobs / ANYCAST"| A["Address\norders.jobs"]
    A -->|"One message → one queue"| Q[("Queue\norders.jobs")]
    Q -->|"One delivery to one\neligible consumer"| C1["Worker 1"]
    Q --> C2["Worker 2"]
    Q --> C3["Worker 3"]
```

**Key point to remember:** `ANYCAST` does not mean the broker sends a copy to *every* queue; nor does it mean always sending to *the same consumer*. Routing to a **queue** and dispatching to a **consumer** are two distinct layers.

Minimal comparison:

- `ANYCAST`: one message enters **one queue** among matching anycast queues of the address.
- `MULTICAST`: one message is delivered to **each matching multicast queue** of the address, fitting publish/subscribe needs.
- In the JMS model, a **Queue** typically maps to `ANYCAST` routing, whereas a **Topic** typically maps to `MULTICAST` routing. However, Artemis can configure an address to support both routing types; you must know the actual destination kind and routing type when testing.

## 2. Artemis addressing model: `address → queue → consumer`

Artemis uses three distinct concepts (plus routing type):

| Concept | Role | Example |
| --- | --- | --- |
| **Address** | Name the producer sends to; contains one or more bound queues | `orders.jobs` |
| **Queue** | Where messages actually queue up, are stored, and wait for processing | `orders.jobs` or `orders.fast` |
| **Consumer** | Connection reading messages from a queue | `OrderWorker-1`, `OrderWorker-2` |
| **Routing type** | Rule for selecting queues under the address | `ANYCAST` or `MULTICAST` |

The address and queue names **can be identical** but do not have to be. A JMS application calling `session.createQueue("orders.jobs")` sees a `Queue` object; internally in Artemis, when configured in the simple pattern, address `orders.jobs` and queue `orders.jobs` share the same name with routing type `ANYCAST`. It is precisely this identical naming that often leads learners to think address and queue are the same object.

Example of one address with two queues having **different** names:

```text
Address: orders.dispatch
  Routing type: ANYCAST
  ├── Queue: orders.standard
  └── Queue: orders.priority
```

If both queues are eligible to receive messages, sending `N` messages can place some in `orders.standard` and the rest in `orders.priority`. This is **queue-level balancing**, not creating two copies. Under normal conditions with no filters, Artemis uses round-robin across anycast queues; do not demand an exact 50/50 ratio under all operating conditions.

### Diagram with two anycast queues

```mermaid
flowchart TB
    P["Producer: 6 messages"] --> A["Address: orders.dispatch\nANYCAST"]
    A -->|"Selects only one queue each time"| Q1[("Queue: orders.standard")]
    A -->|"Selects only one queue each time"| Q2[("Queue: orders.priority")]
    Q1 --> C1["Consumer of standard"]
    Q2 --> C2["Consumer of priority"]
```

**Do not infer** that queue `orders.priority` will receive all priority orders just because its name contains "priority". If data-based routing is needed, configure a **queue filter**, separate addresses, or explicit targeted routing. Pure `ANYCAST` routing is not a rule engine based on queue names.

## 3. Configuring `broker.xml` for a single anycast queue

Basic production example: all workers read **the same queue**. Declare inside the `<addresses>` section of `broker.xml` (configuration snippet; not the entire file):

```xml
<addresses>
    <address name="orders.jobs">
        <anycast>
            <queue name="orders.jobs" durable="true"/>
        </anycast>
    </address>
</addresses>
```

Line-by-line meaning:

- `<address name="orders.jobs">` defines the **address** receiving messages.
- `<anycast>` declares that the nested queue receives under routing type `ANYCAST`.
- `<queue name="orders.jobs" durable="true"/>` defines a **durable queue**. A queue does not turn into a topic just because it has multiple consumers.
- Because the address has only **one anycast queue**, every anycast message successfully routed to this address goes into **that queue**; which consumer receives a given message next is a matter of dispatch.

If you want the broker **not to silently auto-create** another address/queue on a typo in code, configure a matching `address-settings` scope:

```xml
<address-settings>
    <address-setting match="orders.#">
        <auto-create-addresses>false</auto-create-addresses>
        <auto-create-queues>false</auto-create-queues>
    </address-setting>
</address-settings>
```

This snippet goes inside the appropriate `<address-settings>` section of the broker configuration. When auto-create is disabled, operators must pre-declare the required queues. Conversely, on a dev broker with auto-create enabled, calling JMS `createQueue()` or sending to a new address may cause resources to be auto-created by policy, hiding configuration errors.

**Distinguishing durability:** `durable="true"` describes the queue; whether messages survive a restart also depends on **persistent delivery**, the journal, and broker persistence/storage settings. Do not treat the word *anycast* as an "at-least-once" or "zero message loss" guarantee.

### 3.1. When should there be only one queue?

A single `orders.jobs` queue with multiple consumers is appropriate when:

- Each order only needs one worker to process it at a time.
- Workers are replicas of **the same business responsibility**.
- You want to monitor backlog, redelivery, and DLQ for a single shared work stream.
- You increase the number of consumers to increase parallel processing without adding queues or changing the producer.

For example, scaling from 2 to 8 consumers does not require changing `<anycast>` configuration: adding consumers on the existing queue suffices architecturally. Actual throughput also depends on message size, CPU, ack/commit, business processing, and broker resources.

## 4. One address with multiple anycast queues: select **one** queue, do not replicate

Artemis allows multiple anycast queues to bind to the same address:

```xml
<addresses>
    <address name="orders.dispatch">
        <anycast>
            <queue name="orders.lane.a" durable="true"/>
            <queue name="orders.lane.b" durable="true"/>
        </anycast>
    </address>
</addresses>
```

A producer sends messages to **address** `orders.dispatch`. If both queues are valid destinations without excluding filters, the broker distributes messages between them; **each message is placed in one queue**, for example:

| Message | Selected queue (illustrative example) | Copy in the other queue? |
| --- | --- | --- |
| `M1` | `orders.lane.a` | No |
| `M2` | `orders.lane.b` | No |
| `M3` | `orders.lane.a` | No |
| `M4` | `orders.lane.b` | No |
| `M5` | `orders.lane.a` | No |
| `M6` | `orders.lane.b` | No |

This table is an **idealized scenario without filters or topology changes**, not a guarantee that the broker will always split 50/50. Actual ordering also depends on available queues, configuration, and routing state at send time.

### Pitfall: a queue with no consumer can still receive messages

Suppose workers are only reading `orders.lane.a`, while `orders.lane.b` has **no consumer**. That is not an automatic reason for messages routed to B to shift to A. The broker can keep enqueuing to B, causing B to build a backlog while A sits idle.

Therefore, if the goal is simply *load sharing across identical worker replicas*, the **one queue + multiple consumers** model is usually clearer than **one address + multiple anycast queues**. Use multiple anycast queues only when you intentionally want separate backlogs or policies, or when queue selection genuinely fits the design.

### 4.1. Targeting a single queue via FQQN

Artemis supports **Fully Qualified Queue Name (FQQN)**:

```text
<address>::<queue>
```

Example:

```text
orders.dispatch::orders.lane.a
orders.dispatch::orders.lane.b
```

FQQN lets an Artemis client identify a **specific queue** under an address, useful when you need consumers per queue and queue names differ from the address name.

Example of creating a JMS destination for a **consumer** to read from lane A (FQQN syntax is Artemis-specific and not portable across all JMS providers):

```java
Queue laneA = context.createQueue("orders.dispatch::orders.lane.a");
JMSConsumer consumer = context.createConsumer(laneA);
Message message = consumer.receive(5000);
```

Do not think of FQQN as a new physical queue name being auto-created. It explicitly identifies an existing address and queue according to Artemis resolution rules. When you need to **send directly** to a specific queue, test FQQN support and routing options with your exact client/protocol/version, because differing from sending to a **shared address** can alter queue-balancing semantics.

## 5. Java JMS: producer and competing consumers on one queue

Example using **Jakarta Messaging** and the Artemis client. Two programs run in separate JVM processes connected to an Artemis broker listening on `tcp://localhost:61616`. The broker has `orders.jobs` configured with **one anycast queue of the same name** as in Section 3.

Illustrative Maven dependency from the Artemis 2.50.x line (verify version against your BOM or active release):

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.50.0</version>
</dependency>
```

Starting from Artemis **2.50.0**, the Maven `groupId` of Artemis modules moved to `org.apache.artemis`. For projects using `javax.jms`, choose the corresponding `artemis-jms-client` version and change imports; in this example all JMS interfaces belong to `jakarta.jms`.

Environment configuration for both programs:

```text
ARTEMIS_URL=tcp://localhost:61616
ARTEMIS_USER=orders_app
ARTEMIS_PASSWORD=<password managed via secret>
```

The password line is only a configuration placeholder: supply the real value via a secure environment; do not hardcode it into source code or commit it to a repository.

### 5.1. Producer sending to **address/queue** `orders.jobs`

File `OrdersProducer.java`:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class OrdersProducer {
    public static void main(String[] args) {
        String url = requiredEnv("ARTEMIS_URL");
        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            // Broker already declared address/queue orders.jobs as ANYCAST.
            Queue jobs = context.createQueue("orders.jobs");

            for (int i = 1; i <= 10; i++) {
                String orderId = "O-" + i;
                context.createProducer()
                       .setDeliveryMode(DeliveryMode.PERSISTENT)
                       .send(jobs, orderId);
                System.out.println("Sent " + orderId);
            }

            // Commit the send transaction; messages are now processed as committed by the broker.
            context.commit();
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }
}
```

Notes:

- `context.createQueue("orders.jobs")` obtains a **JMS destination object** on the client side; it does not mean a physical queue is always created if the broker has auto-create disabled.
- With a single anycast queue named `orders.jobs`, each valid `send` routes one message into this queue. Ten example messages represent **ten jobs**, not ten copies per worker.
- Using a transacted context and calling `commit()` finalizes the send. If the method fails before `commit()`, handle rollback and retries per business requirements. Persistent delivery mode requires the broker to be configured with proper persistence.
- Ways to avoid duplicate messages on producer retries (idempotency key, business ID) are handled at the business layer, not guaranteed by the routing type itself.

### 5.2. Worker creating a consumer on the **same queue**

File `OrdersWorker.java`:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class OrdersWorker {
    public static void main(String[] args) throws Exception {
        String workerName = args.length > 0 ? args[0] : "worker";
        String url = requiredEnv("ARTEMIS_URL");
        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue jobs = context.createQueue("orders.jobs");
            JMSConsumer consumer = context.createConsumer(jobs);

            while (true) {
                Message message = consumer.receive(10_000);
                if (message == null) {
                    // Timeout elapsed; worker can continue polling.
                    System.out.println(workerName + " is idle");
                    continue;
                }

                try {
                    String orderId = message.getBody(String.class);
                    processOrder(workerName, orderId);
                    context.commit(); // Ack message within transaction.
                } catch (Exception failure) {
                    context.rollback(); // Allow redelivery per broker policy.
                    System.err.println(
                            workerName + " failed: " + failure.getMessage());
                }
            }
        }
    }

    private static void processOrder(String worker, String orderId) {
        // Replace with business logic idempotent by orderId.
        System.out.println(worker + " processed " + orderId);
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }
}
```

Run **two instances** of `OrdersWorker` (for example with arguments `worker-a` and `worker-b`), then run the producer. The two workers are competing consumers on **one queue** `orders.jobs`. Each job is delivered to one worker at a time; which worker receives a specific message depends on dispatch, consumer credit, processing time, readiness, and broker policies. **Do not expect strict 1-to-1 alternation**.

The worker example runs an infinite loop to simulate a daemon; use Ctrl+C to stop the test. Production services require clean shutdown lifecycles, logging, metrics, and proper business error handling. The JMS transaction only protects receiving and acking in the broker; database updates in `processOrder` do not automatically join the same transaction unless a corresponding transaction/outbox mechanism is configured.

### 5.3. Verifying distribution without confusing it with retries

When both workers are running, after sending ten orders:

- The combined total of successfully processed jobs across both workers can be ten, **if there are no errors or resends**.
- One worker may receive more than the other; this is not necessarily an anycast bug.
- If a worker calls `rollback()`, **the same message** may be sent again. That is **redelivery**, not the producer publishing extra copies via multicast.
- If there are no consumers, messages wait in the queue; paging/quota/storage policies determine affected resources—it does not turn into a topic.

The right way to verify is **reconciling message ID/business ID, queue metrics, and transaction status**, not inferring from terminal log line counts alone.

## 6. Advanced lab: testing two anycast queues on the same address

Replace the `orders.jobs` config from the previous example with a **different** address model to avoid destination confusion:

```xml
<addresses>
    <address name="lab.dispatch">
        <anycast>
            <queue name="lab.queue.a" durable="true"/>
            <queue name="lab.queue.b" durable="true"/>
        </anycast>
    </address>
</addresses>
```

In Java, the producer still sends to **address** `lab.dispatch`:

```java
Queue addressDestination = context.createQueue("lab.dispatch");
for (int i = 1; i <= 12; i++) {
    context.createProducer().send(addressDestination, "TASK-" + i);
}
context.commit();
```

Now the two distinct physical queues can receive portions of the 12 messages. Use two consumers with FQQNs to verify:

```java
Queue queueA = context.createQueue("lab.dispatch::lab.queue.a");
Queue queueB = context.createQueue("lab.dispatch::lab.queue.b");

JMSConsumer a = context.createConsumer(queueA);
JMSConsumer b = context.createConsumer(queueB);

// Each consumer reads only the queue specified by FQQN.
// Use separate sessions/connections per consumer in real tests.
```

**Do not use a single `JMSContext` from multiple threads** for concurrent processing. Run the two consumers using separate contexts/processes in real load tests.

### Results to observe

1. The sum of messages added across the two queues approximately equals the number of successfully routed messages, not double. With 12 valid messages, no filters, and no extra sends, expect each message to enter **one** of the two queues.
2. If only A's consumer is running, messages routed to B **are not automatically picked up by consumer A**.
3. Start consumer B, and B's backlog begins draining.
4. When all consumers of a single work stream should share load, switch to **one queue + multiple consumers**; do not design multiple queues as a default substitute.
5. To split by attributes like `region`, `tenant`, or `priority`, choose an explicit routing strategy (queue filter, separate addresses, direct send via appropriate FQQN, or another routing mechanism). The queue name `lab.queue.b` does not automatically determine message content.

### When queues have filters

Artemis allows attaching filters to queues in configuration. Example routing messages by a producer-supplied property:

```xml
<addresses>
    <address name="orders.by-region">
        <anycast>
            <queue name="orders.vn" durable="true">
                <filter string="region = 'VN'"/>
            </queue>
            <queue name="orders.sg" durable="true">
                <filter string="region = 'SG'"/>
            </queue>
        </anycast>
    </address>
</addresses>
```

The producer attaches the property before sending:

```java
import jakarta.jms.TextMessage;

Queue destination = context.createQueue("orders.by-region");
TextMessage order = context.createTextMessage("ORDER-1001");
order.setStringProperty("region", "VN");
context.createProducer().send(destination, order);
context.commit();
```

With **mutually exclusive** filters like above, only the queue matching `region` is an eligible target. Cases where no queue matches must be handled via no-route/DLQ policies or producer validation; do not assume the broker will auto-create a new queue, nor assume the message stays stored on the address.

**Warning:** If two filters can match simultaneously, `ANYCAST` still chooses **one matching queue** rather than sending a copy to both. If business requirements demand both subscribers receive the event, use `MULTICAST` with a separate queue per subscription.

## 7. Distinguishing routing type and JMS destination when an address supports both

Artemis can configure an address containing both anycast and multicast. This easily causes surprises if a producer sends via a client/protocol that does not specify routing type explicitly.

Illustrative example:

```xml
<addresses>
    <address name="events.orders">
        <anycast>
            <queue name="events.orders.work"/>
        </anycast>
        <multicast>
            <queue name="events.orders.audit"/>
        </multicast>
    </address>
</addresses>
```

- **Anycast path:** messages of type `ANYCAST` go into an anycast queue, such as `events.orders.work`.
- **Multicast path:** messages of type `MULTICAST` are sent to matching multicast queues, such as `events.orders.audit`.
- With some **Core/AMQP** send paths that do not set routing type explicitly on an address supporting both, Artemis may apply default routing to both queue types. Check the exact client protocol and configuration instead of assuming any message goes only one-to-one.
- With JMS, creating a `Queue` vs. `Topic` destination reflects the application's send intent; ensure destination names and routing paths are mapped properly on Artemis.

When using the **Artemis Core API**, an application can specify `RoutingType.ANYCAST` when creating a message:

```java
// Illustrative snippet using Artemis Core Client (not JMS).
import org.apache.activemq.artemis.api.core.RoutingType;

// On a Core ClientMessage created via ClientSession:
coreMessage.setRoutingType(RoutingType.ANYCAST);
// Send coreMessage to the address intended for ANYCAST.
```

Do not insert this call into JMS `jakarta.jms.Message` code because they are **two different APIs**. Broker routing configuration and the client's routing type setting must align to observe consistent results.

## 8. Anycast does not replace acknowledgment, transactions, and DLQ

A message routed into a queue does not equate to successful business processing. The typical lifecycle is:

```mermaid
flowchart LR
    P["Producer"] -->|"Send"| A["ANYCAST address"]
    A -->|"Route to one queue"| Q[("Queue")]
    Q -->|"Deliver"| C["Consumer"]
    C -->|"Commit / Ack"| OK["Done"]
    C -->|"Rollback / Nack / Disconnect"| R["Redelivery policy"]
    R -->|"Retry"| Q
    R -->|"Limit exceeded"| D[("DLQ")]
```

Example `address-settings` snippet to control **what happens when consumer processing fails**, without changing the nature of `ANYCAST`:

```xml
<address-settings>
    <address-setting match="orders.#">
        <dead-letter-address>DLQ</dead-letter-address>
        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>1000</redelivery-delay>
    </address-setting>
</address-settings>
```

For dead-lettering to work as expected, operators must ensure the `DLQ` address/queue is declared or the broker is configured to create corresponding dead-letter resources with sufficient permissions and storage. The snippet above **does not** by itself define the entire DLQ infrastructure.

Several scenarios:

- **Consumer crashes before ack:** the message can be redelivered to another consumer **on the same queue** when the broker detects the lost connection and redelivery conditions are met.
- **One anycast queue has no consumer:** messages remain in that queue; there is no general rule "push to another anycast queue that has consumers".
- **Business logic commits DB then crashes before JMS commit:** reprocessing can occur; idempotency or an outbox/transaction strategy is required for external systems.
- **Multiple producer retries with the same business ID:** the broker may accept new messages without proper duplicate detection/idempotency; `ANYCAST` does not deduplicate business messages.
- **Message groups (`JMSXGroupID`):** help route related message sequences to one consumer within **a single queue** per provider mechanics. When splitting across **multiple anycast queues**, do not assume all messages with the same group always land in one queue just from that property; design routing to preserve affinity upfront.

## 9. Verifying routing and operations

Before investigating Java logic, verify three independent layers:

| Layer | What to observe | Question |
| --- | --- | --- |
| **Address** | Routing types, bound queue count, messages sent/routed/unrouted | Did the producer send to the right address, and is there a matching ANYCAST queue? |
| **Queue** | Message count, messages added/acknowledged, delivering count, consumer count | Which queue did messages enter, where is the backlog, are consumers attached? |
| **Consumer** | Connection state, session/transaction, selector/filter, redelivery count | Is the consumer reading the right queue and committing/acking properly? |

Observation sources include **Artemis web console/JMX**, the management API, and Artemis queue management commands for your version. When inspecting metrics, record the timestamp as well because messages actively being delivered, acknowledged, or redelivered continually change counters.

### Diagnosing typical failures

| Symptom | Causes to consider | Verification steps |
| --- | --- | --- |
| Producer send "succeeds", worker sees nothing | Different address, unbound queue, mismatched routing type, or unexpected auto-create | Check `address → queue` bindings and actual routing type |
| One queue has multiple consumers yet only one worker is busy | Other consumers not started, lack credit, selector mismatch, faster worker, or grouping | Check consumer count, delivering count, selector, and flow control |
| Two anycast queues each receive only a subset of messages | This is ANYCAST's **one-queue** selection behavior | If every subscriber must receive all, see MULTICAST |
| Queue B builds backlog even though queue A has idle workers | Queue B has no consumers yet still receives routed messages | Add consumer on B or redesign around one shared queue |
| Every worker receives the same event as a copy | Producer may be using MULTICAST, multiple subscription queues, or duplicate retries/sends | Check routing type, message ID/business ID, and queue bindings |
| Queue spontaneously appears with strange name | Auto-create address/queue enabled and client sent to new name | Check address-settings and JMS destination names |
| Message lands in right queue but is received repeatedly | Transaction rollback, consumer disconnect, redelivery, or producer retry | Check delivery count, ack/commit, and idempotency |
| Routed to wrong region queue | Non-matching/overlapping filters, producer missing property | Check message properties, queue filters, and no-route policy |
| Message moved to DLQ | Max delivery attempts exceeded or error policy | Check original address/queue and redelivery history |

### Quotas, security, and naming

- **Security:** Distinguish `send` permission on an address from `consume` permission on a queue; multiple queues under one address may require granular permissions matching Artemis's security structure. Do not use an admin account for all applications.
- **Auto-create:** In strictly governed environments, consider disabling auto-create and declaring bindings explicitly to prevent typoed queues from silently spawning.
- **Paging/storage:** Anycast picking one queue does not mean the broker cannot fill disk or memory. Check paging/flow-control and journal sizing against load.
- **Address naming:** Choose names reflecting responsibility, e.g., `orders.jobs` for competing-consumer tasks, `orders.by-region` when filtered; do not use queue names as a substitute for routing configuration.

## 10. Hands-on lab with verification criteria

**Environment:** a test Artemis broker with `broker.xml` config access and queue inspection tools, two Java processes with the Artemis client and authorized credentials. Do not use production queues.

### Part A — One queue, multiple consumers

1. Declare address and queue `orders.jobs` as `ANYCAST` per Section 3.
2. Start two `OrdersWorker` instances, then run `OrdersProducer` to send 10 messages.
3. Log `orderId` and worker name. Reconcile total jobs processed; do not assume each worker gets exactly 5 messages.
4. Stop one worker and send 10 more messages. Confirm the remaining worker continues draining the **shared** queue.
5. Simulate one rollback in a worker and observe redelivery of **the same message**. Explain why this is not `MULTICAST` fan-out.

### Part B — Two queues on one anycast address

1. Create `lab.dispatch` with `lab.queue.a` and `lab.queue.b` per Section 6.
2. Send 12 messages to `lab.dispatch` using a JMS producer.
3. Observe `messagesAdded` on both queues. Verify total routed messages equal 12 (assuming no extra sends, filters, or alternate routes).
4. Stop consumer B while leaving A running; verify backlog on B can grow even while A is idle.
5. Use FQQN to create consumers reading A and B separately. Explain why `lab.dispatch::lab.queue.a` differs from `lab.dispatch`.

### Part C — Filters and routing type

1. Configure `orders.by-region` with two queues filtered by `region`.
2. Send messages with `region=VN` and `region=SG`; observe each message entering its corresponding queue.
3. Send a message missing the `region` property. Observe the outcome under the actual no-route policy without guessing the target queue.
4. Create an address supporting both `ANYCAST` and `MULTICAST` to observe which routing type clients send. Compare routing paths of JMS Queue vs. JMS Topic.

### Self-check questions

1. **How many matching queues does Anycast send one message to?** — One.
2. **If one queue has three consumers, will one message be processed by all three?** — No; normally a message is delivered to one consumer at a time, and may be redelivered if not successfully acked.
3. **If one address has two anycast queues, does each queue receive every message?** — No; that pattern splits messages across the queues.
4. **Queue B has no consumers, A has two consumers: does B automatically push messages to A?** — There is no such guarantee; messages can accumulate as backlog in B.
5. **What does `address::queue` mean?** — Artemis's FQQN syntax to explicitly specify a queue under an address.
6. **If independent subscribers all need every event, which routing type should be used?** — `MULTICAST` and corresponding queues/subscriptions.
7. **Does `ANYCAST` automatically guarantee "exactly once"?** — No. Ack, transactions, retries, duplicate detection, and idempotency must be addressed.
8. **To add workers, should you add anycast queues or consumers?** — For a standard load-sharing work stream, add **consumers on one queue**.

## 11. Checklist when designing anycast routing

- [ ] Distinguished the roles of address and queue, even if they share a name.
- [ ] Chosen `ANYCAST` because you want **each message in one queue**, not broadcast.
- [ ] Clarified whether you are balancing **across queues** or **across consumers of one queue**.
- [ ] Considered **one queue + multiple consumers** if only scaling identical worker replicas.
- [ ] Declared queue bindings in `broker.xml` or clearly understood the auto-create policy.
- [ ] When using multiple queues, defined queue filters, FQQN, idle-queue handling, and no-route handling.
- [ ] If the address supports both anycast and multicast, verified the actual routing type sent by clients.
- [ ] Tested message delivery, ack/commit, redelivery, DLQ, and idempotency.
- [ ] Monitored address routed/unrouted metrics, queue message count, and consumer count.
- [ ] Configured security, persistence, quotas, and paging appropriate for real load.

## References

- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): address/queue model and routing types.
- [Apache ActiveMQ Artemis — Configuring the Broker](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): `broker.xml` organization.
- [Apache ActiveMQ Artemis — Queue Attributes](https://artemis.apache.org/components/artemis/documentation/latest/queue-attributes.html): queue properties and filters.
- [Apache ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): auto-create, redelivery, DLQ, and policies.
- [Apache ActiveMQ Artemis — JMS API](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): JMS mapping and client usage.
- [Apache ActiveMQ Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): managing and observing queues/addresses.
