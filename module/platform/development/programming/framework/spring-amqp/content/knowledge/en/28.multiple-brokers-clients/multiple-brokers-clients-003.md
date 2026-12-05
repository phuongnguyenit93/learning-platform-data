# Multiple ConnectionFactory, RabbitTemplate, and Container Factory Beans

When an application must work with multiple RabbitMQ brokers, specifying **where to connect, where to publish, where to receive, and where to declare topology** is just as important as the message-processing logic itself. For example, a sales service publishes order events to the **Orders broker**, while also publishing audit records to the **Audit broker**. The two brokers have different hosts, virtual hosts, accounts, exchanges, queues, and delivery policies.

In the **SPRING_AMQP** module, this lesson belongs to the **Multiple Brokers and Clients** chapter. We combine `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, ACK/NACKs, retries, dead-lettering, and observability to build a reliable asynchronous system.

Four key components to understand:

- **`ConnectionFactory`:** creates and manages connections to one RabbitMQ target. `CachingConnectionFactory` is the commonly used implementation in Spring AMQP.
- **`RabbitTemplate`:** uses one connection factory to `send`, `convertAndSend`, run request/reply, and track publishes.
- **`RabbitListenerContainerFactory`:** creates listener containers that run `@RabbitListener`; determines connection, concurrency, prefetch, ACK/NACK, and error handling.
- **`RabbitAdmin`:** declares exchanges, queues, and bindings on the right broker/vhost. With multiple brokers, each admin's declaration scope must be restricted.

**Core principle:** Every processing path must specify **which factory connects**, **which template publishes**, **which container factory consumes**, and **which admin declares**. Exchange/queue names **do not automatically select** a broker.

## 1. Distinguishing Types of "Multiple Brokers"

| Scenario | Suitable architecture | Key point |
|---|---|---|
| One cluster, one virtual host, multiple message types | May only need one `ConnectionFactory` and multiple differently configured templates/factories | No need to open new connections solely for multiple queues |
| One cluster with two virtual hosts | Each vhost uses one `ConnectionFactory` | Queues/exchanges live in separate namespaces |
| Two independent RabbitMQ clusters | Two `ConnectionFactory` beans with separate templates/listeners/admins | A message sent to A does not automatically appear on B |
| Multiple nodes in the same cluster | One `CachingConnectionFactory` with a cluster endpoint list | `setAddresses` is not a fan-out to multiple brokers |
| Moving events from broker A to broker B | Dedicated bridge/relay with retries and deduplication | No shared AMQP transaction across two brokers |

**Example:** `orders.events` on broker A and `orders.events` on broker B are **two different exchanges** despite having the same name. Conversely, multiple connections to the same cluster/vhost can still share the same queue/exchange names on that broker.

Lesson diagram:

```text
                        Spring Boot application
       +---------------------------------------------------+
       |                                                   |
       | ordersConnectionFactory       auditConnectionFactory
       |        |                               |          |
       |   ordersTemplate                    auditTemplate |
       |   ordersListenerFactory             auditListenerFactory
       |   ordersAdmin                       auditAdmin    |
       +--------|------------------------------|----------+
                |                              |
                v                              v
        RabbitMQ A (/orders)              RabbitMQ B (/audit)
             orders.events                    audit.events
                  |                               |
           orders.created.work                audit.log.work
                  |                               |
           orders.created.dead                audit.log.dead
