# Alternate Exchanges for Unroutable Messages

**Chapter:** Exchange  
**Scope:** RabbitMQ AMQP 0-9-1, exchanges, queues, bindings, routing; hands-on with Java client or Spring AMQP, combined with publisher confirms, unroutable message handling, load limiting, security, and operations.

A publisher emits an `OrderCreated` event to the `orders.events` exchange. Normally, the exchange has a binding to the order processing queue. However, when a publisher uses the wrong routing key, the deployment team hasn't created the binding yet, or the topology is mid-migration, the message may **fail to find any destination queue**. Without monitoring measures, the application might receive a positive publisher confirm while the message reaches no queue at all.

An **alternate exchange (AE)** is a fallback mechanism at RabbitMQ's **routing layer**: if the primary exchange cannot route a message to any queue, RabbitMQ attempts to route the message through another exchange designated as the AE. This feature is suitable for collecting unrouted messages, operating during topology transitions, or establishing a rule like "if no normal route matches, send to a fallback handler."

> **Immediate takeaway:** Alternate exchanges solve **unroutable publishes**. Dead-letter exchanges (DLX) solve situations where **a message already entered a queue and was rejected, expired via TTL, exceeded limits, etc.** The two mechanisms have similar-sounding names, yet trigger at different stages.

## 1. Learning Objectives

After this lesson, the learner will be able to:

- Explain what an **unroutable message** is and distinguish having no matching binding from publishing to a non-existent exchange.
- Describe how RabbitMQ forwards a message from a primary exchange to an alternate exchange.
- Design a topology with a primary exchange, a fanout AE, a normal processing queue, and a parking queue for unrouted messages.
- Configure an AE via a **policy** (recommended) or the `alternate-exchange` argument when declaring an exchange.
- Predict interactions among AE, the `mandatory` flag, `basic.return`, and publisher confirms.
- Distinguish AE from DLX, default bindings, and wildcard bindings.
- Write Java AMQP 0-9-1 and Spring AMQP examples and measure results on valid/invalid routing.
- Identify limitations: AE does not auto-create queues, does not prove business processing, does not guarantee durable storage by itself, and does not replace observing routing failures.

## 2. When Is a Message Unroutable?

In AMQP 0-9-1, a publisher publishes to an **exchange** with a **routing key**. The exchange uses its exchange type and bindings to find queues that should receive the message.

For example, a **direct** exchange `orders.events` has bindings:

```text
Exchange: orders.events (direct)

Binding key "order.created"   → Queue "orders.created.work"
Binding key "order.cancelled" → Queue "orders.cancelled.work"
```

| Routing Key on Publish | Matching Binding | Result |
|---|---|---|
| `order.created` | `order.created` | Delivered to queue `orders.created.work` |
| `order.cancelled` | `order.cancelled` | Delivered to queue `orders.cancelled.work` |
| `order.shipped` | None | **Unroutable** at the primary exchange |
| `order.created.v2` | None for this direct exchange | **Unroutable** at the primary exchange |

**Unroutable** means the routing evaluation delivers the message to zero queues. Common causes:

- The exchange has **0 bindings** to matching queues.
- Typo in the routing key, e.g., `orders.created` instead of `order.created`.
- Publisher uses a new event version key while bindings haven't been updated yet.
- A queue or binding was deleted during deployment.
- `topic`, `direct`, `headers`, or graph binding conditions do not lead to any destination queue.
- A service wants to handle "other events" on a default route, but that route has not been designed yet.

**Do not confuse with other errors:**

- Publishing to a **non-existent exchange**: the broker returns a channel exception, typically `404 NOT_FOUND`, and closes the channel. This is not an "unroutable at primary exchange" case for an AE to handle.
- Publisher rejected due to **missing write permission** or broker failure: handle authentication/authorization or operations; AE is not an error-fixing mechanism.
- Destination queue exists but has **no consumers**: the message still routes into the queue. AE **does not trigger** just because consumers are offline.
- Destination queue exists, yet consumer **rejects/nacks**, message **expires via TTL**, or queue **exceeds limits**: this falls under dead-lettering/queue policies, not publish-time AE.
- The default exchange `""` is a special RabbitMQ case and **does not support alternate exchanges**. When an AE is needed, use a **custom named exchange**.

## 3. How an Alternate Exchange Works

Suppose you have:

- Primary exchange `lab.orders.events` of type `direct`.
- Primary queue `lab.orders.created`, binding key `order.created`.
- Alternate exchange `lab.orders.unrouted` of type `fanout`.
- Fallback queue `lab.orders.parking` bound to the AE.

```mermaid
flowchart LR
    P["Java / Spring publisher"] -->|"lab.orders.events<br/>routingKey = order.created or order.unknown"| M{"Direct exchange<br/>lab.orders.events"}
    M -->|"Matches order.created"| Q[("lab.orders.created")]
    M -.->|"No destination queue<br/>→ AE fallback"| AE{"Fanout alternate exchange<br/>lab.orders.unrouted"}
    AE --> PARK[("lab.orders.parking")]
    Q --> C["Order processing consumer"]
    PARK --> TRIAGE["Routing investigation consumer/team"]
```

**Sequence on publish:**

1. Publisher sends a message to `lab.orders.events`.
2. RabbitMQ attempts to route according to the primary exchange's bindings.
3. If at least one destination queue matches, the message is delivered to those queues via normal routing; **it does not go through the AE just because an AE is declared**.
4. If no queue receives it, RabbitMQ attempts to route the same message through `lab.orders.unrouted`.
5. The `fanout` AE sends the message copy to every queue bound to it, regardless of routing key.
6. If `lab.orders.parking` is active with a matching binding, the message is held in the parking queue for investigation.

