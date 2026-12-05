# Unroutable Messages Can Still Receive a Confirm ACK

When building asynchronous systems with **RabbitMQ and Spring AMQP**, a very dangerous mistake is seeing a **publisher confirm ACK** and concluding: "The message landed in the right queue and will be processed by a consumer." That conclusion is **wrong**. If you publish to an **existing exchange** with **no binding matching the routing key**, RabbitMQ can still send a **publisher confirm ACK** for a message that **zero queues received**.

The reason is that publisher confirms and message routing answer two different questions:

- **Confirm ACK/NACK:** Did RabbitMQ succeed or fail in handling the broker's responsibility for this publish?
- **Return (`basic.return`):** Was the message **unroutable to any queue** and returned to the publisher under the **mandatory** mechanism?

This lesson belongs to the **Confirms and Returns** chapter. We will reproduce the "ACK yet empty queue" scenario, enable **publisher returns** in Spring AMQP, coordinate **RabbitTemplate**, **CorrelationData**, **ReturnsCallback**, and **ConfirmCallback**, and design proper handling for reliable messaging.

## 1. Understanding the Paradox: ACK Does Not Mean "Delivered to Consumer"

Suppose the broker has a **direct exchange** named **demo.orders.events** and a queue:

~~~text
Exchange: demo.orders.events (direct)
  |
  +-- binding key = order.created
        |
        v
      Queue: demo.billing.orders
~~~

The publisher sends a message to the exchange with routing key **order.cancelled**, while the exchange has **no binding** for that key.

~~~mermaid
flowchart LR
    P["RabbitTemplate<br/>routingKey=order.cancelled"] --> E{"Direct exchange<br/>demo.orders.events"}
    E -->|"No matching binding"| N["No queue receives it"]
    E -.->|"Publisher confirm ACK"| P
~~~

**What happens?**

1. RabbitMQ receives and processes the publish command to a valid exchange.
2. The exchange inspects the routing key and finds no matching queue.
3. With no fallback routing mechanism, the message is not placed into any queue.
4. The publisher can still receive a **confirm ACK** because the broker completed processing the publish under the existing topology.

A publisher confirm is not a **consumer** confirmation. Nor does it verify that the exchange has the bindings your business logic intended.

### Three Layers to Separate

| Layer | Question | Observation mechanism |
| --- | --- | --- |
| **Publisher → broker** | Did the broker handle the publish successfully? | Publisher confirm ACK/NACK |
| **Exchange → queue** | Did the message reach a destination queue? | Bindings, routing key, **mandatory + return**, topology, and metrics |
| **Queue → consumer** | Did the consumer receive and finish processing? | Consumer ACK/NACK, business status, tracing |

Even when a message enters a queue, a publisher confirm ACK still **does not prove** the consumer updated a database or completed business work. Confirms, returns, and consumer acknowledgements are **three independent mechanisms**.

## 2. What Does RabbitMQ Confirm with a Publisher Confirm?

In AMQP 0-9-1, once a channel enables **publisher confirm mode** via **confirm.select**, the broker sends **basic.ack** or **basic.nack** for publishes on that channel.

- **basic.ack** on the publisher side: the broker processed the publish successfully per broker semantics, including any destination queues it routed to (if any).
- **basic.nack** on the publisher side: the broker encountered an error handling the publish in a NACK-supported failure condition; the publisher should record and decide whether to resend.
- Results arrive **asynchronously**. Do not rely on confirm callback order matching the order of publish calls.

For **routable** messages, the broker confirms according to the acceptance criteria of the receiving queues. For persistent messages to durable queues, confirmation ties into the queue's durability guarantees; for quorum queues, confirmation depends on quorum replica state.

For **unroutable** messages, the exchange can immediately determine that zero queues will receive the message. The broker still sends an **ACK** once that decision completes. That is not evidence that a message was stored in a queue.

### You Still Must Use Publisher Confirms

