# Messages Lost Due to Missing Bindings or Wrong Exchange/Routing Key in Spring AMQP

A hard-to-spot failure in RabbitMQ systems occurs when **a producer calls `RabbitTemplate.convertAndSend(...)` with no exception thrown, yet the `@RabbitListener` consumer never receives the message**. Many people conclude "RabbitMQ lost the message," even though the real cause may be an exchange with no matching binding, a publisher using the wrong routing key, or the application connecting to the wrong virtual host.

In the **Troubleshooting** chapter of **SPRING_AMQP**, this lesson teaches you how to **pinpoint exactly where the message stops**: producer -> exchange -> binding -> queue -> consumer. The focus is on distinguishing cases where **the exchange does not exist**, **the exchange accepts the publish but cannot route it**, and **the message reached the queue and was consumed/acked/rejected**. It includes Spring Boot examples, `RabbitTemplate`, `RabbitAdmin`, `@RabbitListener`, publisher confirms, returns, real-broker testing, and a safe recovery procedure.

> **Core principle:** "Not seen in the queue" is not enough to prove the message was lost during routing. Gather evidence at each hop, especially **publisher confirms**, **mandatory returns**, **actual bindings**, and **queue/consumer state**.

## 1. The Path of a Message Through RabbitMQ

In AMQP 0-9-1, a producer does not publish directly to an arbitrary queue by queue name as an independent primitive. It **publishes to an exchange** with a routing key; the exchange applies bindings to select destination queues.

```mermaid
flowchart LR
    P["Spring RabbitTemplate"]
    E{"Exchange: orders.events"}
    B["Binding: order.created.v1"]
    Q["Queue: orders.email.q"]
    L["@RabbitListener: email-consumer"]
    U["No target queue found"]
    P -->|"exchange=orders.events\nroutingKey=order.created.v1"| E
    E -->|"Match"| B --> Q --> L
    E -->|"No matching binding"| U
```

In this example:

```text
Exchange:    orders.events        (type = direct)
Queue:       orders.email.q
Binding key: order.created.v1

Producer:
  RabbitTemplate.convertAndSend(
      "orders.events", "order.created.v1", "evt-1001")

Expected result:
  orders.events --binding order.created.v1--> orders.email.q
```

For routing to work as shown, all of the following conditions must hold simultaneously:

1. The producer connects to the **right broker and virtual host** containing the topology.
2. Exchange `orders.events` actually exists and has the **right exchange type**.
3. Queue `orders.email.q` exists and is bound to the **right exchange**.
4. The binding matches the message's routing key under the **exchange type's rules**.
5. The queue is still valid at publish time; it was not unexpectedly deleted, expired, or auto-deleted.
6. After the message reaches the queue, a consumer processes and acks/rejects it according to the appropriate policy.

If any condition fails, symptoms can look very different. Do not try to fix it by increasing retries or adding consumers before knowing which stage failed.

## 2. Three "Message Not Received" Cases to Separate

| Case | What did the broker do? | Common signals | Where to check |
|---|---|---|---|
| **Exchange does not exist** | Publish sent to an exchange missing in the vhost | Channel exception such as `NOT_FOUND`; publish may fail | Exchange name, vhost, topology declaration |
| **Exchange exists, routes to no queue** | Exchange accepts publish but finds no destination | Publisher confirm **ACK** may arrive; if `mandatory=true`, `basic.return` may arrive | Exchange type, bindings, routing key, alternate exchange |
| **Message entered queue but is no longer `ready`** | Message may be `unacked`, already acked, rejected, dead-lettered, expired, or removed by policy | Queue ready low/0; consumer/ack/redelivery/DLQ activity changes | Consumer count, ack/reject, TTL/DLX, queue metrics |

**Case 1 is not the same as Case 2.** When publishing to a nonexistent exchange, RabbitMQ typically responds with a protocol error and closes the affected channel. When the exchange exists but no binding matches, the publish can complete on the broker without entering the desired queue. A confirm ACK in Case 2 **does not confirm a consumer received anything**.

## 3. How Exchanges, Bindings, and Routing Keys Relate

A binding is a **configuration relationship** linking an exchange to a queue (or to another exchange in exchange-to-exchange topologies), carrying any parameters needed by the exchange to decide routing.

### 3.1. Direct Exchange: Exact Routing Key Match

```text
DirectExchange "orders.events"
    |
    +-- binding "order.created.v1" --> orders.email.q
    +-- binding "order.paid.v1"    --> orders.billing.q
```

| Publish routing key | Outcome with topology above |
|---|---|
| `order.created.v1` | Routed to `orders.email.q` |
| `order.paid.v1` | Routed to `orders.billing.q` |
| `order.created` | Does not match illustrative binding |
| `order.created.v1` | Does not match illustrative binding |
| `ORDER.CREATED.V1` | Does not match; names/routing keys are case-sensitive |

A single differing character is enough to prevent a direct exchange from matching a binding.

### 3.2. Topic Exchange: Dot-Separated Word Patterns

With a topic exchange:

- `*` matches **exactly one word**.
- `#` matches **zero or more words**.
- Words are separated by dots `.`.

```text
Binding: sales.order.*.v1

sales.order.created.v1   -> matches
sales.order.paid.v1      -> matches
sales.order.created      -> does not match
sales.order.created.eu.v1 -> does not match

Binding: sales.order.#

sales.order.created.v1   -> matches
sales.order.created.eu.v1 -> matches
```

Do not confuse topic exchange `*` with regex `.*`. If a team changes a key from `sales.order.created.v1` to `sales.orders.created.v1` without updating bindings, messages can become unroutable.

### 3.3. Fanout Exchange: Ignores Routing Key

`FanoutExchange` routes to every queue bound to it, **without looking at the routing key**. If you use fanout and subscribers miss messages, inspect bindings, vhost, and queue state instead of focusing only on the routing key.

### 3.4. Default Exchange: Exchange Name Is the Empty String

RabbitMQ provides a **default direct exchange** named `""`. Queues are automatically bound by the broker to the default exchange using the **queue's own name**. For example:

```java
// Send via the default exchange to the queue named "orders.email.q".
rabbitTemplate.convertAndSend("", "orders.email.q", payload);
```

Do not confuse this with:

```java
rabbitTemplate.convertAndSend(
        "orders.events", "order.created.v1", payload);
```

The two calls follow different routing paths. If you switch to the default exchange while still passing routing key `order.created.v1`, the message **will not automatically land in `orders.email.q`** unless a queue has that matching name or a special topology exists.

### 3.5. Quick Identification Table

| Exchange type | Matching condition | Common design mistake |
|---|---|---|
| `direct` | Routing key equals binding key | Typo, wrong version, case mismatch |
| `topic` | Key matches `*`/`#` pattern | Confusing wildcards or adding/dropping tokens |
| `fanout` | Queue is bound to the exchange | Assuming routing key controls fanout |
| `headers` | Message headers match binding arguments | Missing header, wrong data type or header value |
| Default exchange `""` | Routing key equals queue name | Passing business routing key instead of queue name |

## 4. Why `RabbitTemplate.convertAndSend()` Can Succeed Yet Never Reach a Queue

Calling `convertAndSend(...)` invokes the publish API. Normal return from that method **does not guarantee** that:

- The broker durably stored the message.
- The exchange found a destination queue.
- Every intended subscriber group received a copy.
- A listener ran or acknowledged it.

When the exchange exists without a matching binding, RabbitMQ can **discard unroutable messages**, or forward them to an **alternate exchange** if configured. If the producer does not request and handle returned messages, the application may remain unaware of the routing failure.

```mermaid
flowchart TD
    P["Producer basic.publish"]
    EX{"Does exchange exist?"}
    CH["Protocol/channel error\ne.g. NOT_FOUND"]
    R{"Matching binding?"}
    Q["Queue receives message"]
    AE{"Alternate exchange configured?"}
    A["Forward to alternate exchange"]
    M{"mandatory and returnable?"}
    RE["basic.return to publisher"]
    DROP["Message dropped from intended flow"]
    P --> EX
    EX -->|No| CH
    EX -->|Yes| R
    R -->|Yes| Q
    R -->|No| AE
    AE -->|Yes| A
    AE -->|No| M
    M -->|Yes| RE
    M -->|No| DROP
```

This diagram simplifies the unroutable path. Exact behavior of `mandatory` alongside an alternate exchange depends on topology and broker version; **a message routed to a fallback queue has still not reached the intended business queue**.

### Persistent Messages and Durable Queues Do Not Solve Missing Bindings

`deliveryMode=PERSISTENT` only takes effect once a message is routed and stored by the corresponding queue/broker mechanism. If **no queue receives the message**, there is nowhere to store it "waiting until a binding appears." Adding a binding later **does not recover previously dropped publishes**.

## 5. Understanding Publisher Confirms and Publisher Returns Properly

This is the most critical section when investigating "publish succeeded but the message vanished."

| Mechanism | What does it tell you? | What does it NOT tell you? |
|---|---|---|
| `convertAndSend()` throws no error | Client-side send API call completed | That the broker routed it or a consumer processed it |
| **Publisher confirm ACK** | Broker confirmed handling the publish under confirm semantics | That the message entered the right business queue or a listener acked it |
| **Publisher confirm NACK** | Broker did not confirm successful publish handling | Whether a copy might or might not still exist |
| **`mandatory=true` + returned message** | Publish could not be routed to any queue under return rules | Whether a specific required queue out of multiple received it |
| **Consumer ack** | Delivery to a consumer was confirmed per queue semantics | That other subscribers/queues also processed it |

### Simple Example

```text
orders.events is a direct exchange.
Only binding: order.created.v1 -> orders.email.q

Producer sends key: order.create.v1  (missing the letter d)

With publisher confirms enabled:
  the broker can send publisher confirm ACK

With mandatory=true and publisher returns enabled:
  the broker returns the unroutable message (NO_ROUTE)

No matching binding:
  orders.email.q never receives this message
```

