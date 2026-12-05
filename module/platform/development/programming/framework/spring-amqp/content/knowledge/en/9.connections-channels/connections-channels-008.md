# Separating Publisher and Consumer Connections with Proper Configuration

In a **Spring AMQP** service, we can use **RabbitTemplate** to publish events while also using **@RabbitListener** to consume work from RabbitMQ. If both roles share a single physical AMQP connection, issues on the publish side can impact the consume side. An obvious scenario is when RabbitMQ triggers a **resource alarm** due to low memory or disk space: the broker can block a publishing connection, affecting all other operations on that same connection.

Therefore, in an application that both sends and receives messages, it may be necessary to **separate the publisher connection from the consumer connection**. This lesson in the **Connections and Channels** chapter covers: understanding which connection layer is affected, using the built-in separation in **RabbitTemplate**, knowing when to create two separate **ConnectionFactory** beans, and verifying real behavior through RabbitMQ Management.

After this lesson, you will be able to:

1. Distinguish **TCP/AMQP connections**, **channels**, **CachingConnectionFactory**, **RabbitTemplate**, and **@RabbitListener**.
2. Explain why broker **blocked connections** are a reason to separate publishers and consumers.
3. Choose the right approach between configuring **setUsePublisherConnection(true)** or two independent ConnectionFactories.
4. Avoid pitfalls involving **RabbitAdmin**, publisher confirms/returns, and listener transactions.
5. Observe and tune connection/channel counts and verify that both flows genuinely use different connections.

## 1. Understand Connections and Channels Clearly Before Separating

RabbitMQ uses an **AMQP connection** (typically over a TCP connection) to exchange data between the application and broker. Each connection can carry **multiple AMQP channels**, which are logical sessions used to publish, consume, ack, or declare exchanges, queues, and bindings.

~~~mermaid
flowchart TD
    APP["Single Spring Boot Application"] --> CF["CachingConnectionFactory"]
    CF --> CONN["AMQP Connection / TCP"]
    CONN --> PCH["Publish channel<br/>RabbitTemplate"]
    CONN --> CCH["Consume channel<br/>@RabbitListener"]
    CONN --> ACH["Admin channel<br/>RabbitAdmin"]
    PCH --> R[("RabbitMQ broker")]
    CCH --> R
    ACH --> R
~~~

In this model, having **different channels** for producer and consumer does not mean having **different connections**. Both can reside inside a single TCP connection and suffer together if the broker marks that connection as blocked.

| Component | Function | Typical Lifecycle |
| --- | --- | --- |
| **ConnectionFactory** | Creates or supplies AMQP connections; in Spring AMQP this is a framework interface | Long-lived as an application bean |
| **CachingConnectionFactory** | Manages and reuses connections/channels | Usually uses **CHANNEL** cache mode |
| **Connection** | Physical connection or framework-managed proxy | Usually reused |
| **Channel** | Logical session running on a connection, used for publish/consume/ack | Publishers borrow and return channels; listeners may hold channels while active |
| **RabbitTemplate** | Sends messages, request/reply, some active receive operations | Can be configured to use a separate publisher connection |
| **@RabbitListener** | Listener container registering consumers and managing receive/ack | Uses the container's ConnectionFactory |
| **RabbitAdmin** | Declares and inspects topology (exchanges/queues/bindings) | Must go through the proper connection for those resources |

For example: an application has 1 connection and 12 channels (2 for listeners, some for publishing, some cached). Increasing channel count **does not** create a new isolation boundary against the broker blocking the entire connection.

## 2. Why Can a Shared Connection Cause Problems?

RabbitMQ has a **resource alarm** mechanism, such as memory alarms or disk alarms, to protect the broker when resources become scarce. The broker can **block publishing** on a connection sending messages. Because blocking operates at the **connection** level, an application mixing publish and consume on one connection risks impacting both directions.

~~~mermaid
flowchart LR
    A["Publisher"] --> C["Single shared AMQP connection"]
    B["Consumer"] --> C
    C --> R[("RabbitMQ<br/>resource alarm")]
    R -.->|"Block connection due to publish"| C
    R -->|"Hard to consume and free resources"| Q[("Queue backlog")]
