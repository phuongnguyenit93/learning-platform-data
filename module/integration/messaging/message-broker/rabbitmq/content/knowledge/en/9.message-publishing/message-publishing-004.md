# How Are Messages Matching No Binding Handled in RabbitMQ?

## 1. Lesson Objectives

A publisher calling `basicPublish(...)` successfully **does not mean the message has reached a queue**. RabbitMQ receives the message at the **exchange** first, then compares the **routing key** or **headers** against **bindings** to decide which queues receive it. If the exchange finds no matching destination, the message is called an **unroutable message**.

This lesson belongs to the **Message Publishing** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. You will apply this knowledge when building asynchronous messaging systems with exchanges, queues, bindings, and routing in Java or Spring AMQP, while coordinating publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, and monitoring.

After this lesson, you will be able to:

1. Accurately identify when a publish **matches no binding** and distinguish it from "queue has no consumers."
2. Explain the outcomes when `mandatory=false` and `mandatory=true`.
3. Show why **publisher confirm ACK does not mean the message entered a queue**.
4. Capture `basic.return` from the RabbitMQ Java client and publisher returns in Spring AMQP.
5. Design an **alternate exchange (AE)** to handle unroutable messages instead of dropping them.
6. Distinguish **alternate exchange**, **dead-letter exchange (DLX)**, and **retries**.
7. Establish a diagnostic workflow for wrong routing, safe topology deployment, and choosing responses based on business requirements.

**Running scenario:** Order Service publishes an event to exchange `orders.events`, type `topic`, with routing key `orders.created`. Billing Service has queue `billing.orders.q`, but its binding was misconfigured as `orders.paid`. The publisher still sends a message over the AMQP connection; what happens?

> **Scope:** This lesson uses RabbitMQ with AMQP 0-9-1. Terms like `basic.publish`, `basic.return`, `mandatory`, and publisher confirms follow this protocol; AMQP 1.0, MQTT, and RabbitMQ Stream Protocol have their own APIs and semantics.

## 2. Decision point lies at the exchange and bindings

### 2.1. Basic publish flow

```mermaid
flowchart LR
    P["Publisher<br/>Order Service"] -->|"basic.publish<br/>exchange=orders.events<br/>routingKey=orders.created"| X{"orders.events<br/>topic exchange"}
    X -->|"matching binding"| Q["billing.orders.q"]
    Q --> C["Billing consumer"]
    X -->|"no matching binding"| U["Unroutable"]
    U --> D{"mandatory? /<br/>alternate exchange?"}
    D -->|"No fallback option"| DROP["Message dropped"]
    D -->|"mandatory=true and unrouted"| RET["basic.return → publisher"]
    D -->|"Alternate exchange can route"| AE["Alternate exchange → another queue"]
```

A publisher does not send directly to a consumer. It **publishes to an exchange** inside a **vhost**; the exchange uses bindings to find the set of destination queues. If a message is routed to multiple queues, each queue gets a delivery for its consumers to process independently.

**No matching binding** occurs when, after the routing step, no valid destination queue receives the message. The cause is not necessarily "a binding is missing"; it could be a wrong routing key, wrong exchange type, deleted queue, wrong vhost, or unprovisioned topology.

### 2.2. Outcome depends on exchange type

| Exchange | How destination is chosen | Unmatched example |
| --- | --- | --- |
| **Direct** | Routing key **exactly equals** binding key | Publish `orders.created` when only `orders.paid` is bound |
| **Topic** | Matches dot-separated words against patterns, `*` and `#` | Publish `orders.created` when only `payments.*` is bound |
| **Fanout** | Ignores routing key; sends to all bound targets | Exchange has no bindings yet |
| **Headers** | Compares message header attributes against binding conditions | Missing required header or mismatched value |
| **Default exchange** `""` | Special direct exchange: queues auto-bind by **exact queue name** | Publish key `billing.orders` when queue is named `billing.orders.q` |

Topic exchange example:

```text
Exchange: orders.events (topic)

Queue billing.orders.q:
    binding key: orders.created

Publish 1: routingKey = orders.created
    → match → billing.orders.q

Publish 2: routingKey = orders.paid
    → does not match above binding (if no other binding exists)

Publish 3: routingKey = orders.created.eu
    → does not match binding orders.created
    → only matches if a pattern like orders.created.# exists
```

With a topic exchange, `*` matches **one word**, `#` matches **zero or more words**. With a direct exchange or default exchange, an asterisk in a routing key is **not a wildcard**.

### 2.3. Distinguishing easily confused cases

