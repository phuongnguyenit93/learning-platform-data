# RabbitAdmin Responsibility for Declaring the Right Resource Set

## 1. Why Must You Explicitly Scope RabbitAdmin in Multi-Broker Applications?

When a **Spring AMQP** application connects to a single RabbitMQ broker, we usually declare `DirectExchange`, `Queue`, and `Binding` as Spring beans, and let `RabbitAdmin` create them. `RabbitTemplate` sends messages to the exchange; `@RabbitListener` processes messages from the queue. This is straightforward because every component shares one `ConnectionFactory`.

Problems arise when an application uses **multiple RabbitMQ brokers, multiple virtual hosts, or independently managed connections**. For example:

- The **Orders** broker receives order creation commands on `orders.command.q`.
- The **Analytics** broker receives telemetry events on `analytics.events.q`.
- The application must publish to or consume from both brokers, yet **each RabbitAdmin must only declare resources belonging to its own broker**.

If you configure two `RabbitAdmin` beans without defining resource ownership, each admin can discover the exact same exchange/queue/binding beans in the `ApplicationContext` and **attempt to declare all of them** on the broker it manages. The consequences are unwanted queues appearing on the wrong broker, naming collisions, missing-permission errors, or incompatible declaration failures.

This lesson belongs to the **Multiple Brokers and Clients** chapter of the `SPRING_AMQP` module. The focus is partitioning `RabbitAdmin` responsibilities, binding each `Declarable` set to the right admin, configuring `RabbitTemplate` and listener containers on the right connections, and verifying the actual topology on each broker.

> **Principle:** `RabbitAdmin` determines **where topology is declared**; `RabbitTemplate` determines **where publishes go**; `@RabbitListener` via its listener container factory determines **where consumption occurs**. These three configuration paths must align, yet they are three separate responsibilities.

## 2. One Topology, Three Independent Decisions

Every exchange, queue, and binding belongs to **one specific virtual host on one specific broker**. The same name `orders.command.q` can exist in two independent virtual hosts and represent **two distinct queues**. RabbitMQ never automatically moves messages between two brokers merely because an exchange or queue shares a name.

```mermaid
flowchart LR
    subgraph APP["Spring Boot application"]
        PA["ordersTemplate"]
        LA["ordersListenerFactory"]
        RA["ordersAdmin"]
        PB["analyticsTemplate"]
        LB["analyticsListenerFactory"]
        RB["analyticsAdmin"]
    end
    subgraph A["Orders Broker / vhost orders"]
        AX["orders.command.x"] --> AQ["orders.command.q"]
    end
    subgraph B["Analytics Broker / vhost analytics"]
        BX["analytics.events.x"] --> BQ["analytics.events.q"]
    end
    PA -->|"publish"| AX
    RA -.->|"declare"| AX
    RA -.->|"declare"| AQ
    AQ -->|"consume"| LA
    PB -->|"publish"| BX
    RB -.->|"declare"| BX
    RB -.->|"declare"| BQ
    BQ -->|"consume"| LB
```

| Spring AMQP Component | Bound to | Responsibility | Error if misconfigured |
| --- | --- | --- | --- |
| `ConnectionFactory` | Broker address, credentials, virtual host | Opens connections/channels to target | Accesses wrong broker/vhost |
| `RabbitAdmin` | One `ConnectionFactory` | Declares assigned exchanges/queues/bindings | Topology appears in wrong environment or is missing in the right one |
| `RabbitTemplate` | One `ConnectionFactory` | Publishing, request/reply, and client AMQP operations | Sends messages to a different broker from where the queue lives |
| `RabbitListenerContainerFactory` | One `ConnectionFactory` | Builds containers for `@RabbitListener` | Listener looks for queue on wrong broker |
| `Declarable` | Exchange/queue/binding name and permitted admins | Describes a resource to create | Resource is unintentionally declared by all admins |

An application may target **two physical brokers**, or **one broker with two vhosts**. In either case, configuring multiple `ConnectionFactory`/`RabbitAdmin` beans makes sense because each vhost is an isolated namespace and permission scope.

## 3. How Does RabbitAdmin Scan Declarables by Default?