RabbitMQ documentation notes that a message forwarded to an AE **retains its body and message properties**, because this is **routing fallback**, not a new business event. The original routing key still matters if the AE is `direct` or `topic`.

### 3.1. Cases and Expected Outcomes

| Input | Primary Exchange Has Destination Queue? | AE Has Destination Queue? | Outcome |
|---|---|---|---|
| `order.created` | Yes | Not evaluated | `lab.orders.created` receives it |
| `order.unknown` | No | Yes | `lab.orders.parking` receives it |
| `order.unknown` | No | AE not configured | Message may be dropped or returned depending on `mandatory` |
| `order.unknown` | No | AE exists but has no target binding | May be dropped/returned if no other path exists |
| `order.created` while primary consumer stopped | **Yes**, queue still exists | Not evaluated | Message waits in primary queue; does not go to AE |
| Publish to non-existent `lab.orders.typo` | Not applicable | Not applicable | **Channel error**; not rescued by `lab.orders.events`'s AE |

### 3.2. Choosing an Alternate Exchange Type

An AE is also a regular AMQP 0-9-1 exchange, so you can pick the appropriate type:

| AE Type | How It Routes | When to Use? |
|---|---|---|
| **Fanout** | Ignores routing key, sends to every bound queue | Need a **catch-all** for unrouted messages to store/investigate |
| **Direct** | Exact routing key match | Want multiple fallback queues for specific known keys |
| **Topic** | Matches routing key patterns like `orders.#` | Want to group unrouted messages by namespace |
| **Headers** | Based on headers/binding arguments | Have custom classification rules tested explicitly |

In the lab, **fanout** is the clearest choice because we want to capture all messages unrouted by the primary exchange regardless of which key was wrong. **A direct AE with a single binding is not a catch-all**; if the routing key does not match that binding, the fallback reaches no queue either.

### 3.3. Can AEs Be Chained?

Yes. An AE can itself be configured so that when it also cannot route a message, it falls back to another AE. RabbitMQ stops the chain when a queue is found, the chain ends, or an already-visited exchange is encountered (preventing infinite loops).

However, **do not design long fallback chains unless genuinely necessary**: hidden branches make messages hard to trace. A single fanout AE with a parking queue and clear monitoring policy is usually easier to operate.

## 4. Configuring via Policy vs. Exchange Argument

RabbitMQ supports two ways to attach an alternate exchange to a primary exchange (not applicable to the default exchange):

1. **Policy**: declared on the broker, changeable without editing application code; this is the **approach recommended by RabbitMQ documentation**.
2. **Client-provided exchange arguments**: passing the `alternate-exchange` parameter when calling `exchange.declare`.

**When both declare an AE for the same exchange, the value in client arguments takes precedence over the policy.** This is crucial when operations wants to change the AE while an application keeps declaring the exchange with hardcoded arguments.

### 4.1. Policy via RabbitMQ Management UI

Assuming topology `lab.orders.events` and `lab.orders.unrouted` has already been created:

In Management UI, open **Admin → Policies** (exact location depends on version) and add a policy:

| Property | Sample Value |
|---|---|
| Name | `lab-ae-orders` |
| Pattern | `^lab\.orders\.events$` |
| Apply to | **Exchanges** |
| Definition key | `alternate-exchange` |
| Definition value | `lab.orders.unrouted` |
| Priority | e.g., `10` to avoid accidental conflicts with other policies |

Pattern is a regular expression, so literal dots are escaped as `\.`. Use `^` and `$` anchors so it **applies only to the intended primary exchange**, avoiding matching other exchanges.

Equivalent example using `rabbitmqctl` in Bash:

```bash
rabbitmqctl set_policy lab-ae-orders '^lab\.orders\.events$' \
  '{"alternate-exchange":"lab.orders.unrouted"}' \
  --apply-to exchanges --priority 10
```

When RabbitMQ runs in Docker, you can execute admin commands inside the container or use the Management UI. **PowerShell and Bash have different quoting rules**; if running the CLI on Windows, use the PowerShell syntax from RabbitMQ documentation rather than copying Bash quotes verbatim.

To inspect policies:

```bash
rabbitmqctl list_policies -p /
```

**Attention:** policies only apply within their corresponding **vhost**; if `-p` is omitted, the tool typically defaults to `/`. Ensure the primary exchange, AE, and queues belong to the same vhost. In operations, check other policies with overlapping patterns/priorities and check whether the primary exchange is overridden by client-supplied arguments.

### 4.2. Exchange Argument When Declaring with Java Client

In labs, you can declare the AE directly:

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("alternate-exchange", "lab.orders.unrouted");

