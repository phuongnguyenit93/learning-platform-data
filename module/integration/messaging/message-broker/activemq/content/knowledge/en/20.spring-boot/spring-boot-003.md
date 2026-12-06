# Configuring Classic via spring.activemq.* and Artemis via spring.artemis.*

> **Chapter:** Spring Boot  
> **Scope:** Configuring connections to Apache ActiveMQ Classic and ActiveMQ Artemis with Spring Boot; distinguishing the two property namespaces, dependencies, auto-configuration, and shared Spring JMS properties. Examples target **Spring Boot 3.x, Java 17+, and Jakarta Messaging (`jakarta.jms`)**. Spring Boot 2.x uses `javax.jms` and differs in dependencies/APIs; do not mix the two namespaces.

## 1. Problem: same Spring JMS, different provider

Suppose the Order Service sends an `InvoiceRequested` command via `JmsTemplate` to the `billing.commands` queue, while the Billing Service processes it with `@JmsListener`. At the business layer, the Spring JMS code can look identical. Yet to connect properly, you must choose the **client provider**, **broker endpoint**, and **destination semantics**.

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Starter with Spring Boot 3.x | `spring-boot-starter-activemq` | `spring-boot-starter-artemis` |
| Provider config namespace | `spring.activemq.*` | `spring.artemis.*` |
| URL | `spring.activemq.broker-url` | `spring.artemis.broker-url` |
| Credentials | `spring.activemq.user/password` | `spring.artemis.user/password` |
| External broker | Classic broker via compatible transport URL | `spring.artemis.mode=native` and Artemis broker |
| Spring JMS infrastructure | `spring.jms.*` | `spring.jms.*` |
| JMS types in Boot 3.x | `jakarta.jms.*` and compatible Classic Jakarta client | `jakarta.jms.*` and compatible Artemis Jakarta client |
| Broker structure | Classic queues/topics and destination policies | Addresses, anycast/multicast, queues, and address settings |

**You cannot switch from Classic to Artemis simply by changing the host in the URL.** Spring Boot selects auto-configuration based on **dependencies/classpath and beans**; the client protocol, queue/topic setup, and broker security must also align.

### 1.1. Configuration flow

~~~mermaid
flowchart TD
    D["Maven/Gradle: JMS starter"] --> P{"Provider dependency"}
    P -->|Classic| A["Bind spring.activemq.*"]
    P -->|Artemis| R["Bind spring.artemis.*"]
    A --> F["JMS ConnectionFactory"]
    R --> F
    F --> B["Spring Boot JMS auto-configuration"]
    B --> T["JmsTemplate"]
    B --> L["JMS listener container factory"]
    T --> Q["Broker: queue/topic"]
    Q --> L
    L --> C["@JmsListener method"]
~~~

The diagram illustrates the functional model; auto-configuration applies bean/classpath conditions, so user-defined beans can override the defaults.

## 2. Choose the right dependency before editing application.yml

### 2.1. Classic: spring-boot-starter-activemq

In a project using the Spring Boot parent/BOM, add one dependency:

~~~xml
<!-- pom.xml: for applications using ActiveMQ Classic -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
~~~

Spring Boot manages the client version compatible with the active Boot line. With Boot 3.x, application code must use `jakarta.jms.ConnectionFactory`, `jakarta.jms.Message`, etc., along with an ActiveMQ Classic client release supporting Jakarta. Do not randomly add a legacy `activemq-client` using `javax.jms` and trigger class/interface errors.

### 2.2. Artemis: spring-boot-starter-artemis

~~~xml
<!-- pom.xml: for applications using Artemis -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
~~~

The starter brings in the Artemis JMS client and matching auto-configuration integration. It **does not mean** a production broker will automatically launch inside the application JVM. For a separately running Artemis broker, use `spring.artemis.mode=native`.

### 2.3. Why not add both starters?

If both Classic and Artemis clients are on the classpath, auto-configurations can compete over the conditions to create `ConnectionFactory`. There is no guarantee Boot will generate two independent connection factories and route every `@JmsListener` accurately.

Three safe options:

1. **One provider starter per application/artifact.** The most common and easiest approach to verify.
2. Use **separate Maven build profiles/modules** to package a Classic or Artemis artifact. Runtime Spring profiles only swap properties; they **do not remove dependencies** already bundled in the JAR.
3. When you genuinely need to access two brokers **simultaneously**, declare two `ConnectionFactory` beans explicitly, apply `@Qualifier` to `JmsTemplate`/container factories, and write integration tests per route. That is a multi-provider setup, not the default behavior of the two namespaces.

## 3. Classic: how is spring.activemq.* configured?

With an artifact using the Classic starter and a Classic broker listening on `tcp://localhost:61616`:

~~~yaml
# application.yml, Classic application
spring:
  activemq:
    broker-url: tcp://localhost:61616
    user: ${ACTIVEMQ_USER}
    password: ${ACTIVEMQ_PASSWORD}
  jms:
    pub-sub-domain: false
    listener:
      concurrency: 2
      max-concurrency: 4
~~~

Environment variables must be provided by the runtime environment/secret manager. Never commit production usernames/passwords into the repository.

| Property | Purpose | What to verify |
|---|---|---|
| `spring.activemq.broker-url` | URL used by the Classic client to connect to the broker | Protocol/port and hostname reachable from the app process |
| `spring.activemq.user` | Username for the JMS connection | Send/consume permissions on the destination |
| `spring.activemq.password` | Corresponding password | Not leaked in logs/config dumps |
| `spring.jms.pub-sub-domain` | Default queue or topic for Spring JMS components honoring this setting | False for queues; do not set true if still sending to queues |
| `spring.jms.listener.concurrency` | Initial listener concurrency | Number of consumer connections, ordering behavior, DB capacity |
| `spring.jms.listener.max-concurrency` | Upper limit for concurrency scaling | Not broker queue capacity or worker partitions |

### 3.1. application.properties format

~~~properties
spring.activemq.broker-url=tcp://localhost:61616
spring.activemq.user=${ACTIVEMQ_USER}
spring.activemq.password=${ACTIVEMQ_PASSWORD}
spring.jms.pub-sub-domain=false
spring.jms.listener.concurrency=2
spring.jms.listener.max-concurrency=4
~~~

Pick either YAML **or** properties per project convention; avoid having conflicting values across multiple config sources without knowing their precedence order.

### 3.2. Classic Failover Transport

The Classic JMS client supports Failover Transport URLs. Example when the broker topology is appropriately designed for HA:

~~~yaml
spring:
  activemq:
    broker-url: "failover:(tcp://classic-a:61616,tcp://classic-b:61616)?randomize=false"
~~~

**A failover URL does not configure broker replication/HA by itself.** The client can reconnect, yet the outcome of a timed-out `send/commit` may still be *unknown*. Producers must preserve stable event IDs and consumers need idempotency on retry.

This is Classic transport syntax; **do not copy it verbatim** into Artemis's `spring.artemis.broker-url`.

## 4. Artemis: spring.artemis.* with a native broker

Application using the Artemis starter and a standalone Artemis broker:

~~~yaml
# application.yml, Artemis application
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
  jms:
    pub-sub-domain: false
    listener:
      concurrency: 2
      max-concurrency: 4
~~~

| Property | Meaning | Pitfall |
|---|---|---|
| `spring.artemis.mode=native` | Selects a broker **running outside the application** | Do not accidentally run embedded when targeting production |
| `spring.artemis.broker-url` | Artemis client endpoint | Broker must have a matching acceptor/protocol |
| `spring.artemis.user` | Artemis user | Needs consume/send/create permissions per ACL |
| `spring.artemis.password` | Connection secret | Do not hard-code in source |
| `spring.jms.*` | Shared Spring JMS behavior | Does not replace broker address settings |

### 4.1. How does native differ from embedded?

**Native** has a separate broker that clients connect to over transport; it cleanly separates application and broker lifecycles and suits environments sharing a broker. **Embedded** is only available when the server dependency/version and mode allow it; the broker runs inside the same JVM, useful for certain tests, yet does not guarantee production persistence/HA.

