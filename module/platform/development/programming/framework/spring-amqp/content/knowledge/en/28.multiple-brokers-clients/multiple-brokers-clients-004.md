# `AbstractRoutingConnectionFactory` and Context-Based Connection Target Selection in Spring AMQP

## 1. The Problem: One Application Working with Multiple RabbitMQ Brokers

In the **SPRING_AMQP** module, applications typically use `RabbitTemplate` to send messages, `@RabbitListener` to receive them, and exchanges, queues, and bindings to route them. At scale, a single application may need to send messages to multiple **RabbitMQ brokers, clusters, or virtual hosts**:

- Tenants in the **east** region must send events to RabbitMQ east; tenants in **west** must send to RabbitMQ west.
- Two systems have the same queue name `orders.in`, yet the queues live on **two independent brokers/vhosts**.
- An aggregator service must pick a broker based on data type or authenticated tenant.
- A workflow must record the exact selected broker and withstand network failures, retries, or redeliveries.

If every caller creates connections manually or switches among different `RabbitTemplate` beans everywhere, routing logic scatters and becomes hard to govern. Spring AMQP provides **`AbstractRoutingConnectionFactory`**: a facade connection factory that selects a **target connection factory** from a `lookupKey` whenever a connection is requested.

**Objectives:** understand how `AbstractRoutingConnectionFactory` works; configure `SimpleRoutingConnectionFactory` for two brokers; select targets via context or message headers; coordinate with listeners, `RabbitAdmin`, retries, and publisher confirms; test invalid or missing lookup key scenarios.

### Overview Diagram

```mermaid
flowchart TB
    P["OrderPublisher<br/>lookupKey = east / west"] --> RT["RabbitTemplate"]
    RT --> RC["SimpleRoutingConnectionFactory"]
    RC -->|"east"| EC["CachingConnectionFactory east"]
    RC -->|"west"| WC["CachingConnectionFactory west"]
    EC --> EB["RabbitMQ east<br/>vhost /orders"]
    WC --> WB["RabbitMQ west<br/>vhost /orders"]
    EB --> EQ["orders.in (east)"]
    WB --> WQ["orders.in (west)"]
    EQ --> EL["@RabbitListener east"]
    WQ --> WL["@RabbitListener west"]
```

The two `orders.in` queues above merely **share a name**. They belong to two isolated namespaces: publishing to east does not create a copy in west.

## 2. How Does a Routing Connection Factory Differ from Message Routing?

`AbstractRoutingConnectionFactory` lives in the `org.springframework.amqp.rabbit.connection` package. It implements `ConnectionFactory`, maintains a `lookupKey -> target ConnectionFactory` map, and selects a target when asked for a connection.

| Component | Decision | Example |
| --- | --- | --- |
| `AbstractRoutingConnectionFactory` | Chooses which broker/vhost to connect to. | `east` → `eastConnectionFactory`. |
| `CachingConnectionFactory` | Manages connections and channels to one specific target. | `localhost:5672`, vhost `/orders`. |
| `RabbitTemplate` | Publishes to an exchange/routing key **on the selected broker**. | Exchange `orders.events`, routing key `orders.created`. |
| RabbitMQ exchange + binding | Routes messages to queues **within the same broker/vhost**. | Binding routes messages into `orders.in`. |
| `@RabbitListener` container | Subscribes a consumer to a queue on one target connection. | Separate consumer on east or west. |
| `RabbitAdmin` | Declares exchanges/queues/bindings on its configured broker. | Only declares the east queue via `eastAdmin`. |

Crucially, a routing connection factory **does not automatically synchronize messages between brokers** and **does not automatically fail over to another broker when one target fails**. If you only need to reach multiple nodes of **a single RabbitMQ cluster**, configuring multiple addresses via `CachingConnectionFactory.setAddresses(...)` is usually more appropriate. A routing connection factory fits when **selecting targets by business context**.

### Lookup Mechanism

