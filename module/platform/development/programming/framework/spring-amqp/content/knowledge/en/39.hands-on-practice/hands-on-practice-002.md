# Comparing Direct, Topic, Fanout, and Headers Exchanges

> **Chapter:** Hands-On Practice  
> **Stack:** Spring AMQP, RabbitMQ AMQP 0-9-1, Spring Boot, `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings.  
> **Format:** A hands-on lab with runnable Java examples against a broker, routing predictions before publishing, integration tests, and diagnostics for unrouted messages.

## 1. Problem Statement and Expected Outcomes

You are building services for order processing, notifications, and documents. A producer uses `RabbitTemplate` to publish messages to RabbitMQ; multiple other applications use `@RabbitListener` to handle them. The exact same `convertAndSend(exchange, routingKey, payload)` call can produce **zero copies, one copy, or multiple copies in different queues**. This is determined by the **exchange type and bindings**, not by the producer's Java method name.

In this lesson, we configure and compare four exchange types:

| Exchange Type | Matching Condition to Route a Message to a Queue | Example Use Case |
| --- | --- | --- |
| **Direct** | Routing key **equals** the binding key | `order.created`, `payment.failed` |
| **Topic** | Routing key matches a multi-segment pattern (`*` / `#`) | `orders.eu.created`, `orders.critical` |
| **Fanout** | Any queue bound to the exchange receives a copy; routing key is ignored | Audit + email notification both receiving the same event |
| **Headers** | Message headers satisfy `x-match=all` or `x-match=any` | `docType=invoice` and `format=pdf` |

**After this lesson, you should be able to:** trace a message's path, declare complete `Exchange`/`Queue`/`Binding` definitions, write producers for each exchange type, predict the receiving queues, run tests against a real RabbitMQ broker, handle `mandatory` returns/confirms, and distinguish unroutable messages from consumer retries/DLQs.

### 1.1. Core Rules

```mermaid
flowchart LR
    P["Producer / RabbitTemplate"] -->|"Exchange name + routing key + headers"| E{"Exchange"}
    E -->|"Binding 1"| Q1[("Queue A")]
    E -->|"Binding 2"| Q2[("Queue B")]
    E -.->|"No matching binding"| U["Unroutable"]
    Q1 --> C1["@RabbitListener A"]
    Q2 --> C2["@RabbitListener B"]
```

- **Exchange** receives publishes and makes routing decisions based on its type.
- **Binding** connects an exchange to a queue with a filtering rule. One exchange can bind to many queues; one queue can bind to many exchanges or multiple routing keys.
- **Queue** holds deliveries for consumers. **Multiple consumers on the same queue** normally act as competing consumers: there is no broadcast to each consumer.
- **Fanout to two queues** produces two copies in two queues. If **one queue has multiple matching bindings**, RabbitMQ still routes only **one copy of each publish to that queue**.
- **Publisher confirm**, **consumer acknowledgement**, and **database commit** are distinct boundaries; exchange types do not provide exactly-once delivery on their own.

## 2. Preparing the Environment

### 2.1. Version Scope and Dependencies

Examples use **Java 21, Spring Boot 4.x, and Spring AMQP over AMQP 0-9-1**. In Spring Boot 4.x, the starter for RabbitMQ 0-9-1 is `spring-boot-starter-rabbitmq`. If your project uses Spring Boot 3.x, choose `spring-boot-starter-amqp`; do not confuse Boot 4.x's `spring-boot-starter-amqp` (generic AMQP 1.0) with the APIs in this lesson.

In a Gradle project already configured with the Spring Boot 4.x plugin/BOM:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    // With Testcontainers 2.x managed by the BOM.
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'
    testImplementation 'org.testcontainers:testcontainers-rabbitmq'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

If a Boot 3.x project uses Testcontainers 1.x via its BOM, use the matching Testcontainers 1.x artifacts and imports instead of mixing them with the 2.x examples below. You do not need to write every dependency from scratch if Spring Initializr already generated the build.

### 2.2. Local RabbitMQ (Lab Only)

```bash
docker run --rm --name rabbit-routing-lab \
  -p 5672:5672 -p 15672:15672 \
  -e RABBITMQ_DEFAULT_USER=lab \
  -e RABBITMQ_DEFAULT_PASS=lab-only \
  rabbitmq:4.1-management
```

Log in to the Management UI at `http://localhost:15672` with `lab` / `lab-only`. Port `5672` is for AMQP 0-9-1; port `15672` is for HTTP management. These credentials are **for lab use only**: never expose the management port to the Internet or share a default admin user in production. For Kubernetes/cloud, use proper vhosts, secrets, TLS/mTLS, and ACLs.

`application.yml` for local runs:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab-only
    virtual-host: /
  main:
    web-application-type: none
```

`web-application-type: none` does not disable RabbitMQ listeners; the lab application simply does not need an HTTP server. Testcontainers will override `spring.rabbitmq.host/port` with the container host and mapped port.

### 2.3. Main Class

Place the example classes in the same package or a subpackage of `RoutingLabApplication` so Spring component scanning discovers them:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RoutingLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(RoutingLabApplication.class, args);
    }
}
```

## 3. Defining One Topology to Test All Four Exchanges

To keep tests deterministic, this lesson separates **probe queues** read by tests via `RabbitTemplate.receiveAndConvert()` from **demo listener queues** (consumed by `@RabbitListener`). Never let a continuously running listener and test polling compete on the same queue.

### 3.1. Topology Diagram

