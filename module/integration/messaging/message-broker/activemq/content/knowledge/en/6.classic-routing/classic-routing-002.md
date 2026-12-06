# Destination policies and name-based policy matching

> **Chapter:** Classic Routing  
> **Scope:** Apache ActiveMQ **Classic**, focusing on `destinationPolicy`, `policyMap`, and `policyEntry` in `activemq.xml`. This lesson uses **Classic** wildcard syntax and Java JMS examples; do not apply this configuration verbatim to ActiveMQ Artemis.

## 1. Problem: one broker, each destination needs different policies

Suppose an order processing system uses ActiveMQ Classic. Producers send work into JMS queues:

- `ORDERS.NORMAL`: normal orders, high traffic.
- `ORDERS.HIGH`: priority orders, needing a dedicated memory limit so no single queue consumes too many resources.
- `ORDERS.RETRY.PAYMENT`: payment tasks requiring retry.
- `AUDIT.LOG`: task audit logging, outside the `ORDERS` group.

The application also publishes events to the JMS topic `EVENTS.ORDER.CREATED`.

These destinations share the same broker but have different load characteristics. ActiveMQ Classic lets you **assign configuration by destination type and destination name** using a set of `policyEntry` rules. For example, all queues receive a baseline memory limit, queues prefixed with `ORDERS.` receive their own policy, and `ORDERS.HIGH` is handled even more specifically.

Key point: **a destination policy determines what configuration the broker applies to an already-chosen destination; it does not determine which destination a producer sends a message to.** The producer must still send to the appropriate queue/topic name. Declaring a policy for `ORDERS.>` does not automatically create the `ORDERS.HIGH` queue, does not redirect messages, and does not perform fan-out.

After this lesson, you should be able to:

1. Read the `destinationPolicy → policyMap → policyEntries → policyEntry` structure.
2. Accurately explain `queue`, `topic`, the dot `.`, `*`, and `>` in policy name matching.
3. Find the most specific matching policy when a name matches multiple rules.
4. Predict **non-matching** cases, case mismatches, and queue-versus-topic confusion.
5. Recognize why a more specific policy **does not automatically inherit** all attributes from a broader policy.
6. Write a JMS test to create differently named destinations and verify the effective configuration.

## 2. Destinations in Classic and where policies sit

In JMS, `Destination` is an abstract interface; the two commonly used types are:

- `Queue`: each message is processed by one of the competing consumers reading the same queue.
- `Topic`: messages are delivered to matching subscriptions on the topic.

ActiveMQ Classic manages queues and topics by **physical destination name**. Two names with identical character strings but different types are still two separate destinations:

~~~text
JMS Queue: ORDERS.NORMAL
JMS Topic: ORDERS.NORMAL
~~~

A `policyEntry queue="ORDERS.NORMAL"` applies to the **queue** of that name; it does not simultaneously apply to a **topic** with the same name. To configure a topic, you must have a matching `policyEntry topic="..."` or rely on topic defaults.

A `policyEntry` describes destination management parameters, for example:

| Behavior group | Common Classic attribute or element | General meaning |
|---|---|---|
| Memory usage | `memoryLimit` | Caps the destination's memory usage within the broker's overall usage budget |
| Producer throttling | `producerFlowControl` | Allows the broker to apply backpressure under resource-shortage conditions |
| Paging/dispatch | `maxPageSize` and related policies | Adjusts how many messages are brought into processing/dispatch per mechanism |
| Prefetch | `queuePrefetch`, `topicPrefetch`, or client config | Affects how many messages a consumer can be pre-dispatched; check client precedence |
| Expired/failed messages | `expireMessagesPeriod`, `deadLetterStrategy` | Controls expiration scanning or DLQ selection per policy |
| Subscriptions/slow consumers | Pending-message/slow-consumer policies | Helps manage backlogs and slow subscribers, with distinct queue/topic semantics |

Supported attributes and default values may differ across **ActiveMQ Classic versions**. This lesson uses `memoryLimit` and `producerFlowControl` to explain **name matching**; actual tuning must reference the exact Classic version running.

### 2.1. Mechanism seen from the broker