channel.exchangeDeclare(
        "lab.orders.events",
        "direct",
        true,   // durable
        false,  // autoDelete
        arguments
);
```

The exact argument name per RabbitMQ documentation is `alternate-exchange`. Do not prepend `x-` to make `x-alternate-exchange`. "Exchange x-arguments" is the name of the protocol option group; it does not mean every key begins with `x-`.

**Deployment rule:** if operations uses policies to swap AEs flexibly, applications should declare the primary exchange **without an AE argument**. If you hardcode `alternate-exchange` and later update the policy, the policy may not take effect as expected. For an existing exchange, redeclaring the same name with incompatible arguments can return `PRECONDITION_FAILED`; never delete an active exchange just to update an argument.

### 4.3. Access Permissions

When declaring an exchange with an AE argument, RabbitMQ documentation states the application needs **configure** permission on the declared exchange, **read** permission on that exchange, and **write** permission on the AE. Additionally, publishing, creating queues, and binding require appropriate resource/vhost permissions.

Do not grant full vhost permissions to every publisher just because one component needs an AE. In production, a topology deployment component/ops team can manage exchanges/bindings/policies while publishers hold minimal publish permissions.

## 5. Alternate Exchange and the `mandatory` Flag

In AMQP 0-9-1, publishers can enable `mandatory=true` when publishing:

```java
channel.basicPublish(
        "lab.orders.events",
        "order.unknown",
        true,                 // mandatory
        properties,
        body
);
```

If ultimately **no queue receives the message**, RabbitMQ sends `basic.return` to the publisher; the client must register a **return callback/handler** to observe it. This signals **no destination**, not a consumer processing failure.

**Important rule:** if a message is not routed at the primary exchange, yet **is successfully routed by the AE into the parking queue**, RabbitMQ considers the message **routed** for `mandatory` purposes. Thus the publisher **does not receive `basic.return`**, even though normal business queues did not receive the message.

### 5.1. Matrix Combining AE, `mandatory`, and Confirms

| Condition | `mandatory` | Return (`basic.return`)? | Publisher Confirm? |
|---|---:|---|---|
| Primary exchange routes to a queue | `true` or `false` | No | Confirm sent per broker processing result |
| Primary does not route, AE routes to parking queue | `true` or `false` | **No** | Confirm sent per broker processing result |
| Primary does not route, no AE or AE also doesn't route | `false` | No; message may be dropped | **May still ACK confirm**, does not prove a queue exists |
| Primary does not route, no AE or AE also doesn't route | `true` | **Yes**, reports unroutable | Confirm sent; return is sent before corresponding confirm |
| Publish to non-existent exchange | Any | Not a normal `NO_ROUTE` case | Channel closed by protocol error; handle error and uncertain state for in-flight publishes |

Accordingly:

- **No returned message ≠ message reached the desired business queue.** It might have been forwarded by the AE to a parking queue.
- **Positive confirm ≠ consumer processed it**, and does not guarantee routing to a specific business queue.
- To confirm the exact business destination queue, application-level tracking/state is needed; an AE is a fallback route and does not replace outcome feedback contracts.
- With `mandatory=true` and **no queue receiving it**, RabbitMQ sends `basic.return` **before** the corresponding publisher confirm. Clients must handle both callbacks and correlate them by message ID/correlation.

### 5.2. Callback Ordering Example

```mermaid
sequenceDiagram
    participant P as Publisher
    participant M as lab.orders.events
    participant AE as lab.orders.unrouted
    participant Q as lab.orders.parking

    P->>M: publish(order.unknown, mandatory=true)
    Note over M: No matching binding
    M->>AE: Forward message to AE
    AE->>Q: Route into parking queue
    Note over P,Q: A queue received the message
    M-->>P: Publisher confirm ACK
    Note over P: No basic.return emitted because AE routed it
```

If the binding from the AE to the parking queue is removed and no other fallback path exists, the `mandatory=true` case becomes one that triggers `basic.return`.

## 6. Distinguishing AE from Dead-Letter Exchange, Wildcards, and Publisher Returns

| Mechanism | When Triggered? | Target | What It Solves |
|---|---|---|---|
| **Alternate exchange** | Primary exchange finds no **destination queue on publish** | Fallback exchange and its bound queues | Capturing unroutable messages, fallback routing |
| **Dead-letter exchange (DLX)** | Message **already entered a queue** and was rejected/nacked without requeue, expired via TTL, or hit a supported dead-letter condition | Exchange declared/configured by policy as DLX on the queue | Handling messages not processed/retained in the source queue |
| **Mandatory return** | End of routing leaves zero receiving queues and publisher set `mandatory` | Returns message to publisher via callback | Detecting publishes with no route |
| **Publisher confirm** | Broker replies with publish processing status per confirm mechanism | Publisher callback | Confirming broker accepted/handled publish at protocol level |
| **Topic wildcard binding** | Topic exchange has a binding pattern matching the routing key, e.g. `#` | Regular destination queue | Subscribing to groups of routing keys via patterns |

### 6.1. Why Doesn't AE Replace DLX?

Suppose an `OrderCreated` message has the right routing key and enters `orders.created.work`. The consumer reads malformed JSON and calls `basicReject(tag, false)`. **The AE on `orders.events` does not handle this case**, because the initial publish routed successfully.

To retain failed messages, the source queue needs a DLX and matching binding. An architecture can **use both simultaneously**:

```mermaid
flowchart LR
    PUB["Publisher"] --> E{"orders.events"}
    E -->|"Has route"| WORK[("orders.created.work")]
    E -.->|"No route"| AE{"orders.unrouted.ae"}
    AE --> PARK[("orders.routing.parking")]
    WORK --> C["Consumer"]
    C -->|"Reject / TTL / policy"| DLX{"orders.errors.dlx"}
    DLX --> DLQ[("orders.processing.dlq")]
```

Here, `orders.routing.parking` helps uncover **topology/routing key** errors; `orders.processing.dlq` helps investigate **delivery/processing** failures. Separate naming, dashboards, and runbooks prevent mixing up root causes.

### 6.2. Why Not Always Use a `#` Binding?

