# Immediate Receive, Timed Wait, and Polling Overhead

In Spring AMQP, a producer can send messages using `RabbitTemplate.convertAndSend(...)` and a consumer can receive messages under **two different models**:

- **Polling (active querying):** the application calls `RabbitTemplate.receive(...)` to fetch **a single message** from a queue. The call can return immediately or wait for a bounded duration.
- **Asynchronous listener:** the application declares `@RabbitListener`; a listener container keeps consumers running and receives deliveries whenever the broker has messages.

This lesson belongs to the **Message Consumption** chapter of the **SPRING_AMQP** module. The central focus is **immediate receive, timed wait, and polling overhead**: why `null` is a normal outcome, how different timeout settings behave, when polling is useful, when it creates unnecessary load, and why continuous event-processing systems usually prefer listener containers.

Key takeaways to achieve:

1. Distinguish `receive(queue)`, `receive(queue, 0)`, `receive(queue, timeoutMillis)`, `receiveAndConvert(...)`, and `@RabbitListener`.
2. Explain the meaning of timeout values equal to **0**, **positive**, and **negative** numbers.
3. Recognize the cost of continuous broker queries, threads held while waiting, and temporary consumers in timed receives.
4. Write a Spring Boot example with `DirectExchange`, queue, binding, `RabbitTemplate`, and two independently testable ways to consume messages.
5. Design scheduling, backoff, concurrency, and observability strategies to avoid busy polling.
6. Understand polling limitations regarding acknowledgements, retries, dead-lettering, transactions, and duplicate handling.

## 1. Why Do Consumers Need Two Receive Styles?

Suppose `Order Service` emits `order.created` events. A notification system typically needs to consume events continuously; by contrast, an administrative command occasionally just wants to pull one message from a queue for inspection.

These two needs differ:

| Need | Usually Suitable Approach | Why |
|---|---|---|
| Processing thousands of orders per minute | `@RabbitListener` | Long-lived consumer receiving broker-pushed deliveries |
| Admin tool sampling a single message | `RabbitTemplate.receive(queue)` | Actively pulls one message at the exact moment requested |
| A task that wants to wait at most 2 seconds | `receive(queue, 2000)` | Sets an explicit bound for a single call |
| Scheduled job processing at most N messages per run | Bounded polling with schedule and monitoring | Easy to control the processing window on demand |
| Business task needing continuous processing and controlled retry/ACK | Listener container | Decouples consumer lifecycle from calling threads and manages deliveries |
| HTTP API checking whether a message will arrive | Reconsider API design; never default to unbounded polling | Waiting for messages ties up request resources and complicates SLAs |

These are not two types of queues: **the exact same RabbitMQ queue** can be read by either mechanism. However, if a poller and a listener consume from the same queue concurrently, they **compete for deliveries** rather than automatically duplicating messages to both.

```mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] --> X{"orders.events<br/>DirectExchange"}
    X -->|"order.created"| Q[("orders.processing.q")]
    Q -->|"A: receive() / polling"| A["Polling consumer"]
    Q -->|"B: @RabbitListener"| B["Listener container"]
```

In the diagram, A and B are **two alternatives or two competing consumers**. A message in the queue is normally delivered to **one** consumer at a time; if A already took the message, B does not automatically receive another copy.

## 2. Single-Message Receive API of RabbitTemplate

`RabbitTemplate` implements the `AmqpTemplate` interface and provides these message receive methods:

```java
Message receive();
Message receive(String queueName);

Message receive(long timeoutMillis);
Message receive(String queueName, long timeoutMillis);
```

There are two groups:

- Without `queueName`: the template must have an appropriately configured **default receive queue**.
- With `queueName`: fetches a message from the explicitly specified queue. This is clearer for examples and avoids relying on a default queue.

A single call receives **at most one message**. If no matching message is available within the wait window, the result is `null`; that is not an exception and does not indicate a broker failure.

### 2.1. Immediate receive: receive(queue)

Example:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

Message message = rabbitTemplate.receive("orders.processing.q");

if (message == null) {
    System.out.println("No message ready at poll time");
} else {
    System.out.println("Received body bytes: "
            + message.getBody().length);
}
```

If the queue has a **ready** message, the template can retrieve one message and return it; otherwise, the call returns `null` immediately without waiting for a future message to arrive.

At the AMQP model level, non-waiting receive uses an on-demand fetch mechanism (`basic.get`). Every call requires an exchange with the broker to check. When the queue is empty, calling repeatedly still generates request traffic and consumes resources.

An equivalent timeout example:

```java
Message message = rabbitTemplate.receive("orders.processing.q", 0);
```

`timeoutMillis = 0` means **do not wait** if no message is present yet. In the template's default configuration, `receive(queue)` also performs an immediate receive because `receiveTimeout` defaults to 0.

### 2.2. Bounded wait: receive(queue, timeoutMillis)

Example waiting up to two seconds:

```java
Message message = rabbitTemplate.receive(
        "orders.processing.q",
        2_000L
);