`RabbitAdmin` implements `AmqpAdmin`. When operating with `CachingConnectionFactory` in `CHANNEL` cache mode, the admin can automatically declare Spring beans representing `Exchange`, `Queue`, `Binding`, and objects grouped in `Declarables` when a connection is established, as well as when a connection is lost and recovered.

Normally an application has **one admin**, so declaring all such beans makes sense. When **multiple RabbitAdmin** beans exist, default behavior must be constrained:

```text
ApplicationContext:
  - ordersAdmin       --> Orders Broker
  - analyticsAdmin    --> Analytics Broker
  - orders.command.x
  - orders.command.q
  - analytics.events.x
  - analytics.events.q

Without declaration scoping:
  ordersAdmin may try to declare analytics.events.* too
  analyticsAdmin may try to declare orders.command.* too
```

For this problem, Spring AMQP offers three coordinating mechanisms:

1. `Declarable#setAdminsThatShouldDeclare(...)`: explicitly states **which admin is allowed to declare** an exchange, queue, or binding.
2. `RabbitAdmin#setExplicitDeclarationsOnly(true)`: instructs the admin to auto-declare only objects **explicitly assigned** to it.
3. `Declarable#setShouldDeclare(false)`: excludes a declaration from **auto-declaration** when infrastructure is managed externally.

### Understanding `setAdminsThatShouldDeclare`

When declaring:

```java
ordersQueue.setAdminsThatShouldDeclare("ordersAdmin");
```

we are saying: **`ordersAdmin` is the designated admin for this queue**. `analyticsAdmin` must not create it. The admin list can hold **bean names or admin references**; using bean names typically keeps topology configuration independent of bean creation order.

This must be applied to **exchanges, queues, and bindings alike**. Assigning only the queue to the right admin while forgetting the binding can cause another admin to try declaring the binding when the endpoint does not exist.

### Why Is `explicitDeclarationsOnly=true` Also Needed?

When `explicitDeclarationsOnly=false` (the default), a `RabbitAdmin` can still declare `Declarable` beans **that specify no admin**. With two admins, forgetting `setAdminsThatShouldDeclare` on a single new bean brings back cross-declaration risk.

Setting `explicitDeclarationsOnly=true` on **both admins** means:

```text
ordersAdmin:
  declares only Declarables explicitly assigned "ordersAdmin"

analyticsAdmin:
  declares only Declarables explicitly assigned "analyticsAdmin"

Declarable without an assigned admin:
  is not auto-declared by either of these admins
```

This configuration is valuable when strict permission boundaries are required. Its trade-off: **forgetting to assign an admin means the resource will not be declared**, leading to `NOT_FOUND` errors in listeners/publishers. Always verify topology after deployment.

## 4. Complete Configuration: Two ConnectionFactory Beans, Two RabbitAdmin Beans

Examples use Spring Boot, Java 17, and `spring-boot-starter-amqp`. Both vhosts/brokers must be pre-provisioned; RabbitMQ accounts need corresponding permissions. Hostnames and addresses below are illustrative and can represent two independent brokers or two vhosts on one cluster.

### 4.1. Declaring Separate Connection Settings

```yaml
# application.yml
app:
  rabbit:
    orders:
      host: rabbit-orders.internal
      port: 5672
      username: orders_app
      password: ${RABBIT_ORDERS_PASSWORD}
      vhost: orders
    analytics:
      host: rabbit-analytics.internal
      port: 5672
      username: analytics_app
      password: ${RABBIT_ANALYTICS_PASSWORD}
      vhost: analytics
```

`RABBIT_ORDERS_PASSWORD` and `RABBIT_ANALYTICS_PASSWORD` are **environment variables**; never store secrets in Git. When running over TLS, add SSL configuration, trust stores, and the environment's actual port.

