# Choosing Configuration Appropriate for Your Spring AMQP Version

## Objectives

After this lesson, you will be able to:

1. Identify the exact **Spring Boot**, **Spring AMQP**, Spring Framework, Java, and RabbitMQ Java Client versions actually running, rather than guessing from dependency names.
2. Pick the right starter and protocol when integrating RabbitMQ, especially the starter rename introduced in **Spring Boot 4.2**.
3. Migrate retry configuration from `max-attempts` to `max-retries` without unintentionally increasing or decreasing execution counts.
4. Select the proper JSON converter for Spring AMQP 3.x and 4.x; handle the Jackson 2 → Jackson 3 transition and trusted-packages rules.
5. Preserve the semantics of publisher confirms, mandatory returns, consumer ACKs, DLX, quorum delivery limits, and idempotency across upgrades.
6. Build a migration checklist and integration tests confirming configurations **actually work**, not merely compile.

The **Reliability in Spring** chapter belongs to the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, where Java/Spring AMQP applications implement exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, and RabbitMQ cluster operations. A version change can silently cause old configuration keys to be ignored or cause the app to pick the wrong protocol even when business code did not change.

> **Reference date: 2026-11-28.** Spring Boot **4.2.0** and Spring AMQP **4.2.0** were released on 2026-11-19. Newer releases will continue evolving: cross-check every setting below against **the documentation pinned to your exact release** in real projects.

## 1. Spring Boot, Spring AMQP, and RabbitMQ Are Three Distinct Versions

`Spring AMQP` is the library containing messaging APIs, `RabbitTemplate`, `RabbitAdmin`, listener containers, message converters, and RabbitMQ integration modules. `Spring Boot` provides starters, dependency version management (BOM), auto-configuration, and properties. `RabbitMQ broker` is the server with its own versions, protocols, and queue policies.

Running Spring Boot 3.5 does not mean you are running Spring AMQP 3.5. Keeping the Spring Boot BOM selects the matching `spring-rabbit` version; overriding `spring-rabbit` to another major line can conflict with Spring Framework or Boot auto-configuration.

| Spring Boot | Commonly Managed Spring AMQP | Key Points |
| --- | --- | --- |
| 2.7.x | 2.4.x | Legacy line: check support status, Java, Spring Framework 5, and patches. |
| 3.0–3.3 | 3.0/3.1 | Spring Framework 6, Java 17+, Jakarta namespaces on relevant APIs. |
| 3.4–3.5 | 3.2.x (typical in 3.5) | `spring-boot-starter-amqp`; Jackson 2-based JSON converter; retry `max-attempts`. |
| 4.0–4.1 | 4.0/4.1 | Spring Framework 7; switched to Spring Core Retry; pre-4.2 still uses `spring-boot-starter-amqp` for RabbitMQ 0-9-1. |
| **4.2** | **4.2** | RabbitMQ **0-9-1** moves to `spring-boot-starter-rabbitmq`; `spring-boot-starter-amqp` targets generic AMQP 1.0. |

This table is a **release-line guide**, not a substitute for checking the exact BOM patch versions. Broker versions 4.3/4.4 also do not imply Spring AMQP 4.3/4.4. To verify compatibility, check versions on both sides and the specific features used.

~~~mermaid
flowchart TD
    A["Identify Spring Boot BOM"] --> B{"Target RabbitMQ AMQP 0-9-1?"}
    B -->|"No: AMQP 1.0"| X["Select AMQP 1.0 starter and APIs"]
    B -->|Yes| C{"Boot version"}
    C -->|"2.x / 3.x / 4.0 / 4.1"| D["spring-boot-starter-amqp"]
    C -->|"4.2+"| E["spring-boot-starter-rabbitmq"]
    D --> F["Identify actual Spring AMQP"]
    E --> F
    F --> G{"AMQP version"}
    G -->|3.x| H["Jackson2JsonMessageConverter<br/>max-attempts in Boot 3.x"]
    G -->|4.x| I["JacksonJsonMessageConverter<br/>max-retries in Boot 4.x"]
    H --> T["Test confirms, ACK, retry, DLQ"]
    I --> T