if (message == null) {
    System.out.println("Timed out waiting for a message");
} else {
    System.out.println("Message received, continuing...");
}
```

There are three scenarios:

1. **Message already ready:** the call can return promptly without consuming the full two seconds.
2. **Queue initially empty, message arrives after 300 ms:** the call can receive the message and finish early.
3. **No message within the wait window:** the call returns `null` after waiting up to roughly the deadline, without treating it as an error.

`timeoutMillis` represents the time **waiting to receive a message**, in milliseconds. It is not the maximum duration for *business processing* after the message is received, nor is it the publisher `replyTimeout` for RPC/request-reply.

### 2.3. Negative timeout: waiting indefinitely per API contract

```java
Message message = rabbitTemplate.receive(
        "orders.processing.q",
        -1L
);
```

A value less than 0 requests waiting indefinitely per the API, at least until a message arrives or a failure such as a dropped connection occurs. For web apps or workers requiring bounded resources, **avoid negative timeouts**:

- The calling thread may be held far too long.
- HTTP requests may time out at the load balancer/client before the broker delivers a message.
- Application shutdown, task cancellation, and monitoring become complicated.
- Under concurrent calls, the number of waiting threads/channels/consumers grows.

Indefinite waiting should only be used when you truly have an appropriate lifecycle, cancellation, and recovery strategy; in most applications, a listener container is a more natural choice.

### 2.4. Summary table of the three modes

| Call | When Queue Has No Message | Result When Nothing Received |
|---|---|---|
| `receive(queue)` with default | Returns immediately | `null` |
| `receive(queue, 0)` | Returns immediately | `null` |
| `receive(queue, 500)` | Waits up to ~500 ms | `null` after deadline |
| `receive(queue, 3000)` | Waits up to ~3 s | `null` after deadline |
| `receive(queue, -1)` | Waits unbounded under normal conditions | May wait forever; connection failure is a separate case |

**Note:** the millisecond count is a **logical threshold**, not a guarantee that the actual total call duration is accurate to the exact millisecond. Connections, thread scheduling, system load, and network errors can all affect measured latency.

## 3. Global receiveTimeout vs. Per-Call Timeout

`RabbitTemplate` has a `receiveTimeout` property used as the default wait duration when calling overloads that do not pass a timeout.

Example with Java configuration adjusted by the application:

```java
rabbitTemplate.setReceiveTimeout(1_000L);

Message message =
        rabbitTemplate.receive("orders.processing.q");
```

Here `receive(queue)` can wait up to one second, differing from the default immediate-receive behavior.

However, `RabbitTemplate` is usually a **singleton** shared across components. Do not mutate `setReceiveTimeout(...)` per HTTP request just to pick a timeout for that request; changing a shared property can affect concurrent calls.

**Prefer per-call overloads**:

```java
Message immediate =
        rabbitTemplate.receive("orders.processing.q", 0L);

Message waited =
        rabbitTemplate.receive("orders.processing.q", 2_000L);
```

When selecting APIs, distinguish three easily confused configurations:

| Name | Scope |
|---|---|
| `RabbitTemplate.receiveTimeout` | Wait time for **poll/receive** without an explicit timeout argument |
| `RabbitTemplate.replyTimeout` | Wait time for a **request/reply response** via `sendAndReceive`/`convertSendAndReceive` |
| Container `listener.simple.receiveTimeout` | An internal **listener container** option, not equivalent to `RabbitTemplate.receive(...)` timeout |

Do not copy an RPC timeout configuration into polling without understanding its effect.

## 4. Receiving Objects with receiveAndConvert

If you need converted data instead of a raw AMQP message, you can use:

```java
Object value = rabbitTemplate.receiveAndConvert(
        "orders.processing.q",
        1_000L
);
```

Common overloads:

```java
Object receiveAndConvert();
Object receiveAndConvert(String queueName);
Object receiveAndConvert(long timeoutMillis);
Object receiveAndConvert(String queueName, long timeoutMillis);
```

`receiveAndConvert(...)` receives a message and then uses the template's **AMQP MessageConverter** to turn the body/properties into a Java object. For string messages matching the default converter, the result is typically a `String`. For JSON/POJOs, converter, schema, and type metadata must align; never cast blindly.

Safe example for a string demo:

```java
Object payload =
        rabbitTemplate.receiveAndConvert("orders.processing.q", 500);

