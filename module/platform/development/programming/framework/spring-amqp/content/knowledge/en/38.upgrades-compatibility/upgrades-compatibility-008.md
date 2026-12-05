# Migrating from XML Namespace to Java/Annotations When Needed

## 1. Why Migrate Configuration and When You Do Not Need To

In the **Upgrades and Compatibility** chapter of the **SPRING_AMQP** module, we build RabbitMQ applications with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, delivery confirmations, retries, dead-lettering, transactions, and observability. A long-running Spring AMQP application may declare most of these components in the **XML namespace**:

- `<rabbit:connection-factory>`, `<rabbit:admin>`, and `<rabbit:template>`;
- `<rabbit:queue>`, `<rabbit:direct-exchange>`, `<rabbit:bindings>`;
- `<rabbit:listener-container>` and `<rabbit:listener>`;
- `MessageConverter`, retry/error handler, and transaction manager beans.

In newer applications, we commonly see `@Configuration`, `@Bean`, `@EnableRabbit`, `@RabbitListener`, and Spring Boot's `application.yml`.

**Key point to remember:** The XML namespace **remains a supported way to configure Spring AMQP**. Moving to Java/annotations is an architectural/maintainability choice—**it is neither required for RabbitMQ to work nor equivalent to upgrading the protocol from AMQP 0.9.1 to AMQP 1.0**. Do not rewrite a stable system merely so every file shares the same format.

Good reasons to migrate:

1. The team standardizes on Java config, code review, refactoring, type checking, and dependency injection.
2. You need to customize listener containers with APIs that have limited or no XML namespace attributes.
3. You want `@RabbitListener` with DTO parameters, `@Header`, validation, `@RabbitHandler`, or explicit endpoint IDs.
4. You are moving to Spring Boot auto-configuration to reduce manual infrastructure beans.
5. You want to split configuration by module, profile, or feature flag for incremental migration.
6. You have solid integration tests to **measure behavioral equivalence** before and after.

Reasons **not to migrate immediately**: the XML contains multiple `RabbitAdmin`s/virtual hosts, anonymous queues, retry advice, RPC reply containers, conditional declarations, transaction policies, or complex custom beans not yet inventoried/tested. Changing configuration too quickly can spin up competing consumers, alter ACK/retry behavior, or redeclare queues with incompatible arguments.

> **Migration goal:** change **how Spring instantiates beans and manages endpoints**, while preserving **message contracts, exchange/queue/binding names, consumer semantics, ACK/retry/DLQ, transactions, and business effects** — unless a separate behavioral change and dedicated tests were requested.

## 2. Two Upgrade Axes That Must Stay Separate

Two kinds of changes are easily conflated:

| Axis of Change | Example | Must They Happen Together? |
|---|---|---|
| **Configuration style** | XML namespace → `@Configuration`, `@Bean`, `@RabbitListener` | Does not require changing Spring AMQP major versions |
| **Framework/client version** | Spring AMQP 2.x/3.x → 4.x, Spring Boot 3.x → 4.x | Does not require dropping XML just to bump versions |
| **RabbitMQ protocol** | AMQP 0.9.1 `spring-rabbit` → RabbitMQ-specific AMQP 1.0 `spring-rabbitmq-client` | Separate protocol migration with different APIs |
| **Broker/queue semantics** | classic → quorum queue, changing DLX/TTL, broker cluster | Not the job of XML-to-annotation conversion |
| **Data schema** | Java serialized payloads → JSON/Protobuf; DTO versions | Separate wire-contract change |

This lesson targets **the first axis**: changing declaration style while staying on **AMQP 0.9.1** with `CachingConnectionFactory`, `RabbitTemplate`, and listener containers. If simultaneously upgrading to Spring AMQP **4.x**, account for Spring Framework 7, Jackson 3, and retry API changes relative to older versions; split into **two independent deployments** if possible.

### 2.1. Do Not Confuse Connection Factory Types

```text
AMQP 0.9.1:
  org.springframework.amqp.rabbit.connection.ConnectionFactory
    └─ CachingConnectionFactory
  RabbitTemplate / RabbitAdmin
  SimpleRabbitListenerContainerFactory
  DirectRabbitListenerContainerFactory

RabbitMQ AMQP 1.0 (Spring AMQP 4.0+):
  org.springframework.amqp.rabbitmq.client.AmqpConnectionFactory
  RabbitAmqpTemplate / RabbitAmqpAdmin
  RabbitAmqpListenerContainerFactory
```

Even though `@RabbitListener` is used in many contexts, switching from XML to Java **does not** automatically change protocols. Two different connection factory types can coexist in the same JVM; select the right factory for each listener/template and test separately.

## 3. First, Map the Legacy Configuration

Do not start by deleting `rabbit-context.xml`. Build an **inventory** so you know exactly what the XML controls.

| Item to Record | Mandatory Questions |
|---|---|
| Connection factory | Host/addresses, port, vhost, credentials, SSL, heartbeat, channel cache, publisher confirm type? |
| `RabbitAdmin` | How many admins? Auto startup? Conditional declarations? Which admin owns which topology? |
| Exchange | Broker name, type, durable, auto-delete, internal, alternate exchange, and arguments? |
| Queue | Name, durable, exclusive, auto-delete, classic/quorum, TTL, DLX, delivery limit, policy? |
| Binding | Exchange, destination, routing key, binding arguments, headers exchange mappings? |
| `RabbitTemplate` | Default exchange/routing key, converter, reply timeout, mandatory, returns/confirms, transaction? |
| Listener | Which queue, handler ref/method, concurrency, prefetch, SMLC/DMLC, ack mode, auto-startup? |
| Retry and DLQ | Advice chain, exception classification, backoff, recoverer, `defaultRequeueRejected`, DLX policy? |
| Message conversion | `SimpleMessageConverter`, Jackson JSON, trusted packages, type headers, encoding? |
| Transaction | `channelTransacted`, `transactionManager`, DB commit boundary, manual ACK? |
| RPC | Reply-to, Direct Reply-To, fixed reply queue, correlation, `@SendTo`/manual reply? |
| Observability | Listener ID, idle events, consumer failed events, Micrometer tags, log context? |
| Deployment | Replica count, multiple brokers, profile overrides, reload, graceful stop, Kubernetes probes? |

**Practical output:** a mapping table of **legacy XML → new Java bean or property → equivalence test**. If you do not know what an XML attribute does, check the documentation for **the exact version running**. Never assume modern defaults match legacy XML defaults; for instance, `prefetchCount` changed its default from 1 to 250 in Spring AMQP 2.0.

## 4. Running XML Namespace Example