~~~

A failure cascade can unfold:

1. The application receives a message from a queue, processes it, and publishes a downstream event.
2. The broker runs low on resources and blocks the publishing connection.
3. Because the consumer also uses that connection, message processing/receiving can be impeded.
4. Consumers fail to drain the backlog in time, prolonging the resource shortage.

Separating connections mitigates this dependency loop: the **publisher connection** can be blocked while the **consumer connection** still has a chance to keep receiving/acking messages to relieve broker load. This is the primary reason to use connection separation.

**Scope of protection:** connection separation only reduces risks from **connection-level** state/blocking. If the entire broker disconnects, lacks permissions, or a node goes down, both connections can still fail together. This is not broker failover, replication, or delivery confirmation.

## 3. Which Configuration Option Fits?

There are two common approaches:

| Approach | When to Use | Characteristics |
| --- | --- | --- |
| **A. One primary CachingConnectionFactory + RabbitTemplate.setUsePublisherConnection(true)** | Single broker/vhost, app both publishes and consumes; minimal changes desired | Framework uses an internal separate publisher connection factory when supported; listeners keep using the main factory |
| **B. Two independent ConnectionFactories + explicit assignment to RabbitTemplate and listener containers** | Separate settings per role, multiple endpoints/credentials, or distinct connection/channel limits | Explicit control, but requires manually wiring the beans properly |

**Recommendation for most Spring Boot apps using RabbitMQ AMQP 0-9-1:** start with approach A if targeting the same broker/vhost without complex requirements. Approach B fits when lifecycle management, accounts, connection names, or cache parameters differ significantly between the two roles.

Do not try to solve this merely by raising **spring.rabbitmq.cache.channel.size**: that configures channel caching and does not place publishers and consumers on two separate physical connections.

## 4. Approach A: Using RabbitTemplate's Dedicated Publisher Connection

Spring AMQP provides **RabbitTemplate.setUsePublisherConnection(true)**. When enabled and the ConnectionFactory supports **getPublisherConnectionFactory()**, regular template publish operations use the publisher-dedicated factory's connection, isolated from the connection used by listener containers.

With **CachingConnectionFactory**, Spring AMQP can manage an internal publisher connection factory sharing the same basic connection details (broker, virtual host, credentials) as the primary factory. This mode helps apps that both send and receive on the same broker while wanting **connection** isolation.

### 4.1. Spring Boot 3.x Example: Customizing the Auto-Configured Template

Add the AMQP starter:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
~~~

A minimal **application.yml**:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
    cache:
      connection:
        mode: channel
      channel:
        size: 25
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

The **app/local_dev_password** values are just lab example credentials. Use a real RabbitMQ user and pass secrets via environment variables or a secret management system in real deployments.

In **Spring Boot 3.x**, you can declare a **RabbitTemplateCustomizer**:

~~~java
import org.springframework.boot.autoconfigure.amqp.RabbitTemplateCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PublisherConnectionConfig {

    @Bean
    RabbitTemplateCustomizer separatePublisherConnection() {
        return rabbitTemplate ->
                rabbitTemplate.setUsePublisherConnection(true);
    }
}
~~~

**Benefit:** Spring Boot continues creating and configuring RabbitTemplate from properties, converters, and retry/observation settings when present; the customizer merely enables **usePublisherConnection**. In Spring Boot 4.x releases, the package of **RabbitTemplateCustomizer** may differ (especially between 4.0, 4.1, and 4.2); verify the API for your project version. The **RabbitTemplate.setUsePublisherConnection(true)** method itself belongs to Spring AMQP and remains the key setting to understand.

**Note on YAML:** **publisher-confirm-type**, **publisher-returns**, and **template.mandatory** in this example serve confirm observation and unroutable detection; **they are not prerequisites for separating connections**. To verify minimal connection separation, you only need to enable usePublisherConnection and trigger both publish and consume activity.

### 4.2. Plain Spring AMQP Example: Creating the Template Explicitly

