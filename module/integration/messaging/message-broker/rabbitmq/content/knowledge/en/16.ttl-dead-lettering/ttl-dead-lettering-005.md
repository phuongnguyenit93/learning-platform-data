# Dead-Letter Routing Keys and the Path to Error-Handling Queues

In RabbitMQ, a message is not always processed successfully by a consumer. It can be rejected, reach its **time-to-live (TTL)** in the queue, or be evicted due to load limits. When a queue is configured with a **dead-letter exchange (DLX)**, RabbitMQ can **republish the message** to another exchange instead of discarding it outright. That exchange routes the message according to a **routing key** to one or more queues dedicated to error handling.

Even a small misconfiguration can break the error-handling pipeline: a source queue sets `x-dead-letter-exchange`, yet the **dead-letter routing key does not match any binding to the error queue**; or the DLX does not exist, the DLQ was deleted, or the target queue is unavailable. In that case, the message may **never be retained in the DLQ**, even though the publisher previously received a confirm ACK for the initial publish.

This lesson belongs to the **TTL and dead lettering** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging systems using exchanges, queues, bindings, and routing, with Java client or Spring AMQP, alongside publisher confirms, consumer acknowledgements, retries, quorum queues, load limits, security, and cluster operations.

> **Core rule:** Dead-lettering is **a re-routing step through an exchange**. `x-dead-letter-exchange` selects the **destination exchange**; `x-dead-letter-routing-key` (if present) sets the **routing key used when dead-lettering**; and the **binding from the DLX to the DLQ** is what decides whether the message enters the error queue. Enabling a DLX **does not auto-create a DLQ**, does not guarantee every failed message is preserved, and does not equate to safe retries.

## 1. Three Layers on the Path: Source Queue → DLX → DLQ

Suppose Orders Service publishes `order.created` to the main processing queue `orders.work`. A consumer receives the message, finds an unprocessable payload, and calls `basicReject(tag, false)`.

```mermaid
flowchart LR
    P["Orders publisher"] -->|"basic.publish key=order.created"| X["Exchange orders.events<br/>direct"]
    X -->|"binding: order.created"| Q["Queue orders.work<br/>source queue"]
    Q -->|"Reject requeue=false / TTL / maxlen ..."| DX["Dead-letter exchange<br/>orders.dlx (direct)"]
    DX -->|"routing key=orders.failed<br/>binding: orders.failed"| DQ["Queue orders.failed<br/>dead-letter queue"]
    DQ --> H["Error handler / triage / re-drive"]
```

**On the main path:** the publisher sets `routingKey=order.created`; exchange `orders.events` checks bindings and places the message in `orders.work`.

**On the dead-letter path:** the **source queue `orders.work`** itself carries the dead-letter configuration:

```text
dead-letter-exchange:      orders.dlx
dead-letter-routing-key: orders.failed
```

When a dead-letter condition occurs, RabbitMQ republishes the message to exchange `orders.dlx` with routing key `orders.failed`. Because the DLX is a **direct exchange**, DLQ `orders.failed` receives the message only if a matching binding exists, for example:

```text
source exchange: orders.dlx
destination queue: orders.failed
binding key:       orders.failed
```

**Conclusion:** the destination queue name and routing key **may share the same string by naming convention**, yet they are two distinct entities. There is no RabbitMQ rule treating `x-dead-letter-routing-key` automatically as a queue name, except in the special case of the **default exchange**.

### Four Entities With Separate Responsibilities

| Component | Example | Role |
| --- | --- | --- |
| Source queue | `orders.work` | Holds primary deliveries; defines the applicable dead-letter conditions and settings |
| Dead-letter exchange (DLX) | `orders.dlx` | **Re-routes** dead-lettered messages |
| Dead-letter routing key | `orders.failed` | Key used by the broker to route the message through the DLX when configured |
| Dead-letter queue (DLQ) | `orders.failed` | Stores failed messages routed to it; has its own consumers, retention, and workflow |

**DLX is an exchange; DLQ is a queue.** Ordinary exchanges do not store queued backlogs. Declaring only a DLX without a valid DLQ/binding **does not complete the error-handling path**.

## 2. Which Conditions Turn a Message Into a Dead Letter?

RabbitMQ can dead-letter a message when the source queue has a DLX and one of the supported conditions occurs:

| Condition | Example | Typical Dead-Letter Reason | Notes |
| --- | --- | --- | --- |
| Consumer rejects without requeue | `basicReject(tag, false)` or `basicNack(tag, false, false)` | `rejected` | Does not apply when `requeue=true` |
| Message TTL expires | Per-message TTL or source queue TTL | `expired` | Not guaranteed to move at the exact wall-clock TTL instant |
| Queue exceeds capacity limit | Appropriate `max-length`/overflow policy | `maxlen` | Exact behavior depends on queue type and overflow policy |
| Quorum queue exceeds delivery limit | Message redelivered multiple times and hits configured cap | `delivery_limit` | Tied to quorum queue/version semantics |

Beyond those triggers, not every exception in consumer code dead-letters automatically. For instance, if a listener throws an exception while the container is configured for **infinite requeueing**, the message loops back into the source queue indefinitely instead of going to the DLQ.

### 2.1. Reject/NACK Differ in `requeue`

```java
channel.basicReject(deliveryTag, false);
// rejects one delivery; if a valid DLX exists, can dead-letter

channel.basicNack(deliveryTag, false, false);
// rejects one delivery; if a valid DLX exists, can dead-letter

channel.basicNack(deliveryTag, false, true);
// requests requeue to the current queue, NOT forwarding to DLX
```

`basicReject` has no `multiple` parameter. `basicNack` can reject multiple outstanding deliveries if `multiple=true`, which requires extreme care under concurrent processing. `deliveryTag` is valid only on the **consuming channel** that received that delivery; duplicate ACK/NACK or using the wrong channel can cause `406 PRECONDITION_FAILED`.

### 2.2. TTL: Message Expiring in the Source Queue

If a queue has `message-ttl`, messages not taken by a consumer before expiration can be dead-lettered. When the source queue has a DLX, RabbitMQ performs an internal publish to the DLX as configured.

```text
orders.work:
  message-ttl = 60000 ms
  dead-letter-exchange = orders.dlx
  dead-letter-routing-key = orders.failed

Message waits past TTL per queue semantics
       ↓
Dead-lettered to orders.dlx, key=orders.failed
       ↓
Matching binding → queue orders.failed
```

Do not confuse **message TTL** with **queue expiration** (`x-expires`): a queue deleted due to inactivity **does not promise to dead-letter all messages inside the queue**. Also never confuse TTL with HTTP request timeouts, RabbitMQ consumer ACK timeouts, or business deadlines.

### 2.3. Expiration Time and Observation Time Do Not Always Match

Removing/dead-lettering TTL-expired messages can be influenced by queue position, queue type, and broker expiry scan timing. Therefore, **never use a TTL queue as a millisecond-precision scheduler**. If you need tighter delays or multiple schedules, evaluate dedicated schedulers or delayed-delivery features and test on your broker version.

### 2.4. Quorum Delivery Limit Is Another Dead-Letter Path

Quorum queues can cap unsuccessful redeliveries. Once exceeded, the message can be dead-lettered with reason `delivery_limit` if a DLX is configured. This **does not mean every NACKed message immediately enters the DLQ**: `requeue=true`, delivery count, leader recovery, and limit policies must all be considered together.

## 3. `x-dead-letter-exchange`: Specifies an Exchange, Not a Queue

The source queue needs the name of the exchange RabbitMQ will use when dead-lettering a message:

```text
x-dead-letter-exchange = orders.dlx
```

Exchange `orders.dlx` must exist and have a compatible type/bindings **at the moment the broker performs dead-lettering**. If the DLX does not exist or routes to no queue, the message may not reach the intended error handler; do not assume the broker auto-creates exchanges or holds messages indefinitely waiting for a DLX to appear.

### 3.1. Declaring a DLX Like Any Normal Exchange

```java
channel.exchangeDeclare(
        "orders.dlx",
        com.rabbitmq.client.BuiltinExchangeType.DIRECT,
        true); // durable exchange
```

**Durable exchange** means the **exchange definition** survives restarts, not that the exchange stores queued messages. To keep failed messages across broker restarts, the DLQ also needs appropriate durability/type and an explicit retention design.

### 3.2. Different Exchange Types Can Serve as a DLX

| DLX Type | How Does the Dead-Letter Routing Key Act? | Best Suited For |
| --- | --- | --- |
| `direct` | Binding key must **equal** routing key | One or a few explicitly named error routes |
| `topic` | Matches `*`/`#` against routing key | Grouping errors by domain or workload |
| `fanout` | Ignores routing key for target selection | Fanning out dead letters to all bound queues |
| `headers` | Matches binding headers per semantics | Cases with explicit header routing contracts |

When the goal is **one specific DLQ for one source queue**, `direct` with a stable routing key is easiest to audit. When classifying by domain, `topic` helps, provided patterns are thoroughly tested to avoid dead letters hitting unintended queues.

### 3.3. `DLX` Is Not Strictly a Retry Feature

Failed events can be **routed to a DLQ for manual triage** rather than sent back to the main queue. Retrying requires a **separate decision**: is the error recoverable, what is the max attempt count, backoff, priority, per-key ordering, and behavior when the DLQ is full?

## 4. `x-dead-letter-routing-key`: Changing the Routing Key Upon Dead-Lettering

A source queue can specify the routing key used for dead-lettering:

```text
x-dead-letter-exchange    = orders.dlx
x-dead-letter-routing-key = orders.failed
```

When `x-dead-letter-routing-key` is present, RabbitMQ uses **this value** to route the message through the DLX instead of keeping the original routing keys by default. This is a property of the **source queue**, not something publishers are required to supply.

### 4.1. Key-Override Example

```text
Publisher:
  exchange   = orders.events
  routingKey = order.created

Source queue orders.work:
  DLX        = orders.dlx
  DLRK       = orders.failed

DLX orders.dlx (direct):
  binding key = orders.failed
  destination = orders.failed [queue]
```

The message enters the main queue via `order.created` and then **dead-letters with key `orders.failed`**. You do not bind the DLQ with `order.created` in this design.

### 4.2. When Dead-Letter Routing Key Is NOT Configured

If a source queue specifies a DLX yet **omits** `dead-letter-routing-key`, RabbitMQ uses the message's **original routing key or keys** when dead-lettering, per applicable semantics:

```text
Publisher routingKey=order.created
orders.work: DLX=orders.dlx, NO dead-letter-routing-key
orders.dlx: direct exchange

To reach the DLQ:
  orders.dlx binding key = order.created
```

If you only bind `orders.dlx → orders.failed` with key `orders.failed` while dead-lettered messages carry `order.created`, **no binding matches**, and messages fail to arrive in the DLQ as expected.

