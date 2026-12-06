# Address settings, wildcards, and policy scope in ActiveMQ Artemis

> **Chapter:** Artemis Routing  
> **Scope:** The `<address-settings>` mechanism in `broker.xml` of **Apache ActiveMQ Artemis**: wildcard matching on address names, specificity ordering, how values are inherited from broader configurations, and actual scope of impact. Examples target asynchronous messaging systems with JMS/queues/topics; focus is on Artemis, without substituting ActiveMQ Classic policy syntax.

## 1. Problem to solve

One Artemis broker serves multiple streams simultaneously:

- `orders.work`: work queue where consumers can roll back and redeliver.
- `orders.events`: multicast address broadcasting events to Billing and Email queues.
- `payments.work`: payment queue with its own load capacity and retry behavior.
- `DLQ` and `ExpiryQueue`: destinations receiving failed or expired messages.

We want defaults for most addresses, while tuning a group like `orders.*` and one specific address like `orders.work`. Artemis supports this via `<address-setting match="...">` elements.

For example: all system addresses default to 10 delivery attempts; the `orders` group is capped at 5 attempts, uses paging, and moves exhausted messages to DLQ; specifically `orders.work` allows at most 3 attempts and waits 2 seconds before redelivery. We need to know **which rules match**, **which values take effect**, and **whether a setting applies to the address or the queue**.

By the end of this lesson, you will be able to:

1. Read `address-settings` structure and the role of `match` accurately.
2. Use `*` (one segment) and `#` (zero or more segments) under Artemis's default wildcard rules.
3. Predict effective configuration when `#`, a prefix, and an exact name all match.
4. Recognize cases where you cannot safely guess when wildcards cross over.
5. Distinguish **address-level** settings from anycast/multicast routing, queue filters, and security settings.
6. Test redelivery, DLQ, expiry, paging, and auto-create within the proper address scope.

## 2. Placing address settings in the Artemis model

Artemis separates three layers:

- **Address** is the logical destination receiving messages from producers.
- **Routing type** determines how messages move from address to queues via **anycast** or **multicast**.
- **Queue** is where consumers read messages and unACKed state is tracked.

For example, address `orders.events` has two multicast queues: `billing.events` and `email.events`. A message published to `orders.events` is routed to both queues when eligible; each queue maintains its own backlog.

**Address settings** are broker policies **looked up by address name**. They do not create a multicast topology, create per-service subscriptions, or choose which consumer gets a message. Instead, they govern aspects such as retries, DLQ, expiration, auto-create, or how the broker manages resources when an address is under load.

~~~mermaid
flowchart TD
    P["Producer sends to orders.events"] --> A["Address: orders.events"]
    AS["address-settings match orders.#"] -. "Address-level configuration" .-> A
    A --> R{"Routing type"}
    R -->|multicast| B["Queue: billing.events"]
    R -->|multicast| E["Queue: email.events"]
    B --> CB["Billing consumer"]
    E --> CE["Email consumer"]
~~~

**Consequence:** `<address-setting match="orders.#">` applies to **address** `orders.events`. Queue `billing.events` under this address is subject to the corresponding address behaviors, even though **the queue name does not start with `orders.`**.

Conversely, `<address-setting match="billing.#">` will **not** target queue `billing.events` if that queue belongs to address `orders.events`. To give each queue independent policies, examine queue-specific configuration features or design separate addresses, rather than thinking `match` filters by queue name.

## 3. Configuration location and key attributes

An Artemis broker instance typically has `etc/broker.xml`. Inside `<core>`, declare `<address-settings>` containing one or more `<address-setting match="...">` entries.

Minimal snippet:

~~~xml
<address-settings>
  <address-setting match="#">
    <max-delivery-attempts>10</max-delivery-attempts>
    <redelivery-delay>0</redelivery-delay>
  </address-setting>

  <address-setting match="orders.#">
    <max-delivery-attempts>5</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
  </address-setting>
</address-settings>
~~~

How to read this:

- `match="#"` is a very broad pattern used as baseline config.
- `match="orders.#"` targets the hierarchical address group starting with `orders`.
- `max-delivery-attempts` sets the limit on delivery attempts before applying dead-letter policy.
- `redelivery-delay` is the delay in **milliseconds** before broker-driven redelivery.
- These two settings **do not by themselves guarantee** every message will be delivered exactly that many times: ACKs, rollbacks, client-side retries, transactions, and individual protocols still determine runtime behavior.

Common option groups under address settings:

| Group | Illustrative attributes | Business question |
|---|---|---|
| Redelivery | `max-delivery-attempts`, `redelivery-delay`, `redelivery-multiplier`, `max-redelivery-delay` | How many times is a failed message retried and with what interval? |
| Dead-letter | `dead-letter-address` | Where are unprocessable messages sent? |
| Expiry | `expiry-address`, `expiry-delay`, and version-specific expiry limits | How are expired messages handled? |
| Backpressure | `max-size-bytes`, `address-full-policy` | Under heavy backlog, does the broker page, block, fail, or drop? |
| Auto lifecycle | `auto-create-addresses`, `auto-create-queues`, `auto-delete-addresses`, `auto-delete-queues` | May the broker auto-create or auto-delete resources? |
| Default routing | `default-address-routing-type`, `default-queue-routing-type` | Which routing type is chosen when destinations are auto-created? |

Attribute names and compatibility evolve across Artemis releases. Always verify against the `broker.xml` schema and docs for **the exact version you are deploying** before pushing new config to production.

## 4. Wildcard syntax for address names

### 4.1. Dot-separated segments

Under default wildcard configuration, Artemis uses `.` as the delimiter between name segments:

~~~text
orders.eu.payment.created
  │    │      │      │
  └────┴──────┴──────┴── 4 segments
~~~

Three token types to remember:

1. **Literal** such as `orders` or `work`: must match the corresponding segment name.
2. **`*`**: matches **exactly one** segment.
3. **`#`**: matches **zero or more** segments. In practice, commonly used as an open suffix such as `orders.#`.

Wildcard characters and delimiters can be reconfigured in Artemis's `wildcard-addresses` section. Most examples assume the defaults `.`, `*`, `#`; if a system alters those conventions, adjust the matching table accordingly. Do not carry ActiveMQ Classic's `>` syntax over to Artemis.

### 4.2. Match verification table

| Pattern in `match` | Address | Result | Explanation |
|---|---|---|---|
| `#` | `orders.work` | Match | Catch-all pattern covering all names |
| `orders.work` | `orders.work` | Match | Exact name |
| `orders.work` | `orders.WORK` | No | Case differs |
| `orders.*` | `orders.work` | Match | `*` represents one segment |
| `orders.*` | `orders.eu.work` | No | Two segments follow `orders` |
| `orders.#` | `orders.work` | Match | `#` covers suffix |
| `orders.#` | `orders.eu.payment.work` | Match | Multi-level suffix |
| `orders.#` | `payments.work` | No | First segment differs |
| `orders.*.created` | `orders.eu.created` | Match | One middle segment |
| `orders.*.created` | `orders.eu.payment.created` | No | More than one middle segment |
| `orders.eu.#` | `orders.eu.payment.created` | Match | Specific prefix then open suffix |
| `orders.eu.#` | `orders.us.payment.created` | No | Segment `eu` differs from `us` |

Because `#` can match **0 segments**, edge cases such as a name equal to just the prefix should be tested on your specific version/config. For critical requirements, declare an exact entry for `orders` instead of relying on assumptions about `orders.#`.

For example, `orders.*` is not a regex-style "string starting with `orders.`": it matches **only one level** after the dot. To match multi-level suffixes, use `orders.#`.

### 4.3. Wildcards in address settings differ from wildcard routing

Artemis also supports wildcards in **address routing**: a queue or subscription can use a matching address pattern depending on wildcard routing configuration. That is different from selecting an address-setting via `match`:

- `<address-setting match="orders.#">` is the **scope of address management settings**.
- An address or subscription using a wildcard is a **message routing/receiving rule**.
- `<security-setting match="orders.#">` is the **permission scope**, living in a separate security configuration store.

All three can use similar wildcard syntax, yet they do not have the same effect. A matching `address-setting` **does not automatically subscribe to all messages** in the `orders` group.