if (payload == null) {
    System.out.println("No message within wait window");
} else if (payload instanceof String text) {
    System.out.println("Received: " + text);
} else {
    System.out.println("Unexpected payload type: "
            + payload.getClass().getName());
}
```

**A message may already have been removed from the queue before a conversion error occurs.** `receiveAndConvert(...)` throwing an exception is different from `receive(...)` returning `null` due to an empty queue. For critical business data, consider a listener container with explicit error handler, retry, and DLQ rather than building a polling loop and expecting the framework to handle post-receive failures automatically.

## 5. Why Does Polling Have Overhead?

Polling is not "free" even when the queue is empty. The application must still execute a receive operation and interpret the result.

### 5.1. Immediate receive: the cost of continuous querying

In `receive(queue, 0)`, each call issues a corresponding request to check the queue. When there are many empty calls:

- The broker must handle numerous requests carrying no business value.
- Network, channels, and application CPU still participate.
- Multiple pollers can generate substantial load merely to receive `null`.
- Overly verbose logging on every empty poll wastes storage and obscures real errors.

Anti-pattern to avoid:

```java
// DO NOT DO THIS: busy polling without sleeping when the queue is empty.
while (running) {
    Message message = rabbitTemplate.receive("orders.processing.q");
    if (message != null) {
        process(message);
    }
}
```

When the queue is empty, the loop can spin as fast as the broker round trip allows. Increasing thread count or application replicas multiplies empty requests.

### 5.2. Timed wait: fewer query loops, but costs a temporary consumer

Per official Spring AMQP documentation, with a **non-zero** timeout, waiting for a message uses a consumer mechanism for the receive call and requires creating a **temporary consumer** per receive. The consumer is registered and then canceled when a result arrives or the timeout expires.

```mermaid
sequenceDiagram
    participant W as Polling worker thread
    participant T as RabbitTemplate
    participant B as RabbitMQ
    W->>T: receive(queue, 2000)
    T->>B: Create temporary consumer to wait
    alt Message arrives before timeout
        B-->>T: Deliver a message
        T->>B: Close temporary consumer
        T-->>W: Message
    else 2000 ms elapsed
        T->>B: Close temporary consumer
        T-->>W: null
    end
```

For an occasional tool needing to wait for a message, this overhead may be acceptable. For high-load systems, **creating and destroying a consumer per message** adds client and broker work compared to a listener container maintaining long-lived consumers. This is why Spring AMQP recommends asynchronous listeners, or `receiveTimeout=0` when polling is desired without temporary-consumer overhead.

Do not interpret timed receive as "long polling automatically optimized like a listener": the call still blocks the calling thread and still creates a temporary consumer by design.

### 5.3. Blocking the calling thread

If 200 HTTP requests concurrently call `receive(queue, 5_000)` while the queue is empty, the system may hold nearly 200 request-handling threads for up to about five seconds, along with the resources involved in receiving.

Observable overheads:

| Cost Type | Immediate Poll | Timed-Wait Poll |
|---|---|---|
| Broker requests when queue empty | High if looped tightly | Fewer loop iterations when waiting |
| Calling thread hold duration | Usually short | Up to the wait timeout |
| Temporary consumer per receive | Not needed in immediate receive | Yes, per timed receive mechanism |
| Latency when message arrives | Depends on poll schedule | Can receive immediately within wait window |
| Backpressure control | Must be self-designed | Must be self-designed |
| Fit for high, continuous load | Usually worse than listener | Usually worse than listener |

### 5.4. Estimating empty poll count

If each instance makes one non-waiting poll every `T` seconds, there are `N` instances, and we ignore operation duration, the approximate polls per second is:

```text
polls_per_second ≈ N / T

Example: 20 instances, polling once every 0.1 seconds:
20 / 0.1 = 200 polls/second

If the queue remains empty for one minute:
200 * 60 = 12,000 empty poll requests/minute
```

This is a **load estimate**, not a benchmark. Round trips, handler speed, schedulers, thread pools, and retries change actual numbers.

Increasing the interval from 100 ms to 1 second ideally reduces empty requests roughly tenfold, though detection latency when no poll is actively waiting also increases.

### 5.5. Latency vs. cost trade-offs

| Strategy | When a Message Arrives | When Queue Is Empty |
|---|---|---|
| Poll every 50 ms | Usually detected early | Very high number of empty queries |
| Poll every 2 s | May wait nearly 2 s until next poll | Fewer requests |
| Timed receive 2 s | If message arrives in window, can receive immediately | Thread held, temporary consumer |
| `@RabbitListener` | Broker dispatches to active consumer | Consumer stays registered waiting for events, not recreated per receive |

When continuous low-latency processing is required, a listener container is usually better than trying to micro-optimize polling frequency.

## 6. Spring Boot Hands-On: Immediate Receive and Bounded Wait

This lab uses one queue `orders.polling.lab.q`. A producer publishes strings through a direct exchange; one endpoint receives immediately, while another waits for a bounded duration. **During the polling test phase, do not run `@RabbitListener` on the same queue**, so results can be observed clearly.

### 6.1. Preparing the broker

You can run RabbitMQ locally with Docker:

```bash
docker run -d --rm --name rabbitmq-polling-lab -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

- AMQP: `localhost:5672`.
- Management UI: `http://localhost:15672`.
- Lab credentials: `demo` / `demo-local-only`.

Do not use these demo credentials in production. If another broker/container already uses those ports, adjust the lab environment accordingly.

### 6.2. Dependencies and connection configuration

With Spring Boot **4.2.x** and RabbitMQ AMQP 0-9-1:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

With Spring Boot **3.x or 4.0–4.1**, RabbitMQ AMQP 0-9-1 uses `spring-boot-starter-amqp` instead of the RabbitMQ starter above. Choose **one** according to your Boot version; the examples below use the consistent Spring AMQP `RabbitTemplate` API.

`application.yml` configuration:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These confirm/return properties allow expanding publish-path diagnostics; merely declaring them does not mean the application already tracks confirmation callbacks. The lab credentials and topology are for learning, not a production security template.

### 6.3. Declaring exchange, queue, and binding