When a message has multiple routing keys or uses `CC`/complex exchange topologies, RabbitMQ can preserve and reuse the **original set of routing keys** per its semantics. Do not base correctness on assuming a single routing key if publishers/topologies can supply multiple keys; verify on your actual broker version.

### 4.3. Configurations That Look Similar Yet Produce Different Results

| Source DLX | Source DLRK | DLX Direct Binding | Publisher Routing Key | Outcome When Dead-Lettered |
| --- | --- | --- | --- | --- |
| `orders.dlx` | `orders.failed` | `orders.failed` → DLQ | `order.created` | **Routed to DLQ** |
| `orders.dlx` | *not set* | `orders.failed` → DLQ | `order.created` | **Binding mismatch** |
| `orders.dlx` | *not set* | `order.created` → DLQ | `order.created` | **Routed to DLQ** |
| `orders.dlx` | `orders.fail` | `orders.failed` → DLQ | `order.created` | **Binding mismatch** |
| *no DLX set* | `orders.failed` | DLX/DLQ exist elsewhere | `order.created` | **No dead-letter route configured** |

**Common trap:** a dead-letter routing key works **only when a DLX is configured**. It is not a directive moving messages straight to a queue sharing that name.

## 5. Source Queue and DLQ Belong to One Complete Topology

A minimal topology test must verify **both the primary path and the error-handling path**:

```mermaid
flowchart TB
    X["orders.events<br/>direct"] -->|"order.created"| Q["orders.work"]
    Q -->|"DLX=orders.dlx<br/>DLRK=orders.failed"| DX["orders.dlx<br/>direct"]
    DX -->|"binding orders.failed"| DQ["orders.failed<br/>durable DLQ"]
    DQ --> T["Triage/monitoring<br/>or controlled re-drive"]
```

| Entity | Must Verify | Example |
| --- | --- | --- |
| Main exchange | Exists, type, durability, publish permissions | `orders.events` / direct |
| Source queue | Exists, type, TTL/overflow/consumers, DLX/DLRK | `orders.work` |
| Main binding | Valid source routing key | `order.created` |
| Dead-letter exchange | Exists at dead-letter time, type, durability, permissions | `orders.dlx` / direct |
| Dead-letter routing key | Matches DLX routing conditions | `orders.failed` |
| DLQ binding | Links the DLX to the right target queue | `orders.failed` → `orders.failed` |
| Dead-letter queue | Exists, durable/type, retention/consumers | `orders.failed` |
| Error handling | Owner, triage/retry procedure, data limits | Error processor |

**Same vhost:** exchange, source queue, and DLQ in this example reside in the same **RabbitMQ virtual host**. Never write `dead-letter-exchange` as a URL or an exchange name in another vhost expecting RabbitMQ to hop across vhosts automatically; cross-vhost movement requires a dedicated mechanism or application.

## 6. Configuring DLX/DLRK via Policy or `x-arguments`?

RabbitMQ supports configuring dead-letter exchange/routing key via **policies** or **queue optional arguments**. Operationally, **policies are generally preferred** because configuration can be updated without deleting/redeclaring queues holding backlogs.

### 6.1. Policy Configuration (Recommended When Platform Manages Topology)

Example in vhost `/rabbitmq-lab`, targeting solely the queue named `orders.work`:

```bash
rabbitmqctl set_policy -p /rabbitmq-lab ORDERS_DLX '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --apply-to queues
```

Then inspect:

```bash
rabbitmqctl list_policies -p /rabbitmq-lab
rabbitmqctl list_queues -p /rabbitmq-lab \
  name arguments policy effective_policy_definition
```

Depending on the RabbitMQ version, CLI field names or policy display may vary; you can use Management UI/API to inspect the effective configuration. Trailing `\` in examples is POSIX shell syntax; in PowerShell, place the command on one line and adjust JSON quoting for your shell.

**Distinguish the two configuration layers:**

- `x-dead-letter-exchange` and `x-dead-letter-routing-key`: **queue arguments** used in AMQP declaration.
- `dead-letter-exchange` and `dead-letter-routing-key`: **keys in a RabbitMQ policy definition**.

Never pass a policy JSON object whose keys lack `x-` into `queueDeclare(args)` expecting the broker to treat them identically.

### 6.2. Direct Configuration via Queue Arguments

```java
Map<String, Object> arguments = Map.of(
        "x-dead-letter-exchange", "orders.dlx",
        "x-dead-letter-routing-key", "orders.failed");

channel.queueDeclare(
        "orders.work",
        true, false, false,
        arguments);
```

This works when an application **exclusively owns** the queue from inception and deployments stay consistent. However, hardcoded queue arguments **cannot be changed by redeclaring the same name** with new values. RabbitMQ can return `406 PRECONDITION_FAILED` for inequivalent declarations.

### 6.3. Configuration Precedence and Post-Deploy Changes

| Mechanism | Advantage | Limitation |
| --- | --- | --- |
| **Policy** | Updates matching queues without redeclaring them | Requires policy admin permissions, precise pattern, and checking effective state |
| **Hardcoded queue arguments** | Travels alongside code/IaC declarations, clear in demos | Hard to change on existing queues; conflicts if multiple services declare |
| **Operator policy** | Platform enforces safety caps/rules at ops layer | Has distinct precedence rules; inspect effective settings rather than assuming arbitrary overrides |

**Precedence warning:** when a key is defined in both client-supplied `x-arguments` and a user policy, the **client-declared argument typically takes precedence**. Adding a new policy may **not change** the effective DLX/DLRK of a queue that was hardcoded at declaration. Always inspect **effective arguments/policy** on the queue rather than merely checking whether `set_policy` succeeded.

For operator policies, precedence/merging rules depend on setting type and version. Do not assume "every policy overrides every argument."

### 6.4. Topology Rollout Order

A manageable sequence:

1. Create durable **DLX** `orders.dlx`.
2. Create durable **DLQ** `orders.failed`.
3. Bind `orders.failed` to `orders.dlx` with key `orders.failed`.
4. Create the main exchange and source queue/binding.
5. Apply the DLX/DLRK policy to the source queue, **or** declare the source queue with the right `x-arguments` if using that approach.
6. Verify effective configuration and test with **one synthetic rejected message**.

This order avoids a window where the source queue dead-letters messages before the DLX/target queue is declared. If infrastructure constraints require creating the source first, establish a plan to protect failed messages generated while topology is incomplete.

## 7. Java Client: Declaring Complete Topology and Testing Dead-Lettering

Example using **RabbitMQ Java client** with a **direct main exchange**, a source queue, a DLX, a DLQ, and matching bindings. Run only in a **development/test** vhost you own.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public class DeadLetterRouteLab {
    private static final String MAIN_EXCHANGE = "orders.events";
    private static final String WORK_QUEUE = "orders.work";
    private static final String MAIN_KEY = "order.created";
    private static final String DLX = "orders.dlx";
    private static final String DLQ = "orders.failed";
    private static final String DEAD_KEY = "orders.failed";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/rabbitmq-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                     factory.newConnection("orders-dlx-lab-publisher");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    MAIN_EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

            // Error-handling queue created and bound first.
            channel.queueDeclare(DLQ, true, false, false, null);
            channel.queueBind(DLQ, DLX, DEAD_KEY);

            // LAB: uses queue arguments. Production usually prefers policies.
            Map<String, Object> arguments = Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", DEAD_KEY);

            channel.queueDeclare(
                    WORK_QUEUE, true, false, false, arguments);
            channel.queueBind(WORK_QUEUE, MAIN_EXCHANGE, MAIN_KEY);

            String eventId = UUID.randomUUID().toString();
            String json = "{\"eventId\":\"" + eventId
                    + "\",\"type\":\"ORDER_CREATED\"}";
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .build();

            channel.confirmSelect();
            channel.basicPublish(
                    MAIN_EXCHANGE, MAIN_KEY, true,
                    props, json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(10_000);

            System.out.println(
                    "Broker confirmed initial publish: " + eventId);
        }
    }
}
```

After running, the message **stays in source queue `orders.work`** rather than jumping directly to the DLQ because it has not been rejected, expired, or evicted. That is worth noting: `x-dead-letter-exchange` **does not route newly published messages straight to the DLQ**.

**Prerequisites:** vhost `/rabbitmq-lab` exists, the account has required permissions, and no conflicting arguments exist on identically named queues; no competing consumer takes messages from the test queue. This is **lab code**, omitting returned-message recovery, retry/outbox, TLS, and full channel error handling. In production, use publisher confirms **and** returned-message/routing handling with `mandatory=true` before concluding the initial publish reached the right queue.

### 7.1. Test Consumer Deliberately Rejecting to Observe the DLQ

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

public class RejectIntoDlqLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/rabbitmq-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                     factory.newConnection("orders-dlx-lab-consumer");
             Channel channel = connection.createChannel()) {

            // Only verify the queue exists; do not redeclare with differing arguments.
            channel.queueDeclarePassive("orders.work");
            GetResponse delivery = channel.basicGet("orders.work", false);
            if (delivery == null) {
                System.out.println("Source queue is empty");
                return;
            }

            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProps().getMessageId();
            System.out.println("Reject test event " + eventId);

            // requeue=false: broker applies the source queue's DLX/DLRK.
            channel.basicReject(tag, false);
        }
    }
}
```

Afterward, use the Management UI on the **test DLQ** or a test DLQ consumer to inspect `eventId`, **message body**, **dead-letter headers**, and ready count.

**Never call `basicGet` on a production queue just to test the DLQ.** `basicGet` actually pulls a delivery from the queue; rejecting it will send a real business message to the DLQ.

### 7.2. Why Doesn't `basicReject` Take a Routing Key Parameter?

`basicReject` only sends the **delivery tag** and whether to **requeue**. The routing key for dead-lettering is determined by the **source queue's configuration**, not by an arbitrary parameter on `basicReject`.

```text
Consumer: basicReject(tag=17, requeue=false)
RabbitMQ: checks source queue DLX=orders.dlx, DLRK=orders.failed
RabbitMQ: republishes internally via orders.dlx
RabbitMQ: matching direct binding → orders.failed queue
```

If you want to send messages to different error queues **depending on the error type**, a single source queue with a fixed DLX/DLRK is usually **not enough**. You can separate source queues by business type, use topic DLX routing per contract, or **have the application explicitly publish a new error event** with tailored metadata/routing. When republishing manually and ACKing the input, handle failure windows with confirms, outbox, and idempotency.

## 8. Checking Results in the Dead-Letter Queue

Once the source consumer rejects with `requeue=false`, verify:

| What to Verify | Expected in Example | Why It Matters |
| --- | --- | --- |
| Source queue | `orders.work` no longer shows that delivery in ready/unacked after reject | Confirms the message left the main flow |
| Dead-letter exchange | `orders.dlx` exists, `direct` | Broker has an exchange for re-routing |
| Dead-letter routing key | `orders.failed` on source queue | Does not use `order.created` when overridden |
| DLX binding | Key `orders.failed` to queue `orders.failed` | Matching route exists |
| DLQ | Message with same `eventId` appears if transfer succeeds | Confirms data arrived at error destination |
| History headers | Contains dead-letter reason/source queue when broker adds them | Helps diagnose why the message entered the DLQ |
| Business processing | Not yet considered complete | DLQ is a waiting area for error handling, not completion |

If the DLQ is empty, **do not immediately conclude** RabbitMQ dropped the message. Check whether the source truly rejected with `requeue=false`, which queue received the delivery, TTL/consumer state, effective DLX/DLRK/policies, bindings, and whether **another DLQ consumer** read and ACKed the message right away.

## 9. Spring AMQP: Declaring DLX, DLQ, and Error-Handling Listeners

In Spring Boot / Spring AMQP, topologies can be managed via `DirectExchange`, `Queue`, and `Binding` beans declared by `RabbitAdmin`, if enabled. These remain **RabbitMQ entities**; bean declarations do not turn a DLX into an automatic catch-all for every application exception.

### 9.1. Spring Topology Using Queue Arguments

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderDeadLetterTopology {
    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue ordersFailedQueue() {
        return QueueBuilder.durable("orders.failed").build();
    }

    @Bean
    Binding ordersFailedBinding(
            @Qualifier("ordersFailedQueue") Queue dlq,
            @Qualifier("ordersDlx") DirectExchange dlx) {
        return BindingBuilder.bind(dlq).to(dlx).with("orders.failed");
    }

    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable("orders.work")
                .withArgument("x-dead-letter-exchange", "orders.dlx")
                .withArgument("x-dead-letter-routing-key", "orders.failed")
                .build();
    }

    @Bean
    Binding ordersWorkBinding(
            @Qualifier("ordersWorkQueue") Queue work,
            @Qualifier("ordersEvents") DirectExchange events) {
        return BindingBuilder.bind(work).to(events).with("order.created");
    }
}
```

