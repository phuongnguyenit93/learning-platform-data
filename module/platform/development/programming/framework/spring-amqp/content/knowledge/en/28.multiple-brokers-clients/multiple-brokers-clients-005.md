# Routing Sends/Receives and Corresponding Resources on Each Broker

When a Spring AMQP application works with a single RabbitMQ broker, developers usually care only about **exchanges**, **routing keys**, **queues**, and **bindings**. However, if the application connects to **multiple independent brokers**, an even more fundamental decision must happen first: *which broker and virtual host should this message be sent to?*

For example, the Order Service sends `OrderChanged` events to broker A, while the Billing Service sends `GenerateInvoice` commands to broker B. If you mistakenly use the `RabbitTemplate` pointing to broker A to publish `GenerateInvoice`, specifying the right exchange name `billing.commands` and routing key `invoice.generate` **will not make RabbitMQ forward the message to broker B**. Exchanges with the same name on different brokers are independent resources.

This lesson belongs to the **Multiple Brokers and Clients** chapter of the **SPRING_AMQP** module. We will configure multiple `ConnectionFactory`, `RabbitTemplate`, `@RabbitListener`, `RabbitAdmin`, and exchange–queue–binding beans, then analyze publish confirmations, ACKs, retries, dead-lettering, forwarding transactions, and monitoring for reliable asynchronous processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **two independent brokers**, **multiple nodes in the same RabbitMQ cluster**, and **multiple virtual hosts**.
2. Explain two-stage routing: **selecting a broker via connection factory**, then **selecting a queue via exchange, routing key, and binding** on that broker.
3. Declare two `CachingConnectionFactory` beans and two `RabbitTemplate` beans, injecting the right bean with `@Qualifier`.
4. Declare two listener container factories and explicitly specify `containerFactory` in `@RabbitListener`.
5. Scope `Queue`, `Exchange`, and `Binding` declarations to the right `RabbitAdmin` so resources are never created on the wrong broker.
6. Separate publisher confirms/returns, consumer ACKs, retries, DLX/DLQs, and connection recovery per broker.
7. Identify message-loss/duplicate windows when the application forwards data from broker A to broker B.
8. Design test scenarios for send/receive, misrouting, broker outages, recovery, and safe replay.

## 2. "Multiple Brokers" Can Mean Different Things

| Model | Resource scope | Suitable connection setup |
| --- | --- | --- |
| **One multi-node cluster** | Exchanges, queues, bindings, and virtual hosts belong to one logical cluster; storage and queue leader depend on queue type | Usually **one connection factory** with multiple node addresses or a cluster endpoint |
| **Two independent clusters/brokers** | Two systems with separate exchanges, queues, bindings, vhosts, and data lifecycles | **Two connection factories**, with corresponding templates and listeners |
| **Two virtual hosts on one broker/cluster** | Each virtual host has an independent exchange/queue/binding namespace | Usually requires a dedicated connection factory per virtual host |
| **Two brokers with Shovel/Federation** | Still separate; intentionally configured message-transfer flows exist | Requires explicit design of publish target, consume source, and forwarding mechanics |

**Multiple hosts in the same connection factory do not mean publishing to multiple business brokers.** A host list is typically used for connecting/failing over within a single cluster. If Order and Billing require independent resource domains, route using **separate connection factory beans**, not a single connection's node-switching mechanism.

Suppose our example environment is:

| Flow | RabbitMQ endpoint | Virtual host |
| --- | --- | --- |
| Order | `rabbit-orders.internal:5672` | `/orders` |
| Billing | `rabbit-billing.internal:5672` | `/billing` |

Host and vhost names are illustrative only. A queue named `orders.queue` on broker A is **a different queue** from a queue of the same name on broker B.

## 3. Two Layers of Message Routing

~~~mermaid
flowchart TD
    APP["Spring Boot application"]
    APP --> OT["ordersRabbitTemplate"]
    APP --> BT["billingRabbitTemplate"]
    subgraph O["Order Broker — /orders"]
      OE["orders.events exchange"] -->|"order.changed"| OQ["orders.events.queue"]
    end
    subgraph B["Billing Broker — /billing"]
      BE["billing.commands exchange"] -->|"invoice.generate"| BQ["billing.invoice.queue"]
    end
    OT -->|"ordersConnectionFactory"| OE
    BT -->|"billingConnectionFactory"| BE
    OQ -->|"ordersListenerFactory"| OL["@RabbitListener Order"]
    BQ -->|"billingListenerFactory"| BL["@RabbitListener Billing"]
~~~

The publish flow has **two layers**:

1. **Application selects the broker**: whichever `ConnectionFactory` the `RabbitTemplate` uses determines the broker/vhost over which the publish travels.
2. **Broker selects the queue**: on the chosen broker, the exchange evaluates the routing key and bindings to pick the target queue.

When you call:

~~~java
ordersTemplate.convertAndSend(
        "orders.events", "order.changed", event);
~~~

RabbitMQ uses **exchange `orders.events` on the Order broker**.

When you call:

~~~java
billingTemplate.convertAndSend(
        "billing.commands", "invoice.generate", command);