A `#` binding on a **primary topic exchange** matches almost every routing key. Messages that would otherwise be "unrouted" get pushed into a catch-all queue like a normal route. That can be valid if intentionally designed, yet has two differences:

- An AE receives a message only when **zero queues were routed to** on the primary exchange.
- A wildcard queue receives messages **that already went to other destination queues**, creating extra copies and keeping that monitoring path from indicating routing errors exclusively.

Therefore, an AE is usually better for a queue collecting **only unrouted messages**.

### 6.3. Does AE "Re-Publish" Like a Second Application Publish?

RabbitMQ documentation explains that RabbitMQ forwards the message to the AE to attempt routing again. This happens **inside the broker**, not as a second `basicPublish` call from the application. The message does not automatically gain `x-death` or a new reason code just from passing through an AE; `x-death` primarily belongs to dead-lettering.

If you want to record a business reason like `"UNKNOWN_ROUTING_KEY"`, attach logs/metadata in the parking processor or a separate audit store; do not assume a specific routing-error header is added automatically.

## 7. Full Topology Hands-On with Java AMQP 0-9-1

Goal: use one connection/channel to declare topology and publish two messages:

- `order.created` → enters the normal queue.
- `order.unknown` → goes through AE into the parking queue.
- With `mandatory=true` and AE active, **no `basic.return`** occurs for either message.

### 7.1. Preparing the Lab Environment

You need a running RabbitMQ AMQP 0-9-1 broker, a JDK, and a compatible Java client. Adjust host/port/user/vhost if RabbitMQ runs on a separate machine. Plain Java Maven dependency example:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

This is an illustrative 5.x client version for reproducibility. In real projects, check RabbitMQ Java client releases and support policies. Do not pick a Java client matching the broker's major version number solely to match numbers.

If you need an isolated broker for learning, run a RabbitMQ container with the management plugin:

```bash
docker run -d --name rabbitmq-ae-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

The `labuser/labpass` credentials and loopback bindings are for labs only. If ports are already in use, change the host ports and update the client; do not overwrite a broker serving another exercise.

### 7.2. Declaring Exchanges and Queues

The snippet below uses an **exchange argument** to keep the experiment self-contained. In production applications, prefer policies as described in Section 4.

```java
import com.rabbitmq.client.Channel;
import java.util.HashMap;
import java.util.Map;

public final class AlternateExchangeTopology {
    public static final String MAIN = "lab.orders.events";
    public static final String ALTERNATE = "lab.orders.unrouted";
    public static final String BUSINESS_QUEUE = "lab.orders.created";
    public static final String PARKING_QUEUE = "lab.orders.parking";

    public static void declare(Channel channel) throws Exception {
        // 1. Create the alternate exchange and parking queue first.
        channel.exchangeDeclare(ALTERNATE, "fanout", true);
        channel.queueDeclare(PARKING_QUEUE, true, false, false, null);
        channel.queueBind(PARKING_QUEUE, ALTERNATE, "");

        // 2. Attach alternate-exchange to the primary direct exchange.
        Map<String, Object> arguments = new HashMap<>();
        arguments.put("alternate-exchange", ALTERNATE);
        channel.exchangeDeclare(MAIN, "direct", true, false, arguments);

        // 3. Only valid routing keys enter the business queue.
        channel.queueDeclare(BUSINESS_QUEUE, true, false, false, null);
        channel.queueBind(BUSINESS_QUEUE, MAIN, "order.created");
    }
}
```

**Why declare the AE and parking queue first?** It avoids a window where the primary exchange has a fallback configured whose target isn't ready yet. If an AE references a non-existent exchange, RabbitMQ may log a warning and fail to route via fallback as intended.

**Why durable?** Exchanges and queues are declared durable so topology survives restarts within broker capabilities and config. However, durable messages still need `deliveryMode=2` (persistent), publisher confirms, and appropriate queue types/broker settings; **durable topology alone does not guarantee all messages are saved**.

**Caution when re-running:** if `lab.orders.events` already exists **without** the AE argument or with different arguments, redeclaring can fail with `PRECONDITION_FAILED`. Never delete an exchange holding real traffic/data; practice in an isolated lab vhost/namespace.

### 7.3. Publisher with Confirms and Return Callback

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class AlternateExchangeLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        try (Connection connection =
                     factory.newConnection("alternate-exchange-lab");
             Channel channel = connection.createChannel()) {

            AlternateExchangeTopology.declare(channel);

            channel.addReturnListener(returned -> {
                String id = returned.getProperties().getMessageId();
                System.out.println("RETURN: messageId=" + id
                        + ", code=" + returned.getReplyCode()
                        + ", text=" + returned.getReplyText()
                        + ", routingKey=" + returned.getRoutingKey());
            });

            channel.confirmSelect();

            send(channel, "order.created");
            send(channel, "order.unknown");

            // Confirm indicates broker accepted publish;
            // does not mean consumers completed business processing.
            channel.waitForConfirmsOrDie(5000);
            System.out.println("Publisher confirms received");
        }
    }

    private static void send(Channel channel, String routingKey)
            throws Exception {
        String eventId = UUID.randomUUID().toString();
        String payload = "{\"eventId\":\"" + eventId
                + "\",\"eventType\":\"OrderCreated\"}";

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .messageId(eventId)
                        .build();

        channel.basicPublish(
                AlternateExchangeTopology.MAIN,
                routingKey,
                true,  // mandatory: request return if ultimately unrouted
                properties,
                payload.getBytes(StandardCharsets.UTF_8));

        System.out.println("Published: " + routingKey
                + ", messageId=" + eventId);
    }
}
```

