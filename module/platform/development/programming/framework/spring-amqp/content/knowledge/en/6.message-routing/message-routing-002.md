# TopicExchange with Wildcards * and #

## 1. When do you need TopicExchange?

In an asynchronous processing system, producers can emit many types of events such as:

- `orders.created.vn`: a new order created in Vietnam.
- `orders.paid.vn`: an order in Vietnam has been paid.
- `orders.created.us`: a new order created in the US.
- `billing.created.vn`: a billing record created in Vietnam.

If a consumer only cares about one exact event, you can use `DirectExchange`. However, when you need to select **a group of events with a similar naming structure**—for example "all order events" or "all *created* events across business domains"—declaring every individual routing key quickly becomes verbose.

RabbitMQ's **`TopicExchange`** routes messages by **matching a message's routing key against a pattern-based binding key**, where:

- `*` matches **exactly one word**.
- `#` matches **zero, one, or more words**.

Words are separated by dots (`.`). This is an **AMQP 0-9-1/RabbitMQ** routing mechanism supported in Spring AMQP via `TopicExchange`, `BindingBuilder`, `RabbitTemplate`, and `@RabbitListener`.

This lesson belongs to the **Message Routing** chapter of the **SPRING_AMQP** module. The goal is to write and test a multi-queue topology to understand exactly how wildcards behave, rather than merely memorizing definitions. This knowledge helps you design exchanges, queues, and bindings before adding delivery confirmations, retries, dead-lettering, transactions, and observability.

After this lesson, you will be able to:

1. Distinguish between a **routing key** and a **binding key**.
2. Accurately predict which queues receive a message using `*` and `#`.
3. Declare a `TopicExchange` and bindings with Spring AMQP.
4. Send events with `RabbitTemplate`, receive them with `@RabbitListener`, and observe the routing flow.
5. Avoid mistakes like overly broad patterns, wrong segment counts, or misconceptions about reliability.

## 2. Roles of exchange, routing key, and binding key

RabbitMQ executes the routing flow according to this model:

```mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] -->|"Publish<br/>routing key"| E["TopicExchange<br/>app.events.topic"]
    E -->|"binding: orders.*.vn"| Q1["orders.vn.q"]
    E -->|"binding: orders.#"| Q2["orders.audit.q"]
    E -->|"binding: *.created.*"| Q3["created.analytics.q"]
    Q1 --> C1["@RabbitListener<br/>Vietnam"]
    Q2 --> C2["@RabbitListener<br/>Audit"]
    Q3 --> C3["@RabbitListener<br/>Analytics"]
```

Three concepts to separate clearly:

| Concept | Who provides it? | Example | Meaning |
| --- | --- | --- | --- |
| **Routing key** | Passed by the producer when publishing | `orders.created.vn` | A concrete string value attached to a message. |
| **Binding key** | Declared when binding a queue to a topic exchange | `orders.*.vn` | A pattern RabbitMQ uses to decide whether the queue receives the message. |
| **Topic exchange** | Managed by the RabbitMQ broker; Spring can declare it | `app.events.topic` | Matches the routing key against binding keys to choose destination queues. |

Example:

```text
Producer publishes:
  exchange   = app.events.topic
  routingKey = orders.created.vn
  message    = OrderCreated(orderId=101)

RabbitMQ checks bindings:
  orders.*.vn  -> match
  orders.#     -> match
  *.created.*  -> match

Result: all 3 queues receive a copy of the message.
```

One message can go to **multiple queues** if multiple bindings match. Consumers using `@RabbitListener` receive from a **queue**; consumers do not subscribe directly to an exchange.

If **multiple consumers read from the same queue**, they normally **share** the queue's messages. If you want two services to receive every event independently, each service needs its own queue bound to the exchange.

## 3. Exact wildcard rules

RabbitMQ splits routing keys and binding keys into words by dots. For readability and to avoid ambiguity, construct routing keys with **non-empty** words, for example:

```text
<domain>.<event>.<region>
orders .created.vn
orders .paid   .us
billing.created.vn
```

