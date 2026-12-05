# Ordering of Return and Confirm Handling for the Same Message

Suppose an order service emits an event via `RabbitTemplate`. RabbitMQ sends a **publisher confirm ACK**, yet the queue the service expected never receives the message. Does an ACK prove successful routing? **No.** When a producer publishes with the `mandatory` flag, a message that **is not routed by the exchange to any queue** can be **returned (publisher return)** by RabbitMQ and still **ACKed at the publisher confirm level** by the broker. These two signals answer two different questions.

This lesson belongs to the **Confirms and Returns** chapter of the **SPRING_AMQP** module. The focus is on **the ordering of return and confirm handling for the exact same publication**, how Spring AMQP populates return information into `CorrelationData`, and how the producer makes the right decision when publishing via exchanges, queues, and bindings. Examples include `RabbitTemplate`, `@RabbitListener`, RabbitMQ Management, along with guidance on retries, dead-lettering, transactions, and observability for building reliable asynchronous processing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **publisher return**, **publisher confirm ACK/NACK**, and **consumer acknowledgment**.
2. Explain why an **unroutable** message can produce a **return followed by a confirm ACK**.
3. Interpret signal ordering for **a single publication**, without generalizing it into a global ordering across concurrent messages.
4. Configure `publisher-confirm-type: correlated`, `publisher-returns: true`, and `mandatory: true` in Spring Boot.
5. Use `CorrelationData.getReturned()` together with `CorrelationData.getFuture()` to reach the right conclusion for each `eventId`.
6. Practice both valid and invalid routing key scenarios, analyze logs, and handle the `UNKNOWN` state when confirms are missing.
7. Design retry decisions, dead-letter/idempotency, and outbox states based on the appropriate signals.

## 2. Two Independent Feedback Streams on the Producer Side

### 2.1. Publisher Return: The Message Reached No Queue

When a producer sends `basic.publish` with **`mandatory=true`**, if RabbitMQ cannot route the publication to **any destination queue** under active bindings/exchange rules, the broker can return the message via **`basic.return`**. The return provides the reason, exchange, routing key, and returned message.

Example with a direct exchange:

~~~text
Exchange: orders.events
Binding:  orders.events --[routing key = order.created]--> orders.created

Publish key = "order.created" : matching queue exists → no return
Publish key = "order.unknown" : no matching queue → basic.return if mandatory=true
~~~

When there is no **alternate exchange** or effective fallback routing mechanism, a return tells the producer the message had no receiving queue. If only the **expected queue** is missing while **another queue** matches, the message may **not be returned**: returns detect *unroutable to any queue*, rather than confirming "landed in the intended business queue".

Without `mandatory` enabled, an unroutable message is normally dropped by the broker **without a publisher return**. In that case, a publisher confirm ACK (if present) is even less sufficient to tell whether a destination queue existed.

### 2.2. Publisher Confirm: The Broker Confirms the Publication

When publisher confirms are enabled on a channel, RabbitMQ sends **`basic.ack`** or **`basic.nack`** for producer publications. Confirms operate at the **broker–producer** level: the broker ACKs/NACKs accepting and processing the publication under confirm semantics; this is **not** the ACK sent by a `@RabbitListener` after business processing.

| Signal | Originating side | Question answered |
|---|---|---|
| **Publisher return (`basic.return`)** | RabbitMQ → producer when publication is unroutable and `mandatory` applies | Was the message **unroutable to any queue**? |
| **Publisher confirm ACK (`basic.ack`)** | RabbitMQ → producer on the confirm channel | Did the broker confirm the publication? |
| **Publisher confirm NACK (`basic.nack`)** | RabbitMQ → producer on the confirm channel | Did the broker decline to confirm the publication? |
| **Consumer ACK (`basic.ack`)** | Consumer → RabbitMQ on the **consumer channel** | Was that specific delivery acknowledged by the consumer? |
| **Business outcome** | Application / DB | Did the order, transaction, or task complete per contract? |

**Common source of confusion:** both publisher confirm and consumer acknowledgment use the protocol name `basic.ack`, yet they occur on **different channels, contexts, and communication directions**.

### 2.3. Returns and Confirms Do Not Replace Each Other

If a message is unroutable yet the broker processed the publication under its rules, the publisher may see:

~~~text
RETURN:  replyCode=312, replyText=NO_ROUTE, routingKey=order.unknown
CONFIRM: ACK
~~~

This is **not a contradiction**. Return states **no queue received it**. Confirm ACK states **the broker confirmed the publication**. Consequently, if business logic requires the message to enter a queue, an **`ACK + returned` outcome must be treated as a routing failure**.

## 3. Actual Ordering for the Same Publication

### 3.1. In RabbitMQ: `basic.return` Precedes Publisher Confirm

For an unroutable message published with `mandatory=true` on a channel with publisher confirms enabled, RabbitMQ sends **`basic.return` before sending `basic.ack` for the corresponding publication**.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer / RabbitTemplate
    participant X as RabbitMQ exchange
    participant Q as Expected Queue
    P->>X: basic.publish(mandatory=true, key=order.unknown)
    X--xQ: No matching binding
    X-->>P: basic.return(312 NO_ROUTE, message)
    X-->>P: basic.ack (publisher confirm)
    Note over P,X: Publication ACKed even though message reached no queue
~~~

At the protocol level, `basic.return` carries the **message content** and routing metadata. The publisher confirm references the publication by **sequence number/delivery tag scoped to the publisher channel**, not by an application-generated business ID. Spring AMQP correlates the confirm with the send's `CorrelationData`.

**Do not infer from the diagram that "the broker always ACKs every message".** A publication can receive a NACK during broker errors; channel errors or connection drops can prevent the application from seeing the final response.

### 3.2. In Spring AMQP: Return Is Attached to `CorrelationData` Before Confirm Future Completion

In Spring AMQP's **correlated publisher confirms** flow, a `CorrelationData` can hold:

- `id`: application-assigned correlation ID for **a single publish**.
- `getReturned()`: returned message info, if a return was paired with the publication.
- `getFuture()`: future that completes when the publisher confirm outcome arrives for that publication.

When Spring AMQP handles returns and correlated confirms properly, **returned message info is attached to `CorrelationData` before the confirm future completes**. Therefore, a `whenComplete` callback on `getFuture()` can inspect **both** `confirm.isAck()` **and** `correlation.getReturned()` to classify the exact publication's outcome.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Application Code
    participant T as RabbitTemplate / ConnectionFactory
    participant B as RabbitMQ
    A->>T: convertAndSend(..., CorrelationData E-42)
    T->>B: basic.publish(mandatory=true)
    B-->>T: basic.return(NO_ROUTE)
    T->>T: Attach ReturnedMessage to CorrelationData E-42
    T-->>A: ReturnsCallback (if registered)
    B-->>T: basic.ack publisher confirm
    T-->>A: Complete CorrelationData.getFuture()
    A->>A: ACK + returned != null => UNROUTABLE
~~~

In practice, return and confirm callbacks can be dispatched asynchronously; **do not write code that depends on the log-line order across multiple threads**. The safe rule here is to **make decisions in the confirm future using the `CorrelationData` instance's own data**, rather than matching two arbitrary log lines by timestamp.

If a return callback takes a long time, it can delay processing/completing the corresponding confirm; callbacks should therefore stay lightweight and avoid blocking on slow API/DB calls. Avoid treating observed Management UI or console timings as latency guarantees.

### 3.3. Ordering Across Multiple Messages Is Not Globally Guaranteed

Two publications `E-42` and `E-43` can travel over different channels, or have different routing/states. A log trace might look like:

~~~text
E-42 -> RETURN
E-43 -> CONFIRM ACK
E-42 -> CONFIRM ACK
~~~

This is completely valid: **E-42's return precedes E-42's confirm**. There is no rule that all returns across all messages must occur before all confirms across all messages. When publishing concurrently, always attach a **unique ID** to each `CorrelationData` and log entry; never use a shared `lastReturnedMessage` variable to guess which message was returned.

## 4. Decision Matrix: Combining ACK/NACK with Returns

Suppose the producer publishes to an existing exchange with publisher confirms and returns enabled properly and `mandatory=true`. Outcomes should be classified as:

| Publisher confirm | Return on **same publication** | Practical meaning | Producer action |
|---|---|---|---|
| **ACK** | **None** | Broker confirmed publication; no unroutable detected via return | Record `BROKER_ACCEPTED`, continue tracking business flow |
| **ACK** | **Present** | Broker confirmed publication **but no destination queue existed** | Record `UNROUTABLE`, inspect exchange/binding/routing key |
| **NACK** | None or possible return status to inspect | Broker did not confirm publication success | Record `BROKER_NACK` and retry per policy |
| **Missing / timeout** | No definitive information | Unknown whether broker received publication or confirm was lost | Record `UNKNOWN`, reconcile and retry safely |
| **Synchronous send error / channel exception** | Not a normal return flow | E.g., non-existent exchange or broken connection | Record error separately; check broker/topology before retrying |

**Conditional interpretation of ACK + no return:** this does **not** guarantee a consumer has ACKed, nor does it prove the message entered the *intended* queue if the exchange has multiple bindings or an alternate exchange. It only indicates the publisher received no unroutable notification under current settings while the broker ACKed the publication.

### Reference Scenarios

| Setup / scenario | Publisher return? | Can confirm be ACK? | Notes |
|---|---|---|---|
| Routing key matches at least one queue, `mandatory=true` | No | Yes | Consumer may not be running yet |
| Routes to zero queues, `mandatory=true` | **Yes** | **Yes** | Exact "return before confirm" case |
| Routes to zero queues, `mandatory=false` | Usually no | Yes | Easy to lose messages silently |
| Exchange does not exist | Not a normal `NO_ROUTE` | May have no normal confirm | Broker may close channel with `NOT_FOUND` |
| Message routed via alternate exchange to a queue | May not return | Yes | Must understand alternate exchange topology |
| Consumer receives and fails processing | Not a publisher return | Yes | Handled by consumer retry/NACK/DLX, independent of publish |

**Do not confuse "publisher return" with "returning a message to the queue".** `basic.return` sends the message **back to the producer** when unroutable; a **consumer's** `basic.nack(..., requeue=true)` asks to put the delivery back into the queue. The two mechanisms have different purposes.

## 5. Spring AMQP Lab Configuration

### 5.1. Broker and Dependencies

You can run RabbitMQ Management locally:

~~~bash
docker run -d --name rabbitmq-confirm-return-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

Sample management URL: `http://localhost:15672`. Credentials `lab/lab123456` are **for lab use only**; never hardcode credentials in production source or expose Management ports to the Internet. If a broker is already running on ports 5672/15672, reuse it or change port mappings.

The Java examples below target Spring Boot 3.x / Spring AMQP 3.x on Java 17+:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

### 5.2. Enabling Correlated Confirms, Returns, and Mandatory

In `src/main/resources/application.yml`:

~~~yaml
server:
  port: 8080

spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
~~~

Roles:

| Spring Boot setting | Role |
|---|---|
| `publisher-confirm-type: correlated` | Enables correlated publisher confirms on `CachingConnectionFactory` for `CorrelationData` |
| `publisher-returns: true` | Allows Spring AMQP to receive returned messages from the broker |
| `template.mandatory: true` | Requests the broker to return publications lacking a matching destination queue |
| `listener.simple.acknowledge-mode: auto` | Container ACKs deliveries after listener succeeds; unrelated to producer ACK |

In standard Spring Boot setups, `spring-boot-starter-amqp` auto-creates **`CachingConnectionFactory`** and `RabbitTemplate` unless replaced by custom beans. `ConfirmType.CORRELATED` requires a connection factory and template that actually support correlated confirms; **do not swap in `PooledChannelConnectionFactory` and assume all the properties above behave identically to caching**.

If the app defines a custom `RabbitTemplate`, ensure `setMandatory(true)`, returns callback, confirm settings, and connection factory apply to **the exact bean in use**; YAML changes have no effect on a fully custom template if auto-configuration is bypassed.

### 5.3. Topology: One Valid Routing Key and One Invalid Key

To contrast presence/absence of returns, declare **one direct exchange**, **one durable queue**, and **one binding**:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConfirmReturnTopology {

    @Bean
    DirectExchange demoConfirmExchange() {
        return new DirectExchange("demo.confirm.events", true, false);
    }

    @Bean
    Queue demoAcceptedQueue() {
        return QueueBuilder.durable("demo.confirm.accepted").build();
    }

    @Bean
    Binding demoAcceptedBinding(Queue demoAcceptedQueue,
                                DirectExchange demoConfirmExchange) {
        return BindingBuilder.bind(demoAcceptedQueue)
                .to(demoConfirmExchange)
                .with("order.created");
    }
}
~~~