Create `PollingTopology.java` in a package scanned by Spring Boot:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PollingTopology {
    public static final String EXCHANGE = "orders.polling.direct";
    public static final String QUEUE = "orders.polling.lab.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange pollingExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue pollingQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding pollingBinding(Queue pollingQueue,
                           DirectExchange pollingExchange) {
        return BindingBuilder.bind(pollingQueue)
                .to(pollingExchange)
                .with(ROUTING_KEY);
    }
}
```

Spring Boot with the default `RabbitAdmin` can declare these topology beans on the broker when conditions are met. The exchange determines target queues via bindings; `receive(...)` **pulls directly by queue name**, not from the exchange.

### 6.4. Publisher sending string messages

Create `LabPublisher.java`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class LabPublisher {
    private final RabbitTemplate rabbitTemplate;

    public LabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String orderId) {
        rabbitTemplate.convertAndSend(
                PollingTopology.EXCHANGE,
                PollingTopology.ROUTING_KEY,
                orderId
        );
    }
}
```

Using `String` as the payload keeps the example focused rather than diverging into JSON converters/schemas. With DTOs and `receiveAndConvert`, ensure converters on both sides are compatible.

### 6.5. Polling service measuring wait time

Create record `PollResult.java`:

```java
public record PollResult(
        boolean found,
        String body,
        long elapsedMillis
) {}
```

Create service `LabPollingReceiver.java`:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class LabPollingReceiver {
    private final RabbitTemplate rabbitTemplate;

    public LabPollingReceiver(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public PollResult pollNow() {
        return poll(0);
    }

    public PollResult poll(long timeoutMillis) {
        long started = System.nanoTime();

        Message message = rabbitTemplate.receive(
                PollingTopology.QUEUE,
                timeoutMillis
        );

        long elapsed = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started
        );

        if (message == null) {
            return new PollResult(false, null, elapsed);
        }

        String body = new String(
                message.getBody(),
                StandardCharsets.UTF_8
        );
        return new PollResult(true, body, elapsed);
    }

    public Object pollAndConvert(long timeoutMillis) {
        return rabbitTemplate.receiveAndConvert(
                PollingTopology.QUEUE,
                timeoutMillis
        );
    }
}
```

Four things to note:

1. `pollNow()` passes `0`, so it returns immediately when no message is available.
2. `poll(timeoutMillis)` can wait up to the deadline to receive **one message**.
3. Returning `found=false` means **none was received during that attempt**, not proof that a message will not arrive later.
4. `elapsedMillis` measures total wall-clock call time on the machine; it can be slightly above or below the timeout depending on circumstances.

In the example, `String` is decoded from `byte[]` using UTF-8. For other payload types, use an appropriate converter/schema and inspect `contentType` instead of assuming every message is text.

### 6.6. Time-bounded HTTP endpoints

Create `LabPollingController.java`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class LabPollingController {
    private final LabPublisher publisher;
    private final LabPollingReceiver receiver;

    public LabPollingController(
            LabPublisher publisher,
            LabPollingReceiver receiver) {
        this.publisher = publisher;
        this.receiver = receiver;
    }

    @PostMapping("/lab/publish/{orderId}")
    public ResponseEntity<Void> publish(@PathVariable String orderId) {
        publisher.send(orderId);
        return ResponseEntity.accepted().build();
    }

    @PostMapping("/lab/poll/now")
    public PollResult pollNow() {
        return receiver.pollNow();
    }

    @PostMapping("/lab/poll/wait")
    public PollResult pollWait(
            @RequestParam(defaultValue = "2000") long timeoutMillis) {
        if (timeoutMillis < 0 || timeoutMillis > 5000) {
            throw new IllegalArgumentException(
                    "timeoutMillis must be between 0 and 5000");
        }
        return receiver.poll(timeoutMillis);
    }
}
```

**Why use POST for polling?** Receiving a message has the side effect of consuming/removing a delivery from the queue per API semantics. Do not let an apparently read-only `GET` request silently mutate queue state and risk accidental invocation by proxies, caches, or prefetching.

**Why reject negative timeouts and cap at 5,000 ms?** HTTP callers must not force the server to hold threads indefinitely. In a real application, map validation failures to an appropriate HTTP 400 error; the snippet above focuses on the polling API.

### 6.7. Running and testing

Place the classes in a package scanned by `@SpringBootApplication` and start the app. Before publishing anything:

```bash
curl -X POST http://localhost:8080/lab/poll/now
```

Sample output:

```json
{"found":false,"body":null,"elapsedMillis":12}
```

The duration above is **only an illustrative figure**, not a 12 ms guarantee.

Try waiting two seconds when no message is present:

```bash
curl -X POST 'http://localhost:8080/lab/poll/wait?timeoutMillis=2000'
```

If no message arrives, output looks similar to:

```json
{"found":false,"body":null,"elapsedMillis":2007}
```

While one terminal is calling the wait endpoint, open another terminal and publish a message:

```bash
curl -X POST http://localhost:8080/lab/publish/order-42
```

If the message arrives before timeout and the poller wins the delivery, the wait endpoint can return:

```json
{"found":true,"body":"order-42","elapsedMillis":430}
```

