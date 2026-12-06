# Auto-Configured ConnectionFactory and When Custom Beans Are Needed

> **Chapter:** Spring Boot  
> **Scope:** Spring Boot 3.x, Spring JMS, `jakarta.jms.ConnectionFactory`, Apache ActiveMQ Classic, and ActiveMQ Artemis. The goal is to understand **how Spring Boot creates and selects a ConnectionFactory**, when property configuration alone suffices, and when you must declare a custom bean.  
> **Convention:** Examples use Spring Boot 3.x/Jakarta Messaging. Pick exact dependency versions from your application's BOM; do not mix legacy `javax.jms` clients into these examples.

## 1. Why understand the auto-configuration mechanism?

A Spring Boot service sends and receives commands over JMS:

```java
@Service
public class OrderPublisher {
    private final JmsTemplate jmsTemplate;

    public OrderPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public void publish(String json) {
        jmsTemplate.convertAndSend("orders.commands", json);
    }
}
```

`JmsTemplate` needs a `ConnectionFactory` to open connections and sessions to the broker. With the appropriate starter present, **Spring Boot normally creates this bean** from the classpath and `spring.activemq.*` or `spring.artemis.*` properties. You do not need to write `@Bean ConnectionFactory` merely to supply a URL, username, and password.

Problems arise when a project adds a `@Bean ConnectionFactory` "just to be explicit": even if connections appear to work, Spring Boot may **back off from creating the default ConnectionFactory**, leaving your configured properties unable to control the active factory. If two factories are created unintentionally, `JmsTemplate` and `@JmsListener` may even end up talking to **different brokers**.

This article answers three questions:

1. **Who creates the ConnectionFactory?** Boot auto-configuration or an application-declared bean?
2. **Which bean do properties actually affect?** Broker URL, caching, pooling, and listener settings sit at different layers.
3. **At which layer should you customize?** Only tweak the listener container, wrap the native factory, or build two independent factories?

## 2. Bean flow without customization

```mermaid
flowchart TB
    D["Classpath: Spring JMS + broker client"] --> AC["Boot auto-configuration<br/>Classic or Artemis"]
    Y["application.yml<br/>spring.activemq.* / spring.artemis.*"] --> AC
    AC --> CF["jakarta.jms.ConnectionFactory<br/>(native / wrapper per config)"]
    CF --> T["JmsTemplate"]
    CF --> LC["JMS listener container factory"]
    T --> SEND["Producer @Service"]
    LC --> LISTEN["@JmsListener"]
```

Within Spring Boot 3.x, distinguish:

- **Native/provider ConnectionFactory:** supplied by the Classic or Artemis library, understanding the transport URL and broker-specific settings.
- **Spring caching/pooling wrapper:** wraps the native factory to manage resource reuse. The injected bean may be this wrapper rather than the native class.
- **`JmsTemplate`:** client helper obtaining `Connection`/`Session` from the factory when sending; it does not determine the broker URL once injected with a factory.
- **Listener container factory:** creates and configures worker containers for `@JmsListener`: concurrency, transactions, destination type, error handling.
- **`DefaultJmsListenerContainerFactoryConfigurer`:** Spring Boot helper that transfers Boot's defaults into a custom listener container factory.

These beans depend on one another, which **does not mean** Spring Boot always creates all of them on every classpath. Conditional mechanisms (`@ConditionalOnClass`, `@ConditionalOnMissingBean`, and candidate bean counts) determine which components actually appear.

### 2.1. When does Spring Boot create default beans?

By design, Classic/Artemis auto-configuration activates only when:

1. Compatible Spring JMS and provider client libraries are on the classpath.
2. The corresponding Spring Boot auto-configuration module is active and not excluded.
3. Factory creation conditions are not bypassed by **an application-defined bean**.
4. Configuration/broker-mode conditions are satisfied.

Boot uses **back-off**: once the application provides a matching `jakarta.jms.ConnectionFactory` bean, the provider ConnectionFactory auto-configuration typically **skips creating a default one**.

Read the boundaries of this conclusion accurately:

- Boot **backing off from ConnectionFactory creation** does **not disable all Spring JMS auto-configuration**.
- When a single ConnectionFactory candidate exists and no custom `JmsTemplate` is declared, Boot can still create `JmsTemplate` backed by that factory.
- If multiple ConnectionFactories exist, auto-configured beans expecting a **single clear candidate** may fail to instantiate or pick an unintended bean without `@Primary`/`@Qualifier`; in that case, configure templates and listener factories explicitly.
- Exact conditions can vary across Spring Boot versions. Do not guess from class names; check your application's **Condition Evaluation Report**.

### 2.2. Do not confuse Spring Boot 3.x with Boot 2.x JMS clients

Spring Boot 3.x uses **Jakarta Messaging**:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.Session;
```

Legacy ActiveMQ Classic 5.x clients using `javax.jms.*` do not become `jakarta.jms.*` just by adding a Spring Boot starter. They are **two distinct API namespaces**, causing compile/runtime errors or failed auto-config conditions if mixed on the classpath.

With Spring Boot 3.x, use Boot's matching starter and dependency management; do not manually insert an old `javax.jms` client simply because the class name `ActiveMQConnectionFactory` looks identical. Verify which artifact/version provides the Jakarta API and broker compatibility.

## 3. Case 1 — ActiveMQ Artemis: properties alone suffice

### 3.1. Dependency

In a project using the Spring Boot BOM or `spring-boot-starter-parent`:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
```

Do not specify a separate version on the starter when the Spring Boot BOM manages it. Ensure the Classic starter is not added alongside if the application uses only Artemis; having both providers complicates reasoning about auto-configuration.

### 3.2. `application.yml` for an Artemis native broker

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: app_orders
    password: $${ARTEMIS_PASSWORD}
  jms:
    cache:
      enabled: true
      session-cache-size: 5
    listener:
      concurrency: 2
      max-concurrency: 5

app:
  messaging:
    orders-queue: orders.commands