```mermaid
flowchart TB
    subgraph D["Direct: lab.direct"]
      DX["lab.direct"] -->|"order.created"| D1["lab.direct.orders"]
      DX -->|"order.created"| D3["lab.direct.listener"]
      DX -->|"order.failed / payment.failed"| D2["lab.direct.alerts"]
    end
    subgraph T["Topic: lab.topic"]
      TX["lab.topic"] -->|"orders.*"| T1["lab.topic.short"]
      TX -->|"orders.# AND orders.created"| T2["lab.topic.family"]
      TX -->|"#.critical"| T3["lab.topic.critical"]
    end
    subgraph F["Fanout: lab.fanout"]
      FX["lab.fanout"] --> FA["lab.fanout.audit"]
      FX --> FN["lab.fanout.notify"]
    end
    subgraph H["Headers: lab.headers"]
      HX["lab.headers"] -->|"all: invoice AND pdf"| HI["lab.headers.invoicePdf"]
      HX -->|"any: image OR png"| HM["lab.headers.media"]
    end
```

### 3.2. Java Declaration with `Declarables`

`Declarables` holds exchanges, queues, and bindings. When `RabbitAdmin` is present, Spring AMQP declares the topology on the broker upon connecting if the runtime user has permission. Lab queues/exchanges use fixed durable names for easy inspection in the UI; never share namespaces with real applications.

```java
import java.util.Map;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.HeadersExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RoutingLabTopology {
    public static final String DIRECT = "lab.direct";
    public static final String TOPIC = "lab.topic";
    public static final String FANOUT = "lab.fanout";
    public static final String HEADERS = "lab.headers";

    public static final String D_ORDERS = "lab.direct.orders";
    public static final String D_ALERTS = "lab.direct.alerts";
    public static final String D_LISTENER = "lab.direct.listener";
    public static final String T_SHORT = "lab.topic.short";
    public static final String T_FAMILY = "lab.topic.family";
    public static final String T_CRITICAL = "lab.topic.critical";
    public static final String F_AUDIT = "lab.fanout.audit";
    public static final String F_NOTIFY = "lab.fanout.notify";
    public static final String H_INVOICE_PDF = "lab.headers.invoicePdf";
    public static final String H_MEDIA = "lab.headers.media";

    @Bean
    Declarables routingLabDeclarables() {
        var direct = new DirectExchange(DIRECT);
        var topic = new TopicExchange(TOPIC);
        var fanout = new FanoutExchange(FANOUT);
        var headers = new HeadersExchange(HEADERS);

        Queue dOrders = QueueBuilder.durable(D_ORDERS).build();
        Queue dAlerts = QueueBuilder.durable(D_ALERTS).build();
        Queue dListener = QueueBuilder.durable(D_LISTENER).build();
        Queue tShort = QueueBuilder.durable(T_SHORT).build();
        Queue tFamily = QueueBuilder.durable(T_FAMILY).build();
        Queue tCritical = QueueBuilder.durable(T_CRITICAL).build();
        Queue fAudit = QueueBuilder.durable(F_AUDIT).build();
        Queue fNotify = QueueBuilder.durable(F_NOTIFY).build();
        Queue hInvoicePdf = QueueBuilder.durable(H_INVOICE_PDF).build();
        Queue hMedia = QueueBuilder.durable(H_MEDIA).build();

        return new Declarables(
                direct, topic, fanout, headers,
                dOrders, dAlerts, dListener,
                tShort, tFamily, tCritical,
                fAudit, fNotify, hInvoicePdf, hMedia,

                // DIRECT: exact routing key; one queue can have multiple keys.
                BindingBuilder.bind(dOrders).to(direct).with("order.created"),
                BindingBuilder.bind(dListener).to(direct).with("order.created"),
                BindingBuilder.bind(dAlerts).to(direct).with("order.failed"),
                BindingBuilder.bind(dAlerts).to(direct).with("payment.failed"),

                // TOPIC: '*' matches one segment; '#' matches zero or more segments.
                BindingBuilder.bind(tShort).to(topic).with("orders.*"),
                BindingBuilder.bind(tFamily).to(topic).with("orders.#"),
                BindingBuilder.bind(tFamily).to(topic).with("orders.created"),
                BindingBuilder.bind(tCritical).to(topic).with("#.critical"),

                // FANOUT: no binding key required.
                BindingBuilder.bind(fAudit).to(fanout),
                BindingBuilder.bind(fNotify).to(fanout),

                // HEADERS: x-match=all and x-match=any.
                BindingBuilder.bind(hInvoicePdf).to(headers)
                        .whereAll(Map.of(
                                "docType", "invoice",
                                "format", "pdf")).match(),
                BindingBuilder.bind(hMedia).to(headers)
                        .whereAny(Map.of(
                                "docType", "image",
                                "format", "png")).match()
        );
    }
}
```

**Key Observations:**

- `DirectExchange`, `TopicExchange`, `FanoutExchange`, and `HeadersExchange` only change the **routing rule**, not how messages are sent with `RabbitTemplate`.
- Queue `lab.topic.family` has **two bindings** matching `orders.created`: `orders.#` and `orders.created`. RabbitMQ **does not duplicate messages in the same queue** just because two bindings match.
- `whereAll(Map...).match()` and `whereAny(Map...).match()` create **binding arguments** with `x-match=all|any`; the publisher does not need to add an `x-match` header.
- In real deployments using `RabbitAdmin`, the app needs `configure` permission or the platform team must **pre-provision the topology**. Existing queues/exchanges with differing types/arguments cause `PRECONDITION_FAILED`; never redeclare to change types in production.

### 3.3. Verifying in the Management UI

Open **Exchanges**, find `lab.direct`, `lab.topic`, `lab.fanout`, `lab.headers`, open each exchange, and inspect its bindings list. In **Queues and Streams**, filter for `lab.*` and observe `Ready`/`Unacked`. If resources are missing, verify the broker host, vhost, user, `configure` permissions, and `RabbitAdmin` declaration before sending messages.