~~~

## 2. Crucial Change in Spring Boot 4.2: Selecting the Right Starter

Starting in Boot 4.2, there are three distinct choices:

| Requirement | Starter | Primary Stack |
| --- | --- | --- |
| **RabbitMQ AMQP 0-9-1**, `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings | **`spring-boot-starter-rabbitmq`** | `spring-rabbit`, `spring.rabbitmq.*` |
| **RabbitMQ-specific** AMQP **1.0** | `spring-boot-starter-amqp-rabbitmq` | `spring-rabbitmq-client`, `spring.amqp.rabbitmq.*` |
| **Multi-broker** AMQP **1.0** | `spring-boot-starter-amqp` | `spring-amqp-client`, `AmqpClient`, `@AmqpListener`, `spring.amqp.*` |

**If your code uses AMQP 0-9-1 `RabbitTemplate`, do not keep `spring-boot-starter-amqp` when upgrading to Boot 4.2.** That starter now targets generic AMQP 1.0; keeping it can remove auto-configuration/beans your app expects. These are not interchangeable APIs for the same protocol.

**Before Boot 4.2 (Boot 3.x, 4.0, and 4.1):**

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

**From Boot 4.2 onward, still using RabbitMQ AMQP 0-9-1:**

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
~~~

If using Gradle, replace `implementation 'org.springframework.boot:spring-boot-starter-amqp'` with `implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'` on Boot 4.2. Let the BOM manage versions unless specific constraints require otherwise.

**Another change:** **Boot's** auto-configuration classes moved from package `org.springframework.boot.amqp` to `org.springframework.boot.rabbitmq` in 4.2. Check imports if your code references `RabbitTemplateConfigurer`, `RabbitTemplateCustomizer`, or Boot configurers directly. **Spring AMQP** classes like `org.springframework.amqp.rabbit.core.RabbitTemplate` live in a separate library and did not rename their packages just because Boot renamed the starter.

For the RabbitMQ 0-9-1 stack, `spring.rabbitmq.*` **remains the configuration namespace** in Boot 4.2. Namespaces `spring.amqp.*` and `spring.amqp.rabbitmq.*` belong to the two AMQP 1.0 stacks—do not copy them by mistake.

## 3. Procedure to Verify Versions Before Configuring

### 3.1. Inspect the Dependency Tree

With Maven:

~~~bash
# Example commands for learners to run inside their app repo
mvn dependency:tree -Dincludes=org.springframework.boot,org.springframework.amqp,com.rabbitmq
mvn help:effective-pom
java -version
~~~

With Gradle:

~~~bash
./gradlew dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
./gradlew dependencyInsight --dependency amqp-client --configuration runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath
java -version
~~~

On Windows, use `gradlew.bat` instead of `./gradlew`. These commands are **lab instructions**, not meant to be run while authoring documentation.

### 3.2. Read the Release Version from the JAR at Runtime if Needed

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

String version = RabbitTemplate.class
    .getPackage()
    .getImplementationVersion();
System.out.println("spring-rabbit=" + version);
~~~

`getImplementationVersion()` can return `null` when packaging strips JAR manifests. In such cases, the dependency tree or effective BOM is the authoritative source.

### 3.3. Record the Version Matrix Used for Testing

| Component | Record |
| --- | --- |
| Boot and BOM | Exact version, plugin/dependency management |
| Spring AMQP | Resolved versions of `spring-amqp` and `spring-rabbit` |
| Spring Framework | Matching major/minor |
| Java | Build and runtime JDK |
| RabbitMQ Java client | `com.rabbitmq:amqp-client` |
| RabbitMQ server | Node versions, quorum/classic/stream queues |
| Plugins | Management, stream, auth, TLS where applicable |
| Serialization | Jackson 2/3, wire schema, type headers |

Never force one component onto another major version solely to fix compile errors. For instance, Spring AMQP 4.0 requires Spring Framework 7; mixing Spring AMQP 4 onto Boot 3.x's Framework 6 is not a valid upgrade path.