Routing key `order.created` **matches** the binding; `order.unknown` **does not match** (assuming no other bindings and no alternate exchange on the exchange). Spring AMQP typically declares beans via `RabbitAdmin` when connecting. If the broker already has an exchange/queue with the same name and differing type or arguments, declaration may fail; test in a clean vhost/lab namespace.

## 6. Producer: Pairing Return and Confirm via `CorrelationData`

### 6.1. Registering Returns Callback to Observe Return Events

The following bean registers **one returns callback** on `RabbitTemplate`. It only logs and never decides the message failed or retries directly inside the callback.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class DemoReturnsObserver {
    private static final Logger log =
            LoggerFactory.getLogger(DemoReturnsObserver.class);

    public DemoReturnsObserver(RabbitTemplate rabbitTemplate) {
        rabbitTemplate.setReturnsCallback(returned -> {
            String messageId = returned.getMessage()
                    .getMessageProperties().getMessageId();
            log.warn(
                    "RETURN messageId={} replyCode={} replyText={} exchange={} key={}",
                    messageId, returned.getReplyCode(),
                    returned.getReplyText(),
                    returned.getExchange(), returned.getRoutingKey());
        });
    }
}
~~~

`getReplyCode()`, `getReplyText()`, `getExchange()`, and `getRoutingKey()` help trace broker return metadata. For unroutable messages on a direct exchange, you normally see `replyCode=312` and `replyText=NO_ROUTE`; do not build business logic solely around **log strings**.

**Note:** `RabbitTemplate` typically holds only **one registered returns callback**. If the system already registers one elsewhere, do not silently overwrite it; dispatch through a centralized observer/handler component. Keep callbacks short, non-blocking, and free of direct business retries.

### 6.2. Publishing Each Message with Its Own `CorrelationData`

~~~java
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.MessageDeliveryMode;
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

    public String publish(String orderId, String routingKey) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(eventId);

        rabbitTemplate.convertAndSend(
                "demo.confirm.events",
                routingKey,
                orderId,
                message -> {
                    var properties = message.getMessageProperties();
                    properties.setMessageId(eventId);
                    properties.setHeader("eventId", eventId);
                    properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        // The send call may finish before the broker sends a confirm.
        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                log.error("CONFIRM_ERROR eventId={}", eventId, error);
                return;
            }
            if (confirm == null) {
                log.error("CONFIRM_UNKNOWN eventId={}", eventId);
                return;
            }

            var returned = correlation.getReturned();

            if (!confirm.isAck()) {
                log.warn("BROKER_NACK eventId={} reason={} returned={}",
                        eventId, confirm.getReason(), returned != null);
            } else if (returned != null) {
                log.warn("UNROUTABLE eventId={} replyCode={} key={}",
                        eventId,
                        returned.getReplyCode(),
                        returned.getRoutingKey());
            } else {
                log.info("BROKER_ACCEPTED eventId={} routingKey={}",
                        eventId, routingKey);
            }
        });

        return eventId;
    }
}
~~~

In this example, the IDs serve distinct purposes:

- `CorrelationData(eventId)` correlates the **confirm future** of **one** publication.
- `messageId` in AMQP properties identifies the publication when the returns callback receives the returned message copy.
- Header `eventId` helps the consumer log/deduplicate once the message reaches the queue.
- **Delivery tag** in consumer ack identifies a *delivery on the consumer channel*, not the `CorrelationData` ID.

**The most important decision rule:** mark `BROKER_ACCEPTED` only when confirm is **ACK and `getReturned()==null`**; if confirm is ACK but `getReturned()!=null`, mark **`UNROUTABLE`**. For messages receiving a publisher NACK, never treat them as successful merely because `convertAndSend` ran.

`whenComplete` may run after `publish` returns, or inline during registration if the future completed very quickly. Therefore, the code **must not infer business sequence solely from log order**. In real systems, record results into a controlled state/outbox processor rather than only logging.