We create two independent `CachingConnectionFactory` beans. Manually defining two factories also means you must not assume Spring Boot's `spring.rabbitmq.*` auto-configuration applies identically to both; configure any needed properties explicitly.

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiBrokerConnections {

    @Bean("ordersConnectionFactory")
    public ConnectionFactory ordersConnectionFactory(
            @Value("${app.rabbit.orders.host}") String host,
            @Value("${app.rabbit.orders.port}") int port,
            @Value("${app.rabbit.orders.username}") String username,
            @Value("${app.rabbit.orders.password}") String password,
            @Value("${app.rabbit.orders.vhost}") String vhost) {
        return create(host, port, username, password, vhost);
    }

    @Bean("analyticsConnectionFactory")
    public ConnectionFactory analyticsConnectionFactory(
            @Value("${app.rabbit.analytics.host}") String host,
            @Value("${app.rabbit.analytics.port}") int port,
            @Value("${app.rabbit.analytics.username}") String username,
            @Value("${app.rabbit.analytics.password}") String password,
            @Value("${app.rabbit.analytics.vhost}") String vhost) {
        return create(host, port, username, password, vhost);
    }

    private CachingConnectionFactory create(
            String host,
            int port,
            String username,
            String password,
            String vhost) {
        CachingConnectionFactory factory =
                new CachingConnectionFactory(host, port);
        factory.setUsername(username);
        factory.setPassword(password);
        factory.setVirtualHost(vhost);
        return factory;
    }
}
```

These two factories are independent connection sources. If one broker loses connectivity, its consumers are impacted, while the other broker's consumers can keep running if their infrastructure remains healthy. Never treat one factory reconnecting as proof that the other factory has recovered.

### 4.2. Creating RabbitAdmin Beans with Separated Responsibilities

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiBrokerAdmins {

    @Bean("ordersAdmin")
    public RabbitAdmin ordersAdmin(
            @Qualifier("ordersConnectionFactory")
                    ConnectionFactory connectionFactory) {
        RabbitAdmin admin = new RabbitAdmin(connectionFactory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean("analyticsAdmin")
    public RabbitAdmin analyticsAdmin(
            @Qualifier("analyticsConnectionFactory")
                    ConnectionFactory connectionFactory) {
        RabbitAdmin admin = new RabbitAdmin(connectionFactory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }
}
```

`@Qualifier` prevents Spring from failing to decide which `ConnectionFactory` to inject when two beans share that type. Both `RabbitAdmin` beans set `explicitDeclarationsOnly=true` so they do not auto-create unowned `Declarable` beans.

If the application simultaneously contains a third `RabbitAdmin` with default configuration, that third admin could still declare beans **that lack an assigned admin**. Therefore, audit *all* admins in the context, not just the two illustrated beans.

### 4.3. Assigning Ownership to Exchanges, Queues, and Bindings

Creating `Declarables` for the Orders and Analytics brokers:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarable;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiBrokerTopology {

    @Bean("ordersTopology")
    public Declarables ordersTopology() {
        DirectExchange exchange =
                new DirectExchange("orders.command.x", true, false);
        Queue queue = QueueBuilder.durable("orders.command.q").build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with("order.create");

        assignAdmin("ordersAdmin", exchange, queue, binding);
        return new Declarables(exchange, queue, binding);
    }

    @Bean("analyticsTopology")
    public Declarables analyticsTopology() {
        TopicExchange exchange =
                new TopicExchange("analytics.events.x", true, false);
        Queue queue = QueueBuilder.durable("analytics.events.q").build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with("events.#");

        assignAdmin("analyticsAdmin", exchange, queue, binding);
        return new Declarables(exchange, queue, binding);
    }

    private static void assignAdmin(
            String beanName, Declarable... declarations) {
        for (Declarable declaration : declarations) {
            declaration.setAdminsThatShouldDeclare(beanName);
        }
    }
}
```

Note that `Declarables` is a **grouping wrapper**. The admin attribute must be attached to **each** `DirectExchange`, `TopicExchange`, `Queue`, and `Binding` inside it, not merely attached as a label on the `Declarables` bean.

| Infrastructure bean | Target broker/vhost | Permitted declaring admin |
| --- | --- | --- |
| `orders.command.x` (direct) | Orders / `orders` | `ordersAdmin` |
| `orders.command.q` | Orders / `orders` | `ordersAdmin` |
| Binding `order.create` | Orders / `orders` | `ordersAdmin` |
| `analytics.events.x` (topic) | Analytics / `analytics` | `analyticsAdmin` |
| `analytics.events.q` | Analytics / `analytics` | `analyticsAdmin` |
| Binding `events.#` | Analytics / `analytics` | `analyticsAdmin` |