~~~mermaid
flowchart TD
    A["Producer/consumer uses JMS Destination"] --> B["Broker identifies type and physical name"]
    B --> C{"Queue or topic?"}
    C -->|Queue| D["Evaluate policyEntry queue=... rules"]
    C -->|Topic| E["Evaluate policyEntry topic=... rules"]
    D --> F["Match name by exact / wildcard"]
    E --> F
    F --> G{"Matching policy found?"}
    G -->|Yes| H["Select most specific matching policy"]
    G -->|No| I["Use broker default behavior"]
    H --> J["Destination operates under selected policy"]
    I --> J
~~~

This is a mental model for **destination configuration**. It does not describe per-message routing: once a destination is configured, the broker handles send, enqueue, dispatch, acknowledgment, and persistence via separate mechanisms.

## 3. `destinationPolicy` configuration structure

In an ActiveMQ Classic distribution using Spring/XBean XML, the elements below usually sit **inside the `broker` element** of `conf/activemq.xml`:

~~~xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <!-- Policy for all queues -->
      <policyEntry queue=">"
                   producerFlowControl="true"
                   memoryLimit="32mb"/>

      <!-- Policy for hierarchical ORDERS queue group -->
      <policyEntry queue="ORDERS.>"
                   producerFlowControl="true"
                   memoryLimit="64mb"/>

      <!-- Dedicated policy for ORDERS.HIGH queue -->
      <policyEntry queue="ORDERS.HIGH"
                   producerFlowControl="true"
                   memoryLimit="16mb"/>

      <!-- Policy for event topics -->
      <policyEntry topic="EVENTS.>"
                   producerFlowControl="true"
                   memoryLimit="8mb"/>
    </policyEntries>
  </policyMap>
</destinationPolicy>
~~~

This is a **configuration snippet**, not a complete runnable `activemq.xml` file. It assumes the broker already has a valid XML/XBean skeleton, transport connectors, persistence, and appropriate system resources. `memoryLimit` uses Classic-supported size syntax such as `32mb`.

Separating the role of each layer:

- `destinationPolicy`: attaches the broker's policy set to destinations.
- `policyMap`: lookup structure selecting a policy for a destination.
- `policyEntries`: collection of rules with name-matching patterns.
- `policyEntry`: **one complete configuration** for a destination type and name pattern.

From the XML snippet above, `ORDERS.HIGH` and `ORDERS.NORMAL` are both queues under the same prefix group, yet they do not necessarily receive the same `memoryLimit`.

### 3.1. A policy is not a destination

This snippet:

~~~xml
<policyEntry queue="ORDERS.>" memoryLimit="64mb"/>
~~~

means: “for a **queue** whose name matches the pattern `ORDERS.>`, use this configuration if it is the selected entry”. It **does not mean**:

- Create a queue named `ORDERS.>` and store all `ORDERS.NORMAL` messages in it.
- Route `ORDERS.NORMAL` messages to `ORDERS.HIGH`.
- Create topics or subscriptions for every suffix.
- Pre-create all future queues matching the pattern.

Wildcard names in policies are **matching patterns**, whereas the queues/topics used by JMS clients remain real destinations with concrete names.

## 4. ActiveMQ Classic naming grammar and wildcards

ActiveMQ Classic uses dots `.` to split a destination name into segments. For example:

~~~text
ORDERS.RETRY.PAYMENT

ORDERS  |  RETRY  |  PAYMENT
segment1   segment2   segment3
~~~

Common patterns:

| Pattern | Meaning | Matching examples | Non-matching examples |
|---|---|---|---|
| `queue="ORDERS.HIGH"` | Exact name match | Queue `ORDERS.HIGH` | `ORDERS.NORMAL` |
| `queue=">"` | Broad wildcard for all queue names | `AUDIT.LOG`, `ORDERS.HIGH` | Topic of the same name |
| `queue="ORDERS.>"` | Queues having name parts following the `ORDERS.` prefix | `ORDERS.NORMAL`, `ORDERS.RETRY.PAYMENT` | `AUDIT.LOG` |
| `queue="ORDERS.*"` | One segment immediately after `ORDERS` | `ORDERS.NORMAL`, `ORDERS.HIGH` | `ORDERS.RETRY.PAYMENT` |
| `queue="PAYMENTS.*.RETRY"` | Exactly one segment at the `*` position | `PAYMENTS.EU.RETRY` | `PAYMENTS.EU.SEPA.RETRY` |
| `queue="Consumer.*.VirtualTopic.>"` | One consumer-group segment, followed by the event suffix | `Consumer.Billing.VirtualTopic.OrderCreated` | `Consumer.Billing.Team.VirtualTopic.OrderCreated` |
| `topic="EVENTS.>"` | Topics with hierarchical prefix `EVENTS.` | `EVENTS.ORDER.CREATED` | Queue `EVENTS.ORDER.CREATED` |