Suppose a service receives payment events via routing key `payment.completed`. The illustrative XML uses Spring AMQP's rabbit namespace; placeholders are loaded from the app's Spring config.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:rabbit="http://www.springframework.org/schema/rabbit"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/rabbit
         https://www.springframework.org/schema/rabbit/spring-rabbit.xsd">

    <rabbit:connection-factory id="rabbitConnectionFactory"
                               host="localhost"
                               username="guest"
                               password="guest"/>

    <rabbit:admin id="amqpAdmin"
                  connection-factory="rabbitConnectionFactory"/>

    <rabbit:queue id="paymentQueue"
                  name="payments.completed.q"
                  durable="true"/>

    <rabbit:direct-exchange id="paymentExchange"
                            name="payments.x"
                            durable="true">
        <rabbit:bindings>
            <rabbit:binding queue="paymentQueue"
                            key="payment.completed"/>
        </rabbit:bindings>
    </rabbit:direct-exchange>

    <rabbit:template id="paymentTemplate"
                     connection-factory="rabbitConnectionFactory"
                     exchange="payments.x"
                     routing-key="payment.completed"/>

    <bean id="paymentHandler"
          class="com.example.payment.PaymentHandler"/>

    <rabbit:listener-container
            connection-factory="rabbitConnectionFactory"
            type="simple"
            concurrency="2"
            max-concurrency="4"
            prefetch="10"
            acknowledge="auto">
        <rabbit:listener id="paymentListener"
                         queues="payments.completed.q"
                         ref="paymentHandler"
                         method="handle"/>
    </rabbit:listener-container>

</beans>
```

Assume `PaymentHandler.handle(String paymentId)` executes synchronous business logic and throws when processing fails. This is a **sample baseline**, not a complete production config: `guest/guest` is only for local RabbitMQ, and DLX, retries, and TLS are omitted. In a real migration, translate everything present in the real system—do not drop features just because the example is simple.

### 4.1. Do Not Confuse Bean IDs with Broker Resource Names

In XML:

```xml
<rabbit:queue id="paymentQueue" name="payments.completed.q"/>
```

- `paymentQueue` is the **bean ID** referenced inside Spring.
- `payments.completed.q` is the **queue name in RabbitMQ**.
- If you convert this to `@Bean Queue paymentQueue()` and accidentally call `new Queue("paymentQueue")`, you have **renamed the broker queue**, not just changed config syntax.

Starting in Spring AMQP 2.0, bean ID/name aliasing rules in the namespace changed; when migrating an older app, do not rely on unverified broker-name bean aliases.

### 4.2. XML Listener Container ≠ Java @RabbitListener

`<rabbit:listener ref="paymentHandler" method="handle">` typically uses an adapter to invoke a POJO method. If you add `@RabbitListener` onto that same method while the XML **still remains**, you can end up creating **two consumers** on the same queue. Migration is not "just add the annotation"; you must **remove or disable the old XML endpoint** at cutover.

## 5. Equivalent Java Configuration: Connection, Admin, Template, Topology

There are two approaches:

1. **Spring Boot:** let Boot create the connection factory and optional template/admin from `spring.rabbitmq.*` properties; declare only custom beans as needed.
2. **Spring Framework without Boot:** manually declare `CachingConnectionFactory`, `RabbitAdmin`, `RabbitTemplate`, and listener factories in `@Configuration`.

The primary example below uses **Spring Boot 3.x + Spring AMQP 3.x + Java 17+** over RabbitMQ AMQP **0.9.1** to compare against the legacy XML. `spring.rabbitmq.*` properties belong to Boot; in plain Spring Framework, those properties do nothing unless bound manually.

### 5.1. application.yml Managing Connections

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: 5672
    username: ${RABBITMQ_USERNAME:app_payment}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: "/"
    publisher-confirm-type: correlated
    publisher-returns: true

app:
  payment:
    queue: payments.completed.q
    exchange: payments.x
    routing-key: payment.completed
```

Enabling confirms/returns is an **intentional observability upgrade** absent from the XML baseline. If your first goal is **strict parity**, keep settings identical to the XML and enable confirms/returns in a separate tested change. Never confuse an intentional config edit with a regression in publisher behavior.

If the environment uses TLS, multiple addresses, or a dedicated virtual host, map the exact values from XML. Never hardcode credentials in production source or manifests. Spring Boot auto-configures `CachingConnectionFactory` when appropriate; **do not manually add another `@Bean CachingConnectionFactory`** out of XML habit unless you genuinely need non-default configuration.

### 5.2. Java @Configuration Declaring Exchange/Queue/Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PaymentTopologyConfiguration {

    @Bean
    public Queue paymentQueue() {
        return QueueBuilder.durable("payments.completed.q").build();
    }

    @Bean
    public DirectExchange paymentExchange() {
        return new DirectExchange("payments.x", true, false);
    }

    @Bean
    public Binding paymentBinding(Queue paymentQueue,
                                  DirectExchange paymentExchange) {
        return BindingBuilder.bind(paymentQueue)
                .to(paymentExchange)
                .with("payment.completed");
    }
}
```

Mapping reference:

| XML | Java |
|---|---|
| `<rabbit:queue id="paymentQueue" name="payments.completed.q" durable="true"/>` | `@Bean Queue paymentQueue() { return QueueBuilder.durable("payments.completed.q").build(); }` |
| `<rabbit:direct-exchange name="payments.x" durable="true">` | `@Bean DirectExchange paymentExchange() ...` |
| `<rabbit:binding queue="paymentQueue" key="payment.completed"/>` | `BindingBuilder.bind(paymentQueue).to(paymentExchange).with("payment.completed")` |
| `<rabbit:admin connection-factory="..."/>` | `RabbitAdmin` bean or Boot's auto-configured admin |
| `<rabbit:template ... exchange="payments.x" routing-key="payment.completed"/>` | `RabbitTemplate` with `exchange`/`routingKey` set or passed on send |
| `<rabbit:listener-container ...>` | `SimpleRabbitListenerContainerFactory` + `@RabbitListener`, or `SimpleMessageListenerContainer` bean |
| `<rabbit:annotation-driven/>` | `@EnableRabbit` when self-configuring |
| `<rabbit:listener ref="..." method="handle">` | `@RabbitListener` on the method, or keep `MessageListenerAdapter` |

**Role of `RabbitAdmin`:** Spring AMQP declares `Queue`, `Exchange`, and `Binding` beans on the broker when a `RabbitAdmin` managing the connection runs, typically when the AMQP connection opens. `@Bean` merely registers a descriptor in the `ApplicationContext`; it does **not** by itself create topology on the broker. Under Boot auto-configuration, an admin is usually provided; in non-Boot apps, declare a `RabbitAdmin` explicitly.

### 5.3. Without Spring Boot: Creating Infrastructure Explicitly

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class StandaloneRabbitInfrastructure {

    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        var cf = new CachingConnectionFactory("localhost");
        cf.setUsername("guest");
        cf.setPassword("guest");
        return cf;
    }

    @Bean
    RabbitAdmin amqpAdmin(CachingConnectionFactory rabbitConnectionFactory) {
        return new RabbitAdmin(rabbitConnectionFactory);
    }

    @Bean
    RabbitTemplate paymentTemplate(
            CachingConnectionFactory rabbitConnectionFactory) {
        RabbitTemplate template = new RabbitTemplate(rabbitConnectionFactory);
        template.setExchange("payments.x");
        template.setRoutingKey("payment.completed");
        return template;
    }
}
```

**This is an alternative** to Boot-managed infrastructure, **not extra configuration to run alongside** `spring.rabbitmq.*` auto-configuration. `guest` is for localhost only; production must externalize credentials, TLS, and configuration.

### 5.4. When Boot Auto-Configures RabbitTemplate