There is no direct binding between an exchange on the Orders broker and a queue on the Analytics broker. Every binding exists **strictly within a single vhost**. Moving events across brokers requires a component that **consumes and republishes**, or an explicitly configured bridge/replication mechanism.

### 4.4. Creating RabbitTemplate and Listener Container Factories for the Right Broker

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiBrokerClients {

    @Bean("ordersTemplate")
    public RabbitTemplate ordersTemplate(
            @Qualifier("ordersConnectionFactory") ConnectionFactory cf) {
        return new RabbitTemplate(cf);
    }

    @Bean("analyticsTemplate")
    public RabbitTemplate analyticsTemplate(
            @Qualifier("analyticsConnectionFactory") ConnectionFactory cf) {
        return new RabbitTemplate(cf);
    }

    @Bean("ordersListenerFactory")
    public SimpleRabbitListenerContainerFactory ordersListenerFactory(
            @Qualifier("ordersConnectionFactory") ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        return factory;
    }

    @Bean("analyticsListenerFactory")
    public SimpleRabbitListenerContainerFactory analyticsListenerFactory(
            @Qualifier("analyticsConnectionFactory") ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(20);
        return factory;
    }
}
```

Never use a single `RabbitTemplate` to send to both brokers implicitly. Each template in this example is explicitly wired to its factory. For apps needing **runtime broker selection**, Spring AMQP provides `RoutingConnectionFactory`, though choosing a connection to publish **does not alter `Declarable` ownership**. This lesson uses two separate templates to keep send-path verification simple.

### 4.5. Listeners and Producers Using Designated Beans

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MultiBrokerListeners {

    @RabbitListener(
            id = "ordersConsumer",
            queues = "orders.command.q",
            containerFactory = "ordersListenerFactory")
    public void processOrder(String orderId) {
        System.out.println("Create order " + orderId);
    }

    @RabbitListener(
            id = "analyticsConsumer",
            queues = "analytics.events.q",
            containerFactory = "analyticsListenerFactory")
    public void processAnalytics(String event) {
        System.out.println("Analytics event " + event);
    }
}
```

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class MultiBrokerPublisher {
    private final RabbitTemplate ordersTemplate;
    private final RabbitTemplate analyticsTemplate;

    public MultiBrokerPublisher(
            @Qualifier("ordersTemplate") RabbitTemplate ordersTemplate,
            @Qualifier("analyticsTemplate") RabbitTemplate analyticsTemplate) {
        this.ordersTemplate = ordersTemplate;
        this.analyticsTemplate = analyticsTemplate;
    }

    public void createOrder(String orderId) {
        ordersTemplate.convertAndSend(
                "orders.command.x", "order.create", orderId);
    }

    public void sendAnalyticsEvent(String event) {
        analyticsTemplate.convertAndSend(
                "analytics.events.x", "events.order.created", event);
    }
}
```

`@RabbitListener(queues = "...")` **does not automatically declare** that queue. In this example, queues and bindings are created via `MultiBrokerTopology`. The `containerFactory` attribute selects the right broker to **consume from**; it does not replace binding declarations to the right `RabbitAdmin`.

For critical messages, configure **publisher confirms and returns on each connection factory** along with appropriate retry/idempotency policies. The concise `convertAndSend` calls above illustrate routing paths, and do not themselves prove the broker persisted the message or the queue received it.

## 5. Declaring Directly on `@RabbitListener`

Spring AMQP also supports `@RabbitListener(queuesToDeclare = ...)` or `@RabbitListener(bindings = @QueueBinding(...))` to generate queue/exchange/binding declarations from the annotation. With a single admin, this is convenient. In a multi-admin application, you must specify **the resource-creating admin** alongside **the factory used to consume**.

Example of an auxiliary queue for Orders:

```java
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersAuditListener {

    @RabbitListener(
            queuesToDeclare = @Queue(
                    name = "orders.audit.q",
                    durable = "true"),
            admin = "ordersAdmin",
            containerFactory = "ordersListenerFactory")
    public void audit(String payload) {
        System.out.println("Orders audit: " + payload);
    }
}
```

`admin = "ordersAdmin"` applies to **the declaration requested by the annotation**; `containerFactory = "ordersListenerFactory"` points **the listener to the Orders broker**. `queuesToDeclare` illustrates declaring a queue bound to the default exchange, and does not auto-create custom exchanges/bindings for custom routing keys. If you need both an exchange and a binding, use `@QueueBinding` or explicit `Declarables`.

Do not redeclare `orders.command.q` via an annotation with attributes differing from `MultiBrokerTopology`, as the broker checks argument equivalence and may return `PRECONDITION_FAILED`.

## 6. Common Mistakes When Using Multiple RabbitAdmin Beans

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Both admins keep default `explicitDeclarationsOnly=false` | Unwanted exchanges/queues appear on both brokers | Enable explicit mode and assign an admin to **every** `Declarable` |
| Assigning admin to queue while forgetting exchange/binding | Queue exists, yet publishes do not route or wrong admin declares resources | Assign ownership to the full exchange, queue, binding set |
| `ordersTemplate` injects analytics factory by mistake | Publishes to a broker where the exchange does not exist | Check `@Qualifier` on template and target vhost |
| `@RabbitListener` omits `containerFactory` | Default container uses wrong broker or fails looking up default factory | Specify concrete factory in the annotation |
| Annotation declaration omits `admin` | Annotation-generated resource is declared by wrong admin or omitted | Specify matching `admin` and container factory for the same broker |
| Resource lacks admin under explicit mode | `RabbitAdmin` does not auto-declare that resource | Audit declaration list and assigned admins |
| Two `RabbitAdmin` beans point to same vhost with differing queue args | `406 PRECONDITION_FAILED` error | Designate one authoritative topology owner; use migration/policy when changing attributes |
| Queue exists, binding is wrong | Publisher may receive confirm ACK while consumer sees nothing | Verify exchange type, routing key, and binding **in the right vhost** |
| User has `read/write` only, lacking `configure` | `RabbitAdmin` fails with `ACCESS_REFUSED` | Grant configure on relevant resources or let IaC manage topology |
| Forgetting two vhosts are separate | Looking for queue in `/` instead of `orders` | Check exact host, vhost, and username when investigating |

### Do Not Use `ignoreDeclarationExceptions` to Mask Ownership Bugs

`RabbitAdmin` lets you set `setIgnoreDeclarationExceptions(true)`, and individual declarations can customize exception handling. However, enabling ignore will not make an exchange appear on the right broker, will not recreate a bad binding, and will not fix a queue with inequivalent properties. In environments requiring consistent topology, let declaration errors surface so you can identify the offending admin and config.

When a `DeclarationExceptionEvent` occurs, log the **admin bean**, broker/vhost address, resource name, and exception type for diagnosis. Never automatically delete a queue containing data just to recover from a declaration mismatch.

## 7. Interaction with Spring Boot Auto-Configuration

Spring Boot normally auto-configures `ConnectionFactory`, `RabbitTemplate`, `AmqpAdmin`, and a listener factory when a single RabbitMQ connection is configured. When an application defines **multiple `ConnectionFactory` beans**, never assume Spring Boot will infer the "right" broker for every template/admin.

Practical rules:

1. Create a `ConnectionFactory` per broker/vhost with **explicit bean names**.
2. Create matching `RabbitAdmin`, `RabbitTemplate`, and `RabbitListenerContainerFactory` beans, injecting via `@Qualifier`.
3. Define `Declarable` ownership and enable `explicitDeclarationsOnly` on responsible admins.
4. If you want a default `@RabbitListener` or `RabbitTemplate`, only apply `@Primary` after explicitly designating a **default broker**, preventing legacy annotations from accidentally hitting the wrong broker.
5. Inspect any extra beans created by framework auto-configuration so an unmanaged `RabbitAdmin` does not also declare resources.

**Another intentional case:** multiple Spring applications sharing **the same broker/vhost** and topology. Each application may redeclare the same exchanges/queues/bindings with **equivalent** properties, or one service/IaC manages infrastructure while other apps use pre-provisioned resources. `explicitDeclarationsOnly` remains helpful to clarify ownership per team/module even on a shared broker.

## 8. Manual Declarations and Recovery After Connection Loss

### 8.1. When Does Auto-Declaration Run?

With `CachingConnectionFactory` in `CHANNEL` cache mode, `RabbitAdmin` registers a callback to declare matching beans whenever a connection is created. When a connection drops and is re-established, the admin can re-send its managed declarations.

Declaring an existing resource with **the same name and equivalent attributes** is normally idempotent. However, if `orders.command.q` changed `x-queue-type`, TTL, DLX, or durability on the broker, redeclaration may fail with `PRECONDITION_FAILED`. That is a **topology change**, not a connection glitch; it requires a migration or policy update.

With multiple admins, recovery must also preserve ownership:

```text
Orders Broker reconnect:
  ordersAdmin --> declares orders.command.x
              --> declares orders.command.q
              --> declares binding order.create
  analyticsAdmin --> makes no changes to Orders Broker