Key rules:

1. **`*` matches exactly one segment** (delimited by dots). It does not swallow multiple hierarchy levels.
2. **`>` matches multi-level trailing name parts**, typically used at the end of a pattern. `queue=">"` is the catch-all queue pattern.
3. **`queue=` and `topic=` are two separate matching domains**. There is no automatic conversion between topics and queues in policies.
4. **Names are case-sensitive**. `ORDERS.HIGH` differs from `orders.high`.
5. **Dots have structural meaning** with wildcards. `ORDERS.*` is not equivalent to a string search like “starts with ORDERS”.
6. For a **name equal to just the prefix with no trailing segment** (for example a queue simply named `ORDERS`), declare/test it explicitly rather than assuming from `ORDERS.>`; the clearest convention in examples is using suffixed names such as `ORDERS.NORMAL`.

**Do not use wildcards in actual queue names just to “inherit configuration”.** Apps send to `ORDERS.NORMAL`, not to a “wildcard queue” `ORDERS.>`. On the consumer side, Classic also supports wildcard subscriptions, which is a **different use case** from wildcards in `policyEntry`.

### 4.1. Example of reading patterns by splitting segments

Consider two patterns:

~~~text
queue="PAYMENTS.*.RETRY"
queue="PAYMENTS.>"
~~~

And the queues:

~~~text
PAYMENTS.EU.RETRY
PAYMENTS.ASIA.RETRY
PAYMENTS.EU.SEPA.RETRY
~~~

The first pattern matches only the first two names (exactly three segments); the second pattern matches all three because the part after `PAYMENTS.` varies in depth.

This yields a useful naming rule: **segment conventions are part of policy design**. If developers freely name queues `PAYMENTS_EU_RETRY`, `payments.eu.retry`, and `PAYMENTS.EU.RETRY`, they will not match identically.

## 5. When multiple `policyEntry` rules match: specificity wins

A destination can match multiple patterns in `policyMap`. With the configuration in section 3, queue `ORDERS.HIGH` matches all of:

~~~text
queue=">"
queue="ORDERS.>"
queue="ORDERS.HIGH"
~~~

These patterns have clear levels of specificity: an **exact** name entry is the most specific choice; the prefix pattern `ORDERS.>` is more specific than the global wildcard `>`.

Lookup table for the **configuration declared in section 3**:

| Actual destination | Matching entries | Selected policy | `memoryLimit` |
|---|---|---|---|
| Queue `ORDERS.HIGH` | `>`, `ORDERS.>`, `ORDERS.HIGH` | `queue="ORDERS.HIGH"` | `16mb` |
| Queue `ORDERS.NORMAL` | `>`, `ORDERS.>` | `queue="ORDERS.>"` | `64mb` |
| Queue `ORDERS.RETRY.PAYMENT` | `>`, `ORDERS.>` | `queue="ORDERS.>"` | `64mb` |
| Queue `AUDIT.LOG` | `>` | `queue=">"` | `32mb` |
| Queue `EVENTS.ORDER.CREATED` | `>` | `queue=">"` | `32mb` |
| Topic `EVENTS.ORDER.CREATED` | `topic="EVENTS.>"` | `topic="EVENTS.>"` | `8mb` |
| Topic `ORDERS.NORMAL` | No matching topic entry | Broker default | Does not take `64mb` from queue policy |
| Queue `orders.high` | `>` | `queue=">"` | `32mb` |

**Note on XML ordering:** do not assume “whichever entry is written last wins”. The right way to reason is to check destination type and pattern specificity. For overlapping patterns that **do not have a clear subset relationship**, such as two wildcards constraining different segments, never rely on intuition or order in `policyEntries`: eliminate ambiguity by design, or test on the exact Classic version in use.

### 5.1. Tricky case: two crossing wildcards

Suppose you have:

~~~xml
<policyEntry queue="ORDERS.*.RETRY" memoryLimit="32mb"/>
<policyEntry queue="ORDERS.EU.>"    memoryLimit="48mb"/>
~~~

Queue `ORDERS.EU.RETRY` matches **both**. The two policies describe two different classification dimensions: one targets RETRY state, the other targets the EU region. This kind of configuration is hard to read and prone to unexpected results when editing policies or upgrading versions.