## 4. Writing One Producer for All Four Exchanges

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class RoutingLabPublisher {
    private final RabbitTemplate template;

    public RoutingLabPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void direct(String routingKey, String payload) {
        template.convertAndSend(RoutingLabTopology.DIRECT,
                routingKey, payload);
    }

    public void topic(String routingKey, String payload) {
        template.convertAndSend(RoutingLabTopology.TOPIC,
                routingKey, payload);
    }

    public void fanout(String ignoredRoutingKey, String payload) {
        template.convertAndSend(RoutingLabTopology.FANOUT,
                ignoredRoutingKey, payload);
    }

    public void headers(String ignoredRoutingKey, String payload,
                        String docType, String format) {
        template.convertAndSend(RoutingLabTopology.HEADERS,
                ignoredRoutingKey, payload,
                message -> {
                    message.getMessageProperties()
                            .setHeader("docType", docType);
                    message.getMessageProperties()
                            .setHeader("format", format);
                    return message;
                });
    }
}
```

With `headers(...)`, `docType` and `format` are **actual message headers**. Putting those two strings into the payload without a `MessagePostProcessor` will **not** make a headers exchange route properly.

### 4.1. Publishing a Batch for Manual Observation

Run the runner only when the `demo` profile is active so test runs do not emit extra messages automatically:

```java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("demo")
public class RoutingScenarioRunner implements ApplicationRunner {
    private final RoutingLabPublisher publisher;

    public RoutingScenarioRunner(RoutingLabPublisher publisher) {
        this.publisher = publisher;
    }

    @Override
    public void run(ApplicationArguments args) {
        publisher.direct("order.created", "D-demo-created");
        publisher.direct("payment.failed", "D-demo-failed");
        publisher.topic("orders.created", "T-demo-created");
        publisher.topic("orders.eu.critical", "T-demo-critical");
        publisher.fanout("ignored", "F-demo-broadcast");
        publisher.headers("ignored", "H-demo-invoice", "invoice", "pdf");
        publisher.headers("ignored", "H-demo-image", "image", "png");
    }
}
```

Run the app with the `demo` profile (e.g., `./gradlew bootRun --args='--spring.profiles.active=demo'` on a supporting shell) and inspect message counts in the RabbitMQ UI. Each run **appends** messages to durable queues, so distinguish old and new messages; never purge queues outside the lab scope.

## 5. Direct Exchange — Exact Character-for-Character Match

In `lab.direct`, binding keys are:

- `lab.direct.orders` → `order.created`.
- `lab.direct.listener` → `order.created`.
- `lab.direct.alerts` → `order.failed` **or** `payment.failed`.

| Publish Routing Key | Payload | Receiving Queues |
| --- | --- | --- |
| `order.created` | D1 | `lab.direct.orders`, `lab.direct.listener` |
| `order.failed` | D2 | `lab.direct.alerts` |
| `payment.failed` | D3 | `lab.direct.alerts` |
| `order.paid` | D4 | **No queue**, because no binding exists |
| `ORDER.CREATED` | D5 | **No queue**, case mismatch |

```java
publisher.direct("order.created", "D1");
publisher.direct("order.failed", "D2");
publisher.direct("payment.failed", "D3");
publisher.direct("order.paid", "D4"); // Unroutable in this topology.
```

**Direct does not mean a single queue.** If two queues share binding key `order.created`, both receive a copy. If one queue has multiple bindings (`order.failed` and `payment.failed`), each matching key routes into **that same queue**. Dots in `order.created` on a direct exchange do **not** signify wildcards or hierarchy; it is an exact-match string.

**Default exchange:** RabbitMQ has a special direct exchange named `""` (empty string). Every new queue is automatically bound by the broker to the default exchange with a routing key equal to the **queue name**. Calling `rabbitTemplate.convertAndSend("", "lab.direct.orders", "message")` sends straight to that queue **bypassing** `lab.direct` and without testing your custom bindings. Do not use the default exchange as a substitute for lab routing tests.

## 6. Topic Exchange — Distinguishing `*` and `#`

Topic routing keys consist of segments separated by `.`:

- `*` matches **exactly one segment**. `orders.*` matches `orders.created` but not `orders.eu.created`.
- `#` matches **zero or more segments**. `orders.#` matches `orders`, `orders.created`, `orders.eu.created`.
- Literal segments such as `orders`, `created`, `critical` must match exactly and are case-sensitive.

Bindings:

- `lab.topic.short` ← `orders.*`.
- `lab.topic.family` ← `orders.#` **and** `orders.created`.
- `lab.topic.critical` ← `#.critical`.

| Routing Key | `orders.*` | `orders.#` | `#.critical` | Receiving Queues |
| --- | :---: | :---: | :---: | --- |
| `orders.created` | ✓ | ✓ | ✗ | short, family |
| `orders.eu.created` | ✗ | ✓ | ✗ | family |
| `payments.critical` | ✗ | ✗ | ✓ | critical |
| `orders.eu.critical` | ✗ | ✓ | ✓ | family, critical |
| `orders` | ✗ | ✓ | ✗ | family |
| `orders.critical` | ✓ | ✓ | ✓ | short, family, critical |
| `created` | ✗ | ✗ | ✗ | No queue |

`short/family/critical` are shorthand for the queues prefixed with `lab.topic.`. Message `orders.created` matches **two bindings of family**, yet `lab.topic.family` still receives **one copy**. This differs from three distinct queues matching `orders.critical`: in that case all three queues receive a copy.

```mermaid
flowchart LR
    P["orders.critical"] --> E{"Topic exchange"}
    E -->|"orders.*"| A["topic.short"]
    E -->|"orders.#"| B["topic.family"]
    E -->|"#.critical"| C["topic.critical"]
```