Do not abandon publisher confirms because of the limitation above. If a publisher writes bytes to the socket and then loses its connection, the application **cannot know** whether the broker received the message. Publisher confirms distinguish broker-confirmed publishes from failed or uncertain ones.

The key point: **confirm ACK alone does not detect wrong routing keys or missing bindings**.

## 3. What Do `mandatory` and `basic.return` Solve?

In AMQP 0-9-1, a publisher can set **mandatory=true**. When a message **cannot be routed to a queue**, RabbitMQ sends **basic.return** to the publisher with the message and reason details such as **NO_ROUTE**.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant E as RabbitMQ exchange
    participant Q as Queue
    P->>E: basic.publish (mandatory=true, wrong routingKey)
    E-->>E: No matching binding found
    E-->>P: basic.return (NO_ROUTE + message)
    E-->>P: publisher basic.ack
    Note over P,Q: No message in the queue
~~~

**A single publish can produce both RETURN and confirm ACK.** They do not contradict each other:

- **RETURN:** the message entered no queue under `mandatory` rules.
- **ACK:** the broker finished processing the publish, even though the outcome was zero receiving queues.

When enabling publisher returns, the application must **actually receive and handle** return notifications. Enabling returns on `ConnectionFactory` alone does not fix routing mistakes.

### When `mandatory=false`

**mandatory=false** is the default unless configured otherwise. When no binding matches and no alternate exchange handles it, RabbitMQ **drops the message** while potentially still sending a **publisher confirm ACK**. The publisher **receives no `basic.return`**.

Therefore, for systems that must detect messages failing to reach a queue, combine:

1. Enable publisher confirms.
2. Enable publisher returns on the connection factory.
3. Set **mandatory=true** on `RabbitTemplate` or use an appropriate mandatory expression.
4. Handle **both returns and confirms** according to their true semantics.

## 4. Matrix of ACK, RETURN, and Routing Outcomes

Suppose a publisher sends to an **existing direct exchange**, with publish permissions, no alternate exchange, and a healthy broker:

| Binding matches? | mandatory | basic.return? | Publisher confirm | Meaning |
| --- | --- | --- | --- | --- |
| **Yes** | false | No | **ACK** once the queue accepts the message | Message routed to queue |
| **Yes** | true | No | **ACK** per queue rules | Message has a receiving queue |
| **No** | false | **No** | **ACK** | Message silently dropped |
| **No** | true | **Yes**, usually **NO_ROUTE** | **ACK** | Message returned before broker ACK |

**Exceptions to remember:**

- **Non-existent exchange:** the broker raises a channel exception and closes the channel—this is **not** a valid-exchange-with-no-binding case. The publisher may see an exception or failed confirm; do not expect one fixed callback pattern in every case.
- **Alternate exchange:** unmatched messages may be routed to a fallback queue. In that case, no return is guaranteed; ACK does not prove the message entered the primary destination queue.
- **Queue with no consumers:** if a queue has a matching binding and accepts the message, it is **not unroutable**. Mandatory does not trigger returns just because consumer count is 0.
- **Broker or permission errors:** outcomes can be exceptions, NACKs, timeouts, or uncertain states; do not lump them together with unroutable ACKs.

**Remember:** Confirm ACK describes broker publish handling; return describes unroutable messages under mandatory; consumer ACK describes delivery handling on the consumer side.

## 5. Ordering When Both Return and Confirm Occur

Per the RabbitMQ protocol, for an unroutable message with **mandatory=true**, the broker sends **basic.return before basic.ack** (or `basic.nack` in corresponding situations). This lets the application combine both signals.

In Spring AMQP with correlated publisher confirms/returns:

- **ReturnsCallback** receives a **ReturnedMessage** containing the returned message, reply code, reply text, exchange, and routing key.
- **ConfirmCallback** receives **CorrelationData**, the ACK/NACK boolean, and the cause if present.
- **CorrelationData.getFuture()** lets you handle confirm results asynchronously.
- When both confirms and returns are enabled, Spring AMQP attaches return data to `CorrelationData` before completing the confirm future. Callback documentation notes wait bounds to prevent a hanging returns callback from blocking indefinitely.