The demo intentionally uses a very simple JSON payload to focus on **routing**. Real business consumers still need full message contracts, schema validation, idempotency, and error-handling workflows.

After running, the program is expected to print `Published` twice and `Publisher confirms received`. **There is no `RETURN`** when both messages route (one to the primary queue, one via AE to the parking queue). If a return still fires, inspect exchanges/bindings/AE and broker logs.

### 7.4. Verifying Queues via Management UI

Visit `http://127.0.0.1:15672` with the lab account and check **Queues and Streams**:

| Queue | Ready Increase After First Run, With No Consumers |
|---|---:|
| `lab.orders.created` | +1 |
| `lab.orders.parking` | +1 |

`+1` here is the **expected increment**, not necessarily a Ready total of 1 if messages remained from a previous run. To measure cleanly, start with an empty lab, stop consumers, and record counts before and after.

Open the `lab.orders.events` exchange page and check binding `order.created`; open `lab.orders.unrouted` and check the binding to the parking queue. In RabbitMQ's GUI, policies/arguments may be shown in exchange details; verify the **effective configuration**, not merely that the AE exists.

### 7.5. Experiment When No Fallback Path Remains

In an **isolated lab**, stop publishers and consumers and remove the binding between `lab.orders.unrouted` and `lab.orders.parking`. Then publish `order.unknown` with `mandatory=true`.

Expectations:

1. The primary exchange finds no destination queue.
2. The `fanout` AE has no bound queue.
3. RabbitMQ sends **`basic.return`** to the publisher.
4. The broker can still send a **publisher confirm ACK** per unroutable message semantics; a positive confirm does not mean it was stored in a queue.
5. Register the callback before publishing so you do not miss the return.

Restore the binding to the parking queue after testing if needed. **Never remove bindings in production** just to simulate failures.

### 7.6. Experiment When the Primary Consumer Stops

Keep the `order.created` binding to `lab.orders.created` intact, with no consumer running. Publish a new `order.created`.

Expectation: the message waits in `lab.orders.created`; **it does not go to parking**. The AE does not care whether consumers are online, as long as the primary exchange still routes to a queue.

## 8. Equivalent Configuration with Spring AMQP

In a Spring Boot app, Spring AMQP supports `ExchangeBuilder.alternate(...)`. The sample below uses AMQP 0-9-1 with `RabbitTemplate` and `@RabbitListener`.

> **Version note:** choose the right Spring Rabbit/AMQP starter for your Spring Boot version. Boot 3.x typically uses `spring-boot-starter-amqp`; in Boot 4.2, the AMQP 0-9-1 starter is `spring-boot-starter-rabbitmq`. Check docs for your exact version before configuring.

### 8.1. Topology as Spring Beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderAlternateExchangeConfig {

    @Bean
    public FanoutExchange parkingExchange() {
        return ExchangeBuilder
                .fanoutExchange("lab.orders.unrouted")
                .durable(true)
                .build();
    }

    @Bean
    public DirectExchange ordersExchange() {
        return ExchangeBuilder
                .directExchange("lab.orders.events")
                .durable(true)
                .alternate("lab.orders.unrouted")
                .build();
    }

    @Bean
    public Queue createdQueue() {
        return QueueBuilder.durable("lab.orders.created").build();
    }

    @Bean
    public Queue parkingQueue() {
        return QueueBuilder.durable("lab.orders.parking").build();
    }

    @Bean
    public Binding createdBinding(
            @Qualifier("createdQueue") Queue queue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersExchange)
                .with("order.created");
    }

    @Bean
    public Binding parkingBinding(
            @Qualifier("parkingQueue") Queue queue,
            FanoutExchange parkingExchange) {
        return BindingBuilder.bind(queue).to(parkingExchange);
    }
}
```

Spring AMQP typically uses `RabbitAdmin` to declare these exchange/queue/binding beans on the broker upon connecting; ensure the application has declare permissions and no conflicting legacy topology exists.

**In production using policies:** remove `.alternate("lab.orders.unrouted")` from the primary exchange bean and manage the AE via broker policy. This lets operations swap AEs without modifying or redeploying applications, avoiding client arguments overriding policies.

### 8.2. Configuring Publisher Confirms and Returns

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Load password via SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Set the `SPRING_RABBITMQ_PASSWORD` environment variable in the lab. Do not commit real passwords to source code.

- `publisher-confirm-type: correlated`: enables publisher confirms to correlate broker outcomes with publishes.
- `publisher-returns: true`: prepares callbacks for unroutable `mandatory` messages.
- `template.mandatory: true`: tells the broker to return messages when ultimately no destination queue exists.
- When a message is successfully routed by the AE, the returns callback **is not invoked**, even though the message did not reach a business queue.

### 8.3. Publisher with Both Callbacks

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.UUID;

@Configuration
public class OrderPublisherDemo {

    @Bean
    public ApplicationRunner publishDemo(RabbitTemplate template) {
        return args -> {
            template.setReturnsCallback(returned ->
                    System.out.println("RETURN: "
                            + returned.getReplyText()
                            + ", routingKey=" + returned.getRoutingKey()));

            template.setConfirmCallback((correlationData, ack, cause) ->
                    System.out.println("CONFIRM: "
                            + (correlationData == null
                            ? "unknown" : correlationData.getId())
                            + ", ack=" + ack + ", cause=" + cause));

            String a = UUID.randomUUID().toString();
            template.convertAndSend(
                    "lab.orders.events",
                    "order.created",
                    "normal-" + a,
                    new CorrelationData(a));

            String b = UUID.randomUUID().toString();
            template.convertAndSend(
                    "lab.orders.events",
                    "order.unknown",
                    "fallback-" + b,
                    new CorrelationData(b));
        };
    }
}
```

