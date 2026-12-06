# Classic wildcards and scope of application

> **Chapter:** Classic Routing  
> **System:** Apache ActiveMQ **Classic**, using JMS with queues, topics, and destination rules on the broker.  
> **Goal:** Correctly interpret `*` and `>` patterns, apply them to consumers, destination policies, and authorization; recognize cases where wildcards are **not** a producer routing/fan-out mechanism.

## 1. Scenarios where wildcards are needed

A system publishes events to specific topics:

```text
orders.eu.created
orders.vn.created
orders.us.created
orders.eu.cancelled
orders.vn.paid
payments.eu.completed
```

The audit service needs **order-created** events from all regions, while the analytics service wants **all** event types in the `orders` domain. Instead of manually creating a subscription for every topic and updating code whenever a new region appears, ActiveMQ Classic allows a consumer to subscribe using a **destination name pattern**:

- `orders.*.created`: receives `created` events with exactly **one level** between `orders` and `created`.
- `orders.>`: receives sub-destinations under the `orders` namespace across **multiple levels**.
- `>`: a very broad pattern matching any eligible namespace; avoid in business applications due to the risk of receiving unintended data.

This is ActiveMQ Classic's **destination wildcard** feature. It is fundamentally different from sending messages to a concrete topic, filtering via JMS selectors, or using a queue to distribute work among multiple workers.

```mermaid
flowchart LR
    P[Producer] --> E1[orders.eu.created]
    P --> E2[orders.vn.created]
    P --> E3[orders.eu.cancelled]
    E1 --> A[Subscriber: orders.*.created]
    E2 --> A
    E1 --> B[Subscriber: orders.>]
    E2 --> B
    E3 --> B
```

The diagram illustrates **destination name matching**: subscribers A and B are two distinct subscriptions, so a message on `orders.eu.created` can be delivered to **both**. Wildcards do not turn a topic into a queue, nor do they cause two subscribers to share a single subscription.

## 2. Syntax: dots, `*`, and `>`

Classic treats destination names as *segments* separated by dots `.`:

```text
orders . eu . created
  ^      ^       ^
seg 1  seg 2   seg 3
```

| Symbol | Interpretation in Classic patterns | Example |
| --- | --- | --- |
| `.` | Separates name hierarchy levels | `orders.eu.created` has 3 segments |
| `*` | Matches **exactly one segment** | `orders.*.created` matches `orders.eu.created` |
| `>` | Matches **a multi-level suffix**; typically used at the **end of a pattern** | `orders.>` matches `orders.eu.created` and `orders.eu.created.audit` |
| Literal name | Matches the corresponding segment exactly | `orders.*.created` does not match `payments.eu.created` |

Do not substitute `**`, `?`, `%`, `#`, or regular expressions for these two wildcards: those belong to other systems or filtering mechanisms. Destination names and patterns are **case-sensitive**; `Orders.EU.Created` and `orders.eu.created` must be treated as two distinct names.

### 2.1. Practical matching matrix

Suppose the broker has the following topics:

| Topic name | `orders.*` | `orders.*.created` | `orders.>` | `*.eu.created` |
| --- | :---: | :---: | :---: | :---: |
| `orders.eu` | ✓ | – | ✓ | – |
| `orders.eu.created` | – | ✓ | ✓ | ✓ |
| `orders.vn.created` | – | ✓ | ✓ | – |
| `orders.eu.paid` | – | – | ✓ | – |
| `orders.eu.created.audit` | – | – | ✓ | – |
| `payments.eu.created` | – | – | – | ✓ |
| `orders.eu.created.v2` | – | – | ✓ | – |

Key points:

1. `orders.*` describes only **two segments**; it does not mean “any topic starting with orders”.
2. `orders.*.created` has three segments, suitable when restricting to exactly one region level.
3. `orders.>` matches much more deeply; it can accidentally pull in new events with different schemas.
4. `*.eu.created` only constrains the second segment to `eu` and the third to `created`; it does **not** restrict the domain to `orders`.

**Boundary note:** if your business has a root destination `orders` (with no suffix), do not assume it is guaranteed to match `orders.>` across every variant/configuration. Test that specific case on the exact version in use, or subscribe explicitly to `orders` if receiving the root name is required.

### 2.2. Example of a stable naming convention