**Checking only the ACK boolean is wrong.** Classify a send as "confirmed with no return observed" only when:

~~~java
confirm.isAck() && correlationData.getReturn() == null
~~~

This is a **publish/mandatory-return check**, not proof of consumer completion or delivery to the right queue if an alternate exchange or misconfigured binding exists.

### Distinguishing Three Identifiers

| Identifier | Scope | Changes on publish retry? |
| --- | --- | --- |
| **eventId** or business messageId | One logical event, used for idempotency | **No** for the same event |
| **CorrelationData.id** | One publish call correlated with confirm/return | **Can generate a new one per attempt** |
| Consumer **AMQP deliveryTag** | One delivery on a channel | May change on redelivery |

When resending the same event after a timeout, keep `eventId` stable and use a new `CorrelationData` ID to distinguish attempts in logs.

## 6. Spring Boot Configuration for Confirms and Returns

Use **spring-boot-starter-amqp** with a RabbitMQ broker and lab credentials.

Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
~~~

Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Example **application.yml** on Spring Boot 3.x:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

| Property | Effect |
| --- | --- |
| **publisher-confirm-type: correlated** | Enables correlated confirms, supporting `CorrelationData`/futures/callbacks |
| **publisher-returns: true** | Allows the framework to receive returned messages |
| **template.mandatory: true** | Instructs the broker to return unroutable messages |

User/password values above are for lab use only; production should use a secrets manager or environment variables and least-privilege permissions.

**Do not confuse confirm-type `simple` with `correlated`:** use **correlated** to match results per message/attempt. If you construct `CachingConnectionFactory` or `RabbitTemplate` manually, make sure the corresponding properties are applied to the **actual beans in use**.

## 7. Creating a Topology to Reproduce Routing Errors

Create direct exchange **demo.orders.events**, queue **demo.billing.orders**, and a binding matching only routing key **order.created**:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ConfirmReturnTopology {
    public static final String EXCHANGE = "demo.orders.events";
    public static final String QUEUE = "demo.billing.orders";
    public static final String ROUTABLE_KEY = "order.created";
    public static final String UNROUTABLE_KEY = "order.cancelled";

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding billingBinding(Queue billingQueue, DirectExchange orderExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(orderExchange)
                .with(ROUTABLE_KEY);
    }
}
~~~

This example **intentionally omits a binding** for **order.cancelled**. When `RabbitAdmin` is active and connected, the beans are auto-declared. Verify the topology in RabbitMQ Management before testing, especially if the broker retains resources from earlier labs.

~~~text
demo.orders.events [direct]
  |
  +-- routing key "order.created"
          |
          v
       demo.billing.orders

routing key "order.cancelled"
  |
  +-- no binding -> unroutable
~~~

If the broker already has another binding for **order.cancelled**, the test will no longer be unroutable; use a fresh unbound routing key or a clean topology with unique names.

## 8. Using CorrelationData to Combine ACK and RETURN

This **per-publish** example shows how a service or outbox dispatcher classifies outcomes. We will:

1. Set a stable **messageId** in `MessageProperties`.
2. Create a distinct **CorrelationData** for the publish attempt.
3. Register asynchronous handling on **CompletableFuture**.
4. Check **return alongside confirm** before recording status.

