# DestinationResolver, Queue, Topic, and pubSubDomain in Spring JMS

> **Chapter:** Spring JMS  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — learning Apache ActiveMQ Classic and Artemis for asynchronous communication using queues/topics/routing and JMS; practicing Java producer/consumer, acknowledgment, transactions, redelivery, DLQ, security, and reliable operations.  
> **Focus:** How Spring JMS turns a **`String` destination name** into **`jakarta.jms.Queue` or `jakarta.jms.Topic`**, the role of `DestinationResolver`, and the `pubSubDomain` flag on both **`JmsTemplate`** and **listener containers**. Examples use **Spring Boot 3.5.8, Java 17, Spring JMS 6.x, and Artemis native Jakarta JMS**, with comparisons to ActiveMQ Classic.

## 1. Diagnostic Question: Same Name, Yet Producer and Consumer Never Meet?

One application sends a message:

```java
jmsTemplate.convertAndSend("orders.events", "OrderCreated:O-1001");
```

Another application listens:

```java
@JmsListener(destination = "orders.events")
public void onEvent(String payload) {
    System.out.println(payload);
}
```

Both string names are **character-for-character identical**. Yet the listener may receive nothing. The reason is not necessarily the broker or network:

- `JmsTemplate` may be creating **`Queue("orders.events")`**.
- `@JmsListener` may be subscribing to **`Topic("orders.events")`**.
- Or vice versa.
- In ActiveMQ Classic, a queue and a topic are **two distinct JMS destination types** even when their text names match.
- In Artemis, they typically map to different **address + routing type + queue bindings** (`anycast` for queues, `multicast` for topics). Matching names alone do not guarantee identical routing.

The core takeaway:

**The name `"orders.events"` only uniquely identifies a `Destination` once you know whether the resolver wants a `Queue` or a `Topic`, or when an existing `Destination` object comes from JNDI/registry.**

### 1.1. Path Diagram

```mermaid
flowchart TD
    S1["Producer JmsTemplate<br/>convertAndSend(String name, payload)"]
    S2["Listener container from @JmsListener<br/>destination=String name"]
    S1 --> RP["DestinationResolver<br/>resolveDestinationName(session, name, pubSubDomain)"]
    S2 --> RC["DestinationResolver<br/>resolveDestinationName(session, name, pubSubDomain)"]
    RP -->|"false"| PQ["jakarta.jms.Queue"]
    RP -->|"true"| PT["jakarta.jms.Topic"]
    RC -->|"false"| CQ["jakarta.jms.Queue"]
    RC -->|"true"| CT["jakarta.jms.Topic"]
    PQ --> BQ["Broker: Queue/anycast"]
    CQ --> BQ
    PT --> BT["Broker: Topic/multicast"]
    CT --> BT
```

**`pubSubDomain` is not carried in the message payload, nor inferred by the broker from the queue name.** It is a **Spring JMS client-side option** telling the dynamic resolver which destination type to create.

## 2. Four Concepts Commonly Confused

| Concept | Example | What does it decide? | What does it **not** decide on its own? |
|---|---|---|---|
| **Destination name** | `"orders.created"` | An identifier string declared in code/config | Does not specify Queue vs Topic |
| **JMS Destination object** | `jakarta.jms.Queue`, `jakarta.jms.Topic` | Specific JMS target type used to send/subscribe | Does not guarantee the broker has the right physical binding/ACL |
| **`DestinationResolver`** | `DynamicDestinationResolver`, `JndiDestinationResolver` | How `String` maps to `Destination` | Not a message processor or transaction manager |
| **`pubSubDomain`** | `false`/`true` | Hint selecting queue or topic when the resolver must distinguish domains | Does not create durable subscriptions or convert a queue to a topic inside the broker |
| **Broker routing** | Classic queue/topic or Artemis anycast/multicast | Which queue/subscription receives messages | Not altered by setting a flag on an unused Spring bean |

Two core destination types:

- **`Queue` (point-to-point):** multiple competing consumers listen to one physical queue; normally **each message is processed successfully by one consumer**.
- **`Topic` (publish/subscribe):** each eligible subscription can receive its own copy of an event. A topic with two online non-durable subscribers produces two deliveries, rather than splitting one event in half.

**Saying "JMS only needs a name" leaves out half the contract.** Always document **destination type**, **name**, **consumer/subscription semantics**, and **broker routing** in the interface contract.

## 3. Where Does DestinationResolver Operate?

### 3.1. Standard Spring JMS Interface

In Spring Framework 6.x with `jakarta.jms`:

```java
package org.springframework.jms.support.destination;

public interface DestinationResolver {
    Destination resolveDestinationName(
            Session session,
            String destinationName,
            boolean pubSubDomain) throws JMSException;
}
```

Where:

- `session`: `jakarta.jms.Session` used to dynamically create/resolve the destination if needed; JNDI implementations may not need the session for lookup.
- `destinationName`: string name supplied by the application.
- `pubSubDomain=false`: requests point-to-point (`Queue`).
- `pubSubDomain=true`: requests publish/subscribe (`Topic`).
- Return value is `jakarta.jms.Destination`; Spring passes this object to the JMS provider when creating producers/consumers.

Call sequence of `JmsTemplate.convertAndSend(String, Object)`:

```text
Business code
  jmsTemplate.convertAndSend("orders.created", payload)
      |
      v
JmsTemplate [connectionFactory + resolver + pubSubDomain]
      |
      +-- acquire JMS Connection and Session per configuration
      |
      +-- DestinationResolver.resolveDestinationName(
              session, "orders.created", pubSubDomain)
      |      |
      |      +-- returns Queue or Topic
      |
      +-- MessageConverter converts payload to JMS Message
      |
      +-- MessageProducer.send(destination, message)
      |
      +-- close/return JMS resources to pool
```

**Key point:** `MessageConverter` handles **message body/headers/properties**, while `DestinationResolver` handles **message destination**. Configuring a JSON `MessageConverter` does not turn `"orders.events"` into a topic.

### 3.2. What Happens When Passing a Pre-Built `Destination` Object?

Spring JMS provides overloads taking a `jakarta.jms.Destination` directly:

```java
// Fragment: topic obtained from JNDI or created via provider/JMS Session.
Topic topic = ...;

JmsTemplate template = ...;
template.convertAndSend(topic, "OrderCreated:O-1001");
```

In this call, **the `Topic` object already determines the destination type**. Spring does not call `DestinationResolver` on a string name to figure out the type. `template.setPubSubDomain(false)` cannot turn a `Topic` object into a Queue.

That is why distinguishing overloads matters:

| Call | Needs name resolution? | Does `pubSubDomain` typically apply? |
|---|---|---|
| `convertAndSend("orders.created", payload)` | **Yes**, takes a `String` | **Yes** with a dynamic resolver |
| `send("orders.created", creator)` | **Yes** | **Yes** with a dynamic resolver |
| `receive("orders.created")` | **Yes** | **Yes** with a dynamic resolver |
| `convertAndSend(queueObject, payload)` | No name resolution | Cannot change the existing type |
| `convertAndSend(topicObject, payload)` | No name resolution | Cannot change the existing type |
| `@JmsListener(destination="orders.created")` | Listener container resolves the name | **Yes**, from the **container factory config**, not the template |

