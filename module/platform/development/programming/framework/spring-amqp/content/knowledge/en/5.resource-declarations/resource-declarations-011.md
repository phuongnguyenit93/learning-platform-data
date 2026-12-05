# Declaring Resources with Multiple Connection Factories or RabbitAdmins

When a Spring AMQP application uses only a single RabbitMQ connection factory, declaring `Exchange`, `Queue`, and `Binding` as Spring beans is usually straightforward: `RabbitAdmin` can automatically declare those resources on the broker when a connection is established. However, an application integrating with multiple brokers, multiple virtual hosts, or multiple `RabbitAdmin` instances must clearly control **which admin declares which resources, and on which connection**.

In the **SPRING_AMQP** module, this is part of **Resource Declarations**. The topic relates directly to sending messages with `RabbitTemplate`, receiving messages with `@RabbitListener`, routing via exchanges/bindings, as well as queues for retries, dead-lettering, and system observability. Declaring on the wrong broker or virtual host can cause a producer to send successfully while the consumer receives nothing, or cause the application to create an unintended topology.

## 1. Distinguish Four Concepts Before Configuring

| Component | Responsibility | What to Watch With Multiple Connections |
|---|---|---|
| `ConnectionFactory` | Provides AMQP connections to a specific broker/cluster and **virtual host**. | Two factories may point to two brokers or two vhosts on the same broker. |
| `RabbitAdmin` (`AmqpAdmin`) | Executes declare/inspect/delete commands for exchanges, queues, and bindings via its connection factory. | Each admin uses **the factory passed to its constructor**; name beans clearly for identification. |
| `Declarable` | Describes an AMQP object to declare (`Queue`, `Exchange`, `Binding`). | Can specify which admins are allowed to auto-declare it via `setAdminsThatShouldDeclare(...)`. |
| `RabbitTemplate` / listener container | Sends or receives messages using its configured connection factory. | Choosing a factory for publishers/consumers is **independent** of choosing an admin to declare topology. |

```mermaid
flowchart TB
    subgraph APP[Spring ApplicationContext]
        OCF[ordersConnectionFactory] --> OA[ordersAdmin]
        ACF[auditConnectionFactory] --> AA[auditAdmin]
        OT[ordersDeclarables] -. "specify ordersAdmin" .-> OA
        AT[auditDeclarables] -. "specify auditAdmin" .-> AA
        OCF --> OP[ordersRabbitTemplate / ordersListener]
        ACF --> AP[auditRabbitTemplate / auditListener]
    end
    OA --> OV[(RabbitMQ vhost /orders)]
    OP --> OV
    AA --> AV[(RabbitMQ vhost /audit)]
    AP --> AV
```

**A virtual host is an isolated RabbitMQ namespace.** The same queue name, such as `events.q`, can appear in two vhosts as two independent queues. `RabbitAdmin` does not synchronize messages between brokers/vhosts. To move messages from one region to another, the application or a broker-linking mechanism must actively transfer them.

## 2. Default Rules That Easily Cause Misdirected Declarations

Within the same `ApplicationContext`, `RabbitAdmin` by default considers **all `Queue`, `Exchange`, and `Binding` beans as well as objects inside `Declarables`**, rather than automatically limiting itself to resources "similarly named" to a connection factory. With multiple `RabbitAdmin`s, a resource without an explicit admin can be auto-declared by **every admin** once each admin connects and has auto-declaration enabled.

For example: `ordersAdmin` points to vhost `/orders` and `auditAdmin` points to vhost `/audit`. If you only write:

```java
@Bean
Queue ordersQueue() {
    return new Queue("orders.created.q", true);
}
```

then queue `orders.created.q` can be declared in **both `/orders` and `/audit`**. Having the bean named `ordersQueue` does not make Spring infer that it must use `ordersAdmin`.

Rules to remember:

| Configuration on `Declarable` | Default `ordersAdmin` (`explicitDeclarationsOnly=false`) | Default `auditAdmin` (`explicitDeclarationsOnly=false`) |
|---|---|---|
| No admin specified, `shouldDeclare=true` | May auto-declare | May auto-declare |
| `setAdminsThatShouldDeclare("ordersAdmin")` | Auto-declares | Skips |
| `setAdminsThatShouldDeclare("auditAdmin")` | Skips | Auto-declares |
| `setShouldDeclare(false)` | Skips | Skips |