## 4. Configuring Publisher Confirms and Returns Across Versions

For RabbitMQ **AMQP 0-9-1**, the following properties exist across Boot 3.5 and Boot 4.x:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

The `guest` account suits local labs only; production requires secrets, TLS, and least-privilege permissions.

| Property | Meaning | Do Not Infer |
| --- | --- | --- |
| `publisher-confirm-type: correlated` | Enables correlated publisher confirms via `CorrelationData` | ACK does not prove consumer finished processing. |
| `publisher-returns: true` | Enables receiving returned messages | `mandatory` must also be enabled to request returns when unroutable. |
| `template.mandatory: true` | Broker returns messages reaching zero queues per mandatory semantics | Does not move failed messages to a DLQ. |

**Important:** a `NO_ROUTE` message can still receive a **`publisher ACK`**, because the broker processed the publish even though no queue matched. Returns and ACKs do not replace each other.

Example callback setup in an app using `RabbitTemplate` (0-9-1 stack):

~~~java
package com.example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Autowired;

@Configuration(proxyBeanMethods = false)
class PublisherCallbacks {
    @Autowired
    void register(RabbitTemplate template) {
        template.setConfirmCallback((data, ack, cause) -> {
            String id = data == null ? "(unknown)" : data.getId();
            if (!ack) {
                System.err.println("NACK id=" + id + " cause=" + cause);
            } else {
                System.out.println("CONFIRM ACK id=" + id);
            }
        });

        template.setReturnsCallback(returned -> {
            System.err.println(
                "UNROUTABLE exchange=" + returned.getExchange()
                + " routingKey=" + returned.getRoutingKey()
                + " reason=" + returned.getReplyText()
            );
        });
    }
}
~~~

A single `RabbitTemplate` supports only one `ConfirmCallback` and one `ReturnsCallback` at a time; avoid registering from multiple places and overwriting one another. This snippet only logs; production must persist pending/confirmed/returned states keyed by event ID with timeouts, idempotent retries, and an outbox where required.

Sending with correlation:

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

void publish(RabbitTemplate template, String eventId, String body) {
    CorrelationData data = new CorrelationData(eventId);
    template.convertAndSend("orders.events.x", "order.created", body, data);
}
~~~

`CorrelationData` binds confirms to publish attempts; it does not deduplicate business execution. If the connection drops before a confirm arrives, the status may be **`UNKNOWN`** even though the broker already stored the message.

## 5. Spring Boot 3.x vs. 4.x: Easily Missed Retry Changes

### Boot 3.5 / Spring AMQP 3.2: `max-attempts`

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 4
          initial-interval: 1s
          multiplier: 2
          max-interval: 5s
          stateless: true
~~~

`max-attempts: 4` sets **at most four total executions**, including the initial run plus three retries if errors continue. Spring AMQP 3.x builds on **Spring Retry** APIs.

### Boot 4.0–4.2 / Spring AMQP 4.x: `max-retries`

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          max-retries: 3
          initial-interval: 1s
          multiplier: 2
          max-interval: 5s
          stateless: true
~~~

`max-retries: 3` means **at most three retries after the initial attempt**, preserving the same target of four total listener calls as the 3.5 example. Spring AMQP 4.0 migrated retries to **Spring Core Retry** and dropped the direct `org.springframework.retry:spring-retry` dependency from the AMQP stack.

| Item | Boot 3.x | Boot 4.x |
| --- | --- | --- |
| Listener retry property | `spring.rabbitmq.listener.simple.retry.max-attempts` | `spring.rabbitmq.listener.simple.retry.max-retries` |
| Meaning | Total calls including initial run | Retries after initial run |
| Keep at most 4 calls | `max-attempts: 4` | `max-retries: 3` |
| Retry API | Spring Retry | Spring Core Retry |
| Template retry | `spring.rabbitmq.template.retry.max-attempts` | `spring.rabbitmq.template.retry.max-retries` |