In the example above, `orders.created.vn` consists of **three words**: `orders`, `created`, `vn`.

### 3.1. Wildcard *: exactly one word

`*` substitutes for **one and only one word** at that position.

| Binding key | Routing key | Matches? | Explanation |
| --- | --- | --- | --- |
| `orders.*.vn` | `orders.created.vn` | Yes | `*` stands for `created`. |
| `orders.*.vn` | `orders.paid.vn` | Yes | `*` stands for `paid`. |
| `orders.*.vn` | `orders.created.us` | No | The last segment must be `vn`. |
| `orders.*.vn` | `orders.created.vip.vn` | No | There are four words, while the pattern requires three. |
| `orders.*` | `orders.created` | Yes | One word after `orders`. |
| `orders.*` | `orders` | No | Missing a word. |
| `orders.*` | `orders.created.vn` | No | One extra word. |

Key point: `*` is **not** like the regular expression `.*`. In `TopicExchange`, a single `*` cannot match multiple dot-separated words.

### 3.2. Wildcard #: zero or more words

`#` substitutes for **0, 1, or more words**.

| Binding key | Routing key | Matches? | Explanation |
| --- | --- | --- | --- |
| `orders.#` | `orders` | Yes | `#` matches **0 words**. |
| `orders.#` | `orders.created` | Yes | `#` matches `created`. |
| `orders.#` | `orders.created.vn` | Yes | `#` matches `created.vn`. |
| `orders.#` | `orders.created.vn.priority` | Yes | `#` matches the three trailing words. |
| `orders.#` | `billing.created.vn` | No | The first word must be `orders`. |
| `#.created` | `created` | Yes | `#` matches **0 words** in front. |
| `#.created` | `orders.created` | Yes | `#` matches `orders`. |
| `#.created` | `orders.created.vn` | No | The last word must be `created`. |
| `#.created.#` | `orders.created.vn` | Yes | `created` sits between segments of arbitrary length. |

You can place `#` at the beginning, middle, or end of a binding key. A standalone `#` pattern matches every routing key in the dot-separated word model: it is useful when you need to capture all messages, but it can generate heavy load and is not always necessary.

### 3.3. Comparing * and # with a scenario

Suppose a producer publishes two messages:

```text
A: orders.created
B: orders.created.vn
```

The binding `orders.*` receives only **A**, because there must be exactly one word after `orders`. The binding `orders.#` receives **both A and B**, because the part after `orders` can contain one or more words; it also receives a routing key of just `orders` because `#` allows zero words.

**Note on characters:** `*` and `#` have wildcard semantics in a **topic exchange's binding key**, not as syntax for a producer to request delivery to multiple queues. Producers should emit a **concrete** routing key like `orders.created.vn` and let the broker evaluate binding patterns.

**Casing matters:** matching is case-sensitive; `Orders.Created.VN` will not automatically match `orders.*.vn`. Standardizing on lowercase reduces mistakes.

## 4. Sample routing table before writing code

Let's design one exchange and three queues with different needs:

| Queue | Binding key | Purpose |
| --- | --- | --- |
| `orders.vn.q` | `orders.*.vn` | Receives three-word events starting with `orders` and ending with `vn`. |
| `orders.audit.q` | `orders.#` | Records every routing key in the `orders` domain, even multi-level ones. |
| `created.analytics.q` | `*.created.*` | Analyzes `created` events with exactly three words, regardless of domain and region. |

Now predict the **destination queues**:

| Routing key | `orders.*.vn` | `orders.#` | `*.created.*` |
| --- | :---: | :---: | :---: |
| `orders.created.vn` | ✅ | ✅ | ✅ |
| `orders.paid.us` | ❌ | ✅ | ❌ |
| `orders.created.us` | ❌ | ✅ | ✅ |
| `billing.created.vn` | ❌ | ❌ | ✅ |
| `orders` | ❌ | ✅ | ❌ |
| `orders.created.vn.priority` | ❌ | ✅ | ❌ |
| `catalog.updated.vn` | ❌ | ❌ | ❌ |