**Important:** Spring beans create exchanges/queues/bindings on the broker only when an appropriate `RabbitAdmin` executes the declarations with valid permissions and connection/vhost. If the platform uses **policies** for DLX/DLRK, make `ordersWorkQueue()` a durable queue **without hardcoding the two x-arguments**, letting the policy govern effective config; **do not mix both mechanisms unconsciously**.

If queue `orders.work` already exists with different arguments, redeclaring can trigger `406 PRECONDITION_FAILED`. Never delete a production queue just to let the app start; use policies or migrations coordinated by the topology owner.

### 9.2. Spring `AcknowledgeMode.AUTO` and Reject Without Requeue

With `@RabbitListener` and a container configured in **Spring `AcknowledgeMode.AUTO`**, the container typically ACKs when the handler returns normally; when the handler throws an exception, the container applies its error/requeue policy.

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderService service;

    public OrderCreatedListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void onOrderCreated(OrderCreatedEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Missing eventId");
        }

        // Assumes service commits data and deduplicates by eventId.
        service.applyOnce(event.eventId(), event.orderId());
    }
}
```

`OrderCreatedEvent` and `OrderService` are **business types/contracts to implement yourself**. The example assumes a compatible message converter and a Spring listener container in `AcknowledgeMode.AUTO`. Throwing `AmqpRejectAndDontRequeueException` signals the container to reject the delivery **without requeueing** under Spring's exception handling; when the source queue has DLX/DLRK, the broker can dead-letter the message.

**Conditions to verify:**

- Retry interceptors, error handlers, and transaction configs affect when/how exceptions turn into rejects.
- For other exceptions, default requeue behavior can trigger **hot requeue loops** unless retries/backoff are explicitly configured.
- Spring's `AcknowledgeMode.AUTO` **differs** from AMQP `autoAck=true`. Do not call `basicAck` manually inside an `AUTO` listener and let the container ACK a second time.
- Parsing/conversion errors can occur **before entering the listener method**; check the container's default error handler and reject/requeue policy so that path is not missed.
- Do not treat every exception as **permanent**: DB timeouts may be retryable, whereas schema-invalid payloads may need quarantine.

### 9.3. DLQ Consumer: Persist Failure Record Before ACK

An error-handling queue needs an **owner**: a triage service, ticketing/quarantine system, or worker persisting business error logs. A DLQ is not merely a place where messages "disappear from the main queue."

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class FailedOrderTriageListener {
    private final DeadLetterCaseService cases;

    public FailedOrderTriageListener(DeadLetterCaseService cases) {
        this.cases = cases;
    }

    @RabbitListener(queues = "orders.failed")
    public void onFailedMessage(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        Object deaths = message.getMessageProperties()
                .getHeaders().get("x-death");

        // Must persist the case durably, idempotently, and protect payload.
        cases.recordOnce(eventId, message.getBody(), deaths);

        // Under Spring AUTO, the container ACKs the DLQ delivery after normal
        // return. Never ACK before the case is durably saved.
    }
}
```

`DeadLetterCaseService` is a service **you must implement** with transactions, permissions, retention, and idempotency. Some messages may lack `messageId`; production requires an event ID contract or safe quarantine fallback rather than letting `null` deduplicate unrelated messages. `x-death` is populated by the broker per its version semantics; verify actual runtime types instead of casting blindly.

If the triage service fails and the container keeps requeueing inside the DLQ, **the DLQ itself can become overloaded**. Apply bounded retries, error handling, and dedicated alerts for DLQ consumers.

### 9.4. Successful Publish Does Not Prove Successful Dead-Lettering

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This configuration lets the **application's publisher** receive correlated confirms/returns for the initial publish. It **does not turn** future broker dead-lettering from the source queue through the DLX into a publisher callback that the original publisher can await to verify "the message entered the DLQ." To know whether the DLQ received the message, **verify DLX/bindings/queues and observe messages/metrics at the DLQ**.

## 10. Post-Dead-Letter Metadata: `x-death` and Source Info

When RabbitMQ dead-letters a message, the broker can add/update **headers describing dead-letter history**, typically `x-death` and `x-first-death-*`/`x-last-death-*` fields depending on version.

Illustrative example showing **meaning**, not exact raw AMQP table wire representation:

```yaml
messageId: evt-42
headers:
  x-death:
    - queue: orders.work
      exchange: orders.events
      reason: rejected
      count: 1
      routing-keys: [order.created]
  x-first-death-queue: orders.work
  x-first-death-reason: rejected
```

### Useful Fields in History

| Field | Common Meaning | Caution |
| --- | --- | --- |
| `reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` | Do not infer detailed business errors solely from reason |
| `queue` | Source queue for a dead-letter hop | One message can pass through multiple queues |
| `exchange` | Exchange involved when the message was received/routed | Not always the final DLX |
| `routing-keys` | Routing keys from the prior hop | Do not assume this is the new DLRK |
| `count` | Number of dead-letterings aggregated per broker rules | Not equal to how many times handlers executed |
| `time` or timestamp info | Historical timestamp when present | Watch encoding/type and version changes |

RabbitMQ can **compact repeated dead-letterings by queue/reason**, rather than appending a new history object per hop. Thus `x-death` is not an immutable audit log ordered by application assumptions, and **`x-death.count` is not a reliable business retry counter in all designs**.

### 10.1. `x-death` Is Not a Message ID

A message published twice after a timeout can carry the same `eventId` yet represent **two separate publish attempts** with independent dead-letter histories. Use a stable `eventId`/business key and DB idempotency to prevent duplicate processing; `x-death` is only a **message-lifecycle diagnostic signal**.

### 10.2. TTL and Original Expiration

When dead-lettering due to TTL, RabbitMQ can adjust the message's expiration property and record source history so the same initial TTL does not make the message **expire immediately** in the next queue. Never assume a message arriving in the DLQ still holds the `expiration` sent by the publisher. If DLQ retention is needed, **configure a separate TTL for the DLQ** per SLO and test it directly.

### 10.3. Metadata Helps Triage, Not Replace Error Schemas

`reason=rejected` only indicates the consumer rejected without requeue; it does not distinguish **invalid JSON**, **business validation**, or a **misclassified transient error**. A system needing detailed triage should capture:

- `eventId`, `correlationId`, `schemaVersion`, `eventType`.
- A durable **error code** persisted by the application/triage service.
- Failure timestamp, service version, queue/source, and attempt correlation.
- Redrive/retry rules grounded in formal error classification, not just `x-death.count`.

**Security:** never log full bodies containing personal data or tokens in error logs. Headers can hold publisher-supplied values; validate them and restrict access. Broker-added metadata is for observability, not business authorization credentials.

## 11. DLX Routing Still Obeys Exchange Type and Bindings

A dead-letter routing key **does not name a destination queue directly**. The DLX treats the message like an exchange publish and can:

- Route to **one queue** if one binding matches.
- Route to **multiple queues** if multiple bindings for different queues match.
- Route to **no queues** if bindings are missing or the DLX is absent/unavailable.

### 11.1. Direct DLX: One Key, One Expected DLQ

```text
DLX orders.dlx (type=direct)

  binding orders.failed  → orders.failed   [DLQ]
  binding billing.failed → billing.failed  [DLQ]

Source orders.work:  DLRK=orders.failed
Source billing.work: DLRK=billing.failed
```

Each source queue can share **the same DLX** yet use a different DLRK to route to its own DLQ. Using `orders.failed` for both routing key and queue name is purely a **convention**; correctness depends on the binding.

### 11.2. Topic DLX: Grouping Errors by Category

```text
DLX errors.dlx (type=topic)

  binding orders.#   → errors.orders
  binding billing.#  → errors.billing
  binding #.critical → errors.critical

Source orders.work:  DLRK=orders.validation
Source billing.work: DLRK=billing.payment.critical
```

For `orders.validation`, `errors.orders` matches. For `billing.payment.critical`, both `billing.#` **and** `#.critical` match → **two different queues** receive copies of a single dead-letter event. This can be intentional, yet if ops assumes failed messages enter **only one** DLQ, it can trigger duplicate handling.

**Note:** a source queue with fixed DLRK `orders.validation` cannot dynamically turn into `orders.payment.critical` based on consumer exception types. Classifying by error class requires a different routing design, such as separate source queues or having the app emit an explicit **error event** with controlled classification.

### 11.3. Fanout DLX Ignores Key-Based Queue Selection

With `fanout`, routing keys do not select queues as in direct/topic exchanges. If two DLQs bind to a fanout DLX, a dead letter is routed to both. **Avoid fanout DLX** when the contract requires "only one error DLQ and one retry owner."

### 11.4. Default Exchange (`""`) Is a Special Case

RabbitMQ's default exchange has the empty string name `""` and routes directly by **queue name** via broker-managed automatic bindings. Some topologies configure dead-letter-exchange as `""` and DLRK as the **error queue's name**:

```text
Source queue x-dead-letter-exchange    = ""              [default exchange]
Source queue x-dead-letter-routing-key = "orders.failed"
Queue orders.failed exists in the same vhost
```