### 3.3. "Dynamic Destination" Does Not Mean Broker Auto-Create

An important misconception: `DynamicDestinationResolver` calls `Session.createQueue(name)` or `Session.createTopic(name)`. **Dynamic** here only describes how the destination object is obtained by name—it **does not guarantee** that the broker already has the physical address/queue or that the user is authorized to create it.

Depending on the provider, broker settings, and ACLs:

- The call may return a destination handle **without** creating a physical queue yet.
- The broker may auto-create the destination when the producer/consumer connects.
- The broker may **reject** the operation due to a missing address/queue, mismatched routing type, or insufficient permissions.
- In Artemis, `createQueue("X")` relates to an anycast address and queue, whereas `createTopic("X")` relates to a multicast address and subscription queues.
- In Classic, queues/topics may be auto-created per broker policy, subject to security restrictions.

**Do not treat `DestinationResolver` as a broker provisioning tool or security control.** In production, define topology and ACLs independently through controlled configuration/infrastructure.

## 4. DynamicDestinationResolver: Default and Exact Mechanism

Spring `JmsTemplate` and Spring JMS listener destination accessors normally default to `DynamicDestinationResolver` if no other resolver is configured.

Simplified equivalent logic:

```java
public Destination resolveDestinationName(
        Session session, String name, boolean pubSubDomain)
        throws JMSException {

    return pubSubDomain
            ? session.createTopic(name)
            : session.createQueue(name);
}
```

This is *behavioral pseudocode*, not verbatim Spring source code.

Result table:

| Name string | pubSubDomain | DynamicDestinationResolver calls | Result |
|---|---|---|---|
| `"demo.orders.created"` | `false` | `session.createQueue("demo.orders.created")` | `Queue` |
| `"demo.orders.events"` | `true` | `session.createTopic("demo.orders.events")` | `Topic` |
| `"demo.orders.events"` | `false` | `session.createQueue("demo.orders.events")` | **Queue instead of intended Topic** |
| `"demo.orders.created"` | `true` | `session.createTopic("demo.orders.created")` | **Topic instead of intended Queue** |

**Never infer type from suffixes like `.events`, `.queue`, `.topic`.** `DynamicDestinationResolver` does not inspect naming conventions to guess the type; it uses the `pubSubDomain` boolean passed by the caller.

### 4.1. Defining the Resolver Explicitly in Spring

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.support.destination.DestinationResolver;
import org.springframework.jms.support.destination.DynamicDestinationResolver;

@Configuration
public class DestinationConfiguration {
    @Bean
    DestinationResolver destinationResolver() {
        return new DynamicDestinationResolver();
    }
}
```

Declaring this bean is optional if you only need Spring's default. An explicit bean is useful when ensuring **templates and listeners share the same resolver** and making it easy to swap implementations for testing.

**Note:** Sharing one resolver instance **does not mean** Queue/Topic always matches; each caller still supplies its own **`pubSubDomain`**. Configure both the template and the listener factory consistently.

## 5. Where Does pubSubDomain Live?

### 5.1. For the Producer: `JmsTemplate`

```java
JmsTemplate queueTemplate = new JmsTemplate(connectionFactory);
queueTemplate.setPubSubDomain(false); // default Queue

JmsTemplate topicTemplate = new JmsTemplate(connectionFactory);
topicTemplate.setPubSubDomain(true);  // Topic
```

- `false` is the default on Spring JMS destination accessors: **point-to-point** for String names.
- `true` instructs the dynamic resolver to return a **Topic**.
- This setting is **per `JmsTemplate` bean**.
- Using **one** singleton `JmsTemplate` and repeatedly toggling `setPubSubDomain(true/false)` per request introduces a race condition: request A can flip the domain while request B is sending.
- Use **two template beans configured immutably at startup** or pass a strongly typed **`Destination` object** on each send.

**Never mutate the boolean on a singleton template at runtime to switch between queue and topic.**

### 5.2. For the Consumer: `@JmsListener` and Listener Factory

```java
@Bean
DefaultJmsListenerContainerFactory topicListenerFactory(
        ConnectionFactory connectionFactory,
        DestinationResolver resolver) {

    DefaultJmsListenerContainerFactory factory =
            new DefaultJmsListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setDestinationResolver(resolver);
    factory.setPubSubDomain(true);
    factory.setSessionTransacted(true);
    return factory;
}
```

Here `setPubSubDomain(true)` **does not modify the producer**. It configures **listener containers created by that factory** to resolve string `destination` names as Topics. Another `JmsTemplate` still uses Queues if its flag is `false`.

Applying it on the annotation:

```java
@JmsListener(
    destination = "demo.orders.events",
    containerFactory = "topicListenerFactory"
)
public void onOrderEvent(String event) {
    // Receives from Topic, if subscribed and broker routing matches.
}
```

If you omit `containerFactory` and the app only has the default `jmsListenerContainerFactory` with `pubSubDomain=false`, the annotation **does not automatically choose Topic**. It becomes a Queue listener for `demo.orders.events`. `@JmsListener` has no dedicated `pubSubDomain` attribute.

### 5.3. Complete Producer/Consumer Combination Table

Assuming the same text name `"sales.events"`, dynamic resolver, and permissive broker topology:

| Producer template | Listener factory | Target types | Expected outcome |
|---|---|---|---|
| `pubSubDomain=false` | `false` | Queue → Queue | **Competing consumers**; suited for commands/jobs |
| `true` | `true` | Topic → Topic | **Publish/subscribe**; active subscribers receive events |
| `false` | `true` | Queue → Topic | **Mismatch**; topic listener does not read the queue |
| `true` | `false` | Topic → Queue | **Mismatch**; queue consumer is not a topic subscription |
| Producer passes `Topic` object | Listener `true` | Topic → Topic | Matches even if template defaults to `false` |
| Producer passes `Queue` object | Listener `false` | Queue → Queue | Matches even if template defaults to `true` |

**"Mismatch" means incompatible destination types**, not that every broker fails silently with an empty queue: brokers that block auto-create or lack matching routing can throw an exception at startup or send time.

## 6. JndiDestinationResolver: When the Name Is a JNDI Location

### 6.1. Why Use JNDI?

In Jakarta EE / enterprise environments, destinations may be administered in an application server or provider naming service. The application references a **logical name** like `"jms/OrdersQueue"`, and the registry supplies a pre-configured `jakarta.jms.Queue` (or Topic).

Contrast with the dynamic resolver:

```text
DynamicDestinationResolver
  "orders.created" + false
       |
       +── Session.createQueue("orders.created")

JndiDestinationResolver
  "java:comp/env/jms/OrdersQueue"
       |
       +── JNDI lookup(name)
       |
       +── Queue object from naming registry