In integration environments, set `spring.artemis.mode=native` **explicitly** to avoid incorrect inferences from dependencies or automatic mode detection.

### 4.2. Artemis queues must match address/routing

Artemis core uses **address → routing type → queue**. For a JMS queue named `billing.commands`, example pre-provisioned anycast queue on the broker:

~~~xml
<!-- Fragment inside <addresses> of Artemis broker.xml -->
<address name="billing.commands">
  <anycast>
    <queue name="billing.commands" durable="true"/>
  </anycast>
</address>
~~~

Configuring Spring `@JmsListener(destination="billing.commands")` **does not guarantee** the broker has a physical queue with the right routing. If `auto-create-queues` or `auto-create-addresses` is disabled, a missing resource or role can reject the client. Use management tools to confirm the actual queue rather than only reading the annotation string.

A JMS topic requires appropriate multicast/subscription routing; do not use Classic `policyEntry` to configure Artemis.

## 5. Shared spring.jms.* group for Classic and Artemis

Spring JMS operates on top of the `ConnectionFactory` created by Boot. In Boot 3.x, `spring.jms.*` properties mainly govern templates/listeners/caching; they **do not control broker storage, DLQ, or topology**.

| Property | Effect |
|---|---|
| `spring.jms.pub-sub-domain` | Default queue (false) or topic (true) for corresponding Spring JMS components |
| `spring.jms.listener.concurrency` | Initial number of listener consumers per container |
| `spring.jms.listener.max-concurrency` | Maximum consumers during container scaling |
| `spring.jms.listener.auto-startup` | Whether to start listener containers upon context initialization |
| `spring.jms.listener.receive-timeout` | Receive timeout for the listener container infrastructure, not broker send timeout |
| `spring.jms.cache.enabled` | Enables Spring JMS caching when auto-configuration applies it |
| `spring.jms.cache.session-cache-size` | Number of cached sessions per factory |

An illustrative configuration:

~~~yaml
spring:
  jms:
    cache:
      enabled: true
      session-cache-size: 5
    listener:
      auto-startup: true
      concurrency: 2
      max-concurrency: 4
~~~

### 5.1. Cache is not a pool, and neither creates queues

`CachingConnectionFactory` can reuse connections/sessions/client resources to lower overhead. A **pooled JMS connection factory** uses a different pooling mechanism and can be enabled with provider-specific properties in compatible versions along with an extra pool dependency (such as `org.messaginghub:pooled-jms` where supported by the stack).

Do not turn on caching and pooling together simply because throughput increases in a short benchmark. You must check timeouts, session limits, close lifecycles, transactions, and actual connection counts when multiple `@JmsListener` methods run.

### 5.2. Spring JMS does not configure the broker

Even if you set `spring.jms.listener.max-concurrency=12`, it **does not**:

- Create 12 queues, or guarantee 12 partitions or global FIFO.
- Enable Classic KahaDB/`destinationPolicy`/`deadLetterStrategy`.
- Set Artemis `address-settings`/journal/paging/HA policies.
- Guarantee the downstream database commits exactly once.
- Adjust broker security manager permissions.

These policies must be configured on the broker and tested independently.

## 6. Java Spring Boot 3.x: shared producer and listener

Once you have exactly **one** provider starter, you can write Spring JMS code **without importing native factories** from Classic or Artemis. Boot injects the matching `ConnectionFactory` bean.

### 6.1. Spring Boot application

~~~java
package example.messaging;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.jms.annotation.EnableJms;

@SpringBootApplication
@EnableJms
public class MessagingApplication {
    public static void main(String[] args) {
        SpringApplication.run(MessagingApplication.class, args);
    }
}
~~~

`@EnableJms` activates `@JmsListener` processing infrastructure. You do not need to manually instantiate a `ConnectionFactory` when letting Boot auto-configure it from the provider starter.

### 6.2. Producer via JmsTemplate

~~~java
package example.messaging;