~~~java
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmReturnPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(ConfirmReturnPublisher.class);

    private final RabbitTemplate rabbitTemplate;

    public ConfirmReturnPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String routingKey, String payload) {
        // Attempt ID to correlate confirm and return:
        CorrelationData correlation =
                new CorrelationData(UUID.randomUUID().toString());

        // Attach handler before sending to avoid missing fast confirms.
        correlation.getFuture().whenComplete((confirm, failure) -> {
            if (failure != null) {
                log.error("PUBLISH_UNKNOWN eventId={} attemptId={}",
                        eventId, correlation.getId(), failure);
                return;
            }

            if (!confirm.isAck()) {
                log.error("PUBLISH_NACK eventId={} attemptId={} reason={}",
                        eventId, correlation.getId(), confirm.getReason());
                return;
            }

            // An ACK can still accompany a returned message!
            var returned = correlation.getReturn();
            if (returned != null) {
                log.warn(
                        "PUBLISH_UNROUTABLE eventId={} attemptId={} " +
                        "reply={} exchange={} routingKey={}",
                        eventId,
                        correlation.getId(),
                        returned.getReplyText(),
                        returned.getExchange(),
                        returned.getRoutingKey()
                );
                return;
            }

            log.info("PUBLISH_CONFIRMED_NO_RETURN eventId={} attemptId={}",
                    eventId, correlation.getId());
        });

        rabbitTemplate.convertAndSend(
                ConfirmReturnTopology.EXCHANGE,
                routingKey,
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setType("order.event");
                    return message;
                },
                correlation
        );
    }
}
~~~

**Example explanation:**

- **getFuture()** works when the connection factory enables **CORRELATED confirms**.
- **correlation.getReturn()** holds the returned message when the broker sends `basic.return` and Spring AMQP pairs it with the attempt.
- The **PUBLISH_UNROUTABLE** branch sits **inside** the ACK path: this is specifically the case where a message is returned yet still ACKed.
- The **PUBLISH_CONFIRMED_NO_RETURN** branch only proves no return was observed under the current setup, **not that a consumer processed it**.
- **convertAndSend** can throw exceptions **synchronously** (such as connection failures). Production callers must handle those errors instead of relying solely on the future. To prevent event loss across crashes, use an outbox or durable publish ledger.

### Testing Two Routing Keys

Suppose the business layer generated two distinct `eventId` values and calls:

~~~java
publisher.publish(
        "f22ca2d5-91da-4c69-a1c4-26aeb10a2320",
        ConfirmReturnTopology.ROUTABLE_KEY,
        "order.created:O-1001"
);

publisher.publish(
        "51a03e8e-75a0-4b30-a4c5-f43a2995b348",
        ConfirmReturnTopology.UNROUTABLE_KEY,
        "order.cancelled:O-1001"
);
~~~

Under normal conditions, logs may look like:

~~~text
PUBLISH_CONFIRMED_NO_RETURN eventId=f22ca2d5-... attemptId=...
PUBLISH_UNROUTABLE eventId=51a03e8e-... attemptId=... reply=NO_ROUTE exchange=demo.orders.events routingKey=order.cancelled
~~~

The first message has a valid binding so the queue receives it; the second **can both be RETURNED and receive a confirm ACK**. The order of the two log lines is not guaranteed because confirms are asynchronous.

**Version note:** in modern Spring AMQP releases per the reference docs, **CorrelationData.getReturn()** provides the returned message; older Spring AMQP examples may use different callback names or APIs.

## 9. Direct ReturnsCallback and ConfirmCallback

In addition to `CorrelationData` futures, you can register callbacks on `RabbitTemplate`. Place the code below **inside an existing `RabbitTemplate` configuration**:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

rabbitTemplate.setReturnsCallback(returned -> {
    System.err.printf(
            "RETURN reply=%s exchange=%s routingKey=%s%n",
            returned.getReplyText(),
            returned.getExchange(),
            returned.getRoutingKey()
    );
});

rabbitTemplate.setConfirmCallback((correlationData, ack, cause) -> {
    String attemptId = correlationData == null
            ? "unknown"
            : correlationData.getId();

    if (!ack) {
        System.err.printf(
                "NACK attemptId=%s cause=%s%n",
                attemptId, cause
        );
    } else {
        System.out.printf("ACK attemptId=%s%n", attemptId);
    }
});
~~~