```

`JndiDestinationResolver` still accepts `pubSubDomain` and **verifies that the looked-up JNDI object matches the requested destination type**. Looking up a Topic when the caller asked for a Queue is a **configuration error** that should be caught rather than coerced.

### 6.2. Concrete Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.support.destination.DestinationResolver;
import org.springframework.jms.support.destination.JndiDestinationResolver;

@Configuration
public class JndiDestinationConfiguration {

    @Bean
    DestinationResolver destinationResolver() {
        JndiDestinationResolver resolver =
                new JndiDestinationResolver();

        resolver.setCache(true);
        resolver.setFallbackToDynamicDestination(false);

        return resolver;
    }
}
```

**This configuration is for environments that actually have JNDI bindings.** Standalone Spring Boot + Artemis native client does not magically create a JNDI name `jms/OrdersQueue` just because this bean exists. You must configure the naming context/registry, credentials, and bindings separately.

Two key options:

- `setCache(true)`: caches looked-up `Destination` objects to reduce lookup overhead; caching is typically enabled by default. If bindings change in the registry/broker, invalidation or restart may be needed.
- `setFallbackToDynamicDestination(false)`: **do not** fall back to creating a destination by name when JNDI lookup fails. This is `JndiDestinationResolver`'s default; keeping it false is a safe fail-fast choice when mappings are strictly governed.
- `setFallbackToDynamicDestination(true)`: if the JNDI name is missing, the resolver falls back to `DynamicDestinationResolver`. Note that the logical JNDI name may then be used directly as an unintended **physical destination name**.

**Caching trap:** `JndiDestinationResolver` caches destinations by **name**, not by `(name, pubSubDomain)` pair; the same string must not be used for a Queue in one place and a Topic in another. Spring documentation requires **unique destination names across queues and topics** when using this caching behavior.

### 6.3. Fallback Must Be Designed, Not Enabled Just to Silence Errors

Suppose the binding `java:comp/env/jms/OrdersTopic` is missing:

| Setting | Possible Outcome |
|---|---|
| `fallbackToDynamicDestination=false` | Lookup fails; application learns the mapping is not provisioned |
| `fallbackToDynamicDestination=true` and caller `pubSubDomain=true` | Creates a Topic with the literal name supplied (if provider allows) |
| `fallbackToDynamicDestination=true` and caller `pubSubDomain=false` | Creates a Queue with the literal name — risk of silently entering the wrong domain |
| Cache holds stale binding | May continue returning the old object until invalidated/refreshed |

For critical commands, **failing fast on missing bindings** is usually better than "creating a different target where the producer succeeds while the consumer never listens."

## 7. A Runnable Spring Boot Example: Queue and Topic Side by Side

We will build an application that:

1. Receives an HTTP request `POST /api/demo/orders`.
2. Sends a **command** to Queue `demo.orders.created`.
3. Publishes an **event** to Topic `demo.orders.events`.
4. Has one queue listener receive the command.
5. Has two independent topic listeners both receive the event if registered **before publishing**.

The lab goal is **observing string name resolution per domain**. Do not use this example to claim the queue+topic sends are atomic: two plain template calls are two independent send operations.

### 7.1. Illustrated Versions and Prerequisites

- Java 17, Maven 3.9+.
- **Spring Boot 3.5.8** and `spring-boot-starter-artemis`. This version is pinned for reproducibility, not necessarily the latest available at deployment time.
- An Artemis broker with **native Core protocol** enabled on `tcp://127.0.0.1:61616`, lab username/password, and send/consume permissions on the target destinations.
- Anycast queue `demo.orders.created` and multicast address `demo.orders.events` provisioned or auto-created by the broker with matching routing/ACLs.
- Two topic listeners in the same Spring Boot app with distinct subscriptions started before sending events. This is a **non-durable subscription demo**, not a lesson on offline retention.

**Why Boot 3.x / Jakarta?** Spring Framework 6.x uses `jakarta.jms.*`. Popular ActiveMQ Classic 5.x clients use `javax.jms.*` and cannot be dropped into Boot 3.x; when using Classic, choose a **version-compatible Jakarta Classic client** or the Spring Boot 2.x / Spring JMS 5.x stack and test it. Do not confuse the **class name** `ActiveMQConnectionFactory` between Classic and Artemis.

### 7.2. Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.8</version>
        <relativePath/>
    </parent>

    <groupId>demo.messaging</groupId>
    <artifactId>spring-jms-destination-domain-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-artemis</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

The Spring Boot parent manages versions for Spring JMS, the Artemis client, web, and test. **Never** manually mix newer `spring-jms` versions with old `javax.jms` jars that conflict on the classpath.

### 7.3. `application.yml`

Create `src/main/resources/application.yml` in the standalone lab project:

```yaml
spring:
  artemis:
    mode: native
    host: ${ARTEMIS_HOST:127.0.0.1}
    port: ${ARTEMIS_PORT:61616}
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}

server:
  port: 8080

logging:
  level:
    org.springframework.jms: INFO
```

Supply the password via environment variables or a secret manager; never store real credentials in the project. When connecting over TLS or to an Artemis cluster, configure the proper connection factory and transport URI instead of copying plaintext lab config.

**Key takeaway:** `spring.artemis.mode=native` creates the provider connection to a running broker; `DestinationResolver` is a **separate** layer handling queue/topic names above `ConnectionFactory`.

### 7.4. Artemis Broker: Creating the Right Addresses and Queues

If the broker does not auto-create or you want explicit topology, add these two fragments **inside the existing `<addresses>`** of `etc/broker.xml`:

```xml
<address name="demo.orders.created">
    <anycast>
        <queue name="demo.orders.created"/>
    </anycast>
</address>

<address name="demo.orders.events">
    <multicast/>
</address>
```

Explanation:

- `demo.orders.created`: an **address with an anycast queue** of the same name, for competing command consumers.
- `demo.orders.events`: a **multicast address** for a JMS Topic; the broker creates subscription queues according to client/subscription lifecycle and policy.
- Do not place topic events on an anycast queue just because the Java destination string matches.
- If the broker already defines an address/queue with that name, **merge validly into the existing configuration** rather than duplicating declarations. If security forbids creating temporary/non-durable subscription queues, Topic listeners may need corresponding permissions/config.

In ActiveMQ Classic, the broker creates/handles JMS Queues and Topics under its own model without Artemis `<anycast>/<multicast>` XML. **Broker routing and Spring `pubSubDomain` must align.**

### 7.5. Entry Point `DomainDemoApplication.java`

```java
package demo.messaging;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.jms.annotation.EnableJms;

@SpringBootApplication
@EnableJms
public class DomainDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(DomainDemoApplication.class, args);
    }
}
```

`@EnableJms` activates annotation-driven JMS listener registration; each `@JmsListener` is managed by a listener container built from its `JmsListenerContainerFactory`.

### 7.6. Most Important: `MessagingConfig.java`