When using Boot without needing a custom template:

```java
import org.springframework.stereotype.Service;

@Service
class PaymentEventPublisher {
    private final RabbitTemplate template;

    PaymentEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String paymentId) {
        template.convertAndSend(
                "payments.x", "payment.completed", paymentId);
    }
}
```

Here exchange/routing key are passed **explicitly**, avoiding reliance on default template properties. If you use `template.convertAndSend(paymentId)` as in some legacy XML setups, preserve the default `exchange` and `routingKey` via Boot properties or a customizer, or messages may route elsewhere.

## 6. Migrating XML listener-container to @RabbitListener

### 6.1. Defining a Factory Matching the Legacy Configuration

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableRabbit
class PaymentListenerConfiguration {

    @Bean("paymentListenerFactory")
    SimpleRabbitListenerContainerFactory paymentListenerFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        return factory;
    }
}
```

**SMLC:** `concurrentConsumers=2`, `maxConcurrentConsumers=4` are consumer counts **per application instance**. Across 3 Pods, total consumers can scale up to 12 under load. `prefetch=10` caps unacked deliveries per consumer, not concurrent business callbacks.

`@EnableRabbit` enables annotation scanning in self-configured Spring contexts. When Boot provides the infrastructure, you may not need it, though adding it in self-managed config clarifies boundaries.

### 6.2. Migrating a POJO Handler to an Annotated Endpoint

Legacy XML:

```xml
<rabbit:listener-container connection-factory="rabbitConnectionFactory"
                           concurrency="2"
                           max-concurrency="4"
                           prefetch="10"
                           acknowledge="auto">
    <rabbit:listener id="paymentListener"
                     ref="paymentHandler"
                     method="handle"
                     queues="payments.completed.q"/>
</rabbit:listener-container>
```

New Java:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PaymentHandler {
    private final PaymentAuditService auditService;

    PaymentHandler(PaymentAuditService auditService) {
        this.auditService = auditService;
    }

    @RabbitListener(
            id = "paymentListener",
            queues = "payments.completed.q",
            containerFactory = "paymentListenerFactory")
    public void handle(String paymentId) {
        auditService.recordOnce(paymentId);
    }
}
```

`PaymentAuditService` is a hypothetical business service writing to DB with a unique constraint so redeliveries never duplicate effects. This **replaces** the `paymentHandler` bean in XML rather than adding a second consumer.

**Verify converters:** the XML `MessageListenerAdapter` path and the annotation path can perform argument conversion differently. With `String` and text content types, results usually match; with JSON DTOs, `__TypeId__` headers, method signatures, type inference, and converters may differ. Always test with **real message bytes/properties** rather than invoking the Java method directly.

### 6.3. Default Factory Name vs. Dedicated Factory Name

Spring AMQP looks for a bean named **`rabbitListenerContainerFactory`** as the default factory for `@RabbitListener` endpoints that omit `containerFactory`.

- If you name it `paymentListenerFactory` as shown, you **must** specify `containerFactory = "paymentListenerFactory"` on endpoints using it.
- If you want an application-wide default, name the bean `rabbitListenerContainerFactory` and ensure all endpoints accept the same settings.
- With multiple container/factory types, give clear business/protocol names and avoid unnecessary `@Primary`.
- In Boot, a default factory may already exist configured via properties; do not register a bean with the same name and unintentionally override it or cause Boot to back off.

### 6.4. Setting Concurrency on the Annotation

If the system needs another listener with its own concurrency:

```java
@RabbitListener(
        id = "fastPayments",
        queues = "payments.fast.q",
        containerFactory = "paymentListenerFactory",
        concurrency = "2-4")
public void fastHandle(String paymentId) {
    // ...
}
```

With **SMLC**, `concurrency="2-4"` sets a min–max consumer range for the endpoint, overriding the factory's concurrency. With **DMLC**, pass a single integer for `consumersPerQueue`, never `"2-4"`. Distinguish the two container types before copying XML settings.

### 6.5. Lower-Risk Option: Keep a Java Listener-Container Bean First

You can first translate XML into a **Java `SimpleMessageListenerContainer` bean** still using `MessageListenerAdapter` and the POJO handler, **without switching to `@RabbitListener` yet**:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.amqp.rabbit.listener.adapter.MessageListenerAdapter;
import org.springframework.context.annotation.Bean;