## 5. Specificity, selected values, and hierarchical merging

### 5.1. Broad-to-narrow matching

Suppose we declare:

~~~xml
<address-settings>
  <address-setting match="#">
    <max-delivery-attempts>10</max-delivery-attempts>
    <redelivery-delay>0</redelivery-delay>
  </address-setting>

  <address-setting match="orders.#">
    <max-delivery-attempts>5</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
  </address-setting>

  <address-setting match="orders.work">
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
  </address-setting>
</address-settings>
~~~

For `orders.work`, three patterns match: `#`, `orders.#`, and `orders.work`. The exact name is most specific, so `max-delivery-attempts=3` and `redelivery-delay=2000` take precedence.

| Actual address | Matching patterns | Max delivery attempts | Redelivery delay |
|---|---|---:|---:|
| `orders.work` | `#`, `orders.#`, `orders.work` | 3 | 2,000 ms |
| `orders.events` | `#`, `orders.#` | 5 | 1,000 ms |
| `orders.eu.payment` | `#`, `orders.#` | 5 | 1,000 ms |
| `payments.work` | `#` | 10 | 0 ms |

In these cases, nested patterns have clear specificity relationships. When two patterns **cross over**, such as `orders.*.retry` and `orders.eu.#` both matching `orders.eu.retry`, do not rely on XML tag order to guess. Inspect effective settings on the actual broker version, or add an exact rule to state intent explicitly.

### 5.2. Unlike "pick one policy": Artemis merges settings hierarchically

Artemis manages address settings via a **hierarchical settings repository**. For properties supporting fallback, a more specific setting can inherit **omitted values** from broader matching entries; values specified at a more specific level take precedence.

Consider:

~~~xml
<address-settings>
  <address-setting match="#">
    <redelivery-delay>0</redelivery-delay>
    <max-delivery-attempts>10</max-delivery-attempts>
  </address-setting>

  <address-setting match="orders.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <redelivery-delay>1000</redelivery-delay>
  </address-setting>

  <address-setting match="orders.work">
    <max-delivery-attempts>3</max-delivery-attempts>
  </address-setting>
</address-settings>
~~~

Effective settings to expect and verify for `orders.work`:

- `max-delivery-attempts=3`: declared at the exact match.
- `redelivery-delay=1000`: omitted at exact match, so the more specific matching value from `orders.#` is inherited.
- `dead-letter-address=DLQ`: from `orders.#`.
- Properties declared nowhere fall back to broker defaults/supported settings.

**Do not treat an `address-setting` as pure XML text inheritance.** Merging happens through the settings repository and how each property is represented in your Artemis version. To guarantee critical operational values, declare them explicitly on critical entries and inspect **effective settings** at deployment.

### 5.3. Avoiding overlapping configurations that are hard to verify

Example:

~~~xml
<address-setting match="orders.eu.#">
  <max-delivery-attempts>4</max-delivery-attempts>
</address-setting>
<address-setting match="orders.*.retry">
  <max-delivery-attempts>2</max-delivery-attempts>
</address-setting>
~~~

Address `orders.eu.retry` matches both. Instead of implicitly assuming "last entry wins", declare intent explicitly:

~~~xml
<address-setting match="orders.eu.retry">
  <max-delivery-attempts>2</max-delivery-attempts>
</address-setting>
~~~

or standardize naming so groups rarely overlap. When using hierarchy for defaults, prefer clean trees like `# → orders.# → orders.work`. When reviewing changes, build a matrix of real addresses and expected effective values like the table above.

## 6. Example Artemis configuration by business scope

This is a **snippet inside `<core>`** of `broker.xml` for a lab, to be integrated into a valid version-appropriate configuration frame. It intentionally pre-declares addresses/queues so auto-create can be disabled for the `orders` group.

~~~xml
<addresses>
  <!-- Work queue processed via anycast -->
  <address name="orders.work">
    <anycast>
      <queue name="orders.work" durable="true"/>
    </anycast>
  </address>

  <!-- One event sent to two subscription queues -->
  <address name="orders.events">
    <multicast>
      <queue name="billing.events" durable="true"/>
      <queue name="email.events" durable="true"/>
    </multicast>
  </address>

  <!-- Destinations for investigating failed and expired messages -->
  <address name="DLQ">
    <anycast>
      <queue name="DLQ" durable="true"/>
    </anycast>
  </address>
  <address name="ExpiryQueue">
    <anycast>
      <queue name="ExpiryQueue" durable="true"/>
    </anycast>
  </address>