- **ReturnsCallback** reports unroutable messages when mandatory/returns conditions are met.
- **ConfirmCallback** reports ACK/NACK; simply printing "ACK" is insufficient to claim queue delivery.
- Each `RabbitTemplate` supports **one** confirm callback and **one** returns callback at a time; another configuration calling the setter will overwrite the previous callback.
- When using callbacks alongside `CorrelationData` futures, avoid **applying business state transitions twice** from two notification paths. Pick a single aggregation path as the source of truth.

In Spring Boot 3.x, you can preserve the auto-configured template using **RabbitTemplateCustomizer**:

~~~java
import org.springframework.boot.autoconfigure.amqp.RabbitTemplateCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ConfirmReturnCallbackConfig {

    @Bean
    RabbitTemplateCustomizer confirmReturnCallbacks() {
        return template -> {
            template.setReturnsCallback(returned ->
                    System.err.println("RETURN " + returned.getReplyText()));

            template.setConfirmCallback((correlation, ack, cause) ->
                    System.out.println("CONFIRM ack=" + ack));
        };
    }
}
~~~

These callback examples are for **supplemental observation**, not a replacement for the detailed outcome classification in section 8. In real applications, use a structured logger, correlation IDs, and metrics; verify the customizer package location for your Spring Boot version.

## 10. Why Does Disabling `mandatory` Make ACKs Misleading?

Consider publishes to the **same exchange with a non-matching routing key**:

| Setting | What the publisher usually observes | Risk |
| --- | --- | --- |
| **confirm=correlated**, **returns=true**, **mandatory=false** | ACK, **no RETURN** | Message is dropped, yet code easily marks it "successful" |
| **confirm=correlated**, **returns=true**, **mandatory=true** | **RETURN (NO_ROUTE)** then ACK | Clear evidence of routing failure |
| **confirm=none**, **returns=true**, **mandatory=true** | May see RETURN, but no correlated confirm ACK/NACK | Insufficient signal regarding broker acceptance |
| **confirm=correlated**, **returns=false**, **mandatory=true** | Receives ACK, but no return data via Spring | Application may miss unroutables |

**No single flag solves everything.** Combine **correlated confirms + publisher returns + mandatory**, then read both confirm and returned-message results.

`mandatory` **does not make RabbitMQ create missing queues**. If an exchange lacks a binding, `mandatory` only alerts the publisher; you must fix the topology or send the right routing key.

## 11. Non-Existent Exchange Is a Different Case

An existing exchange without a matching binding is a condition RabbitMQ **can handle normally** and ACK. If a publisher sends to a **non-existent exchange**, the broker raises a **channel exception** and closes the channel.

| Case | Issue type | Handling |
| --- | --- | --- |
| Exchange exists, routing key mismatches | **Unroutable** | Mandatory + return, check bindings and keys |
| Exchange does not exist | **Channel exception** | Declare exchange via `RabbitAdmin`/infra, check vhost and permissions |
| Queue has binding, no consumers yet | **Not unroutable** | Monitor queue `Ready`, consumer count, and backlog |
| Exchange has an alternate exchange receiving the message | Message may route to fallback queue | Inspect topology; ACK does not prove primary destination queue |

Do not treat missing-exchange failures as **`basic.return(NO_ROUTE)`**. Returns only apply to routing inside a valid exchange.

## 12. Alternate Exchanges Mean "ACK + No RETURN" Is Still Not Enough

RabbitMQ supports an **alternate exchange (AE)**: if the primary exchange cannot route a message to any queue, it forwards the message to a fallback exchange.

~~~mermaid
flowchart TD
    P["Publisher"] --> E{"Orders exchange"}
    E -->|"Matching binding"| Q[("Billing queue")]
    E -->|"No match, alternate exchange set"| AE{"Alternate exchange"}
    AE --> FQ[("Fallback queue")]
    E -.->|"Publisher confirm ACK when broker succeeds"| P
~~~

With this configuration, the publisher can observe **ACK and no RETURN**, yet the message actually landed in the **fallback queue** instead of Billing. Therefore:

- Mandatory + return catches messages that enter zero queues under normal routing, yet **does not prove delivery to the intended business queue**.
- Confirm ACK does not carry the list of final destination queues.
- If a contract requires a specific queue, verify exchanges/bindings, test routing, monitor fallback queues, and handle messages diverted off the primary path.

Never mark Billing work complete just because the broker confirmed a publish into an alternate exchange.

## 13. Classifying Publish Outcomes for Accurate Decisions

~~~mermaid
flowchart TD
    S["Send message<br/>mandatory=true"] --> C{"Confirm within deadline?"}
    C -->|"No / connection error"| U["UNKNOWN<br/>Reconcile or safely retry"]
    C -->|"NACK received"| N["NACK<br/>Log error, bounded retry"]
    C -->|"ACK received"| R{"Returned message present?"}
    R -->|"Yes"| F["UNROUTABLE<br/>Fix topology/routing key"]
    R -->|"No"| OK["CONFIRMED_NO_RETURN<br/>Not yet consumer success"]
~~~

| Outcome | Can mark business work complete? | Recommended action |
| --- | --- | --- |
| **ACK + RETURN** | **No** | Record routing failure, alert, fix binding/routing key or inspect fallback |
| **ACK + no RETURN** | **Not yet** | May mark broker-accepted per publish contract; continue tracking consumer |
| **NACK** | No | Record reason, apply bounded retry or route to manual handling |
| **Timeout / no outcome** | **Unknown** | Keep `eventId`, reconcile, and safely retry |
| **Exception on send** | Not by default | Classify network, auth, or topology error; preserve original event |

### Retrying Safely When Outcome Is Unknown

A publish may **have entered the queue** before the publisher lost its connection awaiting the confirm. Resending can put **two copies** of the same event into the queue.

To protect business state:

1. Generate **`eventId`** before publishing and **keep it unchanged** across retries.
2. Persist the event/envelope in a **transactional outbox** if events must survive service crashes.
3. Use a **distinct `CorrelationData.id` per publish attempt** to correlate individual results.
4. Have consumers persist **(consumerName, eventId)** or an equivalent idempotency key **in the same transaction as side effects** wherever possible.
5. Never blindly retry **`NO_ROUTE`** infinitely while topology remains broken; alert and mark "routing failure".

**A timeout does not mean the broker never received the message.** Retrying can produce duplicates. Confirms reduce uncertainty; **idempotency** makes the app safe against remaining duplicates.

### Separating Component Responsibilities

| Component | Primary responsibility |
| --- | --- |
| **RabbitTemplate** | Publish to the right exchange, routing key, `MessageProperties`, and `CorrelationData` |
| **Exchange + bindings** | Decide which queues receive the message |
| **Publisher confirms** | Confirm how the broker handled the publish |
| **Publisher returns** | Report unroutable messages under mandatory and matching rules |
| **Consumer ACK/NACK** | Acknowledge or reject processing of a delivery |
| **Retry + dead-letter** | Govern the lifecycle of failed messages |
| **Transactional outbox + idempotency** | Minimize lost events and duplicate side effects across resends/redeliveries |
| **Observability** | Surface publish NACKs, returns, backlogs, DLQs, and business errors |

## 14. Publisher ACK Differs from Consumer ACK and Dead-Lettering

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant X as Exchange
    participant Q as Queue
    participant C as Consumer
    P->>X: Publish (valid routing key)
    X->>Q: Route message
    X-->>P: Publisher confirm ACK
    Q->>C: Deliver message
    C-->>Q: Consumer basic.ack when done
~~~

Publisher confirms and consumer ACKs occur in **two different roles**, usually on separate channels. A publisher does not automatically receive consumer ACKs just by enabling **publisher-confirm-type: correlated**.

Once a message enters a queue, it can still:

- Fail consumer processing and be **NACKed/requeued**, causing redelivery.
- Be **dead-lettered** due to reject/nack without requeue, TTL expiration, or queue policies.
- Sit in **Ready** state for a long time when consumer count is 0.
- Be consumer-ACKed before external side effects finish if app code acknowledges too early.