@Bean
SimpleMessageListenerContainer paymentLegacyContainer(
        ConnectionFactory connectionFactory,
        PaymentLegacyHandler paymentHandler) {

    var container = new SimpleMessageListenerContainer(connectionFactory);
    container.setQueueNames("payments.completed.q");
    container.setConcurrentConsumers(2);
    container.setMaxConcurrentConsumers(4);
    container.setPrefetchCount(10);
    container.setAcknowledgeMode(
            org.springframework.amqp.core.AcknowledgeMode.AUTO);

    var adapter = new MessageListenerAdapter(paymentHandler);
    adapter.setDefaultListenerMethod("handle");
    container.setMessageListener(adapter);

    return container;
}
```

This keeps the **adapter invoking a POJO method** closest to XML, simplifying behavioral parity testing. Once stable, migrate to a factory + `@RabbitListener`. Never run `paymentLegacyContainer` alongside the XML listener and annotation listener on the same queue in one instance.

**Different lifecycle:** a manually declared container bean is a Spring bean; a container created for `@RabbitListener` is managed by `RabbitListenerEndpointRegistry`, not a bean you can autowire directly by name. Monitoring or start/stop logic that previously looked up containers by bean ID must switch to the registry.

## 7. Mapping XML Attributes to Java: Do Not Overlook Semantics

| XML Namespace (Example) | Java / Annotation Equivalent | Pitfall |
|---|---|---|
| `type="simple"` | `SimpleRabbitListenerContainerFactory` | Do not accidentally switch to DMLC |
| `type="direct"` | `DirectRabbitListenerContainerFactory` | Concurrency uses `consumersPerQueue` |
| `concurrency="2"` | `setConcurrentConsumers(2)` | Per instance, not cluster-wide |
| `max-concurrency="4"` | `setMaxConcurrentConsumers(4)` | Applies only to SMLC |
| `consumers-per-queue="2"` | `setConsumersPerQueue(2)` | DMLC only |
| `prefetch="10"` | `setPrefetchCount(10)` | Do not confuse with concurrent callbacks |
| `acknowledge="auto"` | `setAcknowledgeMode(AUTO)` | Spring `AUTO` is container ACK, not RabbitMQ auto-ack |
| `acknowledge="manual"` | `setAcknowledgeMode(MANUAL)` or `@RabbitListener(ackMode="MANUAL")` | Listener must explicitly ACK/NACK all paths |
| `acknowledge="none"` | `setAcknowledgeMode(NONE)` | RabbitMQ auto-ack; unsafe if enabled accidentally |
| `channel-transacted="true"` | `setChannelTransacted(true)` on container | Does not create atomic RabbitMQ + DB transactions |
| `transaction-manager="..."` | `setTransactionManager(...)` if supported by API/container | Keep the right transaction manager and DB boundary |
| `auto-startup="false"` | `factory.setAutoStartup(false)` or `@RabbitListener(autoStartup="false")` | Cutover must start it explicitly |
| `task-executor="..."` | `factory.setTaskExecutor(...)` | Thread naming/sizing can impact concurrency |
| `receive-timeout="..."` | `setReceiveTimeout(...)` (SMLC) | Typically in milliseconds, not a business timeout |
| `default-requeue-rejected="false"` | `setDefaultRequeueRejected(false)` if supported | Causes major DLQ/retry behavior change |
| `idle-event-interval="..."` | `setIdleEventInterval(...)` | Omitting may break monitoring |
| `recovery-interval="..."` | `setRecoveryInterval(...)` on matching SMLC/factory | DMLC uses a different monitor/recovery mechanism |
| `missing-queues-fatal="..."` | `setMissingQueuesFatal(...)` | Affects startup/readiness |
| `exclusive="true"` | `container.setExclusive(true)` or endpoint per API | Do not run multiple replicas competing for exclusive |
| `admin="..."` | `container.setRabbitAdmin(...)` or declarable owner | Required for conditional/auto-delete queues |

Official docs include **property ↔ namespace attribute tables** per container marked for SMLC/DMLC. Some properties **have no direct namespace attribute**, and versions differ. Never assume "converting XML attribute names to camelCase is enough" if a factory lacks a setter; you may need `ContainerCustomizer` or a manual container bean.

### 7.1. Dedicated DMLC Example

```java
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean("directPaymentListenerFactory")
DirectRabbitListenerContainerFactory directPaymentListenerFactory(
        ConnectionFactory connectionFactory) {

    var factory = new DirectRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setConsumersPerQueue(2);
    factory.setPrefetchCount(10);
    return factory;
}
```

Use DMLC only if the legacy XML had `type="direct"` or you intentionally decided to **change container types separately**. DMLC has a different client thread model, recovery, and monitoring than SMLC. A pure syntax migration should never silently alter container types and semantics.

## 8. @RabbitListener and Declaring Topology via Annotations

You can keep `@Bean Queue/Exchange/Binding` separate from listeners, or attach declarables directly to the annotation.

### 8.1. Declaring Directly on the Endpoint

```java
import org.springframework.amqp.rabbit.annotation.Exchange;
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.QueueBinding;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class AnnotationPaymentListener {

    @RabbitListener(
            id = "annotatedPaymentListener",
            bindings = @QueueBinding(
                    value = @Queue(
                            value = "payments.completed.q",
                            durable = "true"),
                    exchange = @Exchange(
                            value = "payments.x",
                            type = "direct",
                            durable = "true"),
                    key = "payment.completed"))
    public void onPayment(String paymentId) {
        // Business service processes message.
    }
}
```

This is an **alternative** to `PaymentTopologyConfiguration` + the listener from Sections 5–6. **Do not register both `AnnotationPaymentListener` and `PaymentHandler` on the same queue** in tests expecting a single consumer.

**When do annotation bindings fit?** When endpoint and topology are simple, owned by the same team, and parameters rarely change.

**When should you use `@Bean` declarables?** When topology is shared across listeners/services, involves DLX, quorum queues, queue arguments, multiple bindings, conditional admins, broker-named queues, or IaC-managed topology. Annotations highlight listener addresses, not every broker policy.

### 8.2. queues, queuesToDeclare, and bindings Differ

| Syntax | Meaning |
|---|---|
| `@RabbitListener(queues="payments.completed.q")` | **Listen to an existing queue of that name**; queue must exist or be declared externally |
| `@RabbitListener(queuesToDeclare=@Queue(...))` | Declare the queue via annotation when a `RabbitAdmin` exists |
| `@RabbitListener(bindings=@QueueBinding(...))` | Declare queue/exchange/binding tied to the endpoint |
| `@RabbitListener(queues="#{paymentQueue.name}")` | Resolve queue name from a bean when SpEL/bean reference is needed |

**Common mistake:** turning XML `<rabbit:queue id="paymentQueue" name="payments.completed.q">` into `@RabbitListener(queues="paymentQueue")`. The `queues` string is the **broker queue name**, not the `@Bean` name; if the broker has no `paymentQueue`, listener startup can fail.

### 8.3. Never Use Anonymous Queues When Durability Is Required

An unnamed `@Queue` inside `@QueueBinding` can create an **anonymous/exclusive/auto-delete queue**. That works for transient pub/sub listeners, **not** work queues that must retain messages across restarts. Turning an XML named durable queue into an anonymous queue is a severe semantic regression.

### 8.4. Queue Arguments and Immutable Migrations

If the legacy XML used `x-queue-type=quorum`, `x-dead-letter-exchange`, TTL, max-length, priority, or other arguments, translate them equivalently via `QueueBuilder`/`@Argument` or manage them with RabbitMQ policies. Never keep the **same queue name** while changing **arguments**: RabbitMQ normally rejects inequivalent redeclarations with `PRECONDITION_FAILED`.

Example replacing a simple queue bean:

```java
@Bean
Queue durableQuorumPaymentQueue() {
    return QueueBuilder.durable("payments.completed.q")
            .quorum()
            .deadLetterExchange("payments.dlx")
            .deadLetterRoutingKey("payment.invalid")
            .build();
}
```

**This example is valid only if the broker already has a matching quorum queue or a separate queue-type migration plan.** Never swap the `paymentQueue()` bean in Section 5 with this snippet where the queue is currently classic, because code cannot convert classic → quorum in place. If using DLX, you must also provision the DLX, DLQ, and its binding.

## 9. Message Converters: Change XML Without Changing Wire Format

A subtle migration bug: legacy XML used `SimpleMessageConverter` or `Jackson2JsonMessageConverter`, while the new Java listener picks up a different converter and receives mismatched `String`/`byte[]`/JSON DTOs.

### 9.1. Two Conversion Layers on Annotated Methods

With `@RabbitListener`, there may be:

1. **AMQP `MessageConverter`:** body bytes + properties → Java payload.
2. **Spring Messaging argument conversion:** selects/coerces the argument for the annotated method.

Meanwhile, legacy `MessageListenerAdapter` invoked POJO methods via the adapter's converter contract. The two paths do not always infer the same target class from headers/type inference.

**Mandatory checks:**

- Are `contentType`/charset intact?
- Are Spring JSON type headers `__TypeId__`, `__ContentTypeId__`, and `__KeyTypeId__` handled the same way?
- Do interface/abstract DTOs need alias mappings?
- Are parse failures caught before the business method runs?
- Did JSON field names, enums, timestamps, or null handling change?

### 9.2. Jackson JSON Example for Spring AMQP 3.x

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean
Jackson2JsonMessageConverter paymentJsonConverter() {
    return new Jackson2JsonMessageConverter(
            "com.example.payment.messaging.dto");
}

@Bean("paymentJsonListenerFactory")
SimpleRabbitListenerContainerFactory paymentJsonListenerFactory(
        ConnectionFactory cf,
        Jackson2JsonMessageConverter paymentJsonConverter) {

    var factory = new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(cf);
    factory.setMessageConverter(paymentJsonConverter);
    factory.setConcurrentConsumers(2);
    factory.setPrefetchCount(10);
    return factory;
}
```