This table shows the **expected results** for our test run. Do not move on until you can explain why `orders.created.vn.priority` does not match `orders.*.vn`: that pattern accepts only **three words**, whereas the routing key has **four words**.

If a single queue has **two bindings that both match the same message**, RabbitMQ still routes the message **once to that destination queue**, without creating two copies in the same queue just because multiple bindings overlap. However, when two **different queues** both match, each queue receives its own copy.

## 5. Preparing Spring Boot and RabbitMQ

This example uses Java 17+, Spring Boot with the Spring AMQP starter, and a local running RabbitMQ instance. You can run RabbitMQ with Docker:

```bash
docker run -d --name rabbitmq-topic-demo -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

- `5672`: the AMQP 0-9-1 port used by the Spring AMQP application.
- `15672`: the RabbitMQ Management UI port, available at `http://localhost:15672`.
- `guest/guest`: default credentials suitable for a **local lab** with the default broker; production requires dedicated users and securely managed secrets.

If a broker is already running on port `5672`, you do not need to create a second container. If Spring Boot runs inside another container, set the RabbitMQ host to the Docker network service name instead of the application container's `localhost`.

### 5.1. Dependencies

For Maven, add to `<dependencies>` in your Spring Boot project's `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

For Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

Spring Boot manages dependency versions in projects configured with the standard BOM/parent. `spring-boot-starter-web` is not needed for this example because we automatically send a batch of messages when the application starts.

### 5.2. Connection configuration

Create `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: spring-amqp-topic-demo
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
```

Here, `acknowledge-mode: auto` is **Spring AMQP listener container AUTO**: the framework acknowledges delivery **after the listener method completes successfully**. Do not confuse it with RabbitMQ consumer `autoAck=true`, which acknowledges immediately upon message delivery.

All Java classes in the following sections use the package `com.example.topicdemo`. You can change the package, provided you change it consistently.

## 6. Implementing TopicExchange with Spring AMQP

### 6.1. Declaring TopicExchange, three Queues, and three Bindings

Create `TopicRoutingConfig.java`:

```java
package com.example.topicdemo;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TopicRoutingConfig {

    public static final String EXCHANGE = "app.events.topic";

    public static final String QUEUE_VN = "orders.vn.q";
    public static final String QUEUE_AUDIT = "orders.audit.q";
    public static final String QUEUE_ANALYTICS = "created.analytics.q";

    @Bean
    public TopicExchange topicExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue vietnamOrdersQueue() {
        return QueueBuilder.durable(QUEUE_VN).build();
    }

    @Bean
    public Queue auditOrdersQueue() {
        return QueueBuilder.durable(QUEUE_AUDIT).build();
    }

    @Bean
    public Queue createdAnalyticsQueue() {
        return QueueBuilder.durable(QUEUE_ANALYTICS).build();
    }

    @Bean
    public Binding vietnamOrdersBinding(
            @Qualifier("vietnamOrdersQueue") Queue queue,
            TopicExchange topicExchange) {

        return BindingBuilder.bind(queue)
                .to(topicExchange)
                .with("orders.*.vn");
    }

    @Bean
    public Binding auditOrdersBinding(
            @Qualifier("auditOrdersQueue") Queue queue,
            TopicExchange topicExchange) {

        return BindingBuilder.bind(queue)
                .to(topicExchange)
                .with("orders.#");
    }

    @Bean
    public Binding createdAnalyticsBinding(
            @Qualifier("createdAnalyticsQueue") Queue queue,
            TopicExchange topicExchange) {

        return BindingBuilder.bind(queue)
                .to(topicExchange)
                .with("*.created.*");
    }
}
```

Several details are worth noting:

- `TopicExchange` is the class representing a **topic** exchange in Spring AMQP; the constructor above creates a **durable** and **non-auto-delete** exchange.
- `QueueBuilder.durable(...)` creates a durable queue definition in broker metadata. It is not an end-to-end guarantee that messages can never be lost.
- `BindingBuilder.bind(queue).to(topicExchange).with("...")` specifies the exact **binding key** used for matching.
- `@Qualifier` explicitly selects the target queue because there are **three beans of type `Queue`**; never leave Spring to guess which bean to inject.
- `TopicExchange`, `Queue`, and `Binding` beans describe the topology. Spring Boot with auto-configuration typically provides `RabbitAdmin` to declare them on RabbitMQ when a connection is established; alternatively, topology can be provisioned by infrastructure tools in production.

### 6.2. Producer sending messages with concrete routing keys

Create `TopicEventPublisher.java`:

```java
package com.example.topicdemo;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class TopicEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public TopicEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String routingKey, String payload) {
        rabbitTemplate.convertAndSend(
                TopicRoutingConfig.EXCHANGE,
                routingKey,
                payload
        );

        System.out.printf(
                "[PUBLISH] key=%s payload=%s%n",
                routingKey,
                payload
        );
    }
}
```

The core call:

```java
rabbitTemplate.convertAndSend(
    "app.events.topic",
    "orders.created.vn",
    "orderId=101"
);
```

The producer does **not** send three separate times to three queues. It sends **once** to the exchange; RabbitMQ routes to the queues with matching bindings.

The messages use `String` to keep payload conversion simple. In real business logic, JSON/DTOs can be used, provided serialization and schemas are aligned between publisher and consumer.

**The log line after `convertAndSend` is not a publisher confirm.** It only proves that the publish code finished on the caller side without throwing an exception. To know whether the broker acknowledged the publish or whether the message was unroutable, you must configure publisher confirms/returns accordingly.

### 6.3. Consumers receiving from each queue

Create `TopicEventListeners.java`:

```java
package com.example.topicdemo;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TopicEventListeners {

    @RabbitListener(queues = TopicRoutingConfig.QUEUE_VN)
    public void onVietnamOrders(String payload) {
        System.out.println("[VN] " + payload);
    }

    @RabbitListener(queues = TopicRoutingConfig.QUEUE_AUDIT)
    public void onAllOrders(String payload) {
        System.out.println("[AUDIT] " + payload);
    }

    @RabbitListener(queues = TopicRoutingConfig.QUEUE_ANALYTICS)
    public void onCreatedEvents(String payload) {
        System.out.println("[ANALYTICS] " + payload);
    }
}
```

Each `@RabbitListener` attaches to a **specific queue**. When `orders.created.vn` is published:

- RabbitMQ sends a copy to `orders.vn.q`, handled by `onVietnamOrders`.
- RabbitMQ sends a copy to `orders.audit.q`, handled by `onAllOrders`.
- RabbitMQ sends a copy to `created.analytics.q`, handled by `onCreatedEvents`.

When one listener finishes processing the message in its queue, it **does not delete the copies in other queues**. Each queue has its own delivery and acknowledgement lifecycle.

### 6.4. Running the demo and publishing 7 routing keys

Create `TopicDemoApplication.java`:

```java
package com.example.topicdemo;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class TopicDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(TopicDemoApplication.class, args);
    }

    @Bean
    public ApplicationRunner demoMessages(TopicEventPublisher publisher) {
        return args -> {
            publisher.publish("orders.created.vn", "orderId=101");
            publisher.publish("orders.paid.us", "orderId=102");
            publisher.publish("orders.created.us", "orderId=103");
            publisher.publish("billing.created.vn", "billingId=104");
            publisher.publish("orders", "orders-root-event");
            publisher.publish(
                    "orders.created.vn.priority",
                    "orderId=105"
            );
            publisher.publish("catalog.updated.vn", "catalogId=106");
        };
    }
}
```

`ApplicationRunner` is invoked by Spring Boot after the application context is initialized. Every time you start the application, it publishes **seven new messages**; unroutable messages do not wait around to be processed later.

Note: if a broker already has an exchange/queue **with the same name but a different type or declaration attributes**, RabbitMQ may report `PRECONDITION_FAILED`. In a lab, use distinct names or inspect existing topology before re-running.

## 7. Running and verifying the results

Start the broker first, then run the application in the Maven project directory:

```bash
./mvnw spring-boot:run
```

On Windows PowerShell:

```powershell
.\mvnw.cmd spring-boot:run
```

If there is no Maven Wrapper, use `mvn spring-boot:run` when Maven is installed on your machine.

### 7.1. Predicting which listeners are invoked

| Producer publishes message | VN | AUDIT | ANALYTICS |
| --- | :---: | :---: | :---: |
| `orders.created.vn` (`orderId=101`) | ✅ | ✅ | ✅ |
| `orders.paid.us` (`orderId=102`) | ❌ | ✅ | ❌ |
| `orders.created.us` (`orderId=103`) | ❌ | ✅ | ✅ |
| `billing.created.vn` (`billingId=104`) | ❌ | ❌ | ✅ |
| `orders` (`orders-root-event`) | ❌ | ✅ | ❌ |
| `orders.created.vn.priority` (`orderId=105`) | ❌ | ✅ | ❌ |
| `catalog.updated.vn` (`catalogId=106`) | ❌ | ❌ | ❌ |

Invocation counts when all listeners succeed with no redelivery:

- `[VN]`: **1** time.
- `[AUDIT]`: **5** times.
- `[ANALYTICS]`: **3** times.
- Total message deliveries to queues: **9**, from **6 routed messages** and **1 message matching no queue**.

Having more deliveries **than publish calls** is normal because a single message can be duplicated across multiple queues. In actual logs, lines for `[VN]`, `[AUDIT]`, and `[ANALYTICS]` may interleave because consumers run asynchronously; do not treat console ordering across queues as proof of business ordering.

### 7.2. Inspecting in the RabbitMQ Management UI

Open `http://localhost:15672`, log into your local environment, and inspect:

1. **Exchanges:** find `app.events.topic`; confirm its type is **topic**.
2. **Bindings:** on the exchange page, confirm the binding keys `orders.*.vn`, `orders.#`, and `*.created.*` point to the three queues respectively.
3. **Queues and Streams:** inspect `orders.vn.q`, `orders.audit.q`, `created.analytics.q`, consumer counts, and message rates.
4. **Ready/Unacked:** if listeners process very quickly, backlog counters may all read `0`. Watch delivery/ack rates or listener logs to confirm messages passed through.

When debugging, trace from left to right: **publisher routing key → right exchange name/type → right binding pattern → queue → running listener**.

### 7.3. Testing a single routing key via Management UI

On the `app.events.topic` exchange page, locate the publish message section (depending on UI version) and fill in:

```text
Routing key: orders.cancelled.vn
Payload:     orderId=201
```

Expected behavior:

- Queue `orders.vn.q` receives it because it matches `orders.*.vn`.
- Queue `orders.audit.q` receives it because it matches `orders.#`.
- Queue `created.analytics.q` does **not** receive it because the middle word is `cancelled`, not `created`.

Try `billing.created.us` next: only the **ANALYTICS** listener receives it. This is an easy way to test a wildcard's effect without changing Java code.

## 8. Comparing TopicExchange, DirectExchange, and FanoutExchange

| Scenario | Typically suitable exchange | How routing works |
| --- | --- | --- |
| Route to queues by an exact key like `orders.created` | `DirectExchange` | Routing key equals binding key. |
| Receive **all order events** such as `orders.created.vn`, `orders.paid.us` | `TopicExchange` | Pattern `orders.#`. |
| Receive all three-part events with `created` in the middle | `TopicExchange` | Pattern `*.created.*`. |
| Broadcast every message to all bound queues regardless of routing key | `FanoutExchange` | Ignores routing key for routing decisions. |

With `TopicExchange`, a binding key **without wildcards** such as `orders.created.vn` behaves like an exact key match. That does not change the exchange's type: the broker is still evaluating the message through a **topic exchange**, it is just that the binding pattern contains no wildcard characters.

## 9. Designing a scalable routing key structure

### 9.1. Naming with a contract

You should define the routing key structure **before** writing bindings. One approach is:

```text
<domain>.<event>.<region>
orders.created.vn
orders.paid.us
billing.created.vn
```

Useful guidelines:

- Use lowercase, short words separated by `.` and avoid empty segments.
- Keep segment order consistent across producers.
- Choose segments with stable business meaning (domain, event, region, channel, version).
- Define the exact number of segments, then use `*` when you need **exactly one segment** or `#` when you truly need **multiple levels**.
- Avoid putting high-cardinality values like user ID or order ID into the key if they are not used for routing; such data usually belongs in the message body/headers.
- When changing a routing key schema, review all existing bindings before publishing so active consumers do not stop receiving messages.

For example, if you change from three segments to four segments:

```text
Before: orders.created.vn
After:  orders.created.vn.v2
```

The binding `orders.*.vn` **no longer matches**, while `orders.#` still matches. Choose a versioning strategy carefully: changing segment positions or counts is not just naming—it is a **change to the routing contract**.

### 9.2. Overly broad vs. overly narrow patterns

- Binding `#` can flood a queue with high volume from every domain; use it only when you truly need all events.
- Binding `orders.#` is convenient for auditing, but may pull in new events that the audit consumer does not yet know how to handle.
- Binding `orders.*.vn` becomes too narrow if the business introduces extra segments like `orders.created.vn.priority`.
- Binding `#.created.#` is flexible, but can match unexpectedly if the word `created` appears in another position.

Choose bindings according to an **explicit event contract**. Do not use `#` as a quick fix for every routing bug without knowing where the data will flow.

## 10. TopicExchange and reliability: two separate concerns

Wildcards decide **which queues a message is placed into**. After routing, the system must still answer: did the publish reach the broker, did the message enter a queue, did the consumer process it successfully, and could there be redeliveries or duplicates?

| Situation | What does TopicExchange do? | Additional handling needed in app/infra |
| --- | --- | --- |
| Routing key matches no binding | No destination queue; message may be dropped by default behavior. | Use `mandatory` + publisher returns, or an alternate exchange to handle unroutable messages. |
| Broker confirms publish receipt | Exchange applies patterns and routes according to current topology. | Enable **publisher confirms** to track publish acknowledgements; confirms do not verify consumer business logic. |
| One event matches three queues | Each queue receives a separate copy. | Each consumer handles errors/ACKs independently; do not assume one consumer succeeding means all succeeded. |
| Consumer throws an exception | TopicExchange does not control listener retries. | Choose acknowledgement mode, requeue behavior, bounded retries, and dead-letter queues. |
| Broker/consumer loses connection | Wildcard patterns do not guarantee once-only delivery. | Design **idempotent** consumers, control redelivery and duplicate notifications. |
| Producer writes DB and publishes event | Exchange only routes messages once published. | Consider transactional outbox or data-consistency patterns; do not assume a Spring DB transaction spans the broker. |
| Backlog grows after a broad binding | A new binding may route high message volume into a queue. | Monitor queue depth, publish/deliver/ack rates, latency, and consumer capacity. |

Example configuration to enable publish observability in Spring Boot (still requires implementing callbacks/result handling to take effect):

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Distinguish the two signals:**

- **Publisher confirm**: the broker confirms the publish was processed under the confirm mechanism.
- **Publisher return**: notification that a message was **unroutable** to any queue when return conditions are met, typically publishing with `mandatory`.

A publish can be confirmed by the broker and still have no destination queue. In the `catalog.updated.vn` example, pay special attention to this if you want to alert when callers send invalid routing keys.

**Consumer acknowledgement** is a third mechanism: in Spring listener container's `AUTO` mode, the framework sends an ACK after the listener finishes successfully. A message may be redelivered by the broker if the consumer disconnects before ACKing; therefore, design side effects like database writes and sending emails so duplicate executions are safe.

## 11. Reinforcement exercises

### Exercise 1 — Predict before running

Add binding `orders.*.priority` to a queue `priority.q`. Mark which routing keys can enter this queue:

| Routing key | Matches `orders.*.priority`? |
| --- | :---: |
| `orders.created.priority` | ✅ |
| `orders.paid.priority` | ✅ |
| `orders.created.vn.priority` | ❌ |
| `orders.priority` | ❌ |
| `orders.created.us` | ❌ |

Explanation: the binding requires **three words**, with `orders` first, `priority` last, and **exactly one word** in the middle.

### Exercise 2 — Replacing * with #

Change the binding `orders.*.vn` to `orders.#` on queue `orders.vn.q`, then publish:

```text
orders.created.vn
orders.paid.us
orders
orders.created.vn.priority
```

Then queue `orders.vn.q` **receives all four messages**. The new pattern no longer restricts to region `vn`. This demonstrates how changing a wildcard can cause a consumer to receive data **outside its business scope** even without any technical error.

After testing, restore the original binding. On a broker that still holds the old binding, you must **remove the old binding** if operating manually; simply adding the new binding can leave both active at the same time.

### Exercise 3 — Designing for multiple independent consumers

An event `orders.created.vn` needs:

- Email Service to send an email.
- Audit Service to write an audit log.
- Analytics Service to record statistics.

Should the three services all read from `orders.events.q`? If you want **each service to receive the event**, create **three separate queues** and bind them to the same topic exchange according to each service's event scope. That way, an outage or processing delay in one consumer does not directly lose copies of the event for the other two consumers.

### Exercise 4 — Checking unroutable messages

Publish `catalog.updated.vn` with the original topology: no binding matches. Enable returns and inspect the callback in advanced lessons. Explain why "`convertAndSend` did not throw an exception" is not enough to conclude that the message reached the intended queue.

## 12. Common mistakes and how to check them

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Send `orders.created.vn`, but listener receives nothing | Wrong exchange, vhost, binding, or queue; consumer not running. | Inspect exchange → binding → queue → consumers in the RabbitMQ Management UI. |
| `orders.*` does not receive `orders.created.vn` | `*` matches **one** word only, but there are two words after `orders`. | Use `orders.#` if you want to match any trailing length. |
| `orders.#` also receives `orders` | `#` allows **0 words**. | If at least one word is required, design a different binding or validate the schema in the consumer. |
| Queue receives more than expected | Binding uses an overly broad `#`, or queue still has old bindings. | Inspect all bindings on the queue and remove redundant bindings. |
| Publisher logs success, yet no queue receives it | Routing key did not match and returns/mandatory are not enabled. | Check against the pattern table, then configure returns/mandatory or an alternate exchange. |
| `PRECONDITION_FAILED` when declaring topology | Exchange with same name has different type, or queue has different arguments. | Align broker attributes and code; use distinct names for a new lab if needed. |
| Error injecting `Queue` or `Binding` fails to initialize | Multiple `Queue` beans exist without disambiguation. | Use `@Qualifier` for each queue when declaring bindings. |
| Same event is processed multiple times in one service | Consumer redelivery, retry configuration, duplicate publishes, or listener reading multiple queues. | Check message ID, publish counts, and ACKs; protect side effects with idempotency. |
| Logs do not appear in the result table's order | The three consumers run asynchronously. | Check the **set and count** of messages received by each queue, rather than expecting log order across queues. |

## 13. Summary and references

**TopicExchange** lets RabbitMQ select one or more destination queues by matching a **concrete routing key** against **wildcard binding keys**:

```text
*  = exactly one word
#  = zero, one, or more words
.  = word separator

orders.*.vn  matches orders.created.vn
orders.#     matches orders and orders.created.vn.priority
*.created.*  matches billing.created.vn
```

In Spring AMQP, you declare `TopicExchange`, `Queue`, and `Binding` via beans and `BindingBuilder`, publish with `RabbitTemplate.convertAndSend(...)`, and consume via `@RabbitListener(queues = "...")`.

**Wildcards only solve routing.** When moving an architecture into production, you must also configure and verify publisher confirms/returns, acknowledgements, retries, dead-lettering, idempotency, queue durability, and observability.

Official documentation for further reference:

- [RabbitMQ — Exchanges, topic routing, and bindings](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Topics Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