| Phenomenon | Is it unroutable? | Explanation |
| --- | --- | --- |
| No queue matches any binding | **Yes** | Exchange finds no destination |
| Queue has a matching binding but **no consumers** | **No** | Queue still receives and holds messages per storage capacity/policy |
| Queue has consumers, message is `Unacked` | **No** | Message was delivered, awaiting ack |
| Consumer fails processing and calls `basic.nack` with requeue | **Not an initial publish routing error** | Message entered the queue; broker handles delivery failure |
| Message dropped due to TTL or queue limit after entering queue | **No** | Queue lifecycle/limit issue, not initial publish binding |
| Publishing to a **non-existent exchange** | **Not a valid publish to an exchange with 0 bindings** | Broker returns a protocol error, usually closing the channel |
| Publish blocked due to missing `write` permission on exchange | **No** | Access control error |
| Broker receives and confirms publish, but consumer has not finished business work | **Cannot be concluded from confirm alone** | Must monitor queue/delivery/ack separately |

The second item is especially important: **a queue with no consumers does not make a message unroutable**. In asynchronous systems, queues are designed to buffer work while consumers are temporarily offline, as long as storage/TTL limits do not evict messages.

## 3. No matching binding with `mandatory=false`

AMQP 0-9-1 has a `mandatory` flag on `basic.publish`. If mandatory is not requested, the broker may **drop** messages the exchange cannot route (when no alternate exchange resolves them).

```java
channel.basicPublish(
        "orders.events",
        "orders.unknown",
        false,       // mandatory=false
        properties,
        body
);
```

When `orders.events` exists but no binding matches `orders.unknown`:

1. The broker receives the publish at the exchange.
2. The exchange looks for matching bindings/queues and finds none.
3. With no alternate path, RabbitMQ **drops the message**.
4. The publisher **receives no `basic.return`** for this publish, because `mandatory=false`.
5. If publisher confirms are enabled, the broker can still send a **publisher confirm ACK** for the processed publish.

**Common mistake:** "Having a confirm ACK guarantees a queue received it." This is **false**. Confirms report the broker's publish-processing outcome; routing to a queue is a separate dimension.

An event dropped due to a wrong routing key may **leave no copy in any queue** for consumers to retry. To reduce this risk, validate topology before opening traffic, enable mandatory/returns, or configure an appropriate alternate exchange.

## 4. With `mandatory=true`: broker sends back `basic.return`

When a client publishes with `mandatory=true` and the message cannot be routed to any queue, RabbitMQ emits **`basic.return`** back to the publisher (per routing rules, including alternate exchange effects if configured).

```java
channel.basicPublish(
        "orders.events",
        "orders.unknown",
        true,        // mandatory=true
        properties,
        body
);
```

A typical return contains:

- **`replyCode`:** e.g., `312`, code `NO_ROUTE`.
- **`replyText`:** usually `NO_ROUTE`.
- **`exchange`:** the exchange published to.
- **`routingKey`:** the routing key sent.
- **`properties`:** message properties.
- **`body`:** returned message body.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as RabbitMQ: orders.events
    participant Q as billing.orders.q
    P->>X: basic.publish(orders.unknown, mandatory=true)
    X--xQ: No matching binding
    X-->>P: basic.return(312, NO_ROUTE, body, properties)
    X-->>P: basic.ack (publisher confirm)
    Note over P: Return = unroutable<br/>Confirm ACK = broker handled publish