If `explicitDeclarationsOnly=true` is set on both admins, **resources without an assigned admin name are skipped by both** during auto-declaration, while resources tagged with `ordersAdmin`/`auditAdmin` are still declared by their respective admin.

This table assumes the admin has permissions, `autoStartup` is enabled, and a broker connection exists. Creating Java beans successfully does not prove queues/exchanges have been created on RabbitMQ.

## 3. Practical Example: Two Connection Factories to Two Virtual Hosts

Suppose an application needs to separate two business domains:

- `/orders`: receives and processes order events at exchange `orders.events`, queue `orders.created.q`, routing key `order.created`.
- `/audit`: records business audit events at exchange `audit.events`, queue `audit.records.q`, routing key `audit.recorded`.

The two vhosts may live on the same RabbitMQ server or on two separate servers. We use two distinct configuration prefixes so addresses can be changed easily without modifying code.

### 3.1. Connection configuration

```yaml
# application.yml — custom example configuration
app:
  rabbit:
    orders:
      host: localhost
      port: 5672
      vhost: /orders
      username: ${ORDERS_RABBIT_USERNAME}
      password: ${ORDERS_RABBIT_PASSWORD}
    audit:
      host: localhost
      port: 5672
      vhost: /audit
      username: ${AUDIT_RABBIT_USERNAME}
      password: ${AUDIT_RABBIT_PASSWORD}
```

This `app.rabbit.*` property group is custom-defined by the example application, **not** Spring Boot's built-in multi-connection-factory properties. The `/orders` and `/audit` virtual hosts and accounts with matching permissions must be created/authorized on RabbitMQ beforehand. In Docker environments, `localhost` must be replaced with a hostname reachable from the application container.

Choose the **RabbitMQ AMQP 0-9-1 starter** matching your Spring Boot version. For **Spring Boot 3.x**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