In this case, queue name and routing key have a special link **due to default exchange semantics**. With a custom exchange like `orders.dlx`, **there is no automatic binding matching the queue name**; you must declare bindings explicitly.

**Do not confuse "empty string `""`" with "no DLX configured."** Those are distinct states and should be unambiguous in YAML/Java/policies. For systems needing topology audits, a **named DLX** is usually easier to inspect and secure.

### 11.5. Easily Overlooked Routing Conditions

| Event | What Can Happen | Check |
| --- | --- | --- |
| DLX type changed | Old bindings no longer match the same way | Inspect actual exchange type and arguments |
| DLRK missing a dot or typo | Direct/topic does not match | Compare exact bytes and case |
| Target queue in another vhost | Does not auto-route across vhosts | Vhost of DLX, source, and DLQ |
| DLQ unbound | DLX has no destination route | `list_bindings`, UI Bindings |
| Two DLQ bindings match | Two queues receive error copies | Confirm whether fanout/dual processing is intended |
| Source queue keeps old DLRK after deploy | Messages hit wrong queue or turn unroutable | Effective policy/arguments and migration |
| DLQ consumer ACKs immediately | DLQ depth quickly returns to 0 | Check DB/ticketing system of DLQ handler |
| DLQ TTL expires | Error messages expire before triage | Retention, oldest age, and DLQ policy |

## 12. Dead-Letter Reliability Differs From Initial Publisher Confirms

This is crucial for important business data. A producer already received a **publisher confirm ACK** for publishing into `orders.work`; **later**, the consumer calls `basicReject(requeue=false)`. Those are **two independent times and paths**:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant M as orders.events
    participant Q as orders.work
    participant C as Consumer
    participant D as orders.dlx
    participant F as orders.failed
    P->>M: publish evt-42
    M->>Q: Route evt-42
    M-->>P: Publisher confirm ACK
    Q->>C: Deliver evt-42
    C->>Q: basic.reject(requeue=false)
    Q->>D: Broker internal dead-letter republish
    D->>F: Routing key orders.failed
    Note over P: Initial confirm does not prove F persisted evt-42
```

### 12.1. Potential Failure Points Along the DLX Path

1. **DLX does not exist** at dead-letter time.
2. **DLRK mismatches bindings**, so the message misses the DLQ.
3. **Target queue was deleted** or is unavailable.
4. **DLQ is full**, with length/overflow/policies preventing expected storage.
5. **Target quorum queue lost quorum majority**.
6. Broker/node disconnect, disk error, or abnormal state during republish.
7. DLQ consumer receives and ACKs erroneously or before saving results.

Under many **default dead-lettering (at-most-once)** configurations, RabbitMQ can remove the message from the source queue **without full internal publisher confirms** for the DLX republish. If the DLX/target queue fails to receive it, **the message can be lost**. That is why DLQ monitoring and recovery sources matter alongside x-arguments.

### 12.2. Quorum Queues and At-Least-Once Dead-Lettering

RabbitMQ versions support **at-least-once dead-lettering for quorum queues** under proper configuration. The goal is to **retain dead-lettered messages in the source quorum queue until the broker receives internal publisher confirms from target queues per mechanism semantics**, rather than immediately dropping from the source on republish.

**Illustrative policy** example (verify support on your running RabbitMQ version):

```bash
rabbitmqctl set_policy -p /rabbitmq-lab ORDERS_QUORUM_DLQ \
  '^orders\.quorum\.work$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"orders.failed",
    "dead-letter-strategy":"at-least-once",
    "overflow":"reject-publish"}' \
  --apply-to queues
```

**Prerequisites to review before enabling:**

- Source queue is a **quorum queue** supporting at-least-once dead-lettering in that release.
- `dead-letter-strategy=at-least-once` and a compatible overflow policy such as **`reject-publish`**, per version docs.
- DLX/bindings/target queues exist and can **acknowledge internal republishes** as required.
- Pending dead letters waiting to forward **continue occupying source quorum queue capacity**; plan budgets and monitoring.
- **Duplicate deliveries to the DLQ can still occur** when the broker retries uncertain transfers; DLQ handlers must be idempotent.
- Changing policy from at-least-once to at-most-once or switching overflow can affect pending dead letters; plan rollout and testing.

Never apply such a policy to a **classic queue** assuming it gives the same safety guarantees. Also never equate "at-least-once dead-letter" with **exactly-once business processing**.

### 12.3. When to Use At-Least-Once?

**More appropriate** when failed messages are critical business data that cannot be silently lost, the source runs on a quorum queue, and operations accepts the retention/replication cost and backlog behavior if the target DLQ fails.

**Potentially unnecessary** for telemetry or drop-tolerant data where at-most-once with metrics/retention satisfies the contract. Base the choice on **RPO, data criticality, SLOs, capacity, and reconciliation capabilities**, not merely because the name sounds "safer."

### 12.4. Where Do Publisher Confirms Apply During Re-Drive?

When a **DLQ worker explicitly replays** failed messages back to the main exchange, that is **a new application publish**. The worker should use publisher confirms/returns and only ACK the DLQ delivery once the re-publish is accepted per contract. The two actions **are not an automatic distributed transaction**; a crash between confirm and DLQ ACK can create duplicates → requiring `eventId` idempotency.

## 13. Retry Queues vs. DLQs: Two Goals That Must Be Separated

A **dead-letter queue** normally holds messages that **cannot be processed under current policy**, awaiting triage, re-drive, or manual intervention. A **retry queue** holds messages **temporarily** before returning them to the main processing pipeline. Both can use a DLX for routing, yet their **contracts differ**.

### 13.1. Delayed Retry + Terminal DLQ Pattern

An easy-to-explain architecture:

```mermaid
flowchart TB
    P["Publisher"] --> X["orders.events"]
    X -->|"order.created"| W["orders.work"]
    W -->|"Reject/expired/maxlen<br/>DLX=orders.dlx<br/>DLRK=orders.failed"| D["orders.dlx"]
    D -->|"orders.failed"| DLQ["orders.failed<br/>triage queue"]
    DLQ --> TRIAGE["Triage service<br/>classification + retry budget"]
    TRIAGE -->|"Retryable, publish + confirm"| RX["orders.retry.exchange"]
    RX -->|"orders.retry"| RQ["orders.retry.delay<br/>TTL=30s"]
    RQ -->|"TTL expired, DLX=orders.events<br/>DLRK=order.created"| X
    TRIAGE -->|"Permanent / retries exceeded"| CASE["Quarantine case / alert"]
```

The triage service must classify **retryable vs. permanent**, durably record attempt counts, and ACK the DLQ delivery only after a **confirmed handoff**. Without an active service handling the DLQ, never assume messages automatically return to the main queue.

### 13.2. Retry Delay Queue Using TTL and DLX

Example queue `orders.retry.delay` receiving messages via key `orders.retry`, with fixed TTL **30,000 ms** and DLX pointing back to the main exchange:

```java
channel.exchangeDeclare(
        "orders.retry.exchange",
        com.rabbitmq.client.BuiltinExchangeType.DIRECT,
        true);

Map<String, Object> retryArgs = Map.of(
        "x-message-ttl", 30_000,
        "x-dead-letter-exchange", "orders.events",
        "x-dead-letter-routing-key", "order.created");

channel.queueDeclare(
        "orders.retry.delay", true, false, false, retryArgs);
channel.queueBind(
        "orders.retry.delay",
        "orders.retry.exchange",
        "orders.retry");
```

**Prerequisites:** exchange `orders.events` and binding `order.created → orders.work` already exist; messages are published to `orders.retry.exchange` with routing key `orders.retry`. After the TTL elapses per queue semantics, the broker can dead-letter back to the main exchange.

A **TTL delay queue is not a precision timer** and must not allow infinite retries on the same message. Enforce `maxAttempts`, deadlines, and a **terminal quarantine policy** to prevent infinite `work → retry → work` loops.

### 13.3. Why Shouldn't a Source DLX Point Directly Back to the Source Queue?

```text
orders.work → DLX=orders.events, DLRK=order.created → orders.work
```

That forms a **dead-letter cycle**. RabbitMQ detects certain dead-letter cycles and may **drop messages** if a cycle occurs without proper rejections; relying on cycles for retries also causes hot loops, spikes CPU/I/O, and trips delivery limits.

Therefore:

- Avoid pointing a source DLX directly back to the source queue without **a delay step and bounded retry decision**.
- Use a retry queue with explicit TTL/bindings or an application retry scheduler with deadlines.
- Separate **transient retries** from **poison messages** needing quarantine.
- Test that no infinite `work → DLX → work` loop occurs when handlers fail permanently.

### 13.4. Retrying With `requeue=true` Is Not Delayed Retry

`basicNack(tag, false, true)` tells the broker to requeue into the source queue **without sending the message through a DLX to wait out a TTL**. If a consumer keeps failing and requeueing immediately, the same message is redelivered rapidly, causing a **retry storm**.

For transient errors, adopt a retry policy with **backoff, max attempts, quarantine, and observability**. Only use immediate requeue when you have sound reason to believe immediate retry is safe and will not overload downstream services.

### 13.5. Business Ordering Can Invert After Retries

```text
order-42 v1 → v2 → v3 arrive at orders.work
               |
               v2 fails, moves to retry.delay 30s

orders.work can process v3 before v2 returns.
```

SAC/prefetch on the source queue **does not hold back v3** once v2 leaves for retry. If ordering by `orderId` is mandatory, implement **version gating**, per-key holds/inboxes, or a retry model that blocks applying version N+1 before N. Never solve ordering by ACKing early just to make the main queue look empty.

## 14. Re-Driving From DLQ to Main Queue Without Losing Work Traces

**Re-drive** is the deliberate action of returning a message from a DLQ back to the main processing or retry flow. It requires an **owner, preconditions, a retry budget, and delivery proof**, not simply reading the DLQ and calling `basicAck` immediately.

### 14.1. Application-Level Safe Sequence

```mermaid
sequenceDiagram
    participant DLQ as orders.failed DLQ
    participant T as Triage worker
    participant EX as orders.events
    participant Q as orders.work
    DLQ->>T: Deliver evt-42, DLQ tag=7
    T->>T: Validate eventId, reason, attempt budget
    T->>EX: Publish retry(evt-42), mandatory=true
    EX->>Q: Route order.created
    EX-->>T: Publisher confirm ACK
    Note over T: Check returned message / routing contract
    T->>DLQ: Consumer basic.ack(tag=7) on DLQ channel