```

**RabbitMQ sends the return before the confirm** for an unroutable publish when using mandatory and publisher confirms. On the client, callbacks may run asynchronously; applications should design around correlation IDs/in-flight state rather than inferring from log line order across threads.

### 4.1. `basic.return` is not a consumer NACK

| Signal | Sent by whom? | When? | Meaning |
| --- | --- | --- | --- |
| **`basic.return`** | Broker → publisher | Mandatory publish fails to route to any queue | Message has no delivery route |
| **Publisher confirm ACK (`basic.ack` in confirm mode)** | Broker → publisher | Broker processes publish under confirms mechanism | Does not guarantee consumer processed it |
| **Publisher confirm NACK (`basic.nack` in confirm mode)** | Broker → publisher | Broker cannot take responsibility for the publish under confirms | Requires handling send failure and uncertain state |
| **Consumer ACK (`basic.ack` on consuming channel)** | Consumer → broker | Consumer confirms delivery processed successfully | Broker can remove message from queue |
| **Consumer NACK (`basic.nack` on consuming channel)** | Consumer → broker | Consumer rejects delivery, with/without requeue | Handles delivery failure after message entered queue |

**Same `basic.ack` name, opposite directions:** publisher confirm ACK goes from broker to publisher; consumer acknowledgement goes from consumer to broker. Both are completely different from `basic.return`.

### 4.2. Return does not mean the message is safely persisted at the publisher

`basic.return` sends the message back **over the active connection**; the broker does not create a queue to store returned messages for the client to read after a reconnect. If the app registers no callback, ignores the error, or loses connection before handling the callback, you may have no message copy left to recover.

If events are critical, design the emitter to **persist send state** (e.g., transactional outbox, event store, managed retry queue) and ensure returns/confirms are handled. Never rely on callback console logs as a recovery store.

## 5. Outcome table for `mandatory`, publisher confirms, and routing

Assuming the exchange exists and **has no alternate exchange**:

| Matching queue exists? | `mandatory` | Publisher return | Publisher confirm after processing | Typical outcome |
| --- | --- | --- | --- | --- |
| **Yes** | `false` | No | ACK if publish accepted by broker | Message routed to matching queue(s) |
| **Yes** | `true` | No | ACK if publish accepted by broker | Message routed to matching queue(s) |
| **No** | `false` | No | May ACK | Message dropped |
| **No** | `true` | `basic.return(NO_ROUTE)` | May ACK, after return | Publisher knows message was unroutable |

**This is a logical behavior table**, not a promise that every publish always gets a confirm ACK. If the broker hits a storage error, the connection drops, or a node fails, the publisher may receive a NACK, timeout, or indeterminate state.

Important: **Confirm ACK + no return is only a useful signal when mandatory, returns, proper callback flow synchronization, and alternate exchange behavior are all accounted for.** It still does not prove the consumer committed business logic; verifying business work requires application-level acknowledgements or corresponding outcomes.

### Does every routing failure produce `basic.return`?

No. `basic.return` only applies to eligible **mandatory** publishes where a valid exchange received the message yet could not route it under its routing path. For example:

- Non-existent exchange: usually **`NOT_FOUND`**, channel closes.
- Client lacks publish permission: **`ACCESS_REFUSED`**.
- Queue has messages but consumer has not acked: unrelated to publisher returns.
- Message dead-lettered later: queue-side event, not a return of the initial publish.

## 6. Alternate exchange (AE): handling unrouted messages

RabbitMQ has an **alternate exchange** feature: if the main exchange finds no route, the broker forwards the message to a backup exchange you configured. This RabbitMQ-specific capability preserves messages matching no binding in an inspection/investigation queue instead of dropping them immediately.

### 6.1. Path through AE

Example:

```mermaid
flowchart LR
    P["Publisher"] -->|"orders.unknown"| X["orders.events<br/>direct/topic"]
    X -->|"no matching binding"| AE["orders.unroutable<br/>fanout alternate exchange"]
    AE --> Q["orders.unroutable.q<br/>durable queue"]
    Q --> OPS["Inspect routing/headers<br/>alert and reprocess"]
```

Suppose AE is a fanout exchange bound to queue `orders.unroutable.q`. When a message matches no binding on `orders.events`, RabbitMQ can route it via `orders.unroutable` into the fallback queue, **even if the initial publish had `mandatory=false`**.

Once the AE routes the message into the fallback queue, the publish is no longer considered missing a destination for `mandatory` return purposes. Thus **enabling returns alone is not enough to tell "entered business queue" apart from "diverted to AE."** To monitor effectively, track the fallback queue and set up alerts.

### 6.2. Declaring via the `alternate-exchange` argument

At the exchange level, RabbitMQ lets you set an optional argument named **`alternate-exchange`** in `exchange.declare`. The snippet below uses lab-specific exchange names:

```java
// 1. Prepare fallback exchange/queue first.
channel.exchangeDeclare(
        "lab.unroutable.ae", "fanout", true);
channel.queueDeclare(
        "lab.unroutable.q", true, false, false, null);
channel.queueBind(
        "lab.unroutable.q", "lab.unroutable.ae", "");

// 2. Main exchange with alternate exchange.
Map<String, Object> arguments = new HashMap<>();
arguments.put("alternate-exchange", "lab.unroutable.ae");
channel.exchangeDeclare(
        "lab.unroutable.main", "direct",
        true, false, arguments);
```

This snippet assumes `channel`, `Map`, and `HashMap` exist. Both the **exchange declaration argument** and the **policy definition** use the key `alternate-exchange`. Do not confuse it with the publish `mandatory` flag. If the main exchange was already declared with incompatible arguments, redeclaring may cause `PRECONDITION_FAILED`.

In production, using a **policy** as in the next section is generally more flexible than hardcoding optional arguments in code.

### 6.3. Preferring policies for easier updates

RabbitMQ recommends using a **policy** to configure alternate exchanges rather than hardcoding exchange arguments long-term, allowing operations to swap destinations without editing code and avoiding redeclaration conflicts.

Example run by an administrator:

```bash
rabbitmqctl set_policy -p / \
  AE_ORDERS '^orders\.events$' \
  '{"alternate-exchange":"orders.unroutable"}' \
  --apply-to exchanges