If you choose the structure:

```text
<domain>.<schemaVersion>.<region>.<event>
```

then:

- `orders.v1.*.created`: order creation, schema `v1`, any single-level region.
- `orders.v1.>`: all events in the orders domain, schema `v1`.
- `orders.>`: receives `v1`, `v2`, and all events/regions; use only if the consumer can genuinely handle them all.

Putting the schema version in the name prevents older subscribers from silently receiving incompatible messages. However, you do not need to cram every attribute into destination names: detailed business fields usually belong in message bodies/headers and JMS selectors.

## 3. Where are wildcards applied?

The same pattern `orders.>` can appear in different places with different **operational meanings**:

| Location | How the pattern is interpreted | Result |
| --- | --- | --- |
| `Session.createConsumer(session.createTopic("orders.>"))` | Consumer **subscription filter** | Consumer receives messages from topics with matching names |
| `Session.createConsumer(session.createQueue("jobs.*"))` | Consumer **queue destination filter**, as supported by Classic | Consumer competes for messages across matching queues |
| `<policyEntry topic="orders.>">` | Broker **destination policy selector** | Applies policies to matching topics; does not create subscribers |
| `<authorizationEntry queue="jobs.*">` | **Destination permission pattern** | Specifies which groups can read/write/admin matching queues |
| Name in network/virtual destination config | Pattern for that **specific config component** | Behavior depends on that feature; not identical to consumer subscriptions |

The common trait is that patterns operate on **actual destination names**, yet:

- A consumer filter determines **where a consumer subscribes**.
- A policy filter determines **which operational configuration applies to destinations**.
- An authorization filter determines **who is permitted to perform operations**.
- Network connectors or virtual destinations have their own routing mechanisms; just because a name contains a wildcard does not make two features equivalent.

### 3.1. Do not use wildcards as a one-to-many publish target

This is a common misconception:

```java
// Do not use this to "send to all orders topics".
producer.send(session.createTopic("orders.>"), message);
```

Wildcards in subscriber examples are **not** a command telling the broker to enumerate and fan out to every matching topic. When a producer wants to publish an event, it should send to a **concrete topic name**:

```java
producer.send(session.createTopic("orders.eu.created"), message);
```

The broker then delivers the message to subscriptions whose filters match `orders.eu.created`. If you intentionally want to send **one message to multiple physical destinations**, look at Classic's dedicated features such as **composite destinations** or **virtual destinations** and test their specific rules.

### 3.2. Wildcards also do not replace JMS selectors

The two filters inspect **two different kinds of data**:

```java
Topic topicPattern = session.createTopic("orders.*.created");
MessageConsumer consumer = session.createConsumer(
    topicPattern,
    "tenant = 'retail' AND schemaVersion = 1"
);
```

- `orders.*.created` selects **topic names**.
- `tenant = 'retail' AND schemaVersion = 1` selects **message properties** using the SQL-92 subset syntax of JMS selectors.
- A message must both come from a matching topic and satisfy the property selector to be delivered to the consumer.

You cannot replace `orders.*.created` with a SQL selector `LIKE` over destination names; JMS selectors are not a standard way to match wildcards in topic names.

## 4. JMS lab: subscriber using topic wildcards

To verify, use **Apache ActiveMQ Classic 5.18.x** (`javax.jms` branch) and a test broker listening on `tcp://localhost:61616`. Test plan:

1. Create a wildcard subscriber **before sending**.
2. Send two messages to matching topics.
3. Send two messages to non-matching topics.
4. Verify only the two expected IDs are received.

If your project uses **Classic 6.x**, the client namespace is `jakarta.jms`; choose the matching artifact/imports. Classic's wildcard syntax remains a provider extension, not part of the universal JMS contract.