</addresses>

<address-settings>
  <!-- General default for unspecified addresses -->
  <address-setting match="#">
    <max-delivery-attempts>10</max-delivery-attempts>
    <redelivery-delay>0</redelivery-delay>
  </address-setting>

  <!-- Scope for orders business addresses -->
  <address-setting match="orders.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <expiry-address>ExpiryQueue</expiry-address>
    <max-delivery-attempts>5</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
    <max-size-bytes>104857600</max-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
    <auto-create-addresses>false</auto-create-addresses>
    <auto-create-queues>false</auto-create-queues>
  </address-setting>

  <!-- Specifically orders.work needs longer retry backoff and fewer attempts -->
  <address-setting match="orders.work">
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
  </address-setting>
</address-settings>
~~~

### 6.1. Effective settings analysis by name

| Address | Notable settings | Declaration source |
|---|---|---|
| `orders.work` | Max 3 attempts, 2s delay | Exact `orders.work` |
| `orders.work` | DLQ/expiry, 100 MiB and paging, no auto-create | `orders.#` fills in properties omitted by exact match |
| `orders.events` | Max 5 attempts, 1s delay; DLQ/expiry; paging | `orders.#` |
| `DLQ` | Default 10 retries, 0 delay | `#`; does not inherit `orders` group DLQ |
| `ExpiryQueue` | Default 10 retries, 0 delay | `#` |
| `payments.work` (if any) | Default 10 retries, 0 delay | `#` |

Easily missed detail: queue `billing.events` **belongs to address `orders.events`**, so address settings are looked up by `orders.events`. Renaming the queue from `billing.events` to `billing-v2.events` does not make the broker match `<address-setting match="billing.#">`.

### 6.2. DLQ and expiry must exist with proper routing

In this example:

- `DLQ` and `ExpiryQueue` are **separate addresses** with anycast queues holding messages moved by the broker.
- `dead-letter-address` is used when messages exceed delivery/redelivery limits per policy.
- `expiry-address` is used when messages expire per TTL/expiration.
- Once a message enters `DLQ`, it resides at a **different destination** than `orders.work`; in this example `DLQ` does not start with `orders.` so it does not receive `orders.#` policies.

Design access permissions and handling for DLQ/expiry separately. Do not let operational consumers blindly replay all DLQ messages without distinguishing failure causes and verifying idempotency.

### 6.3. Setting auto-create false affects JMS subscribers

Configuring:

~~~xml
<auto-create-addresses>false</auto-create-addresses>
<auto-create-queues>false</auto-create-queues>
~~~

restricts the broker from auto-creating addresses/queues for matching names. This catches destination typos and controls resource lifecycles in labs with pre-declared queues.

However, **JMS durable topic subscriptions may need to create internal queues**. If an application uses the API to dynamically create a durable subscription on `orders.events` while `auto-create-queues=false`, behavior depends on version, permissions, and subscription creation model. You must **pre-create appropriate queues or adjust policies** for your chosen approach; do not block auto-creation while assuming dynamic subscriptions still work.

In the example, `billing.events` and `email.events` are proactively declared. Consumers read those queues via FQQN, so there is no need to create a new durable subscription by calling JMS `createDurableConsumer`.

## 7. Scope of address settings: what they govern and what they do not

### 7.1. Impact is per address, not per consumer

Suppose a multicast address has three queues for three teams. `max-size-bytes` and `address-full-policy` govern **capacity/congestion at the address level**, not three separate equal quotas per queue.

If Billing's queue is slow and builds a sustained backlog, it can still trigger paging or resource pressure for address `orders.events` and the whole broker. Email processing quickly does not mean the address memory limit cannot be hit.

When configurations require isolating capacity or retries between two business domains, consider **separate addresses**, or properties configurable directly at the queue level and appropriate distribution patterns. Do not expect `<address-setting match="billing.#">` and `match="email.#">` to split policies between two queues sharing `orders.events`.