This converter accepts type metadata for the specified DTO package; check constructor/`trustedPackages` behavior for **your exact version**, and never enable wildcard `*` for untrusted messages. If publishers use a different converter, wire the matching converter into `RabbitTemplate` too.

### 9.3. Spring AMQP 4.x: Jackson 3 Is a Separate Change

Spring AMQP **4.0** introduces `JacksonJsonMessageConverter` and `DefaultJacksonJavaTypeMapper` based on **Jackson 3** (`tools.jackson.*` packages), while Jackson 2 classes such as `Jackson2JsonMessageConverter` are deprecated for removal in 4.0. Spring AMQP 4.0 also requires **Spring Framework 7**. This is a **library migration**, not an automatic consequence of moving from XML to Java.

If your app is on 3.x and you want to limit risk, migrate XML → Java first while keeping **the same version & converter**, verify tests pass, and upgrade Boot/Spring AMQP/Jackson in a separate pass. Avoid changing both axes at once so failures cannot hide among type mappers, method signatures, and framework upgrades.

## 10. ACK, Retry, DLQ, and Transactions: Settings Never to Alter Silently

### 10.1. AUTO, MANUAL, and NONE

| Legacy XML | New Java | Impact |
|---|---|---|
| `acknowledge="auto"` | `AcknowledgeMode.AUTO` | Spring ACKs after listener returns normally, subject to error handler/transaction |
| `acknowledge="manual"` | `AcknowledgeMode.MANUAL` | Method must call `Channel.basicAck/basicNack/basicReject` |
| `acknowledge="none"` | `AcknowledgeMode.NONE` | RabbitMQ considers deliveries ACKed immediately without waiting for business commit |

**Never confuse Spring `AUTO` with RabbitMQ auto-ack.** In Spring, `NONE` corresponds to broker no-ack. Accidentally switching `AUTO` to `NONE` during migration risks losing messages when handlers fail.

Manual listener example (use only when factory/endpoint selects `MANUAL`; do not run concurrently with `AUTO`):

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
        id = "manualPayments",
        queues = "payments.manual.q",
        containerFactory = "paymentListenerFactory",
        ackMode = "MANUAL")
public void onManualPayment(Message message, Channel channel)
        throws IOException {

    long tag = message.getMessageProperties().getDeliveryTag();

    try {
        // Process synchronously and commit DB in business service.
        paymentService.processOnce(message.getBody());
        channel.basicAck(tag, false);
    }
    catch (NonRetryablePaymentException ex) {
        channel.basicReject(tag, false); // DLX if queue is configured.
    }
    catch (RetryablePaymentException ex) {
        channel.basicNack(tag, false, true); // Demo; production needs backoff.
    }
}
```

`paymentService` and the exception classes are hypothetical application components. This illustrates **ACK placement**; production must guard against unexpected exceptions, failures during ACK, and hot requeue loops. Because the snippet shows a method outside a class, place it inside a Spring-managed component with injected services in a real project.

### 10.2. Retry Advice Chains Do Not Carry Over Automatically to Annotations

XML may declare a retry interceptor via `advice-chain`. Simply adding `@RabbitListener` without attaching the matching advice to the factory changes attempt counts and exhaustion behavior.

Distinguish:

- **Publisher-side retry:** `RabbitTemplate` and publisher confirms/returns; timeouts/network failures may leave outcomes unknown.
- **Consumer-side retry:** listener exceptions, backoff, advice chains, `defaultRequeueRejected`, DLQ.
- **Broker redelivery:** when a consumer/channel drops before ACK, messages can redeliver even if the listener already committed to DB.

When migrating:

1. Preserve the exact retry/backoff/error-classification policy in the first pass.
2. Check the recoverer on exhaustion: reject, republish to an error exchange, or forward to DLQ?
3. Never casually flip `defaultRequeueRejected=false` to "stop error log spam": messages can vanish if no DLX is configured.
4. Keep consumers **idempotent** on business keys, especially during rollouts where old XML Pods and new Java Pods share a queue.

### 10.3. Watch Out for Retry API Versions

Spring AMQP **4.0** shifts project retry utilities to Spring Core Retry instead of the earlier `spring-retry` dependency. If legacy XML declares `RetryOperationsInterceptor`/`RetryTemplate` beans from Spring Retry and the same PR bumps Spring AMQP major versions, **review breaking changes separately**. Do not copy `RetryInterceptorBuilder` snippets from 2.x/3.x docs into 4.x without reading the migration guide.

### 10.4. Transactions Between DB and RabbitMQ

`channelTransacted` enables RabbitMQ channel transactions. Even with a Spring DB `PlatformTransactionManager`, synchronizing commits with RabbitMQ is **best-effort one-phase**, not an atomic XA DB+broker transaction. Changing config syntax does not remove this limitation.

If a consumer commits DB and loses its ACK, the message can redeliver. If a producer commits DB and crashes before publishing, the event can be lost. For critical workflows, use **transactional outbox + idempotent inbox** instead of treating `@Transactional` as a silver bullet.

## 11. Migrating RPC and Reply Queues Requires Dedicated Testing

Some legacy XML configs define `<rabbit:template reply-queue="..." reply-address="...">` alongside `<rabbit:reply-listener/>`. Replacing it with `new RabbitTemplate(connectionFactory)` while forgetting the reply listener causes requesters to time out even though workers replied.

| Scenario | What to Preserve When Moving to Java |
|---|---|
| Default Direct Reply-To | Do not declare pseudo-queue `amq.rabbitmq.reply-to`; template manages its own reply container |
| Fixed reply queue | `setReplyAddress(...)`, listener container with `setMessageListener(rabbitTemplate)`, queue exists |
| RPC timeout | Matching `replyTimeout` and HTTP/worker time budgets |
| Custom correlation | `correlationId`, `userCorrelationId`, `correlationKey` (if legacy) |
| Returns/confirms | `mandatory`, publisher returns, `CorrelationData`, and callback ownership |
| Multiple requester Pods | Dedicated fixed reply queue **per requester instance/template**; never share competing consumers |

**Do not bundle RPC migration with switching to AMQP 1.0.** The new module's `RabbitAmqpTemplate` has different async/settlement APIs and warrants its own migration.

## 12. Partial Migration with @ImportResource: Keeping Clear Boundaries

You **do not need to migrate all XML in one commit**. Spring supports importing XML configuration into a Java context.

For example, keeping connection factory and `RabbitAdmin` in XML while migrating topology/handlers to Java:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.ImportResource;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;

@Configuration(proxyBeanMethods = false)
@EnableRabbit
@ImportResource("classpath:legacy-rabbit-infrastructure.xml")
class HybridRabbitConfiguration {
    // New Java beans load into the same ApplicationContext.
}
```

**Use hybrid mode only after auditing the remaining XML:** if `legacy-rabbit-infrastructure.xml` still declares the old `<rabbit:listener-container>`, adding `@RabbitListener` creates duplicate consumers. Lower risk by splitting XML into cleanly owned files:

```text
legacy-rabbit-infrastructure.xml  -> CF/admin/template (retained)
legacy-rabbit-listeners.xml       -> old listener containers (old profile only)
PaymentTopologyConfiguration      -> new Queue/Exchange/Binding (post-cutover)
PaymentListenerConfiguration      -> new listener factory + annotations
```