**ACK and RETURN can both happen for the same publish.** They answer two different questions: whether the broker handled the publish, and whether the exchange routed it to any queue.

### One Important Limit of Mandatory Returns

Suppose an event must reach both **Notification** and **Analytics**. If only the Notification queue is bound, the message still routes to at least one queue. `mandatory` may **produce no return**, even though Analytics is missing its binding. Publisher confirm ACK also will not warn that "Analytics subscriber never received it."

To verify every mandatory subscription, inspect **topology/bindings** and **each queue's processing path**; do not rely on `mandatory` as a check that "fanout reached all groups."

## 6. Enabling Publisher Confirms and Returns in Spring Boot

With Spring Boot 3.x and Spring AMQP, sample configuration:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /orders
    username: orders_publisher
    password: ${AMQP_ORDERS_PUBLISHER_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This configuration illustrates a broker that already has vhost `/orders`, the account, and appropriate publish permissions. **Never hardcode usernames/passwords in production code.** Real environments require TLS, secrets management, and `write` permission scoped to the needed exchanges.

The three settings serve distinct purposes:

1. `publisher-confirm-type: correlated` correlates confirms with each individual publish.
2. `publisher-returns: true` lets the client receive returned messages.
3. `template.mandatory: true` requests returns when a message cannot be routed per broker semantics.

**Setting `mandatory=true` alone is not enough** if the application has no callback/future or tracking mechanism to act on returned messages. **Enabling publisher confirms alone is also not enough** to know whether a message reached the intended queue.

## 7. Java Example: Capturing Confirms and Returned Messages

Suppose the system has exchange `orders.events` and queue `orders.email.q`. The producer sends `OrderCreated` via `RabbitTemplate`. Below is a callback configuration so **failure signals are never silently ignored**.

### 7.1. Configuring `RabbitTemplate`

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DiagnosticPublisherConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(DiagnosticPublisherConfiguration.class);

    @Bean("diagnosticRabbitTemplate")
    public RabbitTemplate diagnosticRabbitTemplate(
            ConnectionFactory connectionFactory) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMandatory(true);

        template.setConfirmCallback((correlation, ack, cause) -> {
            String eventId = correlation != null
                    ? correlation.getId() : "unknown";
            if (ack) {
                log.debug("Publisher confirm ACK eventId={}", eventId);
            } else {
                log.error("Publisher confirm NACK eventId={} cause={}",
                        eventId, cause);
                // Production: reconcile/outbox and bounded retry.
            }
        });

        template.setReturnsCallback(returned -> {
            log.error(
                "Unroutable publish exchange={} routingKey={} "
                        + "replyCode={} replyText={}",
                returned.getExchange(),
                returned.getRoutingKey(),
                returned.getReplyCode(),
                returned.getReplyText());
            // Avoid logging message body as it may contain sensitive data.
        });

        return template;
    }
}
```

`publisher-confirm-type=correlated` and `publisher-returns=true` must apply to the **actual ConnectionFactory used by this bean**. To verify callbacks work, publish against a real broker in an integration test; a mocked `RabbitTemplate` will not produce RabbitMQ confirms or returns.

If there are multiple `RabbitTemplate` or connection factory beans, use `@Qualifier` at injection points and verify which template the application actually uses. Configuring one template while the producer still injects the default template is a frequent mistake.

### 7.2. Sending an Event with `CorrelationData`

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderCreatedPublisher {
    private static final String EXCHANGE = "orders.events";
    private static final String ROUTING_KEY = "order.created.v1";

    private final RabbitTemplate template;

    public OrderCreatedPublisher(
            @Qualifier("diagnosticRabbitTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData publish(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is blank");
        }

        CorrelationData correlation = new CorrelationData(eventId);
        template.convertAndSend(
                EXCHANGE,
                ROUTING_KEY,
                eventId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);
        return correlation;
    }
}
```

The producer returns `CorrelationData` so the caller or a reconciliation layer can track confirms and returns under a stable `eventId`. **Never generate a new UUID to retry the same business event** if idempotency relies on the event ID.

### 7.3. Reading Confirm and Return in a Diagnostic Check

In an integration test or bounded synchronous diagnostic utility:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData data = publisher.publish("evt-test-1001");

CorrelationData.Confirm confirm =
        data.getFuture().get(5, TimeUnit.SECONDS);

if (!confirm.isAck()) {
    throw new IllegalStateException(
            "Publisher NACK: " + confirm.getReason());
}

ReturnedMessage returned = data.getReturned();
if (returned != null) {
    throw new IllegalStateException(
            "Message unroutable; exchange=" + returned.getExchange()
            + ", routingKey=" + returned.getRoutingKey());
}
```

The snippet above is for **time-bounded tests**, not advice to block HTTP threads on every publish in high-throughput systems. Under Spring AMQP's correlated confirms with returns enabled, returned message details attach to `CorrelationData` for correlation; verify exact behavior for your framework version.

If waiting for a confirm **times out**, the publish outcome may be **unknown**: the broker may have received the message while the acknowledgement failed to arrive in time. When retrying, rely on an outbox and idempotent consumers; never assume a timeout means the message was not delivered.

## 8. Creating Proper Topology with `RabbitAdmin`

A complete setup needs an exchange, a queue, and a **binding**. Creating only the first two resources while forgetting the third is a classic cause of lost routes.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersRoutingTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.email.q";
    public static final String KEY = "order.created.v1";

    @Bean
    public DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersEmailQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersEmailBinding() {
        return BindingBuilder.bind(ordersEmailQueue())
                .to(ordersExchange())
                .with(KEY);
    }
}
```