```

Prerequisites:

1. Exchange `orders.events` exists or will be created with a name matching the regex.
2. Exchange `orders.unroutable` exists and has bindings leading to a destination queue.
3. App and infrastructure have appropriate permissions to declare/bind.
4. The fallback queue has durability, TTL, load limits, and a clear owner.
5. No client-provided arguments with the same key take higher priority and override the policy.

> **Configuration order:** Create the AE, fallback queue, and bindings **before** enabling the policy/traffic. If the AE itself finds no target either, do not assume a queue will hold the message: verify the final path and system limits.

### 6.4. How does AE differ from DLX?

| Criterion | Alternate exchange (AE) | Dead-letter exchange (DLX) |
| --- | --- | --- |
| Trigger | **Exchange** cannot route message on publish | **Queue** dead-letters message due to reject/nack without requeue, TTL, max-length, or other conditions |
| Where configured | Exchange arguments/policy | Queue arguments/policy |
| Timing | **Before message enters a business queue** | **After message entered a queue** and was evicted/moved |
| Problem addressed | Wrong routing key, missing binding, no destination queue yet | Consumer processing failure, expired message, length limit, or delivery-limit |
| Dedicated monitoring queue | Configurable | Configurable |
| Replaces retry? | No | Does not provide backoff/retry on its own; requires separate design |

**Example:** `orders.unknown` matches no binding on `orders.events` → AE. Conversely, `orders.created` enters `billing.orders.q` and Billing calls `basicNack(requeue=false)` → the queue's DLX if configured. The two paths can lead to two different monitoring queues serving different teams.

### 6.5. AE is not free

An AE can cause the number of **retained** messages to grow rapidly if producers continuously send wrong routing keys. The fallback queue needs:

- Monitoring for message rate, Ready/Unacked, disk space, and memory/disk alarms.
- An owner inspecting topology and schema/routing key errors.
- TTL/max-length/policies aligned with evidence retention and recovery needs; do not set limits just to silently discard important data.
- Permission checks, vhost isolation, and payload/header security.
- A controlled replay workflow: never infinitely auto-republish with the same wrong routing key.

## 7. Java client: lab reproducing match, drop, and return

This exercise performs **three publishes** on a direct exchange **without an AE** so differences are clear. Running requires RabbitMQ at `localhost:5672` and Maven dependency `com.rabbitmq:amqp-client` (e.g., compatible 5.x version). In a local lab, user `guest` works over loopback if allowed by the broker.

Topology:

```text
Direct exchange: lab.unroutable.direct

Queue:           lab.unroutable.matched.q
Binding key:     orders.created

Publish A: orders.created, mandatory=true  → queue
Publish B: orders.unknown, mandatory=false → drop
Publish C: orders.unknown, mandatory=true  → basic.return
```

### 7.1. Complete Java example

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class UnroutablePublishDemo {
    private static final String EXCHANGE = "lab.unroutable.direct";
    private static final String QUEUE = "lab.unroutable.matched.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername(
                System.getenv().getOrDefault("RABBITMQ_USER", "guest"));
        factory.setPassword(
                System.getenv().getOrDefault("RABBITMQ_PASSWORD", "guest"));

        try (Connection connection = factory.newConnection("route-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "orders.created");

            channel.confirmSelect();

            AtomicInteger returnCount = new AtomicInteger();
            CountDownLatch oneReturn = new CountDownLatch(1);

            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        System.out.println("BASIC.RETURN: code=" + replyCode
                                + ", reason=" + replyText
                                + ", exchange=" + exchange
                                + ", routingKey=" + routingKey
                                + ", body=" + new String(
                                    body, StandardCharsets.UTF_8));
                        returnCount.incrementAndGet();
                        oneReturn.countDown();
                    });

            // A: MATCH → queue.
            channel.basicPublish(
                    EXCHANGE, "orders.created", true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "A-matched".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("A: publish confirmed");

            // B: NO MATCH + mandatory=false → drop, no return.
            channel.basicPublish(
                    EXCHANGE, "orders.unknown", false,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "B-dropped".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("B: publish confirmed (not routed)");

            // C: NO MATCH + mandatory=true → basic.return(NO_ROUTE).
            channel.basicPublish(
                    EXCHANGE, "orders.unknown", true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "C-returned".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            if (!oneReturn.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Expected a basic.return for C");
            }
            System.out.println("C: publish confirmed; returns="
                    + returnCount.get());

            // Fetch message A from queue to verify routing.
            GetResponse delivery = channel.basicGet(QUEUE, false);
            if (delivery == null) {
                throw new IllegalStateException("Expected a routed message");
            }

            try {
                System.out.println("Queue received: " + new String(
                        delivery.getBody(), StandardCharsets.UTF_8));
                channel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false);
            } catch (Exception ex) {
                channel.basicNack(
                        delivery.getEnvelope().getDeliveryTag(), false, true);
                throw ex;
            }
        }
    }
}
```

**Expected output** (callback lines may appear in a different log position):

```text
A: publish confirmed
B: publish confirmed (not routed)
BASIC.RETURN: code=312, reason=NO_ROUTE, exchange=lab.unroutable.direct,
    routingKey=orders.unknown, body=C-returned
C: publish confirmed; returns=1
Queue received: A-matched
```