**Single-owner rule:** within one `ApplicationContext`, every bean name has one intentional definition, and every logical listener endpoint has **one registration**. Old and new Pods may share a queue as competing consumers during rolling updates, but that must be a **deliberate rollout choice**, not an accidental double import.

### 12.1. Hidden Bean Overrides

If XML declares `paymentTemplate` and Java also defines `@Bean("paymentTemplate")`, depending on Spring/Boot version you may hit startup bean-definition errors or silent overrides if allowed. **Do not enable bean overriding just to force a migration to start**; delete the matching XML bean, or give the new Java bean a temporary name and inject via `@Qualifier` during trials.

### 12.2. RabbitAdmin Can Be Duplicated

If both XML and Java create a `RabbitAdmin`, both admins may declare every `Queue`/`Exchange`/`Binding` bean visible in the Spring context. With identical declarations it may appear harmless, yet **conditional ownership, multiple brokers, or differing arguments** can trigger conflicts.

To keep ownership clean:

- Verify the actual admin count and each admin's connection factory.
- Use `Declarable.setAdminsThatShouldDeclare(...)` or `explicitDeclarationsOnly` as needed, or manage topology outside the app.
- For exclusive/anonymous queues, ensure the right connection/admin owner.
- Never turn namespace `declared-by` into "all admins declare everything" by forgetting the mapping.

## 13. Cutting Over Listeners Without Accidentally Running Two Consumers

### 13.1. Two Controllable Modes

**Legacy mode:**

```text
XML listener container = ENABLED
Java @RabbitListener   = DISABLED / bean not created
Publisher              = Unchanged
Topology owner         = Legacy XML/RabbitAdmin
```

**Java mode:**

```text
XML listener container = DISABLED / not imported
Java @RabbitListener   = ENABLED
Publisher              = Unchanged
Topology owner         = Ownership explicitly transferred
```

To achieve this, use `@Profile("rabbit-java-listener")` or `@ConditionalOnProperty` on **all new listener beans**, while importing legacy listener XML only on the complementary profile. This is application-designed gating—Spring AMQP has no built-in property that automatically "disables XML listeners when annotations exist".

### 13.2. Annotated Methods and Conditional Beans

Example:

```java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.messaging.java-listener.enabled",
    havingValue = "true")
class NewPaymentListener {

    private final PaymentAuditService service;

    NewPaymentListener(PaymentAuditService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "paymentListener",
            queues = "payments.completed.q",
            containerFactory = "paymentListenerFactory")
    public void onMessage(String paymentId) {
        service.recordOnce(paymentId);
    }
}
```

**This replaces `PaymentHandler` from Section 6**; do not keep both active in the same app if `PaymentHandler` is also an annotated endpoint. Ensure you also have a **mechanism excluding the XML listener** when the feature flag is on: `@ConditionalOnProperty` on the Java bean **does not** disable the XML listener.

Never put a business flag inside messages so "one consumer receives and skips": RabbitMQ already delivered the message to that consumer, and another consumer will not receive the same delivery just because the handler skipped it. Disabling the container or omitting the bean is the proper migration control.

### 13.3. Multiple Replicas and Rolling Updates

If during a rolling deploy some Pods run the XML listener and others run the Java listener on the same queue, they act as **competing consumers**. This rollout is valid when:

- Wire contracts, converters, ACKs, retries, and idempotency are **compatible**.
- Queues/topology are not redeclared with conflicting arguments across versions.
- There are no ordering assumptions handled differently by the two versions.
- Rollback/stop-drain procedures, per-`version` metrics, and business outcome checks are in place.

If you want to compare both versions **without letting the Java worker execute real work**, never run both consumers on the same queue and "watch" results: use a **separate shadow queue** with its own binding and ensure the shadow worker causes zero real business side effects.

## 14. Controlling Container Lifecycle After Migration

### 14.1. XML Container Beans vs. Annotation Registry

Listeners declared via `SimpleMessageListenerContainer` beans or the namespace can be controlled as beans/groups per how the parser creates them. With `@RabbitListener`, containers created by infrastructure live in `RabbitListenerEndpointRegistry` and are **not regular Beans** injectable by name:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
class PaymentListenerControl {
    private final RabbitListenerEndpointRegistry registry;