### 6.3. HTTP Endpoint to Test Both Routing Keys

~~~java
import java.util.Map;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/confirm-return")
public class ConfirmReturnDemoController {
    private final ConfirmReturnPublisher publisher;

    public ConfirmReturnDemoController(ConfirmReturnPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/send")
    public ResponseEntity<Map<String, String>> send(
            @RequestParam String routingKey,
            @RequestParam(defaultValue = "ORD-1001") String orderId) {

        String eventId = publisher.publish(orderId, routingKey);
        return ResponseEntity.accepted().body(Map.of(
                "eventId", eventId,
                "state", "PENDING_CONFIRM"));
    }
}
~~~

HTTP `202 Accepted` here only means **the app accepted the send request** and the publish call did not throw synchronously; `PENDING_CONFIRM` is **not yet** broker ACK or consumer completion. Synchronous send failures (e.g., unreachable broker) must be handled separately by an HTTP error handler.

### 6.4. Sample Consumer

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class AcceptedOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(AcceptedOrderListener.class);

    @RabbitListener(queues = "demo.confirm.accepted")
    public void onCreated(String orderId,
                          @Header("eventId") String eventId) {
        log.info("CONSUMER_RECEIVED orderId={} eventId={}",
                orderId, eventId);
        // Real business logic must process idempotently before ACK.
    }
}
~~~

With Spring AMQP's listener container in `AUTO` mode, the broker receives consumer ACK after the listener returns normally. **The consumer may run before or after the producer logs the publisher confirm**, depending on thread scheduling. There is no guarantee that `BROKER_ACCEPTED` prints before `CONSUMER_RECEIVED`.

## 7. Running Tests: Two Scenarios to Distinguish Return and Confirm

### 7.1. Matching Routing Key: ACK Without Return

After starting the broker and Spring app, run:

~~~bash
curl -X POST "http://localhost:8080/lab/confirm-return/send?routingKey=order.created&orderId=ORD-1001"
~~~

In Windows PowerShell, use `curl.exe` instead of the `curl` alias if using the syntax above.

With binding `order.created`, expected output:

~~~text
HTTP: {"eventId":"<uuid>","state":"PENDING_CONFIRM"}

LOG:  BROKER_ACCEPTED eventId=<uuid> routingKey=order.created
LOG:  CONSUMER_RECEIVED orderId=ORD-1001 eventId=<uuid>
~~~

The two log lines may appear in either order. No `RETURN` line appears for that publication because the message routed into the queue. `BROKER_ACCEPTED` is not yet proof that business side effects (if any) committed.

### 7.2. Invalid Routing Key: Return First, Then Confirm ACK

~~~bash
curl -X POST "http://localhost:8080/lab/confirm-return/send?routingKey=order.unknown&orderId=ORD-1002"
~~~

Since the exchange has no binding matching `order.unknown`, the broker may produce:

~~~text
HTTP: {"eventId":"<uuid>","state":"PENDING_CONFIRM"}

LOG:  RETURN messageId=<uuid> replyCode=312 replyText=NO_ROUTE
      exchange=demo.confirm.events key=order.unknown

LOG:  UNROUTABLE eventId=<uuid> replyCode=312 key=order.unknown
~~~

At the AMQP level, the publisher confirm for this publication is usually **ACK** after `basic.return`. Inside the confirm future, the code sees `confirm.isAck()==true` **and** `correlation.getReturned()!=null`, so it logs `UNROUTABLE`; reading `isAck()` alone while ignoring the returned message would misclassify it as success.

No `CONSUMER_RECEIVED` log appears for this publication because queue `demo.confirm.accepted` never received it.

### 7.3. Experiment Results Table

| Step | Publish key | Return callback | Confirm future | Queue received? | Conclusion |
|---|---|---|---|---|---|
| A | `order.created` | No | Usually ACK, `getReturned()==null` | Yes | Broker accepted / routed |
| B | `order.unknown` | Yes (`NO_ROUTE`) | Usually ACK, `getReturned()!=null` | No | Unroutable |
| C | `order.unknown`, **mandatory=false** | No | Can still ACK | No | Missing signal to detect unroutable |

To run step C, temporarily set template `mandatory` in a dedicated lab copy and restart. **Never use step C in production** if the producer must detect messages that reach zero queues.