`RabbitTemplate` manages channels via the connection factory; callbacks are invoked asynchronously and may arrive after `ApplicationRunner` returns. In real applications, do not publish unconditionally on every startup if that causes duplicate sends; this example is strictly for routing verification.

A single `RabbitTemplate` currently supports only one returns callback, so manage callbacks centrally if multiple services share a template. Do not let one component accidentally overwrite another's callback.

### 8.4. Parking Queue Consumer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class UnroutedMessageObserver {
    @RabbitListener(queues = "lab.orders.parking")
    public void observe(String payload) {
        // Lab: print only event ID or control information.
        System.out.println("Captured unroutable event: " + payload);
    }
}
```

While this listener runs, Ready counts in the parking queue can drop to 0 quickly because messages are consumed and auto-ACKed by the container when the listener succeeds. To **inspect queue depth**, pause the listener and keep consumers stopped during publish. In production, persist/triage messages via a dedicated workflow; avoid logging entire payloads containing sensitive data.

## 9. Why Not Treat AE as "Delivery Success"?

An AE only ensures a **fallback path can be attempted**. It does not provide business outcome confirmation to the publisher. Different confirmation levels:

```mermaid
flowchart TD
    A["Publisher creates message"] --> B["Broker receives and evaluates route"]
    B --> C{"Primary exchange has destination queue?"}
    C -->|"Yes"| D["Business queue receives message"]
    C -->|"No"| E["Alternate exchange"]
    E --> F{"AE has destination queue?"}
    F -->|"Yes"| G["Parking queue receives message"]
    F -->|"No"| H["Return if mandatory<br/>or drop"]
    D --> I["Consumer processes and ACKs"]
    G --> J["Triage / fix topology / replay"]