```

Only after confirm ACK and valid routing checks does the worker ACK the **delivery from the DLQ**. On publish error or timeout, the worker **must not ACK the DLQ just to shrink queue depth**. Even "confirmed publish then ACK DLQ" is **not atomic**: if the process crashes between those two steps, the event can exist **in both the main queue and the DLQ**. Consumers need idempotency by `eventId`.

### 14.2. Java Lab: Single Re-Drive With Publisher Confirms

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.concurrent.atomic.AtomicBoolean;

public class OneMessageRedriveLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/rabbitmq-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // Separate physical connections: prevents DLQ ACK from depending
        // on a blocked publisher connection.
        try (Connection sourceConnection =
                     factory.newConnection("dlq-lab-consumer");
             Connection publisherConnection =
                     factory.newConnection("dlq-lab-redriver");
             Channel source = sourceConnection.createChannel();
             Channel publisher = publisherConnection.createChannel()) {

            source.queueDeclarePassive("orders.failed");
            GetResponse item = source.basicGet("orders.failed", false);
            if (item == null) {
                System.out.println("DLQ test is empty");
                return;
            }

            long dlqTag = item.getEnvelope().getDeliveryTag();
            String eventId = item.getProps().getMessageId();
            if (eventId == null || eventId.isBlank()) {
                // Do not ACK an unidentifiable event; manual triage needed.
                throw new IllegalStateException("Missing messageId");
            }

            // LAB: assumes event was verified retryable with remaining budget.
            // Build fresh properties; do not blindly copy x-death/expiration.
            AMQP.BasicProperties retryProps =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType(item.getProps().getContentType())
                            .build();

            AtomicBoolean returned = new AtomicBoolean(false);
            publisher.addReturnListener(
                    (code, reason, exchange, key, props, body) -> {
                        returned.set(true);
                    });
            publisher.confirmSelect();

            publisher.basicPublish(
                    "orders.events",
                    "order.created",
                    true,  // mandatory
                    retryProps,
                    item.getBody());
            publisher.waitForConfirmsOrDie(10_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Re-drive publish was unroutable");
            }

            // ACK DLQ only after confirm + successful routing.
            source.basicAck(dlqTag, false);
            System.out.println("Re-driven eventId=" + eventId);
        }
    }
}
```

This is an **experiment in an isolated vhost**, not a production re-drive tool. Intentional limitations:

- Only **one** outstanding message on the publishing channel; `AtomicBoolean returned` is safe only for illustrating a single-publish session. Concurrent publishes must correlate returns/confirms by attempt ID.
- Lacks an **attempt budget**, idempotent triage store, audit log, leases, and schema/business state checks. Do not run on production queues.
- `waitForConfirmsOrDie` failure/timeout **does not prove the message never reached the broker**. The DLQ delivery may redeliver and a subsequent re-drive create a duplicate.
- If the publish confirmed yet `source.basicAck` was lost due to a connection drop, the event may still be redelivered from the DLQ. This is an acceptable duplicate window **when consumers are idempotent**.
- Check `expiration`, headers, business correlation, and security policy; do not copy all internal RabbitMQ headers into a fresh publish as if the application owned them.

For sensitive data or high volumes, replace `basicGet` with a **DLQ consumer + workflow/transactional outbox** enforcing classification, quotas, and audits; re-drives can go into a retry lane instead of directly onto the main queue.

### 14.3. When Should Messages Stay in Quarantine Rather Than Re-Drive?

| Condition | Typical Decision |
| --- | --- |
| Downstream timeout, retry budget remaining | Retry with backoff and idempotency |
| Schema-invalid payload with migration/reprocessor available | Quarantine until parser fixed, then controlled replay |
| Event already completed via another path | Reconcile without creating new side effects; mark resolved |
| Event missing critical business key | Do not bulk re-drive; fix data first |
| Risk of double charge / duplicate notification | Verify destination idempotency and obtain approval |
| DLQ holds multiple out-of-order events for one aggregate | Order/gate by version and domain state |
| Retries exhausted, permanent failure | `FAILED_FINAL`/quarantine, alert owner |

**Do not treat the DLQ as "the place that retries everything."** It is a **failed-work queue requiring decisions**. A blind re-drive can reintroduce poison messages, trigger loops, or spray bad messages into unintended queues.

## 15. Routing Loops, Retry Storms, and Side-Effect Multiplication Risks

A dead-letter route can create a **cycle** when a message leaves a source queue via DLX and returns to the same queue, or traverses several queues back to an earlier point. RabbitMQ detects some dead-letter cycles to prevent unbounded looping, yet **you must never rely on cycle detection as a retry strategy**.

### 15.1. Pattern Prone to Looping

```mermaid
flowchart LR
    Q1["orders.work<br/>DLX=orders.retry.exchange"] --> RX["orders.retry.exchange"]
    RX --> Q2["orders.retry<br/>TTL=0 / very low"]
    Q2 --> PX["orders.events"]
    PX --> Q1
```

If the handler always rejects, the retry queue TTL is too low, and no `maxAttempts` exists, the message spins rapidly, burning publish/queue I/O, growing `x-death`, and hammering downstream with a retry storm. Broker cycle detection might also **drop** the message instead of satisfying processing expectations.

### 15.2. Minimum Safeguards

1. **Limit retries per event ID** in an authoritative durable store, not solely via a header.
2. Apply **backoff and jitter**; never use TTL=0 for prolonged transient failures.
3. Provide a **terminal quarantine** path when budget is exceeded.
4. Prevent **concurrent re-drive of the same `eventId`** via leases, claims, or transactions across multiple workers.
5. Attach `attemptId`, `eventId`, and `causationId` to trace publish attempts and replays.
6. Ensure main consumers are **idempotent** when duplicates arrive after crashes or retries.
7. Manage **ordering scope** when failed events return late.
8. Monitor retry rate, oldest DLQ age, drops/unroutables, and business completion lag.

### 15.3. Re-Driving Into the Original Exchange Can Affect Other Queues

```mermaid
flowchart LR
    P["Original order.paid"] --> X["orders.events<br/>topic"]
    X --> B["billing.jobs"]
    X --> A["audit.jobs"]
    A --> DLQ["audit.failed"]
    DLQ --> R["Re-drive"]
    R --> X
```

If only **Audit** failed yet an operator re-drives by publishing `order.paid` to the original exchange, **Billing** receives another copy of an event that already succeeded. Never call that an "Audit-only retry." Ways to mitigate:

- Use a **dedicated retry route** scoped only to Audit, or publish directly through a target exchange/binding designed for it.
- Keep both Billing and Audit consumers idempotent by business event ID.
- If re-drive corrects data, emit a **new event with explicit business semantics** rather than silently altering the body while reusing the old ID.
- Audit-log who re-drove the event, when, and under which release/policy.

### 15.4. Multiple Messages in a DLQ Do Not Mean One Root Cause

One shared DLQ can hold `rejected`, `expired`, `maxlen`, and `delivery_limit`. If a DLQ consumer blindly auto re-drives **all** of them back to the source, messages that expired due to age can execute actions that are no longer time-valid. Decide based on **reason + business contract + remaining validity**, not merely "the queue has messages."

## 16. Security, Access Control, and Data Lifecycle in DLQs

Dead-lettering traverses **ACL-protected exchanges and queues** without bypassing RabbitMQ authorization:

- Accounts declaring a source queue need proper `configure` permissions; when configuring a DLX, RabbitMQ also checks **relevant permissions**, including read permission on the source queue and write permission on the DLX, per version semantics.
- DLQ consumers need only **read** on the error queue; re-drive publishers need **write** on the target exchange they publish to.
- Platform/topology owners govern policies, queue declarations, bindings, and retention; do not grant broad topology-modifying rights to every business consumer.
- DLX, source, and DLQ must reside in the **appropriate vhost**. Never use routing keys as an authentication mechanism: keys are routing data, not authorization.

### 16.1. DLQs Often Hold Unparseable and Potentially Sensitive Payloads

A failed message may contain data that parsers choked on; keeping it in a DLQ **for a long time** increases security and storage exposure. You should:

1. Define **maximum retention**, quotas, TTL, and deletion criteria per data policy.
2. Secure Management UI/API, TLS, access control, and encryption at rest if required.
3. Never dump raw bodies into uncontrolled application logs, Slack, or issue tickets.
4. Mask data or log only `eventId`, schema, and error classification in shared logs/metrics.
5. During re-drive, validate payloads and schema versions to avoid forwarding untrusted data.
6. Maintain a **controlled deletion/anonymization process** rather than purging the whole DLQ to free disk without reconciliation.

### 16.2. A DLQ Is Not Permanent Archival Storage

A durable queue does not mean failed messages live forever or are immune to loss. TTL, max-length/overflow, queue deletion, node/disk failures, and DLQ consumer actions all alter the backlog.

If you need **long-term error retention**, consider an **error case store / audit database** with managed transactions, retention, and backups; the DLQ is a **work feed** for triage, not a replacement for business persistence.

### 16.3. Load Propagation Into the DLQ

A DLQ can become a new bottleneck: the source keeps dead-lettering, the DLQ consumer stalls, and disk fills rapidly. Monitor:

- Dead-letter rate from source vs. triage/quarantine rate at DLQ.
- DLQ `messages_ready`, `messages_unacknowledged`, and **oldest age**.
- DLQ body storage/replication size, and quorum health if using quorum queues.
- `return` errors, routing mismatches, deleted/unavailable target DLQ.
- Outbox/error store quotas, retry attempts, and unowned cases.

When the DLQ fills up, **do not just raise TTL/queue length indefinitely**. Revisit admission/backpressure, error retention windows, and triage throughput.

## 17. Observing the Dead-Letter Path via Management UI, CLI, and HTTP API

When diagnosing an empty DLQ, the key is **tracing every link in the chain**. No single "DLX configured" column proves messages reached and stayed in the DLQ.

### 17.1. RabbitMQ Management UI

In **RabbitMQ Management**, select the right vhost:

1. Under **Queues and Streams**, locate `orders.work`; check **arguments** (`x-dead-letter-exchange`, `x-dead-letter-routing-key`) and/or **effective policy**.
2. Under **Exchanges**, locate `orders.dlx`; check **type**, durability, and **bindings** pointing to error queues.
3. Locate `orders.failed`; check queue type/durability, **ready/unacked**, consumers, and message age if exposed.
4. Compare publish/deliver/ack/reject/dead-letter rates across broker and app metrics.
5. Correlate `eventId` in source handler logs with records persisted by DLQ triage.
6. If a DLQ consumer is active, verify it does not **ACK before committing the case/error store**.

**Never use "DLQ ready = 0" as proof the route is broken** while a fast DLQ consumer is consuming and ACKing. Conversely, a drop in source ready does not prove messages reached the DLQ; they could have been ACKed, expired, dropped, or failed dead-lettering.

### 17.2. Read-Only CLI

Example for RabbitMQ vhost `/rabbitmq-lab`:

```bash
# Check main exchange and DLX.
rabbitmqctl list_exchanges -p /rabbitmq-lab \
  name type durable auto_delete

# Check queues, message counters, and declarations.
rabbitmqctl list_queues -p /rabbitmq-lab \
  name type durable consumers messages_ready messages_unacknowledged arguments

# Check all bindings; look for source=orders.dlx, routing_key=orders.failed.
rabbitmqctl list_bindings -p /rabbitmq-lab \
  source_name destination_name destination_kind routing_key arguments

# Check policies; specifically dead-letter-exchange and dead-letter-routing-key.
rabbitmqctl list_policies -p /rabbitmq-lab

# Check node alarms if queues/DLX stop making progress.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

Trailing `\` is POSIX line continuation; in PowerShell, enter each command on one line with proper quoting. Some fields and formats vary across RabbitMQ releases; consult `rabbitmqctl help` and your broker's UI/API. These commands **never delete or move messages**.

### 17.3. HTTP Management API

Example endpoints (vhost `/rabbitmq-lab` must be URL-encoded as `%2Frabbitmq-lab`):

```http
GET /api/exchanges/%2Frabbitmq-lab/orders.dlx
GET /api/queues/%2Frabbitmq-lab/orders.work
GET /api/queues/%2Frabbitmq-lab/orders.failed
GET /api/bindings/%2Frabbitmq-lab
GET /api/policies/%2Frabbitmq-lab
```

Use TLS and appropriately scoped accounts. The API returns topology metadata and metrics, not always full per-message history. Never expose message-body reading endpoints to unauthorized users; for production debugging, rely on **structured logs, metrics, and the error case store**.

### 17.4. Three-Sided Metrics Suite

| Layer | Metrics to Track | Question Answered |
| --- | --- | --- |
| Source queue | Ready/unacked, reject/nack rates, expirations, maxlen | Why are messages leaving the source? |
| DLX routing | Binding/topology changes, unroutable/drop indicators if available | Does the DLX route to the right targets? |
| DLQ | Ready/unacked, oldest message age, consumer count | Have failed messages arrived and how long have they waited for triage? |
| DLQ consumer | Triage commit success/failure, retry attempts, quarantine count | Are failures handled or silently ACKed away? |
| Publisher/relay | Initial publish confirms/returns, retry publish outcomes | Which publish attempts were confirmed? |
| Quorum | Member/quorum availability, DLX transfer backlog, target confirms if metric supported | Is DLX forwarding stalled? |
| Business | Event ID processed, terminal failure, recovery time | Has the business work actually recovered or terminally failed? |

Metric names here are **conceptual metrics to collect**, not a promise every RabbitMQ version exports identical names. Add **application metrics** whenever the broker lacks per-event or per-reason granularity.

### 17.5. Logs With Useful Correlation

```text
INFO  event-published eventId=evt-42 exchange=orders.events
      routingKey=order.created confirm=ACK
ERROR source-handler-rejected eventId=evt-42 queue=orders.work
      errorCode=INVALID_SCHEMA action=REJECT_NO_REQUEUE
INFO  dlq-message-received eventId=evt-42 queue=orders.failed
      sourceQueue=orders.work reason=rejected
INFO  triage-case-committed eventId=evt-42 caseId=dlq-case-42
INFO  dlq-delivery-acked eventId=evt-42
```

These lines are **illustrative application logs**; RabbitMQ does not automatically log every event ID passing through a DLX. When debugging, emit structured logs with **eventId, queue, reason, routing key, trace ID, and deployment version**, without dumping sensitive bodies. The **initial publisher confirm** does not prove the DLQ received the message at the final step.

## 18. Runbook: "Consumer Rejected Yet DLQ Has No Messages"

The goal is to locate the **break in the route** rather than purging or redeclaring queues. Gather `eventId`, timestamps, and effective configuration before modifying resources.

```mermaid
flowchart TD
    A["Event missing from DLQ"] --> B{"Did source actually reject(requeue=false)<br/>or hit TTL/maxlen/delivery-limit?"}
    B -->|No/unclear| C["Check handler, ACK mode,<br/>retry interceptor, expiration"]
    B -->|Yes| D{"Does source queue have effective DLX?"}
    D -->|No| E["Check policy/x-arguments/precedence"]
    D -->|Yes| F{"Does DLX exist in right vhost/type?"}
    F -->|No| G["Provision DLX, reconcile old data"]
    F -->|Yes| H{"Does DLRK or original key<br/>match a binding?"}
    H -->|No| I["Fix route, test new message"]
    H -->|Yes| J{"Does DLQ exist and accept messages?"}
    J -->|No| K["Restore queue/quorum/capacity"]
    J -->|Yes| L["Check DLQ consumer, TTL,<br/>overflow, transfer semantics"]
```

### Step 1 — Confirm the Message Entered the Source Queue

- Was there a publisher confirm ACK for the initial publish?
- Were the main exchange and source binding correct?
- Do source queue `messages_ready`/`unacknowledged` and consumer logs show `eventId`?
- Was there a publisher return as unroutable before reaching the source?

If the source queue **never received the message**, its DLX cannot conjure work out of thin air. Fix main-path routing or replay from the outbox/source of truth.

### Step 2 — Confirm a Dead-Letter Trigger Actually Occurred

- Did the consumer truly call `basicReject(tag, false)` or `basicNack(tag, false, false)`?
- Is the Spring listener using `AUTO`, `MANUAL`, or `NONE`? Is `AmqpRejectAndDontRequeueException` handled as expected by the error handler?
- Is a broad catch block calling `basicNack(..., requeue=true)` and sending messages back to the source?
- Did TTL apply to the **source queue** and actually expire per queue mechanics?
- Did source queue type, overflow, or delivery limit create the expected dead-letter condition?

Never assume from an **application exception** alone that the broker definitely received a reject without requeue.

### Step 3 — Read the Source Queue's **Effective** Dead-Letter Config

Inspect:

```text
Queue           = orders.work
DLX             = orders.dlx
DLRK            = orders.failed
Queue arguments = ...
Matching policy = ...
```

Distinguish `x-dead-letter-routing-key` in queue arguments from `dead-letter-routing-key` in policies. If client arguments and policies conflict, verify precedence and effective configuration instead of assuming a new policy changed behavior.

### Step 4 — Verify DLX and Binding Match

For a direct DLX:

```text
DLX name       = orders.dlx
DLX type       = direct
Actual key     = orders.failed (if source has override)
DLQ binding    = orders.failed → orders.failed
```

If the source has no DLRK, check the **original routing key** (e.g., `order.created`). Never look at a DLQ named `orders.failed` and assume the broker automatically routes there.

### Step 5 — Verify Target Queue and Transfer Reliability

- Does the DLQ exist in the right vhost?
- Does it have adequate capacity/retention, and quorum if it is a quorum queue?
- Is a consumer ACKing, purging, or dropping messages?
- Are disk/memory alarms or an unavailable target blocking internal DLX republishes?
- Is the source queue using **default at-most-once** or **quorum at-least-once dead-lettering** with valid prerequisites?

**Important:** on an at-most-once path, if the DLQ did not exist when dead-lettering happened, do not assume "creating the DLQ afterward will make old messages appear." Recovery requires a **persisted data source** like a database, outbox, or backup, if available.

### Step 6 — Test With a Fresh Synthetic Message Without Touching Real Data

After fixing the topology:

1. Create `eventId=lab-reject-...` in a **test vhost/queue** or an owner-approved test route.
2. Publish with confirms and verify routing into the source.
3. Reject with `requeue=false` or let TTL expire in a controlled test.
4. Verify the DLQ has the expected message ID, headers, and reason.
5. Verify DLQ triage persists the case before ACKing.
6. Only then decide on replaying affected business events.

**Do not bulk re-drive right away** before reconciling the source of truth: some events may have already succeeded or reached the DLQ prior to the misconfiguration.

### Step 7 — Recover Business Operations and Close the Incident

- Document the **time window** of the misconfigured topology and affected event IDs.
- Reconcile against the publisher's DB/outbox and downstream processing state.
- **Idempotently** replay events that still need processing, keeping business keys and stable IDs.
- Add deployment topology contract tests and alerts for unplanned DLX/DLQ/binding changes.
- Confirm **business completion** or terminal quarantine per contract; never close an incident just because DLQ depth went up.

## 19. Error Matrix and Impact on the Dead-Letter Path

| Scenario | Typical Outcome | Investigation / Fix |
| --- | --- | --- |
| `basicReject(requeue=true)` (API called with `requeue` true) | Delivery returns to source, **no** DLX | Classify error; use `false` when targeting DLQ |
| `basicNack(tag,false,true)` | Requeued on source; risk of hot retry | Retry policy with backoff |
| `basicReject(tag,false)` with valid DLX | Broker attempts dead-lettering | Verify DLX, DLRK, and bindings |
| Source has DLX but no DLRK | Uses original routing key(s) | Bind DLX on original key |
| Source DLRK `orders.fail`, binding `orders.failed` | Direct exchange mismatch | Fix exact key string |
| No DLX exists at dead-letter time | Risk of losing dead letters | Provision order, test, and reconcile |
| DLX exists with no target queue | Unroutable; risk of message loss | Create and bind matching DLQ |
| DLQ was deleted | Not automatically recreated by DLX | Topology governance and retention |
| DLQ has short TTL | Failed messages expire before triage | Align TTL/retention with SLO |
| DLQ full or overflowing | Routing/storage depends on policy/type; loss risk | Backpressure, capacity, at-least-once if supported |
| Quorum DLQ lacks quorum | Dead-letter transfer stalls/fails | Restore members/quorum |
| Triage ACKs before DB commit | DLQ message lost without saving error case | Commit/handoff before ACK |
| `x-death.reason=expired` | TTL evicted message from source | Inspect TTL and wait time, not parser errors |
| `x-death.reason=rejected` | Consumer explicitly declined requeue | Inspect handler/business error code |
| Quorum `delivery_limit` | Message redelivered past limit | Inspect attempts/requeues/poison handler |
| Re-drive to main exchange with multiple bindings | Multiple consumer groups may re-receive | Scope retry route properly, enforce idempotency |
| DLX cycle `work → work` | Can loop or get dropped by cycle detection | Retry lane with TTL, budget, and quarantine |
| Initial publisher confirm ACK | Confirms publish to broker per semantics | Does not prove DLQ receipt |
| Same `eventId` re-driven multiple times | Duplicate business work possible | Deduplicate / idempotent downstream |

*Note:* `basicReject(tag, true)` is a valid call requesting requeue; the table lists it to contrast with `basicReject(tag, false)`, not as an instruction for sending errors to a DLQ.

## 20. Lab Suite for Verifying Dead-Letter Routing

**Required environment:** RabbitMQ development/test instance or isolated container/cluster, a dedicated vhost, queues holding exclusively **synthetic messages**. Labs intentionally introducing broken routes or dead-lettering can lose test messages. Never delete queues, change policies, drop quorum, purge DLQs, or re-drive in production.

### Exercise 1 — Dead-Letter Routing Key Matching a Direct DLX

1. Create `orders.events` and bind `order.created → orders.work`.
2. Create direct DLX `orders.dlx`, DLQ `orders.failed`, and binding key `orders.failed`.
3. Configure source queue `DLX=orders.dlx`, `DLRK=orders.failed`.
4. Publish persistent event `lab-dlx-01` to `orders.work`; await publisher confirm.
5. Have test consumer call `basicReject(tag, false)`.
6. Verify `orders.failed` receives the event with the same `eventId`; check header reason is `rejected`.

**PASS:** event leaves source and routes to expected DLQ via the **new** key rather than `order.created`.

### Exercise 2 — No Dead-Letter Routing Key Configured

1. Create another test source queue with `dead-letter-exchange=orders.dlx` and **no DLRK**.
2. Keep `orders.failed` as the sole binding on the DLX.
3. Publish a message with original key `order.created`, reject without requeue.
4. Confirm the DLQ did not receive it as wrongly assumed; verify event IDs to avoid confusing messages.
5. Create another **test queue/binding** or update the lab DLX binding to `order.created`.
6. Publish a fresh event ID and reject; observe the matching route.

**PASS:** explain why, without DLRK, routing relies on the **original key**, making a binding of only `orders.failed` fail to match.

**Note:** this experiment can drop the first dead letter on an at-most-once path; it is an **intentional test using synthetic data only**.

### Exercise 3 — One-Character Typo in DLRK

1. Test source queue uses `x-dead-letter-routing-key=orders.fail`.
2. Direct DLX binds DLQ solely with `orders.failed`.
3. Publish and reject a synthetic message.
4. Observe the actual result; inspect effective arguments and bindings.
5. Fix the routing key via **policy** if applicable, or use a newly named test queue if hardcoded.
6. Retest with a new event ID and verify arrival in the DLQ.

**PASS:** identify the **exact routing key value mismatch**, rather than trying to "fix" it by increasing TTL or consumer count.

### Exercise 4 — Topic DLX With Two Matching Bindings

1. Create topic exchange `errors.dlx`.
2. Bind `errors.orders` with `orders.#` and `errors.critical` with `#.critical`.
3. Have a source queue dead-letter with key `orders.payment.critical`.
4. Reject test message `lab-topic-04`.
5. Verify **both queues** receive copies from that single dead-letter event when both bindings match.
6. Discuss who owns processing vs. auditing, and how to prevent duplicate side effects.