### 7.4. Verifying in RabbitMQ Management

Open Management; inspect:

1. **Exchanges → demo.confirm.events**: type `direct`, binding `order.created` pointing to `demo.confirm.accepted`.
2. **Queues and Streams → demo.confirm.accepted**: `Consumers` count and `Ready/Unacked` gauges if the listener is active.
3. Verify `ORD-1001` via consumer logs; if the listener is fast, the queue may drop back to `Ready=0` before the UI refreshes.
4. Confirm no `order.unknown` binding exists; publisher returns are verified via **producer logs**, not a return history table in Management.
5. When modifying topology, verify the right **vhost** and declare/publish/consume permissions. Any stray user-created binding can change experiment B's outcome.

Management shows current topology and queue state at the moment of inspection; **it is not an audit log of every publisher confirm or return**. Investigating an event requires `eventId`/`messageId`, routing key, confirm ACK/NACK, returned reply, timestamps, and correlation ID.

## 8. Common Misconceptions About Ordering

### 8.1. Is the Return Callback the Final Signal?

No. A return informs you the broker found no matching queue when `mandatory` applied; the producer may still be awaiting the publisher confirm. **Do not clear pending-confirm state or retry immediately inside the returns callback** without deduplication safeguards: the confirm and other callbacks for the same event can arrive right after, causing two conflicting state updates.

In our example, the returns callback only logs; the final decision on **publication outcome** happens inside the confirm future alongside `CorrelationData.getReturned()`. If you need to act earlier, use a state machine that guarantees single-transition semantics and cleanly handles the subsequent confirm signal.

### 8.2. Does the Confirm Callback Always Run Immediately After Returns Callback?

Do not depend on exact timing or **log-line** ordering across threads. On the broker side, `basic.return` is sent before the publisher confirm for the **corresponding unroutable mandatory publication**. On the Spring side, correlated returns/confirms ensure related returned data is available on `CorrelationData` before the confirm future completes; that is the invariant you can rely on.

If callbacks run slowly, connections churn, or many events are in flight, log timestamps may not reflect wire order directly. Keep callbacks fast and use correlation IDs.

### 8.3. Does a Return Mean the Broker Rejected the Message Like a Consumer NACK?

No. A publisher return happens **before a message enters any queue** because it is unroutable. A consumer NACK/reject happens **after the broker delivered a message** to a consumer. Producer retries need routing fixes or topology checks; consumer retries deal with business/infra errors, backoff, and DLQs.

### 8.4. If Confirm Is ACK and No Return Arrived, Is the Message Guaranteed Stored Forever?

Never assume stronger guarantees than configured. Publisher confirm semantics depend on queue type, durability, routing, and broker state. You still need durable queues, persistent messages, appropriate broker replication/storage, confirm tracking, and recovery strategies. **ACK + no return does not mean a consumer processed it or that data can never be lost**.

### 8.5. Is Publishing to a Non-Existent Exchange the Same as Unroutable?

No. `basic.publish` to a non-existent exchange usually triggers a **`NOT_FOUND` / channel exception**, not a `NO_ROUTE` return from an existing exchange. When the channel/connection closes, pending confirms may not arrive normally; record errors/`UNKNOWN` separately and verify exchange names and vhosts.

### 8.6. Is a Returns Callback Enough to Correlate Concurrent Publishes?

Never correlate using a single shared state variable. Under concurrent publishing, callbacks from different publications interleave. Create a **separate `CorrelationData` per publication**, attach `messageId`/`eventId` for return logging, and read `getReturned()` on that event's own correlation when its confirm completes.

## 9. Designing Producer State Around Return and Confirm Outcomes

In production systems, producers should maintain a **state machine** to avoid misrecording delivery status. A minimal model:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Create event / outbox
    PENDING --> BROKER_ACCEPTED: confirm ACK + returned=null
    PENDING --> UNROUTABLE: confirm ACK + returned!=null
    PENDING --> BROKER_NACK: confirm NACK
    PENDING --> UNKNOWN: timeout / connection lost
    UNROUTABLE --> PENDING: Fix routing then controlled retry
    BROKER_NACK --> PENDING: Retry with backoff
    UNKNOWN --> PENDING: Reconcile / idempotent retry
    BROKER_ACCEPTED --> [*]: Does not imply consumer success