```java
package demo.messaging;

import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.jms.support.destination.DestinationResolver;
import org.springframework.jms.support.destination.DynamicDestinationResolver;

@Configuration
public class MessagingConfig {

    @Bean
    public DestinationResolver destinationResolver() {
        return new DynamicDestinationResolver();
    }

    @Bean("queueJmsTemplate")
    public JmsTemplate queueJmsTemplate(
            ConnectionFactory connectionFactory,
            DestinationResolver destinationResolver) {

        JmsTemplate template = new JmsTemplate(connectionFactory);
        template.setDestinationResolver(destinationResolver);
        template.setPubSubDomain(false);
        return template;
    }

    @Bean("topicJmsTemplate")
    public JmsTemplate topicJmsTemplate(
            ConnectionFactory connectionFactory,
            DestinationResolver destinationResolver) {

        JmsTemplate template = new JmsTemplate(connectionFactory);
        template.setDestinationResolver(destinationResolver);
        template.setPubSubDomain(true);
        return template;
    }

    @Bean("queueListenerFactory")
    public DefaultJmsListenerContainerFactory queueListenerFactory(
            ConnectionFactory connectionFactory,
            DestinationResolver destinationResolver) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setDestinationResolver(destinationResolver);
        factory.setPubSubDomain(false);
        factory.setSessionTransacted(true);
        factory.setConcurrency("1");
        return factory;
    }

    @Bean("topicListenerFactory")
    public DefaultJmsListenerContainerFactory topicListenerFactory(
            ConnectionFactory connectionFactory,
            DestinationResolver destinationResolver) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setDestinationResolver(destinationResolver);
        factory.setPubSubDomain(true);
        factory.setSessionTransacted(true);
        factory.setConcurrency("1");
        return factory;
    }
}
```

**Breakdown of each configuration bean:**

| Bean | `pubSubDomain` | Behavior |
|---|---|---|
| `queueJmsTemplate` | `false` | `convertAndSend("demo.orders.created", ...)` → Queue |
| `topicJmsTemplate` | `true` | `convertAndSend("demo.orders.events", ...)` → Topic |
| `queueListenerFactory` | `false` | `@JmsListener` using this factory → Queue |
| `topicListenerFactory` | `true` | `@JmsListener` using this factory → Topic |
| `destinationResolver` | No fixed domain | Takes the boolean from **each caller** and creates Queue/Topic |

**There are four places to set the flag, not one global switch.** Updating `topicJmsTemplate` does not automatically switch `@JmsListener` to Topic.

- Both `JmsTemplate` beans can share **the same ConnectionFactory** and **the same resolver** while having distinct domain settings.
- Both listener factories also share the ConnectionFactory yet construct separate listener containers.
- `setSessionTransacted(true)` on **listener containers** enables local JMS transactions for receive/ack; it **does not make the two `convertAndSend` calls in the HTTP controller an atomic transaction**.
- `setConcurrency("1")` simplifies the lab: one consumer per listener endpoint makes logs easy to count. Increasing concurrency on non-durable topics can alter subscription count and behavior; do not raise concurrency to expect multiple copies per application by default.

### 7.7. Producer: `OrderController.java`

```java
package demo.messaging;

import java.util.Map;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final JmsTemplate queueJmsTemplate;
    private final JmsTemplate topicJmsTemplate;

    public OrderController(
            @Qualifier("queueJmsTemplate")
            JmsTemplate queueJmsTemplate,
            @Qualifier("topicJmsTemplate")
            JmsTemplate topicJmsTemplate) {

        this.queueJmsTemplate = queueJmsTemplate;
        this.topicJmsTemplate = topicJmsTemplate;
    }

    @PostMapping(
        value = "/api/demo/orders",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public Map<String, String> publish(
            @RequestParam(required = false) String id) {

        String orderId =
                id == null || id.isBlank()
                        ? UUID.randomUUID().toString()
                        : id;

        String payload = "orderId=" + orderId;

        // QUEUE: single command, competing consumers.
        queueJmsTemplate.convertAndSend(
                "demo.orders.created", payload);

        // TOPIC: event delivered to each online subscription.
        topicJmsTemplate.convertAndSend(
                "demo.orders.events", payload);

        return Map.of("orderId", orderId, "status", "sent");
    }
}
```

Here `Map.of(..., "status", "sent")` only indicates the send calls returned without exception under the template/provider configuration. It **does not** prove both sends committed atomically, that every subscriber processed them, or that a DB was updated. If command+event emission must be atomic with a business transaction, use an appropriate transaction/outbox pattern covered elsewhere.

### 7.8. Consumer: `OrderListeners.java`

```java
package demo.messaging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListeners {

    private static final Logger log =
            LoggerFactory.getLogger(OrderListeners.class);

    @JmsListener(
        destination = "demo.orders.created",
        containerFactory = "queueListenerFactory"
    )
    public void queueWorker(String payload) {
        log.info("QUEUE worker received {}", payload);
    }

    @JmsListener(
        destination = "demo.orders.events",
        containerFactory = "topicListenerFactory"
    )
    public void topicAudit(String payload) {
        log.info("TOPIC audit received {}", payload);
    }

    @JmsListener(
        destination = "demo.orders.events",
        containerFactory = "topicListenerFactory"
    )
    public void topicNotification(String payload) {
        log.info("TOPIC notification received {}", payload);
    }
}
```

There are **three listener endpoints**:

- `queueWorker` reads from the Queue; multiple instances of the queue listener on the same queue **compete**, rather than each receiving a copy.
- `topicAudit` and `topicNotification` are **two distinct subscriptions** on the Topic. When both are ready, each published event normally appears once in each handler.
- Because these are **non-durable topic subscriptions**, if an event is published **before a listener subscribes**, a late-joining listener may miss earlier events.
- If a method throws an exception while the container has `sessionTransacted=true`, the local JMS transaction may roll back and redeliver per broker/client policy; **business handlers require idempotency**. This lesson does not use this feature as a substitute for dedicated acknowledgment/DLQ coverage.

You do not need two separate consumer classes: two independently annotated methods are enough to demonstrate the queue/topic difference.

## 8. Running the Lab, Observing, and Controlled Fault Testing

### 8.1. Starting the Broker and Application

An Artemis broker must be running at `127.0.0.1:61616` with matching credentials.

Example in Bash:

```bash
export ARTEMIS_HOST=127.0.0.1
export ARTEMIS_PORT=61616
export ARTEMIS_USER=labuser
export ARTEMIS_PASSWORD='lab-only-password'

mvn spring-boot:run
```

PowerShell:

```powershell
$env:ARTEMIS_HOST = '127.0.0.1'
$env:ARTEMIS_PORT = '61616'
$env:ARTEMIS_USER = 'labuser'
$env:ARTEMIS_PASSWORD = 'lab-only-password'

mvn spring-boot:run
```

Wait until the application has started and **all three JMS listener endpoints are registered/connected**, then send an HTTP request from a second terminal:

```bash
curl -X POST 'http://127.0.0.1:8080/api/demo/orders?id=O-1001'
```

Expected output when all listeners are online:

```text
QUEUE worker received orderId=O-1001
TOPIC audit received orderId=O-1001
TOPIC notification received orderId=O-1001
```

**Do not expect a fixed order across the three log lines**: the listeners run on separate JMS sessions/threads. Seeing all three logged proves queue+topic resolution and routing are working; counts can differ if subscriptions are not active yet, the broker denies access, or the network fails.

### 8.2. Initial Verification Table