~~~

RabbitMQ uses **exchange `billing.commands` on the Billing broker**.

**There is no global routing key.** `"billing.commands"` contains no broker address, and `@RabbitListener(queues="billing.invoice.queue")` does not automatically locate the right broker by queue name either.

## 4. Designing Beans per Broker

Name beans explicitly to prevent configuration mix-ups:

| Role | Order | Billing |
| --- | --- | --- |
| Connection | `ordersConnectionFactory` | `billingConnectionFactory` |
| Publish | `ordersRabbitTemplate` | `billingRabbitTemplate` |
| Listener factory | `ordersListenerFactory` | `billingListenerFactory` |
| Topology declaration | `ordersRabbitAdmin` | `billingRabbitAdmin` |
| Main exchange | `orders.events` | `billing.commands` |
| Work queue | `orders.events.queue` | `billing.invoice.queue` |
| Binding key | `order.changed` | `invoice.generate` |

The examples below target Spring Boot 3.x and Spring AMQP 3.x with `spring-boot-starter-amqp`. Depending on your version, check the JSON converter API and supported options. Code snippets use the illustrative package `com.example.multibroker`. With multiple application-defined connection factories, do not assume every `spring.rabbitmq.*` property will apply automatically to both.

### 4.1. Externalizing Configuration

~~~yaml
app:
  rabbit:
    orders:
      host: rabbit-orders.internal
      port: 5672
      virtual-host: /orders
      username: ${ORDERS_RABBIT_USERNAME}
      password: ${ORDERS_RABBIT_PASSWORD}
    billing:
      host: rabbit-billing.internal
      port: 5672
      virtual-host: /billing
      username: ${BILLING_RABBIT_USERNAME}
      password: ${BILLING_RABBIT_PASSWORD}
~~~

`app.rabbit.*` is a **custom-defined** namespace. Spring Boot does not auto-create two connection factories merely because YAML has two branches. The code below injects these values via `@Value`. In production, credentials belong in a secret manager or environment variables; each broker should have dedicated permissions and TLS if required.

### 4.2. Creating Two `CachingConnectionFactory` Beans

~~~java
package com.example.multibroker;

import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class MultipleRabbitConnections {

    private static CachingConnectionFactory create(
            String host, int port, String vhost,
            String user, String password) {

        var factory = new CachingConnectionFactory(host, port);
        factory.setVirtualHost(vhost);
        factory.setUsername(user);
        factory.setPassword(password);

        // Publish outcomes are tracked independently per broker.
        factory.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);
        factory.setPublisherReturns(true);

        // Parameters below belong to the RabbitMQ Java client.
        factory.getRabbitConnectionFactory().setRequestedHeartbeat(30);
        factory.getRabbitConnectionFactory().setConnectionTimeout(5_000);
        return factory;
    }

    @Bean("ordersConnectionFactory")
    @Primary
    CachingConnectionFactory ordersConnectionFactory(
            @Value("${app.rabbit.orders.host}") String host,
            @Value("${app.rabbit.orders.port}") int port,
            @Value("${app.rabbit.orders.virtual-host}") String vhost,
            @Value("${app.rabbit.orders.username}") String user,
            @Value("${app.rabbit.orders.password}") String password) {
        return create(host, port, vhost, user, password);
    }

    @Bean("billingConnectionFactory")
    CachingConnectionFactory billingConnectionFactory(
            @Value("${app.rabbit.billing.host}") String host,
            @Value("${app.rabbit.billing.port}") int port,
            @Value("${app.rabbit.billing.virtual-host}") String vhost,
            @Value("${app.rabbit.billing.username}") String user,
            @Value("${app.rabbit.billing.password}") String password) {
        return create(host, port, vhost, user, password);
    }
}
~~~

`@Primary` is only a default bean-selection rule when an injection point asks for a single `ConnectionFactory`. **It does not replace business routing.** Publishers, consumers, and resource declarers must pick the right connection by name.

If the two brokers differ in heartbeats, TLS, caching, authentication, or network conditions, configure each factory with its own profile. Heartbeats only help detect dead connections; they do not guarantee in-flight publishes are automatically and safely replayed.

## 5. `RabbitTemplate` Sending to the Right Broker

One `RabbitTemplate` operates on one specific connection factory. Each flow should have a named template with its own converter configuration, or share a converter if message formats are compatible.

~~~java
package com.example.multibroker;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultipleRabbitTemplates {

    @Bean
    Jackson2JsonMessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean("ordersRabbitTemplate")
    RabbitTemplate ordersRabbitTemplate(
            @Qualifier("ordersConnectionFactory") ConnectionFactory factory,
            Jackson2JsonMessageConverter converter) {
        var template = new RabbitTemplate(factory);
        template.setMessageConverter(converter);
        template.setMandatory(true);
        return template;
    }

    @Bean("billingRabbitTemplate")
    RabbitTemplate billingRabbitTemplate(
            @Qualifier("billingConnectionFactory") ConnectionFactory factory,
            Jackson2JsonMessageConverter converter) {
        var template = new RabbitTemplate(factory);
        template.setMessageConverter(converter);
        template.setMandatory(true);
        return template;
    }
}
~~~