With a Spring Boot auto-configured `RabbitAdmin` and a privileged account, these beans can be declared on the broker through Spring AMQP's lifecycle. **The mere presence of Java beans in `ApplicationContext` does not prove the binding exists on the broker.**

If topology is pre-provisioned via IaC, runtime apps may not need `configure` permission; in that case apps should not cross-declare resources ad hoc. Follow a clear provisioning workflow and verify the result on the broker.

### An Easy-to-Miss Bug During Code Review

```java
// Wrong: methods create an exchange and a queue, but no Binding.
@Bean
public DirectExchange ordersExchange() {
    return new DirectExchange("orders.events");
}

@Bean
public Queue ordersEmailQueue() {
    return QueueBuilder.durable("orders.email.q").build();
}
```

If a producer publishes to `orders.events` with `order.created.v1`, `orders.email.q` is not bound automatically. **Having a queue name that looks similar or shares a prefix with an exchange does not create a binding.**

### Listener Using the Defined Queue

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersEmailListener {

    @RabbitListener(queues = OrdersRoutingTopology.QUEUE)
    public void onOrderCreated(String eventId) {
        // Production: process idempotently before ack.
        System.out.println("OrderCreated event: " + eventId);
    }
}
```

`@RabbitListener(queues = "...")` only specifies which queue to consume from. It **does not automatically create a direct/topic exchange and binding** for the producer's routing key. If you want annotation-based declaration, `@QueueBinding`/`@Exchange` can be used with proper permissions, but manage admin ownership carefully to avoid conflicts with IaC.

## 9. First-10-Minute Runbook When "Publish Succeeded but Nothing Was Received"

Do not rush to restart every service or delete queues. Trace from producer to broker to consumer:

### Step 1 — Capture One Concrete Event with a Fixed ID

Pick a recently published event (or a safe non-mutating test event) and record:

```text
eventId:    evt-1001
timestamp:  2026-11-26T08:00:00Z
broker:     rabbitmq.internal:5672
vhost:      /orders
exchange:   orders.events
routingKey: order.created.v1
queue:      orders.email.q
```

These values are **diagnostic examples**, not live broker settings. In production logs, record metadata sufficient for correlation, **never passwords, tokens, or PII-bearing bodies**.

### Step 2 — Verify Which Template/Connection the Producer Actually Uses

- Which `RabbitTemplate` bean is injected?
- Which host/port/vhost does its `ConnectionFactory` connect to?
- Were the exchange name or routing key overridden by a profile, environment variable, or feature flag?
- Did a message converter throw an exception before publishing?
- Which publisher confirm, return, or exception did the producer receive?

**Do not trust hardcoded values in source code if runtime environments/profiles override them.**

### Step 3 — Inspect Topology in the Right Vhost

From an authorized RabbitMQ admin environment:

```bash
# List exchanges, types, and durability on vhost /orders.
rabbitmqctl list_exchanges -p /orders name type durable

# List queues and message counts.
rabbitmqctl list_queues -p /orders \
  name messages_ready messages_unacknowledged consumers

# List exchange -> queue bindings and routing keys.
rabbitmqctl list_bindings -p /orders \
  source_name source_kind destination_name destination_kind routing_key
```

Supported CLI field names vary across RabbitMQ versions; if a command rejects a field, check `rabbitmqctl` help for your version. You can also use **RabbitMQ Management UI/API** to inspect exchanges, bindings, and queues visually in the right vhost.

Verify an entry matching:

```text
source_name      = orders.events
source_kind      = exchange
destination      = orders.email.q
destination_kind = queue
routing_key      = order.created.v1
```

Confirming only that "the queue has the right name" without seeing the matching binding is **not enough**.

### Step 4 — Match Exchange Type and Routing Key

If the exchange is `direct`, compare **exact characters** between the publish `routingKey` and the binding key. If `topic`, evaluate `*`/`#` patterns. If `fanout`, focus on bindings rather than routing keys.

Never guess from the name `orders.events` whether it is topic or direct; check its **actual type on the broker**.

### Step 5 — Inspect Publish Signals

| Signal from producer | Initial interpretation |
|---|---|
| `NOT_FOUND` / channel-closed exception on publish | Exchange or resource does not exist in that vhost |
| Publisher confirm **ACK** + **RETURN** | Broker handled publish, but message could not be routed per return rules |
| Confirm **ACK**, no RETURN | Likely routed to some queue; **does not guarantee the right intended queue** |
| Confirm **NACK** | Broker did not confirm success; investigate and retry safely |
| Confirm timeout | Outcome may be unknown; reconcile/outbox/idempotency needed |
| No confirm/return instrumentation | Insufficient data to conclude |