If not using a Spring Boot customizer or needing a dedicated publishing template:

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DedicatedPublishingTemplateConfig {

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setUsePublisherConnection(true);
        return template;
    }
}
~~~

Here **connectionFactory** must be a type supporting a separate publisher connection factory, such as **CachingConnectionFactory**. Do not assume every custom implementation of the **ConnectionFactory** interface provides an auxiliary factory.

If you declare a RabbitTemplate bean manually in Spring Boot, Boot's default bean may **no longer be created**. When you need to preserve message converters, retries, mandatory, observability, or other Boot-managed settings, use the **RabbitTemplateConfigurer** matching your Boot version to configure the custom template before enabling **setUsePublisherConnection(true)**. Do not accidentally lose configuration just to separate connections.

### 4.3. Routing Path Diagram When usePublisherConnection Is Enabled

~~~mermaid
flowchart TD
    APP["Spring Boot application"] --> MAIN["Primary CachingConnectionFactory"]
    MAIN --> C["Consumer connection"]
    MAIN --> PUB["Internal publisher connection factory"]
    PUB --> P["Publisher connection"]
    APP --> RT["RabbitTemplate<br/>usePublisherConnection=true"]
    APP --> RL["@RabbitListener"]
    RT --> P
    RL --> C
    C --> R[("RabbitMQ broker/vhost")]
    P --> R
~~~

Publishers and consumers can still use **the same broker and same virtual host**. Connection separation **does not** automatically create exchanges, bindings, queues, or copy messages; topology still determines routing. A message published via RabbitTemplate is still routed by exchange and routing key.

### 4.4. Naming Connections for Verification in Management UI

Spring AMQP supports **ConnectionNameStrategy** to attach readable names to connections. For the internal publisher connection factory, Spring AMQP typically uses the name generated by the main strategy with a **.publisher** suffix. Actual names can be affected by version and custom configuration.

For example, a Spring Boot auto-configured CachingConnectionFactory can pick up the bean:

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionNameStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ConnectionNamesConfig {

    @Bean
    ConnectionNameStrategy connectionNameStrategy() {
        return connectionFactory -> "orders-service";
    }
}
~~~

In **RabbitMQ Management → Connections**, once both publisher and consumer have opened connections, you can see names similar to:

~~~text
orders-service
orders-service.publisher
~~~

These are **display names** for observability, not unique identifiers for security or permission enforcement.

## 5. Configuring Queue, Publisher, and Listener for Testing

Example declaring a direct exchange, queue, and binding; the consumer receives published events:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderTopology {
    public static final String EXCHANGE = "lab.orders.events";
    public static final String QUEUE = "lab.orders.handlers";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue,
                          DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
~~~

**RabbitAdmin** uses the primary (consumer) connection factory to auto-declare topology when the matching connection opens. If multiple admins exist in the context or queues are managed by infrastructure, identify the responsible admin clearly and ensure declarations exist before publishing/consuming.

Publisher:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderTopology.EXCHANGE,
                OrderTopology.ROUTING_KEY,
                "order.created:" + orderId
        );
    }
}
~~~

Consumer:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    @RabbitListener(queues = OrderTopology.QUEUE)
    public void onOrderCreated(String message) {
        System.out.println("[listener] " + message);
    }
}
~~~

To publish a message after startup, add a runner:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class DemoRunnerConfig {
    @Bean
    ApplicationRunner sendDemo(OrderPublisher publisher) {
        return args -> publisher.publish("O-1001");
    }
}
~~~

After running, application logs should show something like:

~~~text
[listener] order.created:O-1001
~~~

Check RabbitMQ Management: there should be a **connection for the listener** and a **different connection for the publisher** (assuming both were initialized and have not closed), while the queue shows a consumer and delivered/acked messages. **Do not rely solely on listener logs** to claim connections are separated; logs only prove the message reached the consumer.

## 6. Publisher Confirms and Returns Still Need Proper Configuration

Separating the publisher connection does not mean publishes are automatically confirmed. Distinguish:

| Mechanism | What It Confirms | Related Configuration |
| --- | --- | --- |
| **Publisher confirm** | Broker confirms it processed the publish per the publisher-confirm protocol | **publisher-confirm-type: correlated** |
| **Publisher return** | Message was not routed to any queue under mandatory mode | **publisher-returns: true**, template **mandatory: true** |
| **Consumer ack** | Message was acknowledged by consumer/container after processing | Listener ack settings |
| **Dead-letter / retry** | How failed or rejected messages are handled | Queue DLX, retry/listener policies |

Spring Boot configuration example:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

To receive callbacks, register them on the corresponding RabbitTemplate:

~~~java
rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    if (!ack) {
        System.err.println("Publish NACK: " + cause);
    }
});

rabbitTemplate.setReturnsCallback(returned -> {
    System.err.println("Unroutable message: "
            + returned.getReplyText());
});
~~~

This code goes **inside template configuration** once the template is created; **it does not appear automatically just from YAML**. If you need to tie publisher confirms to individual business requests, use **CorrelationData** and track results/callbacks in a controlled manner.

**Note:** a publisher confirm **ACK** does not verify every queue/consumer completed business processing. When an exchange exists without a matching binding, the publish may still be confirmed ACK even though the message was not routed; publisher returns with mandatory detect missing target queues. Retrying or calling publish a second time can also produce duplicates, so consumers still need idempotency.

## 7. Important Exception: Publishing Inside a Consumer Transaction

**setUsePublisherConnection(true)** has an intentional boundary: if RabbitTemplate participates in a **transaction started by a listener container**, Spring AMQP uses the **consumer transaction's channel**, even when the template is configured to use a separate publisher connection.

Example workflow that receives a message, processes it, and publishes a follow-up event inside the same AMQP transaction:

~~~text
Consumer listener starts AMQP transaction
    |
    +-- consume from input.queue
    +-- process and send output event with transacted RabbitTemplate
    +-- commit/rollback channel transaction

When publish participates in that transaction:
    -> uses the transaction channel already bound to the listener thread
    -> does not split onto an independent publisher connection
~~~

The reason is that an AMQP transaction is scoped to a **channel**; switching the publish to another channel/connection would break transaction participation. Spring AMQP prioritizes preserving transaction semantics.

| Scenario | Does usePublisherConnection=true Separate Publishes? |
| --- | --- |
| HTTP request or ordinary service method publishing | **Yes**, when ConnectionFactory supports it and no consumer transaction binds it |
| Scheduled job publishing messages | **Yes**, under the same conditions |
| Listener receives a message and calls publisher **outside** a shared AMQP transaction | **Usually yes**, depending on template and actual transaction configuration |
| Transacted template running inside a listener transaction | **No**; uses the transactional channel bound to the listener |
| Custom ConnectionFactory without a dedicated publisher factory | **Cannot assume** a second connection will exist |

**Do not mistake connection separation for an atomic transaction between a database and RabbitMQ.** Whether using one or two connections, Spring AMQP does not automatically provide an exactly-once distributed transaction between DB and broker. High-reliability workflows typically require idempotency, transactional outbox, or an appropriate consistency mechanism.

### Which Connection Should RabbitAdmin Use?

For topology that listeners will consume, **RabbitAdmin** should normally use the **consumer/main ConnectionFactory**, especially when **exclusive queues** or **AnonymousQueue**s depend on connection lifetime.

Do not initialize RabbitAdmin from a **RabbitTemplate with usePublisherConnection=true enabled** and use it to declare exclusive queues for listeners: the queue could be declared on the publisher connection and fail to be consumed as expected. Prefer the **RabbitAdmin(ConnectionFactory)** constructor with the main factory.

## 8. Approach B: Creating Two Independent ConnectionFactories

If publishers and consumers need different settings—such as distinct connection names, cache sizes, broker endpoints, or credentials—explicitly declare two **CachingConnectionFactory** beans, wiring RabbitTemplate to the publisher factory and the listener container to the consumer factory.

The example below uses the same broker/vhost yet **two independent connection factories** to illustrate the boundary. This is an alternative to approach A, with no need to enable **setUsePublisherConnection(true)** on a template already using a dedicated publisherConnectionFactory.

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration(proxyBeanMethods = false)
public class TwoConnectionFactoriesConfig {