**Never blindly copy `max-attempts: 4` into `max-retries: 4`** unless you intend to add an extra invocation. Likewise, never rely on Spring silently ignoring unknown keys: verify property binding via configuration metadata and empirically count retries.

### 5.1. Note When Customizing Retries in Java

In Spring AMQP 3.x, applications could import `org.springframework.retry.*` and instantiate `RetryTemplate` or `RetryOperationsInterceptor`. In AMQP 4.x, **these APIs are no longer Spring AMQP's retry structure**; consult the 4.x Javadocs to migrate to Spring Core Retry interceptors/policies. Avoid leaving two retry mechanisms active concurrently and assuming `max-retries` governs the combined count.

### 5.2. Once Retries Exhaust

| Mechanism | Result After Exhaustion | Clarification Needed |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Requests reject without requeue | Broker sends to DLQ only if DLX and valid binding exist. |
| `RepublishMessageRecoverer` | App republishes to error exchange | Typically ACKs source message once recoverer succeeds; not broker dead-lettering. |
| `RepublishMessageRecovererWithConfirms` | Republishes with confirm/return checks | Helps curb risk of losing error messages; still handle timeouts. |
| `AmqpRejectAndDontRequeueException` | Requests no-requeue for unprocessable message | Classify exceptions so retry advice does not loop on permanent payloads. |

Without a DLX, rejecting with `requeue=false` can **drop messages from the main queue**. Operations need a DLQ/parking queue, monitoring, and idempotent replay procedures.

## 6. JSON Converters: Jackson 2 vs. Jackson 3

Classes to use:

| Spring AMQP Line | Converter | Underlying JSON Mapper |
| --- | --- | --- |
| 2.4 / 3.x | `Jackson2JsonMessageConverter` | Jackson 2: `com.fasterxml.jackson.databind.ObjectMapper` |
| 4.x | `JacksonJsonMessageConverter` | Jackson 3: `tools.jackson.databind.ObjectMapper` |

**Spring AMQP 4.0** introduced Jackson 3 support and deprecated the Jackson 2 converter APIs for removal. New code on 4.x should adopt the new converter rather than pulling in Jackson 2 dependencies solely to keep legacy imports.

### Spring AMQP 3.x — JSON Converter Bean

~~~java
package com.example.orders;

import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class JsonConverterFor3x {
    @Bean
    MessageConverter messageConverter() {
        return new Jackson2JsonMessageConverter(
            "com.example.orders.events"
        );
    }
}
~~~

### Spring AMQP 4.1/4.2 — JSON Converter Bean

~~~java
package com.example.orders;

import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class JsonConverterFor4x {
    @Bean
    MessageConverter messageConverter() {
        return new JacksonJsonMessageConverter(
            "com.example.orders.events"
        );
    }
}
~~~

**Use only the one** matching your Spring AMQP version. Package `com.example.orders.events` is **illustrative** of event classes allowed for deserialization; replace it with your real package.

### 6.1. Security Change: Trusted Packages

Starting in **Spring AMQP 4.1**, the JSON converter no longer trusts all packages by default when deserializing from type headers, reducing risk. If a producer sends `__TypeId__` pointing to arbitrary Java classes, newer consumers can reject it instead of deserializing blindly.

**Never fix this by trusting `"*"` in production.** Allowlist only the event packages genuinely needed and use explicit schema/type mappings. Test:

- Existing JSON bodies already sitting in queues or DLQs before migration.
- `contentType`, charset, and `__TypeId__` headers.
- Listeners accepting records/concrete classes vs. interfaces or class-level multi-method handlers.
- Custom Jackson serializers/deserializers and Spring Boot `ObjectMapper` configuration.
- Old producers and new consumers running **side by side during rolling deployments**.

`SimpleMessageConverter` remains the default in many paths when no converter is configured; it does not treat arbitrary POJOs as JSON. Properly exchanging objects requires compatible converters on both publisher and listener sides.

## 7. `AcknowledgeMode`: Preserving Semantics Across Upgrades

In Spring AMQP with RabbitMQ 0-9-1, the three modes mean:

| Mode | ACK Rule | Risk |
| --- | --- | --- |
| `NONE` | AMQP consumer `autoAck=true`; broker marks acked on delivery | Process crash post-delivery can lose messages. |
| `AUTO` | Spring container ACKs after listener completes cleanly | Handler swallowing exceptions ACKs despite business failure. |
| `MANUAL` | Code calls `basicAck/basicNack/basicReject` on exact channel/tag | Omitting ACK grows `unacked`; duplicate/wrong-channel ACK errors. |

**Do not confuse** Spring's `AUTO` with AMQP's `autoAck=true`. Default is normally `AUTO`; use `@RabbitListener(ackMode="MANUAL")` only when explicit settlement control is required.

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrdersConsumer {
    @RabbitListener(queues = "orders.process.q", ackMode = "AUTO")
    void consume(String body) {
        if (body.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Message cannot be processed"
            );
        }
        // Synchronous business work, then return -> container ACKs.
    }
}
~~~

If a DB error or disconnect happens **after commit yet before ACK**, RabbitMQ can redeliver the message. Whether using `AUTO` or `MANUAL`, business handlers still need idempotency keyed by `eventId`/unique keys or transactional guards.

### 7.1. Simple vs. Direct Listener Containers

- `spring.rabbitmq.listener.simple.*` applies to `SimpleMessageListenerContainer`.
- `spring.rabbitmq.listener.direct.*` applies to `DirectMessageListenerContainer`.
- `spring.rabbitmq.listener.type: direct` switches the default factory; editing `simple.prefetch` has no effect on listeners running direct containers.
- If `@RabbitListener(containerFactory="customFactory")` selects a custom factory, Boot defaults may not apply automatically unless wired via the proper configurer.

Verify container type, concurrency, prefetch, ACK batching, retry advice, error handlers, and listener scope **at runtime** before blaming Spring AMQP for changed behavior.

## 8. Broker Versions and Risks YAML Alone Cannot Fix

### 8.1. Quorum Queue Delivery Limits

RabbitMQ quorum queues enforce delivery limits. RabbitMQ **4.3+** and recent Spring AMQP patches introduced changes affecting how individual vs. cumulative nacks count toward delivery counts. Starting in Spring AMQP **4.0.6**, listener containers adjusted failure rejection per delivery when the container owns ACK/NACK so the broker counts accurately in common cases.

Exceptions to watch: listeners injecting `Channel` and settling manually, `MANUAL` mode, or batches with multiple outstanding deliveries. Behavior is not guaranteed identical across every pattern. Test against your exact **broker version + Spring AMQP patch** combination, inspecting `x-delivery-count` and `x-death` instead of guessing from exception log counts.

### 8.2. Dead-Letter Exchange and Quorum Data Safety

Having a DLX defined and bound does not automatically guarantee at-least-once dead-lettering. That depends on queue type, policies, quorum dead-letter strategy, and target availability. If a transient failure rejects with `requeue=false` while the DLX is misconfigured, the message can be dropped.

For strict zero-data-loss workloads, combine durable/quorum queues, publisher confirms, consumer ACKs, idempotency, DLQ monitoring, and an outbox/reconciliation. Upgrading Spring AMQP does not convert an existing classic queue into a quorum queue; redeclaring with a changed `x-queue-type` triggers `PRECONDITION_FAILED`.

### 8.3. Spring AMQP 4.2 and New Capabilities

Spring AMQP **4.2** adds batch declaration of multiple exchanges/queues/bindings in a single call via `AmqpAdmin`, improved listener observation, `RetryListener` hooks for stateless retry, and support for native scheduled delays on **RabbitMQ 4.4+ quorum queues** via `x-opt-delivery-time`. These features **depend on broker version** and do not replace choosing the right `RabbitTemplate`/`@RabbitListener` for your protocol.

Do not use `x-opt-delivery-time` examples against older brokers, and do not assume the `delayed-message-exchange` plugin shares identical semantics with native scheduled delivery.

## 9. Shared Lab: Version-Independent Topology and Listener