    PaymentListenerControl(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public boolean stop() {
        var container = registry.getListenerContainer("paymentListener");
        if (container == null) {
            return false;
        }
        container.stop();
        return true;
    }

    public boolean start() {
        var container = registry.getListenerContainer("paymentListener");
        if (container == null) {
            return false;
        }
        container.start();
        return true;
    }
}
```

Never expose `start/stop` to unauthenticated public requests. Across multiple replicas, the registry **only controls containers inside the local JVM**, not all Pods in a Deployment.

### 14.2. @RabbitListener id Is Not the Queue Name

`id="paymentListener"` identifies the endpoint in the registry and events/metrics; `queues="payments.completed.q"` is the broker queue name. Do not pass the queue name by mistake to `getListenerContainer("payments.completed.q")`.

If legacy XML used container groups, verify how `group` is configured on `@RabbitListener` or manage groups via the registry/scheduler. Never assume legacy XML group beans exist under the same bean names in the annotation model.

### 14.3. Graceful Shutdown and Prefetch

When shutting down a listener Pod:

- SMLC/DMLC attempt to finish in-flight messages within `shutdownTimeout`, per config and container type.
- If the Pod is killed or the connection drops before ACK, RabbitMQ can redeliver.
- `forceStop=true` (where supported) stops after the current message and requeues unprocessed prefetched messages.
- With `AUTO`, committing DB before losing ACK can still trigger redelivery; rely on unique business keys.

A "green" config migration that lengthens shutdown or increases requeues is still an operational change worth measuring.

## 15. Scenarios Involving Spring Boot 3.x / Spring AMQP 3.x and 4.x

Do not turn "XML → Java" into "must jump to the newest library at the same time". Stage it:

| Stage | Spring/Boot | Tasks | Acceptance |
|---|---|---|---|
| A. Baseline | Current running version | Snapshot configs, metrics, behaviors | Request/reply, ack/DLQ, consumer counts verified |
| B. Config only | **Same version** | XML → Java/annotations slice by slice | Contracts and side effects unchanged |
| C. Separate library upgrade | Upgrade via compatible BOM | Jackson, Retry API, JDK, Spring Framework | Compile/tests + integration/chaos tests |
| D. Optional protocol upgrade | Spring AMQP/RabbitMQ AMQP 1.0 support | Switch client/protocol only if genuinely needed | Separate migration with cross-protocol tests |

Spring AMQP 4.0 adds `spring-rabbitmq-client` (native RabbitMQ AMQP 1.0) and Jackson 3 APIs; this **does not** mean AMQP 0.9.1 XML must be rewritten before upgrading. Follow the matching Spring Boot BOM; never mix 3.x and 4.x dependencies just because both share the `spring-rabbit` name.

If older configs use Spring Retry (`org.springframework.retry.*`), check **"What's New 4.0"**: the framework moved project retry utilities to Spring Core Retry. Never paste legacy builder code into a major upgrade without reviewing breaking changes.

## 16. Step-by-Step Migration Plan

### Phase 0 — Lock Behavior and Prepare Rollback

1. Confirm all exchanges/queues/bindings, types/arguments/policies from RabbitMQ Management or IaC.
2. Record current Spring AMQP/Boot, converter, and retry library versions.
3. Capture baseline: queue ready/unacked, publish/ack rates, redeliveries, DLQ, listener success/error rates, p95/p99.
4. Document **message paths** and known edge cases such as consumer retries, late replies, and lost confirms.
5. Build integration tests with real RabbitMQ and a DB when business state mutates.
6. Design feature flags/profiles so you can **revert to XML listeners** if needed.

### Phase 1 — Migrate Topology and Producers First

1. Convert XML queues/exchanges/bindings to `@Bean`s **preserving exact broker names and arguments**.
2. Enforce **a single topology owner**; avoid creating uncontrolled admins.
3. Convert XML templates to Java beans / Boot properties; compare exchange, routing key, converter, mandatory, confirms/returns.
4. Leave listeners untouched first; verify all messages still route to the legacy queues.
5. Canary and watch publisher returns/errors; roll back on declaration mismatches.

### Phase 2 — Migrate Listeners with Fixed Contracts

1. Create a `SimpleRabbitListenerContainerFactory` matching XML (type, concurrency, prefetch, ACK, retry).
2. Migrate one POJO/adapter to `@RabbitListener` **in test/canary**.
3. **Disable/do not import the old XML listener** for that endpoint—never merely add the annotation.
4. Replay the exact test payload suite: text, JSON, invalid, duplicate, delayed.
5. Verify ACK/NACK/requeue/DLQ, DB commits, argument conversion, and consumer counts.
6. Perform controlled rolling updates while maintaining schema compatibility between old and new Pods.

### Phase 3 — Clean Up After Stabilization

1. Remove replaced XML beans/listeners and unused imports.
2. Do not delete XML beans **not yet migrated** just to shrink files.
3. Audit for bean name collisions, `RabbitAdmin` counts, registry IDs, and lifecycle controls.
4. Maintain mapping docs, rollback runbooks, topology owners, and tests.
5. Only after the syntax migration settles should you consider refactoring converters, retries, queue types, or major versions.

## 17. Regression Testing to Verify "Identical Behavior"

A unit test `new PaymentHandler().handle(...)` is insufficient: it bypasses broker routing, message conversion, container ACKs, and auto-declarations. Test across multiple layers:

| Test | Legacy XML | New Java | What Must Match |
|---|---|---|---|
| Bootstrapping | Loads XML | Loads Java config | Zero bean conflicts; clean context startup |
| Topology | Admin declares | Admin declares | Exchange types, queue args, bindings |
| Publish | Template sends | Template sends | Exchange/key, contentType/headers, body |
| Consumer count | XML container | Annotation factory | Consumers per replica match config |
| Happy path | POJO handler | `@RabbitListener` | Business logic commits once |
| Bad JSON/schema | Converter/adapter fails | Annotation converter fails | No commit; proper retry/DLQ |
| Transient DB error | Legacy retry policy | New retry policy | Identical attempts/backoff and ACK |
| Crash after commit | Broker redelivers | Broker redelivers | Idempotency prevents duplicate side effects |
| RPC reply | XML template/reply listener | Java template/reply listener | Correlation/reply timeout preserved |
| Missing queue on startup | SMLC/DMLC config | Factory config | Fatal/recovery policy preserved |
| Shutdown | XML container stop | Registry stop | Draining/requeue/final state |
| Multiple replicas | XML Pods | Java Pods | Queue load sharing, zero duplicate business runs |

### 17.1. Testcontainers Integration Skeleton

The test suite below uses Spring Boot 3.x / Spring AMQP 3.x, JUnit 5, and **Testcontainers 1.x** (`org.testcontainers.containers.RabbitMQContainer` package). With Testcontainers 2.x, artifacts/packages change; never mix 1.x/2.x dependencies.

```java
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@Testcontainers
@SpringBootTest
class PaymentMessagingMigrationIT {

    @Container
    static RabbitMQContainer broker =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", broker::getHost);
        registry.add("spring.rabbitmq.port", broker::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> "guest");
        registry.add("spring.rabbitmq.password", () -> "guest");
    }

    @Autowired RabbitTemplate rabbitTemplate;

    @Test
    void contextHasPublisher() {
        assertNotNull(rabbitTemplate);
        // Add topology + real send/consume assertions per business flow.
    }
}
```

This is a **skeleton**: beans must exist in the test application context, listener business services must be provided, and two endpoints must not listen on the same queue at once. Real tests should use Awaitility to await DB/state commits; `@RabbitListenerTest`/`spring-rabbit-test` helps test invocations, but cannot replace a real broker for ACK/DLQ/confirm checks.

### 17.2. Verifying Endpoint Count and Active Factory

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class PaymentListenerRegistrationTest {

    @Autowired RabbitListenerEndpointRegistry registry;

    @Test
    void containsExactlyOnePaymentEndpoint() {
        var container = registry.getListenerContainer("paymentListener");
        assertNotNull(container);
        assertTrue(registry.getListenerContainerIds()
                .contains("paymentListener"));
    }
}
```

The snippet above only inspects the **annotation registry** inside a Spring test context; it **will not detect** another XML container subscribed to the same queue. Also query active consumer counts from the broker, count listener beans, or send messages to prove only one logical endpoint runs. On Kubernetes, sum consumers across old and new Pods during rollouts.

### 17.3. Testing Conversion Errors and DLQ

1. Send valid payloads via the same exchange/key; verify the new handler receives and commits DB.
2. Send invalid payloads (contentType/JSON/schema); verify no commit and DLX/DLQ acts **per legacy policy**.
3. Inject transient DB errors then recover; measure retries/ACKs/redeliveries and business idempotency.
4. Send duplicate `eventId`/business keys; verify zero duplicate side effects.
5. Verify publisher returns on invalid routing keys when mandatory returns are enabled.
6. When DB transactions are used, drop the consumer after commit before ACK; assert redelivery replays safely.
7. Run the XML test profile and Java test profile in **two separate application contexts** and compare outcomes.

**Never run both profiles simultaneously against the same broker queue and same database unless intentionally testing competing consumers.** When measuring behavioral parity, isolate vhosts/test containers so one version's runs do not pollute the other's results.

## 18. Post-Migration Diagnostics