```mermaid
flowchart TD
    S["RabbitTemplate needs a Connection"] --> K["Resolve lookupKey"]
    K --> M{"Key in<br/>targetConnectionFactories?"}
    M -->|"Yes"| T["Use matching target factory"]
    M -->|"No"| F{"Default/fallback<br/>allowed?"}
    F -->|"Yes"| D["Default target factory"]
    F -->|"No"| X["Throw config/routing error"]
    T --> C["Acquire connection/channel"]
    D --> C
```

`SimpleRoutingConnectionFactory` is the built-in implementation of this base class. It uses `SimpleResourceHolder` to read a lookup key **bound to the current thread**. You do not need to subclass `AbstractRoutingConnectionFactory` if thread-bound selection fits your needs.

## 3. Lookup Key Selection and Fallback Policy

Suppose the application only allows two internal keys: `east` and `west`. These are logical names, **not hostnames or credentials accepted directly from clients**.

| Lookup key | Target | Expected outcome |
| --- | --- | --- |
| `east` | Factory east | Publishes to east. |
| `west` | Factory west | Publishes to west. |
| `north` | None | Throws exception; does not misroute to another broker. |
| `null` or unset context | None | Throws exception if no default is configured. |

Three configuration methods to distinguish:

- `setTargetConnectionFactories(Map<Object, ConnectionFactory>)` registers the target map.
- `setDefaultTargetConnectionFactory(cf)` sets a fallback target for valid fallback scenarios.
- `setLenientFallback(boolean)`: defaults to `true`. With `false`, a **non-null** key that does not exist throws `IllegalStateException`; a **null** key can still fall back to the default if one is configured.

For multi-tenant or data-isolated regions, prefer **fail-closed**: configure no default and set `setLenientFallback(false)`. Writing to the wrong broker is usually far riskier than rejecting a publish explicitly.

## 4. Spring Boot Configuration with Two Targets

Examples use Spring Boot, Java 17+, and the `spring-boot-starter-amqp` dependency. The Spring AMQP classes in this lesson belong to the **AMQP 0-9-1 (`spring-rabbit`)** layer. Addresses, users, vhosts, and passwords must be configured per environment.

### 4.1. Declaring Connection Properties

```yaml
# application.yml — never commit real passwords to source control.
app:
  rabbit:
    east:
      host: localhost
      port: 5672
      username: east_app
      password: ${RABBIT_EAST_PASSWORD}
      virtual-host: /orders
    west:
      host: localhost
      port: 5673
      username: west_app
      password: ${RABBIT_WEST_PASSWORD}
      virtual-host: /orders
```

Two ports are used merely to illustrate two local RabbitMQ instances. In production, manage passwords/TLS via a secret manager and grant least-privilege permissions per vhost.

### 4.2. Creating Two `CachingConnectionFactory` Beans

```java
package example.multibroker;

import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BrokerTargets {

    @Bean("eastConnectionFactory")
    CachingConnectionFactory east(
            @Value("${app.rabbit.east.host}") String host,
            @Value("${app.rabbit.east.port}") int port,
            @Value("${app.rabbit.east.username}") String user,
            @Value("${app.rabbit.east.password}") String password,
            @Value("${app.rabbit.east.virtual-host}") String vhost) {
        return createTarget(host, port, user, password, vhost);
    }

    @Bean("westConnectionFactory")
    CachingConnectionFactory west(
            @Value("${app.rabbit.west.host}") String host,
            @Value("${app.rabbit.west.port}") int port,
            @Value("${app.rabbit.west.username}") String user,
            @Value("${app.rabbit.west.password}") String password,
            @Value("${app.rabbit.west.virtual-host}") String vhost) {
        return createTarget(host, port, user, password, vhost);
    }

    private CachingConnectionFactory createTarget(
            String host, int port, String user, String password, String vhost) {
        CachingConnectionFactory cf = new CachingConnectionFactory(host);
        cf.setPort(port);
        cf.setUsername(user);
        cf.setPassword(password);
        cf.setVirtualHost(vhost);
        cf.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);
        cf.setPublisherReturns(true);
        return cf;
    }
}
```