The following example targets **RabbitMQ AMQP 0-9-1** and works on Spring AMQP 3.x or 4.x once the proper starter is selected. Payloads use plain Strings to isolate retry and ACK behavior from JSON converters.

### 9.1. Topology Configuration

Create `OrderTopology.java`:

~~~java
package com.example.orders;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.process.q";
    public static final String DLX = "orders.errors.x";
    public static final String DLQ = "orders.failed.q";

    @Bean
    Declarables orderDeclarables() {
        DirectExchange exchange =
            new DirectExchange(EXCHANGE, true, false);
        DirectExchange errorExchange =
            new DirectExchange(DLX, true, false);
        Queue queue = QueueBuilder.durable(QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey("order.failed")
            .build();
        Queue dlq = QueueBuilder.durable(DLQ).build();

        return new Declarables(
            exchange, errorExchange, queue, dlq,
            BindingBuilder.bind(queue)
                .to(exchange).with("order.created"),
            BindingBuilder.bind(dlq)
                .to(errorExchange).with("order.failed")
        );
    }
}
~~~

These are durable classic queues for ease of lab setup. If a queue of the same name already exists with different type/arguments, `RabbitAdmin` will not mutate it in place; use a clean vhost or a proper migration plan.

### 9.2. Listener with Both Permanent and Transient Errors

Create `OrderConsumer.java`:

~~~java
package com.example.orders;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {
    @RabbitListener(queues = OrderTopology.QUEUE, ackMode = "AUTO")
    public void onMessage(String body) {
        if ("invalid".equals(body)) {
            throw new AmqpRejectAndDontRequeueException(
                "Permanent validation failure"
            );
        }
        if ("db-down".equals(body)) {
            throw new IllegalStateException(
                "Temporary dependency failure"
            );
        }
        System.out.println("Processed: " + body);
    }
}
~~~

This code illustrates permanent vs. transient failures. **When a retry interceptor is active**, even `AmqpRejectAndDontRequeueException` may be retried multiple times unless excluded by classification. In production, configure an appropriate exception classifier rather than assuming exception names automatically skip retries.

### 9.3. Application and Sample Publisher

Create `OrderApplication.java`:

~~~java
package com.example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }

    @Bean
    CommandLineRunner publishExamples(RabbitTemplate template) {
        return args -> {
            for (String body : new String[]{"ok", "invalid", "db-down"}) {
                template.convertAndSend(
                    OrderTopology.EXCHANGE, "order.created", body
                );
            }
        };
    }
}
~~~

Every startup publishes three more messages; run on a clean test vhost to avoid confusing leftover message counts. You can also publish to routing key `order.unknown` to verify mandatory returns and publisher confirms.

### 9.4. Comparing Across Version Branches

| Run | Dependency | Retry Config | Expectation |
| --- | --- | --- | --- |
| A: Boot 3.5 | `spring-boot-starter-amqp` | `max-attempts: 4` | `db-down` tries at most 4 times, then rejects/enters DLQ if recoverer and DLX are valid. |
| B: Boot 4.2 | `spring-boot-starter-rabbitmq` | `max-retries: 3` | Maintains the exact same 4-execution cap. |

Run each variant on **separate lab vhosts** or purge between runs. Never run both instances concurrently on the same queue when counting attempts per consumer.

~~~mermaid
sequenceDiagram
    participant P as RabbitTemplate
    participant B as RabbitMQ
    participant C as @RabbitListener AUTO
    participant D as Dead-letter queue
    P->>B: basic.publish order.created
    B-->>P: confirm/return per config
    B->>C: Delivery
    alt succeeds
        C-->>B: Container ACK
    else retriable error
        C->>C: Bounded retry per version
        C-->>B: Reject requeue=false after exhausted
        B->>D: Dead-letter if DLX valid
    end
~~~

## 10. Checklist for Upgrading Spring Boot 3.x → 4.2