### 4.1. Illustrative Maven dependency

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.3</version>
</dependency>
```

`5.18.3` is only an **API illustration version**; in real systems choose a Classic version vetted for security and compatible with your broker and platform. The Java snippet below uses `javax.jms` and does not require `JMSContext`.

### 4.2. Runnable program

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;

import org.apache.activemq.ActiveMQConnectionFactory;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

public final class WildcardTopicProbe {
    private static void send(
            Session session,
            MessageProducer producer,
            String topicName,
            String value) throws JMSException {

        Topic concreteTopic = session.createTopic(topicName);
        producer.send(concreteTopic, session.createTextMessage(value));
    }

    public static void main(String[] args) throws Exception {
        String brokerUrl = args.length == 0
                ? "tcp://localhost:61616"
                : args[0];

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        Connection connection = factory.createConnection();
        try {
            Session session =
                    connection.createSession(false, Session.AUTO_ACKNOWLEDGE);

            // Unique namespace per run so messages from different runs do not mix.
            String prefix = "lab." + UUID.randomUUID()
                    .toString().replace("-", "");

            Topic wildcard = session.createTopic(
                    prefix + ".orders.*.created");
            MessageConsumer subscriber = session.createConsumer(wildcard);

            // Anonymous producer sending to concrete topics.
            MessageProducer producer = session.createProducer(null);
            producer.setDeliveryMode(DeliveryMode.NON_PERSISTENT);

            // Subscriber must be ready before publishing.
            connection.start();

            send(session, producer, prefix + ".orders.eu.created", "EU");
            send(session, producer, prefix + ".orders.vn.created", "VN");

            // These two topics do not match orders.*.created.
            send(session, producer, prefix + ".orders.eu.paid", "PAID");
            send(session, producer,
                    prefix + ".orders.eu.created.audit", "AUDIT");

            Set<String> actual = new HashSet<>();
            for (int i = 0; i < 2; i++) {
                Message message = subscriber.receive(5_000);
                if (!(message instanceof TextMessage)) {
                    throw new IllegalStateException(
                            "Did not receive two TextMessages");
                }

                String body = ((TextMessage) message).getText();
                actual.add(body);
                System.out.println(
                        "Source topic: " + message.getJMSDestination()
                        + ", body=" + body);
            }

            Set<String> expected =
                    new HashSet<>(Arrays.asList("EU", "VN"));

            if (!expected.equals(actual)) {
                throw new IllegalStateException(
                        "Unexpected message set: " + actual);
            }

            Message unexpected = subscriber.receive(750);
            if (unexpected != null) {
                throw new IllegalStateException(
                        "Wildcard received extra message from " +
                        unexpected.getJMSDestination());
            }

            System.out.println("PASS: orders.*.created");
        } finally {
            connection.close();
        }
    }
}
```

**Expected output:** `EU`, `VN`, `PASS`, and **neither** `PAID` nor `AUDIT`. The arrival order between the two concrete topics may vary; the test compares the **set** of messages. The `JMSDestination` header reveals which physical topic the message came from, which is very useful when a consumer handles multiple event types via a single wildcard.

This is an example of a non-durable topic subscriber: messages sent **before the subscriber is active** do not become backlog for it. If you need recovery across downtime, design durable subscriptions appropriate for your version/provider and test their lifecycle; adding a wildcard to a topic name **does not create durability**.

**When running the lab:** you need a running broker, read permission on matching topics, and appropriate write/admin permission on published topics. If auto-create destinations is disabled on the broker, pre-provision the test destinations; Java code alone will not suffice. The demo uses a random namespace and does not write to business topics.

### 4.3. Why create the subscriber before the producer?

All topics in the example can be brand new. Subscribing with a wildcard first and then publishing proves the consumer does not “hardcode a list of existing topics”. In real systems, the case where a **new topic appears after the subscriber has already subscribed** should be tested against your exact broker, client, topology, and security setup; check consumer counts/advisories if results differ from expectations.

A subscriber disconnecting and reconnecting is a different scenario: offline periods for a **non-durable** subscriber are not protected by wildcards. For critical event streams, never treat wildcards as a replacement for durable subscriptions, queue backlogs, retries, or DLQs.

## 5. Wildcards with queues: one consumer can match multiple queues

Example queues:

```text
jobs.email.high
jobs.email.low
jobs.push.high
jobs.email.retry.delayed
```

The pattern `jobs.email.*` matches `jobs.email.high` and `jobs.email.low`, and does not match `jobs.push.high` or `jobs.email.retry.delayed`.

In ActiveMQ Classic, a consumer can be created using a queue destination pattern:

```java
// ActiveMQ Classic client (javax.jms), snippet within a Session.
javax.jms.Queue queuePattern =
        session.createQueue("jobs.email.*");
MessageConsumer emailWorker =
        session.createConsumer(queuePattern);
```