**Test conditions:** run in a lab vhost where queue `lab.unroutable.matched.q` **contains no old messages**, has no competing consumers, and exchange `lab.unroutable.direct` **has no alternate exchange policy/argument**. If the queue contains leftover data from a previous run, `basicGet` may pull an old message. Never purge/delete production queues just to make an example run cleanly.

### 7.2. Interpreting each publish outcome

- **A:** Routing key matches binding, message enters queue. Receiving a confirm does not prove the message was processed by a consumer.
- **B:** Routing key does not match, `mandatory=false`, broker processes and drops it; **no return**. The publisher can still receive a confirm ACK.
- **C:** Routing key does not match, `mandatory=true`, broker sends `basic.return(NO_ROUTE)` with the payload; the publisher can still receive a confirm ACK.

The code uses `waitForConfirmsOrDie` to wait for channel confirms. In applications with thousands of pending publishes, use **asynchronous confirm listeners, return listeners, and an in-flight tracking table** instead of blocking per message; this improves throughput while requiring accurate result correlation.

### 7.3. Correlating `basic.return` to the right publish

`basic.return` does not carry a consumer **delivery tag** or a publisher-confirm sequence number directly. With multiple concurrent publishes on one channel:

1. Attach a distinct `messageId` or correlation ID in each event's `BasicProperties`; use this identifier in the return listener to know which event was returned.
2. Track publish sequence numbers for publisher confirms when needed; the Java client offers `Channel#getNextPublishSeqNo()` in confirm mode.
3. Keep **routed/returned, acked/nacked, timed out** states separate and only mark success when contract guarantees are met.
4. Avoid sharing a single Java `Channel` arbitrarily across concurrent publishing threads; use dedicated channels or appropriate serialization/synchronization.

`basicPublish` not throwing an exception **does not mean** you can delete the outbox record or treat the transaction as complete.

## 8. Testing a separate alternate exchange

To avoid altering the attributes of the already-created `lab.unroutable.direct` exchange, use a **new** exchange name. Example:

```java
String mainExchange = "lab.unroutable.with-ae";
String backupExchange = "lab.unroutable.backup";
String backupQueue = "lab.unroutable.backup.q";

channel.exchangeDeclare(
        backupExchange, BuiltinExchangeType.FANOUT, true);
channel.queueDeclare(backupQueue, true, false, false, null);
channel.queueBind(backupQueue, backupExchange, "");

// When using AMQP exchange declaration arguments,
// RabbitMQ supports alternate-exchange via argument "alternate-exchange".
Map<String, Object> args = new HashMap<>();
args.put("alternate-exchange", backupExchange);

channel.exchangeDeclare(
        mainExchange,
        BuiltinExchangeType.DIRECT,
        true,   // durable
        false,  // autoDelete
        args
);

// Do not bind key orders.unknown on mainExchange.
channel.confirmSelect();
channel.basicPublish(
        mainExchange, "orders.unknown", true,
        MessageProperties.PERSISTENT_TEXT_PLAIN,
        "event-no-primary-route".getBytes(StandardCharsets.UTF_8));
channel.waitForConfirmsOrDie(5_000);
```

This is a **code snippet** assuming `channel`, `BuiltinExchangeType`, `MessageProperties`, `Map`, and `HashMap` exist. The backup exchange is fanout and bound to the backup queue, so messages with no route on the main exchange can still be retained in `lab.unroutable.backup.q`.

**Important caveat:** if you **already declared** an exchange with the same name without the `alternate-exchange` argument or with a different value, redeclaring may fail with `PRECONDITION_FAILED (406)`. Do not use this lab snippet to modify production exchanges directly; for long-lived resources, consider **policies** and topology governance.

### How to prove the AE worked?

1. Verify the backup queue has a proper binding.
2. Publish `orders.unknown` to the main exchange.
3. Check `messages_ready` on `lab.unroutable.backup.q` or consume a message from the backup queue.
4. Verify the routing key and headers/payload.
5. Register a return callback and confirm **no return occurs when AE routes successfully**; do not rely solely on the absence of a return as proof because the callback might not be wired or the client may have disconnected.

If data must survive restarts, in addition to durable exchanges/queues you need **persistent messages**, publisher confirms, proper storage, and sound broker operations; an AE does not turn transient messages into persistent ones.

## 9. Spring AMQP: publisher returns and confirms

In Spring Boot using `spring-boot-starter-amqp`, enable configuration:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Meaning:

- `publisher-confirm-type: correlated`: enables correlated publisher confirms, tying confirm state to `CorrelationData`.
- `publisher-returns: true`: enables receiving unroutable message notifications.
- `template.mandatory: true`: tells the broker to return unroutable messages.