```

| Confirmation Level | Question Answered | What Is Still Unconfirmed |
|---|---|---|
| Publish call does not throw immediately | Client invoked send API | Did the broker definitely receive and persist the message? |
| Publisher confirm ACK | Broker processed publish per confirm semantics | Did the message reach the right **business queue** and did a consumer process it? |
| No `basic.return` when `mandatory=true` | Routing ended at some queue, including a queue via AE | Did the message follow the intended business path? |
| Message appears in parking queue | Fallback caught an unrouted message | Is the routing bug fixed and is replay safe? |
| Business consumer ACK | Consumer confirmed delivery per ack mode | Were side effects truly idempotent/consistent if code had bugs? |

For end-to-end reliability, applications still need publisher confirms, return monitoring, event storage/outbox where appropriate, consumer acknowledgements, idempotency, and correlation ID tracing.

## 10. Handling the Parking Queue and Replay Decisions

A parking queue is a **message retention mechanism** for root-cause analysis. If messages simply accumulate with nobody/nothing processing them, an AE just turns silent loss into an unmanageable backlog.

A recommended triage workflow:

1. **Detect:** parking queue Ready count grows or oldest message age crosses threshold.
2. **Group failures:** classify by source exchange, routing key, message type/version, producer, and onset time.
3. **Identify root cause:** producer used wrong routing key, binding wasn't deployed, queue was deleted, event contract changed, or event shouldn't have been published.
4. **Fix topology/producer:** verify schema/routing in a test environment before applying.
5. **Decide on replay:** for messages needing business processing, replay under control to the **correct exchange/routing key**. Never blindly auto-replay everything without verification.
6. **Monitor outcomes:** publisher confirms, returns, message IDs, destination queues, ACKs, and business impact.
7. **Clean up data afterward:** purge/archive parking messages only according to retention and audit policies.

### 10.1. Replay Risks

Messages in a parking queue may have aged significantly; meanwhile:

- Order status may have changed or the transaction was cancelled.
- The same event may already have been processed via another path.
- The producer may have re-emitted the event with the new routing key.
- Old schema versions may no longer be supported by newer consumers.
- Replaying too many messages at once can cause traffic spikes on consumers/databases.

Therefore, replays require **idempotency by `eventId`**, current-state checks, and rate limiting. For events with ordering requirements, check ordering by `orderId` or aggregate key. There is no guarantee that "replaying from AE always preserves original order."

### 10.2. Adding Information Sources for Investigation

Because an AE does not automatically add `x-death` or a mandatory "reason header," publishers should supply valid metadata:

```json
{
  "eventId": "4a2bc50c-d79f-42bc-99fa-270f9b26996d",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T04:30:00Z",
  "orderId": "ORD-1001"
}
```

Properties can include `messageId`, `correlationId`, `type`, and `contentType`. The parking consumer or observability pipeline records the **received exchange/routing key**, producer info, and timestamp to trace origin; if a message traversed a complex exchange graph, verify which metadata is actually available on delivery rather than assuming the broker stores a complete history of every traversed exchange.

Do not log full payloads containing emails, phone numbers, or secrets; DLQ/parking queues require proper ACLs and retention.

## 11. Load Limits, Durability, and Operations

### 11.1. Parking Queues Still Have Limits

If 1,000 messages per minute arrive with the wrong routing key and no parking consumer runs, the queue grows by about **60,000 messages/hour**. With an average 2 KiB payload, body data alone is roughly **117 MiB/hour** (excluding metadata, replication, logs, and overhead).

```text
1,000 messages/min × 60 min = 60,000 messages
60,000 × 2 KiB ≈ 117 MiB body/hour
```

An AE does not rate-limit, auto-expire old backlogs, or turn the broker into infinite storage. Plan for:

- Parking queue ingress/egress rates, Ready/Unacked counts, message age, and disk usage.
- Queue type, durability, persistent delivery mode, and publisher confirms.
- Queue length/byte limits, TTL, overflow policy, disk alarms, and flow control.
- Number of triage consumers/workers, backoff policies, and replay rate limits.
- Alerting when the parking queue spikes unexpectedly after a new release.

When high durability is required, consider a **quorum queue** for parking per business requirements and operational capacity; quorum queues carry their own replication and resource costs. **Do not equate "AE routed it" with "durably persisted across node failure."**

### 11.2. Guarding Against Data Loss When AE Targets Fail

Scenarios to rehearse:

| Incident | Possible Impact | What to Monitor |
|---|---|---|
| AE does not exist | Fallback fails, broker logs warning; message may be lost/returned depending on config | Broker logs, returns, routing metrics |
| AE exists but has no target queue/binding | Message remains unrouted after fallback | Mandatory returns, queue topology |
| Parking queue full or hits overflow/TTL | Message may not be retained as expected | Queue limits, dead-letter policies, confirms/nacks |
| Publisher loses connection before confirm | Uncertain publish state | Outbox, safe retries, `eventId` |
| Parking consumer mishandles and ACKs | Evidence lost before triage | Maintain consumer carefully; ACK only after saving results |
| Policy updated while exchange has client AE argument | Policy does not control AE as expected | Exchange arguments, effective policy state |
| Application auto-redeclares topology | Arguments/bindings may reappear or fail mismatch | `RabbitAdmin`, client startup logs |

To prevent losing visibility when an AE fails, publishers **should still enable mandatory returns and confirms** whenever product requirements demand detecting messages that reach no queue. When using a fanout AE with a single queue, confirming arrival in parking requires combining queue observation with publish outcomes.

### 11.3. Security

AEs do not bypass RabbitMQ vhost or permission rules. When designing:

- Place the primary exchange and AE in the right vhost with separate declare/publish/bind permissions.
- Restrict read access to the parking queue; messages may contain data from many publishers/event types.
- Use TLS over untrusted networks; never hardcode production credentials.
- Avoid an unquotaed catch-all parking queue for data that untrusted parties can send into.
- Name policies clearly and avoid overly broad regexes like `.*` applying AE to every exchange.

## 12. Common Failure Analysis

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| Wrong-key message missing from parking queue | AE not attached, wrong AE name, missing binding from AE to queue, different vhost | Check exchange arguments/policies, bindings, and vhost |
| Wrong-key message still enters business queue | Primary exchange has a wildcard or other matching binding | Inspect the entire binding graph before assuming unroutable |
| Publisher sees no `basic.return` | **AE routed it successfully**, or publisher omitted mandatory/callback | Check parking queue; enable returns and mandatory if needed |
| Publisher confirm ACK received yet business consumer gets nothing | AE routed to parking or no consumer is running | Check target queues and consumer/Ready status |
| Publishing to misspelled exchange closes channel | Exchange does not exist (`404 NOT_FOUND`) | Fix name/declare topology; open a new channel after error |
| Exchange declare fails with `406 PRECONDITION_FAILED` | Exchange already exists with incompatible type/durable/arguments | Check existing topology; do not auto-delete in production |
| Updating policy does not change AE | Client-supplied `alternate-exchange` argument overrides policy | Inspect exchange arguments and how apps declare them |
| Parking queue grows rapidly | Producer batch-sending wrong keys, missing binding, or release mismatch | Alert, identify producer/version, fix topology, throttle load |
| Parking queue Ready stays 0 despite incoming messages | Parking consumer is reading/ACKing fast | Stop consumer in lab to measure, or check deliver/ack rates |
| Messages from parking replayed multiple times | Missing idempotency or uncontrolled replay workflow | Use `eventId`, state logs, and replay limits |

At the command line, use **read-only** commands on the lab broker:

```bash
rabbitmqctl list_exchanges -p / name type
rabbitmqctl list_bindings -p /
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
rabbitmqctl list_policies -p /
```

When running in Docker, use `docker exec rabbitmq-ae-lab rabbitmqctl ...` (substituting the actual container name). Metrics in Management UI or Prometheus should also be cross-checked with application logs, because a message routed into parking may not be counted as "unroutable dropped/returned."

## 13. Comprehensive Lab Exercise

**Context:** a system initially understands only `order.created`. After the producer rolls out `order.refunded`, the binding does not exist yet; operations wants visibility into the new messages and zero silent drops during rollout.

### Task A — Build Topology and Predict Results

1. Create `lab.orders.events` of type direct.
2. Create `lab.orders.created` and bind `order.created`.
3. Create `lab.orders.unrouted` of type fanout and `lab.orders.parking`.
4. Bind the parking queue to the AE.
5. Attach the AE via policy or argument. **Do not attach both ways if you want clear observation of precedence.**
6. Publish `order.created`, `order.refunded`, and `order.typ0` with `mandatory=true`.

**Table to complete:**

| Routing Key | Business Queue | Parking Queue | Return Callback |
|---|---|---|---|
| `order.created` | ... | ... | ... |
| `order.refunded` | ... | ... | ... |
| `order.typ0` | ... | ... | ... |

Expected: only `order.created` enters the business queue; the other two enter parking if AE works, **with no return**.

### Task B — Verify Mandatory Return When AE Has No Binding

In an **isolated lab**, temporarily remove the AE → parking queue binding and publish a message with no matching key. Record `basic.return`, publisher confirm, and broker logs. Restore the binding afterward. Explain why a positive confirm can still appear even though zero queues received the message.

### Task C — Prove AE Differs from DLX

1. Send a message with a valid key into `lab.orders.created`.
2. Attach a consumer and reject the message with `requeue=false`.
3. Observe the message **does not automatically move to the AE**; if the primary queue has no DLX, the message has nowhere to dead-letter.
4. Configure a separate DLX and error queue in the lab, and repeat to compare.
5. Draw the two-branch diagram: routing failures from exchanges vs. processing failures from queues.

### Task D — Change Policy Without Redeploying Publisher

1. In a **policy-based** lab, create another AE `lab.orders.unrouted.v2` and a new parking queue with a valid binding.
2. Update the primary exchange's policy to point to the new AE.
3. Publish a message with a wrong routing key and verify the new parking queue receives it.
4. If updating the policy still routes to the old queue, check whether the primary exchange has an `alternate-exchange` argument overriding the policy.
5. Record the policy change timestamp and test a new message to confirm the configuration took effect.

### Task E — Calculate Load and Design Alerts

Suppose misrouted rate jumps from 5 messages/min to 500 messages/min after a release. Choose alerts for:

- Message count in the parking queue and age of the oldest message.
- Publish rate with the new routing key.
- Processing success rate after replay and duplicate replay count.
- Disk/memory alarms and publisher confirm latency.
- Target routing-error resolution time (e.g., 15 minutes for critical events), published per an assumed lab SLA.

Do not pick rigid thresholds from examples without measuring real workload.

## 14. Self-Assessment Questions

1. When does RabbitMQ use an exchange's AE?
2. Is a consumer stopping enough to trigger an AE? Why?
3. Does `mandatory=true` trigger `basic.return` when a fanout AE has delivered the message into a parking queue?
4. Why doesn't a publisher confirm ACK mean the message reached a business queue?
5. Can an AE replace a DLX when a consumer rejects with `requeue=false`?
6. Why choose a policy instead of hardcoding AE when you want flexible topology changes?
7. Does RabbitMQ prioritize policy or client argument if both configure AE?
8. Can you attach an alternate exchange to the default exchange `""`?
9. If a direct AE has no matching binding, what is the outcome?
10. If you publish to a **non-existent** exchange, does another exchange's AE handle the message?
11. When should you use a dedicated parking queue for routing errors instead of a `#` binding on the primary exchange?
12. What steps ensure replaying from a parking queue does not multiply duplicate business side effects?