**Difference from topics:** for each matching **physical queue**, that worker competes for messages with other consumers of that same queue. It **does not** receive an independent copy of every message like a topic subscriber.

Suppose two workers both use `jobs.email.*`:

```text
jobs.email.high ----+-----> Worker A
                    +-----> Worker B
jobs.email.low  ----+-----> Worker A
                    +-----> Worker B
```

Each message on `jobs.email.high` or `jobs.email.low` is delivered to one consumer per delivery attempt, though messages can be redelivered after rollback/consumer crash. **There is no guarantee of even distribution, global ordering, or “exactly-once business processing”.**

### 5.1. What to watch out for?

- A consumer can attach to **multiple queues** at once. Sensitive queues like `jobs.email.high` might get drained by a generic worker you never intended to handle that work.
- **Prefetch**, per-queue consumer counts, processing speed, and broker dispatch affect load balancing; do not treat a wildcard queue consumer as a strict priority scheduler.
- If you need clear priority separation between `high` and `low`, use separate consumer pools/concurrency limits and separate destinations per priority; wildcards only match names.
- A Java `Session` has sequential usage rules; do not share one session/`JMSContext` concurrently across multiple threads. If workers are slow, add consumers with dedicated sessions and measure the broker and downstream services.
- Never give a worker broad `jobs.>` if its handler only knows how to process emails; new queues/events can appear and be consumed incorrectly.

If there is only **one business queue**, naming it explicitly is clearer than using a wildcard. The convenience of grouping names is not worth losing clear ownership boundaries between consumer teams.

## 6. Wildcards in ActiveMQ Classic broker configuration

Besides JMS consumers, ActiveMQ Classic uses destination patterns in broker configuration. The XML snippets below are **configuration fragments** to place in the right spot in `activemq.xml` matching your broker's version/XBean schema, **not** a complete broker file.

### 6.1. `destinationPolicy`: selecting destinations for policies

```xml
<!-- Inside <broker xmlns="http://activemq.apache.org/schema/core"> -->
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry
                queue="jobs.email.*"
                producerFlowControl="true"
                memoryLimit="8mb"/>

            <policyEntry
                topic="orders.>"
                producerFlowControl="true"
                memoryLimit="32mb"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

Interpretation:

- `queue="jobs.email.*"` selects queues with **exactly one segment** after `jobs.email`, such as `jobs.email.high` and `jobs.email.low`.
- `topic="orders.>"` selects sub-topics under the `orders` domain at arbitrary depth.
- `producerFlowControl` and `memoryLimit` are **policies applied** to matching destinations, not instructions for the broker to forward messages from `orders.eu.created` to `orders.vn.created`.
- `8mb` and `32mb` illustrate syntax only; choosing operational limits requires measuring memory usage, paging, producer blocking, and broker policies.

This pattern is a **destination-namespace configuration** tool: it neither creates consumers nor pre-creates all matching destinations. When multiple `policyEntry` rules overlap, verify the **effective policy** on your exact broker/version; do not assume “the later XML line wins” like an ordered firewall rule list.

### 6.2. `authorizationEntry`: name matching for permissions

```xml
<!-- Fragment under broker's <plugins> -->
<authorizationPlugin>
    <map>
        <authorizationMap>
            <authorizationEntries>
                <authorizationEntry
                    queue="jobs.email.*"
                    read="mail-workers"
                    write="mail-publishers"
                    admin="messaging-admins"/>

                <authorizationEntry
                    topic="orders.*.created"
                    read="order-audit"
                    write="order-services"
                    admin="messaging-admins"/>
            </authorizationEntries>
        </authorizationMap>
    </map>