~~~

| State | Recording condition | Action to consider |
|---|---|---|
| `PENDING` | Event exists to publish | Send with stable ID, monitor confirm and return |
| `BROKER_ACCEPTED` | Confirm ACK, no return attached to publication | Stop retrying publication; track consumption/business separately |
| `UNROUTABLE` | Confirm ACK yet returned message present | Check exchange/binding/routing key/vhost; do not mark delivered |
| `BROKER_NACK` | Broker NACKed publication | Bounded retry with backoff; alert by severity |
| `UNKNOWN` | Network error/timeout/incomplete signal | Do not assume unsent; reconcile and safely retry |

The states above **describe producer publication only**. The system needs a separate mechanism to know whether **the consumer completed business processing**, such as database status or outcome events. Never mark an order `FULFILLED` just because a publisher ACK arrived.

### Outbox and Deduplication

If an app creates an order in the DB and publishes to RabbitMQ, those two steps do not form an atomic transaction automatically. A **transactional outbox** writes the order and outbox event in the same database transaction; a separate publisher emits events and uses confirm/return outcomes to update outbox state.

If a publisher times out after the broker already received the message, retrying can create a **second publication of the same event**. Keep the business **`eventId` stable across retries**, while creating an appropriate `CorrelationData` for **each publish attempt** so responses across attempts never collide. Consumers must be **idempotent** on the event ID/business key to avoid executing side effects twice.

**Never use a consumer delivery tag as an event ID.** Delivery tags are scoped to a receive channel and change on requeue/reconnect; they cannot correlate a publication across attempts.

### Dead-Letter Queues Do Not Automatically Catch Producer Returns

**DLX/DLQ** typically handles messages **already inside a queue** that are rejected, expired by TTL, overflowed, or hit other dead-letter conditions. An **unroutable** publication never entered any queue, so it **will not automatically flow into a DLQ** just because a queue has a DLX configured.

For producer returns, fix/reconfigure routing and retry safely, or use an **alternate exchange** designed to capture unroutable publications if required by your architecture. Note that an alternate exchange diverts unroutable messages to a fallback queue instead of returning them; distinguish "some queue received it" from "the intended business queue received it".

## 10. Common Errors and Diagnostics

| Symptom | Common cause | Resolution |
|---|---|---|
| Bad key published, only confirm ACK seen | `mandatory` or returns disabled, or code only checks ACK | Check `template.mandatory`, `publisher-returns`, and return callback |
| `RETURN` and `ACK` logged, status stays `SENT` | Equating ACK with successful routing | Check `correlation.getReturned()` when future completes; mark `UNROUTABLE` |
| No return seen despite expected queue empty | Routed to another queue/alternate exchange; wrong vhost or stray binding | Inspect **all bindings** and alternate exchanges |
| Confirm future never completes | Connection/channel error, lost pending confirm, wrong factory config | Check connection/channel logs; enforce timeout and `UNKNOWN` state |
| Callback never invoked | Wrong `RabbitTemplate` bean, correlated confirms/returns disabled, overwritten callback | Ensure same active factory/template; configure callbacks in one place |
| Message misses queue and broker closes channel | Non-existent exchange or vhost/permission error | Check `NOT_FOUND`/`ACCESS_REFUSED`; do not treat as `NO_ROUTE` |
| Return callback runs very slowly | Callback doing heavy I/O or synchronous API calls | Log metadata/enqueue to separate handler; avoid blocking feedback thread |
| Confirm ACK yet consumer doesn't finish | Listener errors, stopped listener, backlog, missing ACK, or missing logic | Inspect `Ready`/`Unacked`, `Consumers`, retries/DLQ, and consumer logs |
| Retry after timeout causes duplicate events | Publication reached broker, confirm lost before producer | Keep event ID stable, use outbox and idempotent consumers |

### Minimal Log Fields for a Publication

~~~text
eventId, publishAttemptId, exchange, routingKey,
publishTimestamp, mandatory,
returnReceived, returnReplyCode, returnReplyText,
confirmAck, confirmReason, confirmTimestamp,
finalPublishState
~~~