```

The two brokers can fail or recover at different times. A single generic "RabbitMQ connected" health check is insufficient to tell which path is broken.

## 2. List of Beans to Configure

We choose clear names to minimize confusion:

| Role | Orders Broker | Audit Broker |
|---|---|---|
| Connection | `ordersConnectionFactory` | `auditConnectionFactory` |
| Publisher | `ordersTemplate` | `auditTemplate` |
| Consumer factory | `ordersListenerFactory` | `auditListenerFactory` |
| Topology admin | `ordersAdmin` | `auditAdmin` |
| Main exchange | `orders.events` | `audit.events` |
| Work queue | `orders.created.work` | `audit.log.work` |
| DLX | `orders.dlx` | `audit.dlx` |
| Dead queue | `orders.created.dead` | `audit.log.dead` |

Bean names like `ordersTemplate` are **names in the Spring ApplicationContext**. Strings such as `orders.events` and `orders.created.work` are **names inside RabbitMQ**; you must pair them with a broker/vhost to identify the exact target.

Because each type has multiple beans, use `@Qualifier` when injecting and `containerFactory` on `@RabbitListener`. Relying on `@Primary` merely picks a default candidate—it does **not** create routing logic based on exchange or message.

## 3. Sample Configuration with Spring Boot 3.x / Spring AMQP 3.x

The Java 17+ examples below use **Spring Boot 3.x and Spring AMQP 3.x**. The multi-factory structure still applies in other versions, though you should check corresponding packages/APIs when upgrading major versions.

To avoid accidentally using default RabbitMQ beans, this lab declares every component manually and excludes Spring Boot's `RabbitAutoConfiguration`:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.amqp.RabbitAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;

@SpringBootApplication(exclude = RabbitAutoConfiguration.class)
@EnableRabbit
@EnableConfigurationProperties(BrokerEndpoints.class)
public class MultiBrokerApplication {
    public static void main(String[] args) {
        SpringApplication.run(MultiBrokerApplication.class, args);
    }
}
```

When excluding auto-configuration, the application does not rely on the default `RabbitTemplate` or `rabbitListenerContainerFactory`; the required beans are declared below. In projects that do not exclude it, review Boot-created beans, `@Primary`, and dependency injection to avoid unintended beans. Spring Boot supports default configuration via `spring.rabbitmq.*`, but will not automatically create two independent connections just because you add two custom property blocks.

### 3.1. Declaring the Two Broker Endpoints

```yaml
app:
  rabbit:
    orders:
      host: rabbit-orders.internal
      port: 5672
      virtual-host: /orders
      username: __ORDERS_USER__
      password: __ORDERS_PASSWORD__
    audit:
      host: rabbit-audit.internal
      port: 5672
      virtual-host: /audit
      username: __AUDIT_USER__
      password: __AUDIT_PASSWORD__
```

The strings `__ORDERS_USER__`, `__ORDERS_PASSWORD__`, `__AUDIT_USER__`, and `__AUDIT_PASSWORD__` are **placeholders to be replaced by values provided by a secret manager or environment variables**. With Spring property placeholders, you can reference environment variables in deployment configs. Never commit real accounts or passwords to the repository.

`virtual-host` is a RabbitMQ namespace, **not an HTTP path**. The broker must already have these vhosts created with proper permissions for the service accounts. Port 5672 illustrates plain AMQP TCP; production environments typically require TLS configuration, certificate/hostname verification, and the appropriate port.

We map `app.rabbit` into a record:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.rabbit")
public record BrokerEndpoints(Broker orders, Broker audit) {
    public record Broker(
            String host,
            int port,
            String virtualHost,
            String username,
            String password) {
    }
}
```

In real-world setups, add input validation to catch missing endpoints/credentials at startup rather than waiting for the first connection failure.

### 3.2. Creating Two CachingConnectionFactory Beans

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BrokerConnections {

    @Bean("ordersConnectionFactory")
    CachingConnectionFactory ordersConnectionFactory(BrokerEndpoints properties) {
        return create(properties.orders());
    }

    @Bean("auditConnectionFactory")
    CachingConnectionFactory auditConnectionFactory(BrokerEndpoints properties) {
        return create(properties.audit());
    }

    private static CachingConnectionFactory create(BrokerEndpoints.Broker b) {
        CachingConnectionFactory factory =
                new CachingConnectionFactory(b.host(), b.port());
        factory.setVirtualHost(b.virtualHost());
        factory.setUsername(b.username());
        factory.setPassword(b.password());

        // Publisher confirms and returns are enabled PER broker.
        factory.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);
        factory.setPublisherReturns(true);
        return factory;
    }
}
```

`CachingConnectionFactory` is the Spring AMQP wrapper around the RabbitMQ Java client. Each bean manages connection/channel resources for its own RabbitMQ target. Enabling confirms/returns on `ordersConnectionFactory` does not affect the audit broker; in this example, the helper enables them on both.

**Do not mix independent addresses into one factory to simulate two targets.** An endpoint list for the same cluster supports connection recovery, whereas choosing a broker by business domain is a separate responsibility.