### 6.1. Commonly Confused Keys

1. **Does `orders.*` match `orders.eu.created`?** No, because after `orders.` there are **two** segments.
2. **Does `orders.#` match `orders`?** Yes, because `#` allows **0 segments**.
3. **Does `#.critical` match `critical`?** Yes, because `#` can match **0 leading segments**.
4. **Can `orders*` replace `orders.#`?** No; `*` in topic routing is a wildcard for an **entire word/segment**, not a character-level regex/glob on `orders`.

### 6.2. Publishing to Verify the Table

```java
publisher.topic("orders.created", "T1");
publisher.topic("orders.eu.created", "T2");
publisher.topic("payments.critical", "T3");
publisher.topic("orders.eu.critical", "T4");
publisher.topic("orders", "T5");
publisher.topic("orders.critical", "T6");
```

Starting with empty queues and no consumers:

- `lab.topic.short`: **T1, T6** (2 messages).
- `lab.topic.family`: **T1, T2, T4, T5, T6** (5 messages).
- `lab.topic.critical`: **T3, T4, T6** (3 messages).

If you want a topic exchange to match every routing key, use binding `#`; however, a fanout exchange usually expresses **broadcast** intent more clearly and simply.

## 7. Fanout Exchange — Broadcast Ignoring Routing Keys

`lab.fanout` is bound to **two independent queues**, `lab.fanout.audit` and `lab.fanout.notify`:

```java
publisher.fanout("", "F1");
publisher.fanout("routing.key.is.ignored", "F2");
```

| Queue | Messages Received |
| --- | --- |
| `lab.fanout.audit` | F1, F2 |
| `lab.fanout.notify` | F1, F2 |

In both publishes, changing the routing key **does not change routing results**. If a third queue is added later with a fanout binding, it receives messages **from the moment the binding takes effect onward**; fanout does not replay messages published before the queue was bound.

```text
                           +--> queue audit  --> consumer audit
fanout exchange -- copies -|
                           +--> queue notify --> consumer notify
```

**Fanout is not round-robin.** If you have two `@RabbitListener`s consuming **the same audit queue**, those two listeners are competing consumers; the broker does not deliver one audit message to **both**. If two independent capabilities need the event, create **two queues** and bind each to the fanout exchange.

Fanout fits audit logs, notifications, cache invalidation, or event broadcasts. It is not suitable when you just want one worker in a pool to pick up a job (a single queue + competing consumers fits better).

## 8. Headers Exchange — Matching `all` and `any` Conditions

A headers exchange **ignores the routing key**. RabbitMQ evaluates attributes in `MessageProperties.headers` against **binding arguments**:

| Queue | Binding Configuration |
| --- | --- |
| `lab.headers.invoicePdf` | `x-match=all`, `docType=invoice`, `format=pdf` |
| `lab.headers.media` | `x-match=any`, `docType=image`, `format=png` |

`all` means **every pair** must match (AND); `any` means **at least one pair** must match (OR). This parameter lives on the **binding** (created by `whereAll(...).match()`/`whereAny(...).match()`), **not** as a header added by the publisher per message to choose the mode.

| Published Headers | Routing Key | Invoice PDF (`all`) | Media (`any`) |
| --- | --- | :---: | :---: |
| `invoice`, `pdf` | `ignored` | ✓ | ✗ |
| `image`, `pdf` | `anything` | ✗ | ✓ |
| `invoice`, `png` | `ignored.again` | ✗ | ✓ |
| `image`, `png` | `whatever` | ✗ | ✓ |
| `invoice`, `PDF` | `ignored` | ✗ | ✗ |
| `invoice`, missing `format` | `ignored` | ✗ | ✗ |

```java
publisher.headers("ignored", "H1", "invoice", "pdf");
publisher.headers("anything", "H2", "image", "pdf");
publisher.headers("ignored.again", "H3", "invoice", "png");
publisher.headers("whatever", "H4", "image", "png");
publisher.headers("ignored", "H5", "invoice", "PDF");
```

Expected: `lab.headers.invoicePdf` holds **H1**; `lab.headers.media` holds **H2, H3, H4**; H5 enters no queue. H4 matches **both** `any` conditions on **the same queue** yet still produces only **one copy**.

### 8.1. Common Mistakes

- **Changing the routing key without changing headers**: will not affect routing on a headers exchange.
- **Putting headers inside the JSON payload instead of message properties**: the exchange does not parse the JSON body to look up `docType`.
- **Case sensitivity**: `PDF` differs from `pdf`; `doctype` differs from `docType`.
- **Value type mismatch**: an integer header `1` is not equivalent to String `"1"` in an AMQP field table.
- **Omitting a header in `all`**: missing any required condition fails the match.
- **Assuming `x-match` must be in message headers**: it is a **binding argument**, not a control property on the message.

In RabbitMQ, `x-match=all|any` ignores special headers prefixed with `x-` when evaluating conditions; `all-with-x`/`any-with-x` variants include them. This lab only uses business keys `docType` and `format` and does not match on `x-...` headers.

### 8.2. Should You Use Headers Instead of Topic?

**Topic** fits hierarchical keys like `orders.eu.created` and subscriptions like `orders.#`. **Headers** fits scenarios requiring combinations of **independent metadata dimensions** (e.g., `docType=invoice AND format=pdf`). Do not pick headers just for "flexibility": binding arguments, value types, and authorization/validation become harder to control. Message headers supplied by a publisher **cannot substitute for authentication/authorization**.

## 9. Using `@RabbitListener` After Broker Routing

A common misconception in Spring AMQP: `@RabbitListener` normally registers a consumer on a **queue**—it does not become a "direct listener", "topic listener", or "headers listener". The exchange has already routed the message **into a queue** before the listener handles it.