For critical workflows, trace **`eventId`** from publisher through broker and consumer to the actual processing outcome. Never rely solely on an ACK from a single layer.

## 15. Hands-On: Reproducing ACK Without Routing

Prepare RabbitMQ with the Management plugin and a Spring Boot app following sections 6–8.

### Step 1. Verify Topology

In RabbitMQ Management, verify:

- Exchange **demo.orders.events** exists, type **direct**.
- Queue **demo.billing.orders** exists.
- A binding from the exchange to the queue has routing key **order.created**.
- No binding exists for **order.cancelled** and no alternate exchange is configured for this lab.

If the broker was reused from prior labs, stray bindings may exist; inspect or use fresh exchange/queue names for reproducibility.

### Step 2. Publish with Valid Routing Key

Send **order.created** and observe the log:

~~~text
PUBLISH_CONFIRMED_NO_RETURN eventId=... attemptId=...
~~~

With no consumer running, queue **Ready** increases. If a listener is running, the message may be received and ACKed so fast that `Ready` returns to 0. **`Ready=0` does not prove a publish failed**.

### Step 3. Publish with Unbound Routing Key

Send **order.cancelled**. With mandatory and publisher returns enabled, logs typically show:

~~~text
PUBLISH_UNROUTABLE eventId=... attemptId=... reply=NO_ROUTE exchange=demo.orders.events routingKey=order.cancelled
~~~

This demonstrates **a return alongside a potential publisher confirm ACK**. No message enters the Billing queue because no binding matched.

### Step 4. Temporarily Disable `mandatory`, Lab-Only

Change the property:

~~~yaml
spring:
  rabbitmq:
    template:
      mandatory: false
~~~

Resend **order.cancelled** with everything else unchanged. Without an alternate exchange, the message still enters no queue, yet the app may only log:

~~~text
PUBLISH_CONFIRMED_NO_RETURN eventId=... attemptId=...
~~~

This is the dangerous illusion: the publisher sees **ACK + no RETURN** and can mistakenly believe queue delivery succeeded.

### Step 5. Restore Configuration

Set **template.mandatory=true** and re-enable both confirms and returns once the test concludes.

### Step 6. Compare Against a Missing Exchange

In a lab-only test, publish to a non-existent exchange. Check the channel exception and error logs; this scenario **differs** from publishing to a valid exchange with no matching binding.

### Observing via RabbitMQ Management and CLI

In Docker Compose with a service named **rabbitmq**, inspect topology via:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges -p / name type
docker compose exec rabbitmq rabbitmqctl list_bindings -p /
docker compose exec rabbitmq rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

Combine **the application's return callback** with broker publish/confirm/unroutable metrics, queue `Ready`/`Unacked`, and consumer count. The Management UI's manual publish tool may present results differently from how `RabbitTemplate` correlates confirms/returns; to verify Java logic, run your producer with **CorrelationData**.

## 16. Common Errors and Misconceptions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Confirm ACK yet queue has no message | Bad routing key, `mandatory=false`, or consumer already took it | Inspect bindings, returns, consumers, `Ready`/`Unacked` |
| Publisher returns enabled, no return observed | **`mandatory=false`** or message actually routed | Enable mandatory; test with a truly unmatched routing key |
| Mandatory enabled, callback never fires | **`publisher-returns`** disabled or callback unregistered/overwritten | Verify the active template and connection factory |
| RETURN received alongside confirm ACK | Expected behavior for unroutable mandatory publish | Classify **UNROUTABLE**; do not treat ACK as success |
| Published to missing exchange expecting `NO_ROUTE` | Missing exchange raises a channel exception | Declare the exchange; separate topology errors from routing errors |
| ACKed yet consumer doesn't process | Queue backlog, zero consumers, or consumer errors | Check listener, ACKs, retries, and DLQ |
| ACK + no RETURN, message landed in wrong queue | Alternate exchange or unintended binding | Inspect topology and fallback queues |
| Slow or timed-out confirms | Broker load, disk persistence I/O, or connection issues | Measure latency, tune timeouts, retry keeping `eventId` |
| Retrying publish creates duplicate data | Broker accepted first attempt but confirm was lost | Outbox + idempotent consumer |
| Cannot correlate confirm with event | Missing `CorrelationData`/`attemptId` or sparse logs | Use unique attempt IDs and stable `eventId` |
| Callback too slow | Heavy logic running on callback path | Keep callbacks lightweight; offload heavy work to workers |
| Expecting transactions and confirms on one channel | AMQP confirm mode and transaction mode are mutually exclusive per channel | Pick one appropriate model and keep mechanisms separate |