### Step 6 — If the Queue Actually Received Messages, Investigate Delivery

If metrics show queue ingress rising, the problem has shifted to consumption:

- High `messages_ready`, `consumers=0`: no consumer, wrong queue, listener never started, or connection failure.
- High `messages_unacknowledged`: slow listener, forgotten manual ack, or misconfigured prefetch/concurrency.
- Both ready and unacked low while ack rate climbs: messages may have been consumed and acked very quickly.
- DLQ growing: messages may have been rejected or expired, not "lost at the exchange."

A message no longer sitting in the queue **does not prove** it never arrived there.

## 10. Vhosts and Permissions: Topology Exists, Just "Somewhere Else"

RabbitMQ allows identically named exchanges and queues across **different vhosts**:

```text
vhost /orders
  exchange orders.events
  queue    orders.email.q
  binding  order.created.v1

vhost /sandbox
  exchange orders.events
  queue    orders.email.q
  (missing binding order.created.v1)
```

If a producer accidentally connects to `/sandbox` while the operator looks at `/orders` in the Management UI, it looks like "the binding is clearly there yet RabbitMQ still drops messages."

Verify:

1. Effective runtime `spring.rabbitmq.virtual-host`.
2. Username and per-vhost permissions: `configure` to declare, `write` to publish, `read` to consume.
3. Per-pod broker endpoint/cluster, active profile, and secret.
4. Whether the Management UI is filtered to the right vhost.

Example runtime configuration:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: /orders
    username: orders_publisher
    password: ${AMQP_ORDERS_PUBLISHER_PASSWORD}
```

If a user lacks `write` permission on an exchange, that produces an **authorization error**, not a silent unroutable publish. If a user tries to declare bindings via `RabbitAdmin` without sufficient permissions, the binding may fail to be created; inspect startup logs and real ACLs.

### Do Not Grant Full Permissions Just to Silence Errors

A dangerous workaround is granting `.*` for all permissions on a runtime user. It may temporarily reduce errors while granting unnecessary rights to delete or alter topology. Identify the exact **resource and operation** denied, grant minimal permissions, and use a separate provisioning identity for topology declaration whenever possible.

## 11. Deployment Race Condition: Producer Publishes Before Bindings Exist

A very real scenario:

```mermaid
sequenceDiagram
    participant D as Deploy pipeline
    participant P as Producer
    participant R as RabbitMQ
    participant C as Consumer
    D->>R: Declare exchange orders.events
    P->>R: Publish OrderCreated
    Note over R: No binding to orders.email.q yet
    R-->>P: Confirm ACK / return if configured
    D->>R: Declare queue and binding
    C->>R: basic.consume
    Note over R,C: Old message will not reappear
```

In practice, an exchange can exist several minutes before a new consumer group's queue and binding are created. If the producer publishes during that window, fixing the binding later **does not recover missed messages**.

### Prevention

- **Provision exchanges, queues, and bindings first**, before letting producers emit events subscribers must receive.
- Use versioned migrations and declare compatible topology ahead of rolling deployments.
- Do not treat `@DependsOn("rabbitAdmin")` as absolute proof that the broker received all declarations; declarations may follow connection lifecycle events.
- Verify real bindings on RabbitMQ or via integration tests.
- When adding a new subscriber group, explicitly decide whether **historical backfill** from an event store/outbox/DB is required; a new queue does not replay past events.

If topology is managed by IaC, cleanly separate runtime `RabbitTemplate`/`@RabbitListener` responsibilities from provisioning jobs. If the application self-declares via `RabbitAdmin`, verify permissions, admin ownership, connection factories, and declaration logs.

## 12. Distinguishing Missing Bindings from Alternate Exchanges

RabbitMQ supports **alternate exchanges (AE)**: an exchange can forward unroutable messages to a fallback exchange when configured.

```text
orders.events (direct)
   |-- matches key order.created.v1 --> orders.email.q
   |
   +-- no match --> orders.unroutable (alternate exchange)
                         |
                         +--> orders.unroutable.q
```

This improves observability and captures certain unroutable messages. However:

- **AE must be created and configured upfront**; it cannot rescue messages lost before AE was enabled.
- A message landing in a fallback queue **does not mean it reached the business queue**.
- You must monitor, triage, set retention, and manage replay for fallback queues.
- Avoid creating alternate-exchange loops or unowned fallback routing.
- `mandatory` and AE have specific interactions: test both routed and unrouted AE cases rather than inferring from the absence of returns.

If a system cannot afford to drop events on missing bindings, combine **preflight topology**, mandatory returns, AE/quarantine, an outbox, and reconciliation instead of relying on a single safeguard.

## 13. Do Not Confuse "Reached One Queue" with "All Groups Received It"

In pub/sub, a single publish may need to reach multiple queues:

```text
Topic exchange sales.events
   |
   +--> orders.email.q
   +--> orders.analytics.q
   +--> orders.search.q