To test `pollNow()` when messages are already present, publish first and call the endpoint immediately. You can combine multiple publishes to observe each poll taking only one message:

```bash
curl -X POST http://localhost:8080/lab/publish/order-43
curl -X POST http://localhost:8080/lab/publish/order-44
curl -X POST http://localhost:8080/lab/poll/now
curl -X POST http://localhost:8080/lab/poll/now
```

Actual results depend on ready messages and any competing consumers. HTTP `202` from the publish endpoint **does not mean** a consumer already picked up the message, nor does it guarantee publisher confirms were checked by the app.

### 6.8. Observing in RabbitMQ Management UI

Open `http://localhost:15672`, select queue `orders.polling.lab.q`, and observe:

- **Ready:** messages not yet delivered to a consumer.
- **Unacknowledged:** deliveries handed out but not yet ACKed per the relevant mechanism.
- **Consumer count:** timed receive may create short-lived consumers while waiting, whereas a listener container maintains long-lived consumers.
- **Get / deliver / ack rate:** helps distinguish immediate polls from deliveries via consumers.
- **Connections / Channels:** useful for assessing load under concurrent polling.

Do not conclude a queue is broken simply because consumer count is 0 when no timed poll is waiting: immediate receive does not keep a long-lived consumer.

## 7. Trying the Same Queue with @RabbitListener

In systems needing continuous message consumption, instead of a polling loop, you normally use:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Profile("listener-mode")
@Component
public class OrdersContinuousListener {
    @RabbitListener(queues = PollingTopology.QUEUE)
    public void onOrderCreated(String orderId) {
        System.out.println("Listener processed: " + orderId);
    }
}
```

This class is only created when the `listener-mode` profile is active. Thus, during the default polling test phase, no listener competes for messages on the queue. When switching to listener mode, enable the profile for a separate run:

```bash
java -jar app.jar --spring.profiles.active=listener-mode
```

`app.jar` illustrates the project's built JAR artifact; use your actual JAR path. When this profile is active, **avoid testing polling on the same queue concurrently** if you want a fair comparison of timing or delivery behavior.

### 7.1. Why are listener containers suited to continuous processing?

`@RabbitListener` is driven by a **listener container** that manages consumer lifecycles, connections/channels, prefetch, concurrency, and acknowledgements. The broker can push messages to registered consumers without requiring the application to loop `receive()` itself.

```mermaid
flowchart TD
    Q[("orders.polling.lab.q")] -->|"Deliver when message arrives"| C["Listener container<br/>long-lived consumer"]
    C --> H["@RabbitListener(String orderId)"]
    H -->|"Processing succeeds"| A["ACK per container mode"]
    H -->|"Exception"| E["Retry / reject / requeue<br/>per configuration"]
```

This does not mean a listener is always better for **every** problem. For an admin command pulling a single message on demand, `receive(queue, 0)` can be simpler and more direct. But when the requirement is "run 24/7 and process every incoming event," configuring a listener container is usually easier to operate than a custom polling loop.

### 7.2. Detailed comparison

| Criterion | Immediate Poll | Timed Receive | `@RabbitListener` |
|---|---|---|---|
| Mechanism | Client actively queries | Client registers to wait within timeout | Broker delivers via long-lived consumer |
| When queue empty | Returns `null` immediately | Holds calling thread | Container maintains consumer state |
| Consumer created | No temporary consumer needed | Created per receive call | Created at container startup, reused |
| Receive latency | Depends on polling schedule | Receives when message arrives in wait window | Usually low with ready consumer |
| Idle overhead | High if looped too tightly | Waiting thread/consumer overhead | No per-message consumer recreation |
| Concurrency limits | Self-managed loops/schedulers | Self-bounded waiting calls | Directly supported by factory/container |
| ACK/retry/DLQ | Must understand template semantics and build business compensation | Same, lacks listener lifecycle handlers | Built-in container modes, error handlers, and retry config |
| Best fit | Tools, infrequent jobs, manual inspection | Waiting for one message in a short window | Continuously running business workers |

## 8. Scheduled Polling: Avoiding Busy Loops

When the goal is a scheduled job, enforce a **controlled pause** between receives instead of an unthrottled `while(true)`. One option is Spring scheduling.

Example component active only under profile `scheduled-polling`:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Profile;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Profile("scheduled-polling")
@Component
public class ScheduledOrderPoller {
    private final RabbitTemplate rabbitTemplate;

    public ScheduledOrderPoller(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Scheduled(fixedDelayString = "${lab.poll.delay-ms:1000}")
    public void pollOnce() {
        Message message =
                rabbitTemplate.receive(PollingTopology.QUEUE, 0);

        if (message == null) {
            return; // Do not log WARN for every empty queue poll.
        }

        System.out.println("Scheduled poll received body bytes="
                + message.getBody().length);
    }
}
```

To enable `@Scheduled`, add `@EnableScheduling` to an appropriate bean/configuration, then run with profile `scheduled-polling`. The code above demonstrates **receiving at most one message per cycle** and intentionally omits post-receive business logic.

**Syntax note:** the property placeholder expression in `fixedDelayString` uses `${lab.poll.delay-ms:1000}`, defaulting to 1,000 ms. Use this setup for testing the job; do not enable `listener-mode` simultaneously if you want to avoid competing consumers.