Analytics Broker reconnect:
  analyticsAdmin --> declares analytics.events.x
                  --> declares analytics.events.q
                  --> declares binding events.#
  ordersAdmin --> makes no changes to Analytics Broker
```

Never call `RabbitAdmin.initialize()` on both admins whenever **one** broker has an incident. When intentionally repairing one broker's topology, invoke only its designated admin after verifying the root cause.

### 8.2. `RabbitAdmin.initialize()` When Needed

```java
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class BrokerTopologyRepair {
    private final RabbitAdmin ordersAdmin;
    private final RabbitAdmin analyticsAdmin;

    public BrokerTopologyRepair(
            @Qualifier("ordersAdmin") RabbitAdmin ordersAdmin,
            @Qualifier("analyticsAdmin") RabbitAdmin analyticsAdmin) {
        this.ordersAdmin = ordersAdmin;
        this.analyticsAdmin = analyticsAdmin;
    }

    public void repairOrders() {
        ordersAdmin.initialize();
    }

    public void repairAnalytics() {
        analyticsAdmin.initialize();
    }
}
```

`initialize()` re-issues declarations **owned by that admin**; it does not restore deleted messages and does not grant extra RabbitMQ permissions. If a resource was deleted while the connection stayed open, this can be an intentional intervention after investigation. Do not call it in an unbounded loop if the broker is rejecting declarations due to missing permissions or mismatched arguments.

### 8.3. Are Manually Created Declarables Auto-Redeclared?

A direct call like:

```java
ordersAdmin.declareQueue(
        new org.springframework.amqp.core.Queue("orders.temporary.q", true));