## 17. Self-Check Questions

**Question 1.** A publisher sends to an existing direct exchange with an unmatched routing key, `mandatory=false`, and no alternate exchange. Can it receive a confirm ACK?

**Question 2.** Same scenario, but `mandatory=true` and returns are enabled. Can the publisher receive both a RETURN and a confirm ACK? Which arrives first at the protocol level?

**Question 3.** A queue has a valid binding, but zero consumers. Is the message returned simply because no consumer is connected?

**Question 4.** In Spring Boot, which three properties should be enabled to observe per-publish confirms and returns?

**Question 5.** Why does **ACK + no RETURN** still not prove business processing succeeded?

**Question 6.** A publisher retries the same event after a timeout using a new `CorrelationData.id`. Which identifier must stay constant and what must the consumer do?

**Suggested Answers:**

1. **Yes.** The broker can ACK after determining the message routes to no queue; the message is dropped when `mandatory=false` and there is no AE.
2. **Yes.** The broker sends **`basic.return` before `basic.ack`** for unroutable mandatory publishes.
3. **No.** The queue holds the message even with no consumers attached.
4. **`publisher-confirm-type: correlated`**, **`publisher-returns: true`**, **`template.mandatory: true`**; and application code must read `CorrelationData`/callbacks.
5. A publisher confirm is not a consumer ACK; an alternate exchange or unintended binding could also divert the message to an unexpected queue.
6. Keep the logical **`eventId`/`messageId`** immutable; use a new `CorrelationData.id` per attempt and enforce idempotency on the consumer.

## 18. Pre-Deployment Checklist

Verify that:

1. Exchanges, queues, and bindings match the routing contract?
2. **`publisher-confirm-type: correlated`** is set to handle per-message/attempt outcomes?
3. **`publisher-returns: true`** and **`template.mandatory: true`** are enabled?
4. Application logic distinguishes **ACK + RETURN**, **ACK + no RETURN**, **NACK**, **timeout**, and **exceptions**?
5. `CorrelationData.id` distinguishes attempts while `eventId` stays unchanged across retries?
6. Any alternate exchanges or fallback queues are monitored separately?
7. A transactional outbox and idempotent consumers guard critical flows?
8. Metrics track publisher confirms, returns, unroutable rates, queue `Ready`/`Unacked`, consumer errors, and DLQs?
9. **`NO_ROUTE`** triggers topology alerts instead of infinite blind retries?
10. You tested wrong routing keys, missing exchanges, and queues with zero consumers?

**Conclusion:** **An unroutable message can still receive a publisher confirm ACK** because ACK only confirms the broker handled the publish, not that a destination queue received it or a consumer finished processing. To prevent silent message loss, use **mandatory + publisher returns** alongside **publisher confirms**, and evaluate both signals together. With **Spring AMQP**, combine **`RabbitTemplate`, `CorrelationData`, callbacks/futures, exchanges/queues/bindings, bounded retries, idempotency, and observability** to build a reliable asynchronous pipeline.

### Further Reading

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ – Publishers and Unroutable Message Handling](https://www.rabbitmq.com/docs/publishers)
- [Spring AMQP – Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring Boot – AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