`setMandatory(true)` instructs the broker to return unroutable publishes under applicable conditions; it must be paired with publisher returns if the application wants to receive and handle return events. Publisher confirms/returns were enabled on both connection factories in Section 4.

### 5.1. Producer Injecting the Right Template with `@Qualifier`

~~~java
package com.example.multibroker;

import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class MultiBrokerPublisher {

    private final RabbitTemplate ordersTemplate;
    private final RabbitTemplate billingTemplate;

    public MultiBrokerPublisher(
            @Qualifier("ordersRabbitTemplate") RabbitTemplate ordersTemplate,
            @Qualifier("billingRabbitTemplate") RabbitTemplate billingTemplate) {
        this.ordersTemplate = ordersTemplate;
        this.billingTemplate = billingTemplate;
    }

    public void orderChanged(OrderChanged event) {
        ordersTemplate.convertAndSend(
                "orders.events", "order.changed", event);
    }

    public void generateInvoice(GenerateInvoice command) {
        billingTemplate.convertAndSend(
                "billing.commands", "invoice.generate", command);
    }

    public record OrderChanged(
            UUID eventId, String orderId, long version) {}

    public record GenerateInvoice(
            UUID commandId, String orderId) {}
}
~~~

Both messages are DTOs carrying **stable identifiers**. Creating a new event can generate a fresh UUID, but retrying **the same event** after a timeout must reuse the original `eventId`/`commandId`. When you must guarantee no event is lost after a DB commit, store the message in a transactional outbox and have a relay publish it.

### 5.2. What Happens When You Use the Wrong Template?

~~~java
// WRONG: using the Order broker connection to publish a Billing command.
ordersTemplate.convertAndSend(
        "billing.commands", "invoice.generate", command);
~~~

On the **Order broker**, one of the following can happen:

- Exchange `billing.commands` does not exist: the broker returns a publish-to-nonexistent-exchange error and may close the channel.
- The exchange exists, but no `invoice.generate` binding matches: the message reaches no queue; with mandatory/returns configured, the application can observe a returned message.
- An exchange and binding with **matching names** happen to exist: the message lands in a **queue on the Order broker**, making the bug harder to detect.

In all three cases, the exchange name `billing.commands` never causes the message to jump to the Billing broker. Therefore, verify outcomes **on the target broker/vhost**, not merely whether `convertAndSend()` returned without throwing.

## 6. `@RabbitListener` Receiving from the Right Broker

The annotation:

~~~java
@RabbitListener(queues = "orders.events.queue")
~~~

specifies the queue **by name**, containing neither host nor virtual host. When an application uses two connection factories, the listener needs a container factory that explicitly identifies the broker. Do not rely on a default `rabbitListenerContainerFactory` bean to infer the broker from the queue name.

### 6.1. Declaring Two Container Factories

~~~java
package com.example.multibroker;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultipleRabbitListeners {

    private static SimpleRabbitListenerContainerFactory create(
            ConnectionFactory factory,
            Jackson2JsonMessageConverter converter) {

        var listenerFactory = new SimpleRabbitListenerContainerFactory();
        listenerFactory.setConnectionFactory(factory);
        listenerFactory.setMessageConverter(converter);
        listenerFactory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        listenerFactory.setPrefetchCount(20);
        listenerFactory.setConcurrentConsumers(1);
        listenerFactory.setMaxConcurrentConsumers(3);
        return listenerFactory;
    }

    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            @Qualifier("ordersConnectionFactory") ConnectionFactory factory,
            Jackson2JsonMessageConverter converter) {
        return create(factory, converter);
    }

    @Bean("billingListenerFactory")
    SimpleRabbitListenerContainerFactory billingListenerFactory(
            @Qualifier("billingConnectionFactory") ConnectionFactory factory,
            Jackson2JsonMessageConverter converter) {
        return create(factory, converter);
    }
}
~~~

This configuration uses `AcknowledgeMode.AUTO`, meaning **Spring's listener container** ACKs after successful processing per container mechanics. This is not unconditional broker auto-ack. In production, the two factories may need different prefetch, concurrency, retry advice, error handlers, and limits.

### 6.2. Listeners Explicitly Specifying `containerFactory`

~~~java
package com.example.multibroker;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MultiBrokerConsumers {

    private final OrdersService ordersService;
    private final BillingService billingService;

    public MultiBrokerConsumers(
            OrdersService ordersService,
            BillingService billingService) {
        this.ordersService = ordersService;
        this.billingService = billingService;
    }

    @RabbitListener(
            queues = "orders.events.queue",
            containerFactory = "ordersListenerFactory")
    public void onOrderChanged(MultiBrokerPublisher.OrderChanged event) {
        ordersService.applyIdempotently(event);
    }

    @RabbitListener(
            queues = "billing.invoice.queue",
            containerFactory = "billingListenerFactory")
    public void onGenerateInvoice(
            MultiBrokerPublisher.GenerateInvoice command) {
        billingService.generateIdempotently(command);
    }
}
~~~