```

If only `orders.email.q` has a matching binding, the publish still routes. **Mandatory returns are not designed to report that two other required queues are missing.**

When every group must receive the event:

1. Verify **each group's** bindings at deployment time.
2. Monitor **per-group queue ingress/ack/DLQ**.
3. Reconcile business outcomes per group using event IDs.
4. Design backfill/replay for late-added subscribers.

Never treat a publisher confirm ACK as a "distributed transaction" covering every consumer. RabbitMQ does not wait for all services to finish processing before ACKing the publisher.

## 14. Recovering Unroutable Messages: What Is Possible and What Is Not?

When routing was wrong, **fixing the binding only repairs future publishes**. Recovering past publishes depends on whether the system retained them elsewhere.

| Recovery source | What can be done? | Limitations |
|---|---|---|
| **Transactional outbox** | Relay/republish unconfirmed or unreconciled events | Must handle duplicates and unknown confirm states |
| **Alternate exchange + fallback queue** | Inspect, fix routing key, and republish in a controlled batch | Only captures events after AE/fallback became active |
| **Event store or CDC log** | Backfill by event ID or time window | Requires schema compatibility and replay side-effect policy |
| **Business database** | Reconstruct certain events from domain state | May lack original payload details or exact event ordering |
| **Only ordinary producer logs** | Identify affected event IDs | Often cannot reliably reconstruct valid payloads |
| **Stored nowhere** | No guaranteed automated recovery | Must report impact and handle business remediation manually |

### Safe Replay Procedure

1. **Freeze the blast radius:** identify time window, exchange/routing key/vhost, and affected subscribers.
2. **Fix topology**, verifying a test publish reaches the right destination first.
3. **Identify events to replay** from outbox/fallback/event store using immutable `eventId` values.
4. **Reconcile already-processed subscribers** to avoid duplicate emails, payments, or external side effects.
5. **Replay at a controlled rate**, watching ready/unacked queues, retries, and DLQs.
6. **Compare end-to-end counts and business outcomes**, not just successful `convertAndSend()` calls.

Lost confirms or network drops can leave the producer unsure whether a message was previously routed. **Design replay around at-least-once delivery + idempotent processing**, never assuming replayed events were definitely never delivered.

## 15. Event Identity and Inbox Tables to Prevent Duplicate Side Effects After Replay

Consider a consumer sending emails on `OrderCreated`:

```text
eventId = evt-1001

Attempt 1: email was sent, but ACK never reached RabbitMQ.
Attempt 2: message is redelivered or replayed after fixing the binding.
```

Without protection, the consumer may send the email twice. One pattern for internal side effects is an **inbox/dedup record**, typically keyed by `(consumerGroup, eventId)` inside the same transaction as the consumer's data changes.

```sql
CREATE TABLE consumer_inbox (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);
```

However, sending emails or calling payment HTTP APIs is an external side effect outside the DB; writing an inbox row alone does not guarantee exactly-once if the process crashes between calling the external provider and committing. Use an **outbox for side effects**, provider idempotency keys, or business reconciliation.

### Why Not Generate a New Event ID on Republish?

If a producer assigns a new event ID for the same logical event, consumers will treat it as an entirely new event and repeat the side effect. During replay, keep `eventId`/business identity stable and track `replayAttempt`/`reason` in administrative metadata or dedicated headers rather than mutating the original event identity.

## 16. Observability and Alerting to Catch Errors Early

If you only monitor "publishes per minute," dashboards can look green while every event fails to route to any queue.

| Metric/signal | Scope | Diagnostic value |
|---|---|---|
| Publish attempts | Producer, exchange | How many times the app attempted to send |
| Publisher confirms ACK/NACK/timeout | Producer | Whether the broker acknowledged handling the publish |
| **Publisher returns** | Producer, bounded-cardinality exchange/key | Detects unroutable messages via `mandatory` |
| Queue ingress/deliver/ack | Per queue | Confirms events arrived and flowed through the queue |
| `messages_ready` | Per queue | Backlog waiting for consumers |
| `messages_unacknowledged` | Per queue | In-flight deliveries awaiting ack |
| Consumer count | Per queue | Whether real consumers are registered |
| Retry/redelivery and DLQ | Per processing group | Distinguishes processing failures from routing failures |
| Topology drift/permission errors | Broker/vhost | Alerts on deleted bindings or bad ACLs |
| Business event outcomes | Application | Confirms events produced the intended business effects |

**Never add `eventId`, `orderId`, or arbitrary dynamic routing keys as metric tags** due to cardinality explosion. Keep event IDs in structured logs/traces; keep metric tags to bounded dimensions like exchange name, event group, outcome, and environment.

### Two Alerts Worth Having

1. **Rising returned-publish rate:** when messages are expected to be routable, even a handful of returns warrants investigation, especially after topology rollouts.
2. **Producer emitting events while a mandatory group's queue ingress drops anomalously:** evaluate over an appropriate window accounting for retries, fanout routing, and metrics scrape lag.

Do not mechanically compare "publish count == ack count" when an event fans out to multiple queues, retries occur, or a queue subscribes to only a subset of events.

## 17. Integration Tests Must Cover Both Valid and Broken Routing

Mockito unit tests can verify a producer called `convertAndSend("orders.events", "order.created.v1", ...)`, yet **cannot prove the exchange and binding exist on the broker**. `TestRabbitTemplate` also does not fully simulate real exchange routing: it can invoke listeners directly by queue name.

To prove missing-binding failures, use a **real RabbitMQ broker** in an isolated test environment, such as Testcontainers.

### 17.1. Test Scenario Matrix

| Test | Expected |
|---|---|
| Direct exchange with right binding and matching publish key | Confirm ACK, no return; message enters expected queue |
| Direct exchange exists but publish key is wrong | Confirm may ACK; with `mandatory=true`, returned message arrives |
| Exchange does not exist | Channel/protocol exception observed; distinct from unroutable |
| Topic exchange with key matching `*` | Message routed to right queue |
| Topic exchange with extra token | Not routed unless matched by `#` or another binding |
| Missing binding to a mandatory queue | Test detects queue received nothing even though publish API succeeded |
| Two queues required, only one bound | Mandatory does not detect the missing group; per-queue assertions catch it |
| Default exchange with routing key equal to queue name | Message enters the specified queue |
| Producer selects wrong vhost | Verifies message cannot route to topology in another vhost |
| Binding created after an unroutable publish | Earlier message does not magically reappear |
| Listener reads and acks very quickly | Queue ready may be 0, while business recorder confirms processing |
| Consumer throws exception/rejects | Message follows configured retry/requeue/DLX path |
| Connection lost after publish before confirm | Outcome may be uncertain; retry causes no duplicate side effect |