    private static CachingConnectionFactory newFactory(String name) {
        CachingConnectionFactory cf =
                new CachingConnectionFactory("localhost");
        cf.setPort(5672);
        cf.setUsername("app");
        cf.setPassword("local_dev_password");
        cf.setVirtualHost("/");
        cf.setConnectionNameStrategy(factory -> name);
        return cf;
    }

    @Bean("consumerConnectionFactory")
    @Primary
    CachingConnectionFactory consumerConnectionFactory() {
        CachingConnectionFactory cf = newFactory("orders-consumers");
        cf.setChannelCacheSize(30);
        return cf;
    }

    @Bean("publisherConnectionFactory")
    CachingConnectionFactory publisherConnectionFactory() {
        CachingConnectionFactory cf = newFactory("orders-publishers");
        cf.setChannelCacheSize(30);
        cf.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);
        cf.setPublisherReturns(true);
        return cf;
    }

    @Bean
    RabbitTemplate rabbitTemplate(
            @Qualifier("publisherConnectionFactory")
            CachingConnectionFactory publisherFactory) {
        RabbitTemplate template = new RabbitTemplate(publisherFactory);
        template.setMandatory(true);
        return template;
    }

    @Bean("rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            @Qualifier("consumerConnectionFactory")
            CachingConnectionFactory consumerFactory) {
        SimpleRabbitListenerContainerFactory listenerFactory =
                new SimpleRabbitListenerContainerFactory();
        listenerFactory.setConnectionFactory(consumerFactory);
        listenerFactory.setConcurrentConsumers(2);
        listenerFactory.setMaxConcurrentConsumers(4);
        listenerFactory.setPrefetchCount(10);
        return listenerFactory;
    }

    @Bean
    RabbitAdmin rabbitAdmin(
            @Qualifier("consumerConnectionFactory")
            CachingConnectionFactory consumerFactory) {
        return new RabbitAdmin(consumerFactory);
    }
}
~~~

In this configuration:

- **consumerConnectionFactory** serves the listener container and RabbitAdmin.
- **publisherConnectionFactory** serves RabbitTemplate for sending messages.
- **@Primary** lets unqualified injection default to the main/consumer factory, though explicit **@Qualifier** is still best practice for critical components.
- **rabbitListenerContainerFactory** is the default factory name @RabbitListener looks up when no explicit containerFactory is specified.
- **setPublisherConfirmType(CORRELATED)** and **setPublisherReturns(true)** apply directly to the factory used for publishing.
- **RabbitTemplate.setUsePublisherConnection(true) is unnecessary** here; the template already points to its own publisher factory. Enabling it as well can make it look for yet another secondary publisher factory.

**Note for Spring Boot:** when providing your own ConnectionFactory and listener container factory, you are responsible for checking options Boot normally auto-configures (TLS, retries, listener ack, converters, observations, health, etc.). This example intentionally uses lab credentials and is not a substitute for production config. To avoid duplicating configuration, use the Spring Boot **Configurer** classes matching your version when building custom beans.

### When Are Different Endpoints or Vhosts Needed?

Both factories in the example share host/port/vhost to illustrate **connection** separation. If your design uses different brokers, virtual hosts, or accounts, adjust each factory accordingly. In that case:

1. Topology must exist on the **broker/vhost the listener actually connects to**.
2. Publishers must send to exchanges on the **broker/vhost matching the publisher factory**.
3. If publishers and consumers connect to two different brokers, they **do not automatically exchange messages** just because exchange and queue names match.
4. Inter-broker routing/federation/shovel or a dedicated intermediary is needed if you genuinely want messages transferred between brokers.

In most applications publishing and consuming on the same topology, **two connections to the same broker/vhost** is the right separation boundary.

## 9. Tuning Connection and Channel Caches for Load

**CachingConnectionFactory** defaults to **CacheMode.CHANNEL**: it reuses a primary connection while channels are cached to reduce creation cost. When using a separate publisher connection, you can tune the **channel cache** per role if the system genuinely needs it.