</authorizationPlugin>
```

The example above defines the **destination name scope of each permission**:

- The `mail-workers` group is allowed to read queues matching `jobs.email.*` under this entry.
- The `order-audit` group is allowed to read three-segment topics like `orders.eu.created`, and is not implicitly permitted to read `orders.eu.paid`.
- `admin` permission for creating/managing destinations is separate from `read`/`write`. When the broker needs to auto-create destinations, design creation permissions properly or pre-provision them rather than granting `write` alone and expecting auto-create to always succeed.

This is an **ACL rule** example; it does not pre-define users, groups, or authentication. To run in reality you need matching authentication/group mapping and tests for both **allowed** and **denied** cases.

**Security note:** an entry like `topic=">" read="all-users"` can grant read access to internal events or advisory topics. Prefer concrete prefixes, restrict permissions on `ActiveMQ.Advisory.>`, and never let clients supply arbitrary wildcard patterns if tenant isolation is required.

### 6.3. Distinguishing policy patterns from subscription patterns

Consider two configurations:

```xml
<policyEntry topic="orders.>" memoryLimit="32mb"/>
```

```java
MessageConsumer consumer = session.createConsumer(
        session.createTopic("orders.>")
);
```

Even though both use the string `orders.>`:

- The XML snippet affects **how the broker operates matching topics**.
- The Java snippet creates **a subscription receiving messages**.

Do not confuse “the broker has a policy for `orders.>`” with “the broker automatically has a subscriber receiving all orders topics”.

## 7. Beyond wildcards: virtual topics, composite destinations, selectors

When designing ActiveMQ Classic routing, pick the right mechanism:

| Requirement | Appropriate mechanism | What role do wildcards play? |
| --- | --- | --- |
| Audit subscriber wants to listen to multiple `orders.<region>.created` topics | **Wildcard topic subscription** | Matches topic names to receive |
| Worker wants to process multiple `jobs.email.<priority>` queues | **Wildcard queue consumer** | Subscribes to consume from matching queues |
| Producer needs to emit one event to several explicit destinations | **Composite destination / broker-side routing rule** | Wildcard consumers do not replace producer fan-out |
| Multiple business groups each want their own queue, and every group receives the event | **Virtual Topics** or virtual destination config | Patterns may be used in definition/config, distinct from wildcard subscriptions |
| Only receive messages with `tenant = 'north'` | **JMS selector** on properties | Wildcards do not filter properties |
| Only apply policies to `jobs.email.*` queues | **Destination policy** | Selects destinations for broker config |
| Only allow one group to read `orders.*.created` topics | **Authorization map** | Selects destinations for ACL checks |

Common Classic Virtual Topic example:

```text
Publish topic:         VirtualTopic.OrderEvents
Billing queue:         Consumer.Billing.VirtualTopic.OrderEvents
Analytics queue:       Consumer.Analytics.VirtualTopic.OrderEvents
```

Queue names following the Virtual Topic convention **do not mean** `*` or `>` rules apply directly to producers. The broker uses virtual destination mechanisms to copy/route messages into each group's queue; by contrast, a **wildcard queue consumer** simply subscribes to queues with matching names. Both can work together, but they do not replace each other.

In addition, a composite destination (for example a comma-separated destination list in Classic syntax) is an **explicit target set**, not synonymous with “all destinations sharing this prefix”. When you need tight control over a small list, an explicit target set is usually easier to test than a broad wildcard.

## 8. Limitations and common pitfalls

### 8.1. Classic wildcards are a provider extension

Standard JMS defines `Queue`, `Topic`, producers, consumers, selectors, sessions, and transactions; **`*`/`>` syntax on destination names is not a portable cross-broker JMS guarantee**.

- **ActiveMQ Classic**: dot hierarchy, `*` single level, `>` multi-level.
- **ActiveMQ Artemis**: address/routing wildcards, commonly `*` single level and `#` multi-level under default Artemis configuration. Never copy `orders.>` verbatim from Classic to Artemis expecting identical semantics.
- Other brokers may use regex, custom tokens, or disallow wildcard consumers altogether.

When upgrading from Classic 5.x to 6.x, also verify `javax.jms`/`jakarta.jms` imports and client versions. Switching Java namespaces **does not** validate that broker destination wildcard behavior has been tested on the new version.

### 8.2. Wildcards do not define message retention

`orders.>` can be a **non-durable** topic subscription: while the subscriber is offline, newly published messages are generally not retained specifically for it.

For durable topic subscribers, design **clientID, subscription name, selector, and lifecycle** appropriate to the provider. Wildcard support in durable/shared subscriptions must be verified on the exact client/broker/version and across reconnects; do not infer it just because non-durable wildcards worked.

Queues hold their own backlogs; a wildcard queue consumer merely subscribes to those queues—it does not merge journals or unify transactions across multiple queues into one single queue.