We create a listener that only consumes `lab.direct.listener` — a **different queue** from `lab.direct.orders` sharing the `order.created` binding key. To avoid interfering with polling tests in Section 10, the bean is enabled only in profile `demo-listener`:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("demo-listener")
public class OrderCreatedDemoListener {
    private static final Logger LOG =
            LoggerFactory.getLogger(OrderCreatedDemoListener.class);

    @RabbitListener(id = "lab-order-created",
            queues = RoutingLabTopology.D_LISTENER)
    public void onCreated(String payload) {
        LOG.info("Received demo order event: {}", payload);
    }
}
```

When running both profiles `demo,demo-listener`, the runner publishes `D-demo-created`; the listener logs it and RabbitMQ removes the delivery from the **listener queue** after the container ACKs. **Queue `lab.direct.orders` keeps its own copy** if no consumer reads it. This demonstrates:

1. An exchange routes to multiple queues; each queue has an independent lifecycle.
2. A listener ACK affects only the delivery on the queue it consumes from.
3. If another `@RabbitListener` consumes **the same `lab.direct.listener` queue**, the two listeners are **competing consumers**; they do not both receive every message.
4. A listener throwing an exception can trigger redelivery/requeue per the container retry policy; **redelivery** does not mean the exchange re-routes a fresh publish.

Never log full sensitive message bodies or headers in production. In the lab, payloads are just dummy strings.

## 10. Integration Tests: Proving Routing on Real RabbitMQ

**Mocking `RabbitTemplate` is insufficient** here: it only verifies that Java called the right exchange/key without running the broker's routing algorithm. `TestRabbitTemplate` in `spring-rabbit-test` also tests listeners **without a broker**, so it cannot replace testing direct/topic/fanout/headers **on a real RabbitMQ broker**.

We use JUnit 5 and Testcontainers 2.x. The test starts an isolated RabbitMQ container, Spring Boot declares the topology from `Declarables`, and the test uses `RabbitTemplate.receiveAndConvert(queueName, timeoutMillis)` to check messages in **each probe queue**.

### 10.1. Isolation and Execution Conditions

- Tests assume profiles `demo` and `demo-listener` are **disabled**: the runner does not auto-publish and the listener does not drain queues.
- All `lab.*` queues live strictly inside the **dedicated Testcontainers broker for the suite**. Before each test, purge the lab queues to clear prior test residue. **Never purge shared or production queues.**
- In this test class, there is a single publisher, no competing consumers, no priority queues, and no retries, making payload order assertions per **individual queue** deterministic.
- In CI, Testcontainers requires a Docker/Podman runtime; if unavailable, the test must fail as an **environment failure** rather than marking messaging tests as passed via skipping.
- Moving from Testcontainers 1.x to 2.x changes the `RabbitMQContainer` package. The snippet below uses `org.testcontainers.rabbitmq.RabbitMQContainer` from **2.x**.

### 10.2. Complete Integration Test Class

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class FourExchangeRoutingIT {

    @Container
    static final RabbitMQContainer BROKER = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"))
            .withEnv("RABBITMQ_DEFAULT_USER", "lab")
            .withEnv("RABBITMQ_DEFAULT_PASS", "lab-only");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", BROKER::getHost);
        registry.add("spring.rabbitmq.port", BROKER::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> "lab");
        registry.add("spring.rabbitmq.password", () -> "lab-only");
    }

    @Autowired
    RabbitTemplate template;

    @Autowired
    RoutingLabPublisher publisher;

    @Autowired
    AmqpAdmin admin;

    @BeforeEach
    void resetLabQueues() {
        // ONLY safe because the broker is an isolated test container.
        for (String queue : List.of(
                RoutingLabTopology.D_ORDERS,
                RoutingLabTopology.D_ALERTS,
                RoutingLabTopology.D_LISTENER,
                RoutingLabTopology.T_SHORT,
                RoutingLabTopology.T_FAMILY,
                RoutingLabTopology.T_CRITICAL,
                RoutingLabTopology.F_AUDIT,
                RoutingLabTopology.F_NOTIFY,
                RoutingLabTopology.H_INVOICE_PDF,
                RoutingLabTopology.H_MEDIA)) {
            admin.purgeQueue(queue, false);
        }
    }

    private List<String> receiveExactly(String queueName, int count) {
        List<String> received = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            Object value = template.receiveAndConvert(queueName, 3_000L);
            assertThat(value)
                    .as("Missing message %s on queue %s", i, queueName)
                    .isNotNull();
            received.add(value.toString());
        }
        // In this lab with one publisher and no competing consumers,
        // this check suffices to observe the queue is empty after expected messages.
        assertThat(template.receiveAndConvert(queueName, 200L))
                .as("Unexpected extra message on %s", queueName)
                .isNull();
        return received;
    }

    @Test
    void directUsesExactRoutingKeys() {
        publisher.direct("order.created", "D1");
        publisher.direct("order.failed", "D2");
        publisher.direct("payment.failed", "D3");
        publisher.direct("order.paid", "D4");  // No matching binding.

        assertThat(receiveExactly(RoutingLabTopology.D_ORDERS, 1))
                .containsExactly("D1");
        assertThat(receiveExactly(RoutingLabTopology.D_ALERTS, 2))
                .containsExactly("D2", "D3");
        // Two different queues both bound to order.created.
        assertThat(receiveExactly(RoutingLabTopology.D_LISTENER, 1))
                .containsExactly("D1");
    }

    @Test
    void topicUsesOneSegmentAndZeroToManySegments() {
        publisher.topic("orders.created", "T1");
        publisher.topic("orders.eu.created", "T2");
        publisher.topic("payments.critical", "T3");
        publisher.topic("orders.eu.critical", "T4");
        publisher.topic("orders", "T5");
        publisher.topic("orders.critical", "T6");

        assertThat(receiveExactly(RoutingLabTopology.T_SHORT, 2))
                .containsExactly("T1", "T6");
        // T1 matches 2 bindings of family, yet only 1 copy arrives.
        assertThat(receiveExactly(RoutingLabTopology.T_FAMILY, 5))
                .containsExactly("T1", "T2", "T4", "T5", "T6");
        assertThat(receiveExactly(RoutingLabTopology.T_CRITICAL, 3))
                .containsExactly("T3", "T4", "T6");
    }

    @Test
    void fanoutIgnoresRoutingKey() {
        publisher.fanout("", "F1");
        publisher.fanout("any.routing.key", "F2");

        assertThat(receiveExactly(RoutingLabTopology.F_AUDIT, 2))
                .containsExactly("F1", "F2");
        assertThat(receiveExactly(RoutingLabTopology.F_NOTIFY, 2))
                .containsExactly("F1", "F2");
    }

    @Test
    void headersUsesAllOrAny() {
        publisher.headers("ignored", "H1", "invoice", "pdf");
        publisher.headers("ignored", "H2", "image", "pdf");
        publisher.headers("ignored", "H3", "invoice", "png");
        publisher.headers("ignored", "H4", "image", "png");
        publisher.headers("ignored", "H5", "invoice", "PDF");

        assertThat(receiveExactly(RoutingLabTopology.H_INVOICE_PDF, 1))
                .containsExactly("H1");
        assertThat(receiveExactly(RoutingLabTopology.H_MEDIA, 3))
                .containsExactly("H2", "H3", "H4");
        // H5 does not match because format=PDF differs from format=pdf and png.
    }
}
```