`OrdersService` and `BillingService` represent business services to be implemented. Under AUTO ACK, the listener should **wait** for the business transaction to commit before returning. If it merely hands off work to a thread pool and returns immediately, the container may ACK before side effects complete.

**ACKs and commits are not atomic across RabbitMQ and a database**. If the DB commits but the ACK never reaches the broker, the message may be redelivered after reconnect; idempotency by `eventId`/`commandId` is required.

## 7. `RabbitAdmin`: Managing Topology per Broker

Creating the right two templates/listeners is still not enough. In Spring AMQP, `Queue`, `Exchange`, and `Binding` beans describe topology, yet **do not carry a broker address**. `RabbitAdmin` is what uses a connection factory to declare the actual resources.

When a Spring context has **two `RabbitAdmin` beans**, if both auto-declare every `Declarable` without filtering, Order topology may be declared on Billing and vice versa. Even if resource names differ, this causes clutter, permission risks, or declaration failures.

### 7.1. Using Two Admins with Explicit Declarations

~~~java
package com.example.multibroker;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultipleRabbitAdmins {

    @Bean("ordersRabbitAdmin")
    RabbitAdmin ordersRabbitAdmin(
            @Qualifier("ordersConnectionFactory") ConnectionFactory factory) {
        var admin = new RabbitAdmin(factory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean("billingRabbitAdmin")
    RabbitAdmin billingRabbitAdmin(
            @Qualifier("billingConnectionFactory") ConnectionFactory factory) {
        var admin = new RabbitAdmin(factory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }
}
~~~

`setExplicitDeclarationsOnly(true)` instructs the admin to auto-declare only `Declarable` beans **explicitly assigned to that admin**. This is essential when a single Spring context contains multiple connection factories and multiple topology sets.

### 7.2. Binding Each `Exchange`, `Queue`, and `Binding` to the Exact Admin

~~~java
package com.example.multibroker;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultipleBrokerTopology {

    @Bean("ordersExchange")
    DirectExchange ordersExchange() {
        var exchange = new DirectExchange("orders.events", true, false);
        exchange.setAdminsThatShouldDeclare("ordersRabbitAdmin");
        return exchange;
    }

    @Bean("ordersQueue")
    Queue ordersQueue() {
        var queue = QueueBuilder.durable("orders.events.queue").build();
        queue.setAdminsThatShouldDeclare("ordersRabbitAdmin");
        return queue;
    }

    @Bean("ordersBinding")
    Binding ordersBinding(
            @Qualifier("ordersQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        var binding = BindingBuilder.bind(queue).to(exchange)
                .with("order.changed");
        binding.setAdminsThatShouldDeclare("ordersRabbitAdmin");
        return binding;
    }

    @Bean("billingExchange")
    DirectExchange billingExchange() {
        var exchange = new DirectExchange("billing.commands", true, false);
        exchange.setAdminsThatShouldDeclare("billingRabbitAdmin");
        return exchange;
    }

    @Bean("billingQueue")
    Queue billingQueue() {
        var queue = QueueBuilder.durable("billing.invoice.queue").build();
        queue.setAdminsThatShouldDeclare("billingRabbitAdmin");
        return queue;
    }

    @Bean("billingBinding")
    Binding billingBinding(
            @Qualifier("billingQueue") Queue queue,
            @Qualifier("billingExchange") DirectExchange exchange) {
        var binding = BindingBuilder.bind(queue).to(exchange)
                .with("invoice.generate");
        binding.setAdminsThatShouldDeclare("billingRabbitAdmin");
        return binding;
    }
}
~~~

After the application connects and `RabbitAdmin` runs declarations:

| Broker | Exchange | Queue | Binding |
| --- | --- | --- | --- |
| Order | `orders.events` | `orders.events.queue` | `order.changed` |
| Billing | `billing.commands` | `billing.invoice.queue` | `invoice.generate` |

Do not assign the admin to the queue while forgetting the binding. A queue that exists without the proper binding still receives no messages from the business exchange.

### 7.3. When Can `RabbitAdmin` Not "Auto-Fix" Topology?

- A queue with the same name but **different arguments** (such as queue type, DLX, or TTL) can cause the broker to return `PRECONDITION_FAILED` on redeclare.
- An exchange with the same name but a different type will conflict.
- User permissions might allow consuming without allowing declaring.
- Resources existing in **another vhost** still will not appear in the current connection's vhost.
- When a broker loses data/resources, redeclaring a queue **does not recover lost messages**.

If topology is managed by Terraform/operators or a platform team, disable auto-declare in the application; even then, verify exchange, queue, and binding existence before publishing/consuming.

### 7.4. Listener Recovery with Multiple Admins

A listener container can use `RabbitAdmin` during recovery/queue redeclaration when needed. With **multiple admins in the same Spring context**, explicitly configure the matching admin on the container when using auto-declare, or manage topology externally and disable container declaration by design. Never assume a container can guess the right admin from the queue name alone.

This is why assigning declarables to the right admin and testing recovery after a broker restart both matter: *resources declared correctly initially* are not enough if a recovery redeclaration picks the wrong broker.

## 8. DLX, Retries, and Error Resources per Broker

A DLX operates **within the RabbitMQ broker/vhost holding the message**. When an Order consumer rejects with `requeue=false`, the message can be dead-lettered to the DLX on **the Order broker**; it does not automatically travel to Billing's DLQ.

Example adding a DLX for Order:

~~~java
@Bean("ordersDlx")
DirectExchange ordersDlx() {
    var exchange = new DirectExchange("orders.dlx", true, false);
    exchange.setAdminsThatShouldDeclare("ordersRabbitAdmin");
    return exchange;
}

@Bean("ordersDlq")
Queue ordersDlq() {
    var queue = QueueBuilder.durable("orders.events.dlq").build();
    queue.setAdminsThatShouldDeclare("ordersRabbitAdmin");
    return queue;
}

@Bean("ordersDlqBinding")
Binding ordersDlqBinding(
        @Qualifier("ordersDlq") Queue queue,
        @Qualifier("ordersDlx") DirectExchange exchange) {
    var binding = BindingBuilder.bind(queue).to(exchange)
            .with("orders.failed");
    binding.setAdminsThatShouldDeclare("ordersRabbitAdmin");
    return binding;
}
~~~

To make the source queue actually use the DLX, **replace the body** of `ordersQueue()` in Section 7 with:

~~~java
var queue = QueueBuilder.durable("orders.events.queue")
        .deadLetterExchange("orders.dlx")
        .deadLetterRoutingKey("orders.failed")
        .build();
queue.setAdminsThatShouldDeclare("ordersRabbitAdmin");
return queue;
~~~

**Do not create a second queue bean with the same name and different arguments**. For an existing queue, changing DLX arguments may require a migration or an appropriate RabbitMQ policy. The Billing broker needs its **own** DLX and DLQ if the Billing flow has similar error-handling requirements.

| Policy | Order | Billing |
| --- | --- | --- |
| Transient error | Retry with backoff per Order DB | Retry per Billing API or Billing DB |
| Poison message | `orders.events.dlq` | `billing.invoice.dlq` |
| Replay ID | `eventId` | `commandId` |
| Monitoring | Order DLQ, message age | Billing DLQ, message age |
| Investigation | Impact on order state | Risk of duplicate invoicing |

Never let a poison message loop forever between a retry queue and a main queue. Each system needs a **retry budget** and a **terminal DLQ**. Replaying from a DLQ must preserve business IDs and enforce idempotency.

## 9. Publisher Confirms/Returns per Broker

Publisher confirms and returns belong to **the connection/channel where publishing occurs**. A confirm ACK from the Order broker says nothing about the state of the Billing broker.

Example confirming a Billing command publish:

~~~java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedBillingPublisher {

    private final RabbitTemplate billingTemplate;

    public ConfirmedBillingPublisher(
            @Qualifier("billingRabbitTemplate") RabbitTemplate billingTemplate) {
        this.billingTemplate = billingTemplate;
    }

    public void send(MultiBrokerPublisher.GenerateInvoice command)
            throws Exception {
        var correlation = new CorrelationData(
                command.commandId().toString());

        billingTemplate.convertAndSend(
                "billing.commands",
                "invoice.generate",
                command,
                message -> {
                    message.getMessageProperties().setMessageId(
                            command.commandId().toString());
                    return message;
                },
                correlation);

        var confirm = correlation.getFuture()
                .get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Billing Broker NACK: " + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                    "Billing command could not be routed");
        }
    }
}
~~~

This example requires `ConfirmType.CORRELATED` on `billingConnectionFactory`, publisher returns, and `billingTemplate.setMandatory(true)` as configured earlier. It illustrates checking publish status synchronously; high-throughput systems can handle confirms asynchronously.

**Do not conflate:**

- **Confirm ACK**: the broker acknowledged processing the publish according to its capabilities and persistence policy.
- **Return**: the message could not be routed under applicable mandatory rules.
- **Consumer ACK**: the consumer acknowledged the delivery to the broker.
- **Business commit**: side effects were durably persisted in the business system.

When the connection drops after publishing but before the caller receives a confirm, **the outcome is uncertain**. Retrying the same message with a stable ID is the safer strategy; consumers must block duplicate effects.

### 9.1. Publish Incident Matrix

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| Cannot connect to Billing broker | Host, port, TLS, vhost, credentials, or outage | `billingConnectionFactory`, connection logs |
| Publish fails with exchange not found | Wrong exchange or `RabbitAdmin` did not declare on the right broker | Billing topology, channel exception |
| Confirm ACK received but return present | Exchange exists, yet binding did not route | Routing key, queue, mandatory flag |
| Confirm timeout | Broker/network issue or lost confirm | Correlation, outbox, unknown state |
| Queue has messages but listener receives none | Container factory uses wrong connection, or consumer inactive | `containerFactory`, broker/vhost |
| Message received, business logic fails | JSON/schema/DB/service issue | Retries, consumer logs, and DLQ |

## 10. Connection Recovery: Isolating Two Failure Domains

Suppose the Billing broker disconnects while the Order broker remains up. Two connection factories keep two independent connection/channel sets:

~~~mermaid
sequenceDiagram
    participant O as Orders RabbitTemplate
    participant B as Billing RabbitTemplate
    participant R1 as Order Broker
    participant R2 as Billing Broker

    O->>R1: Publish OrderChanged
    B--xR2: Publish GenerateInvoice (connection lost)
    O->>R1: Continue processing Order
    Note over B,R2: Billing retry/reconnect
    B->>R2: Reconnect
    B->>R2: Republish with same commandId
~~~

Separating connections prevents a Billing broker transport error from **directly closing the Order connection**. Still, the application shares a JVM, CPU, heap, executors, and possibly a database: a reconnect storm on Billing can still indirectly affect Order.

Therefore, measure separately per broker:

- Connection/channel counts, heartbeat timeouts, reconnect attempts, time to first delivery.
- Publisher confirm timeouts/nacks/returns.
- Registered/active listeners, ready/unacked message counts, redeliveries.
- DLQ size and age of backed-up messages.
- Outbox pending age for Billing vs. Order destinations.
- Processing latency and business error rates.

Avoid a single shared `rabbitConnected=true` flag when only one of the two brokers is actually healthy. For apps with HTTP endpoints, readiness should reflect the dependencies of **the specific traffic path**; you do not necessarily want to restart the entire application whenever one broker has a brief outage.

## 11. Forwarding Between Broker A and Broker B

Sometimes an application acts as a **bridge**:

1. Consume `OrderChanged` from the Order broker.
2. Transform it into `GenerateInvoice`.
3. Publish the command to the Billing broker.
4. ACK the delivery on the Order broker.

This sequence carries risk because ACKing on A and publishing to B **do not belong to one atomic AMQP transaction across two brokers**.

~~~mermaid
flowchart LR
  OA["Order Broker: orders.events.queue"] --> L["Bridge consumer"]
  L --> DB["Inbox + Billing outbox in database"]
  DB --> R["Billing relay + publisher confirms"]
  R --> BB["Billing Broker: billing.invoice.queue"]
  BB --> BC["Billing consumer with dedup"]
~~~

If the bridge only does:

~~~java
@RabbitListener(
        queues = "orders.events.queue",
        containerFactory = "ordersListenerFactory")
public void bridge(MultiBrokerPublisher.OrderChanged event) {
    billingTemplate.convertAndSend(
            "billing.commands", "invoice.generate",
            convertToCommand(event));
}
~~~

then we must analyze:

| Window | Risk |
| --- | --- |
| ACK Order before publishing to Billing | Publish fails → **Billing command lost** |
| Billing publish succeeds, Order not yet ACKed | Source redelivers → **command published again** |
| Billing publish times out without confirm | Unknown whether Billing broker received it |
| Billing consumer commits DB, ACK never reaches broker | Consumer may redeliver and apply duplicate side effects |
| Billing down for long; bridge keeps requeuing on Order | Continuous retries, growing backlog and broker pressure |

### 11.1. Inbox + Transactional Outbox Pattern

If the bridge has a database, it can guarantee a durable intermediate step:

1. Order listener receives event `E42` with source `eventId`.
2. **In the same DB transaction**, insert `bridge_inbox(E42)` (unique) and insert `billing_outbox(C42, sourceEventId=E42)`.
3. After the DB commits, the listener returns so the container ACKs Order.
4. A relay reads the outbox, publishes command `C42` to the Billing broker, and waits for confirms/returns.
5. Upon proper confirmation, mark the outbox entry sent. On timeout/connection error, keep the outbox row for retry.
6. The Billing consumer processes **idempotently by commandId C42**.

~~~sql
CREATE TABLE bridge_inbox (
    consumer_name   VARCHAR(80) NOT NULL,
    source_event_id UUID NOT NULL,
    received_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, source_event_id)
);

CREATE TABLE billing_outbox (
    command_id      UUID PRIMARY KEY,
    source_event_id UUID NOT NULL UNIQUE,
    payload         TEXT NOT NULL,
    state           VARCHAR(16) NOT NULL DEFAULT 'NEW',
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

When Order event `E42` is redelivered, the unique constraint prevents creating a second command. `commandId` is generated once alongside the outbox row; on publish retries, the relay reuses **the same commandId** rather than minting a new UUID. Inbox and outbox writes must commit/roll back in **the same transaction and same database transaction manager**.

Even if the relay publishes successfully and crashes before marking `PUBLISHED`, resending can still happen. Thus this pattern targets **at-least-once publish + idempotent processing**, not automatic cross-broker "exactly once."

### 11.2. Bridging with Shovel or Federation

RabbitMQ supports broker-level bridging mechanisms such as **Shovel** or **Federation**. These are intentional configurations connecting brokers, with delivery and recovery semantics that must be verified against your actual version and policies:

- Two brokers **do not auto-sync** exchanges/queues just because names match.
- Source, destination, acknowledgments, retries, and access permissions must be defined explicitly.
- Bridging mechanisms do not by default guarantee zero duplicates or global ordering when one side fails.
- If a message produces business side effects, the target consumer still requires idempotency.

Choose an application bridge when you need validation/transformation/enrichment and durable business state; choose a broker bridge when the task is primarily messaging-layer transport. Never overload a default DLX with this responsibility.

## 12. Request–Reply Across Multiple Brokers

`RabbitTemplate.convertSendAndReceive()` sends a request and waits for a reply **on the connection factory of the template invoked**. Normally, reply-to/correlation is managed within one RabbitMQ system. Sending a request to the Order broker and expecting a reply back automatically from the Billing broker is a false assumption unless a reply bridge is explicitly engineered.

If RPC across multiple brokers is truly required, define:

- Stable `requestId`, `correlationId`, and message IDs across both sides;
- Request intake, reply emission, and reply queues/routes on each broker;
- `replyTimeout` bounds and late-reply handling;
- Idempotency when the caller retries after a timeout;
- Responsibility for handling commands that succeeded after the caller stopped waiting.

For long-running or high-assurance workflows, a **command + result event** pattern is usually much easier to operate than synchronous cross-broker RPC.

## 13. Observing Each Broker's Resources Properly

Because the same queue name can exist on multiple brokers/vhosts, every metric and log entry needs at least **broker/vhost/queue** labels or an equally unambiguous destination tag.

| Check | Order Broker | Billing Broker |
| --- | --- | --- |
| Endpoint/vhost | `rabbit-orders.internal /orders` | `rabbit-billing.internal /billing` |
| Connection bean | `ordersConnectionFactory` | `billingConnectionFactory` |
| Admin bean | `ordersRabbitAdmin` | `billingRabbitAdmin` |
| Exchange | `orders.events` | `billing.commands` |
| Work queue | `orders.events.queue` | `billing.invoice.queue` |
| Binding key | `order.changed` | `invoice.generate` |
| Producer | `ordersRabbitTemplate` | `billingRabbitTemplate` |
| Consumer factory | `ordersListenerFactory` | `billingListenerFactory` |
| DLQ if enabled | `orders.events.dlq` | `billing.invoice.dlq` |

When investigating a missing message, trace along:

~~~text
eventId / commandId
  → RabbitTemplate bean
  → ConnectionFactory bean
  → Broker host + virtual host
  → Exchange + routing key
  → Binding + queue
  → Listener containerFactory
  → Consumer ACK / business commit
~~~

Do not just check whether `convertAndSend()` threw an exception. Inspect **publisher returns**, confirms, queue ingress, deliveries, ACKs, DLQs, and database commits to see where the message stopped.

## 14. Hands-on Test Scenarios

The scenarios below should run against **two independent RabbitMQ brokers**. Use fixed brokers/vhosts and inspect resources directly on both sides.

### Scenario A — Send and Receive on the Right Broker

1. Start both brokers, vhosts, and authorized accounts.
2. Let `RabbitAdmin` declare the respective topologies.
3. Publish `OrderChanged` and `GenerateInvoice` via the two templates.
4. Verify Order events arrive only in the Order queue and Billing commands only in the Billing queue.
5. Verify the matching listeners process and ACK successfully.

**Expected:** message paths match the bean mapping table in Section 4.

### Scenario B — Intentionally Send with the Wrong Template

1. In a test environment, publish `invoice.generate` using `ordersRabbitTemplate`.
2. Observe the exchange-not-found error, publisher return, or unexpected queue.
3. Verify the Billing queue does not magically receive messages from the Order broker.
4. Restore the proper template.

**Expected:** proves exchange/routing key only have meaning inside the selected broker/vhost.

### Scenario C — `RabbitAdmin` Does Not Cross-Declare

1. Use recreatable test resources.
2. Start the application and let the admins auto-declare.
3. Verify the Order broker only holds Order topology managed by `ordersRabbitAdmin`.
4. Verify the Billing broker only holds Billing topology managed by `billingRabbitAdmin`.
5. Verify the bindings themselves, not merely queue existence.

**Expected:** `explicitDeclarationsOnly` combined with `adminsThatShouldDeclare` works properly.

### Scenario D — Identical Exchange Names on Both Brokers

1. Intentionally use the same exchange name on both brokers in a test environment.
2. Publish with the Order template.
3. Verify messages still enter only queues bound on the Order broker.
4. Cross-check the Billing broker state.

**Expected:** an exchange name is not a global resource identifier.

### Scenario E — Billing Broker Down, Order Still Running

1. Stop or block connectivity to Billing.
2. Publish new events to Order; verify that flow keeps working.
3. Send a Billing command and observe errors/timeouts.
4. If using an outbox, verify the command remains saved and is replayed after reconnect.
5. Measure Billing recovery time and backlog.

**Expected:** independent recovery works, and source data is not lost while Billing is down.

### Scenario F — Uncertain Confirm

1. Write a Billing command with `commandId=C42` into the outbox.
2. Trigger a connection drop after publishing but before confirm.
3. Let the relay retry **the same C42**.
4. Verify the Billing consumer does not issue two invoices.

**Expected:** unknown state is resolved safely via retries and idempotency.

### Scenario G — Wrong Binding on Target Broker

1. Temporarily remove the `invoice.generate` binding on the Billing queue.
2. Publish with mandatory/returns enabled.
3. Verify the message is returned or a routing failure is surfaced.
4. Restore the binding and retry with the same ID.

**Expected:** a confirm ACK is never misinterpreted as "consumer processed."

### Scenario H — Bridge Crashes Before Source ACK

1. Bridge receives `E42`, writing inbox and billing outbox in one DB transaction.
2. Commit, then simulate process crash before ACKing Order.
3. When Order redelivers `E42`, the unique constraint prevents creating a second command.
4. Relay still publishes from the outbox and Billing processes idempotently.

**Expected:** no lost commands and no duplicate business effects.

### Scenario I — Wrong Vhost/Credentials

1. Configure Billing with a nonexistent vhost or an under-privileged user in a test environment.
2. Observe Billing connection/admin/listener failures.
3. Verify Order keeps its own healthy connection.
4. Restore configuration and inspect resources after recovery.

**Expected:** distinguishes connection/permission errors from routing-key bugs.

### Scenario J — Separate DLQs on Each Broker

1. Declare DLX/DLQ on both brokers with proper bindings.
2. Publish failing messages into the source queue on each broker.
3. Exhaust retry budgets and reject with `requeue=false`.
4. Verify Order poison messages enter Order's DLQ and Billing poison messages enter Billing's DLQ.
5. Verify no dead-letters automatically cross brokers.

**Expected:** errors are observable and replayable per system.

## 15. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using one `RabbitTemplate` for all flows | Publishes to unintended broker | Dedicated templates + `@Qualifier` |
| Two connections, yet listeners use default factory | Consumer subscribes to wrong broker | Specify `containerFactory` on every listener |
| Both `RabbitAdmin` beans declare every `Declarable` | Cross-declared topology, permission errors, or wrong routes | `setExplicitDeclarationsOnly(true)` and assign declaring admin |
| Confusing cluster nodes with independent brokers | Using failover addresses instead of business routing | Clearly define cluster/vhost boundaries |
| Treating identical exchange names as the same resource | Messages never reach the other broker | Intentional bridging |
| Checking only confirm ACK | Misses missing bindings or business failures | Returns/mandatory, consumer ACK, business commit |
| Retrying events with a new UUID | Easily causes duplicate side effects | Keep IDs stable; use outbox and inbox |
| ACKing source before durable destination publish | Can lose messages on bridge crash | Transactional inbox/outbox and relay confirms |
| Sharing one health flag for two brokers | Fails to detect single-broker outage | Per-broker metrics and readiness |
| Treating DLQ as a cross-broker transfer route | Messages stay on the holding broker | Separate DLX/DLQ; Shovel/Federation/bridge when needed |
| Changing queue arguments and only restarting app | Redeclare fails due to inequivalent resources | Planned topology migration |

## 16. Pre-Production Checklist

- [ ] Clarify whether you are using two independent brokers, two vhosts, or nodes of one cluster.
- [ ] Create dedicated connection factories with proper host/vhost/credentials/TLS/heartbeat.
- [ ] Inject `RabbitTemplate` using `@Qualifier` instead of relying on defaults.
- [ ] Every `@RabbitListener` explicitly sets `containerFactory` pointing to its matching broker.
- [ ] Each broker has its own `RabbitAdmin`; declarables are bound to the right admin.
- [ ] Verify exchanges, queues, and **bindings** on the target broker/vhost.
- [ ] Publisher confirms/returns and mandatory are enabled and monitored per broker.
- [ ] Consumers ACK after commit; handlers are idempotent against duplicate deliveries.
- [ ] Bounded retries and separate DLX/DLQ per stream; replays reuse the same business ID.
- [ ] Cross-broker transfers use an inbox/outbox or bridge with well-defined delivery semantics.
- [ ] Metrics exist per broker/vhost: connections, queues, unacked, redeliveries, DLQ, outbox pending, E2E lag.
- [ ] Tested target broker down, wrong template/factory, cross-declaring admin, bad binding/vhost, and bridge crash.
- [ ] Migration plan exists when changing queue types, DLX, or incompatible arguments.

## 17. Summary

For **multiple independent RabbitMQ brokers**, routing always has **two layers**: the application chooses the **broker/vhost** via `ConnectionFactory` and `RabbitTemplate` or listener factory, and then the broker uses **exchanges, routing keys, and bindings** to route to queues. **Neither exchange names nor queue names can replace selecting the right connection factory.**

In **SPRING_AMQP**, configuration must be explicit: each broker gets its own `CachingConnectionFactory`, `RabbitTemplate`, `SimpleRabbitListenerContainerFactory`, and `RabbitAdmin`, while `Queue`, `Exchange`, and `Binding` beans are declared only on the owning broker. When the application moves messages between broker A and broker B, treat that path as a business workflow with **independent loss/duplicate windows** requiring confirms/returns, inbox/outbox, and idempotent consumers.

A reliable multi-broker system must answer: **Which connection sends the message? Which broker/vhost holds the target topology? Which listener receives it? Who declares those resources? And how will messages recover when only one broker fails?** Once those answers are clear, operations, retries, dead-lettering, and end-to-end observability can truly be verified.