**PASS:** understand a DLX can route **one message to multiple queues**; never assume a DLQ is unique when fanout/topic topology permits multiple matches.

### Exercise 5 — Source TTL and Reason `expired`

1. Create test source queue with `x-message-ttl=5000` and valid DLX/DLRK.
2. Publish a persistent message with `eventId=lab-ttl-05`; await publisher confirm.
3. Do not attach any consumer to the source queue; wait past the TTL.
4. Observe the message expiring and moving to the DLQ per queue semantics, without expecting exact millisecond precision.
5. Inspect `x-death.reason` and source queue details.
6. Compare against reject without requeue (`reason=rejected`).

**PASS:** distinguish TTL expiration from consumer reject, and do not equate `x-death.count` with business retry count.

### Exercise 6 — `requeue=true` Does Not Enter DLQ

1. Create a source queue with valid DLX/DLRK.
2. Consumer receives a test message with `autoAck=false`.
3. Call `basicNack(tag, false, true)` and then stop the consumer to avoid a hot loop.
4. Verify the message was **requeued** per queue semantics, not automatically sent to the DLQ.
5. On a new delivery of the same message, call `basicNack(tag, false, false)`.
6. Verify the DLQ receives the message and dead-letter history.

**PASS:** distinguish delivery requeueing from DLX republishing. Never run an unbounded `nack(true)` loop.

### Exercise 7 — Missing DLX or DLQ at Dead-Letter Time

1. Create a **lab-only** source queue referencing a nonexistent DLX or a DLX with no valid binding.
2. Publish a test event and reject without requeue.
3. Observe the message **may not be retained in any DLQ** under at-most-once settings.
4. Provision the full DLX/queue/binding afterward.
5. Verify the old message **must not be expected to magically appear**; replay requires a source of truth.
6. Publish a new test event, reject, and confirm the route works.

**PASS:** understand configuring a DLX **does not** automatically guarantee backup. Run only with disposable test data.

### Exercise 8 — Spring AMQP and `AmqpRejectAndDontRequeueException`

1. Build a Spring Boot test with `QueueBuilder.durable("orders.work")` having DLX/DLRK.
2. Declare the DLX, binding, and DLQ via beans in the same vhost.
3. Have an `AcknowledgeMode.AUTO` listener throw `AmqpRejectAndDontRequeueException` for an invalid test payload.
4. Inspect the DLQ result; never call `basicAck` manually inside an `AUTO` listener.
5. Test a normal transient exception with a retry/requeue test setup and observe the difference.
6. Ensure the DLQ listener durably saves cases before container ACK.

**PASS:** distinguish Java exceptions from the actual reject/nack frames sent by the container; avoid hot requeue loops.

### Exercise 9 — Retry Delay Queue Returning to Source

1. Create `orders.retry.exchange` and `orders.retry.delay` with `message-ttl=30000`.
2. Configure the retry queue with `DLX=orders.events`, `DLRK=order.created`.
3. Publish a test event to the retry exchange with key `orders.retry`.
4. Observe the event waiting in the retry queue and dead-lettering back to the source queue after TTL.
5. Verify the return routing key matches properly and does not land unintentionally in the final error DLQ.
6. Add an attempt budget and quarantine to avoid infinite retry loops.

**PASS:** establish a separate **retry** path whose DLRK **differs** from the source's error DLRK, ensuring messages do not retry endlessly.

### Exercise 10 — Non-Atomic Re-Drive and Idempotency

1. Place message `lab-redrive-10` in the test DLQ.
2. Have a DLQ worker republish to the main exchange, awaiting confirm ACK and checking returns.
3. **Intentionally close the DLQ connection before sending the consumer ACK** in the lab environment.
4. Observe the DLQ message can redeliver while the main queue already holds a copy.
5. Implement `eventId` deduplication so business side effects do not execute twice.
6. Retry re-drives with backoff and auditing; never delete a DLQ message when publish outcome is uncertain.

**PASS:** explain the **confirmed republish → lost DLQ ACK** window and why idempotency is mandatory.

### Exercise 11 — Conditional Quorum At-Least-Once Dead-Lettering

1. On a **test cluster** supporting the feature, create a quorum source queue and compatible DLX/DLQ.
2. Apply policy `dead-letter-strategy=at-least-once` and `overflow=reject-publish` per tested version.
3. Dead-letter a test event while the DLQ is healthy; verify arrival at the target.
4. In an **isolated lab**, simulate temporary DLQ/quorum target unavailability **without deleting real data**.
5. Observe untransferred dead letters remain retained at the source per at-least-once semantics, and monitor capacity/metrics shifts.
6. Restore the target; observe internal retry/confirm and potential duplicates, verifying DLQ consumer idempotency.

**PASS:** distinguish default at-most-once DLX from quorum at-least-once transfer, including **retention/capacity tradeoffs** and prerequisites.

### Exercise 12 — Changing Policy While Queue Keeps Old x-Argument

1. Create a lab source queue with `x-dead-letter-routing-key=orders.fail`.
2. Set a matching policy with `dead-letter-routing-key=orders.failed`.
3. Read the queue's **effective configuration**.
4. Send a test event and reject; observe routing follows effective configuration, not the assumption that policies always win.
5. Try another source queue **without a hardcoded DLRK**, apply the policy, and verify the path.
6. Document the proper migration strategy when a production source queue already has fixed arguments.

**PASS:** understand precedence between **client-supplied x-arguments and user policies**, without altering or losing backlogs to experiment.

### Lab Verification Table

| Group | Pass Criteria |
| --- | --- |
| DLX/DLRK route | Exact match on direct, pattern match on topic |
| Fallback key | Without DLRK, falls back to original routing keys per semantics |
| Reject vs. requeue | Only non-requeue / expiration paths trigger dead-lettering directly |
| TTL | Produces `expired` without relying on exact timer precision |
| Metadata | Reads `x-death` without confusing it with event ID |
| Missing topology | Recognizes risk of losing dead letters on at-most-once paths |
| Spring container | No double ACK; reject policy verified |
| Retry | Delay, budget, and terminal quarantine enforced |
| Re-drive | Confirm + routing verified before DLQ ACK, duplicate-safe |
| Quorum | At-least-once configured with prerequisites and capacity budget |
| Policies | Inspects effective configuration instead of trusting config files alone |
| Operations | Untouched production; all labs traced by event ID |

## 21. Case Study: Source Consumer Rejects Properly Yet DLQ Stays Empty

An Order Processing system uses direct exchange `orders.events` and durable queue `orders.work` for `order.created`. When a payload lacks `customerId`, the Spring consumer throws `AmqpRejectAndDontRequeueException` to move the message to the DLQ. The team created `orders.dlx` and DLQ `orders.failed`, yet forgot the **dead-letter routing key**.

### Initial Topology

```text
MAIN:
  orders.events (direct)
    binding order.created → orders.work

SOURCE QUEUE:
  orders.work
    x-dead-letter-exchange    = orders.dlx
    x-dead-letter-routing-key = [NOT CONFIGURED]

DLX:
  orders.dlx (direct)
    binding orders.failed → orders.failed

DLQ:
  orders.failed
```

### Failure Timeline

```text
10:00:00  Publisher sends evt-42, routingKey=order.created
10:00:00  RabbitMQ routes to orders.work; publisher receives confirm ACK
10:00:02  Consumer detects invalid payload, rejects without requeue
10:00:02  Source queue dead-letters to orders.dlx
10:00:02  No DLRK override → uses original key order.created
10:00:02  orders.dlx binds only orders.failed → no matching queue
10:00:03  orders.work ready drops, orders.failed ready remains 0
10:05:00  Dashboard shows "source queue empty"; operator assumes handled
```

**Analysis:** the publisher confirm ACK at 10:00:00 was **not wrong**: the broker accepted the publish into the main queue. Later the message left the source via **consumer reject**, yet the internal republish through the DLX **found no matching binding**. Under at-most-once delivery, the message was gone from the source and absent from the DLQ. Adding the binding afterward cannot recover that message unless stored elsewhere.

### Why Was It Not Received Despite Having a DLQ?

Because the same string `orders.failed` was used for both **queue name** and **binding key**, the team assumed the broker would automatically know the routing key should be `orders.failed`. In reality, DLRK **was unset**, so RabbitMQ reused the **original routing key `order.created`**.

```mermaid
flowchart LR
    Q["orders.work"] -->|"Dead-letter<br/>original key=order.created"| X["orders.dlx<br/>direct"]
    X -. "No match" .-> B["binding orders.failed"]
    B -. "No message" .-> DLQ["orders.failed DLQ"]
```