import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class InvoicePublisher {

    private final JmsTemplate jmsTemplate;

    public InvoicePublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public void publishInvoiceRequested(String eventId, String orderId) {
        // To stay focused on JMS, use String -> TextMessage with default converter.
        String json = "{\"eventId\":\"" + eventId
                + "\",\"orderId\":\"" + orderId + "\"}";

        jmsTemplate.convertAndSend(
                "billing.commands",
                json,
                message -> {
                    message.setStringProperty("eventId", eventId);
                    message.setJMSType("invoice.requested.v1");
                    return message;
                });
    }
}
~~~

Meaning:

- `JmsTemplate` uses the `ConnectionFactory` provided by Boot; the same code runs against Classic or Artemis when destination semantics and dependencies align.
- `convertAndSend` with a `String` and the default `SimpleMessageConverter` normally produces a `TextMessage`. Do not assume arbitrary Java objects are safely auto-serialized to JSON.
- `JMSType` is an application-set header. `eventId` is a business property/ID that must be preserved across retries for deduplication.
- `send()` returning does not mean the consumer has processed the message or the Billing database has committed.

String concatenation for JSON here is **illustrative**; production code should use a proper serializer to escape characters in `eventId`/`orderId`.

### 6.3. Simple consumer

~~~java
package example.messaging;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class InvoiceListener {

    @JmsListener(destination = "billing.commands")
    public void onMessage(
            String payload,
            @Header("eventId") String eventId) {

        System.out.println("Received eventId=" + eventId
                + ", payload=" + payload);
        // Demo does not write to database.
    }
}
~~~

The `eventId` header must be set by the producer; if other senders exist, verify required fields and matching schema/selectors.

**Do not run multiple demo listeners on the same queue expecting every listener to receive all messages.** JMS queue consumers compete with each other rather than fanning out automatically.

## 7. Configuring listener transactions for business goals

`@JmsListener` methods performing business work can throw exceptions or crash after receiving. Never assume every listener sends its ACK **after** the database commits unless transactions are explicitly configured.

In Spring Boot 3.x, you can create a dedicated factory using local JMS transactions:

~~~java
package example.messaging;

import jakarta.jms.ConnectionFactory;
import org.springframework.boot.autoconfigure.jms.DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
public class ListenerTransactionConfig {

    @Bean("txJmsListenerFactory")
    public DefaultJmsListenerContainerFactory txJmsListenerFactory(
            DefaultJmsListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();

        configurer.configure(factory, connectionFactory);
        factory.setSessionTransacted(true);
        factory.setConcurrency("1-4");
        return factory;
    }
}
~~~

Listener using that container factory:

~~~java
package example.messaging;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class TransactionalInvoiceListener {

    @JmsListener(
            destination = "billing.commands",
            containerFactory = "txJmsListenerFactory")
    public void handle(String payload) {
        processIdempotently(payload);
        // Return: container may commit the JMS session.
        // Exception thrown: container rolls back per transaction policy.
    }

    private void processIdempotently(String payload) {
        // Production: write unique eventId to inbox + business changes
        // in the same DB transaction; demo method only logs.
        System.out.println("Business processed: " + payload);
    }
}
~~~

**Pick either `InvoiceListener` or `TransactionalInvoiceListener` when running tests**; do not keep both active at once if your goal is verifying a single consumption flow.

### 7.1. Limitations of local JMS transactions

- `factory.setSessionTransacted(true)` governs local JMS receive transactions.
- It **does not automatically** enlist SQL database changes into the same JMS transaction.
- If the DB commits but the process dies before JMS commits, the broker can redeliver the message.
- Consumers need a unique `eventId`/inbox transaction to avoid creating duplicate invoices.
- If JTA/XA integration is needed, you must configure the transaction manager/resources and test transaction standards separately; do not infer it from `@Transactional` alone.
- Concurrency greater than one consumer can alter completion order. Do not treat a queue with 4 consumers as global FIFO processing.

When customizing a factory, invoke the Boot configurer first and then explicitly set `sessionTransacted`/`concurrency` so those overrides take effect.

## 8. Queues and topics: impact of spring.jms.pub-sub-domain

### 8.1. Queue is the typical case