1. **Freeze baseline:** record current resolved dependencies, Java, broker/plugin versions, topology, JSON schemas, retry policies, and ACK modes.
2. **Swap starter:** use `spring-boot-starter-rabbitmq` for RabbitMQ 0-9-1 on Boot 4.2; do not mistakenly keep generic AMQP 1.0.
3. **Update Boot auto-config imports** if code references `org.springframework.boot.amqp`; switch to `org.springframework.boot.rabbitmq` per release 4.2.
4. **Migrate retries:** `max-attempts=N` → `max-retries=N-1` to preserve total calls; migrate custom Spring Retry code to Spring Core Retry.
5. **Migrate converters:** `Jackson2JsonMessageConverter` → `JacksonJsonMessageConverter`; verify Jackson 3 mappers, package allowlists, and message headers.
6. **Test publishers:** correlated confirms, mandatory returns, `NO_ROUTE`, disconnect before ACK, and outbox.
7. **Test consumers:** AUTO/MANUAL, prefetch, thrown exceptions, retry/backoff, DLX/DLQ, poison messages, and idempotency.
8. **Verify broker:** test quorum delivery limits and `x-delivery-count` against the production RabbitMQ version, not just classic queues.
9. **Never migrate queues silently:** changing queue type, durability, TTL, dead-letter arguments, or routing keys needs explicit data/binding migration.
10. **Test legacy payloads:** deserialize older JSON sitting in queues/DLQs with the new consumer, including `__TypeId__` headers produced by older Java classes.
11. **Monitor during canary:** confirm NACKs, returns, unacked counts, redeliveries, DLQ depth, listener exceptions, ACK latency, and throughput.
12. **Security patches:** stay on supported patch releases; watch CVEs covering deserialization, TLS, and AMQP header handling.

**Never** treat library upgrades as pure dependency bumps. They can alter wire formats, retry execution counts, and protocol selection—all directly impacting reliability.

## 11. Common Pitfalls Table

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Boot 4.2 lacks `RabbitTemplate`/`@RabbitListener` auto-config | Kept `spring-boot-starter-amqp` (generic AMQP 1.0 in 4.2) | Switch to `spring-boot-starter-rabbitmq`. |
| Listener retries do not run though `max-attempts` is in YAML | Boot 4.x expects `max-retries` | Rename property, check metadata, and count attempts. |
| Upgraded app executes failing messages one extra time | Copied `max-attempts` value directly to `max-retries` | Adjust for total intended attempts. |
| Compile errors on `org.springframework.retry.*` | AMQP 4.x moved to Spring Core Retry | Refactor custom interceptors/policies to 4.x APIs. |
| JSON fails to bind to records | Missing converter or still using Jackson 2 class on 4.x | Switch to `JacksonJsonMessageConverter` and check listener factory. |
| Converter rejects old type headers | Spring AMQP 4.1+ restricts trusted packages | Allowlist valid packages and verify schemas; do not trust `*`. |
| Publisher receives ACK yet queue stays empty | Unroutable; publisher ACK differs from routing | Enable mandatory and returns; inspect bindings. |
| `AUTO` consumer requeues infinitely | Unbounded retry/requeue; missing recoverer | Configure retry + backoff and DLX. |
| `MANUAL` listener hits `unknown delivery tag` | Double ACK, wrong channel, or stale tag post-recovery | Settle once on the exact channel. |
| `PRECONDITION_FAILED` on deploy | Existing queue has different type/arguments | Plan topology migration rather than redeclaring mismatched props. |
| Quorum delivery limit mismatches expectations | Spring patch or broker 4.3+ changed nack counting | Test individual nacks, batches, `x-delivery-count`, and DLX. |
| `simple.prefetch` has no effect | Listener uses direct container or custom factory | Check `listener.type` and runtime factory wiring. |
| DLQ misses rejected messages | Missing DLX, binding, permissions, or broken target | Verify topology, Management UI, and broker logs. |
| Metrics/traces vanish after upgrade | Observation disabled on template/container or missing dependency | Check Micrometer/Actuator and observation setup. |

## 12. Hands-On Lab and Self-Assessment Questions

### Lab Exercises