### 8.3. Wildcards are not placeholders inside message payloads

If the topic name is `orders.eu.created` but you want to filter content:

```json
{"orderId":"A1024","tenant":"north","total":150000}
```

use JMS properties/selectors or business logic. `orders.*.created` only sees the **topic name path**; it never inspects `orderId`, `tenant`, or `total`.

For selectors to work effectively, the producer must set the corresponding properties:

```java
TextMessage message = session.createTextMessage(payload);
message.setStringProperty("tenant", "north");
message.setIntProperty("schemaVersion", 1);
producer.send(session.createTopic("orders.eu.created"), message);
```

A subscriber can combine both a pattern and a selector. However, selector filtering **does not replace** ACLs: a client must not be permitted to use a broad pattern to access another tenant just because it supplies a matching selector.

### 8.4. Overly broad patterns create cost and risk

`orders.>` can automatically pull in new branches as the system grows:

```text
orders.eu.created
orders.eu.cancelled
orders.eu.internal.audit
orders.v2.eu.created
orders.eu.pii.exported
```

Possible consequences:

- Consumers receive unfamiliar schemas, throw errors, roll back repeatedly, or push messages into DLQs.
- Dispatch bandwidth/CPU rises; non-durable subscriptions do not store backlogs but still consume resources while online.
- Durable subscribers store large volumes of unneeded messages, growing backlog/disk while offline.
- Sensitive data leaks if ACLs are too broad.
- Consumer code guesses event types from the body instead of dispatching properly via `JMSDestination` or schema version.

Use the narrowest pattern reflecting the business contract; sensitive streams require dedicated prefixes or namespace-level authorization.

### 8.5. No global ordering across multiple destinations

If a wildcard consumer receives from both `orders.eu.created` and `orders.vn.created`, overall receive order depends on producer send timing, dispatch, and other factors. Wildcards **do not** establish a globally ordered stream.

With queue wildcards, interleaving messages from multiple queues likewise does not create total ordering. If per-`orderId` sequential processing is required, design routing rules, message groups, or business keys and test redelivery/failover; never infer ordering solely from naming structure.

### 8.6. Topology changes and dynamic destinations

A wildcard subscription can match destinations created after the consumer subscribes, but you must verify all scenarios:

1. The destination already exists on the broker before the subscriber opens.
2. The destination is created **after** the subscriber opens.
3. Broker/consumer reconnects after a network partition.
4. The destination appears on another broker over a network connector.
5. ACLs or policies change, or destinations are deleted/recreated.

Do not extrapolate single-broker behavior to a network of brokers. Cross-broker forwarding also depends on network connectors, advisories, demand, and destination policies, independent of local wildcard syntax.

### 8.7. Caution with user-supplied names and permissions

If an application accepts a string directly from an API and calls:

```java
session.createTopic(userProvidedDestinationPattern);
```

a `>` character can cause the application to subscribe far more broadly than intended. Good practice is to **never** let users supply raw JMS patterns; map an approved business catalog to concrete names, whitelist domains/prefixes, enforce broker ACLs, and log effective subscription destinations.

## 9. Testing wildcards with positive and negative cases

Testing only “did it receive one message” is insufficient. You must send at least one **matching** message, one **non-matching** message, check the source topic, and verify broker policies/ACLs.

### 9.1. Acceptance matrix for `orders.*.created`

| Published topic | Expected outcome | Purpose |
| --- | --- | --- |
| `orders.eu.created` | Received | One region |
| `orders.vn.created` | Received | Different region |
| `orders.created` | Not received | Missing segment |
| `orders.eu.cancelled` | Not received | Wrong event type |
| `orders.eu.created.audit` | Not received | Extra segment |
| `payments.eu.created` | Not received | Wrong domain |
| `Orders.eu.created` | Not received | Case mismatch |

For `orders.>`, add a case checking `orders.eu.created.audit` is received; a bare `orders` case must be explicitly tested if present in the system.

### 9.2. Verification steps in the lab