Each target maintains its own connection/channel cache and lifecycle. Never mutate host/vhost on the same factory per message; define fixed connection targets and let the routing factory choose between them.

**Multiple-bean note:** when multiple `ConnectionFactory` beans exist, untargeted injections become ambiguous. Use `@Qualifier`, and configure templates, admins, and listener containers **explicitly**. If the application uses Spring Boot auto-configuration, verify that auto-created beans remain appropriate when adding multiple factories.

### 4.3. Creating `SimpleRoutingConnectionFactory` and `RabbitTemplate`

```java
package example.multibroker;

import java.util.HashMap;
import java.util.Map;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactoryContextWrapper;
import org.springframework.amqp.rabbit.connection.SimpleRoutingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RoutingSetup {

    @Bean("routingConnectionFactory")
    SimpleRoutingConnectionFactory routingConnectionFactory(
            @Qualifier("eastConnectionFactory") ConnectionFactory east,
            @Qualifier("westConnectionFactory") ConnectionFactory west) {
        Map<Object, ConnectionFactory> targets = new HashMap<>();
        targets.put("east", east);
        targets.put("west", west);

        SimpleRoutingConnectionFactory routing =
                new SimpleRoutingConnectionFactory();
        routing.setTargetConnectionFactories(targets);
        routing.setLenientFallback(false);
        // No default set: missing key rejects the publish.
        return routing;
    }

    @Bean("routedRabbitTemplate")
    RabbitTemplate routedRabbitTemplate(
            @Qualifier("routingConnectionFactory")
            SimpleRoutingConnectionFactory routing) {
        RabbitTemplate template = new RabbitTemplate(routing);
        template.setMandatory(true);
        return template;
    }

    @Bean
    ConnectionFactoryContextWrapper brokerContext(
            @Qualifier("routingConnectionFactory")
            SimpleRoutingConnectionFactory routing) {
        return new ConnectionFactoryContextWrapper(routing);
    }
}
```

Both targets in this example enable **publisher confirms and returns in the same mode**. Spring AMQP validates consistency of these properties across targets. Starting from versions supporting `setConsistentConfirmsReturns(false)`, an application can deliberately disable that validation if differing configurations are truly needed, provided differences in publish outcomes are handled properly.

## 5. Approach A: Routing with `ConnectionFactoryContextWrapper`

`ConnectionFactoryContextWrapper` is a Spring AMQP 2.3+ utility that executes a `Runnable` or `Callable` within a scope bound to a lookup key. It cleans up the context on exit even if the code throws an exception.

```java
package example.multibroker;

import java.util.Set;
import org.springframework.amqp.rabbit.connection.ConnectionFactoryContextWrapper;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private static final Set<String> ALLOWED = Set.of("east", "west");
    private final RabbitTemplate template;
    private final ConnectionFactoryContextWrapper context;

    public OrderPublisher(
            @Qualifier("routedRabbitTemplate") RabbitTemplate template,
            ConnectionFactoryContextWrapper context) {
        this.template = template;
        this.context = context;
    }

    public void publish(String brokerKey, String eventId) {
        if (!ALLOWED.contains(brokerKey)) {
            throw new IllegalArgumentException(
                    "Invalid broker: " + brokerKey);
        }
        context.run(brokerKey, () ->
                template.convertAndSend("", "orders.in", eventId));
    }
}
```

Calling it:

```java
publisher.publish("east", "EVENT-1001");
publisher.publish("west", "EVENT-2001");
```

Each call sends to the **default exchange** `""` on the selected broker with routing key `orders.in`. Each broker must have an existing `orders.in` queue. This routing approach avoids creating two separate `RabbitTemplate` beans for the producer.

**Limitation:** `context.run` only guarantees binding/unbinding the lookup key; it does not guarantee the broker persisted/routed the message or that a consumer processed it. For reliable delivery, you still need confirms/returns, bounded retries, and idempotency.

### 5.1. Manual Binding with `SimpleResourceHolder`