| Check | Expected Observation | Meaning |
|---|---|---|
| App startup | Two listener factory beans and three endpoints created | Valid Spring annotations and dependencies |
| HTTP request | Producer sends to both destinations without exception | Both templates are working |
| Queue worker | **One** log per command (with one worker) | Queue semantics |
| Topic audit | One log if subscription is online | Topic multicast/subscription |
| Topic notification | One independent log if subscription is online | Not competing with audit |
| Broker management | `demo.orders.created` has an anycast queue; `demo.orders.events` is a multicast address/subscription | Broker routing matches Spring |
| Trace/debug | `DestinationResolver` receives `false`/`true` at the respective call sites | No client-side type confusion |

### 8.3. Negative Test 1 — Queue Producer, Topic Listener

On a **copy of the lab config**, intentionally change:

```java
// WRONG configuration for the test:
topicJmsTemplate.setPubSubDomain(false);
```

Even though `"demo.orders.events"` has not changed, this producer template now resolves it to a `Queue` instead of a Topic.

Depending on the Artemis broker topology:

- It may throw an exception because only a multicast address exists, with no matching anycast queue.
- Or the broker may auto-create an anycast queue and deliver the message there; the two topic subscribers **never receive** the event.
- Do not conclude sending succeeded or failed solely from HTTP 200 without checking broker queue/address metrics.

**Proper fix:** set `topicJmsTemplate.setPubSubDomain(true)` back before the Spring bean is used; never toggle the boolean on a singleton while the application is running.

### 8.4. Negative Test 2 — Listener Using Wrong Factory

Keep the topic producer correct, but change the annotation on `topicAudit`:

```java
@JmsListener(
    destination = "demo.orders.events",
    containerFactory = "queueListenerFactory" // WRONG: Queue
)
public void topicAudit(String payload) { ... }
```

- `topicNotification` still uses `topicListenerFactory`, so it may keep receiving events.
- `topicAudit` now creates a Queue consumer. It may fail to attach, or listen on an anycast queue distinct from the Topic subscription.
- Debugging must begin with the **listener container factory name**, not `JmsTemplate`, since the producer is already right.

**Proper fix:** specify `containerFactory="topicListenerFactory"` on every Topic listener.

### 8.5. Negative Test 3 — Topic Subscriber Starts After Publish

Stop the application, publish an event from another producer while the app is offline, and restart the application.

With **non-durable Topic listeners**, events published before the subscription exists **are not guaranteed to be retained in a backlog** for that listener. Do not misdiagnose missing events after a restart as a `pubSubDomain` error.

If offline subscribers must still receive missed messages, that requires a **durable subscription** design with client ID, subscription name, queue durability, and dedicated broker policies—not merely setting `pubSubDomain=true`.

## 9. Producer and Listener Resolvers Do Not Automatically Share Domain Settings

A common question: "I declared `@Bean DestinationResolver`, so why does the listener still listen on the wrong type?"

Because a resolver typically only implements:

```java
resolveDestinationName(session, destinationName, pubSubDomain)
```

**It does not deduce the boolean from its bean name.** The flag is passed by the **caller**:

```text
           Shared DynamicDestinationResolver
                     /           \
      JmsTemplate                       ListenerFactory
    pubSubDomain=true                 pubSubDomain=false
       │                                    │
       v                                    v
  createTopic("X")                    createQueue("X")
       │                                    │
      TOPIC                                 QUEUE
```

Check at least **three configuration layers**:

1. Which `JmsTemplate` or service is sending, and its `pubSubDomain` field.
2. Which bean `@JmsListener.containerFactory` points to, and that bean's `pubSubDomain`.
3. Whether `DestinationResolver` is Dynamic, JNDI, or custom, and any fallback/cache/alias mapping it has.

A Spring bean named `topicDestinationResolver` **does not make** `JmsTemplate` use a Topic if the resolver class is still Dynamic and called with `false`.

### 9.1. Should You Set a Global `spring.jms.pub-sub-domain=true`?

Some framework versions/configs allow setting a domain on the auto-configured template, but **do not rely on a single global property** when the same application needs **both queues and topics**. This lesson deliberately defines **two `JmsTemplate` beans + two container factories** so every bean name clearly conveys its domain and avoids surprising side effects on other listeners.

If Spring Boot auto-configuration already created default `JmsTemplate`/`jmsListenerContainerFactory` beans, check whether bean conditions replace or override them. The lab creates explicitly named beans and requires **every `@JmsListener` to specify `containerFactory`**, avoiding reliance on default beans.

**Do not name a bean `topicJmsTemplate` and expect annotations to discover it automatically**; `@JmsListener` does not use `JmsTemplate`.

## 10. Custom DestinationResolver: Mapping Logical Names and Blocking Domain Mismatches

In multi-module systems, scattering hardcoded physical destination strings invites typos, naming drift, or accidentally subscribing to the wrong queue/topic. A custom `DestinationResolver` can map **logical aliases** to physical destinations and **enforce domain checks**.

For example:

- `"orders.command"` → Queue `"demo.orders.created"`.
- `"orders.event"` → Topic `"demo.orders.events"`.

### 10.1. Java Implementation for Spring 6 / Jakarta JMS

```java
package demo.messaging;

import jakarta.jms.Destination;
import jakarta.jms.JMSException;
import jakarta.jms.Session;

import java.util.Map;

import org.springframework.jms.support.destination.DestinationResolver;

public final class StrictAliasDestinationResolver
        implements DestinationResolver {

    private record Route(String physicalName, boolean topic) {}

    private final Map<String, Route> routes = Map.of(
        "orders.command",
        new Route("demo.orders.created", false),

        "orders.event",
        new Route("demo.orders.events", true)
    );

    @Override
    public Destination resolveDestinationName(
            Session session, String destinationName,
            boolean pubSubDomain) throws JMSException {

        Route route = routes.get(destinationName);
        if (route == null) {
            throw new IllegalArgumentException(
                    "Unregistered destination alias: "
                    + destinationName);
        }
        if (route.topic() != pubSubDomain) {
            throw new IllegalArgumentException(
                    "Wrong JMS domain for " + destinationName
                    + ": expected "
                    + (route.topic() ? "Topic" : "Queue"));
        }

        return route.topic()
                ? session.createTopic(route.physicalName())
                : session.createQueue(route.physicalName());
    }
}
```

**This replaces `DynamicDestinationResolver`**, rather than adding a second `DestinationResolver` bean alongside it without `@Primary` or `@Qualifier`. To try it:

```java
@Bean
DestinationResolver destinationResolver() {
    return new StrictAliasDestinationResolver();
}
```

And update the names in the producer/listener:

```java
queueJmsTemplate.convertAndSend("orders.command", "orderId=O-1001");

topicJmsTemplate.convertAndSend("orders.event", "orderId=O-1001");
```

```java
@JmsListener(
    destination = "orders.event",
    containerFactory = "topicListenerFactory"
)
public void onOrderEvent(String event) {
    // ...
}
```

Crucial point: the resolver **must still be wired into both `JmsTemplate` and the listener factory**. Some apps customize `JmsTemplate` by hand but forget to set the resolver on the listener container, causing the producer to use the alias while the consumer listens on a **physical queue literally named after the alias**.

### 10.2. Limitations of a Custom Resolver

This resolver enforces a **naming policy** and fails fast on domain mismatches, but it does **not**:

- Create formal queues/permissions inside the broker.
- Protect against ACL or topology changes on the broker.
- Migrate subscription history or retained messages when renaming a Topic.
- Provide distributed transactions or exactly-once delivery.
- Act as multi-tenant authorization: an alias map in code does not replace broker roles and tenant authentication.
- Guarantee an Artemis address has only one routing type if the broker allows both anycast and multicast.

If alias mappings can change at runtime, you need versioning/observability, listener container lifecycle/restart handling, and a plan for existing messages. **Never silently change a physical destination alias while draining a live backlog.**

## 11. Testing DestinationResolver Independently of a Broker

The most testable aspect of `DestinationResolver` can be verified **without a running broker**: confirming whether `Session.createQueue` or `createTopic` is called based on the boolean.

JUnit 5 + Mockito example using `spring-boot-starter-test` from `pom.xml`:

```java
package demo.messaging;

import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.Topic;

import org.junit.jupiter.api.Test;
import org.springframework.jms.support.destination.DynamicDestinationResolver;

import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class DynamicDestinationResolverTest {

    @Test
    void resolvesQueueWhenPubSubDomainFalse() throws Exception {
        Session session = mock(Session.class);
        Queue queue = mock(Queue.class);

        when(session.createQueue("demo.orders.created"))
            .thenReturn(queue);

        DynamicDestinationResolver resolver =
                new DynamicDestinationResolver();

        assertSame(queue, resolver.resolveDestinationName(
                session, "demo.orders.created", false));

        verify(session).createQueue("demo.orders.created");
    }

    @Test
    void resolvesTopicWhenPubSubDomainTrue() throws Exception {
        Session session = mock(Session.class);
        Topic topic = mock(Topic.class);

        when(session.createTopic("demo.orders.events"))
            .thenReturn(topic);

        DynamicDestinationResolver resolver =
                new DynamicDestinationResolver();

        assertSame(topic, resolver.resolveDestinationName(
                session, "demo.orders.events", true));

        verify(session).createTopic("demo.orders.events");
    }
}
```

Run inside the **lab project**, not in the module documentation tree:

```bash
mvn test
```

This test **only proves Spring-side resolution logic**. It does **not** verify that the Artemis broker has anycast/multicast configured, subscriptions created, or ACLs allowing destination access. Therefore you need **two testing layers**: Mockito unit tests + integration tests against a real broker.

### 11.1. Testing Custom Resolver Domain Mismatch Detection

```java
@Test
void rejectsTopicAliasWhenCallerRequestsQueue() throws Exception {
    StrictAliasDestinationResolver resolver =
            new StrictAliasDestinationResolver();
    Session session = mock(Session.class);

    org.junit.jupiter.api.Assertions.assertThrows(
        IllegalArgumentException.class,
        () -> resolver.resolveDestinationName(
                session, "orders.event", false));
}
```

This is a code fragment placed in a test class with static imports/JUnit setup like `DynamicDestinationResolverTest` above. It verifies **fail-fast logic** but does not verify network or broker connectivity.

## 12. JNDI vs. Custom Resolver: When to Use Which?

| Scenario | Recommended Resolver | Rationale |
|---|---|---|
| Single broker, fixed physical names, auto-create or explicit provisioning | **DynamicDestinationResolver** | Simple, direct, minimal config |
| Application server publishes destinations in JNDI | **JndiDestinationResolver** | Decouples logical JNDI path from provider destination objects |
| Must fail if JNDI binding does not exist | JNDI with `fallback=false` | Prevents creating unintended addresses |
| Want alias mapping and strict Queue/Topic mismatch checks | **Custom resolver** | Enforces naming and destination type contract in Spring |
| Multi-tenant with real access control | Custom alias **+ broker ACL + auth** | Resolver does not replace security |
| Renaming queues/topics or migrating brokers | Custom or JNDI with migration plan | Centralizes mapping, though backlog/subscriptions still need handling |

**Never choose a resolver just to suppress a temporary exception.** If an app reports "not a Topic" and you enable `fallbackToDynamicDestination=true`, you may simply mask a domain misconfiguration instead of fixing the queue/topic mismatch.

## 13. Specific Notes for ActiveMQ Classic and Artemis

### 13.1. ActiveMQ Classic

In Classic:

- `Session.createQueue("demo.orders.created")` returns a `Queue`; `Session.createTopic("demo.orders.events")` returns a `Topic`.
- Whether Classic producers/consumers use OpenWire or another transport depends on the client.
- Spring JMS (from 6.x) uses **`jakarta.jms`**. Classic 5.x commonly uses **`javax.jms`**, so choose a compatible client/Spring stack; changing the broker URL alone does not resolve class incompatibilities.
- With Classic Virtual Topics (producer sends to `VirtualTopic.X`, consumer reads `Consumer.A.VirtualTopic.X`), consumer groups read a **queue**, so `pubSubDomain=false` even though the source was published to a Topic.
- `pubSubDomain` does not enable the Virtual Topic interceptor or create consumer group queues.

### 13.2. ActiveMQ Artemis

In Artemis:

- JMS Queues typically bind to an **anycast** address+queue.
- JMS Topics typically bind to a **multicast** address and subscription queue(s).
- An address can support multiple routing types; Spring `pubSubDomain` picks the client-side domain, while **broker config still decides which bindings can actually receive**.
- For queue listeners `@JmsListener(..., containerFactory="queueListenerFactory")`, verify the anycast queue exists and consume permission is granted.
- For topic listeners `@JmsListener(..., containerFactory="topicListenerFactory")`, verify multicast, subscription creation, and ACLs; if consumers are offline and non-durable, do not expect replay.
- Do not conflate `DestinationResolver` with Artemis **address routing plugins**: one runs on the Spring client before send/receive, the other runs inside the broker after receiving a message.

### 13.3. When Queue and Topic Share the Same String Name on Artemis

Suppose address `orders` defines both:

```xml
<address name="orders">
    <anycast>
        <queue name="orders"/>
    </anycast>
    <multicast/>
</address>
```

Both Queue and Topic clients can use the string `"orders"`, yet routing and consumers are distinct. This can be useful when intentional, but **easily confuses operators** when dashboards only highlight the address name.

Recommended documentation convention in domain contracts:

```text
queue:orders.commands  -> anycast, competing workers
topic:orders.events    -> multicast, independent subscribers
```

Do not treat `queue:`/`topic:` as standard JMS URL syntax; it is merely **documentation notation** to emphasize type. In code, still use `pubSubDomain` or explicit `Queue`/`Topic` objects.

## 14. Production Issues That Still Happen Even When the Domain Is Right

### 14.1. Subscription Lifetime — Even a Valid Topic Can Miss Events

A **non-durable** `Topic` normally delivers only messages published while the subscription exists. When a listener stops, events published while offline are not retained for that listener.

If you need offline backlog retention, consider a **durable topic subscription**:

```java
DefaultJmsListenerContainerFactory durableTopicFactory =
        new DefaultJmsListenerContainerFactory();

durableTopicFactory.setConnectionFactory(connectionFactory);
durableTopicFactory.setDestinationResolver(destinationResolver);
durableTopicFactory.setPubSubDomain(true);
durableTopicFactory.setSubscriptionDurable(true);
durableTopicFactory.setClientId("billing-service-instance-A");
durableTopicFactory.setConcurrency("1");
```