1. Run the target Classic broker version, enable logging/admin console, and configure scenario permissions.
2. Start the wildcard subscriber before publishing; send to the **concrete** topics from the table above.
3. Cross-check published event IDs against received event IDs; print `JMSDestination` to trace back to the origin topic.
4. Create a matching topic **after** the subscription is already active, ensuring the subscriber receives properly.
5. Disconnect the subscriber and send more messages: verify non-durable/durable expectations; reconnect and check.
6. Verify an account permitted only for `orders.*.created` cannot read `payments.eu.created` or `orders.eu.internal`; inspect authorization errors.
7. For `policyEntry`, verify the policy actually takes effect on real destinations (flow control, memory), rather than only inspecting XML strings.
8. If using a network of brokers or Virtual Topics, repeat tests on the real topology because consumer wildcards alone do not prove cross-broker routing.

**PASS criteria:** only the expected topic set is received, no out-of-scope access occurs, no unexpected duplicate messages appear, and policies apply to the right destinations. If any case fails, isolate and check pattern syntax, destination type (queue/topic), ACLs, broker/client version, selectors, subscriber creation timing, prefetch, and topology.

## 10. Pre-production checklist

- [ ] Destination names consistently enforce dots, case sensitivity, and segment counts.
- [ ] `*` is chosen for **one level**; `>` for **multiple levels**, placed at the end of patterns with clear scope.
- [ ] **Non-matching** test cases exist to catch overly broad subscriptions.
- [ ] Producers always send to concrete destinations; if fan-out is needed, Virtual Topics or composite destinations are explicitly chosen.
- [ ] Destination wildcards are not confused with JMS message selectors.
- [ ] If using queue wildcards, every affected queue and handler ownership boundary is well known.
- [ ] If using policy/ACL wildcards, effective policies and least-privilege rules are verified.
- [ ] New destination creation, reconnects, broker failover, and network connectors (if any) are tested.
- [ ] For critical topics, non-durable vs durable subscriptions, `clientID`, and lifecycle are clearly defined.
- [ ] When migrating from Classic to Artemis, **wildcard syntax**, client namespaces, and routing semantics are converted and re-verified.

## 11. Self-check questions

1. Does `orders.*.created` match `orders.eu.created.audit`? Why or why not?
2. If a subscriber uses `orders.>`, what happens when a new topic `orders.eu.internal.audit` appears? How should access be protected?
3. Does sending a message to `orders.>` deliver the message to all `orders.eu.created` and `orders.vn.created` topics?
4. How does `<policyEntry topic="orders.>">` differ from `createConsumer(createTopic("orders.>"))`?
5. Do two workers both reading `jobs.email.*` each receive a copy of every queue message?
6. Why can you not copy `orders.>` unchanged from ActiveMQ Classic to Artemis during migration?
7. Is a JMS selector `tenant = 'north'` alone sufficient to prevent a client from reading another tenant's data?

**Answer hints:** (1) no, one extra segment; (2) broad patterns can receive it, so restrict prefixes and ACLs; (3) no, consumer wildcards are not producer fan-out commands; (4) policy configures the broker, consumer creates a subscription; (5) no, they compete for messages on each queue; (6) multi-level wildcard syntax differs; (7) no, broker-side authorization is required.

## 12. References

- [ActiveMQ Classic — Wildcards](https://activemq.apache.org/components/classic/documentation/wildcards): description of Classic `*` and `>` destination wildcards.
- [ActiveMQ Classic — Composite Destinations](https://activemq.apache.org/components/classic/documentation/composite-destinations): distinguishing destination lists from patterns.
- [ActiveMQ Classic — Virtual Destinations](https://activemq.apache.org/components/classic/documentation/virtual-destinations): broker-side routing / Virtual Topics mechanisms.
- [ActiveMQ Classic — Security](https://activemq.apache.org/components/classic/documentation/security): authentication, authorization, and destination authorization maps.
- [ActiveMQ Classic — Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): configuring per-destination policies.
- [Apache ActiveMQ Artemis — Wildcard Syntax](https://artemis.apache.org/components/artemis/documentation/latest/wildcard-syntax.html): syntax comparison to avoid confusing Classic `>` with Artemis `#`.

> **Key takeaway:** In ActiveMQ Classic, `*` matches a single segment and `>` matches a multi-level suffix of **destination names**. Wildcards are useful for subscriptions and namespace-based broker configuration; they **do not** perform producer fan-out, replace selectors or ACLs, or guarantee message durability/ordering.