### 17.2. Real-Broker Test Example with `CorrelationData`

The snippet below assumes a **Spring Boot test context with `RabbitTemplate` configured for correlated confirms/returns and a `RabbitAdmin`**. Use a dedicated queue without competing `@RabbitListener` consumers.

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class RoutingWithRealBrokerTest {
    private static final String EXCHANGE = "it.orders.events";
    private static final String QUEUE = "it.orders.created";
    private static final String KEY = "order.created.v1";

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    RabbitAdmin rabbitAdmin;

    @BeforeEach
    void declareTestTopology() {
        DirectExchange exchange = new DirectExchange(EXCHANGE);
        Queue queue = new Queue(QUEUE, true);
        rabbitAdmin.declareExchange(exchange);
        rabbitAdmin.declareQueue(queue);
        rabbitAdmin.declareBinding(
                BindingBuilder.bind(queue).to(exchange).with(KEY));
        // Use a dedicated queue/vhost and purge/clean data between tests if needed.
    }

    @Test
    void correctKeyRoutesIntoExpectedQueue() throws Exception {
        String eventId = "evt-" + UUID.randomUUID();
        CorrelationData data = new CorrelationData(eventId);
        rabbitTemplate.convertAndSend(EXCHANGE, KEY, eventId, data);

        var confirm = data.getFuture().get(5, TimeUnit.SECONDS);
        assertThat(confirm.isAck()).isTrue();
        assertThat(data.getReturned()).isNull();

        Object payload = rabbitTemplate.receiveAndConvert(QUEUE, 5000);
        assertThat(payload).isEqualTo(eventId);
    }

    @Test
    void wrongKeyCanBeAckedButReturned() throws Exception {
        String eventId = "evt-" + UUID.randomUUID();
        CorrelationData data = new CorrelationData(eventId);
        rabbitTemplate.convertAndSend(
                EXCHANGE, "order.creatd.v1", eventId, data);

        var confirm = data.getFuture().get(5, TimeUnit.SECONDS);
        assertThat(confirm.isAck()).isTrue();
        assertThat(data.getReturned()).isNotNull();
        assertThat(data.getReturned().getRoutingKey())
                .isEqualTo("order.creatd.v1");
    }
}
```

**Conditions for this test to be meaningful:**

- A real RabbitMQ broker, the right vhost, and an account permitted to declare test topology.
- Connection factory enables `publisher-confirm-type=correlated` and `publisher-returns=true`.
- `RabbitTemplate` uses `mandatory=true`; otherwise `wrongKeyCanBeAckedButReturned` has no basis to expect a returned message.
- The test exchange has **no alternate exchange** and no other binding matching the wrong key.
- No other listener consumes from `it.orders.created`; use an isolated test queue or clean backlog so tests do not cross-contaminate.
- `RabbitAdmin` is actually created/injected; `@SpringBootTest` does not guarantee that bean if `spring.rabbitmq.dynamic=false`.

This shows the **assertion part of an integration test**, not broker startup. Use Testcontainers to start `RabbitMQContainer` and inject `spring.rabbitmq.host/port/username/password` via `@DynamicPropertySource`. To avoid flaky tests, pin a compatible RabbitMQ image and wait on explicit timeouts.

**Never test production by intentionally publishing bad messages into live business queues**: if you need negative-path experiments, use an isolated test exchange/queue/vhost with zero external side effects.

## 18. Practice Scenarios: Evidence-Based Diagnosis

### Scenario A — Publisher ACK Yet Queue Always Empty

**Facts:** exchange `orders.events` exists; producer uses key `order.created.v2`; queue `orders.email.q` only has binding `order.created.v1`; mandatory is off.

**Conclusion:** Highly likely a routing key / binding mismatch. Confirm ACK does not rule out unroutable messages. **Fix:** align event contract/routing key, add new version binding if migrating, enable returns, verify against broker, and assess replay for affected events.

### Scenario B — Publish Throws `NOT_FOUND`

**Facts:** producer sends to `orders.event` (missing trailing `s`), while broker only has `orders.events`.

**Conclusion:** Publishing to a nonexistent exchange differs from an existing exchange failing to route. **Fix:** verify exchange name/vhost, provision resource, inspect channel errors; if using an outbox, retry after fixing with deduplication.

### Scenario C — Management UI Shows the Right Binding Yet App Receives Nothing

**Facts:** UI is viewing vhost `/orders`, while producer runs with `spring.rabbitmq.virtual-host: /sandbox`.

**Conclusion:** Two vhosts have independent namespaces. **Fix:** inspect runtime config, account/ACL, broker endpoint, and UI filter; do not keep editing bindings in one vhost while the producer runs in another.

### Scenario D — Message Reaches Queue Yet Consumer Does Not Process

**Facts:** publish/queue ingress rises; `messages_ready` increases, `consumers=0`.

**Conclusion:** Not a missing-binding issue; the queue already received the message. **Fix:** inspect listener container startup, `@RabbitListener(queues=...)`, `read` permissions, connection/recovery, health, and deployment.

### Scenario E — Queue Ready Is 0 and Consumers Exist

**Facts:** ack rate rises, DLQ does not grow, yet application reports "message not seen."

**Conclusion:** Messages may have been processed and acked quickly by consumers; trace `eventId` in logs/inbox/business database. If no trace exists, check converter, listener error handling, and business mutations. **Do not recover by bulk resending** before reconciling.

### Scenario F — Fanout to Two Groups Missing One Group

**Facts:** Topic exchange `sales.events` has Notification binding but lacks Analytics binding. Confirm ACK, no mandatory return.

**Conclusion:** Message routed to **at least one** queue; mandatory does not validate every group. **Fix:** inspect per-group subscription topology, declare Analytics binding, and run controlled backfill if needed.

## 19. Production Handling and Recurrence Prevention Checklist

Before changing configuration:

- [ ] Identify broker, vhost, exchange, routing key, queue, and `eventId` for one concrete instance.
- [ ] Separate nonexistent exchange, unroutable publish, and already-consumed/acked message.
- [ ] Verify exchange type and **actual bindings** in the right vhost.
- [ ] Capture publisher confirm ACK/NACK/timeout and mandatory returns.
- [ ] Check each mandatory queue individually; do not look only at presence/absence of returns.
- [ ] Compare effective runtime producer config against source code and environment.
- [ ] Check `RabbitAdmin`, startup errors, `configure/write/read` permissions, and topology deployment ordering.
- [ ] Inspect `messages_ready`, `unacked`, consumer count, retry/redelivery, and DLQ.
- [ ] Identify viable replay sources: outbox, fallback queue, event store, or database.
- [ ] Replay only after idempotency/reconciliation and with rate limiting.
- [ ] Maintain positive/negative integration tests against real RabbitMQ and verify after rollout.
- [ ] Never log sensitive payloads or grant wildcard broker permissions just as a quick fix.

### Self-Check Questions

1. Why does `RabbitTemplate.convertAndSend()` throwing no error still fail to prove a message reached a queue?
2. How does publishing to a **nonexistent exchange** differ from publishing to an **existing exchange with no matching binding**?
3. When a direct exchange has binding `order.created.v1`, will routing key `order.created` be routed?
4. In a topic exchange, how do `*` and `#` differ?
5. Why can a publisher confirm ACK arrive alongside a returned message?
6. Will `mandatory=true` detect a missing Analytics binding if Notification still receives the event?
7. If a binding is added after an unroutable publish, will the older message reappear automatically?
8. When queue ready is 0, what else must you check before concluding the message was lost at the exchange?
9. Why can resending an event after a confirm timeout cause duplicate business effects?
10. Which tests require a real broker to prove exchange/routing key/binding behavior rather than mocking `RabbitTemplate`?

**Remember:** When events "disappear," investigate along the **producer -> exchange -> binding -> queue -> listener** path. A **nonexistent exchange** typically raises a channel error; an **existing exchange with no route** can still produce a publisher **ACK** while dropping the message unless returns or an alternate exchange provide a signal or fallback store. In Spring AMQP, combine `RabbitTemplate` with correlated confirms, `mandatory`/returns, pre-provisioned and verified topology, real-RabbitMQ integration tests, and outbox/idempotency so your system both detects routing errors and recovers safely.