And on the listener:

```java
@JmsListener(
    destination = "demo.orders.events",
    subscription = "billing-events",
    containerFactory = "durableTopicFactory"
)
public void onEvent(String payload) {
    // ...
}
```

This is an **illustrative fragment**; register the `durableTopicFactory` bean with the exact name before using it. For unshared durable subscriptions, never run two concurrent consumers with the same client ID/subscription identity against provider rules. For **shared durable** consumers, the provider must support it and the Spring factory must configure shared subscriptions according to its version.

**`pubSubDomain=true` only selects Topic; it does not enable durability.** Using the wrong identity on a durable subscription creates a separate subscription without the existing backlog.

### 14.2. Changing a Destination String Does Not Migrate Backlog

When changing from `orders.v1` to `orders.v2`:

- Producers using the updated resolver send to the new destination.
- Consumers still listening on the old destination—or vice versa—cause missed deliveries at the application level.
- Old queue backlogs **do not automatically move** via `DestinationResolver`.
- Existing durable topic subscriptions do not automatically rename/re-ID themselves.
- You need a cutover plan: controlled dual-read/dual-write, broker bridge/migration, or idempotent backlog draining.

A custom resolver reduces how many places hold the name, but **does not replace migrating state and messages inside the broker**.

### 14.3. Template Domain Does Not Dictate Request/Reply Destinations

In request/reply flows:

- `JMSReplyTo` can be a Queue or Topic, usually a reply queue or temporary queue.
- Listener container factories also have `replyPubSubDomain` for the reply path when Spring needs to resolve a reply name.
- Do not assume `pubSubDomain=true` for a Topic request means the reply must also be a Topic. Reply semantics depend on the contract and separate configuration.
- When using `@SendTo`, verify the reply destination, type, and reply converter/ACL; never assume the producer's destination name is the reply target.

### 14.4. Caching and Lifecycle

- `JndiDestinationResolver` caches objects by destination name; if the registry updates a binding without clearing the cache, listeners can keep using the old target.
- `@JmsListener` typically resolves destinations when the listener container initializes/recovers consumers; mutating a custom resolver mapping in memory **does not force running containers to switch subscriptions**.
- Mutating `JmsTemplate.setPubSubDomain` on a singleton after startup creates thread-safety/race hazards.
- During migrations, update configuration and **restart/recreate listener containers** in a controlled manner so bindings re-resolve, while accounting for backlogs and durable subscriptions.

### 14.5. Authorization and Provisioning

A resolver returning a valid `Topic` object does not prove the broker permits the app to:

- Send to that address/topic.
- Consume and create non-durable/durable subscription queues.
- Auto-create physical queues/addresses.
- Manage or delete destinations.
- Read from DLQ/expiry queues.

If Spring logs `DestinationResolutionException`, check for a wrong JNDI alias/type. If it logs `JMSSecurityException`, the broker denied authorization; if the listener connects yet receives nothing, inspect domain/routing/selector/subscription. **Diagnose layer by layer.**

## 15. Quick Troubleshooting Table

| Symptom | First Place to Check | Remediation |
|---|---|---|
| `JmsTemplate` sends successfully, `@JmsListener` receives nothing | Do producer and listener use the same **domain**? | Compare `topicJmsTemplate` vs `containerFactory`, Queue/Topic types |
| Topic producer, Queue listener on same string | Listener factory `pubSubDomain` is false | Use topic factory or typed Topic |
| Queue producer, Topic listener | Template `pubSubDomain` is false | Use queue listener or topic producer per contract |
| `DestinationResolutionException` | JNDI resolver cannot find name/type | Check registry/bindings and fallback policy |
| "Not a Queue" / "Not a Topic" | JNDI object type mismatches caller expectation | Fix JNDI binding or domain; do not bypass validation |
| Multiple topic listeners, only one receives | Are there truly two subscriptions? Listener start order? | Check factory, broker multicast subscriptions, non-durable lifecycle |
| Events sent while consumer offline never arrive | Non-durable Topic semantics | Design durable subscription if backlog retention is needed |
| Queue created under a strange address | JNDI fallback or dynamic resolver using literal alias | Disable fallback; use custom strict alias resolver |
| App fails startup with multiple `DestinationResolver` beans | Two candidates of the same type | Mark `@Primary`/`@Qualifier` or keep only one |
| Topic sent on Artemis, worker queue empty | Mismatched multicast/anycast address routing | Provision matching physical topology |
| Spring Boot 3 errors mentioning `javax.jms` | Namespace mismatch | Use `jakarta.jms` client compatible with Spring 6 |
| `@JmsListener` cannot find factory name | Bean name differs from `containerFactory` | Check `@Bean` name and annotation attribute |
| Topic listener receives while online, misses across restarts | Non-durable subscription | Use durable + stable client ID/subscription name |
| Renamed alias, still listening on old queue | Listener container/cache has not re-resolved | Restart/recreate container, clear cache, execute migration plan |
| Duplicate DB processing despite correct resolution | Redelivery / consumer crash before commit | Idempotency; domain config does not guarantee exactly-once |

### 15.1. Step-by-Step Debugging for a Specific `eventId`

1. Record the actual injected **producer bean**, `JmsTemplate.pubSubDomain`, string name, or typed Destination.
2. Record the resolver class, JNDI/config alias, and whether fallback is enabled.
3. Record the **listener container factory name** and the container's `pubSubDomain`.
4. Verify on the broker: Classic Queue/Topic or Artemis anycast/multicast, subscription identity, and ACLs.
5. Check broker enqueue/dispatch/consumer counts and error logs. A non-durable `Topic` with no subscriber before publish has no replay guarantee.
6. Compare event/business IDs, JMS MessageID, timestamps, and acknowledgment/transaction state if needed; never look only at "queue depth=0".

## 16. Practice Exercises and Solutions

### Exercise 1 — Both Sides Use `orders.events` Yet Nothing Arrives

Producer calls `JmsTemplate.convertAndSend("orders.events", body)`; the template has not set `pubSubDomain`. Listener uses a factory with `setPubSubDomain(true)`. Why does nothing arrive?

**Solution:** Template defaults to `false`, creating a **Queue**, while the listener creates a **Topic**; identical text names do not mean the same destination. Fix the producer to use a Topic template or pass a typed Topic.

### Exercise 2 — One Template for Two Message Types

A service must both send `orders.commands` to a queue and publish `orders.events` to a topic. Should it call `setPubSubDomain(true)` before topic sends and `setPubSubDomain(false)` before queue sends on a singleton template across concurrent requests?

**Solution:** No. That mutates shared configuration and introduces race conditions across requests. Use two pre-configured `JmsTemplate` beans or pass typed `Destination` objects.

### Exercise 3 — Did Dynamic Resolution Create a Real Queue?

`resolver.resolveDestinationName(session, "orders.commands", false)` returns a `Queue` without throwing. Is it guaranteed that the broker has the physical queue and the app has consume permission?