### 7.2. `match` alone does not change routing type

Anycast vs. multicast is a routing choice of addresses and queues; address settings only influence **defaults when creating destinations**, such as `default-address-routing-type` or `default-queue-routing-type`, when explicit declarations are absent and the version supports them.

Once declared:

~~~xml
<address name="orders.events">
  <multicast>
    <queue name="billing.events"/>
    <queue name="email.events"/>
  </multicast>
</address>
~~~

matching `orders.events` against `orders.#` does not convert those two queues to anycast, does not auto-create extra fan-out groups, and does not alter consumer selectors/filters.

### 7.3. Security, routing, and queue filters belong to different scopes

| Need | Where typically configured | Why not to confuse with `address-settings` |
|---|---|---|
| Allow users to send/read/create queues | `security-settings`, roles, security manager | Controls **permissions** |
| Set anycast/multicast and queues | `addresses` or admin operations | Controls **distribution paths** |
| Receive only messages with specific properties | Queue filter / JMS selector | Controls **which messages are eligible** |
| Redirect or copy streams to another address | Divert and related routing config | Controls **message forwarding paths** |
| Retries, expiry, DLQ, paging, auto-create per address | `address-settings` | Controls **broker behavior for the address** |

The same wildcard pattern may appear in both `address-settings` and `security-settings`, yet they reside in **two separate lookup systems**. A matching setting does not grant permission to send or consume.

### 7.4. Queue names and FQQN

Artemis has **Fully Qualified Queue Name** syntax typically formatted as `address::queue`, for example:

~~~text
orders.events::billing.events
~~~

This syntax lets clients specify an exact queue when supported by the protocol. In `<address-setting match="...">`, **match the address name `orders.events`**; do not write `match="orders.events::billing.events"` expecting it to apply only to Billing.

## 8. Four setting groups to understand by behavior

### 8.1. Redelivery: why does a message come back?

Suppose a consumer uses a **transacted JMS session** and hits an error so it rolls back:

~~~text
orders.work
  delivery #1  -> processing error -> rollback
  wait 2,000 ms
  delivery #2  -> processing error -> rollback
  wait 2,000 ms
  delivery #3  -> processing error -> rollback
  ... policy moves to DLQ upon reaching threshold
~~~

With `match="orders.work"` and `max-delivery-attempts=3` in the example, delivery count is governed by broker policy and message state. After hitting the threshold, the message can be moved to `DLQ` configured under `orders.#`.

Distinguish:

- **ACK / commit**: message is finished on the queue.
- **Rollback / session recovery**: message can be redelivered, depending on policy.
- **Redelivery delay**: wait interval before the next delivery attempt.
- **DLQ**: error destination when normal delivery stops.
- **JMSXDeliveryCount**: property for observing delivery attempts; not a business deduplication key.

If a consumer commits data to a database and crashes **before ACK**, the broker can redeliver. The system still needs an idempotency key like `eventId` or `orderId`; changing `max-delivery-attempts` does not prevent business-level duplicates.

### 8.2. Expiry: time-to-live is not retry count

TTL (time-to-live) set by the producer or broker policy determines when a message expires. A message not yet processed that **exceeds TTL** can be routed to `expiry-address` or dropped per configuration.

For example, a producer sends a message valid for at most 60 seconds; the consumer disconnects for 3 minutes. Even on a durable queue, the expired message is not treated as a normal valid message when the consumer returns.

**Distinguish DLQ and expiry:** DLQ typically results from repeated delivery failures; expiry results from elapsed lifetime. To investigate both clearly, configure separate destinations and monitor separate metrics.

### 8.3. Paging: address memory pressure

Suppose `orders.events` uses:

~~~xml
<max-size-bytes>104857600</max-size-bytes>
<address-full-policy>PAGE</address-full-policy>
~~~

When data managed by the address exceeds the threshold, the broker can switch to **paging** to offload backlog to disk. This **does not mean** 100 MiB is the total disk limit or that messages are deleted past that mark.