```

creates the queue **immediately when called**, yet that queue object is not necessarily a bean in the `ApplicationContext`. By default, `RabbitAdmin`'s Spring-bean scanning **does not retain every manually declared resource**. When you genuinely need to recover manual declarations, Spring AMQP offers:

```java
ordersAdmin.setRedeclareManualDeclarations(true);
```

This option must be configured on **the exact RabbitAdmin that executed the declare call** (typically during bean construction, before use). Do not set it on another broker's admin. For long-lived systems creating many dynamic queues, consider a dedicated registry/provisioning flow instead of accumulating manual declarations unboundedly in memory.

### 8.4. `setShouldDeclare(false)` When Resources Are Managed by IaC

If a set of queues is managed via RabbitMQ definitions, Terraform, or an operator, the application can keep resource beans while **not auto-declaring them**:

```java
Queue externalQueue =
        QueueBuilder.durable("orders.external-managed.q").build();
externalQueue.setShouldDeclare(false);
```

In that case, provisioning must create the queue before the listener subscribes. `setShouldDeclare(false)` does not let a listener consume a nonexistent queue. Never set `shouldDeclare(false)` on all beans simply to dodge ownership errors; doing so can hide missing topology during deployments.

## 9. RabbitAdmin Does Not Move Messages Between Two Brokers

`RabbitAdmin` is a **topology management tool**, not a cross-broker message router. Two independent brokers cannot be linked directly via a plain Java `BindingBuilder.bind(queueOnBrokerB).to(exchangeOnBrokerA)` call, because every binding is declared **inside a single broker's vhost**.

If the requirement is consuming `OrderCreated` from Orders and publishing `AnalyticsOrderCreated` to Analytics, implement a **bridge consumer**:

```mermaid
sequenceDiagram
    participant A as Orders Broker
    participant B as Bridge service
    participant C as Analytics Broker
    A->>B: Deliver OrderCreated (unacked)
    B->>C: Publish AnalyticsOrderCreated
    C-->>B: Publisher confirm
    B->>A: Consumer ACK
    Note over B: If crash occurs between confirm and ACK, event may be published twice