For **Spring Boot 4.x** (following that version's starter naming), use the RabbitMQ AMQP 0-9-1 starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Do not confuse Spring Boot 4.x's `spring-boot-starter-amqp` (generic AMQP 1.0) with the RabbitMQ AMQP 0-9-1 starter used by `RabbitTemplate`, `RabbitAdmin`, and `@RabbitListener` in this example.

### 3.2. Declaring connection factories and two RabbitAdmins

```java
package com.example.multirabbit;

import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitConnectionsConfig {

    @Bean("ordersConnectionFactory")
    public CachingConnectionFactory ordersConnectionFactory(
            @Value("${app.rabbit.orders.host}") String host,
            @Value("${app.rabbit.orders.port:5672}") int port,
            @Value("${app.rabbit.orders.vhost}") String vhost,
            @Value("${app.rabbit.orders.username}") String username,
            @Value("${app.rabbit.orders.password}") String password) {
        return newFactory(host, port, vhost, username, password);
    }

    @Bean("auditConnectionFactory")
    public CachingConnectionFactory auditConnectionFactory(
            @Value("${app.rabbit.audit.host}") String host,
            @Value("${app.rabbit.audit.port:5672}") int port,
            @Value("${app.rabbit.audit.vhost}") String vhost,
            @Value("${app.rabbit.audit.username}") String username,
            @Value("${app.rabbit.audit.password}") String password) {
        return newFactory(host, port, vhost, username, password);
    }

    private static CachingConnectionFactory newFactory(
            String host, int port, String vhost,
            String username, String password) {
        CachingConnectionFactory factory = new CachingConnectionFactory(host, port);
        factory.setVirtualHost(vhost);
        factory.setUsername(username);
        factory.setPassword(password);
        return factory;
    }

    @Bean("ordersAdmin")
    public RabbitAdmin ordersAdmin(
            @Qualifier("ordersConnectionFactory") ConnectionFactory factory) {
        RabbitAdmin admin = new RabbitAdmin(factory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean("auditAdmin")
    public RabbitAdmin auditAdmin(
            @Qualifier("auditConnectionFactory") ConnectionFactory factory) {
        RabbitAdmin admin = new RabbitAdmin(factory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }
}
```

Two decisive details here:

1. Each `RabbitAdmin` is instantiated with **its exact** `ConnectionFactory` via `@Qualifier`. `ordersAdmin` operates on `/orders`; `auditAdmin` operates on `/audit`.
2. `setExplicitDeclarationsOnly(true)` instructs each admin to auto-declare only resources **designated for that admin**. This prevents untagged beans from being accidentally declared on the wrong vhost.

The bean names `ordersAdmin` and `auditAdmin` must exactly match the names passed to `setAdminsThatShouldDeclare(...)` in the next section. `explicitDeclarationsOnly` governs **automatic scanning and bean declaration**; if you directly call `ordersAdmin.declareQueue(...)`, that imperative call still requests queue declaration over `ordersAdmin`'s connection factory.

## 4. Assigning Each Exchange, Queue, and Binding to the Right RabbitAdmin

For static topologies, `Declarables` packages related resources into one bean, convenient when a system has many queues, bindings, and dead-letter exchanges. However, **grouping them inside a `Declarables` does not automatically pick an admin**; you still must assign it on each child object.

```java
package com.example.multirabbit;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitTopologyConfig {

    @Bean("ordersDeclarables")
    public Declarables ordersDeclarables() {
        DirectExchange exchange = new DirectExchange("orders.events", true, false);
        Queue queue = new Queue("orders.created.q", true);
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with("order.created");

        exchange.setAdminsThatShouldDeclare("ordersAdmin");
        queue.setAdminsThatShouldDeclare("ordersAdmin");
        binding.setAdminsThatShouldDeclare("ordersAdmin");

        return new Declarables(exchange, queue, binding);
    }

    @Bean("auditDeclarables")
    public Declarables auditDeclarables() {
        DirectExchange exchange = new DirectExchange("audit.events", true, false);
        Queue queue = new Queue("audit.records.q", true);
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with("audit.recorded");

        exchange.setAdminsThatShouldDeclare("auditAdmin");
        queue.setAdminsThatShouldDeclare("auditAdmin");
        binding.setAdminsThatShouldDeclare("auditAdmin");

        return new Declarables(exchange, queue, binding);
    }
}
```

The three `setAdminsThatShouldDeclare` calls in **each group** are intentional. If you forget to specify it on `Binding`, an admin with `explicitDeclarationsOnly=true` skips the binding, leaving the exchange and queue present while messages fail to route between them. If you forget it on `Queue` or `Exchange`, the binding may fail to declare due to a missing destination or source.

```mermaid
flowchart LR
    OD[ordersDeclarables] --> OE[orders.events]
    OD --> OQ[orders.created.q]
    OD --> OB[order.created binding]
    OE --> OA[ordersAdmin]
    OQ --> OA
    OB --> OA
    OA --> OV[(vhost /orders)]
    AD[auditDeclarables] --> AE[audit.events]
    AD --> AQ[audit.records.q]
    AD --> AB[audit.recorded binding]
    AE --> AA[auditAdmin]
    AQ --> AA
    AB --> AA
    AA --> AV[(vhost /audit)]
```

Instead of creating a `Declarables`, you can return individual `@Bean`s of type `DirectExchange`, `Queue`, and `Binding` and call `setAdminsThatShouldDeclare(...)` on each bean. That is an **equivalent organization** if the same declaration constraints are preserved. For the same resource, do not declare it twice in both styles just to have it scanned twice.

### When you want a resource to appear on multiple brokers

`setAdminsThatShouldDeclare(...)` accepts multiple admins:

```java
queue.setAdminsThatShouldDeclare("ordersAdmin", "auditAdmin");
```

That **intentionally declares the queue on both connections**, rather than configuring message replication between them. If you assign multiple admins to a queue, ensure dependent exchanges and bindings are also created in the right places; names and properties on each broker/vhost must be compatible.

### When you do not want any RabbitAdmin to auto-declare

```java
queue.setShouldDeclare(false);
```

`shouldDeclare=false` is typically used for resources managed by another infrastructure process, or when you do not want the application to alter topology automatically. In that case, if a listener needs the queue, ensure the queue actually already exists in the target broker/vhost. This property controls **auto-declaration from beans**; it does not forbid another piece of code from calling `AmqpAdmin.declareQueue(...)` manually.

## 5. Selecting the Same Connection Factory for RabbitTemplate and `@RabbitListener`

Assigning the right `RabbitAdmin` only solves **topology declaration**. At runtime, publishers and consumers must also point to the right broker/vhost via templates and listener container factories.

```java
package com.example.multirabbit;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableRabbit
public class RabbitClientConfig {

    @Bean("ordersRabbitTemplate")
    public RabbitTemplate ordersRabbitTemplate(
            @Qualifier("ordersConnectionFactory") ConnectionFactory factory) {
        return new RabbitTemplate(factory);
    }

    @Bean("auditRabbitTemplate")
    public RabbitTemplate auditRabbitTemplate(
            @Qualifier("auditConnectionFactory") ConnectionFactory factory) {
        return new RabbitTemplate(factory);
    }

    @Bean("ordersListenerContainerFactory")
    public SimpleRabbitListenerContainerFactory ordersListenerContainerFactory(
            @Qualifier("ordersConnectionFactory") ConnectionFactory factory) {
        SimpleRabbitListenerContainerFactory containerFactory =
                new SimpleRabbitListenerContainerFactory();
        containerFactory.setConnectionFactory(factory);
        return containerFactory;
    }

    @Bean("auditListenerContainerFactory")
    public SimpleRabbitListenerContainerFactory auditListenerContainerFactory(
            @Qualifier("auditConnectionFactory") ConnectionFactory factory) {
        SimpleRabbitListenerContainerFactory containerFactory =
                new SimpleRabbitListenerContainerFactory();
        containerFactory.setConnectionFactory(factory);
        return containerFactory;
    }
}
```

Example of a publisher sending events to vhost `/orders`:

```java
@Component
class OrderEventPublisher {
    private final RabbitTemplate template;

    OrderEventPublisher(@Qualifier("ordersRabbitTemplate") RabbitTemplate template) {
        this.template = template;
    }

    void sendOrderCreated(String eventJson) {
        template.convertAndSend("orders.events", "order.created", eventJson);
    }
}
```

Example of a consumer receiving from the queue in `/orders`:

```java
@Component
class OrderEventConsumer {

    @RabbitListener(
            queues = "orders.created.q",
            containerFactory = "ordersListenerContainerFactory",
            admin = "ordersAdmin")
    public void onOrderCreated(String payload) {
        System.out.println("Received order event: " + payload);
    }
}
```

For these two short Java snippets, import `org.springframework.stereotype.Component`, `org.springframework.beans.factory.annotation.Qualifier`, `org.springframework.amqp.rabbit.core.RabbitTemplate`, and `org.springframework.amqp.rabbit.annotation.RabbitListener` accordingly.

`containerFactory="ordersListenerContainerFactory"` determines **the consumer's** connection factory. `admin="ordersAdmin"` selects the admin the listener container uses when it needs to redeclare resources, especially for `auto-delete` queues and conditionally declared topologies. Selecting `admin` **does not automatically change** the listener's connection factory; to guarantee the right vhost, configure the container factory as well.

When multiple `ConnectionFactory`, `RabbitTemplate`, or listener factory beans of the same type exist, do not rely on Spring auto-selecting a bean. Use explicit `@Qualifier` and `containerFactory` names. `@Primary` can designate a default bean for certain injection points, yet **does not replace** assigning admins to resources that need declaration.

## 6. Auto-Declaration on Connect, Container Restart, and Disconnect

`RabbitAdmin` auto-declares `Declarable` beans in the `ApplicationContext` when the admin's connection opens. With `CachingConnectionFactory` in default channel cache mode, connection initialization can be triggered by a listener or publisher. That is why creating Java beans or calling `@Bean` is not enough to confirm queues exist on the broker.

```mermaid
sequenceDiagram
    participant App as Spring ApplicationContext
    participant CF as ordersConnectionFactory
    participant Admin as ordersAdmin
    participant MQ as RabbitMQ /orders
    App->>App: Create ordersDeclarables / auditDeclarables
    App->>CF: Connect to /orders
    CF->>Admin: Notify connection opened
    Admin->>Admin: Filter shouldDeclare and declaringAdmins
    Admin->>MQ: exchange.declare(orders.events)
    Admin->>MQ: queue.declare(orders.created.q)
    Admin->>MQ: queue.bind(order.created)
    Note over Admin,MQ: Do not declare audit.events / audit.records.q
```

When a connection recovers, the admin can redeclare managed resources to restore missing topology. However, this **does not replace** RabbitMQ durable/persistent policies and does not guarantee zero message loss across all failures.

A listener container may also try to redeclare missing queues at startup (especially auto-delete queues). When multiple admins exist in the context, specify the right admin rather than leaving the container in an ambiguous selection state. `@RabbitListener(admin="ordersAdmin")` is one way; with manual container setup, set the container's `rabbitAdmin` property accordingly.

`setExplicitDeclarationsOnly(true)` only restricts resources **automatically scanned** by the admin. If the application directly calls `ordersAdmin.declareExchange(...)`, `ordersAdmin.declareQueue(...)`, or `ordersAdmin.declareBinding(...)`, those commands still operate on vhost `/orders`. Distinguish the **declarative** flow (auto-scanned beans) from the **imperative** flow (code calling `AmqpAdmin` directly).

## 7. Verifying Results Across Two Virtual Hosts

Before running the example, create both vhosts and grant declare/exchange/queue permissions to the corresponding accounts in RabbitMQ; that step belongs to broker administration. Once the application connects to both vhosts, open RabbitMQ Management UI and switch between `/orders` and `/audit`:

| Vhost | Exchange Expected | Queue Expected | Binding Expected | Should NOT Appear |
|---|---|---|---|---|
| `/orders` | `orders.events` | `orders.created.q` | `order.created` → `orders.created.q` | Example's `audit.*` resources |
| `/audit` | `audit.events` | `audit.records.q` | `audit.recorded` → `audit.records.q` | Example's `orders.*` resources |

To verify via CLI on a machine authorized to run `rabbitmqctl`:

```bash
rabbitmqctl -p /orders list_exchanges name type durable
rabbitmqctl -p /orders list_queues name durable
rabbitmqctl -p /orders list_bindings source_name destination_name routing_key

rabbitmqctl -p /audit list_exchanges name type durable
rabbitmqctl -p /audit list_queues name durable
rabbitmqctl -p /audit list_bindings source_name destination_name routing_key
```

Next, send an `order.created` message via `ordersRabbitTemplate`; verify the `/orders` consumer receives it and `/audit` queues show no extra message from that event. Send an `audit.recorded` message via `auditRabbitTemplate` (using the audit group's exchange/routing key) and verify independently on `/audit`.

**Fault-detection test:** temporarily remove `queue.setAdminsThatShouldDeclare("ordersAdmin")` from the orders group config in a test environment. Because `ordersAdmin` has `explicitDeclarationsOnly=true`, the queue is no longer auto-declared by that admin. If the queue still appears, check whether it already existed beforehand or if another `RabbitAdmin` auto-declared it. Do not draw conclusions from a queue left over from a previous run.

## 8. Common Errors and How to Handle Them

| Symptom | Likely Explanation | Resolution |
|---|---|---|
| Queue unexpectedly appears in both vhosts | Resource has no declaring admin assigned; a default admin still auto-declares. | Call `setAdminsThatShouldDeclare(...)` on **exchange, queue, and binding**; enable `explicitDeclarationsOnly` on admins that need scoping. |
| Exchange created yet queue is missing | Forgot to assign admin to queue, or queue declaration failed. | Check `queue.getDeclaringAdmins()`, RabbitAdmin logs, and `configure` permissions on the vhost. |
| Both exchange and queue exist yet messages do not enter queue | Missing binding, wrong routing key, or binding skipped by admin. | Check binding key, `binding.setAdminsThatShouldDeclare(...)`, and binding list in the right vhost. |
| `NOT_FOUND - no queue` when listener runs | Listener points to wrong connection factory/vhost, or queue not declared yet. | Check `containerFactory`, `admin`, access permissions, and consumer vhost. |
| `PRECONDITION_FAILED` during declaration | Queue/exchange with the same name already exists with inequivalent properties (durable, auto-delete, arguments...). | Compare existing configuration; perform controlled topology migration—never arbitrarily delete queues holding data. |
| Multiple `ConnectionFactory` beans, Spring fails to pick one | Missing `@Qualifier`/`@Primary` or inappropriate auto-configuration. | Explicitly specify beans for admins, templates, and listener container factories. |
| No resources are created at all | `explicitDeclarationsOnly=true` yet no resources specify an admin; or no connection opened yet. | Check admin names and connection creation; inspect RabbitAdmin logs. |
| Startup reports error on one resource and skips subsequent resources | `RabbitAdmin` typically halts further declarations on unignored errors. | Fix the root error; consider `ignoreDeclarationExceptions` deliberately while monitoring `DeclarationExceptionEvent`. |

Do not enable `admin.setIgnoreDeclarationExceptions(true)` as a blanket workaround for configuration mismatches. This option can let other declarations proceed, yet can also leave topology **incomplete**. Observe errors and investigate root causes. In production systems, resource declaration permissions, argument changes, and migration strategies should be managed explicitly.

## 9. Extending to Retries, Dead-Lettering, Transactions, and Observability

When business flows require retries or dead-lettering, each connection domain usually needs its own resource group: work queue, retry queue, dead-letter exchange, dead-letter queue, and bindings. If the resource group belongs to vhost `/orders`, assign the right declaring admin to **every** related exchange/queue/binding, not just the main queue. A queue configured with a dead-letter exchange must reference an exchange in **the same virtual host**, unless a dedicated cross-domain message transfer mechanism is designed.

Publisher confirms and consumer acknowledgements also follow the publisher/consumer's connection; an admin declaring topology does not confirm that a message was sent, processed, or business-committed. For reliable flows, still configure confirms/returns, ACK/NACK, bounded retries, dead-lettering, and idempotent processing; if updating a database alongside emitting messages, consider a transactional outbox. These mechanisms **are not automatically enabled** merely by calling `setAdminsThatShouldDeclare(...)`.

For observability and reconciliation in multi-connection apps, tag logs and metrics with `broker`/`vhost`/`admin bean`, and inspect `ready`, `unacked`, redelivery counts, publisher returns, and DLQs in the right vhost. The same queue name across two vhosts does not represent one shared queue.

## 10. Hands-On Labs and Self-Assessment Questions

**Lab 1 — Detecting cross-declaration.** In a clean test environment, configure two admins with `explicitDeclarationsOnly=false` and a queue bean **without** an assigned admin. Connect to each vhost in turn and note where the queue is created. Then enable `explicitDeclarationsOnly=true` and add `setAdminsThatShouldDeclare("ordersAdmin")`; verify the queue appears only in `/orders`.

**Lab 2 — Missing binding.** In `ordersDeclarables`, temporarily remove `binding.setAdminsThatShouldDeclare("ordersAdmin")` while using `explicitDeclarationsOnly=true`. Predict and check the state of exchanges, queues, and bindings; restore the call to repair the message route.

**Lab 3 — Template pointing to the wrong vhost.** Try using `auditRabbitTemplate` to publish to `orders.events`. Analyze the error if the exchange does not exist in `/audit`; if an exchange with the same name happens to exist in the other vhost, explain why that behavior is even more dangerous because messages can enter unintended flows.

**Lab 4 — Listener recovering a queue.** Create a test queue configured with `auto-delete`, assign it to `ordersAdmin`, and select `ordersListenerContainerFactory` and `admin="ordersAdmin"`. Observe redeclaration behavior when the listener container starts and when the broker auto-deletes the queue; compare against using the wrong admin.

**Quick Questions:**

1. **Two `RabbitAdmin`s exist, and one `Queue` bean has no admin assigned; where is the queue declared?** By default, both admins can declare it wherever their respective connection factories point.
2. **Is calling `setAdminsThatShouldDeclare` only on the exchange enough?** No. You must govern queues and bindings too for a complete topology on the same broker/vhost.
3. **Does `@RabbitListener(admin="ordersAdmin")` force the consumer to use `/orders`?** No. The consumer's connection to a broker/vhost is determined by its **listener container factory**.
4. **Does `explicitDeclarationsOnly=true` block direct calls to `admin.declareQueue(...)`?** No. That property controls the set of `Declarable` beans scanned by the admin for auto-declaration.
5. **If two vhosts both have queue `orders.created.q`, do messages automatically appear in both?** No. They are two independent namespaces; moving messages across domains requires a dedicated design.

**Conclusion:** When Spring AMQP uses multiple connection factories or `RabbitAdmin`s, explicitly define three relationships: **`RabbitAdmin → ConnectionFactory`**, **`Declarable → declaringAdmins`**, and **`RabbitTemplate`/listener → connection factory**. Use `explicitDeclarationsOnly=true` alongside `setAdminsThatShouldDeclare(...)` to govern auto-declaration; always verify exchanges, queues, bindings, and messages on **the right broker or virtual host**.

### References

- Spring AMQP Reference — [Configuring the Broker (Conditional Declaration, Declarables)](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html).
- Spring AMQP Reference — [Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html).
- Spring Boot Reference — [AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html).