Then configure callbacks on `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.stereotype.Component;

import jakarta.annotation.PostConstruct;
import java.util.UUID;

@Component
public class PublishingObserver {

    private final RabbitTemplate rabbitTemplate;

    public PublishingObserver(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostConstruct
    public void configureCallbacks() {
        rabbitTemplate.setReturnsCallback(returned -> {
            System.err.println("UNROUTABLE: code=" + returned.getReplyCode()
                    + ", reason=" + returned.getReplyText()
                    + ", exchange=" + returned.getExchange()
                    + ", routingKey=" + returned.getRoutingKey());

            // Production: report failure by message/event ID,
            // do not merely log and discard data.
        });

        rabbitTemplate.setConfirmCallback(
                (correlation, ack, cause) -> {
                    String id = correlation == null
                            ? "<no-correlation>"
                            : correlation.getId();

                    if (ack) {
                        System.out.println(
                                "Broker confirmed publish id=" + id);
                    } else {
                        System.err.println("Broker NACK id=" + id
                                + ", cause=" + cause);
                    }
                });
    }

    public void send(String body) {
        CorrelationData correlation =
                new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.unknown",
                body,
                correlation);
    }
}
```

**Scope of the example:** assumes `orders.events` exists with appropriate topology for testing. The snippet shows callbacks but **does not yet include a send-state store** or production retry mechanism. `RabbitTemplate` holds only one set of returns/confirm callbacks by direct registration; if multiple components set callbacks on one template, centralize handling in one place or use separate templates.

### In what order do Spring callbacks arrive?

RabbitMQ sends the return before the confirm when a mandatory publish cannot be routed. Spring AMQP has a mechanism coordinating returned messages with `CorrelationData`, allowing confirm callback consumers to inspect returned details when configured appropriately. However:

- Do not use confirm ACK **alone** as a signal of successful routing.
- With concurrent messages, use `CorrelationData`, event/message IDs, and store in-flight state.
- If the return callback already reported a failure, do not delete the unrouted event from the source just because a confirm ACK arrives afterward.
- If a timeout or connection drop occurs, publish status may be **unknown**. Safe retries require stable IDs and idempotent consumers.

### Spring listeners do not replace publisher returns

`@RabbitListener` only reads messages **that entered a queue**. If a message is dropped at the exchange because no binding matched, there will be no consumer exception, no listener retry, and no consumer-configured DLQ entry.

This is why pipelines need protection **before the queue** via mandatory/returns or alternate exchanges, as well as protection **after the queue** via consumer acks, retries, and dead-lettering.

## 10. Diagnostic workflow when published messages do not reach consumers

### Step 1 — Verify the exchange actually received the publish

- Is the publisher using the right **vhost** and **exchange name**?
- Does the exchange exist? Using `""` means the **default exchange**, not `"amq.direct"`.
- Does the producer have `write` permission on the exchange?
- Was there a channel or connection close exception due to `NOT_FOUND`/`ACCESS_REFUSED`?

If the exchange does not exist, this is not a "no matching binding" issue. The broker usually closes the channel with a protocol error; fix topology or exchange name first.

### Step 2 — Check routing key and binding by exchange type

- Direct: does routing key **equal** binding key?
- Topic: do `*`/`#` patterns match the right number of words?
- Fanout: does the exchange have bindings to queues?
- Headers: are required headers and `x-match` exact?
- Default exchange: does the routing key equal a **queue name in the same vhost**?

A tiny typo is often enough to turn a critical event unroutable.

### Step 3 — Inspect queues and bindings

On a node/container with RabbitMQ CLI:

```bash
# Status of exchanges.
rabbitmqctl list_exchanges -p / name type durable

# Exchange → queue bindings.
rabbitmqctl list_bindings -p / source_name destination_name \
  destination_kind routing_key

# Queues and delivery states.
rabbitmqctl list_queues -p / name durable messages_ready \
  messages_unacknowledged consumers
```

When using Docker Compose with a `rabbitmq` service, prepend `docker compose exec rabbitmq` before `rabbitmqctl`.

Check if the queue exists, was removed by auto-delete/exclusive, or is in the right vhost. If the queue exists and bindings are right, the message might have entered the queue and been acked by another consumer, be sitting unacked, expired via TTL, evicted by a policy, or moved via DLX.

### Step 4 — Check returns, confirms, and AE

- Is `mandatory=true` set? Is the return listener registered **before** publishing?
- Are publisher confirms enabled and are NACKs/timeouts handled?
- Does the exchange have an `alternate-exchange` via policy/arguments? The message may be in the backup queue.
- Is there an outbox/event-state store to trace messages sent but not routed?
- Are there metrics for unroutable drops/returns, messages in the AE queue, confirm latencies, and channel errors?

If an AE exists, do not conclude primary routing succeeded merely because no return appeared.

### Step 5 — Reproduce in a controlled environment

Use a dedicated lab exchange and two routing keys:

```text
orders.created → has binding
orders.missing → no binding
```

Publish the same payload with `mandatory=false` and `mandatory=true`, observing callbacks/queues. Then configure an AE to verify the fallback path. Never modify/delete production bindings just to reproduce a failure scenario.

## 11. Designing responses appropriate to message criticality

| Message type | Tolerance for loss | Recommended response when unroutable |
| --- | --- | --- |
| Telemetry that can be re-sampled or is non-critical | Bounded | Monitor metrics, sampling, low-severity alerts |
| Notifications resendable from database | Per SLA | Mandatory/returns, send state, bounded retries |
| Business event `order.created` | Usually cannot be silently lost | Outbox/durable event source, mandatory/returns, AE if suitable, remediation workflow |
| Request command requiring a consumer | Usually needs accountability | Provision queue/binding beforehand, publisher confirms + returns, managed retries |
| Retry/DLQ message being republished | Must not lose error evidence | Confirm publish to new target before acking/deleting source, idempotency |

### 11.1. Do not infinitely retry an unmatched routing key

If no binding exists, retrying 10,000 times with the same exchange and routing key **will not make the broker create the binding**. Instead of tight retries:

1. Mark the event as `ROUTING_FAILED`, recording exchange/routing key/ID.
2. Alert the topology-owning team.
3. Inspect permissions, queues, bindings, and contract version.
4. Fix the topology first.
5. Replay in a controlled way from the source/outbox or fallback queue, with deduplication.

### 11.2. Outbox and publisher confirms complement each other

A safer flow:

```mermaid
sequenceDiagram
    participant A as Order Service
    participant DB as Database / Outbox
    participant R as RabbitMQ
    participant Q as Billing queue
    A->>DB: Commit order + outbox event
    A->>R: Publish event with stable ID, mandatory=true
    alt Route exists
        R->>Q: Enqueue event
        R-->>A: Publisher confirm ACK
        A->>DB: Mark sent per policy
    else No route
        R-->>A: basic.return(NO_ROUTE)
        R-->>A: Publisher confirm ACK
        A->>DB: Mark routing failed / retry later
    end
```

Even with an outbox, if the publisher receives an ACK and disconnects before persisting the `sent` state, it may republish the same event. Therefore, consumers still need **idempotency**, e.g., using a stable `eventId` and a unique constraint in the database.

### 11.3. Security and operational concerns

- Do not grant `configure=.*` to every publisher so it can "auto-fix bindings"; topology should be managed by owners/provisioners.
- Restrict `write` permissions by exchange and vhost; fallback/AE queues may hold sensitive payloads requiring tight access control.
- Watch disk/memory alarms when an AE queue builds a large backlog; the system needs thoughtful quotas, TTL/length policies, and runbooks.
- For **quorum queues**, storage/replication capacity affects durability confirmation after routing; an AE does not replace quorum availability.
- Monitor publisher returns/NACKs/timeouts in cluster observability alongside Ready/Unacked, retries/DLQ, and consumer throughput.

## 12. Common errors

| Symptom | Cause | Fix |
|---|---|---|
| `basicPublish` throws no error, yet queue is empty | Unmatched binding, `mandatory=false`, or consumer already processed it | Enable mandatory/returns; check Ready/Unacked and bindings |
| Confirm ACK received, yet event did not reach queue | Publish was handled, but may be unroutable | Distinguish returns from confirms |
| `basic.return(312, NO_ROUTE)` | No matching target on routing path | Inspect routing key, bindings, vhost, queue existence |
| No return received despite wrong key | `mandatory=false`, unregistered callback, or AE routed it | Check return capture config and AE |
| `NOT_FOUND` on publish | Misspelled/non-existent exchange | Declare exchange via owner or fix name |
| `PRECONDITION_FAILED` when adding AE | Redeclared existing exchange with different arguments | Use policies/migration; avoid arbitrary x-args changes |
| Queue name is right, yet consumer sees no message | Wrong vhost, message unacked/acked, TTL/DLX, or another queue took it | Check deliveries and queue metrics |
| AE queue fills up rapidly | Mass routing errors or publisher continuously sending wrong keys | Alert, stop bad source, fix topology, control backlog |
| Configured DLX, but failed to catch initially unroutable messages | DLX only triggers after a message enters a queue and is dead-lettered | Add returns/AE at the exchange |
| Continuous retries do not clear `NO_ROUTE` | Binding does not exist, not a transient network error | Cut tight retry loop, fix topology, replay in controlled way |
| Spring returns callback never fires | Missing `publisher-returns`/`mandatory` or wrong template instance | Check `RabbitTemplate`, config, and callback |
| Publisher cannot tell confirms apart across multiple messages | Not tracking sequences/`CorrelationData` | Use stable IDs, in-flight state, and safe handlers |

## 13. Review questions and answers