~~~yaml
spring:
  jms:
    pub-sub-domain: false
~~~

Spring JMS applies queue semantics to applicable components: multiple consumers on the same queue share work; a message is normally completed by one consumer.

### 8.2. Topic is publish-subscribe

~~~yaml
spring:
  jms:
    pub-sub-domain: true
~~~

Use topic as the default only when the application genuinely designs its destinations as topics. **Do not enable it globally as true** if the `billing.commands` producer still intends to send to a queue.

When an application must use both queues and topics simultaneously, configure a dedicated template for topics:

~~~java
package example.messaging;

import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.core.JmsTemplate;

@Configuration
public class TopicConfig {
    @Bean("topicJmsTemplate")
    public JmsTemplate topicJmsTemplate(ConnectionFactory connectionFactory) {
        JmsTemplate t = new JmsTemplate(connectionFactory);
        t.setPubSubDomain(true);
        return t;
    }
}
~~~

Use `@Qualifier("topicJmsTemplate")` when injecting where topic events are published. Topic listeners also require a listener factory with `setPubSubDomain(true)`, not just a producer-side template.

**Non-durable topic subscribers** offline at publish time receive no historical backlog. If offline delivery is needed, configure a valid durable subscription. In Artemis, topic destinations must map to multicast; JMS queues map to anycast accordingly.

## 9. Spring Boot profiles and secrets

Profiles are very useful for switching endpoints and concurrency **within the same provider**. Example for an Artemis artifact:

`application-dev.yml`:

~~~yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: ${ARTEMIS_USER:dev}
    password: ${ARTEMIS_PASSWORD:dev}
~~~

`application-prod.yml`:

~~~yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://artemis.internal:61616
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
  jms:
    listener:
      concurrency: 4
      max-concurrency: 12
~~~

Placeholders like `${VAR:default}` supply a fallback when the variable is absent. Default credentials should only exist in dev/test; production must require real secrets.

Activate a profile via `SPRING_PROFILES_ACTIVE` or appropriate runtime flags. When values seem wrong, check configuration precedence (config files, environment, command line, external config) and avoid logging secrets.

### 9.1. Profiles do not alter the classpath

An artifact built with only the Classic starter will not magically gain the Artemis client when activating a profile that sets `spring.artemis.*`. Even if a build contains both starters, there is no guarantee Boot picks the exact connection factory by profile automatically.

**Changing providers is a dependency + bean + broker decision**, not merely selecting a property set.

### 9.2. localhost inside containers

`tcp://localhost:61616` points to the network namespace **of the Spring Boot process**. If app and broker run in separate containers, the app's `localhost` does not reach the broker container. Use the appropriate service DNS and port, for example:

~~~yaml
spring:
  artemis:
    broker-url: tcp://artemis-broker:61616
~~~

Check exposed ports, acceptor protocols, TLS, firewalls, and credentials; do not "solve" DNS/port issues by accidentally turning on an embedded broker.

## 10. End-to-end connection and send/receive smoke test

A minimal test per provider:

1. Start the broker of the right version with the `billing.commands` queue and a user with sufficient permissions.
2. Start the application with **exactly one** provider starter and matching namespace.
3. Verify the Spring context creates `jakarta.jms.ConnectionFactory` and `JmsTemplate`.
4. Send a message containing a fresh `eventId`; observe the listener receiving the text and property.
5. Check the management console: message added, delivered, acknowledged; cross-check queue/address.
6. Stop the broker in the lab environment and observe listener reconnects, errors, and redelivery behavior.
7. Test **wrong password** and **wrong queue name**; results depend on broker ACLs and auto-create settings, not Boot alone.
8. If verifying transactions, throw an error in the consumer and inspect rollback/redelivery and idempotency.

Example runner enabled only on the `smoke` profile:

~~~java
package example.messaging;

import java.util.UUID;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("smoke")
public class JmsSmokeRunner implements ApplicationRunner {
    private final InvoicePublisher publisher;

    public JmsSmokeRunner(InvoicePublisher publisher) {
        this.publisher = publisher;
    }