| Symptom | Common Cause | Check First |
|---|---|---|
| Every event processed twice | Both XML listener and `@RabbitListener` active, or publisher duplicates | Bean/container counts, `eventId`, inbox |
| Consumer count doubled | Duplicate listener registration or rolling surge | XML imports, registry IDs, Pod versions |
| `PRECONDITION_FAILED` on startup | Queue arguments/type changed | RabbitMQ queue properties vs. `QueueBuilder` |
| No messages reach listener | Queue name confused with bean ID, or wrong vhost/binding | Broker name in `queues`, topology |
| Bean definition conflict | XML and Java define the same ID | Bean registry, `@ImportResource`, Boot overriding |
| Starts fine, yet JSON DTO fails | Different converter/type mapper | ContentType, type headers, DTO signatures |
| Messages requeue forever | Advice/recoverer or `defaultRequeueRejected` omitted | Retry policy, exception types, DLX |
| Messages "vanish" on error | Accidentally switched `AUTO` → `NONE` or rejected without DLX | ACK mode, queue DLX, broker logs |
| Monitoring loses listener | Registry ID differs from bean ID | `RabbitListenerEndpointRegistry` |
| Slow startup / inactive consumer | `autoStartup`/`missingQueuesFatal` differs from XML | Factory properties, broker queue existence |
| DB/API overloaded | Concurrency × replicas increased | SMLC vs. DMLC, prefetch, Hikari pool |
| RPC timeouts after switch | Forgot reply queue/container/correlation | `replyAddress`, reply listener, Direct Reply-To |
| Missing new topology | Created `Queue` bean without `RabbitAdmin`/permissions | Active admin, vhost, connection lifecycle |
| Tests pass yet production fails | Tests lacked real broker or Boot-specific configs | Testcontainers, profiles, secrets |
| 4.x upgrade fails to compile | Spring Core Retry / Jackson 3 API differences | BOM version / migration notes |

### 18.1. Runtime Diagnostic Questions to Ask

- How many **`RabbitAdmin`** beans exist, and which broker/vhost does each connect to?
- Which queue type (classic/quorum), durability, and DLX arguments exist on the broker?
- Which endpoints appear in `RabbitListenerEndpointRegistry.getListenerContainerIds()`?
- Does the broker consumer count on `payments.completed.q` equal Pods × concurrency?
- Do message headers/contentTypes match before and after migration?
- When the listener throws, does the broker see ACK, NACK, redelivery, or DLQ?
- Are publisher confirms/returns configured on the actual template sending messages?
- During shutdown, do unacked counts linger or DLQ counts rise?

## 19. Anti-Patterns in XML → Java Migration

**Deleting XML and recreating topology from Java method names.** Bean names are not broker names; changing queue/exchange names strands existing messages.

**Adding `@RabbitListener` while keeping `<rabbit:listener-container>`.** Two competing consumers share the queue, skewing metrics and tests.

**Switching SMLC to DMLC and tuning concurrency at the same time.** That is no longer a syntax migration; it changes threading models, recovery, and parallelism.

**Moving all complex topology into annotation bindings.** Risks losing conditional admins, DLX policies, or clear ownership; `@Bean` and IaC still belong here.

**Assuming Boot auto-configuration automatically configures custom beans.** Manually constructed factories/templates may miss `spring.rabbitmq.*` properties applied to Boot's default factory; use Boot configurers or configure explicitly.

**Enabling bean overriding to mask duplicate definitions.** Hides ownership conflicts and makes runtime behavior dependent on configuration load order.

**Changing default Jackson converters without testing type headers.** Changes deserialized classes or fails before entering the listener method, affecting retry/DLQ.

**Upgrading Spring AMQP 4.x in the same PR as XML migration without separate rollback.** When failures happen, it is hard to isolate config syntax vs. Spring Framework 7, Jackson 3, Retry API, or client protocol.

**Assuming default retry/requeue stays identical.** Dropping one `defaultRequeueRejected` or advice chain can trigger poison loops or silent drops.

**Unit-testing only the handler method.** Misses exchange bindings, `RabbitAdmin`, converters, ACKs, reply containers, confirms, and real lifecycles.

**Switching classic to quorum inside `QueueBuilder` during a "refactor".** Queue types cannot convert in place; startup will fail.

**Cutting XML while forgetting auth/TLS/vhost/metrics.** Annotated methods running on localhost do not prove production equivalence.

## 20. Pre- and Post-Cutover Checklist

- [ ] Clear justification to migrate; if XML still works cleanly, avoid forced rewrites?
- [ ] **Inventoried** connection factories, admins, templates, topology, listeners, converters, ACK, retry, DLX, RPC, metrics, and profiles?
- [ ] Confirmed this is a **syntax migration**, without simultaneously changing major versions, protocols, or queue types?
- [ ] All queues/exchanges/bindings keep identical broker names, durability, arguments, and routing keys?
- [ ] Java bean IDs and broker resource names cross-checked explicitly?
- [ ] Exactly **one topology owner**; multiple admins and conditional declarations handled?
- [ ] Exactly **one logical listener endpoint** per app instance; XML and annotations never active together?
- [ ] Container type SMLC/DMLC, concurrency, prefetch, ACK, retry/backoff/recoverer, channel transactions, and startup flags equivalent?
- [ ] Message converters, `contentType`/charset, JSON type mappers, and trusted packages preserved accurately?
- [ ] `RabbitTemplate` keeps default exchange/routing key, mandatory, returns, confirms, and RPC reply timeout/queue?
- [ ] `@RabbitListener` has stable IDs, the right `containerFactory`, and updated registry/lifecycle controls?
- [ ] Audited Spring Boot auto-configuration alongside custom beans to avoid overlapping definitions?
- [ ] Tested valid payloads, converter errors, DB failures, retry/DLQ, redeliveries, RPC, and shutdown against a real RabbitMQ broker?
- [ ] Dashboards compare throughput, p95/p99, ready/unacked, redeliveries, DLQ, consumer counts, and unique business effects?
- [ ] Feature flags/profiles, XML rollback plan, and clean disablement of new listeners ready?
- [ ] Separate PRs/migration tests planned if upgrading to Spring AMQP 4.x / Jackson 3 / Spring Core Retry?
- [ ] Old XML deleted **only after** cutover stabilizes, without removing beans still in use?

**Conclusion:** migrating from the Spring AMQP XML namespace to Java/annotations is worthwhile only when it improves clarity and maintainability **without accidentally altering messaging semantics**. Inventory first, migrate layer by layer, keep single ownership for topology and listener registrations, cross-check converters/ACK/retry/transactions, test against a real broker, and deploy with a rollback path. `@Bean`, `@EnableRabbit`, and `@RabbitListener` do not replace publisher confirms, idempotency, retry/DLQ, and observability — they are simply another way to express configuration.

## Official References

- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): XML namespace, `RabbitAdmin`, declarables, conditional declarations, and Java mapping.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `<rabbit:listener-container>`, `MessageListenerAdapter`, container types, and consumer behavior.
- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@EnableRabbit`, `rabbitListenerContainerFactory`, `@RabbitListener`, and XML `<rabbit:annotation-driven/>`.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `queues`/`queuesToDeclare`/`bindings`, declaration annotations.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): Java property vs. namespace attribute tables, SMLC/DMLC, ACK/prefetch/retry/lifecycle.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `RabbitListenerEndpointRegistry`, start/stop, and container IDs.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): converters, type headers, serialization, and Jackson versions.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, transaction synchronization, and XA limitations.
- [Spring AMQP — Template](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, publisher confirms/returns, retries, and request–reply.
- [Spring AMQP 4.0 — What's New](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html): Spring Framework 7, Jackson 3, Spring Core Retry, and the new RabbitMQ AMQP 1.0 module.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `spring.rabbitmq.*`, auto-configured connection/template/listener factories, custom configurers.
- [Spring AMQP — Testing](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `@RabbitListenerTest`, test utilities, and testing with a broker.