### 3.3. Declaring Two RabbitTemplate Beans

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BrokerTemplates {

    @Bean("ordersTemplate")
    RabbitTemplate ordersTemplate(
            @Qualifier("ordersConnectionFactory") ConnectionFactory factory) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setMandatory(true);
        return template;
    }

    @Bean("auditTemplate")
    RabbitTemplate auditTemplate(
            @Qualifier("auditConnectionFactory") ConnectionFactory factory) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setMandatory(true);
        return template;
    }
}
```

`mandatory=true` asks the broker to return unroutable messages when return conditions apply. This helps catch publishes to an exchange without matching bindings, though **enabling the property alone does not mean the application handles returns**.

Templates can have different `MessageConverter`, request/reply timeout, retry, and callback settings. For instance, if Orders exchanges JSON DTOs while Audit receives plain text strings, ensure publisher and listener converters match each contract.

### 3.4. Two RabbitListenerContainerFactory Beans

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BrokerListenersConfig {

    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            @Qualifier("ordersConnectionFactory") ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("auditListenerFactory")
    SimpleRabbitListenerContainerFactory auditListenerFactory(
            @Qualifier("auditConnectionFactory") ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(5);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

`SimpleRabbitListenerContainerFactory` is the **container factory** for methods annotated with `@RabbitListener`. It does not directly determine the exchange/routing key at publish time. Each factory in this example points to its corresponding connection and has independent concurrency/prefetch settings.

`defaultRequeueRejected(false)` demonstrates a policy that sends failures to the DLQ when paired with the DLX in Section 4. Without a configured DLX, messages rejected without requeue may be dropped; production systems need bounded retries with backoff for infrastructure errors and explicit classification of business errors.

## 4. Declaring RabbitAdmin and Topology on the Right Broker

A major pitfall with two `RabbitAdmin` beans: by default, auto-starting admins can inspect every `Queue`, `Exchange`, and `Binding` bean in the context and **all try to declare them on their own broker**.

Spring AMQP helps constrain this via:

- `RabbitAdmin#setExplicitDeclarationsOnly(true)`: the admin only declares resources explicitly bound to it.
- `setAdminsThatShouldDeclare(admin)` on `Queue`, `Exchange`, `Binding`: selects which admin is allowed to declare the resource.
- `Declarables`: groups topology objects in the Spring context.