**Question 1.** Exchange `orders.events` (direct) only has binding key `orders.created`. A publisher sends key `orders.paid` with `mandatory=false` and gets a confirm ACK. Is the Billing queue guaranteed to receive the event?

**Answer:** No. Without another binding or an alternate exchange, the event has no route and is dropped. Confirm ACK does not prove the message reached a queue.

**Question 2.** Keep the same topology as Question 1, but use `mandatory=true`. What signals does the publisher receive?

**Answer:** The broker sends `basic.return` with `NO_ROUTE` (typically code 312); when confirms are enabled, the broker can still ACK the processed publish, after the return.

**Question 3.** A queue is properly bound, yet all consumers are offline. Is the message unroutable?

**Answer:** No. The message can still be enqueued; having no consumers yet is a post-routing delivery/processing concern, not a missing binding.

**Question 4.** Why do you still need mandatory/returns if publisher confirms are enabled?

**Answer:** Confirms answer how the broker handled the publish; returns tell you a mandatory message **found no receiving queue**. The two signals answer two different questions.

**Question 5.** A fanout alternate exchange has a backup queue. A publisher sends a key matching no primary binding with `mandatory=true`, and sees no return. Could this mean primary routing succeeded?

**Answer:** The AE may have received and routed the event into the backup queue. Check the backup queue itself; never deduce the message reached the business queue.

**Question 6.** A message enters the Billing queue and the consumer calls `basicNack(requeue=false)`. Is this a use case for AE or DLX?

**Answer:** The queue's **DLX** (if configured), because this is a **post-enqueue** failure, not an unroutable publish at the initial exchange.

**Question 7.** On a topic exchange, does binding `orders.*` match routing key `orders.created.eu`?

**Answer:** No. `*` matches exactly **one word**, whereas `orders.created.eu` has an extra word. A pattern like `orders.#` would match if appropriate to the design.

**Question 8.** A producer received `basic.return(NO_ROUTE)`. Should it immediately retry infinitely with the same routing key to "wait for the broker to stabilize"?

**Answer:** No. If caused by wrong topology/missing binding, tight retries will not resolve it. Alert, fix the route, and perform a controlled replay.

**Question 9.** A producer publishes to a non-existent exchange. Will RabbitMQ send `basic.return(NO_ROUTE)`?

**Answer:** No. Publishing to a non-existent exchange typically triggers a `NOT_FOUND` channel error, unlike an existing exchange with no matching bindings.

**Question 10.** Can an outbox event be marked as successfully sent solely upon receiving a confirm ACK, even if `basic.return` was received beforehand?

**Answer:** No, if the business requirement is that the event must enter a business queue. Return indicates routing failed; keep the failure/pending-fix state and replay.

## 14. Checklist for designing a reliable publisher

- Are **vhost, exchange name, and routing key** verified against the topology source of truth?
- Are **exchange type/bindings** appropriate (`direct`/`topic`/`fanout`/`headers`), and do target queues exist before opening traffic?
- Are **unroutable and no-consumer** states distinguished via Ready/Unacked metrics and returns?
- For events requiring a destination, are **`mandatory=true` and return handling** configured?
- Are **publisher confirms** enabled with handling for ACK/NACK, timeouts, and connection loss?
- Is there a stable **correlation/event ID** to match callbacks and handle retries?
- Is an **alternate exchange** configured when misrouted messages must be retained, and is the backup queue monitored?
- Are **AE and DLX** given clear roles, without confusing pre-queue routing errors with post-queue consumer errors?
- Is there an **outbox/bounded retry** for critical messages along with consumer idempotency?
- Are AMQP permissions, TLS, secrets, vhosts, and **topology ownership** clearly defined?
- Do backup, retry, and DLQ queues have sensible load/retention limits and alerts?
- Are there integration tests covering **match**, **unmatched + mandatory=false**, **unmatched + mandatory=true**, **AE**, **reconnect**, and **binding migration**?

## 15. Summary

**A message matching no binding on an exchange is unroutable.** If no alternate path exists:

- With **`mandatory=false`**, the broker typically **drops** the message and sends no `basic.return`.
- With **`mandatory=true`**, the broker returns the metadata and payload via **`basic.return(NO_ROUTE)`**.
- **Publisher confirm ACK can still appear** in both cases because confirm does not mean a queue received the message.
- An **alternate exchange** can route the message to a fallback queue; a **dead-letter exchange** handles messages already in a queue that meet dead-letter conditions.
- A bound queue with no consumers **is not** an unroutable case.

In business-critical RabbitMQ systems, design **correct topology + mandatory/returns + publisher confirms + persisted send state + consumer acknowledgements/idempotency + retry/DLQ + observability**. Each layer solves a different failure mode; no single flag guarantees end-to-end exactly-once message processing.

### References

- [RabbitMQ — Publishers: Message Routing and Unroutable Messages](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html)
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies)