```

The bridge uses **two connection factories** (one to consume, one to publish), publisher confirms, unroutable handling, and idempotency on the receiving side. You cannot commit message consumption on Orders and publish on Analytics **atomically** via a single `@Transactional`. When strict delivery guarantees are required for critical events, consider an outbox or a reconciliation/replay workflow with stable IDs.

RabbitMQ also provides broker-linking features like Federation or Shovel for appropriate use cases. Those must be designed and operated separately; splitting `RabbitAdmin` only answers **who declares resources where**.

## 10. Verification Procedure for the Right Resource Set

After starting the application and establishing connections, inspect **both brokers or virtual hosts**. The RabbitMQ Management UI lets you filter by vhost when viewing exchanges, queues, bindings, and connections.

| Check | Orders Broker | Analytics Broker |
| --- | --- | --- |
| Required exchange | `orders.command.x` | `analytics.events.x` |
| Required queue | `orders.command.q` | `analytics.events.q` |
| Required binding | `order.create` | `events.#` |
| Other broker's exchange | **No** `analytics.events.x` created by this app | **No** `orders.command.x` created by this app |
| Other broker's queue | **No** `analytics.events.q` created by this app | **No** `orders.command.q` created by this app |
| Consumer uses right factory | `ordersListenerFactory` | `analyticsListenerFactory` |

To verify via CLI in an environment with RabbitMQ access:

```bash
# Run with appropriate connection/credentials on each RabbitMQ node.
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_queues -p orders name durable consumers messages
rabbitmqctl list_bindings -p orders source_name destination_name routing_key

rabbitmqctl list_exchanges -p analytics name type durable
rabbitmqctl list_queues -p analytics name durable consumers messages
rabbitmqctl list_bindings -p analytics source_name destination_name routing_key
```

If these are **two physical brokers**, run the corresponding commands against each node/broker; you cannot use a `rabbitmqctl` connected to the Orders node to inspect a completely independent broker merely by changing `-p`.

Also monitor **declaration logs**, `DeclarationExceptionEvent`, connection/channel counts per broker, consumer counts, publisher returns, publisher confirm nacks, and backlogs. Application logs should include **logical broker name**, vhost, exchange/queue/routing key names, and correlation IDs; avoid logging passwords or sensitive data.

### Four Hands-on Scenarios

**Scenario A — Proper Configuration**

1. Start both prepared RabbitMQ brokers/vhosts.
2. Start Spring Boot with the configuration from Section 4.
3. Confirm each broker holds only its own exchanges/queues/bindings.
4. Call `createOrder("ORD-42")` and `sendAnalyticsEvent("OrderCreated:ORD-42")`.
5. Verify each listener consumes only from its matching queue/broker.

**Scenario B — Forgetting to Assign Admin to a Binding**

1. In an isolated test environment, remove `setAdminsThatShouldDeclare` from the Analytics binding.
2. Because `analyticsAdmin.explicitDeclarationsOnly=true`, the binding will not be created.
3. Producer publishes with routing key `events.order.created`; exchange and queue exist, yet the queue receives no messages unless another matching binding exists.
4. Restore ownership on the binding and re-verify.

**Scenario C — Forgetting to Constrain the Admin**

1. In a test environment, disable `setExplicitDeclarationsOnly(true)` on one admin.
2. Add a queue bean with no assigned admin.
3. Observe that admin declaring the queue on its broker/vhost even if the queue belongs to another module.
4. Re-enable explicit mode and assign explicit ownership.