If not using the wrapper, you can bind directly:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.connection.SimpleResourceHolder;

ConnectionFactory routing = template.getConnectionFactory();
SimpleResourceHolder.bind(routing, "east");
try {
    template.convertAndSend("", "orders.in", "EVENT-1002");
} finally {
    SimpleResourceHolder.unbind(routing);
}
```

The `bind` key is **the routing connection factory instance**, and `"east"` is **the lookup key value**. Do not swap the two arguments. `SimpleResourceHolder.bind(...)` does not allow overwriting an already bound value for the same key; when nested scopes are needed, use `push`/`pop` or an appropriately scoped wrapper.

**Always unbind in `finally`.** If forgotten, a thread in a web server/executor pool can reuse the previous request's key and route a new tenant's message to the wrong broker.

### 5.2. Thread Context Does Not Automatically Cross `@Async` or `CompletableFuture`

`SimpleRoutingConnectionFactory` uses `ThreadLocal`. When switching to a worker thread or a Reactor scheduler, the original thread's context does not follow automatically.

```java
import java.util.concurrent.CompletableFuture;

// WRONG: task may run after the wrapper has unbound on the original thread.
context.run("east", () ->
        CompletableFuture.runAsync(() ->
                template.convertAndSend("", "orders.in", "EVENT-X")));

// RIGHT: pass brokerKey as data and bind on the thread that actually publishes.
CompletableFuture.runAsync(() ->
        context.run("east", () ->
                template.convertAndSend("", "orders.in", "EVENT-X")));
```

When using Reactor, treat `ThreadLocal` as distinct from Reactor Context and know which thread executes the RabbitMQ operation. Never store a static mutable `currentBroker` field as global context, as concurrent requests will overwrite one another.

## 6. Approach B: Selecting a Broker via `RabbitTemplate` SpEL Selectors

`RabbitTemplate` supports two properties:

- `sendConnectionFactorySelectorExpression`: evaluated on **send/sendAndReceive**; the root object is the outgoing `org.springframework.amqp.core.Message`.
- `receiveConnectionFactorySelectorExpression`: evaluated on **receive/receiveAndReply**; the root object is the **queue name**.

If the expression returns a `lookupKey`, the template can use it to select a target on `AbstractRoutingConnectionFactory`. This enables routing by message header without manually binding context.

### 6.1. Configuring a Selector Reading the `brokerKey` Header

```java
import org.springframework.amqp.rabbit.connection.SimpleRoutingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.expression.spel.standard.SpelExpressionParser;

@Configuration
public class HeaderRoutingConfig {
    @Bean("headerRoutedRabbitTemplate")
    RabbitTemplate template(
            @Qualifier("routingConnectionFactory")
            SimpleRoutingConnectionFactory routing) {
        RabbitTemplate template = new RabbitTemplate(routing);
        template.setMandatory(true);
        template.setSendConnectionFactorySelectorExpression(
                new SpelExpressionParser().parseExpression(
                        "messageProperties.headers['brokerKey']"));
        return template;
    }
}
```

Publishing via `headerRoutedRabbitTemplate`:

```java
// brokerKey has been validated against a server-side allowlist.
String brokerKey = "west";
headerRoutedRabbitTemplate.convertAndSend(
        "", "orders.in", "EVENT-2002", message -> {
            message.getMessageProperties().setHeader("brokerKey", brokerKey);
            return message;
        });
```

The header is attached **before the template needs to pick a connection**. Do not merely put a broker key inside a DTO and assume Spring automatically inspects the DTO for routing. If SpEL returns `null`, the template falls back to the factory's normal routing mechanism, such as ThreadLocal context; without a context or default in this example, the publish fails.

If a header originates externally, never trust it directly to pick a broker. Authenticate the tenant and map it to an internal, server-controlled key.

### 6.2. Receive Selectors and Same-Named Queues

For `receiveConnectionFactorySelectorExpression`, the root is the queue name. You can write an expression selecting by **queue name** when the name alone identifies the target:

```java
template.setReceiveConnectionFactorySelectorExpression(
        new SpelExpressionParser().parseExpression(
                "#root == 'east.orders.in' ? 'east' : 'west'"));