Address-full policies like PAGE/BLOCK/FAIL/DROP (depending on version and config) express different trade-offs: spilling backlog to a paging store, blocking senders, failing sends, or dropping messages per policy. Do not choose based on nominal throughput alone; measure producer latency, queue lag, ACK rate, paging store size, and free disk space.

### 8.4. Auto-create/auto-delete: controlling resource lifecycles

Address-level settings can determine whether the broker auto-creates addresses/queues or auto-deletes unused resources. Two opposing risks:

- **Overly broad auto-create**: a typo `orders.wrok` can create a separate destination; producers send successfully while consumers never read it.
- **Overly strict auto-create**: applications expecting dynamic queue/subscription creation may fail to initialize.

Auto-delete policies must be applied carefully to durable subscriptions and queues holding backlogs. A consumer shutting down does not mean its backlog is worthless. Review resource provisioning via static config, admin commands, or application provisioning mechanisms rather than arbitrarily enabling or locking auto-create across every environment.

## 9. Java JMS example testing redelivery on `orders.work`

This example uses **Jakarta JMS** (`jakarta.jms` package) and the Artemis Jakarta client; the typical dependency is `org.apache.activemq:artemis-jakarta-client`. Choose a version compatible with your broker, JDK, and project BOM. Do not mix `javax.jms` and `jakarta.jms` in the same code.

Assume the lab Artemis broker is running the Section 6 configuration on port `61616`, user `app` has send/receive permissions on `orders.work`, and the queue starts empty for clear observation. The code sends one PERSISTENT message, rolls back the first delivery, and commits on the second delivery.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisAddressSettingsProbe {

    private static void logDelivery(String label, Message message)
            throws Exception {
        String count = message.propertyExists("JMSXDeliveryCount")
                ? String.valueOf(message.getIntProperty("JMSXDeliveryCount"))
                : "unavailable";
        System.out.println(label + " id=" + message.getJMSMessageID()
                + ", deliveryCount=" + count
                + ", redelivered=" + message.getJMSRedelivered());
    }

    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(
                        "tcp://localhost:61616",
                        "app", "lab-secret"); // Dummy lab credentials only

        // Producer: one persistent message with long enough TTL for the lab.
        try (JMSContext producer =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue target = producer.createQueue("orders.work");
            producer.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(5 * 60_000L)
                    .send(target, "orderId=O-1001");
        }

        // Consumer: transacted session, roll back first, commit next.
        try (JMSContext consumerContext =
                     factory.createContext(Session.SESSION_TRANSACTED)) {
            Queue target = consumerContext.createQueue("orders.work");
            JMSConsumer consumer = consumerContext.createConsumer(target);

            Message first = consumer.receive(5_000L);
            if (first == null) {
                throw new IllegalStateException("No initial delivery");
            }
            logDelivery("first", first);
            consumerContext.rollback(); // Processing not confirmed yet

            // orders.work policy has redelivery-delay 2000 ms.
            Message second = consumer.receive(10_000L);
            if (second == null) {
                throw new IllegalStateException("No redelivery");
            }
            logDelivery("second", second);

            if (!(second instanceof TextMessage)) {
                consumerContext.rollback();
                throw new IllegalStateException("Unexpected message type");
            }
            String payload = ((TextMessage) second).getText();
            processIdempotently(payload);
            consumerContext.commit(); // Complete receive in JMS transaction
        }
    }

    private static void processIdempotently(String payload) {
        // In production, use unique eventId/orderId in DB.
        System.out.println("Processed " + payload);
    }
}
~~~

How to interpret the results:

1. The message goes to `orders.work`, so the broker looks up `address-settings` by that address, not by Java class or consumer name.
2. Rolling back the first attempt allows the message to be redelivered after the configured delay.
3. The consumer transaction's `commit()` acknowledges the receive in the broker. **It does not automatically wrap SQL transactions** if `processIdempotently` writes to a database.
4. If the consumer also rolls back subsequent attempts and hits the limit, the message can be moved to `DLQ` per declared policy.
5. `JMSXDeliveryCount` and delivery timestamps aid live observation; do not assert every attempt is spaced by an exact 2,000 ms because scheduling and system load introduce jitter.

The code only tests **redelivery**; it does not prove every property in address-setting is active. Sending one small message does not trigger paging or verify auto-create restrictions.