### Remediation and Prevention

1. **Verify effective configuration**, not just `application.yml`: the source queue had `x-dead-letter-exchange` yet lacked a DLRK.
2. Apply **policy** `dead-letter-routing-key=orders.failed` if no conflicting x-arguments exist; if arguments were hardcoded, follow the topology owner's migration process.
3. Ensure DLX, DLQ, and bindings are provisioned **before** the source queue can dead-letter.
4. Publish and reject a **new synthetic event** in a test vhost to prove `orders.work → orders.dlx → orders.failed`.
5. Reconcile **event IDs from prior to the fix** against the source-of-truth/outbox and business DB to identify genuinely unfinished events.
6. Replay only events still needing processing, with stable `eventId` and idempotent consumers.
7. Add **topology contract tests** on deploy and alert when `reject` counts rise without matching DLQ/triage records.
8. Evaluate **at-least-once dead-lettering on quorum queues** if preserving failed messages is required and infrastructure permits.

### Lesson Learned

**Having a DLX on a queue does not guarantee a path to a DLQ.** Error handling is complete only when the **actual routing key used on dead-lettering matches a binding**, the target queue can store messages, and a consumer/triage owner is accountable. "Source ready dropped" and "publisher confirm ACK" never replace verifying **the DLQ and business outcomes**.

## 22. Review Questions and Design Exercises

1. **How do DLX and DLQ differ?** Why isn't creating a DLX alone enough to retain failed messages?
2. Where are `x-dead-letter-exchange` and `x-dead-letter-routing-key` configured? Are they message headers sent by the publisher?
3. Original message routing key is `order.created`; source configures `DLX=orders.dlx` with **no DLRK**. Which binding key must the direct DLX have to route into the DLQ?
4. If the source configures `DLRK=orders.failed` and the direct DLX binds `orders.fail`, will the message enter the DLQ?
5. How does `basicReject(tag, false)` differ from `basicReject(tag, true)`? Why isn't `basicNack(tag,false,true)` a dead-letter command?
6. Besides `rejected`, which other conditions can cause RabbitMQ to dead-letter a message?
7. Does TTL expiration guarantee the broker moves the message to the DLQ **at the exact millisecond TTL reaches its threshold**?
8. How does queue expiration (`x-expires`) differ from message TTL? Can deleting a queue via `x-expires` be treated as dead-lettering all its messages?
9. A source queue specifies a DLX that does not exist yet. Can you conclude the message will wait in the source until an operator creates the exchange?
10. Why does `dead-letter-exchange` in a policy differ from `x-dead-letter-exchange` in a queue declaration?
11. When a queue has both a hardcoded x-argument and a user policy for DLRK, what should you inspect before claiming the policy took effect?
12. If a topic DLX has two matching bindings, how many queues can one dead letter reach?
13. What two causes do `x-death.reason=expired` and `x-death.reason=rejected` reflect? Do they always carry enough detail for business retry decisions?
14. Why doesn't `x-death.count` always match how many times a handler attempted processing?
15. A publisher received confirm ACK on initial publish. Why doesn't that prove the message later transferred safely to the DLQ?
16. How does quorum queue at-least-once dead-lettering differ from the default mechanism? What are its resource costs and configuration requirements?
17. A retry queue has a 30-second TTL and a DLX pointing back to the main exchange. When TTL expires, which routing key routes the message back to the source queue?
18. Why can `orders.work → orders.events → orders.work` cause a dead-letter cycle or retry storm?
19. A DLQ re-drive to the main exchange receives publisher confirm ACK and then crashes before DLQ ACK. What can happen?
20. Event `order.paid` goes to both Billing and Audit, and only Audit fails. Why can re-driving to the original exchange cause Billing to reprocess?
21. Why is an empty DLQ **insufficient** to prove dead-lettering failed?
22. If DLQ retention TTL is shorter than triage turnaround time, what happens? Which metric should you alert on?
23. Which metadata should you collect to trace a message from publisher through source queue to DLQ?
24. A source queue uses quorum at-least-once dead-lettering, yet the target DLQ lost quorum. What should you monitor at the source and do instead of deleting the queue?
25. If a business event keeps a stable `eventId` across multiple re-drives, does having `eventId` in the header alone guarantee exactly one side effect?

**Answer hints:**

- (1) DLX routes; DLQ stores data and requires bindings.
- (2) Queue arguments/policy on the source queue, not the initial publish's routing key.
- (3) `order.created` when no override is set.
- (4) Direct binding mismatch.
- (5) `false` allows dead-lettering; `true` requeues to source.
- (6) TTL `expired`, queue length `maxlen`, quorum `delivery_limit`.
- (7) No; subject to expiration/queue semantics.
- (8) Deleting a queue from expiration does not dead-letter its backlog.
- (9) No; messages risk being dropped when DLX does not exist.
- (10) Policy keys omit `x-`; client arguments include it.
- (11) Effective config, precedence, and topology ownership.
- (12) Multiple distinct queues if multiple bindings match.
- (13) Expiration and rejection; business error classification is still needed.
- (14) History is aggregated by broker semantics, not handler invocation count.
- (15) Initial publisher confirm is separate from internal dead-letter republishing.
- (16) Source quorum can retain messages awaiting confirms, requiring prerequisites and capacity.
- (17) The retry queue's `x-dead-letter-routing-key`, or original routing keys if unconfigured.
- (18) Without delay/budget, it can loop or get dropped by the broker.
- (19) Duplicate across source/re-drive; needs idempotent consumers.
- (20) Original exchange routes to both Billing and Audit.
- (21) A DLQ consumer may have already processed/ACKed, or the message hasn't dead-lettered yet.
- (22) Error messages expire before triage; watch oldest age / retention SLO.
- (23) Event ID, source queue, DLX, DLRK, binding, `x-death`, and publish/handler outcomes.
- (24) Inspect quorum/source dead-letter backlog/target availability and restore the target.
- (25) No; deduplication/transactions/idempotency are required where side effects happen.

## 23. Production Checklist for Dead-Letter Routing

| Question | Acceptance Criterion |
| --- | --- |
| Is there a clear owner for exchange, source queue, DLX, DLQ? | Yes; no unauthorized deletes or redeclarations |
| Was the right DLX type chosen? | Routing verified for direct/topic/fanout as intended |
| Does the source queue have an **effective** DLX? | Yes, verified via arguments or policy |
| Is there a DLRK or intentional use of original key? | Documented with a clear routing matrix |
| Does the actual DLRK match a DLX binding? | Automated topology test in place |
| Do DLX/DLQ exist **before** failed messages occur? | Proper provisioning/rollout order enforced |
| Are resources in the right vhost with proper permissions? | Yes; queue names are not confused with routing keys |
| Does DLQ durability/type match data protection goals? | Yes; classic/quorum chosen per RPO/SLO |
| Checked effective config when mixing x-arguments + policies? | Yes; not assuming policies always override |
| Tested `basicReject(false)` and `basicNack(false,false)`? | Yes; messages reach DLQ properly |
| Tested `requeue=true` does not enter DLQ? | Yes; no hot retry loops created |
| Are TTL/maxlen/quorum delivery limit configured properly? | Yes; reason and queue behavior understood |
| Aware that **at-most-once** dead-lettering can lose messages? | Protection/replay plan in place for critical data |
| If at-least-once DLX needed, are quorum and overflow valid? | Version and target failure scenarios tested |
| Are retries capped with a quarantine path? | Yes; no dead-letter cycles created |
| Is any retry queue configured with a return DLRK to the right route? | Yes; both outbound and return paths tested |
| Is there a consumer/triage owner for the DLQ? | Yes; queue is not created and forgotten |
| Does the DLQ consumer ACK **after** durably saving the case? | Yes; never ACKs early |
| Are publisher confirms/returns handled during re-drive? | Yes; distinguishes `ACK`, `RETURN`, `UNKNOWN` |
| Is idempotency enforced by `eventId` and business key? | Yes; tolerates duplicate publishes/redeliveries |
| Does re-drive avoid hitting already-succeeded consumer groups? | Retry route scoped appropriately |
| Are ordering/versions handled after delayed retries? | Per-key gating or reconciliation in place |
| Are DLQ/error-store retention, quotas, and alerts configured? | Oldest age, ready/unacked, disk/quorum monitored |
| Are RBAC/TLS enforced and sensitive payloads excluded from logs? | Least privilege and re-drive auditing enabled |
| Are runbooks in place for empty DLQ, missing binding, missing DLX? | Yes; never purging real data |
| Tested DLQ/quorum loss on an isolated test broker? | Yes; at-most/at-least-once tradeoffs understood |
| Are incidents closed only when business status is resolved? | Event ID completion/terminal failure reconciled |

## 24. Summary

When RabbitMQ dead-letters a message, the broker performs **an internal re-routing via a dead-letter exchange**. `x-dead-letter-exchange` identifies the **exchange**; `x-dead-letter-routing-key` (or `dead-letter-routing-key` in a policy) sets the **override routing key**, while the **binding** and availability of the destination queue decide whether the message reaches the **error-handling DLQ**. Without a DLRK, RabbitMQ falls back to the **original routing key(s)**; even a minor mismatch on a direct/topic exchange prevents the DLQ from receiving the message.

Dead-lettering is triggered by conditions such as **reject/nack without requeue, TTL expiration, queue length limits, or quorum delivery limits**. Yet **initial publisher confirm ACK does not guarantee future DLX forwarding succeeds**. For critical data, understand **default at-most-once** behavior and **at-least-once dead-lettering on quorum queues** under applicable prerequisites and version rules, while tracking source backlogs, target DLQs, retention, and capacity.

**A DLQ is not automatic retry.** To handle errors safely in Java/Spring AMQP, design complete primary and DLX routes, bounded retry policies with backoff and quarantine, DLQ triage persisting state before ACK, re-drives using publisher confirms/returns, idempotent consumers, and isolated operational testing. The final proof of success is a **durably persisted business result or terminal failure**, not DLQ depth or a non-requeueing reject call.

### References

- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter mechanics, DLX/DLRK, bindings, policies, routing, cycles, and quorum at-least-once dead-lettering.
- [RabbitMQ – Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-message TTL, queue TTL, and expiration timing.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): reject/nack, publisher confirms, and acceptance boundaries.
- [RabbitMQ – Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, requeue, and negative acknowledgements.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue properties, lifecycle, and queued data.
- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout/default exchanges and routing.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, and dead-lettering reliability.
- [RabbitMQ – Policies](https://www.rabbitmq.com/docs/parameters#policies): policies, priority, and optional queue arguments.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): network errors, redelivery, and resilience.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): observing nodes, queues, backlogs, and performance.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicReject`, `basicNack`, queue declarations, and publisher confirms.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): Spring beans for exchanges/queues/bindings and `RabbitAdmin`.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, ACK modes, and error handling.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `AmqpRejectAndDontRequeueException` and listener errors.