To clarify intent, add an exact-match entry:

~~~xml
<policyEntry queue="ORDERS.EU.RETRY" memoryLimit="24mb"/>
~~~

or revise naming conventions / split policies so groups no longer overlap. When modifying this in a real configuration, keep existing active entries intact and test the effective policy state. **Relying solely on valid XML is not enough.**

### 5.2. No cumulative merging of all attributes across three entries

Suppose:

~~~xml
<policyEntry queue=">" producerFlowControl="true"
             memoryLimit="32mb"/>

<policyEntry queue="ORDERS.>" memoryLimit="64mb"/>
~~~

For queue `ORDERS.NORMAL`, the more specific policy for `ORDERS.>` is chosen. **Do not automatically assume** the effective configuration is `memoryLimit="64mb"` from the second entry plus `producerFlowControl="true"` inherited from the first. A specific `PolicyEntry` is a separate configuration object, and unspecified attributes follow the entry type's defaults/initialization in the current version.

If you need to guarantee `producerFlowControl="true"` for the `ORDERS.>` group, declare it directly on that entry:

~~~xml
<policyEntry queue="ORDERS.>"
             memoryLimit="64mb"
             producerFlowControl="true"/>
~~~

This is an important distinction between **selecting one policy** and **CSS-style inheritance**. Never design policies assuming every attribute from a broad entry merges into a narrower entry.

## 6. How does the selected policy affect runtime?

This lesson selects only two parameters to stay focused on name matching.

### 6.1. `memoryLimit` is a per-destination memory usage limit

Setting `memoryLimit="16mb"` for `ORDERS.HIGH` controls this destination's share of memory inside Classic's resource management system. It is **not**:

- A maximum size limit of 16 MB for **one** message.
- A 16 MB limit on KahaDB file size on disk.
- A guarantee that total broker RAM equals the sum of `memoryLimit` across all queues.
- A guarantee that messages will be deleted when the backlog exceeds 16 MB.

Classic also enforces global limits via `systemUsage`, cursors/persistence, store usage, and flow control policies. When a destination begins running low on resources, exact behavior depends on **message type, persistence, memory/store usage, and producer policy**.

### 6.2. `producerFlowControl` relates to backpressure

When resource pressure rises, `producerFlowControl="true"` lets Classic's flow control mechanism throttle producers in appropriate scenarios. A producer may block or receive an error/timeout signal depending on transport, message type, and client/broker options.

**Do not** test by sending a single small message and concluding `producerFlowControl` does not work. You need sufficient load, a slow or paused consumer, and simultaneous observation of store and memory usage.

**Do not** disable flow control just so producers “do not block” without designing disk limits, backlog limits, and a recovery path. Allowing producers to send faster than consumers over long periods pushes the backlog somewhere else.

### 6.3. Same queue name, which group does it belong to?

Suppose Java code creates:

~~~java
Queue target = session.createQueue("ORDERS.HIGH");
producer.send(target, message);
~~~

The broker selects the policy for queue `ORDERS.HIGH`, based on **Queue type** and **physical name**. `JMSPriority`, `JMSCorrelationID`, or a consumer's message selector do not make the broker switch to `queue="ORDERS.NORMAL"`. Those fields govern message delivery/consumption, not name-based `policyEntry` matching.

Likewise, two different producers sending to `ORDERS.HIGH` share that destination's policy; policies are not selected per producer user ID. Send/receive permissions must be configured via **security/authorization**, which is a separate mechanism.

## 7. Common Classic case: Virtual Topics and consumer-group queue names

**Virtual Topics** are a well-known ActiveMQ Classic feature: producers send to a logical topic, while consumer groups read from queues by naming convention. For example:

~~~text
Producer sends to topic:
  VirtualTopic.OrderCreated

Billing reads queue:
  Consumer.Billing.VirtualTopic.OrderCreated

Email reads queue:
  Consumer.Email.VirtualTopic.OrderCreated
~~~

If the goal is to apply a memory policy to Virtual Topic **consumer-group queues**, you must match the **queue name**:

~~~xml
<policyEntry queue="Consumer.*.VirtualTopic.>"
             memoryLimit="48mb"
             producerFlowControl="true"/>
~~~

Explanation:

- `Consumer` is the fixed first segment.
- `*` is a single group name such as `Billing` or `Email`.
- `VirtualTopic` is the next fixed segment.
- `>` covers the trailing event name.