## 10. Hands-on practice: determining effective policy before running the broker

### Exercise A — Three policy tiers

Given:

~~~xml
<address-settings>
  <address-setting match="#">
    <redelivery-delay>0</redelivery-delay>
    <max-delivery-attempts>12</max-delivery-attempts>
  </address-setting>

  <address-setting match="orders.#">
    <redelivery-delay>1500</redelivery-delay>
    <max-delivery-attempts>6</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
  </address-setting>

  <address-setting match="orders.eu.#">
    <redelivery-delay>3000</redelivery-delay>
  </address-setting>

  <address-setting match="orders.eu.priority">
    <max-delivery-attempts>2</max-delivery-attempts>
  </address-setting>
</address-settings>
~~~

Predict `max-delivery-attempts`, `redelivery-delay`, and `dead-letter-address` for four addresses:

| Address | Attempts | Delay | Dead-letter address |
|---|---:|---:|---|
| `orders.eu.priority` | 2 | 3,000 ms | `DLQ` |
| `orders.eu.normal` | 6 | 3,000 ms | `DLQ` |
| `orders.us.priority` | 6 | 1,500 ms | `DLQ` |
| `payments.work` | 12 | 0 ms | Not declared in these entries |

**Explanation:** values explicitly defined at a more specific tier take precedence; properties omitted at exact or narrower tiers are inherited from broader matching tiers. Confirm table accuracy via effective settings on the Artemis version you operate.

### Exercise B — Easily confused `*` and `#`

Given two patterns:

~~~xml
<address-setting match="orders.*">
  <max-delivery-attempts>4</max-delivery-attempts>
</address-setting>
<address-setting match="orders.eu.#">
  <redelivery-delay>2000</redelivery-delay>
</address-setting>
~~~

1. `orders.work` matches `orders.*`.
2. `orders.eu.payment` does **not** match `orders.*` because two segments follow `orders`.
3. `orders.eu.payment` matches `orders.eu.#`.
4. `orders.us.payment` does not match `orders.eu.#`.

If a policy needs to cover all levels beneath `orders`, use `orders.#`. With crossing wildcards, add verification tests rather than relying on XML tag order.

### Exercise C — Wrong queue scope

Suppose:

~~~xml
<address name="orders.events">
  <multicast>
    <queue name="billing.events"/>
    <queue name="email.events"/>
  </multicast>
</address>
~~~

The config author wants Billing to retry at most 2 times before DLQ and Email at most 7 times, so they add:

~~~xml
<address-setting match="billing.#">
  <max-delivery-attempts>2</max-delivery-attempts>
</address-setting>
<address-setting match="email.#">
  <max-delivery-attempts>7</max-delivery-attempts>
</address-setting>
~~~

**Analysis:** these two entries do not create separate policies for `billing.events` and `email.events`, because **the actual address of both is `orders.events`**. The design must be reworked by separating addresses, forwarding messages via an appropriate distribution mechanism, or using supported queue-level configurations/handling. Do not assume matching `match` on queue names suffices.

### Exercise D — Testing paging and auto-create

1. Using the Section 6 config, ensure `orders.work` is pre-declared.
2. Attempt sending to typoed name `orders.wrok`; record errors/auto-creation behavior on your running Artemis version.
3. Check the console/management to see if a typoed address/queue appeared.
4. Use a producer to generate a sizable backlog on a test address isolated from production; monitor memory usage and paging without filling disk.
5. Compare with `payments.work` if declared, since it only inherits the default `#` policy in the example.
6. Restart the broker and verify config changes actually loaded. Do not assume all properties hot-reload.

**Results to explain:** sending to wrong names must be controlled via provisioning/auto-create; a large backlog on one queue does not necessarily hit another address's `max-size-bytes`; paging is a backlog mechanism, not a DLQ.

## 11. Operational workflow for verifying address settings

When editing `broker.xml`, follow this order:

**Step 1 — Identify the exact address.** Obtain the real address name from broker configuration or management. If a consumer uses FQQN `orders.events::billing.events`, the address used for matching is `orders.events`.