    @Override
    public void run(ApplicationArguments args) {
        String eventId = "smoke-" + UUID.randomUUID();
        publisher.publishInvoiceRequested(eventId, "smoke-order");
        System.out.println("SMOKE_SENT " + eventId);
    }
}
~~~

Do not enable `smoke` in production if instance restarts must not emit test business events. When a listener is already running, messages may be consumed too quickly to observe on the console; inspect logs/counters or use a dedicated test queue.

**SMOKE_SENT does not mean downstream processing succeeded.** It only proves the producer code returned normally under the current template configuration.

## 11. Layered failure diagnostics

| Symptom | Common cause | What to check |
|---|---|---|
| No `ConnectionFactory` bean | Missing starter, auto-config conditions unsatisfied | Check dependency tree and condition report |
| No `JmsTemplate` bean | Missing Spring JMS/factory or replaced by custom config | Check beans, `@ConditionalOnMissingBean` |
| `javax.jms`/`jakarta.jms` error | Mixing Boot 3.x with legacy JMS client | Use matching starter/BOM/Jakarta API |
| Classic connects to wrong broker | Wrong `spring.activemq.broker-url` or config override | Check environment and runtime host/port |
| Artemis runs embedded unexpectedly | `native` not forced, classpath/auto-mode | Set `spring.artemis.mode=native` |
| Artemis address/queue missing | Auto-create false, wrong provisioning/routing | Check anycast queue, ACL, `broker.xml` |
| Authentication failed | Wrong user/password or insufficient permissions | Check credentials and broker security logs |
| Producer sends but listener receives nothing | Queue/topic mismatch, listener not started, selector, or another consumer took it | Check `pub-sub-domain`, container state, queue counters |
| Offline topic misses history | Non-durable subscription | Configure an appropriate durable subscriber |
| Message reappears after exception | Transaction rollback/redelivery | Idempotency, broker redelivery/DLQ |
| `@Transactional` does not combine DB + JMS | Manager handles only one resource | Outbox/inbox or appropriate coordinator |
| Connection refused in Docker | Misused `localhost` | Use service DNS, port, network |
| Both starters on classpath | Auto-config ambiguity | Pick one provider or declare explicit named beans |
| Slow producer | Broker full/paging/flow control or network | Measure send latency, disk, backlog, timeouts |

### 11.1. Condition evaluation report

In the lab, you can run Spring Boot with `--debug` to see why auto-configurations were enabled or skipped, especially when `ConnectionFactory` is missing. This report helps identify **which beans were created**, though it does not replace checking broker queues or ACLs.

Never log passwords, tokens, or connection URIs containing secrets. If an Actuator JMS health indicator is enabled, treat it as a connectivity signal, **not proof that business events are being processed properly**.

## 12. Operational scope of Spring Boot configuration

Connecting to the broker only solves the transport layer. Moving to production also requires:

- **Queue/topic provisioning:** accurate Classic destination policies or Artemis addresses/routing/queues.
- **Persistence:** `PERSISTENT` sends, broker persistent store/journal, durable subscribers if topics need offline backlog.
- **Acknowledgment:** transacted listeners when rollback/redelivery is required, avoiding ACK before business commit.
- **Redelivery/DLQ:** broker/client policies for Classic/Artemis; you cannot rely solely on `spring.jms.listener.max-concurrency`.
- **Idempotency:** producer preserves `eventId` across retries, consumer uses an inbox/unique event ID; do not assume `JMSMessageID` means an event only appears once.
- **Observability:** connection failures, queue lag, listener errors, redelivery counts, DLQ, broker disk/paging, end-to-end latency.
- **Secret management:** separate dev/prod configurations, TLS, auth, and rotation.
- **HA/recovery:** client failover and dedicated broker topology; retrying after a timeout can send duplicates if the commit response was lost.

**Do not treat Spring profiles or YAML as proof that HA/DLQ requirements are enforced by the broker.** Inspect effective runtime config and run failure tests.

## 13. Reasoning exercises with answers

### A — Wrong namespace

An application uses only the Artemis starter yet specifies `spring.activemq.broker-url=tcp://localhost:61616`.