This policy matches queues `Consumer.Billing.VirtualTopic.OrderCreated` and `Consumer.Email.VirtualTopic.OrderCreated`. It does not apply directly to the producer topic `VirtualTopic.OrderCreated`, because that is a **Topic** whereas the entry specifies `queue`.

If you also need a policy for the **producer topic**, write a separate entry:

~~~xml
<policyEntry topic="VirtualTopic.>"
             memoryLimit="16mb"
             producerFlowControl="true"/>
~~~

**A very common mistake:** configuring only `topic="VirtualTopic.>"` and expecting `Consumer.Billing.VirtualTopic.*` queues to be capped by the same parameters. Those are two different destination types. Backlogs often accumulate primarily in consumer-group queues, so those queues must be governed explicitly.

Also distinguish **policy name matching** from **Virtual Topic routing rules**. Entry `Consumer.*.VirtualTopic.>` only selects configuration for queues already created/managed by the broker; it does not enable Virtual Topics or auto-create consumer groups.

## 8. How policy changes affect DLQs, subscriptions, and prefetch

These features can be controlled via `policyEntry`, but **the focus in this lesson remains name matching**.

### 8.1. A DLQ is a separate destination with its own name

Suppose queue `ORDERS.HIGH` has a dead-letter policy moving unprocessable messages to `DLQ.ORDERS.HIGH`. Once a message is in the DLQ, that is **a different queue**.

- `queue="ORDERS.>"` matches `ORDERS.HIGH`.
- `queue="ORDERS.>"` **does not match** `DLQ.ORDERS.HIGH`.
- `queue="DLQ.>"` is a pattern that can match this DLQ.
- `queue=">"` can still act as the fallback policy for the DLQ if no more specific entry matches.

Example of an entry for **source queues**, using Classic's per-queue DLQ strategy:

~~~xml
<policyEntry queue="ORDERS.>"
             producerFlowControl="true"
             memoryLimit="64mb">
  <deadLetterStrategy>
    <individualDeadLetterStrategy
        queuePrefix="DLQ."
        useQueueForQueueMessages="true"/>
  </deadLetterStrategy>
</policyEntry>
~~~

This example **replaces** the `queue="ORDERS.>"` entry from section 3 rather than adding two parallel entries with the same pattern. If a more specific entry `queue="ORDERS.HIGH"` also exists in the configuration, inspect/declare `deadLetterStrategy` on that specific entry according to business needs: **do not assume the `<deadLetterStrategy>` element from `ORDERS.>` will automatically carry over**.

Classic's retry/redelivery behavior also depends on the ActiveMQ client and other options; setting a DLQ strategy alone does not specify the full retry count.

### 8.2. Durable topic subscribers and topic policies

A topic with multiple durable subscribers is still a **topic destination** when evaluating `topic="EVENTS.>"`. However, pending-message cursors, per-subscription backlogs, and durable subscription behavior have their own characteristics; do not infer them from a queue named `EVENTS.ORDER.CREATED`.

If you want to manage backlogs independently using consumer-group queues, Classic Virtual Topics are a design worth considering, though not an automatic drop-in replacement for durable subscriptions. In either design, **the target of the policy** must be clearly identified as a topic or a queue.

### 8.3. Client destination options differ from broker destination policies

The ActiveMQ Classic Java client supports certain **destination options** embedded in the destination name, for example:

~~~java
Queue queue = session.createQueue(
        "ORDERS.HIGH?consumer.prefetchSize=20");
~~~

In Classic clients supporting this syntax, `?consumer.prefetchSize=20` is a client-side consumer/destination option, **not** a new entry declaration in `policyMap`. Such options can interact with prefetch defined by broker policies/defaults; check precedence and the exact client library used.

Do not put `?consumer.prefetchSize=20` into `policyEntry queue="..."` to try to match the queue: the policy must target the physical name `ORDERS.HIGH`.

## 9. Java JMS example to verify queue and topic names

The program below uses **ActiveMQ Classic 5.x with the traditional `org.apache.activemq:activemq-client` and the `javax.jms` API**. It sends messages to **create/use destinations with concrete names**, so you can cross-check the broker console/JMX against the table in section 5. For Classic versions or clients using the `jakarta.jms` namespace, choose matching dependencies/imports; do not mix the two namespaces.