### 8.1. Capping messages per run

If the queue builds a large backlog, one message per second may not suffice. Instead of shrinking the interval to a few milliseconds, design each run to process up to `N` messages with timeout 0:

```java
public int drainUpTo(int maxMessages) {
    int processed = 0;

    for (int i = 0; i < maxMessages; i++) {
        Message message = rabbitTemplate.receive(
                PollingTopology.QUEUE, 0
        );
        if (message == null) {
            break;
        }

        processMessage(message);
        processed++;
    }

    return processed;
}
```

This snippet is an **illustrative method** inside a service that has `rabbitTemplate` and `processMessage(...)` defined; it is not a standalone complete Java file. You must bound `maxMessages`, limit cycle duration, handle exceptions, and ensure messages are not lost when business logic fails.

Increasing batch size does not automatically give polling listener semantics. In particular, once a message has been removed from the queue, an exception in `processMessage(...)` may **not be automatically retried by the broker the way a listener throwing before ACK is**. For critical tasks, use a listener or build an explicit business state-transition workflow.

### 8.2. Backoff when the queue stays empty

If workloads arrive in sparse bursts, you can choose adaptive polling:

```text
Message available:
    reduce delay to minimum to drain backlog

No message:
    increase delay exponentially up to max cap
    add small jitter across instances

Example:
    100 ms → 200 ms → 400 ms → 800 ms → max 2 s
```

Backoff cuts down empty queries, though it can increase latency when a new event arrives. Jitter prevents all pollers from waking up at the exact same instant and causing load bursts on the broker.

If low latency is required even when traffic is very sparse, a listener container waiting for deliveries is usually better than complex polling algorithms.

## 9. Acknowledgement: What Happens After a Poll Takes a Message?

This is a critical reliability boundary.

**Receiving a message** and **succeeding in business processing** are not the same event. When `RabbitTemplate.receive(...)` returns a message, the receive/ack operation belongs to the scope managed by the template; the template **does not know whether your application code will succeed in writing to a database, sending an email, or calling an API afterward**.

Example:

```java
Message message =
        rabbitTemplate.receive("orders.processing.q", 0);

if (message != null) {
    // This operation may fail AFTER the template has already received the message.
    saveOrderToDatabase(message);
}
```

If `saveOrderToDatabase(...)` throws an exception, do not assume RabbitMQ will automatically redeliver the message as in a listener container with a suitable error handler. Under standard template receive behavior, the broker's acceptance of delivery/ACK may be decoupled from business steps executed **after** `receive(...)`.

Therefore:

- Simple polling fits lightweight operations, helper tools, or tasks with independent compensation/replay mechanisms.
- For critical events requiring ACK **after** business logic finishes, prefer `@RabbitListener` with appropriate acknowledge mode and error handling.
- If you must control ACKs manually via low-level APIs, carefully manage channels, delivery tags, transactions, and lifecycles; do not assume `RabbitTemplate.receive(...)` offers arbitrary `basicAck(...)` like a listener accepting a `Channel` parameter.

### 9.1. Consumer ACK is not publisher confirms

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as RabbitMQ
    participant R as Receiving application
    P->>B: Publish(order.created)
    B-->>P: Publisher confirm ACK
    alt Polling
        R->>B: receive(queue)
        B-->>R: Message / null
        R->>R: Process after receive
    else Listener
        B->>R: Deliver to active consumer
        R->>R: Handler executes business logic
        R-->>B: Consumer ACK/NACK per container
    end