**Scenario D — One Broker Temporarily Disconnected**

1. Take Orders offline while keeping Analytics online.
2. Observe Orders listener/producer logging errors or attempting reconnects while Analytics continues operating.
3. Restore Orders and confirm `ordersAdmin` redeclares/verifies Orders topology.
4. Confirm Analytics did not receive any Orders declarations.
5. Test publishing during the outage and handle uncertain outcomes using confirms, retries, and idempotency; never assume replays are safe for side-effecting logic without guards.

## 11. Implementation Checklist

| Question | Rule |
| --- | --- |
| How many RabbitMQ namespaces exist? | Identify brokers and virtual hosts explicitly; never infer from queue names |
| Who opens connections? | One factory configured with proper credentials/vhost per managed namespace |
| Who declares resources? | Designate a `RabbitAdmin` with clear ownership |
| How do you prevent cross-declaration? | `setAdminsThatShouldDeclare` on each `Declarable` and `explicitDeclarationsOnly=true` on admins |
| Who publishes? | Inject the right `RabbitTemplate` via `@Qualifier` |
| Who consumes? | `@RabbitListener(containerFactory = "...")` targeting the right broker |
| Annotation-created resources? | Check both `admin = "..."` and listener factory |
| IaC-created resources? | Avoid conflicting declarations; set `shouldDeclare=false` when app does not own them |
| Dynamically declared manual queues? | Consider `redeclareManualDeclarations` on the right admin or a provisioning registry |
| Broker reconnects? | Verify auto-declaration, durable topology, and declaration errors on the right broker |
| Publishes and DB transactions? | Publisher confirms/returns, idempotency, outbox where needed; never expect cross-broker atomic commits |
| Security and operations? | Least-privilege configure/read/write per vhost, separate secrets, per-broker metrics |

## 12. Self-Check Questions

1. An app has `ordersAdmin` and `analyticsAdmin`; why isn't creating two `ConnectionFactory` beans enough to prevent cross-broker topology declarations?
2. How does `Declarable#setAdminsThatShouldDeclare("ordersAdmin")` differ from `RabbitAdmin#setExplicitDeclarationsOnly(true)`? Why use both in the example?
3. Why must the admin be assigned to **exchange, queue, and binding alike**, even when all three live in one `Declarables` bean?
4. If `@RabbitListener` uses `ordersListenerFactory` while `RabbitTemplate` sends to Analytics, what happens? Will `RabbitAdmin` route the message back to Orders?
5. Both an exchange and a queue exist on the Analytics broker, yet publishes never reach the queue. Which components do you inspect?
6. If `RabbitAdmin` on the Orders broker hits `PRECONDITION_FAILED` when declaring a queue, why isn't enabling `ignoreDeclarationExceptions` a topology fix?
7. Why should `@RabbitListener(queuesToDeclare = ...)` in a multi-admin app specify both `admin` and `containerFactory`?
8. What happens if a queue bean sets `setShouldDeclare(false)` while no IaC creates the queue before the listener starts?
9. Why must `redeclareManualDeclarations` be configured on **the exact** admin that called `declareQueue(...)`?
10. Write a test plan for two brokers when Orders loses network while Analytics stays up. Which metrics confirm both branches operate independently?
11. A bridge consumes a message from broker A, publishes to broker B, then ACKs A. What happens if the bridge crashes after B confirms but before A is ACKed? Which mechanism protects business data?

**Key takeaways:** In a multi-broker/multi-vhost Spring AMQP app, **`RabbitAdmin` is responsible for declaring the right resource set**, while `RabbitTemplate` and listener container factories are configured **independently to send/receive in the right place**. Use `setAdminsThatShouldDeclare(...)` on every exchange, queue, and binding together with `setExplicitDeclarationsOnly(true)` on admins to enforce ownership, then verify topology and message flows on every broker.

### Official References

- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables`, conditional declaration, multiple admins, and explicit declarations.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, connection factories, and connection recovery.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener`, `admin`, listener container factories.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate` and connection factory usage.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configuration and RabbitMQ setup.