### 4.1. Admin for Each Broker

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BrokerAdmins {

    @Bean("ordersAdmin")
    RabbitAdmin ordersAdmin(
            @Qualifier("ordersConnectionFactory") ConnectionFactory factory) {
        RabbitAdmin admin = new RabbitAdmin(factory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean("auditAdmin")
    RabbitAdmin auditAdmin(
            @Qualifier("auditConnectionFactory") ConnectionFactory factory) {
        RabbitAdmin admin = new RabbitAdmin(factory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }
}
```

If you enable `explicitDeclarationsOnly` and **forget to assign the admin** to declarables, unmarked resources may not be auto-declared by either admin. Both steps are required.

### 4.2. Topology on the Orders Broker

```java
import org.springframework.amqp.core.*;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {

    @Bean
    Declarables ordersDeclarables(@Qualifier("ordersAdmin") RabbitAdmin admin) {
        DirectExchange main = new DirectExchange("orders.events");
        DirectExchange dlx = new DirectExchange("orders.dlx");

        Queue work = QueueBuilder.durable("orders.created.work")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.failed")
                .build();
        Queue dead = QueueBuilder.durable("orders.created.dead").build();

        Binding in = BindingBuilder.bind(work)
                .to(main).with("orders.created");
        Binding error = BindingBuilder.bind(dead)
                .to(dlx).with("orders.failed");

        main.setAdminsThatShouldDeclare(admin);
        dlx.setAdminsThatShouldDeclare(admin);
        work.setAdminsThatShouldDeclare(admin);
        dead.setAdminsThatShouldDeclare(admin);
        in.setAdminsThatShouldDeclare(admin);
        error.setAdminsThatShouldDeclare(admin);

        return new Declarables(main, dlx, work, dead, in, error);
    }
}
```

This topology is **declared only by `ordersAdmin` on Broker A / vhost `/orders`**. `ordersTemplate` and `ordersListenerFactory` also use A's connection factory. When the container receives a failed delivery and rejects without requeue, RabbitMQ A will dead-letter it along `orders.dlx → orders.created.dead`.

### 4.3. Topology on the Audit Broker

```java
@Configuration
public class AuditTopology {

    @Bean
    Declarables auditDeclarables(@Qualifier("auditAdmin") RabbitAdmin admin) {
        DirectExchange main = new DirectExchange("audit.events");
        DirectExchange dlx = new DirectExchange("audit.dlx");

        Queue work = QueueBuilder.durable("audit.log.work")
                .deadLetterExchange("audit.dlx")
                .deadLetterRoutingKey("audit.failed")
                .build();
        Queue dead = QueueBuilder.durable("audit.log.dead").build();

        Binding in = BindingBuilder.bind(work)
                .to(main).with("audit.recorded");
        Binding error = BindingBuilder.bind(dead)
                .to(dlx).with("audit.failed");

        main.setAdminsThatShouldDeclare(admin);
        dlx.setAdminsThatShouldDeclare(admin);
        work.setAdminsThatShouldDeclare(admin);
        dead.setAdminsThatShouldDeclare(admin);
        in.setAdminsThatShouldDeclare(admin);
        error.setAdminsThatShouldDeclare(admin);

        return new Declarables(main, dlx, work, dead, in, error);
    }
}
```

This example uses the same imports—`org.springframework.amqp.core.*`, `org.springframework.amqp.rabbit.core.RabbitAdmin`, `org.springframework.beans.factory.annotation.Qualifier`, `org.springframework.context.annotation.Bean`, and `org.springframework.context.annotation.Configuration`—as the previous section.

**Expected result to observe**:

| RabbitMQ | Exchange | Main queue | DLQ |
|---|---|---|---|
| Broker A, vhost `/orders` | `orders.events` | `orders.created.work` | `orders.created.dead` |
| Broker B, vhost `/audit` | `audit.events` | `audit.log.work` | `audit.log.dead` |

If Orders topology appears on the Audit broker or vice versa, check other `RabbitAdmin` beans, `explicitDeclarationsOnly`, `setAdminsThatShouldDeclare`, and annotation-based declarations.

### 4.4. queues and queuesToDeclare Are Not the Same

- `@RabbitListener(queues="orders.created.work")`: the listener **reads from the queue with this name**; naming a queue does not auto-create topology.
- `@RabbitListener(queuesToDeclare=@Queue("orders.created.work"))`: the annotation requests queue declaration and can coordinate with the appropriate admin.
- `@RabbitListener(bindings=@QueueBinding(...))`: the annotation can define queue/exchange/binding.
- Since Spring AMQP 2.3, for multiple brokers, the infrastructure supports the **`<container-factory-name>-admin`** admin bean naming convention when choosing which admin declares resources created by `queuesToDeclare`/`bindings`. This mechanism **does not apply to auto-declaring a queue specified only via `queues`**.

The lesson's examples declare topology via `Declarables`; the listeners below use `queues` to consume existing resources, avoiding reliance on implicit admin conventions.

## 5. Using @Qualifier to Send and containerFactory to Receive

### 5.1. Publisher Selecting the Right Template

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class MultiBrokerPublisher {
    private final RabbitTemplate orders;
    private final RabbitTemplate audit;

    public MultiBrokerPublisher(
            @Qualifier("ordersTemplate") RabbitTemplate orders,
            @Qualifier("auditTemplate") RabbitTemplate audit) {
        this.orders = orders;
        this.audit = audit;
    }

    public void orderCreated(String orderId) {
        orders.convertAndSend(
                "orders.events", "orders.created", orderId);
    }

    public void auditRecorded(String text) {
        audit.convertAndSend(
                "audit.events", "audit.recorded", text);
    }
}
```

**The code above does not yet wait for publisher confirms**. It illustrates picking the right broker via template; critical messages must use confirms/returns from Section 6 or a message relay. A single `convertAndSend` call does not broadcast to both brokers in parallel.

### 5.2. Two Consumers Selecting the Right Factory

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MultiBrokerConsumers {

    @RabbitListener(
            queues = "orders.created.work",
            containerFactory = "ordersListenerFactory")
    public void consumeOrder(String orderId) {
        System.out.println("Orders broker: " + orderId);
    }

    @RabbitListener(
            queues = "audit.log.work",
            containerFactory = "auditListenerFactory")
    public void consumeAudit(String auditText) {
        System.out.println("Audit broker: " + auditText);
    }
}
```

Each `@RabbitListener` specifies its declared `containerFactory` bean name. If you forget the attribute, Spring usually looks for a default bean named `rabbitListenerContainerFactory`; in this lesson's setup, no default factory exists so the endpoint may fail to initialize. In applications that do have a default factory, omitting `containerFactory` can even make the consumer run on **the wrong broker**.

In real production code, replace `System.out.println` with business services, observability, transactions, and idempotency. A successful listener under `AUTO` ack mode causes the container to acknowledge the delivery on **the corresponding broker's channel**—it cannot ACK a message on the other broker.

### 5.3. Wrong-Target Example

```java
// Wrong: Orders queue exists on A, but this factory connects to B.
@RabbitListener(
        queues = "orders.created.work",
        containerFactory = "auditListenerFactory")
public void wrongConsumer(String payload) {
}
```

This mistake can cause the consumer not to find the queue or to fail on startup. `ordersTemplate` still sends properly to A, while the listener listens on B: the two never meet. Proper testing must verify **the host/vhost of both publisher and consumer**, not just exchange/queue names.

## 6. Confirms, Returns, ACKs, and DLQs on Each Broker

### 6.1. Publishing and Waiting for Confirmation

With `CachingConnectionFactory.ConfirmType.CORRELATED`, `setPublisherReturns(true)`, and `RabbitTemplate.setMandatory(true)` configured, you can use `CorrelationData`:

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData correlation =
        new CorrelationData(UUID.randomUUID().toString());

ordersTemplate.convertAndSend(
        "orders.events", "orders.created", "ORDER-100", correlation);

CorrelationData.Confirm confirm =
        correlation.getFuture().get(10, TimeUnit.SECONDS);

if (!confirm.isAck()) {
    throw new IllegalStateException(
            "Broker A rejected publish: " + confirm.getReason());
}

if (correlation.getReturn() != null) {
    throw new IllegalStateException(
            "Broker A accepted publish but could not route to a queue");
}
```

In Spring AMQP 3.x, correlated publisher returns can be attached to `CorrelationData` before the confirm future completes. `confirm.isAck()` indicates that the broker acknowledged the publish under confirm semantics; it **does not guarantee** a consumer has processed the business work, and an ACK can occur even when the message has no route.

**A timeout does not mean the broker did not receive the message.** On retry, keep `messageId`/business ID stable and design idempotent consumers. For the Audit broker, check confirms/returns separately on **`auditTemplate`**.

### 6.2. Listener ACK/NACK and Dead-Lettering

With `AcknowledgeMode.AUTO`:

- Listener completes normally: the container ACKs the delivery on the broker bound to that factory.
- Listener throws an error: the container applies reject/requeue policy; in this example `defaultRequeueRejected(false)` allows the broker to forward the message to its own DLX if the topology is configured.
- Transient errors: use bounded retries with backoff; do not send every exception straight to the DLQ and do not enable infinite requeue.
- Connection drops right before ACK: the message may be redelivered; prevent duplicate processing in the service/DB.

DLX pairs are isolated: `orders.dlx` on A and `audit.dlx` on B. There is no default mechanism that moves dead-letters from A to B.

### 6.3. No Distributed AMQP Transaction Between Two Factories

Suppose a listener on A forwards a message to B:

```java
@RabbitListener(
        queues = "orders.created.work",
        containerFactory = "ordersListenerFactory")
public void forwardToAudit(String orderId) {
    auditTemplate.convertAndSend(
            "audit.events", "audit.recorded", "Created " + orderId);
}
```

After the publish to B, listener A returns and the container ACKs A. These are **two operations on two independent brokers**, not one atomic transaction:

| Failure point | What can happen |
|---|---|
| B receives the event, but A fails to ACK | A redelivers; B may receive duplicates |
| A ACKs before B actually receives/guarantees routing | B may miss an audit event |
| B is down while A remains up | The bridge must retry or persist send intent; there is no automatic sync |
| Setting `channelTransacted=true` on both A and B | Still two local AMQP transactions; they do not combine into XA |

To improve reliability, wait for B's confirm/return before ACKing A while maintaining event IDs/idempotency. For strong business consistency, use a **transactional outbox/relay** to durably record forwarding intent and retry; or evaluate Shovel/Federation depending on infrastructure goals. When bridging A→B, distinguish Broker B receiving the message from Service B ACKing and committing its business state.

## 7. Dynamic Routing with SimpleRoutingConnectionFactory

If an application has many brokers sharing an equivalent contract and must select the target at runtime, Spring AMQP provides `SimpleRoutingConnectionFactory` and `ConnectionFactoryContextWrapper`:

```java
@Bean
SimpleRoutingConnectionFactory routingConnectionFactory(
        @Qualifier("ordersConnectionFactory") ConnectionFactory orders,
        @Qualifier("auditConnectionFactory") ConnectionFactory audit) {
    SimpleRoutingConnectionFactory routing =
            new SimpleRoutingConnectionFactory();
    routing.setDefaultTargetConnectionFactory(orders);
    routing.setTargetConnectionFactories(
            Map.of("orders", orders, "audit", audit));
    return routing;
}

@Bean("routedTemplate")
RabbitTemplate routedTemplate(SimpleRoutingConnectionFactory routing) {
    return new RabbitTemplate(routing);
}

@Bean
ConnectionFactoryContextWrapper routingContext(
        SimpleRoutingConnectionFactory routing) {
    return new ConnectionFactoryContextWrapper(routing);
}
```

Relevant imports: `java.util.Map`, `org.springframework.amqp.rabbit.connection.ConnectionFactory`, `org.springframework.amqp.rabbit.connection.SimpleRoutingConnectionFactory`, `org.springframework.amqp.rabbit.connection.ConnectionFactoryContextWrapper`, and `org.springframework.amqp.rabbit.core.RabbitTemplate`.

When sending:

```java
routingContext.run("orders", () ->
        routedTemplate.convertAndSend(
                "orders.events", "orders.created", "ORDER-200"));

routingContext.run("audit", () ->
        routedTemplate.convertAndSend(
                "audit.events", "audit.recorded", "ORDER-200 created"));
```

`routingContext.run("audit", ...)` selects **connection factory/broker B**. Only then does broker B use the routing key `audit.recorded` to evaluate bindings. These are **two distinct layers of routing**.

Routing context is thread-bound: by default it does not propagate across `@Async`, task executors, or completions running on another thread. When using a dynamic template, ensure the context is scoped around each publish, the default target is chosen intentionally, and metrics are tagged per destination. For two fixed brokers as in our example, **two `RabbitTemplate` beans with `@Qualifier`** are easier to read and test.

## 8. Common Real-World Mistakes and How to Spot Them

| Configuration mistake | Symptom | Fix |
|---|---|---|
| Two `ConnectionFactory` beans but only one listener factory | Listeners run on an unintended broker | Set `containerFactory` explicitly on every `@RabbitListener` |
| Missing `@Qualifier` when injecting `RabbitTemplate` | `NoUniqueBeanDefinitionException` or wrong default template selected | Use consistent bean names and qualifiers |
| Wrong broker/vhost on one factory | Queue does not exist, permission error, or publishing to wrong namespace | Check host/vhost/credentials on each factory |
| Unscoped `RabbitAdmin` | A/B topology appears on both brokers or causes permission errors | `explicitDeclarationsOnly=true` and `setAdminsThatShouldDeclare` |
| Admin declares on A, template sends to B | B reports exchange not found, channel may close | Verify the admin–template–listener triad shares the same factory |
| Using `queues` without creating the queue | Container cannot find queue | Declare via `Declarables` or annotation declarations |
| Enabling confirms without checking publisher returns | Unroutable messages are still marked as sent | Enable `mandatory` and inspect returns via `CorrelationData` |
| Same queue name on A and B | Logs make it hard to tell which consumer is reading where | Include logical broker name, vhost, and queue in structured logs |
| B down while A is up | Only audit fails while orders keep running | Separate per-broker health/alerts and retry/outbox |
| Inconsistent retry/ACK in A→B bridge | Lost or duplicate messages | Wait for B's confirm, preserve event ID, make consumer idempotent |
| Competing queues/consumers | High prefetch/unacked counts, growing backlog | Tune consumer counts, channel caches, and load per broker |
| TLS/password config change | Reconnect fails on one factory | Watch auth errors, certificates, and secret rotation |

**Never log passwords, URIs containing passwords, or sensitive payloads.** For debugging, log logical broker names, vhost, exchange, queue, event ID/correlation ID, and concise exceptions; avoid adding event IDs as high-cardinality metric labels.

## 9. Security and Operating Two Connection Sets

### 9.1. Accounts and Permissions

Each RabbitMQ service account should have least-privilege permissions per vhost. Publishers need publish access to the right exchanges; consumers need read access to queues; admins need configure permissions only when the app actually auto-declares topology. If your organization provisions topology via IaC or an operator, separate declaration permissions from runtime accounts and adjust `RabbitAdmin`/auto-declaration accordingly.

In production, connect over TLS with hostname verification, use a secret manager for credential rotation, and tune timeouts/reconnect policies per broker. Do not merge into a single connection factory "to save connections" when two brokers have separate security boundaries.

### 9.2. Health and Metrics per Broker

| Metric | Meaning |
|---|---|
| Connection available / reconnect count A/B | Detects which specific broker/vhost is failing |
| Active listener containers A/B | Verifies consumers are running against the right target |
| Messages ready/unacknowledged per queue | Bottlenecks and unACKed delivery counts |
| Publish ACK/NACK and returns A/B | Which broker rejected or failed to route publishes |
| DLQ depth and retry attempts A/B | Business errors, poison messages, or infrastructure failures |
| Publisher confirm latency | Slow broker/network; tune timeouts per target |
| Channel count / cache hit/miss | Resource sizing per connection factory |
| Bridge/outbox backlog A→B | Latency and reliability when forwarding between brokers |

The RabbitMQ Management UI or Prometheus exporter reflects **broker-side** metrics; Micrometer/Actuator and Spring logs reflect **application-side** metrics. Tag metrics/logs with logical broker aliases to distinguish them, while avoiding high-cardinality label values.

### 9.3. Startup and Shutdown

An unavailable broker at startup can make associated listeners continuously reconnect or fail depending on container settings. Decide which workflows require both brokers up and which can keep running if one domain is degraded. Readiness checks should not conflate "Orders broker down" with "Audit broker down" if their operational impact differs.

On shutdown, stop accepting new messages, finish in-flight deliveries, wait for outstanding publisher confirms within an operational deadline, and close factories according to Spring's lifecycle. For a bridge, shutting down between publishing to B and ACKing A is a critical duplicate test case.

## 10. Hands-on Verification with Two Brokers

Prepare two independent RabbitMQ instances (or two isolated vhosts to simulate them) with appropriate accounts and permissions. Run the Spring Boot application with the configuration above, and open the RabbitMQ Management UI for each side.

### Exercise 1 — Verify Topology

On A, locate `orders.events`, `orders.created.work`, `orders.dlx`, and `orders.created.dead`. On B, locate `audit.events`, `audit.log.work`, `audit.dlx`, and `audit.log.dead`. Confirm neither broker has the other's exchanges/queues unless intentionally declared by another system.

### Exercise 2 — Independent Send and Receive

Invoke `publisher.orderCreated("ORDER-101")` and `publisher.auditRecorded("Created ORDER-101")`. The Orders listener must read from A; the Audit listener must read from B. Cross-check queue counters on each broker and logs containing the broker alias.

### Exercise 3 — Wrong Listener Factory

In a test environment, temporarily point `orders.created.work` to `auditListenerFactory`. Observe the queue missing on B (or not being consumed properly). Restore the correct factory and confirm messages from Broker A are received.

### Exercise 4 — Shut Down the Audit Broker

Stop B, attempt to publish an Audit event, and observe timeouts/errors/uncertain confirms. Meanwhile, the Orders flow on A should keep working. After B returns, verify reconnect, backlog, and retry/outbox behavior.

### Exercise 5 — Test Unbound Routing

Publish to `audit.events` with a wrong routing key. With `mandatory=true` and returns enabled, the app must detect the unroutable message; never mark a send successful solely based on a publisher confirm ACK.

### Exercise 6 — Isolated Dead-Lettering

Make the orders listener throw an exception; confirm the message lands in `orders.created.dead` on A. Make the audit listener throw an exception; confirm the message lands in `audit.log.dead` on B. Inspect `x-death` on each DLQ and verify there is no cross-broker transfer.

### Exercise 7 — Bridge and Duplicates

Create a listener on A that forwards messages to B with publisher confirms. Simulate B receiving successfully while the ACK to A fails. A may redeliver; verify the target consumer uses business/event IDs to prevent duplicate side effects.

### Exercise 8 — Verify Qualifiers and Observability

Try removing `@Qualifier` where two `RabbitTemplate` beans exist, and observe Spring failing to resolve a unique bean when `@Primary` is absent. Fix it with a qualifier, then check metrics/logs separating A and B.

**Pass criteria:** Every template, listener, and admin targets the right broker/vhost; failure of one broker does not leak messages onto the other; publishing uses confirms/returns; ACK/NACK/DLQ behave accurately; bridges enforce retry/idempotency strategies.

## 11. Self-Check Questions

1. How do the roles of `ConnectionFactory`, `RabbitTemplate`, `RabbitListenerContainerFactory`, and `RabbitAdmin` differ?
2. Why doesn't `CachingConnectionFactory.setAddresses` with two hosts substitute for publishing to two independent RabbitMQ brokers?
3. If `ordersTemplate` sends to A while `ordersListenerFactory` points to B, where will the consumer listen?
4. If both `RabbitAdmin` beans declare every `Declarable` by default, what risks arise?
5. How does `@RabbitListener(queues="...")` differ from `queuesToDeclare` regarding queue creation?
6. Why is `@Primary` insufficient to ensure the right broker in a multi-template system?
7. Does a publisher confirm ACK prove a message entered a matching queue?
8. In an A→B bridge, what happens if B receives the message but ACKing A fails?
9. Does `SimpleRoutingConnectionFactory` choose a broker or an exchange binding within one broker?
10. Which metrics should be tagged with the logical broker?

**Suggested answers:** (1) manages connections, publishes, manages listener containers, declares topology; (2) an endpoint list only supports connection/reconnect, not fan-out; (3) B; (4) cross-declaration/permission errors; (5) `queues` references an existing queue while `queuesToDeclare` creates a declaration; (6) it only selects a default bean; (7) no, you must also check returns; (8) A may redeliver, causing B to receive duplicates; (9) a broker/factory, not an exchange binding; (10) connections, confirms/returns, ready/unacked counts, retries, DLQs, consumers, and latency.

## 12. Summary

When a Spring AMQP application must interact with multiple RabbitMQ brokers or vhosts, declare **one `ConnectionFactory` per target**, then wire matching `RabbitTemplate`, `RabbitListenerContainerFactory`, and `RabbitAdmin` beans. Use `@Qualifier` and `@RabbitListener(containerFactory=...)` so send/receive paths are unambiguous; constrain `RabbitAdmin` using `explicitDeclarationsOnly` and `adminsThatShouldDeclare` to avoid declaring topology on the wrong broker.

One broker can fail while the other keeps running. Publisher confirms/returns, ACK/NACKs, retry/DLX, and monitoring must be evaluated **per broker**. When forwarding events across two brokers, you cannot rely on local AMQP transactions for exactly-once delivery; you need durable event IDs, idempotency, and, where appropriate, a transactional outbox/relay.

### References

- [Spring AMQP — Multiple Broker (or Cluster) Support](https://docs.spring.io/spring-amqp/reference/3.2/amqp/multi-rabbit.html): multiple connection factories, listener factories, RabbitAdmin conventions, and routing connections.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): conditional declarations, `explicitDeclarationsOnly`, `adminsThatShouldDeclare`.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory` and connection/channel caching.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ auto-configuration, `@RabbitListener`, and listener container factories.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirms, returns, acknowledgments, and reliability boundaries.