```

**Key points:**

- `spring.artemis.mode=native` requires connecting to an external broker, preventing accidental embedded mode if server libraries exist on the classpath.
- `spring.artemis.broker-url` specifies the Artemis address over the native protocol supported by the selected client.
- User/password should come from secrets/env rather than committing real values to the repository.
- `spring.jms.cache.*` configures the caching layer managed by Spring JMS/Boot; it is **not** an Artemis network parameter.
- `spring.jms.listener.*` tunes the default listener container. This is not a reason to replace `ConnectionFactory`.

**Runtime prerequisites:** a broker at `localhost:61616` must be up, the protocol/acceptor must match, the account must have send/consume permissions, and `orders.commands` must be created or pre-provisioned. `localhost` inside a Docker container refers to that container itself, not automatically the host or another broker container.

### 3.3. Minimal producer and consumer

```java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersMessaging {
    private final JmsTemplate jmsTemplate;

    public OrdersMessaging(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public void send(String orderJson) {
        jmsTemplate.convertAndSend("orders.commands", orderJson);
    }

    @JmsListener(destination = "orders.commands")
    public void receive(String orderJson) {
        // Validate schema, execute business logic, and complete only on success.
        System.out.println("Order received: " + orderJson);
    }
}
```

Here Spring Boot supplies `JmsTemplate` and the default listener container factory. If the project needs JSON-to-DTO conversion, add an appropriate `MessageConverter` or parse/validate in the consumer; a **MessageConverter is not a ConnectionFactory**, so you never replace the connection factory just to change body serialization.

### 3.4. If using ActiveMQ Classic instead of Artemis

Use the Classic starter:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
```

And configuration:

```yaml
spring:
  activemq:
    broker-url: tcp://localhost:61616
    user: app_orders
    password: $${ACTIVEMQ_PASSWORD}
  jms:
    cache:
      enabled: true
      session-cache-size: 5
```

**Do not use `spring.artemis.*` to configure Classic**, and do not expect `spring.activemq.*` to configure the Artemis native client. Even though an Artemis broker can accept OpenWire, the **client protocol must match**: Classic JMS client speaks OpenWire, whereas Artemis native JMS client speaks Artemis Core.

In Classic, `failover:(tcp://broker-a:61616,tcp://broker-b:61616)` can go straight into `spring.activemq.broker-url`; thus, **needing a failover URI alone is not a mandatory reason to write a custom bean**.

## 4. Tune by properties or write a bean: decision rules

| Requirement | Preferred approach | Need `@Bean ConnectionFactory`? |
|---|---|---|
| Change broker URL, username, password | `spring.activemq.*` or `spring.artemis.*` | **No** |
| Change session cache count | `spring.jms.cache.*` when Boot manages caching | **No** |
| Change listener concurrency | `spring.jms.listener.*` or custom listener container factory | **No** |
| Change listener queue/topic | `@JmsListener`/listener factory, destination name | **No** |
| Change JSON converter | `MessageConverter` | **No** |
| Classic failover transport URI | Put failover URI in property | **Usually no** |
| Provider needs native tuning not exposed by Boot | Configure native factory and wrap if needed | **Possibly** |
| Two independent brokers/credentials/protocols | Two **named** ConnectionFactory beans + explicit templates/listener factories | **Yes** |
| Using JNDI or app-server-managed ConnectionFactory | Configure JNDI or look up bean from JNDI | **Possibly**, depends on environment |
| Organization-level dynamic credentials or TLS policy | Custom provider/wrapper integration, secret rotation | **Possibly**, verify lifecycle |
| Change listener transaction/ACK mode | Listener container factory (not native factory) | **No** |

**Rule of thumb:** only replace `ConnectionFactory` if the requirement concerns the **connection source or Connection/Session creation policy**. Listener, serializer, and business concerns belong at their own layers.

## 5. Case 2 — Customizing the listener while keeping Boot's ConnectionFactory

A common requirement: a listener handling `orders.commands` needs transactions and concurrency `2–5`. Do not replace the native factory bean for this.

```java
import jakarta.jms.ConnectionFactory;

import org.springframework.boot.autoconfigure.jms
        .DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration(proxyBeanMethods = false)
@EnableJms
public class OrdersListenerConfiguration {

    @Bean("ordersListenerFactory")
    DefaultJmsListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();

        // Preserve Spring Boot default settings
        // before overriding listener-specific policies.
        configurer.configure(factory, connectionFactory);

        factory.setConcurrency("2-5");
        factory.setSessionTransacted(true);
        factory.setPubSubDomain(false); // Queue, not Topic.

        return factory;
    }
}
```

Use the declared listener factory bean:

```java
@JmsListener(
    destination = "orders.commands",
    containerFactory = "ordersListenerFactory"
)
public void handleOrder(String json) {
    processOrder(json); // Application business method.
}
```

In this setup:

- `ConnectionFactory` can still be auto-configured by Boot from `application.yml`.
- `DefaultJmsListenerContainerFactoryConfigurer` inherits Boot's defaults rather than accidentally discarding Boot configuration.
- `sessionTransacted=true` only controls the **JMS Session** transaction. It does not automatically enlist the business database's JDBC transaction.
- If the handler throws an exception, the JMS transaction rolls back per container semantics; test retries/redelivery in a real environment.

**Version note:** `DefaultJmsListenerContainerFactoryConfigurer` in package `org.springframework.boot.autoconfigure.jms` reflects Spring Boot 3.x. On other Boot major versions, verify the package and availability in your dependencies.

## 6. Case 3 — Writing a custom ConnectionFactory for Artemis native tuning

Suppose the application needs to control the native Artemis client's **consumer window size**, and the chosen Spring Boot version does not expose a convenient property for that policy. You can declare the factory explicitly and (if needed) wrap it with Spring `CachingConnectionFactory`.

### 6.1. Custom bean: native factory inside, cache outside

```java
import jakarta.jms.ConnectionFactory;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.connection.CachingConnectionFactory;

@Configuration(proxyBeanMethods = false)
public class ArtemisConnectionConfiguration {

    @Bean
    ConnectionFactory jmsConnectionFactory(
            @Value("${app.jms.broker-url}") String brokerUrl,
            @Value("${app.jms.user}") String username,
            @Value("${app.jms.password}") String password) {

        ActiveMQConnectionFactory nativeFactory =
                new ActiveMQConnectionFactory(
                        brokerUrl, username, password);

        // Native Artemis tuning; validate values against workload.
        nativeFactory.setConsumerWindowSize(1024 * 1024);

        CachingConnectionFactory cache =
                new CachingConnectionFactory(nativeFactory);
        cache.setSessionCacheSize(10);
        cache.setCacheProducers(true);
        cache.setCacheConsumers(false);

        return cache;
    }
}
```

Dedicated properties for the custom bean:

```yaml
app:
  jms:
    broker-url: tcp://localhost:61616
    user: app_orders
    password: $${ARTEMIS_PASSWORD}
```

**Crucial point:** once you register your own `jakarta.jms.ConnectionFactory` bean, Boot's auto-configuration for the native ConnectionFactory **usually backs off**. Consequently:

- `app.jms.*` in this example are **application-defined properties**, not Boot defaults.
- Changing `spring.artemis.broker-url` in `application.yml` **will not update the bean above** if it reads `app.jms.broker-url`.
- `spring.jms.cache.session-cache-size` **does not control** a manually instantiated `CachingConnectionFactory` where you hard-coded `10`.
- `JmsTemplate` and listener auto-configuration can still use this custom factory if it is an unambiguous candidate and you have not replaced them.
- The native factory must match Boot 3.x's `jakarta.jms`; never mix in a `javax.jms` Artemis/Classic client.

### 6.2. Why wrap with caching deliberately?

Spring's `CachingConnectionFactory` reuses Connections, Sessions, and producers per configuration, reducing session creation overhead with `JmsTemplate`. However:

- Cached session count is **not** a cap on active sessions or thread pool size.
- Caching consumers can produce subtle behavior with selectors, durable subscriptions, or lifecycles, which is why the example sets `cacheConsumers=false`.
- A helpful wrapper does not mean every resource should be cached/pooled at once.
- If using `JmsPoolConnectionFactory` from `pooled-jms`, understand how it interacts with Spring caching; **avoid accidentally stacking multiple cache/pool layers**.
- When writing a custom factory, you take responsibility for lifecycle, TLS, reconnects, version compatibility, timeouts, and proper resource shutdown.

If the goal is merely increasing the session cache size to 10 without native tuning, the **simpler** approach is keeping Boot auto-config and setting:

```yaml
spring:
  jms:
    cache:
      session-cache-size: 10
```

Never write a custom bean just to duplicate behavior already available via properties.

### 6.3. Classic can be customized too, but do not pick the wrong provider

For ActiveMQ Classic, the native factory lives in `org.apache.activemq.ActiveMQConnectionFactory`, with a typical URI:

```text
failover:(tcp://broker-a:61616,tcp://broker-b:61616)?randomize=false
```

This is a **Classic OpenWire failover URI**, not generic Artemis native syntax. If you only need this URI, simply put it into `spring.activemq.broker-url`. Write a bean only when native TLS/tuning/provider extensions cannot be expressed cleanly via properties.

## 7. Case 4 — Two brokers: two ConnectionFactories and explicit wiring

A service reads commands from the **orders** Artemis broker and writes audit events to the **audit** Artemis broker. These are two independent connections with distinct credentials. Never build a single `ConnectionFactory` and mutate its URL dynamically on a shared object.

### 7.1. Configuring both endpoints

```yaml
app:
  jms:
    orders:
      broker-url: tcp://orders-broker:61616
      user: orders_app
      password: $${ORDERS_BROKER_PASSWORD}
    audit:
      broker-url: tcp://audit-broker:61616
      user: audit_app
      password: $${AUDIT_BROKER_PASSWORD}
```

### 7.2. Two ConnectionFactory beans, templates, and listener containers

```java
import jakarta.jms.ConnectionFactory;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;
import org.springframework.jms.core.JmsTemplate;

@Configuration(proxyBeanMethods = false)
@EnableJms
public class MultiBrokerJmsConfiguration {

    @Bean("ordersConnectionFactory")
    ConnectionFactory ordersConnectionFactory(
            @Value("${app.jms.orders.broker-url}") String url,
            @Value("${app.jms.orders.user}") String user,
            @Value("${app.jms.orders.password}") String password) {
        return new ActiveMQConnectionFactory(url, user, password);
    }

    @Bean("auditConnectionFactory")
    ConnectionFactory auditConnectionFactory(
            @Value("${app.jms.audit.broker-url}") String url,
            @Value("${app.jms.audit.user}") String user,
            @Value("${app.jms.audit.password}") String password) {
        return new ActiveMQConnectionFactory(url, user, password);
    }

    @Bean("ordersJmsTemplate")
    JmsTemplate ordersJmsTemplate(
            @Qualifier("ordersConnectionFactory")
            ConnectionFactory connectionFactory) {
        return new JmsTemplate(connectionFactory);
    }

    @Bean("auditJmsTemplate")
    JmsTemplate auditJmsTemplate(
            @Qualifier("auditConnectionFactory")
            ConnectionFactory connectionFactory) {
        return new JmsTemplate(connectionFactory);
    }

    @Bean("ordersListenerFactory")
    DefaultJmsListenerContainerFactory ordersListenerFactory(
            @Qualifier("ordersConnectionFactory")
            ConnectionFactory connectionFactory) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setPubSubDomain(false);
        factory.setSessionTransacted(true);
        factory.setConcurrency("1-3");
        return factory;
    }
}
```

Explicit usage:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderBridge {
    private final JmsTemplate auditJmsTemplate;

    public OrderBridge(
            @Qualifier("auditJmsTemplate")
            JmsTemplate auditJmsTemplate) {
        this.auditJmsTemplate = auditJmsTemplate;
    }

    @JmsListener(
        destination = "orders.commands",
        containerFactory = "ordersListenerFactory"
    )
    public void consume(String command) {
        auditJmsTemplate.convertAndSend(
                "audit.events", command);
    }
}
```

**Transaction warning:** two different brokers do not automatically share a distributed transaction. The example above illustrates only **bean wiring**. If the audit send succeeds but the orders receive commit fails, the message can be redelivered and audit duplicated. For reliable business workflows, use idempotency/outbox/an appropriate transaction coordinator rather than treating the bridge method as exactly-once.

### 7.3. Why not inject by plain type?

With two `ConnectionFactory` beans and two `JmsTemplate` beans:

```java
// Ambiguous: two JmsTemplate beans exist!
public OrderBridge(JmsTemplate template) { ... }
```

Spring may throw `NoUniqueBeanDefinitionException`, or if one bean is marked `@Primary`, the code becomes unclear about which broker it targets. With multiple brokers, use:

- `@Qualifier("ordersConnectionFactory")` and `@Qualifier("auditConnectionFactory")` for factories.
- `@Qualifier("ordersJmsTemplate")`/`@Qualifier("auditJmsTemplate")` for templates.
- `containerFactory="ordersListenerFactory"` for listeners.
- `@Primary` **only** when the organization genuinely designates a default broker; never use it to mask ambiguous wiring.

**Note:** in the multi-broker example, the listener factory is configured **directly** without calling `DefaultJmsListenerContainerFactoryConfigurer`. Thus `spring.jms.listener.*` defaults are not inherited automatically. If shared settings are desired, invoke the configurer intentionally or set properties explicitly on the factory.

## 8. Bean conditions: common mistakes that look right yet behave wrong

### 8.1. "I set `spring.artemis.broker-url`, yet the app still connects to the old broker"

Possible causes:

1. An application `@Bean ConnectionFactory` replaced auto-configuration.
2. The custom bean reads `app.jms.broker-url` or hard-codes another URL.
3. A factory bean was defined inside a shared library `@Configuration`.
4. `@Primary` or `@Qualifier` points `JmsTemplate` to an unexpected factory.
5. Another profile or env var overrides the file property from `application.yml`.

**How to check:** inspect the `ConnectionFactory` bean name and class, the active property source, the Condition Evaluation Report, and the actual connection endpoint.

### 8.2. "Why is there no `ConnectionFactory` bean?"

Check:

- Are the right **starter** and client classpath present?
- Does the Spring Boot major match the client's `jakarta.jms` API?
- Was JMS/ActiveMQ/Artemis auto-configuration excluded?
- Was an unsuitable broker mode activated, such as embedded when native was intended?
- Were both Classic and Artemis starters mixed without knowing which provider was selected?
- Did a profile, test slice, or condition prevent auto-configuration from running?

Do not "fix" this by arbitrarily adding a manual factory without diagnosing why. That makes configuration progressively harder to maintain.

### 8.3. "There is a factory, yet `JmsTemplate` is missing or `@JmsListener` does not run"

Check **above the factory layer**:

- Are Spring JMS and `JmsTemplate` creation conditions met?
- Is there **one clear candidate** `ConnectionFactory`?
- Did someone define a custom `JmsTemplate` causing Boot to back off?
- Is `@JmsListener` Spring-managed, and is annotation infrastructure/`@EnableJms` active?
- Is the listener container factory name right? Do destination/selector/credentials match?
- Did the listener fail connect/TLS/auth while the application kept running?

Do not blame every listener failure on the native ConnectionFactory; listener containers have their own lifecycle and settings.

### 8.4. Stacked cache/pool layers

An opaque configuration stack:

```text
Boot caching wrapper
    -> custom CachingConnectionFactory
        -> pooled-jms factory
            -> provider native factory
```

When each layer retains sessions/connections, shutdown and pool limits become unpredictable. Never add `pooled-jms` and enable pooling/caching in multiple places without a clear reason and load tests.

By default, prefer **one deliberate resource-reuse strategy**: Boot JMS caching via properties, or pooling when workload demands it and your Boot/library versions support it; avoid unnecessary extra wrapper layers.

## 9. Verifying which factory the application actually injects

### 9.1. Enable the condition report during diagnostics

Temporary option:

```text
java -jar app.jar --debug
```

Or enable Spring Boot auto-configuration logging for your environment. The Condition Evaluation Report shows which auto-configurations matched or missed and why. If Actuator is enabled, the `conditions` endpoint can also assist under your app's security policy.

**Never expose sensitive Actuator endpoints publicly in production just for debugging.** They can leak application structure or configuration; restrict them to authenticated operators.

### 9.2. Print bean names and runtime types in test environments

Temporary diagnostic configuration:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.core.JmsTemplate;

@Configuration(proxyBeanMethods = false)
public class JmsWiringInspector {

    @Bean
    ApplicationRunner logJmsBeans(ApplicationContext context) {
        return args -> {
            context.getBeansOfType(ConnectionFactory.class)
                    .forEach((name, bean) ->
                        System.out.println(
                            "ConnectionFactory bean=" + name
                            + ", type=" + bean.getClass().getName()));

            context.getBeansOfType(JmsTemplate.class)
                    .forEach((name, bean) ->
                        System.out.println(
                            "JmsTemplate bean=" + name
                            + ", factoryType="
                            + bean.getConnectionFactory()
                                  .getClass().getName()));
        };
    }
}
```

**Interpretation:**

- If you see `org.springframework.jms.connection.CachingConnectionFactory`, the bean is **wrapped**; the outer class name alone does not reveal the underlying provider.
- If two factory beans appear, verify which one templates/listeners use.
- Bean names and types confirm **Spring Context wiring** only, not network connectivity or queue/topic permissions.
- Never print broker passwords, tokens, or raw properties containing secrets.

You can assert bean counts/names via `ApplicationContext` in `@SpringBootTest`, yet **do not treat bean existence assertions alone as a passing integration test**.

### 9.3. Testing connectivity and routing separately

Recommended two-tier testing:

| Tier | Setup | Criteria |
|---|---|---|
| **Context test** | `@SpringBootTest` loading test configuration | Exact number of ConnectionFactory/JmsTemplate/listener factory beans with right qualifiers |
| **Integration test** | Real Classic/Artemis broker or matching Testcontainers | Send/receive to right destination, auth/TLS verified, timeouts/reconnects/transactions work |

Example assertions in a context test:

```java
// JUnit + AssertJ pseudocode; context injected by Spring Test.
assertThat(context.getBeansOfType(ConnectionFactory.class))
        .containsKey("ordersConnectionFactory")
        .containsKey("auditConnectionFactory");
assertThat(context.getBeansOfType(JmsTemplate.class))
        .containsKey("ordersJmsTemplate")
        .containsKey("auditJmsTemplate");
```

When running multi-broker integration tests, use **two genuinely distinct brokers** rather than pointing both factories at the same URL and declaring wiring verified.

## 10. Production checklist for ConnectionFactory

| Question | What to verify |
|---|---|
| Classic or Artemis? | Starter, provider client, and protocol match |
| Does Spring Boot 3.x align on `jakarta.jms`? | No legacy `javax.jms` mixed into wiring |
| Is there a custom `@Bean ConnectionFactory`? | If yes, clear reason why Boot backs off |
| Where do URL and credentials come from? | Clear profile/env/secrets, no leaked passwords |
| How many cache/pool layers wrap the factory? | One deliberate strategy, load tested |
| Do listeners use the intended factory? | Listener container factory selected explicitly when needed |
| Are multiple brokers used? | Distinct bean names/qualifiers and templates; never rely on `@Primary` by luck |
| Where is concurrency configured? | Listener container, not confused with cached session count |
| Where are transactions configured? | Session/container or transaction manager; never assume business DB shares it |
| Do failover/TLS match the provider? | URI, CA/certificates, reconnect policy tested |
| Is shutdown/restart clean? | Connections/pools close cleanly; listeners stop and recover reliably |
| Have auto-config conditions been inspected? | Condition report and runtime beans match design |

## 11. Scenario exercises

**Exercise 1 — No custom bean needed:** An Artemis service only needs to change the URL to `tcp://artemis-prod:61616`, raise cached sessions to 8, and set listener concurrency to 4. Write `application.yml` without declaring `@Bean ConnectionFactory`.

**Exercise 2 — Bean causes properties to be ignored:** A developer declares:

```java
@Bean
ConnectionFactory connectionFactory() {
    return new ActiveMQConnectionFactory(
            "tcp://127.0.0.1:61616");
}
```

while operations updates `spring.artemis.broker-url` to a new broker. Explain why the setting may not affect the active factory and give two fixes.

**Exercise 3 — Do not alter factory when only listener transactions are needed:** A project needs a queue listener with `concurrency=3-6` and a transacted session. Which bean should be added, and should `DefaultJmsListenerContainerFactoryConfigurer` be used?

**Exercise 4 — Multi-broker:** An application has two factories `ordersConnectionFactory` and `auditConnectionFactory`. A `JmsTemplate` injected by type reports ambiguity. How do you fix it with bean names/qualifiers, and how do you configure `@JmsListener`?

**Exercise 5 — Namespace mismatch:** A Spring Boot 3.x application adds a legacy ActiveMQ Classic client library implementing `javax.jms.ConnectionFactory`. Why can't this class directly replace `jakarta.jms.ConnectionFactory`? Describe the right dependency choice.

**Exercise 6 — Two commits:** Inside an orders listener, the app sends an audit message to a second broker and updates the DB. Why doesn't adding `@Transactional` alone guarantee atomic commit across JMS receive, second-broker JMS send, and DB write?

### Short solution hints

1. Use `spring.artemis.broker-url`, `spring.jms.cache.session-cache-size`, and `spring.jms.listener.concurrency`; verify concurrency matches consumer/session capacity.
2. Custom bean causes native factory auto-config to back off; either delete the bean to use Boot or have the bean read application properties intentionally.
3. Create a custom `DefaultJmsListenerContainerFactory` and call the configurer to retain Boot defaults before overriding.
4. Create explicit `ordersJmsTemplate`/`auditJmsTemplate` beans, inject with `@Qualifier`; specify the matching broker's `containerFactory` on listeners.
5. Different Java API namespaces; use the Jakarta-compatible starter/client matching the Boot 3.x BOM.
6. Each JMS broker and DB has its own transaction boundary; design outbox/idempotency or configured distributed transactions instead of relying on one annotation.

## 12. References

- [Spring Boot Reference — JMS](https://docs.spring.io/spring-boot/reference/messaging/jms.html): auto-configuration, Classic/Artemis starters, caching/pooling, and listener properties.
- [Spring Boot API — DefaultJmsListenerContainerFactoryConfigurer](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/autoconfigure/jms/DefaultJmsListenerContainerFactoryConfigurer.html): inheriting Boot-prepared listener settings (check version).
- [Spring Framework — JMS](https://docs.spring.io/spring-framework/reference/integration/jms.html): `JmsTemplate`, containers, and transactions.
- [Spring Framework — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-framework/reference/integration/jms/annotated.html): `@JmsListener` and `@EnableJms`.
- [ActiveMQ Artemis — JMS/Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): client and broker connections.
- [ActiveMQ Classic — Failover Transport](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): Classic failover URI and retry notes.

**Conclusion:** For a single broker and standard needs, **prefer Spring Boot's auto-configured ConnectionFactory** via starter and properties. Write a `@Bean ConnectionFactory` only when you need unexposed native/provider settings, environment-supplied factories, or **multiple independent brokers**. Once declared manually, you must explicitly manage **bean precedence, qualifiers, caching/pooling, and `JmsTemplate`/`@JmsListener` wiring**—because settings that look right in `application.yml` do not prove runtime uses that factory.