**Setup:** a Classic broker running at `tcp://localhost:61616`; the policy configuration from section 3 loaded; user `app` has permission to send to the test queues/topics. Passwords in code are lab values only, never for production.

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Destination;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicDestinationPolicyProbe {
    public static void main(String[] args) throws JMSException {
        if (args.length != 2 ||
                (!"queue".equals(args[0]) && !"topic".equals(args[0]))) {
            throw new IllegalArgumentException(
                    "Usage: java ClassicDestinationPolicyProbe "
                  + "<queue|topic> <destinationName>");
        }

        String type = args[0];
        String name = args[1];

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            // Producer can send without connection.start():
            // start() starts delivery to consumers.
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Destination destination = "queue".equals(type)
                        ? session.createQueue(name)
                        : session.createTopic(name);

                MessageProducer producer =
                        session.createProducer(destination);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    for (int i = 1; i <= 3; i++) {
                        TextMessage message = session.createTextMessage(
                                "probe=" + name + "; seq=" + i);
                        message.setStringProperty("testRun", "policy-demo");
                        producer.send(message);
                    }

                    System.out.println("Sent 3 messages to "
                            + type + ":" + name);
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
~~~

Example invocations **after building with compatible Classic/JMS dependencies**:

~~~text
java ClassicDestinationPolicyProbe queue ORDERS.NORMAL
java ClassicDestinationPolicyProbe queue ORDERS.HIGH
java ClassicDestinationPolicyProbe queue AUDIT.LOG
java ClassicDestinationPolicyProbe topic EVENTS.ORDER.CREATED
java ClassicDestinationPolicyProbe topic ORDERS.NORMAL
~~~

Depending on your build system, the actual command requires a classpath containing the application and JMS/ActiveMQ client. The command lines above illustrate **arguments**, not a replacement for Maven/Gradle or classpath configuration.

Observe the following points:

1. `Queue ORDERS.NORMAL` and `Topic ORDERS.NORMAL` are two destinations of different types.
2. `ORDERS.HIGH` must be checked under Queues; the exact entry has the highest specificity in section 3's configuration.
3. `AUDIT.LOG` does not start with `ORDERS.`, so it only receives the broad queue entry `>`.
4. Topic `EVENTS.ORDER.CREATED` is matched by `topic="EVENTS.>"`.
5. Topic `ORDERS.NORMAL` **does not** take `memoryLimit="64mb"` from `queue="ORDERS.>"`.

**Important limitation:** sending three small messages successfully **does not directly prove** that limits or flow control are enforced; it only creates/touches destinations with the expected names. You must inspect runtime configuration via JMX/Web Console or generate controlled load to verify the active policy.

### 9.1. When you also need to verify the consumer

A JMS queue consumer can be written concisely as follows; the snippet assumes a valid `Connection connection` and `Session session` already exist:

~~~java
// Create consumer on a concrete queue; do not use a wildcard policy name.
javax.jms.Queue queue = session.createQueue("ORDERS.HIGH");
javax.jms.MessageConsumer consumer = session.createConsumer(queue);
try {
    connection.start();
    javax.jms.Message received = consumer.receive(5_000L);
    if (received != null) {
        process(received);      // Business logic must support idempotency.
        received.acknowledge(); // Used when session is CLIENT_ACKNOWLEDGE.
    }
} finally {
    consumer.close();
}
~~~

This snippet is **illustrative only**; do not place it in the producer's `AUTO_ACKNOWLEDGE` session if you want manual ACK control. With `CLIENT_ACKNOWLEDGE`, `acknowledge()` is session-scoped per JMS, not necessarily acknowledging only that single message. In policy verification tests, **the consumer does not change which entry is selected by queue name**.

## 10. Procedure to verify a policy is actually applied

Reading XML alone is not enough, especially when brokers run custom configurations or multiple instances. You can verify using the following procedure.

### Step 1 — Identify the broker and configuration file

Record the Classic version, config/broker instance directory, broker name, port, and startup method. Confirm the running process actually uses the `activemq.xml` containing the modified `destinationPolicy`.

Do not edit an `activemq.xml` inside a package or development folder and assume the production instance uses that copy.

### Step 2 — Review all existing entries

Tabulate `(queue/topic, pattern, attributes)`; mark broad `>` entries, prefix entries, exact entries, and crossing wildcards. Do not inspect only the newly added entry while overlooking an existing more specific entry.

If two entries share the **same pattern and same type** with different configurations, that is a signal to merge/fix them: relying on XML position to “override” is not a safe administrative practice.

### Step 3 — Match the name manually

For a test destination:

1. Record the exact **type** (Queue or Topic).
2. Record the exact **physical name**, including uppercase letters and dots.
3. Filter `policyEntry` rules of the same type.
4. Split name and pattern by dots, checking exact, `*`, and `>`.
5. For clearly nested patterns, pick the most specific entry; for crossing wildcards, revisit the design and verify at runtime.
6. Write down the expected parameters from **the selected entry only**, without mixing attributes from other entries.

### Step 4 — Reload configuration per your version's mechanism

In normal operations, changing `activemq.xml` may require **restarting the broker** under a controlled procedure; do not assume every `policyMap` change hot-reloads onto existing destinations. If your platform has a reload mechanism, prove which configuration types reload and which destinations receive updated policies.

For systems holding `PERSISTENT` messages, restarts/failovers need a plan to avoid service disruption and verify backlogs after the broker comes back.

### Step 5 — Cross-check runtime via JMX or console

Use the broker's own Web Console/JMX to verify:

- Queue/topic has the exact name and type.
- Corresponding runtime attributes (if exposed by the version/MBean), such as memory limit, memory usage, producer flow control, or policy indicators.
- Queue depth, consumer count, and in-flight message count during test sends.
- Whether broker logs show warnings about configuration, store/memory, or producer flow control.

**The absence of an attribute in the Web Console does not prove a policy is inactive**: the UI/MBean might not display every field. When needed, inspect MBeans directly or run load experiments.

### Step 6 — Test limits by load and by name

To distinguish `ORDERS.HIGH` (16 MB) from `ORDERS.NORMAL` (64 MB), use realistic payload sizes, temporarily slow down consumers, and record enqueue rate, broker memory/store usage, producer latency/timeouts, and recovery once consumers resume. Stop the test before filling disk or impacting other services.

Separate **per-destination limits** from **system-wide limits**. If the broker's global limit is lower or disk is already full, both queues may be throttled together by shared resources, preventing the experiment from distinguishing name-based policies.

## 11. Common mistakes and fixes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Using `queue="ORDERS.*"` expecting to match `ORDERS.RETRY.PAYMENT` | `*` is a single segment only | Use `ORDERS.>` for multiple levels |
| Using `topic="EVENTS.>"` expecting queue `EVENTS.ORDER.CREATED` to inherit the policy | Queues and topics are different destination types | Add a separate `policyEntry queue=...` if needed |
| Writing `queue="orders.>"` while the app uses `ORDERS.NORMAL` | Names are case-sensitive | Standardize naming conventions |
| Putting only `memoryLimit` in a specific entry and assuming attributes from `queue=">"` inherit automatically | A `PolicyEntry` is selected per entry, not merged attribute-by-attribute | Explicitly declare key parameters in the specific entry |
| Treating `memoryLimit="16mb"` as the max size of a single message | Memory usage and message size are different | Track memory/store usage and message size separately |
| Treating `producerFlowControl` as routing | Flow control is resource throttling | Separate resource policies from producer target destinations |
| Sending to `ORDERS.>` intending to target a “group queue” | Wildcards in policies are matching patterns, not aggregate queues | Send to real queues like `ORDERS.HIGH` |
| Applying `topic="VirtualTopic.>"` to control `Consumer.Billing.VirtualTopic.*` queues | Consumer queues have different names and a different type | Use queue pattern `Consumer.*.VirtualTopic.>` |
| Assuming the last XML entry always wins | Matching is based on type and specificity | Avoid ambiguous overlaps; verify effective policy |
| Sending three messages and concluding flow control works | Not enough pressure to trigger limits | Measure controlled load and broker metrics |
| Editing XML without checking the running broker instance | May edit the wrong file or policy not loaded | Verify runtime configuration and check after reload/restart |

## 12. Hands-on exercises with explained solutions

### Practice 1 — Predict the selected entry

Assume the broker has these entries:

~~~xml
<policyEntry queue=">" memoryLimit="24mb"/>
<policyEntry queue="PAYMENTS.>" memoryLimit="48mb"/>
<policyEntry queue="PAYMENTS.EU.RETRY" memoryLimit="12mb"/>
<policyEntry topic="PAYMENTS.>" memoryLimit="6mb"/>
~~~

Determine the policy for:

1. Queue `PAYMENTS.US.NEW`.
2. Queue `PAYMENTS.EU.RETRY`.
3. Queue `AUDIT.LOG`.
4. Topic `PAYMENTS.EU.RETRY`.
5. Topic `AUDIT.LOG`.

**Answers:**

| Destination | Selected entry | Explanation |
|---|---|---|
| Queue `PAYMENTS.US.NEW` | `queue="PAYMENTS.>"`, 48 MB | Matches prefix and catch-all; prefix is more specific |
| Queue `PAYMENTS.EU.RETRY` | `queue="PAYMENTS.EU.RETRY"`, 12 MB | Exact name is most specific |
| Queue `AUDIT.LOG` | `queue=">"`, 24 MB | Not in the `PAYMENTS` group |
| Topic `PAYMENTS.EU.RETRY` | `topic="PAYMENTS.>"`, 6 MB | Topic does not use exact queue policy |
| Topic `AUDIT.LOG` | No matching topic entry | Uses broker default configuration |

### Practice 2 — Spot the wildcard mistake

Given pattern:

~~~xml
<policyEntry queue="NOTIFY.*" memoryLimit="8mb"/>
~~~

A developer expects it to match both `NOTIFY.EMAIL` and `NOTIFY.EMAIL.RETRY`.

**Analysis:** `NOTIFY.EMAIL` has two segments, matching one `*`; `NOTIFY.EMAIL.RETRY` has three segments, so it does not match that pattern. To cover deeper name hierarchies, consider `NOTIFY.>` or add a dedicated entry.

### Practice 3 — Fix a Virtual Topic configuration

A broker uses queue `Consumer.Billing.VirtualTopic.OrderCreated`. An admin configures:

~~~xml
<policyEntry topic="Consumer.*.VirtualTopic.>"
             memoryLimit="16mb"/>
~~~

**Error:** the entry declares `topic` whereas the actual destination is a **queue**.

**Fix:**

~~~xml
<policyEntry queue="Consumer.*.VirtualTopic.>"
             memoryLimit="16mb"
             producerFlowControl="true"/>
~~~

After fixing, verify the broker loaded the configuration and that the real queue matches under the running version.

### Practice 4 — Do not assume inheritance

Given:

~~~xml
<policyEntry queue=">" memoryLimit="32mb"
             producerFlowControl="true"/>
<policyEntry queue="INVOICE.>" memoryLimit="64mb"/>
~~~

**Question:** Is it guaranteed that `INVOICE.NEW` uses `producerFlowControl=true` solely because `queue=">"` sets it?

**Answer:** **No.** The specific entry `INVOICE.>` is the declaration to inspect; unspecified attributes are determined by the entry's defaults/initialization, not automatically merged from broader entries. To guarantee it, declare `producerFlowControl="true"` directly on `INVOICE.>`.

## 13. Pre-production checklist for name-based policies

- Have you confirmed the **physical name** of every queue/topic from producer/consumer code?
- Does the naming convention use consistent segments, case sensitivity, and undergo review?
- Does every policy pattern specify the right `queue` or `topic`?
- Have you checked `*` (single segment) and `>` (multi-level suffix), especially for queues with multiple dots?
- Are exact rules defined for special destinations, avoiding ambiguous crossing wildcards?
- Are critical attributes declared completely inside **the entry actually selected**, without relying on implicit “inheritance”?
- Have you distinguished `memoryLimit` from broker-wide limits, store/disk limits, and max message size?
- If using Virtual Topics, have you designed policies for both **consumer-group queues** and **producer topics** as needed?
- Have you verified the broker instance loads the right `activemq.xml`, planned reload/restart, and cross-checked via JMX/console?
- Have you tested exact names, wildcards, and a **non-matching** case for both queues and topics?
- Have you run controlled load tests monitoring backpressure, backlog, latency, disk, and memory?

## 14. Technical conclusion

In ActiveMQ Classic, `destinationPolicy` provides **configuration by destination type and name**. `policyMap` selects a `policyEntry` by naming rules, where `*` represents **one segment** and `>` represents a multi-level suffix. For clearly nested patterns, the most specific entry is the one to inspect first; **Queue** and **Topic** types are matched separately.

Three principles help avoid configuration mistakes: **(1)** define naming conventions before writing wildcards, **(2)** treat each `policyEntry` as an independent configuration rather than merging attributes from broader entries, and **(3)** verify the outcome against the actual running broker. Doing these three things right lets you enforce resource limits and producer throttling on the right queue/topic groups without confusing destination configuration with message routing or subscription management.