```

This is only a snippet illustrating SpEL syntax. With **two brokers sharing the same queue name `orders.in`**, the queue name lacks distinguishing information: use a wrapper/context or two explicit templates/factories. Never write an expression with a default branch routing to west on an unrecognized queue name in a tenant-isolated environment.

## 7. `@RabbitListener` and Connection Targets for Consumers

A consumer must connect to a broker, open a channel, and register `basic.consume` **before** receiving messages. Therefore, `@RabbitListener` **cannot inspect a header in an as-yet-unreceived message to decide beforehand which broker to connect to**.

With two brokers sharing the queue name `orders.in`, the most maintainable approach is creating **two listener container factories**, each directly referencing its target.

### 7.1. Dedicated Listener Container Factories

```java
package example.multibroker;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiBrokerListenersConfig {
    @Bean("eastListenerFactory")
    SimpleRabbitListenerContainerFactory eastFactory(
            @Qualifier("eastConnectionFactory") ConnectionFactory east) {
        return factory(east);
    }

    @Bean("westListenerFactory")
    SimpleRabbitListenerContainerFactory westFactory(
            @Qualifier("westConnectionFactory") ConnectionFactory west) {
        return factory(west);
    }

    private SimpleRabbitListenerContainerFactory factory(ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(cf);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        f.setConcurrentConsumers(1);
        f.setPrefetchCount(10);
        return f;
    }
}
```

```java
package example.multibroker;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RegionListeners {
    @RabbitListener(
            queues = "orders.in", containerFactory = "eastListenerFactory")
    public void onEast(String eventId) {
        System.out.println("EAST: " + eventId);
    }

    @RabbitListener(
            queues = "orders.in", containerFactory = "westListenerFactory")
    public void onWest(String eventId) {
        System.out.println("WEST: " + eventId);
    }
}
```

The two listeners connect to two separate RabbitMQ namespaces. Under `AcknowledgeMode.AUTO`, Spring AMQP ACKs after the listener succeeds; when the listener fails, nack/requeue/dead-letter behavior depends on container and broker policy. `AUTO` is not broker auto-ack upon delivery.

### 7.2. If You Actually Use a Routing Factory for Listeners

Spring AMQP also supports `RoutingConnectionFactory` on listener containers. In that case, the lookup key is built from the **list of queue names** (including square brackets), for example:

```text
setQueueNames("orders.in")       -> "[orders.in]"
lookupKeyQualifier = "east"      -> "east[orders.in]"
lookupKeyQualifier = "west"      -> "west[orders.in]"
```

`AbstractMessageListenerContainer.setLookupKeyQualifier(...)` prepends a prefix to distinguish two containers listening to **same-named queues on two brokers**. To use this mode, register target keys `east[orders.in]` and `west[orders.in]` (different from the producer's `east`/`west` keys), then configure the qualifier on the corresponding container.

In this lab, we use **direct targets on container factories** as in Section 7.1 to avoid key confusion and improve observability. Never assume a ThreadLocal key bound during an HTTP request will control a listener container running on its own independent thread.

## 8. `RabbitAdmin`: Declaring Topology on the Right Broker

Correct publish routing is not enough if exchanges/queues/bindings are declared on the wrong broker. When multiple `RabbitAdmin` beans exist in one Spring context, by default each admin can process every `Declarable` bean it sees.

For multi-broker applications, use:

- `RabbitAdmin.setExplicitDeclarationsOnly(true)`: the admin only declares resources explicitly assigned to it.
- `Queue`/`Exchange`/`Binding.setAdminsThatShouldDeclare(admin)`: binds resources to permitted admins.

### 8.1. Two Admins and Two Same-Named Queues

```java
package example.multibroker;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiBrokerAdminConfig {

    @Bean("eastAdmin")
    RabbitAdmin eastAdmin(
            @Qualifier("eastConnectionFactory") ConnectionFactory east) {
        RabbitAdmin admin = new RabbitAdmin(east);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean("westAdmin")
    RabbitAdmin westAdmin(
            @Qualifier("westConnectionFactory") ConnectionFactory west) {
        RabbitAdmin admin = new RabbitAdmin(west);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean("eastOrdersQueue")
    Queue eastQueue(@Qualifier("eastAdmin") RabbitAdmin admin) {
        Queue queue = QueueBuilder.durable("orders.in").build();
        queue.setAdminsThatShouldDeclare(admin);
        return queue;
    }

    @Bean("westOrdersQueue")
    Queue westQueue(@Qualifier("westAdmin") RabbitAdmin admin) {
        Queue queue = QueueBuilder.durable("orders.in").build();
        queue.setAdminsThatShouldDeclare(admin);
        return queue;
    }
}
```

Each admin uses a **direct target connection factory**, not context routing. When using direct/topic exchanges, assign the declaring admin **to the exchange, queue, and binding alike**. A binding declared on the wrong broker will not be fixed by routing `RabbitTemplate` properly.

`@RabbitListener(queues = "orders.in")` assumes the queue already exists; the example above provides `Queue` beans and `RabbitAdmin` beans to auto-declare per connection. Spring AMQP 2.3+ **multi-broker support** utilities also support declarations via `queuesToDeclare`/`bindings` under the corresponding multi-rabbit setup. That mechanism differs from `queues`, which merely references an existing queue name; do not treat the two forms as automatically equivalent.

## 9. Routing Context and Transactions: Keep Boundaries Clear

### 9.1. Lookup Keys Apply When Acquiring a Connection/Channel

Routing typically resolves the target when the framework requests a connection/channel. If a transaction already holds a RabbitMQ resource bound to the thread, changing the key mid-transaction **does not guarantee** the next command opens a new connection on a different broker.

```java
// The two operations below are two separate publishes,
// NOT an atomic transaction across two brokers:
context.run("east", () ->
        template.convertAndSend("", "orders.in", "EVENT-E"));
context.run("west", () ->
        template.convertAndSend("", "orders.in", "EVENT-W"));
```

Do not use `@Transactional` or `channelTransacted=true` expecting a rollback on east to roll back west. If an event must reliably reach multiple brokers, use a **durable outbox**/stateful workflow storing the target key alongside the event ID, publish to each destination with confirms, and handle duplicates on the consumer side.

### 9.2. Do Not Turn Routing into Ad-Hoc Failover

If east goes down, `SimpleRoutingConnectionFactory` will **not automatically redirect the `east` key to `west`**. Switching destinations on failure can violate tenant isolation, ordering, and source-of-truth boundaries. Only fail over across brokers if the system has pre-designed replication/data synchronization and cutover rules. For failover between nodes in the same cluster, configuring multiple node addresses on the target `CachingConnectionFactory` is the proper approach.

### 9.3. Validate Broker Keys at Trusted Boundaries

Never accept raw hostnames, vhosts, usernames, or arbitrary keys supplied by external callers. Instead, authenticate the tenant and look up an application-managed **tenant → brokerKey** mapping; only allowlisted keys may be used. Keep passwords in a secret manager and never print them in logs or headers.

## 10. Publisher Confirms, Retries, and Reliability per Broker

`RabbitTemplate.convertAndSend(...)` returning does not mean the consumer completed business processing. When the network fails during publishing, the broker might **have already received** the message even if the producer never saw the confirm, or the message might never have reached the broker. Retrying without idempotency can create duplicates.

For each broker, establish:

1. **Correlated publisher confirms**: track broker publish acknowledgments; **publisher returns + mandatory** to detect unroutable messages.
2. **Bounded retries with backoff**: preserve the same `eventId` and **targetBrokerKey** when retrying; never switch destinations because of a timeout.
3. **Transactional Outbox** when events originate from DB transactions: save payload, event ID, and broker key in one DB transaction; the publisher reads the outbox and sends via the routing factory.
4. **Idempotent consumer**: if the broker received the message before the producer lost the confirm, retries produce duplicates; use unique event IDs/processing records, transactions, and ACKs after success.
5. **Per-broker DLX/DLQ and observability**: configure separate queues, retries, DLQs, permissions, queue depth, unacked counts, publisher confirm timeouts, and redelivery rates.

A routing factory does not carry exchanges/queues/bindings over to another broker. The same routing key on east and west can hit two different topologies, so validate every target's configuration.

## 11. Practice and Testing

Set up two RabbitMQ instances/vhosts in a test environment, configure user permissions, and create the topology from Section 8. Use each broker's own Management UI to inspect state.

### 11.1. Routing to the Right Target on Publish

```java
publisher.publish("east", "EVENT-E-1");
publisher.publish("west", "EVENT-W-1");
```

Expected result:

| Broker | Queue | Receiving listener |
| --- | --- | --- |
| east | `orders.in` | `onEast` receives `EVENT-E-1`. |
| west | `orders.in` | `onWest` receives `EVENT-W-1`. |

Seeing "sent" in logs is not enough. Inspect connections, vhosts, queues, consumer counts, publisher confirms, and deliveries in both Management UIs.

### 11.2. Invalid/Missing Keys Must Fail

```java
publisher.publish("north", "INVALID-KEY");

// Without context, and with no default on the routing factory:
routedRabbitTemplate.convertAndSend("", "orders.in", "NO-CONTEXT");
```

The first call is rejected by `OrderPublisher`'s allowlist. The second lacks a lookup key/target and must throw an error; verify neither broker receives a message.

### 11.3. Exceptions Must Not Leak Context

```java
try {
    context.run("east", () -> {
        throw new IllegalStateException("Simulated error");
    });
} catch (IllegalStateException expected) {
    // Wrapper already unbound in finally.
}

publisher.publish("west", "EVENT-W-AFTER-ERROR");
```

`EVENT-W-AFTER-ERROR` must arrive at west. This test is critical when the application runs on executors/thread pools.

### 11.4. Broker East Temporarily Disconnected

1. Stop broker east in the test environment.
2. Send an event to east; record the exception/confirm timeout or uncertain outcome state.
3. Send another event to west; west continues working if its connection is healthy.
4. Restore east, and observe the listener and admin re-declaring topology as configured.
5. Retry the east event via durable persistence and verify duplicates are handled idempotently.

Do not conclude that reconnecting automatically resends all failed publishes. A routing connection factory only picks a factory—it does not **buffer or replay** messages.

### 11.5. Same-Named Queue on Both Brokers

Verify both brokers have their own `orders.in` with the same name but no shared messages. Delete the test queue on west and observe `westAdmin` re-declaring it when the connection initializes/recovers (if config, permissions, and auto-declare allow); `eastAdmin` must never declare resources on west. If `PRECONDITION_FAILED` occurs due to differing queue arguments, fix the config/migration rather than increasing reconnect attempts.

## 12. Common Pitfalls and Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Message sent to wrong broker after another request. | Missing ThreadLocal unbind; thread pool reuses old key. | Use `ConnectionFactoryContextWrapper` or `finally`. |
| `IllegalStateException`: target not found. | Unbound key, typo, or missing map entry. | Validate allowlist, check `lenientFallback`/default and bindings. |
| Listener uses routing factory but cannot find target. | Container lookup key has `[queue]`/qualifier format, differing from producer key. | Use direct target or register matching key. |
| Both `RabbitAdmin` beans create every queue. | Missing `explicitDeclarationsOnly`/declaring admins. | Configure scoped admins for each resource. |
| App fails initializing routing factory. | Targets have inconsistent publisher confirms/returns. | Align config or handle intentionally via appropriate API. |
| `@Async` publish lacks brokerKey. | ThreadLocal does not propagate to new thread. | Pass brokerKey as a parameter and bind inside worker thread. |
| East down, data goes to west. | Uncontrolled fallback configured. | Fail-closed; store target in outbox. |
| Consumer sees no message despite producer confirm. | Wrong routing key/binding, or confirm does not reflect consumer handling. | Track returns, queue depth, consumer ACKs, and DLQs. |
| Two listeners registered for same queue name, one broker has zero consumers. | `containerFactory` points to wrong target. | Use explicit `@Qualifier`/factory names; verify in Management UI. |
| `@RabbitListener`'s `queues` does not auto-declare queue. | Queue name referenced without valid topology creation. | Create `Queue`/`RabbitAdmin` beans or use multi-rabbit auto-declaration properly. |

## 13. Self-Check Questions

1. At what layer does `AbstractRoutingConnectionFactory` differ from `DirectExchange`?
2. In `SimpleResourceHolder.bind(routing, "east")`, why is the first argument **the routing factory**?
3. With `lenientFallback=false`, what happens on an unmatched key `north`? When can a `null` key fall back?
4. Why can't a `@RabbitListener` read a message's payload to decide **in advance** which broker to connect to?
5. What different settings do two listeners consuming a queue named `orders.in` on two brokers require?
6. Why must exchanges/queues/bindings all be assigned to their respective `RabbitAdmin`?
7. Why isn't the original thread's context automatically available inside `CompletableFuture.runAsync`?
8. If east is down, should you automatically switch the key to west just to finish sending?
9. Why can't a RabbitMQ transaction guarantee two publishes across two brokers commit atomically?

**Suggested answers:** (1) the routing factory picks the broker/vhost, while the exchange routes within a broker/vhost; (2) it serves as the ThreadLocal resource map key, and `east` is the lookup value; (3) an unmatched non-null key throws an error, while a null key can use the default if configured; (4) the consumer must connect and register before receiving messages; (5) separate target `ConnectionFactory` and `containerFactory`; (6) to prevent declaring on the wrong broker; (7) ThreadLocal is per-thread; (8) only when a valid failover/replication policy exists; (9) there is no distributed atomic transaction spanning two RabbitMQ brokers.

## 14. Summary

`AbstractRoutingConnectionFactory` enables Spring AMQP to select connections by an application-defined **lookup key**. `SimpleRoutingConnectionFactory` reads keys from `SimpleResourceHolder`; `ConnectionFactoryContextWrapper` handles safe bind/unbind scoping, while `RabbitTemplate` SpEL selectors enable routing by message or queue. For consumers, you should generally attach `@RabbitListener` to **each broker's container factory**; if using a routing factory on containers, register keys/qualifiers in the exact expected format. `RabbitAdmin` must have its declaration scope restricted per broker.

A routing connection factory only solves **connection target selection**. A reliable asynchronous system still requires validating broker keys, failing closed, publisher confirms/returns, target-scoped retries/outbox, idempotent consumers, and observability per RabbitMQ broker/vhost.

## References

- [Spring AMQP — Connection and Resource Management: Routing Connection Factory](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): lookup keys, `SimpleRoutingConnectionFactory`, `SimpleResourceHolder`, SpEL selectors, and listener containers.
- [Spring AMQP — Multiple Broker (or Cluster) Support](https://docs.spring.io/spring-amqp/reference/amqp/multi-rabbit.html): multiple brokers, `ConnectionFactoryContextWrapper`, and listener/admin configuration.
- [Spring AMQP — Configuring the Broker: Conditional Declaration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `explicitDeclarationsOnly`, `setAdminsThatShouldDeclare`.
- [Spring AMQP — `AbstractRoutingConnectionFactory` Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/AbstractRoutingConnectionFactory.html): target maps, defaults, fallback, and consistency checks.
- [Spring AMQP — `SimpleResourceHolder` Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/SimpleResourceHolder.html): `bind`, `unbind`, `push`, `pop`.
- [Spring AMQP — `ConnectionFactoryContextWrapper` Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/ConnectionFactoryContextWrapper.html): scoped `run`/`call`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirms, returns, consumer acks, and delivery guarantee boundaries.