**Reading the Results:** with `direct`, one publish D1 reaches two queues; with `topic`, `orders.critical` reaches three queues; with `fanout`, both queues always receive; with `headers`, H4 satisfies both `any` conditions yet the media queue holds only **one** copy.

| Test Case | Expected Received Data |
| --- | --- |
| Direct | orders: D1; alerts: D2,D3; listener: D1; D4 unmatched |
| Topic | short: T1,T6; family: T1,T2,T4,T5,T6; critical: T3,T4,T6 |
| Fanout | audit: F1,F2; notify: F1,F2 |
| Headers | invoicePdf: H1; media: H2,H3,H4; H5 unmatched |

These tests do not prove **publisher confirms** arrived or **DB transactions** committed; they solely verify routing into broker queues. When testing negative cases (no message), use a bounded deadline and consider a confirm barrier to avoid false positives before the broker processes the publish. Never paper over flaky tests with `Thread.sleep(100)` or remove the empty-queue assertion.

### 10.3. Manual Testing Without Testcontainers

On a local lab-only broker, enable profile `demo`, observe `Messages ready` in the Management UI, and compare against the tables in Sections 5–8. If using **Get messages** to inspect bodies, note that it may mutate queue state depending on the selected ACK mode; never do this on production queues.

You can also write a small test using `AmqpAdmin.declareExchange`, `declareQueue`, `declareBinding`, then publish and call `RabbitTemplate.receiveAndConvert(...)` to verify. The real proof is **the actual broker performing the routing**, not mocked Java methods.

## 11. Message Never Reaches a Queue: Distinguishing Publisher Returns and Confirms

Cases like `D4` in direct or `H5` in headers **have no matching queue**. `RabbitTemplate.convertAndSend()` can still return normally because reaching an exchange **does not guarantee a destination queue exists**.

```mermaid
flowchart TD
    P["RabbitTemplate publish"] --> E{"Exchange exists?"}
    E -->|"No"| ERR["Channel exception / NOT_FOUND"]
    E -->|"Yes"| B{"Matching binding/queue?"}
    B -->|"Yes"| Q["Routed to queue"]
    B -->|"No, mandatory=false"| DROP["Unroutable (may be discarded)"]
    B -->|"No, mandatory=true"| RET["basic.return / ReturnsCallback"]
    Q --> CF["Publisher confirm ACK if enabled"]
    RET --> CF
    DROP --> CF
```

If an exchange has an **alternate exchange**, unroutable messages may be forwarded to the fallback exchange instead of being discarded or returned along the simple path above. Do not assume every unroutable publish is always lost: inspect the actual topology.

### 11.1. Enabling Publisher Returns and Confirms

Add to the lab's RabbitMQ configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This configuration **augments** `application.yml` in Section 2. To observe unroutable messages, attach a `ReturnsCallback` to the lab template:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RoutingReturnDiagnostics {
    public RoutingReturnDiagnostics(RabbitTemplate template) {
        template.setReturnsCallback(returned -> {
            System.out.printf(
                    "UNROUTABLE exchange=%s, key=%s, code=%d, reason=%s%n",
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyCode(),
                    returned.getReplyText());
        });
    }
}
```

**Use only one coordinated callback per `RabbitTemplate`.** In a real application, if another library already installs a returns callback, do not overwrite it arbitrarily; create a dedicated template or configure a centralized return/error pipeline. Avoid logging full message bodies or headers containing sensitive data.

### 11.2. Correlated Confirm and Returned Message

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;

// Snippet inside a method with an injected RabbitTemplate template.
CorrelationData correlation =
        new CorrelationData(UUID.randomUUID().toString());
template.convertAndSend(
        RoutingLabTopology.DIRECT,
        "order.created",
        "D-confirm",
        correlation);

CorrelationData.Confirm confirm = correlation.getFuture()
        .get(10, TimeUnit.SECONDS);

if (!confirm.isAck() || correlation.getReturned() != null) {
    throw new IllegalStateException("Publish nack or unroutable");
}
```