**Solution:** No. The provider can return a destination handle before provisioning, and the broker may still reject send/receive. Verify actual topology and ACLs.

### Exercise 4 — JNDI Lookup Fails Yet an Unexpected Destination Appears

A service uses `JndiDestinationResolver.setFallbackToDynamicDestination(true)`; binding `jms/BillingQueue` is missing, yet logs show a queue named `jms/BillingQueue` was created. Why?

**Solution:** The resolver fell back to dynamic resolution using the literal name when JNDI lookup failed. If that is a configuration error, set `fallback=false` to fail fast.

### Exercise 5 — Moving from Queue to Topic for Fan-Out

Two workers A/B read Queue `orders.commands` and currently split messages. Product wants **both audit and notification to receive every event**. Is setting `pubSubDomain=true` on the producer sufficient?

**Solution:** No. Both the producer and the listeners must move to Topic semantics, broker multicast/subscriptions must be provisioned, durability/offline retention must be evaluated, and the message contract updated. Changing only the producer causes a mismatch.

### Exercise 6 — Artemis Anycast/Multicast

Artemis has address `demo.orders.created` with only an anycast queue. The Spring producer sets `pubSubDomain=true` for that name, while the queue listener uses `false`. What can happen?

**Solution:** Spring creates a Topic destination distinct from the listener's Queue. The broker may reject due to missing multicast routing or auto-create a different binding per policy; the queue listener will not receive the message per contract. Align the domain and broker topology.

### Exercise 7 — Two Subscribers, Missing Logs from Listener B

An app has two topic `@JmsListener`s, and the producer publishes before B finishes starting. B misses the event. Is `DestinationResolver` misconfigured?

**Solution:** Not necessarily. Non-durable Topic subscriptions typically receive only events published while active. Retest with both listeners ready; if offline replay is needed, use a durable subscription.

### Exercise 8 — Changing a Production Queue Alias

You update the `orders.command` mapping from `orders.v1` to `orders.v2` in a custom resolver. What happens to the 500 backlogged messages in `orders.v1`?

**Solution:** They do not automatically move to v2. You need an idempotent drain/migration/bridge plan and updated consumers; the resolver only translates names when code accesses a destination.

### Exercise 9 — Earliest Unit Test to Catch Domain Mismatches

Write a brokerless test confirming `DynamicDestinationResolver` calls `createQueue` when `pubSubDomain=false` and `createTopic` when `true`. Does this test prove broker routing is correct?

**Solution:** Mock `Session` with Mockito and verify both calls (as in Section 11). It proves Spring-side resolution, **not** broker address/queue bindings, so integration tests are still required.

## 17. End-of-Lesson Checklist

- [ ] I distinguish a **String name** from a **Queue/Topic object** and broker topology.
- [ ] I know what `DestinationResolver.resolveDestinationName(session, name, pubSubDomain)` does.
- [ ] I know the default dynamic resolver calls `Session.createQueue` when false and `Session.createTopic` when true.
- [ ] I do not mistake "dynamic resolution" for guaranteed broker auto-provisioning.
- [ ] I define **two `JmsTemplate` beans** with fixed domains when an app uses both queues and topics.
- [ ] I define **two listener container factories** and wire `@JmsListener.containerFactory` accurately.
- [ ] I know JNDI resolvers have caching/fallback, type validation, and a naming collision pitfall across Queues and Topics.
- [ ] I understand a typed `Destination` bypasses String name resolution.
- [ ] I know Artemis Queue → anycast, Topic → multicast; Classic Queue/Topic are distinct destination types.
- [ ] I distinguish non-durable from durable Topic subscriptions and do not rely on `pubSubDomain=true` to retain offline backlogs.
- [ ] I verified queue commands are processed once and two topic subscriptions each receive events when both are online.
- [ ] I have unit tests for the resolver and integration tests against a real broker.
- [ ] I do not use a resolver to replace broker ACLs, transactions, or backlog migration.

## 18. Technical Summary

**`DestinationResolver` interprets the destination name. `pubSubDomain` tells Spring which JMS domain to request during dynamic resolution.** Both settings exist independently on the producer (`JmsTemplate`) and consumer (`@JmsListener` container factory).

- **`false` → Queue:** competing consumers and point-to-point.
- **`true` → Topic:** publish/subscribe, where each eligible subscription can receive a copy.
- **`DynamicDestinationResolver`:** obtains a Queue/Topic handle from a name via JMS Session; **does not promise** the broker has provisioned it.
- **`JndiDestinationResolver`:** looks up objects from JNDI, validates type, supports caching and optional fallback; fallback defaults to **off**.
- **Custom resolver:** maps aliases and fails fast on domain mismatches, without replacing provisioning or broker routing.
- **Spring Boot JMS:** **both** the template and listener factory must be configured properly; fixing only one side is not enough.

Before debugging deep into redelivery or transactions, always verify **producer and consumer point to the same type + name + routing topology**. This bug occurs even when network, credentials, and string names are all valid.

## 19. Official References

1. [Spring Framework 6.2 — DestinationResolver API](https://docs.spring.io/spring-framework/docs/6.2.18/javadoc-api/org/springframework/jms/support/destination/DestinationResolver.html) — interface signature and meaning of `pubSubDomain`.
2. [Spring Framework 6.2 — DynamicDestinationResolver](https://docs.spring.io/spring-framework/docs/6.2.18/javadoc-api/org/springframework/jms/support/destination/DynamicDestinationResolver.html) — `createQueue` / `createTopic`.
3. [Spring Framework 6.2 — JndiDestinationResolver](https://docs.spring.io/spring-framework/docs/6.2.18/javadoc-api/org/springframework/jms/support/destination/JndiDestinationResolver.html) — JNDI lookup, caching, default-off fallback, and destination type validation.
4. [Spring Framework 6.2 — JmsTemplate](https://docs.spring.io/spring-framework/docs/6.2.18/javadoc-api/org/springframework/jms/core/JmsTemplate.html) — default Queue domain, dynamic resolver, send/receive overloads.
5. [Spring Framework 6.2 — DefaultJmsListenerContainerFactory](https://docs.spring.io/spring-framework/docs/6.2.18/javadoc-api/org/springframework/jms/config/DefaultJmsListenerContainerFactory.html) — listener settings, destination resolver, and `pubSubDomain`.
6. [Spring Framework 6.2 — JmsListener](https://docs.spring.io/spring-framework/docs/6.2.18/javadoc-api/org/springframework/jms/annotation/JmsListener.html) — `destination`, `containerFactory`, and `subscription`.
7. [Spring Framework Reference — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-framework/reference/integration/jms/annotated.html) — `@EnableJms` and container factory configuration.
8. [Spring Boot Reference — JMS](https://docs.spring.io/spring-boot/reference/messaging/jms.html) — Artemis auto-configuration, `JmsTemplate`, `DestinationResolver` beans, and `@JmsListener`.
9. [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html) — anycast/multicast, addresses, and queue bindings.
10. [Spring Boot 3.5.8 — release announcement](https://spring.io/blog/2025/11/20/spring-boot-3-5-8-available-now/) — Boot version illustrated.