Do not log full message bodies if payloads contain sensitive information. Use a distinct `publishAttemptId` alongside `eventId` when an event can be published multiple times: `eventId` detects duplicate processing, while `publishAttemptId` pairs ACK/NACK/return results to **each send attempt**. For concurrent messages, never aggregate outcomes solely by timestamp order.

## 11. Hands-On Exercises

**Exercise A — Verifying return-then-confirm order.** Enable the configuration from section 5 and publish `order.unknown`. Record `eventId` in both the returns callback and confirm future. Explain why `confirm.isAck()==true` can occur yet the final state must be `UNROUTABLE`.

**Exercise B — Disabling `mandatory`.** In an isolated lab setup, disable `mandatory` while keeping publisher confirms enabled. Resend the invalid routing key. Contrast presence/absence of returns and explain how checking confirm ACK alone can silently drop messages without the producer knowing.

**Exercise C — Concurrent publishing.** Send 100 events alternating `order.created` and `order.unknown`, each with its own ID. Build a summary table grouped by `eventId` instead of counting log lines in order. Prediction: valid-key events do not return; invalid-key events return even when callback logs interleave.

**Exercise D — Slow return callback.** In a non-critical test environment, inject a short artificial delay in the returns callback. Observe when the confirm future completes and explain why callbacks must not block; remove the artificial delay afterward.

**Exercise E — Outbox and retries.** Sketch an `outbox(eventId, publishAttemptId, status, lastError, updatedAt)` table. Define state transitions after confirm ACK + no return, ACK + return, NACK, and timeout. Design a consumer idempotency constraint for the same `eventId` retried multiple times.

## 12. Self-Check Questions

**Question 1.** With `mandatory=true`, a message matches no binding on an existing direct exchange. What can the broker send, and in what order?

**Answer:** The broker sends **`basic.return`** first, and can then send a **publisher confirm ACK** for the same publication. The ACK does not negate that the message was returned.

**Question 2.** When `CorrelationData.getFuture()` completes with `isAck()==true`, why must you still check `getReturned()`?

**Answer:** Because a publisher confirm ACK only confirms the publication at the broker; if `getReturned()!=null`, that publication reached zero queues under active routing and must be classified as **UNROUTABLE**.

**Question 3.** Can you conclude that every `RETURN` log line across the entire application must appear before every `CONFIRM ACK` log line?

**Answer:** No. Return-before-confirm ordering applies to **the same unroutable mandatory publication**. Signals from different publications/channels can interleave.

**Question 4.** If `mandatory=false`, does a publisher confirm ACK with no return prove the message entered a queue?

**Answer:** No. An unroutable message can be silently dropped and still receive a publisher confirm ACK.

**Question 5.** If the exchange does not exist, should you expect `basic.return(312 NO_ROUTE)` just like with an unmatched routing key?

**Answer:** No. A missing exchange normally causes a channel exception; that is a different topology error from an existing exchange lacking a matching binding.

**Question 6.** Why doesn't a consumer's DLQ automatically receive a publication that was publisher-returned?

**Answer:** Because the exchange never routed the message into the source queue; DLX/DLQ normally applies after a message enters a queue and meets dead-letter criteria. Capturing unroutable publications requires dedicated return handling or an alternate exchange.

**Question 7.** Does a confirm timeout mean the broker definitely never received the message?

**Answer:** No. The broker may have processed the publication while the confirmation was lost. The proper state is **UNKNOWN**; retries must preserve the event ID and enforce idempotency.

## 13. Key Takeaways

- **For an unroutable mandatory publication, `basic.return` is sent before the publisher confirm** for that same publication. The broker can still **ACK**, even though zero queues received the message.
- **`CorrelationData.getReturned()` is populated by Spring AMQP before the corresponding confirm future completes** in the correlated returns/confirms flow. Use **ACK/NACK + returned** on **that exact publication** to decide outcomes rather than inferring from log line order.
- **ACK + returned = UNROUTABLE**; **ACK + no returned** indicates a broker-confirmed publication with no return under current topology/config, **not consumer completion**.
- **Publisher returns, publisher confirms, consumer ACKs, and business outcomes are distinct signals**. True reliability requires accurate bindings, timeout/`UNKNOWN` handling, bounded retries, DLQs, idempotency, transactional outboxes, and system observability.