```

Publisher confirms verify the **producer → broker** hop; consumer acknowledgements verify the **broker → consumer** hop. A `receive(...)` call returning a payload does not mean downstream business work committed successfully.

### 9.2. Retries and dead-lettering

If a consumer hits transient errors, the system needs bounded retries, backoff, and a way to send unrecoverable messages to a DLQ. With a listener container, you can configure retry interceptors/error handlers and choose reject/requeue to interact with DLX/DLQ.

With a simple poller, when code fetches a message and then fails, do not believe a DLQ will automatically receive the message just because the queue has `x-dead-letter-exchange`. A DLX is triggered by specific broker conditions such as TTL expiration or reject/nack under matching policies, **not by any Java exception thrown after `receive(...)`**.

If polling is mandatory, consider a compensation workflow: persist a durable job record, move data into a controlled processing area, or use a dedicated queue/workflow and proper republish policy. Never casually republish payloads inside a catch block without event IDs, retry limits, and deduplication.

## 10. Timeout Is Neither a Transaction Nor a Business SLA

Several concepts must be kept separate:

| Concept | Purpose |
|---|---|
| `receive(queue, 1000)` | Wait up to roughly one second for **one message to arrive** |
| `RabbitTemplate.setReceiveTimeout(...)` | Configure default timeout for **polling receives** |
| `RabbitTemplate.setReplyTimeout(...)` | Wait for a response in **request/reply** via `sendAndReceive`/`convertSendAndReceive` |
| HTTP request timeout | Limit how long a client/gateway waits for an HTTP response |
| Transaction timeout | Limit transaction duration per the underlying transaction manager |
| Business processing deadline | SLA for order processing, payments, emails, etc. |
| Queue TTL/message TTL | Queue/message expiration enforced by RabbitMQ |

You might wait 2 seconds to receive, then spend 30 seconds writing to a database. Increasing `receiveTimeout` does not bound that 30-second business work. If you need an end-to-end deadline, design timeouts and cancellation across each stage.

Quorum queues, durable queues, publisher confirms, and transactional outboxes protect individual data hops; they do not turn polling into an atomic distributed transaction with the database.

## 11. Multiple Pollers and Contention on a Queue

Suppose three instances run `receive(queue, 0)` every 500 ms:

- Each instance can receive different messages.
- The broker does not intentionally broadcast the same message to all pollers.
- Processing order may differ from publish order due to timing, concurrency, redelivery, and processing time.
- Polling at a given instant does not guarantee ready messages exist, especially if other consumers already prefetched them.
- Multiple pollers getting `null` is a result of **observation timing**, not proof the producer stopped sending.

### 11.1. What does null mean, and what does it not mean?

`receive(queue, timeout) == null` means **no message was delivered to that call within the observation window**.

It **does not prove**:

- The queue has never had messages.
- No messages will arrive afterward.
- The producer stopped sending.
- There are no unacknowledged messages held by other consumers.
- The broker does not have messages in another queue due to a different routing key/binding.
- The application can consider a business job finished.

In particular, if RabbitMQ Management shows `messages_unacknowledged > 0`, the queue still has deliveries held by other consumers, yet a new poller may not get them immediately.

### 11.2. How "one message per call" affects throughput

A single `receive(...)` call returns at most one message. If each cycle consists of 1 network round trip + processing + pause, a single poller's throughput is bounded by that total cycle time.

Idealized example:

```text
Time per cycle:
  receive message: 10 ms
  business processing: 40 ms
  delay before next cycle: 200 ms

Total: approx. 250 ms/cycle
Ideal throughput: 1 / 0.25 = 4 messages/s/poller