Requirements: the connection factory must enable **correlated publisher confirms**, `mandatory`, and `publisher-returns` as above; `RabbitTemplate` must support callbacks/correlation for your Spring AMQP version. This example is **not a standalone Java class**, but a snippet placed inside a service or test.

**Important:** publisher **confirm ACK** and publisher **return** answer two different questions:

- Confirm ACK: the broker accepted/handled the publish per confirm semantics.
- Return: a `mandatory` message found no matching queue after exchange routing.

An unroutable publish **can still receive a confirm ACK**. Therefore, to know whether a publish reached a matching queue, checking `confirm.isAck()` alone is insufficient. If the network drops before the confirm arrives, the publish outcome may be **UNKNOWN**, and retrying can create duplicates; use `eventId`/outbox/idempotency rather than promising exactly-once delivery.

### 11.3. Alternate Exchange, DLX, and Retry Do Not Replace Each Other

| Mechanism | When Is It Applied? | Expected Outcome |
| --- | --- | --- |
| **Alternate exchange** | Original exchange cannot route the message | Broker may forward to a fallback exchange/queue |
| **Mandatory return** | Publish has no matching queue route (and no alternate routing handles it) | Producer can observe and decide to fix/retry |
| **Dead-letter exchange (DLX)** | Message **is already in a queue** and is rejected without requeue, TTL expires, delivery limit is hit, or another dead-letter trigger occurs | Message can be routed to an error queue |
| **Consumer retry/requeue** | Listener received delivery but processing failed | Delivery is retried or moved to DLX per policy |

Do not expect `D4` or `H5` to automatically appear in a DLQ if they **never entered the source queue**. That is a topology/unroutable issue, not a consumer rejection.

## 12. Commonly Misdiagnosed Errors

| Symptom | Most Likely Cause | How to Verify / Fix |
| --- | --- | --- |
| Direct `order.paid` does not enter queue | Binding key does not match | Check `lab.direct` exchange, add binding or fix publisher |
| Topic `orders.eu.created` misses `orders.*` | `*` matches only one segment | Use `orders.#` or `orders.*.*` |
| Topic `orders` enters `orders.#` | `#` allows 0 segments | Expected behavior; change pattern if unwanted |
| Fanout only shows logs from one listener | Second queue lacks a consumer, or consumer already ACKed | Check **queue counts + bindings** before reading logs |
| Headers key is right but does not route | Headers exchange ignores routing key | Check message property headers and binding args |
| Headers `PDF` fails to match `pdf` | Case mismatch or AMQP value type mismatch | Normalize metadata, inspect actual headers |
| Publish returns normally yet queue is empty | Unroutable, wrong vhost, or consumer already consumed | Enable returns/confirms, check Ready/Unacked, vhost |
| `PRECONDITION_FAILED` on startup | Existing exchange/queue differs in type/durability/arguments | Inspect existing resource; use migration instead of redeclaring |
| One publish creates copies across queues | Multiple queues matched bindings | Valid fanout-like routing, not a bug |
| One queue gets one copy despite two matching bindings | Broker deduplicates routing per queue | No fix needed; create two queues if two branches are wanted |
| Message appeared then vanished | Listener ACKed, polling consumed, or TTL expired | Check ACK/consumer/broker policies before blaming routing |
| Message processed twice | Producer duplicate, failed ACK, redelivery | Business idempotency via `operationId`/`eventId` |
| Flaky test on reruns | Durable queue still holds messages or tests compete | Isolate test vhost/queues and clean owned test data |

### 12.1. 6-Step Runbook When a Message Is "Missing"

1. Identify the **exchange name, type, and vhost** the producer actually sends to. Do not guess from the listener's queue name.
2. Compare the **actual routing key and message headers**, including case and data types.
3. Open **Bindings** in the RabbitMQ UI and evaluate direct/topic/fanout/headers rules. Verify the queue exists.
4. If the queue shows `Ready`/`Unacked`, inspect active consumers, prefetch, ACKs, and retries; do not change the exchange when the issue occurs **after routing**.
5. If the exchange exists yet queue depth does not grow, enable `mandatory` returns and correlated confirms to separate no-route from other publish failures.
6. If the listener receives messages but the business DB does not update, check message conversion, transactions, ACK/requeue/DLX, and `@RabbitListener` idempotency.

In production, **never purge/delete** queues or use Get messages with ACK mode without authorization. Use test queues, audits, or authorized traces/logs to preserve data.

## 13. Extending Reliability: Routing Is Only One Step

### 13.1. Durable Queue vs. Persistent Message

Durable exchanges and durable queues form **persistent topology** across broker restarts, yet that alone does not guarantee every published message survives safely. Check message delivery mode, queue type/policies, and publisher confirms; after routing into a queue, the consumer must ACK only after its business transaction is **truly persisted**.

### 13.2. One Event Can Arrive Multiple Times

If the DB commits and the connection drops before ACK, RabbitMQ may redeliver. If a producer loses a confirm and retries, RabbitMQ may receive two publishes with the same business meaning. For `OrderCreated`, use `eventId`/`operationId` and a dedup table/unique constraint so the business effect executes once. When DB commit and event publish must stay consistent, consider a **transactional outbox**. Exchange types **do not** solve distributed transactions.

### 13.3. Ordering Is Not Guaranteed by Exchanges Alone

Publishing into one queue consumed by two `@RabbitListener` instances across two pods can still **commit out of order**, even though the broker enqueues FIFO. If `OrderCreated` must precede `OrderPaid` per `orderId`, control concurrency/prefetch, partition by key, use Single Active Consumer, or enforce sequence/version guards. Direct/topic/fanout/headers only determine **the target queues**.