1. Record the Boot, Spring AMQP, Framework, JDK, RabbitMQ Java Client, and RabbitMQ broker versions in your practice repo.
2. Create a Boot **3.5** branch, run `OrderApplication` with the older starter and `max-attempts: 4`; measure `db-down` attempt counts, DLQ, and unacked counts.
3. Create a Boot **4.2** branch, switch starters, and set `max-retries: 3`; compare actual attempts against the older branch.
4. Switch JSON converters per version, publish JSON from the older branch and consume on the newer branch using a test queue; test the reverse direction and a message carrying a legacy type header.
5. Publish a message with an unbound routing key: observe `RETURN` and publisher confirm; explain why ACK does not guarantee queue delivery.
6. Throw `AmqpRejectAndDontRequeueException` in `AUTO` and inspect the DLQ, then test a transient error with bounded retries.
7. With a quorum queue on a compatible test broker, observe `x-delivery-count` under per-message negative acks vs. batching.
8. Simulate DB commit succeeded yet ACK lost, verifying idempotent consumer behavior by event ID.

### Check Questions

1. Why does `spring-boot-starter-amqp` mean different things in Boot 4.1 vs. Boot 4.2?
2. Boot 3.5 `max-attempts: 4` corresponds to what value for Boot 4.2 `max-retries`?
3. Is `publisher-returns=true` alone enough to detect unroutable messages? What additional property is needed?
4. How does Spring's `AUTO` differ from RabbitMQ's `autoAck=true`?
5. Why must new JSON converters test trusted packages and legacy queued payloads?
6. Does upgrading Spring AMQP automatically convert classic queues into quorum queues?
7. Why can you never remove idempotency even when both producer confirms and consumer ACKs are enabled?

**Completion criteria:** You can pick the right starter/protocol for your Boot line, configure equivalent retry attempt counts, pick compatible JSON converters, and prove via integration tests that publish, ACK, reject, retry, and DLQ satisfy their contracts.

## 13. Version-Specific References

- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): retry `max-attempts` and AMQP 0-9-1 settings.
- [Spring Boot 4.1 — AMQP](https://docs.spring.io/spring-boot/4.1/reference/messaging/amqp.html): RabbitMQ starter prior to the 4.2 change.
- [Spring Boot 4.2 — AMQP](https://docs.spring.io/spring-boot/4.2/reference/messaging/amqp.html): choosing among the three starters, distinguishing RabbitMQ 0-9-1 from AMQP 1.0.
- [Spring Boot 4.2 — Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes): **AMQP 0.9 Support Moved**, module names, and auto-config packages.
- [Spring Boot 4.2 — Common Application Properties](https://docs.spring.io/spring-boot/4.2/appendix/application-properties/index.html): `max-retries`, confirms, returns, listener properties.
- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): `Jackson2JsonMessageConverter`.
- [Spring AMQP 4.0 — What's New](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html): Spring Framework 7, Jackson 3, Spring Core Retry.
- [Spring AMQP 4.2 — What's New](https://docs.spring.io/spring-amqp/reference/4.2/whats-new.html): 4.2 improvements.
- [Spring AMQP 4.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/4.2/amqp/message-converters.html): `JacksonJsonMessageConverter` and type mapping.
- [Spring AMQP 4.2 — Resilience](https://docs.spring.io/spring-amqp/reference/4.2/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener retries, recovery, quorum delivery limits.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms); [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).
- [Spring AMQP 4.2.0 — Release Announcement (2026-11-19)](https://spring.io/blog/2026/11/19/spring-amqp-4-2-0-available/) and [Spring Boot 4.2.0 — Release Announcement](https://spring.io/blog/2026/11/19/spring-boot-4-2-0-available-now/).

> **Key Takeaway:** Determine **Boot BOM → protocol → starter → Spring AMQP → converter/retry/ACK** before applying settings. Starting in **Boot 4.2**, RabbitMQ **AMQP 0-9-1** uses `spring-boot-starter-rabbitmq`; starting in **Boot 4.x**, retries use `max-retries` instead of Boot 3.x's `max-attempts`. After changing code, always test **failure paths** against a real RabbitMQ broker before going to production.