This is only a simplified model, not an actual measurement.
```

Adding more pollers can raise throughput, but also increases concurrency, empty requests, and database pressure. For continuous work, tuning concurrency/prefetch on a listener container is usually cleaner and easier to operate.

## 12. Observing Polling Overhead and Troubleshooting

To decide whether to keep or replace polling, measure instead of guessing.

| Metric | Question to Answer |
|---|---|
| Poll attempts/s | How many times per second does each instance call `receive(...)`? |
| Empty poll ratio | What percentage of attempts return `null`? |
| Poll duration p50/p95/p99 | What is the actual network/broker/wait cost? |
| Messages received/s | Can polling keep up with current workload? |
| Processing duration | How much time is spent in business logic vs. waiting? |
| Queue ready/unacknowledged | Are messages waiting or held by other consumers? |
| Consumer count and churn | How many temporary consumers does timed receive create/destroy? |
| Connections/channels | Are there too many channels or checkout timeout errors? |
| Retry/redelivery/DLQ depth | Are there business errors or potential consumer-side message loss? |
| Publisher confirms/returns | Is the producer sending to the right exchange/routing key? |
| Thread pool utilization | Are too many threads blocked waiting on polls? |

### 12.1. Measurement expectations

For instance, a system showing `emptyPollRatio=99%` across 100 instances polling 10 times per second is a signal to revisit the consumption model or adjust polling cadence. If the queue regularly accumulates a backlog while processing times rise, inspect worker count, handler failures, and downstream bottlenecks.

Do not monitor application CPU alone. The broker may be processing heavy empty-query traffic while app CPU stays low, especially when most time is spent waiting on I/O.

### 12.2. Diagnosing null and timeouts

| Symptom | What to Check |
|---|---|
| Always returns `null` despite producer claiming send | Right queue, vhost, binding, routing key? Did producer receive a `NO_ROUTE` return? |
| Waits 2 seconds normally, yet finishes in a few ms | Message already ready in queue or taken/affected by other state? |
| Waits 2 seconds then returns null | No message received in window; do not jump to blaming broker failure |
| Timed receive slows down under high load | Concurrent calls, consumer churn, network, channel cache |
| Queue ready rises while polling job is slow | Pause interval too long or per-poll throughput too low |
| Queue unacknowledged high while poll returns null | Other consumers are holding deliveries/prefetch |
| Message polled then business logic fails | Check ACK semantics and compensation/retry workflow; do not assume auto-DLQ |
| Listener exists, yet poller sees no messages | Competing consumers: the listener may have consumed them |
| HTTP requests hang for a long time | Negative timeout or overly long positive timeout holding thread pool |
| Heavy polling with no output | Busy loop, wrong queue, no events, broker/routing misconfiguration |

## 13. When to Use Polling and When to Switch to a Listener

**Polling makes sense** when:

- A diagnostic tool or infrequent job only needs to try fetching one message.
- A workflow has an explicit scheduled processing window and data is non-critical enough not to require post-processing ACK guarantees.
- Inspecting a queue in labs, tests, or controlled operational tasks.
- Business requirements deliberately pull a small number of messages at specific moments.

**Use a listener** when:

- Consumers must run 24/7, picking up messages continuously with low latency.
- Receive volume is high or across many instances, where polling creates excessive empty queries.
- Concurrency, prefetch, ACK/NACK, retries, DLQs, and consumer error handling should be framework-managed.
- You want backlog monitoring and autoscaling based on queue depth/processing rate without maintaining polling loops.
- Critical business processing must combine consumer idempotency with database transactions.

Switching from polling to a listener requires no changes to exchanges/queues/bindings if the wire contract stays the same. However, review **acknowledgement mode, retry policy, conversion errors, concurrency, and idempotency** before deploying, as failure semantics can differ.

## 14. Hands-On Exercises

### Exercise 1 — Predicting outcomes

The queue is currently empty. Explain what you expect from these five calls:

```java
receive("orders.polling.lab.q");
receive("orders.polling.lab.q", 0);
receive("orders.polling.lab.q", 500);
receive("orders.polling.lab.q", 5_000);
receive("orders.polling.lab.q", -1);
```

Which calls return immediately, which have bounded waits, and which waits unbounded? Why is `null` not an exception?

### Exercise 2 — Comparing immediate receive vs. waiting

Run the example from Section 6. Call `/lab/poll/now` when the queue is empty, then call `/lab/poll/wait?timeoutMillis=3000` and publish a message from another terminal after about 500 ms. Measure `elapsedMillis` and explain why the waiting call does not necessarily consume the full three seconds.

### Exercise 3 — Empty poll cost

With 40 instances, each calling `receive(queue, 0)` once every 200 ms: if the queue remains empty for one full minute, estimate the number of empty polls in one minute (ignoring round-trip time). If the pause increases to 2 seconds, by what factor does that number drop?

### Exercise 4 — Distinguishing template timeouts

A developer configures `RabbitTemplate.replyTimeout=5000` and is surprised that `receive(queue)` still returns `null` immediately. Analyze the cause and name two proper ways to set the receive timeout.

### Exercise 5 — Timed receive under load

An API receives 300 concurrent requests, each calling `receive(queue, 10_000)`. Propose metrics to track, expected bottlenecks, and how to bound timeouts/thread pools. In what scenarios should that API be replaced with an asynchronous job or listener?

### Exercise 6 — Competing consumers

Run the `listener-mode` profile and the polling endpoint concurrently on the same queue, then publish 10 messages. Will the poller necessarily get exactly five messages? Why not? How should you redesign the topology if you want **both** systems to receive every event?

### Exercise 7 — Handling post-receive failures

A poller receives a message, then fails to write to the database. Can you assume RabbitMQ automatically NACKs and routes the message to a DLQ? Propose how to switch to a listener with post-business ACK, and how to protect idempotency using `eventId`.

### Exercise 8 — Designing a scheduler

Design a polling job running every one second, fetching at most 20 messages, with an execution-time cap, retry/backoff on broker errors, and an `empty_poll_ratio` metric. Explain when this scheduler is still suboptimal compared to a listener container.

### Exercise 9 — Transactional outbox

Order Service commits its database transaction and calls `convertAndSend(...)`, but the connection drops before receiving a publisher confirm. Meanwhile, a poller fetches a message and processes it, yet post-receive processing fails. Point out **two independent risk points** and propose an outbox + consumer idempotency/DLQ to protect the flow.

## 15. References

- [Spring AMQP — Polling Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/polling-consumer.html): `receive` overloads, `receiveAndConvert`, timeouts, and temporary-consumer overhead.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers and asynchronous consumption mechanics.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html): the polling and listener models in Spring AMQP.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledge modes, prefetch, concurrency, and the container's own receive timeout.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): sending messages, publisher confirms/returns, and template APIs.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ configuration and appropriate starters per Boot version.

## 16. Key Takeaways

- **`RabbitTemplate.receive(queue)` defaults to immediate receive:** if no message is ready, it returns `null`; `receive(queue, 0)` behaves identically.
- **A positive timeout is a bounded wait** and returns early if a message arrives. **A negative timeout** can wait indefinitely until a message arrives or an error occurs, easily holding threads too long.
- **`receiveAndConvert(...)`** uses the same receive model while also converting the message body/properties into a Java object.
- **Frequent immediate receives generate many empty queries**; **timed receives create a temporary consumer per receive call and block the waiting thread**. Both options carry costs.
- **`@RabbitListener` is usually better for continuous processing and high load**, because the listener container keeps consumers active and supports concurrency, prefetch, and ACK/retry lifecycles.
- **Multiple consumers on one queue compete**, rather than each receiving a copy. Use separate queues and appropriate bindings when fan-out to multiple systems is required.
- **A poll returning a message does not mean business logic committed**. When post-receive processing fails, you do not automatically get listener-like ACK/NACK, retries, or DLQ routing.
- **Reliability requires multiple layers:** publisher confirms/returns, consumer ACKs, bounded retries, DLQs, idempotency, outboxes, and queue/thread/channel monitoring.

Clearly understanding the difference between **querying immediately**, **waiting for a bounded period**, and **letting the broker push messages to a listener** helps you choose the consumption model that matches the latency, throughput, and data safety your Spring AMQP application truly needs.