**Answer:** Classic properties are not the standard connection config for Artemis auto-configuration. Add `spring.artemis.mode=native`, `spring.artemis.broker-url`, and Artemis user/password, and verify client/acceptor.

### B — Changing profile only

A JAR is built with the Classic starter; the `production` profile contains `spring.artemis.*`.

**Answer:** Profiles do not load the Artemis client. Change the artifact/dependencies or configure conditional factories/providers explicitly and test.

### C — Artemis auto-create disabled

A listener reads `billing.commands`, but the broker only has a multicast address of that name, with no matching anycast queue.

**Answer:** Verify JMS queue mapping and provision an anycast queue with proper routing and ACLs. Increasing listener concurrency will not fix this.

### D — Queue and topic in the same service

An application uses queue `billing.commands` and topic `orders.events`; a developer sets global `spring.jms.pub-sub-domain=true`.

**Answer:** This can cause queue senders/listeners to resolve as topics. Keep queue as default and create a topic-specific `JmsTemplate` and listener factory.

### E — DB commits then crashes before JMS ACK

Billing receives the message a second time and creates a duplicate invoice.

**Answer:** A local JMS transaction is not a SQL transaction. Consumers need an inbox with a unique event ID written in the same DB transaction; ACK/commit JMS after DB commit.

### F — Both starters present

Both starters appear on the classpath, the application has one `@JmsListener`, and it expects Boot to pick the right broker from the URL automatically.

**Answer:** There is no such guarantee. Use one provider per runtime, or declare named connection factories, templates, and container factories with qualifiers.

### G — localhost inside containers

Spring Boot app runs in container A, Artemis broker in container B; URL is `tcp://localhost:61616`.

**Answer:** `localhost` refers to container A. Change to B's DNS/service name and verify port, network, and acceptor/credentials. Do not enable embedded mode to "fix" the connection error.

## 14. Production checklist

- [ ] Chosen exactly one JMS starter/provider or declared named multi-provider beans.
- [ ] Boot 3.x uses compatible Jakarta JMS client without mixing legacy `javax.jms`.
- [ ] Classic uses `spring.activemq.*` and Artemis uses `spring.artemis.*` in the right namespace.
- [ ] External Artemis broker has `mode=native` and matching acceptor.
- [ ] Secrets supplied via environment/secret store, not hard-coded.
- [ ] URL uses a valid hostname from the process/container running Spring Boot.
- [ ] Queues/topics, routing types, and ACLs provisioned and verified on the broker.
- [ ] `spring.jms.pub-sub-domain` matches semantics; apps mixing queues and topics use dedicated factories.
- [ ] Listener transactions/ACK, rollback, and redelivery/DLQ verified.
- [ ] Concurrency/cache/pool tuned against broker + DB metrics.
- [ ] Producers keep `eventId`/outbox and consumers enforce idempotency/inbox for critical workflows.
- [ ] Smoke tested send/receive, wrong credentials, wrong destination, and broker restarts.
- [ ] Monitoring covers connections, listeners, backlog, DLQ, paging/disk, and queue lag.
- [ ] Documented Boot, client, and broker versions plus migration plan if switching providers.

## 15. Summary

Spring Boot uses **two separate namespaces** for the two JMS providers:

- ActiveMQ Classic: `spring.activemq.broker-url`, `spring.activemq.user`, and `spring.activemq.password`.
- ActiveMQ Artemis: `spring.artemis.mode=native`, `spring.artemis.broker-url`, `spring.artemis.user`, and `spring.artemis.password`.
- Shared Spring JMS configuration: `spring.jms.*` such as `pub-sub-domain`, listener concurrency, and caching.

For the application to work properly, **provider dependencies**, **Spring Boot auto-configuration**, and **actual broker destinations/routing** must all align. When all three layers match, the same `JmsTemplate` and `@JmsListener` code can be reused across Classic and Artemis. When one layer is wrong, changing the URL alone or raising concurrency will not solve it; you must verify connectivity, queues/topics, transactions, and real send/receive scenarios.