**Hint:** think in terms of two milestones: **routing on publish** and **processing after entering a queue**. AE mainly relates to the first milestone.

## 15. Checklist for Using AE in Real Systems

- [ ] Primary exchange is a custom named exchange (not the default exchange).
- [ ] AE exists, is in the right vhost, and has a valid destination queue/binding.
- [ ] AE type (fanout/direct/topic) is chosen to match fallback intent.
- [ ] Policy is scoped to specific exchange names; not unintentionally overridden by client arguments.
- [ ] Publishers use confirms and returns/mandatory when final no-route detection is required.
- [ ] Tested all three cases: primary route succeeds, primary fails while AE succeeds, both fail to route.
- [ ] Verified that having no consumers **does not** route messages to the AE.
- [ ] Distinguished the AE parking queue from consumer DLQs.
- [ ] Parking queue has appropriate durability, quota/retention, alerting, and access control.
- [ ] Triage/replay runbook exists, preserving `eventId` and idempotency.
- [ ] Measured Ready/Unacked counts, fallback routing rate, publisher confirms, and resource alarms.
- [ ] Avoided logging raw sensitive payloads or turning the parking queue into an uncontrolled data dump.

## 16. Summary and References

**Key points to remember:**

- **An alternate exchange is a fallback path at the exchange layer** when a message cannot be routed to any queue through the primary exchange.
- **Successful AE routing counts as routed**, even when the publisher sets `mandatory=true`; thus the publisher does not receive `basic.return` when the message is held in a parking queue.
- **Publisher confirms, mandatory returns, AEs, and DLXs answer different questions**. Combining them properly surfaces topology errors and preserves data for follow-up handling.
- **Policies are RabbitMQ's recommended way to manage AEs**. The client `alternate-exchange` argument overrides policy selection.
- **A parking queue must be operated like a real data source**: with security, resource limits, monitoring, triage, and safe replay.

Official documentation should be verified against your broker/framework version:

1. [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae): AE mechanism, policies, client arguments, chaining, and mandatory.
2. [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchanges, bindings, default exchange, and optional arguments.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): unroutable messages, publisher returns, confirms, and flow control.
4. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirms/ACKs and `basic.return` ordering before confirm on no-route.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): differences from AE and dead-lettering causes.
6. [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): defining, prioritizing, and managing broker policies.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): AMQP 0-9-1 programming, publisher confirms, and returns.
8. [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `ExchangeBuilder.alternate(...)` and topology declaration.
9. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms and returns callbacks.

Understanding alternate exchanges helps detect **unroutable** messages right at the routing layer, while upcoming lessons on publisher confirms, consumer acknowledgements, retries, dead-lettering, and quorum queues add reliability across the entire message lifecycle.