**Step 2 — List all potentially matching patterns.** For `orders.work`, e.g. `#`, `orders.#`, and `orders.work`. Verify configured delimiters and wildcard characters as well as case sensitivity.

**Step 3 — Build an effective-values table.** Note properties declared at exact match and properties inherited from broader tiers. Avoid two crossing wildcards without a clear reason.

**Step 4 — Confirm configuration is loaded.** Locate the exact broker instance, `etc/broker.xml`, startup logs, and the version's change-application mechanism. Editing the file does not always immediately change settings on active addresses/queues; check reload/restart behavior and runtime application.

**Step 5 — Read runtime metrics and config.** Use the Artemis management API, CLI, JMX, or Web Console for your version to inspect addresses, queues, ready/delivering counts, retry/DLQ, paging, disk, and active parameters. When tools support querying effective address settings, prefer that data over inferring from XML alone.

**Step 6 — Induce controlled failures.** Test rolling back up to the threshold, sending short-TTL messages, sending to typoed destinations, and building backlog with paused consumers. Observe both producers and consumers. Run these tests in a lab or isolated environment.

**Step 7 — Prevent duplicate business processing.** Retries and failover can cause consumers to redeliver a message already committed to the database before ACK. Application-level idempotency keys remain mandatory for reliable asynchronous messaging regardless of address settings.

### Common configuration errors

| Symptom | Cause to check | Resolution |
|---|---|---|
| `orders.eu.payment` does not receive `orders.*` policy | `*` matches only one segment | Use `orders.#` if multiple levels are intended |
| Consumer on `billing.events` lacks expected retry policy | `match` applies to **address**, not queue name | Check parent address or separate addresses |
| DLQ stays empty despite consumer failures | Threshold not reached, wrong transaction/ACK, invalid DLQ address/queue | Check rollback, attempts, DLQ routing, and permissions |
| Messages vanish despite durable queue | TTL/expiry or other deletion policy | Check expiration, expiry queue, and journal |
| Test queue is not auto-created | `auto-create-queues=false` in matching policy | Provision queue or update policy as needed |
| Producer slows down as backlog grows | Paging, store I/O, resource limits, or BLOCK policy | Check max-size, full policy, disk, and consumer lag |
| Narrow entry "omits" an attribute yet still has a value | Hierarchical merge / broker default | Inspect effective settings and inheritance rules |
| Edited XML yet test behavior unchanged | Config not loaded into running broker/destination | Verify instance, reload, or restart |
| Artemis does not recognize `orders.>` | Mistakenly used ActiveMQ Classic wildcard | Replace with `orders.#` per Artemis syntax |

## 12. Checklist when designing address-level policies

Before releasing Artemis configuration, be able to answer:

- **Which addresses actually exist?** Clearly distinguish address, queue, and client-side FQQN.
- **What is the naming convention?** Are segments, delimiters, and casing consistent?
- **Which patterns match?** `*` for one segment, `#` for multiple segments; are there crossing patterns needing an exact entry?
- **Where does each attribute come from?** Exact match, prefix group, `#` baseline, or broker default?
- **Is the scope right?** Should retry/DLQ be per address, or are per-queue policies actually needed?
- **Which routing is defined?** Are anycast/multicast and subscription queues provisioned?
- **Do TTL, DLQ, and expiry have valid routes?** Do target destinations and permissions exist?
- **What happens when an address is full?** Have PAGE, BLOCK, FAIL, or DROP been tested under real workload?
- **Do auto-create/delete settings affect dynamic subscriptions?** Is there risk of typoed queues or deleted backlogs?
- **How is runtime verified?** Do you have an expected-settings table, logs, metrics, and rollback/paging tests?

## 13. Summary

`address-settings` is ActiveMQ Artemis's **policy layer keyed by address name**. With default syntax, `*` matches one segment and `#` matches an open number of segments; more specific entries can override broader entries, while omitted values can be filled in from matching broader tiers hierarchically.

Sound design requires three practices: **identifying the real address**, **mapping matching patterns by specificity**, and **verifying effective policies on the broker**. By clearly separating address settings from routing, queues, and security, you can configure retries, DLQ, expiry, paging, and auto-create in the right scope without unexpectedly impacting other consumer groups.