### 13.4. Observability and Security

Track publish/confirm/return rates, queue Ready/Unacked, consumer count, redeliveries, DLQ depth, and handler latency. Metric labels should remain bounded (e.g., `exchange_type`, `queue_class`, `outcome`); avoid unbounded tags like `customerId`, `orderId`, or `messageId`. Headers are not authorization: an untrusted publisher can send `docType=image` if the app fails to validate. Apply authentication, ACLs/vhosts, TLS, and proper business authorization.

## 14. Hands-On Exercises

### A. Direct: Multiple Bindings with the Same Key

Add queue `lab.direct.audit` bound to `order.created` on `lab.direct`, then publish D10. **Expected:** `lab.direct.orders`, `lab.direct.listener`, and `lab.direct.audit` each receive one copy. Add another identical binding to the same `lab.direct.audit`: that queue **does not** get two copies from duplicate bindings.

### B. Topic: Geographic Regions

Create queue `lab.topic.eu` bound with `orders.eu.*`. Send `orders.eu.created`, `orders.eu.critical`, `orders.apac.created`, `orders.eu.fr.created`. **Expected:** the first two match, the latter two do not. Change the pattern to `orders.eu.#` in the lab and explain why the new pattern also matches `orders.eu`.

### C. Fanout: Broadcast vs. Competing Consumers

Point two listeners at `lab.fanout.audit` and one listener at `lab.fanout.notify`. Send 10 messages. **Expected:** each queue gets 10 deliveries; the audit listeners split the work rather than each receiving all 10; the split is not guaranteed to be 5–5.

### D. Headers: Changing `all`/`any`

Try `docType=image` without `format`, and `docType=invoice`, `format=png`. **Expected:** `lab.headers.media` receives both because of `any`, while `invoicePdf` receives neither. Declare a **new lab queue** with `all` for media to see the difference. Never redeclare an existing queue with different arguments and trigger `PRECONDITION_FAILED`.

### E. Missing Binding: Returns

Enable `mandatory=true`, correlated confirms, and returns. Send `order.unknown` to the direct exchange and observe `basic.return`. Then add a matching binding and resend. **Expected:** the second publish enters the queue; **confirm ACK may arrive for both the unroutable attempt** and the routed attempt.

### F. Consumer Reject and DLQ

Create a dedicated error queue bound to an exchange with a DLX and a `@RabbitListener` that intentionally throws an exception. Confirm the message **routed into the queue** first before being rejected and potentially dead-lettered. Compare with `D4` having no binding: D4 was never enqueued and thus is not a rejected delivery.

### 14.1. Self-Assessment Rubric

| Level | Evidence of Mastery |
| --- | --- |
| **Basic** | Correctly predicts direct and fanout routing and diagrams exchange → queue → consumer |
| **Intermediate** | Explains and tests `*`, `#`, `x-match=all|any`, and multiple bindings on the same queue |
| **Proficient** | Writes real-broker integration tests isolating probe queues from listener queues |
| **Advanced** | Distinguishes mandatory returns, confirms, DLX, and ACKs, and handles duplicate business effects |

## 15. Pre-Production Checklist

1. **Right exchange chosen?** Direct for exact keys, topic for patterns, fanout for broadcast, headers for metadata matching.
2. **Receiving queue count known?** Multiple matching queues → multiple copies; multiple bindings on the **same queue** → one copy per publish.
3. **Routing separated from consumption?** `@RabbitListener` is not where exchange routing rules are decided.
4. **Topology declared consistently?** Names/types/durability/queue arguments, vhosts, and permissions do not conflict on deploy.
5. **Unroutable messages accounted for?** `mandatory` returns or alternate exchange; do not confuse no-route with post-enqueue DLX.
6. **Publisher confirms enabled?** Never equate broker confirm ACK with consumer ACK or DB commit.
7. **Retry/DLQ/idempotency in place?** Use `eventId` and handle redelivery safely for business logic.
8. **Headers secured?** Never treat client-supplied headers as permissions; keep sensitive data out of logs.
9. **Tested against a real broker?** Use Testcontainers, per-queue assertions, bounded timeouts, and isolated environments.
10. **Operational observability ready?** Track backlog, unacked, returns, confirms, dead-letters, and suitable error budgets.

**Conclusion:** With Spring AMQP, the publish API call can look identical while the exchange type determines routing: **direct = exact key**, **topic = segment-based wildcards**, **fanout = all bound queues**, **headers = message attributes with `all/any`**. Predict the path first, define exchanges/queues/bindings explicitly, verify against a real broker, and then layer in publisher confirms/returns, consumer ACKs, retries, DLXs, and idempotency to safeguard business outcomes.

### References

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout/headers, default exchange, bindings, and alternate exchanges.
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts): routing, `x-match=all|any`, and header types.
- [RabbitMQ — Routing tutorial (Spring AMQP)](https://www.rabbitmq.com/tutorials/tutorial-four-spring-amqp): direct routing, binding keys, and multiple queues.
- [RabbitMQ — Topics tutorial (Spring AMQP)](https://www.rabbitmq.com/tutorials/tutorial-five-spring-amqp): `*`, `#`, and topic routing.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `DirectExchange`, `TopicExchange`, `FanoutExchange`, `HeadersExchange`, and `BindingBuilder`.
- [Spring AMQP — Polling Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/polling-consumer.html): `RabbitTemplate.receiveAndConvert(queueName, timeoutMillis)`.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Boot 3/4 starters, `RabbitTemplate`, and `RabbitAdmin`.
- [Testcontainers Java — RabbitMQ](https://java.testcontainers.org/modules/rabbitmq/): dedicated broker for integration tests.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirms, consumer ACKs, and reliability boundaries.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): messages dead-lettered after entering a queue.