| Property | Effect | Key Reminder |
| --- | --- | --- |
| **channelCacheSize** | Number of idle channels retained in cache | By default this is not a concurrent channel limit |
| **channelCheckoutTimeout** | If greater than 0, acquiring a channel may wait | When timeout is enabled, channel cache size becomes the per-connection checkout limit |
| **CacheMode.CHANNEL** | Caches channels on a connection | Usually suitable for RabbitAdmin auto-declare |
| **CacheMode.CONNECTION** | Caches multiple connections | Has special caveats; RabbitAdmin auto-declaration is not supported in this mode per Spring AMQP docs |
| **connectionLimit** | Caps total connections when using the matching connection cache mode | Do not confuse with connectionCacheSize, which only caps idle connections |

In Spring Boot, basic configuration looks like:

~~~yaml
spring:
  rabbitmq:
    cache:
      connection:
        mode: channel
      channel:
        size: 25
        checkout-timeout: 0ms
~~~

**0ms** means not using waiting to enforce a timeout-based channel limit; cache size here is just the number of idle channels retained. Choose cache size based on listener count, publish rate, and observed channel usage. Setting the cache too small under heavy publishing causes constant channel churn, while setting it too large consumes broker resources.

To customize the internal publisher factory in approach A, check the factory type first:

~~~java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;

// Place in configuration code receiving CachingConnectionFactory mainFactory.
ConnectionFactory publisherFactory =
        mainFactory.getPublisherConnectionFactory();

if (publisherFactory instanceof CachingConnectionFactory cachingPublisher) {
    cachingPublisher.setChannelCacheSize(40);
}
~~~

Do not cast blindly without checking: Spring AMQP may allow a different publisher factory type depending on version/configuration. Nor should you configure publisher channel cache size hoping to cap connection count: they are two different resources.

## 10. Verifying Connection Separation with RabbitMQ Management

A complete verification walkthrough:

1. Start RabbitMQ locally with the **Management** plugin enabled (typically at **http://localhost:15672**).
2. Start the Spring Boot app with @RabbitListener. Check the queue and consumer in the Management UI.
3. Publish a message via RabbitTemplate with **usePublisherConnection** enabled.
4. Open the **Connections** tab and verify at least two connections serve your app's consumer/publisher roles (once both connections have been initialized).
5. Cross-check connection names, channels under each connection, and publish/deliver/ack activity.
6. Stop publishing or alter test publish conditions, and observe the consumer continuing to use its own connection.

Key metrics to inspect:

| Where to Look | What to See? |
| --- | --- |
| **Connections** | Separate connections, suggested names **orders-service** and **orders-service.publisher** or your custom names |
| **Channels** | Publish channels under the publisher connection; consume channels under the consumer connection |
| **Queues** | Consumer count, Ready, Unacked, and deliver/ack rates |
| **Exchanges** | Proper exchange/bindings so messages route |
| **Overview** | Memory, disk, message rates, and resource alarm indicators |
| **Spring logs** | Successful connections, exceptions/timeouts, publisher callbacks, listener errors |

If using a Docker Compose service named **rabbitmq**, you can inspect from the CLI:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmqctl list_channels connection number consumer_count
~~~

Columns and output formatting can vary across RabbitMQ versions; run **rabbitmqctl help list_connections** or **rabbitmqctl help list_channels** if the CLI reports an unsupported column name. Seeing two connections to the same broker address **does not prove** they have different permissions, retries, or targets; inspect which factories in the application created them.

### Testing Controlled Blocked-Connection Scenarios

In a suitable lab environment, you can observe memory/disk alarms and the difference between publisher and consumer connections using broker monitoring tools. However, **never intentionally fill disk or exhaust memory on a shared broker**. Under a real resource alarm, the goal is verifying that the publisher is blocked while consumers still have a chance to deliver and drain backlog—not claiming the system works normally under arbitrary resource starvation.

## 11. Common Configuration Mistakes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Only one connection appears | Template lacks **usePublisherConnection**, no publish has happened yet, or using a factory without publisher factory support | Check template config, actual ConnectionFactory, and trigger a publish |
| Raised channel cache yet consumer is still blocked | Producer/consumer still share the same connection | Separate the publisher connection rather than only raising channel cache |
| Queue missing after configuring second factory | RabbitAdmin accidentally uses publisher ConnectionFactory or lacks permissions | Wire admin to main/consumer factory, check vhost and logs |
| **ACCESS_REFUSED** | Wrong user/password/vhost or permissions | Check config of **both** connection factories |
| **PRECONDITION_FAILED** | Declaring queue/exchange with attributes differing from existing one | Compare queue type, durable, arguments; plan a topology fix |
| Publisher confirm ACKed yet listener receives nothing | Missing binding, wrong exchange/routing key, listener on different broker, or misrouted | Check publisher returns, topology, and consumer connection |
| Listener reports queue does not exist | Listener on wrong broker/vhost or RabbitAdmin has not declared | Verify factory used by listener and queues on broker |
| Two factories exist yet wrong one auto-injected | Missing **@Qualifier** or default factory setup | Use explicit bean names and qualifiers, and intentional @Primary |
| Separate publishing enabled yet publish inside listener transaction still uses shared connection | Spring uses the consumer-bound transactional channel | Check transaction scope; do not break transaction semantics just to split connections |
| Frequent continuous channel open/close | Channel cache too small for load | Monitor channel churn and tune cache based on real metrics |
| Only one connection visible after publishing once and waiting long | Publisher connection not yet created, closed, or hidden by UI filter | Open the right vhost/broker, generate traffic, and check logs |

## 12. Self-Check Exercises

**Question 1.** An application has one connection and 30 channels. Why is there still a risk of publishers affecting consumers if the broker blocks the connection?

**Question 2.** You enable **RabbitTemplate.setUsePublisherConnection(true)** on CachingConnectionFactory, but call publish while participating in a listener's AMQP transaction. Will the publish necessarily use the second connection?

**Question 3.** You have a main ConnectionFactory used by @RabbitListener and a separate publisher factory. Which factory should RabbitAdmin attach to when declaring an **AnonymousQueue** for the listener to consume?

**Question 4.** Publisher confirm is enabled and returns ACK. Does that prove the listener successfully wrote to the database? If no binding matches, which mechanism helps detect it?

**Question 5.** You declare two distinct CachingConnectionFactories, with RabbitTemplate wired directly to the publisher factory. Do you still need to enable **usePublisherConnection=true**?

**Answers:**

1. Because blocking is a **connection-level** state; multiple channels on the same connection still share that risk.
2. **No**; Spring AMQP uses the listener's transactional channel to preserve AMQP transaction semantics.
3. **Main/consumer ConnectionFactory**; exclusive queues have lifecycles tied to the connection, so avoid creating them on the publisher connection and consuming on another.
4. **No**; confirms do not verify business processing. Use **publisher returns + mandatory** to detect unroutable messages where applicable.
5. **No**; the template already uses a dedicated publisher factory. Enabling it as well can make it look for an auxiliary publisher factory.

## 13. Pre-Deployment Checklist

Confirm **each ConnectionFactory's role**, broker/vhost, how templates are constructed, whether **usePublisherConnection** is enabled or separate factories are used, which RabbitAdmin owns which topology, which factory listener containers actually use, channel cache and timeouts, publisher confirms/returns, listener transactions, monitoring, and disconnect scenarios.

Connection separation is a technique for **isolating load and failures at the AMQP connection layer**. It helps a Spring AMQP service that both publishes and consumes stay more resilient when the broker blocks publishing connections, yet it does not replace **acks, retries, dead-lettering, idempotency, transactions, and observability**. Verify via **Connections/Channels** in RabbitMQ Management rather than looking only at successfully processed message counts.

### References

- [Spring AMQP – Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP – AmqpTemplate, Using a Separate Connection](https://docs.spring.io/spring-amqp/reference/amqp/template.html#using-a-separate-connection)
- [Spring AMQP – Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html#correlated-publisher-confirms-and-returns)
- [Spring Boot – AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ – Resource Alarms](https://www.rabbitmq.com/docs/alarms)
