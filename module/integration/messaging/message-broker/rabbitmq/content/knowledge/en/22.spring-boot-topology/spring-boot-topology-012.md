# Conditional Configuration and Avoiding Accidental Resource Creation in Real Environments

## 1. Problem: An Application Can Accidentally Alter RabbitMQ Topology

In an asynchronous messaging system, the RabbitMQ broker stores **exchanges**, **queues**, **bindings**, virtual hosts, and various operational settings. With Spring Boot and Spring AMQP, developers often declare these resources as `@Bean` definitions and let `RabbitAdmin` create them automatically when the application connects to the broker. That approach is convenient in learning environments, yet can cause incidents when the same application is deployed to staging or production.

For instance, a developer places `QueueBuilder.durable("orders.created.q")` in shared configuration. When the service starts using an account that holds `configure` permission in a production vhost, `RabbitAdmin` can attempt to declare that queue. If the queue does not exist yet, an unplanned resource appears; if a queue with that name already exists with incompatible properties, the broker may reject it with `PRECONDITION_FAILED`. More serious incidents occur when test code uses generic names, non-standard TTL/DLX settings, or emits sample messages at startup.

This lesson belongs to the **Spring Boot and topology** chapter in the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module covers implementing RabbitMQ via Java or Spring AMQP, managing exchanges/queues/bindings/routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations. Here we focus on **conditioning when resource declaration is allowed**—a foundational prerequisite before taking the rest into real environments.

After this lesson, you will be able to:

1. Distinguish Spring beans describing topology from resources actually declared on the broker.
2. Use `@Profile` and `@ConditionalOnProperty` so topology beans are created only in permitted environments.
3. Use `spring.rabbitmq.dynamic=false` to disable the default `AmqpAdmin` bean auto-configured by Spring Boot under normal conditions.
4. Design a **non-declaring-by-default** configuration and enable declaration intentionally only in local/test.
5. Verify via logs, the RabbitMQ Management UI, and account permissions that production apps only use pre-provisioned resources.

## 2. Pinpointing Where Side Effects Occur

`Queue`, `TopicExchange`, and `Binding` in Spring AMQP are **Java objects** used to describe topology. Defining them as beans does not by itself send AMQP commands to RabbitMQ. `RabbitAdmin` is the component executing `exchange.declare`, `queue.declare`, and `queue.bind` through a Spring `ConnectionFactory`—typically when a new connection opens via `CachingConnectionFactory` if auto-declaration is enabled.

```mermaid
flowchart TB
    P[Spring Boot starts] --> B[Create Queue / Exchange / Binding beans]
    B --> C{Auto-declaring RabbitAdmin exists<br/>and connection opens?}
    C -->|No| J[Exists only as descriptors in the JVM]
    C -->|Yes| D[RabbitAdmin sends declare commands]
    D --> R[(RabbitMQ broker)]
    R --> S{Resources and permissions valid?}
    S -->|Yes| O[Topology created or confirmed equivalent]
    S -->|No| E[ACCESS_REFUSED / PRECONDITION_FAILED / other error]
```

Key distinctions:

- **Spring Boot** manages application configuration and can auto-create `RabbitAdmin` under auto-configuration conditions.
- **Spring AMQP/Spring Rabbit** supplies `RabbitAdmin`, `RabbitTemplate`, `@RabbitListener`, the `Declarable` abstraction, and listener containers.
- **RabbitMQ Java Client** at the bottom layer sends AMQP commands over connections/channels to the broker.
- **RabbitMQ broker** authenticates permissions, creates/matches resources, and applies queue policies.

`RabbitAdmin` declaring on connection open does not mean the framework continuously reconciles every resource and fixes drift automatically. Redeclaring an existing queue only succeeds when broker-required properties are equivalent; changing queue type or migrating data requires a dedicated migration process.

## 3. Design Rule: Do Not Create Resources by Default

An easily audited policy is **fail-closed**: unless explicitly enabled, the application only publishes/consumes using pre-prepared topology.

| Environment | Example Spring profile | Who declares topology? | `app.messaging.topology.declare` | `spring.rabbitmq.dynamic` |
| --- | --- | --- | --- | --- |
| Local | `local` | Spring AMQP app for hands-on development | `true` | `true` |
| Integration test | `test` | Application inside an isolated broker/vhost | `true` | `true` |
| Staging | `staging` | Pipeline/IaC or approved deployment step | `false` | `false` |
| Production | `prod` | Pipeline/IaC or topology-owning team | `false` | `false` |
| Unspecified profile | Default | Does not auto-declare | `false` | `false` |

This is a **sample policy**; a team may intentionally allow applications to declare resources in staging/production when ownership and permissions are clearly defined. What matters is ensuring that choice never happens accidentally just from adding a starter or omitting an environment variable.

Apply three layers of control simultaneously:

1. **Code conditions:** register topology beans only for allowed profiles/properties.
2. **Framework controls:** govern `RabbitAdmin` creation and listener container auto-declaration.
3. **Broker controls:** grant least-privilege permissions; withhold `configure` permission from service accounts that do not own declarations.

The first two layers prevent configuration-driven side effects; the third bounds blast radius if other code or settings ever issue a declare command unexpectedly.

## 4. Spring's Conditional Configuration Tools

### 4.1. `@Profile`: Limiting Beans by Environment

```java
@Configuration
@Profile({"local", "test"})
class LocalTopologyConfiguration {
    // Queue, Exchange, and Binding @Beans are registered only
    // when at least one of local or test profiles is active.
}
```

`@Profile` is evaluated while Spring builds the `ApplicationContext`. If the profile does not match, the configuration class and its `@Bean` definitions are not registered. Profile names are application conventions, not environment names supplied by RabbitMQ.

Avoid relying solely on `@Profile("!prod")` as a production safeguard: if someone forgets to activate `prod` or misspells the profile name, the negated condition evaluates to `true`. Use an **explicit allowlist** (`local`, `test`) for demo/dev resources.

### 4.2. `@ConditionalOnProperty`: Enabling via an Explicit Switch

```java
@Configuration
@ConditionalOnProperty(
    prefix = "app.messaging.topology",
    name = "declare",
    havingValue = "true",
    matchIfMissing = false
)
class ConditionalTopologyConfiguration {
    // Activates only when app.messaging.topology.declare=true.
}
```

This condition evaluates to false when the property is missing or set to anything other than `true`. `matchIfMissing=false` is written explicitly to state the intent. Placing custom properties under `app.*` separates **whether the app creates topology beans** from Spring Boot's built-in RabbitMQ integration settings.

### 4.3. `spring.rabbitmq.dynamic`: Controlling Boot's Default Admin

```yaml
spring:
  rabbitmq:
    dynamic: false
```

In standard Spring Boot AMQP configuration, `spring.rabbitmq.dynamic` controls whether Boot auto-creates `AmqpAdmin` when conditions are met. Setting `false` prevents creating that **default admin**. However, it **does not prohibit** other code from creating a `RabbitAdmin`, calling `AmqpAdmin.declareQueue(...)`, or calling the Java Client directly.

If you want an admin that only declares manually, define a custom `RabbitAdmin`, call `setAutoStartup(false)`, and invoke `initialize()` or `declare...()` explicitly inside a controlled provisioning path. Also review listener containers: certain `autoDeclare` settings can ask an admin to redeclare when a queue is missing.

### 4.4. Do Not Confuse `shouldDeclare` with Conditional Bean Creation

```java
@Bean
Queue externalQueue() {
    Queue queue = QueueBuilder.durable("orders.external.q").build();
    queue.setShouldDeclare(false);
    return queue;
}
```

With `setShouldDeclare(false)`, the bean still exists in the Spring Context, yet `RabbitAdmin` skips it during automatic declarable scanning. `@ConditionalOnProperty`/`@Profile` prevent **the bean from existing at all**; the two mechanisms serve different needs.

## 5. Complete Example: Declaring Topology Only in `local` or `test`

We build a Spring Boot service sending order events to topic exchange `orders.events.x` with routing key `orders.created`, and a consumer reading queue `orders.created.q`. In `local`/`test`, the application is permitted to create the topology. In production, infrastructure must pre-create the exchange/queue/binding; the application uses those exact names to publish/consume.

```mermaid
flowchart LR
    PUB[Order Service<br/>RabbitTemplate] -->|orders.created| EX{{Topic exchange<br/>orders.events.x}}
    EX -->|binding: orders.created| Q[(Queue<br/>orders.created.q)]
    Q --> CONS[Order Consumer<br/>@RabbitListener]
    ADMIN[RabbitAdmin] -. local/test: declare .-> EX
    ADMIN -. local/test: declare .-> Q
```

### 5.1. Dependencies

In a Maven project already using the Spring Boot parent or BOM for dependency management, add:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Or in Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
```

The starter puts Spring AMQP/Spring Rabbit and the RabbitMQ Java Client onto the classpath. In this example, you do not need to instantiate `com.rabbitmq.client.ConnectionFactory` manually: Spring Boot manages `CachingConnectionFactory` and `RabbitTemplate` via normal auto-configuration.

### 5.2. Default Configuration: Declaration Disabled

In `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: false

app:
  messaging:
    topology:
      declare: false
```

The configuration uses environment variables for broker details, vhost, and credentials to avoid connecting to the wrong broker or committing passwords to the repository. Variables without default values must be supplied at runtime. Port `5672` is simply the common non-TLS AMQP port; when the broker requires TLS, configure TLS and the matching listener, typically on port `5671`.

**Key decision:** `dynamic: false` and `declare: false` sit in the shared baseline file for all environments. No environment auto-declares topology merely from launching the app for the first time.

### 5.3. Enabling Both Switches Specifically for Local

In `src/main/resources/application-local.yml`:

```yaml
spring:
  rabbitmq:
    dynamic: true

app:
  messaging:
    topology:
      declare: true
```

For `application-test.yml` in an isolated integration test environment, you can use similar values, provided you configure a **test-only** broker/vhost. This setup avoids sharing queues between test and production environments.

When running locally, activate the `local` profile via your IDE run configuration, environment variable `SPRING_PROFILES_ACTIVE=local`, or program argument `--spring.profiles.active=local`. Never hardcode `spring.profiles.active=local` in the shared `application.yml` used for production.

### 5.4. Topology Beans Present Only When Both Conditions Hold

Create `src/main/java/example/messaging/OrderTopologyConfiguration.java`:

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile({"local", "test"})
@ConditionalOnProperty(
    prefix = "app.messaging.topology",
    name = "declare",
    havingValue = "true",
    matchIfMissing = false
)
public class OrderTopologyConfiguration {

    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public TopicExchange orderEventsExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersCreatedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersCreatedBinding(
            @Qualifier("ordersCreatedQueue") Queue queue,
            @Qualifier("orderEventsExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);
    }
}
```

Spring combines both class-level conditional annotations with **AND**: the active profile must be `local` or `test`, AND the property must equal `true`. If only one condition holds, the topology beans in this class are not registered.

Note: these are two **Spring Context** conditions, not an absolute security boundary. If a production deployment accidentally activates the `local` profile and sets the property to `true`, the beans will still register. Therefore verify profiles at deployment time, restrict permissions on the broker, and audit `RabbitAdmin` creation.

### 5.5. Publisher and Consumer Code Shared Across All Environments

Create `src/main/java/example/messaging/OrderPublisher.java`:

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderTopologyConfiguration.EXCHANGE,
                OrderTopologyConfiguration.ROUTING_KEY,
                orderId
        );
    }
}
```

Create `src/main/java/example/messaging/OrderConsumer.java`:

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = OrderTopologyConfiguration.QUEUE)
    public void handle(String orderId) {
        System.out.println("Received order: " + orderId);
        // Business logic; add idempotency and retries for real deployments.
    }
}
```

And the entry point `src/main/java/example/messaging/MessagingApplication.java`:

```java
package example.messaging;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MessagingApplication {
    public static void main(String[] args) {
        SpringApplication.run(MessagingApplication.class, args);
    }
}
```

`@RabbitListener(queues = ...)` references the queue name via a constant, **independent of whether `OrderTopologyConfiguration` creates beans**. Thus, the exact same publisher/consumer runs in production against pre-provisioned topology while local/test can auto-declare. In Spring Boot with the AMQP starter, listener infrastructure is normally auto-configured; depending on project structure, you may need `@EnableRabbit` if annotation processing is not active automatically.

This example does not include an endpoint invoking `publishCreated`: during testing, call it from a dev endpoint or integration test on an isolated broker. Avoid writing an `ApplicationRunner` that emits a real order whenever the service starts, since any deploy/restart would inadvertently emit extra events.

## 6. Other Channels That Can Declare Resources Outside the Blocked Class

Gating `OrderTopologyConfiguration` is necessary yet insufficient to guarantee **zero declare commands** across the entire application. Audit these additional sources:

| Source | Why can it create resources? | How to control |
| --- | --- | --- |
| Application-defined `RabbitAdmin` | `spring.rabbitmq.dynamic=false` only governs Boot's default admin. | Audit `AmqpAdmin`/`RabbitAdmin` beans, `autoStartup`, `initialize()`, and `declare...()` calls. |
| `@RabbitListener` using `bindings = @QueueBinding(...)` | Annotation can declare topology directly via Spring listener infrastructure. | For pre-provisioned production, prefer `@RabbitListener(queues = "...")`; audit inline declarations. |
| Listener container with `autoDeclare` | Container can ask an admin to redeclare declarables if a queue is missing. | Check listener container settings and supplied admin, especially with manual admins. |
| Code calling `amqpAdmin.declareQueue(...)` directly | Explicit declaration call independent of Boot admin auto-creation. | Gate behind an authorized provisioning workflow; never invoke on unpermitted production business paths. |
| Native `com.rabbitmq.client.Channel` | `channel.queueDeclare(...)` sends commands directly via the Java Client. | Search for declare calls and enforce the same ownership/permission rules. |
| Other libraries or integration modules | May register their own admin/declarables or require private queues. | Inspect live beans and release notes before deployment. |

The annotation below can cause topology to be declared via listener infrastructure when a suitable admin is present, even without a separate `@Bean Queue`:

```java
// Example for environments permitted to self-create topology.
@RabbitListener(bindings = @QueueBinding(
    value = @Queue(value = "orders.created.q", durable = "true"),
    exchange = @Exchange(value = "orders.events.x", type = "topic"),
    key = "orders.created"
))
public void handle(String payload) {
    // ...
}
```

These annotations belong to `org.springframework.amqp.rabbit.annotation`. For production, where infrastructure owns queues and bindings, `@RabbitListener(queues = "orders.created.q")` makes responsibility clearer; ensure the queue exists before the listener starts.

## 7. Broker Permissions Are an Independent Safeguard

RabbitMQ enforces account permissions by virtual host across `configure`, `write`, and `read`. When a service only needs to publish/consume, grant permissions scoped to the exact exchanges/queues needed for its actual operations and **do not grant broad `configure` permissions**. The account used to provision topology can be separate from the runtime service account.

| Role | Required work | Permissions to consider |
| --- | --- | --- |
| Pipeline / provisioner | Create exchanges, queues, bindings, apply controlled policies. | Appropriate declaration/admin permissions scoped strictly to assigned resources. |
| Publisher service | Send to existing exchanges. | Appropriate `write` on exchanges; normally does not need `configure`. |
| Consumer service | Read from existing queues, ack/nack. | Appropriate `read` on queues; normally does not need `configure`. |
| Service owning its own queues | May declare queues/bindings by convention. | `configure` restricted to specific resource naming patterns and vhost. |

Exact permission checks also depend on the AMQP operation, bindings, exchanges, and policies. Do not assume permission to publish to an exchange implies permission to declare a queue. If a production account lacks declaration permission yet code still tries to declare, you will see `ACCESS_REFUSED`—treat that as a signal to fix configuration/ownership, not a reason to hand out blanket admin rights.

**Separate vhosts and accounts across local/test/staging/production.** Using the same `orders.created.q` name in two separate vhosts is fine, whereas sharing the same vhost and credentials between test and production is dangerous. Double-check `spring.rabbitmq.host`/`addresses`, port, vhost, and TLS before every deploy. The RabbitMQ Management UI (usually port `15672` if enabled) is for HTTP observability/admin, not the Java Client's AMQP port.

## 8. Common Mistakes with Conditions and Topology

### 8.1. Relying Solely on `@Profile("!prod")`

If production fails to activate the `prod` profile (for example due to a misconfigured `SPRING_PROFILES_ACTIVE` variable), the class activates. For demo/dev resources, prefer `@Profile({"local", "test"})` paired with `app.messaging.topology.declare=true` supplied only in isolated environments. Add deployment checks confirming production never activates test profiles.

### 8.2. Setting Only `spring.rabbitmq.dynamic=false`

This property controls whether Boot creates the default `AmqpAdmin` under normal conditions; code that manually creates an admin or calls `Channel.queueDeclare` can still mutate the broker. Combine it with omitting demo beans in production and enforcing proper broker permissions.

### 8.3. Mistaking Declaration for Schema Migration

Suppose the broker already has a classic queue `orders.created.q`. A new deploy changes the bean to:

```java
QueueBuilder.durable("orders.created.q")
        .quorum()
        .build();
```

RabbitMQ **does not automatically convert a classic queue into a quorum queue** just because it receives a `queue.declare` with the same name. The broker can reject it with `406 PRECONDITION_FAILED` due to incompatible `x-queue-type` and close the declaring channel. Switching queue type requires a planned migration: create a new queue, update bindings/consumers, drain old messages, and verify before deleting the old queue.

Similarly, changing `durable`, `autoDelete`, DLX, TTL, or other queue arguments may require policy changes or migration depending on the attribute and RabbitMQ version. Never use `RabbitAdmin.setIgnoreDeclarationExceptions(true)` to hide unintended conflicts.

### 8.4. Treating `@ConditionalOnProperty` as an Absolute Lock

If an operator or deployment pipeline mistakenly sets `app.messaging.topology.declare=true` alongside an allowed profile, the beans will still be created. Conditional properties reduce configuration mistakes, yet you still need broker permissions, CI/CD guardrails, isolated infrastructure, and review workflows for topology changes.

### 8.5. Creating Queue Names Unattached to a Data Lifecycle

A durable demo queue with a generic name can retain messages after the app stops; if pointed at production, it can linger indefinitely with no clear owner. Test resources should use isolated vhosts/brokers, clear naming conventions, and cleanup procedures **only in authorized environments**. Auto-delete/exclusive flags are no substitute for proper naming and permission hygiene.

## 9. How to Verify Configuration Before Deployment

Do not merely verify that the application starts. Prove that **declaration conditions work properly in each environment** and that broker state matches expectations.

### Configuration Test Matrix

| Active profile | `declare` property | Boot `dynamic` | `OrderTopologyConfiguration` bean? | Expected auto-declaration in this example |
| --- | --- | --- | --- | --- |
| `local` | `true` | `true` | Present | Declares when connection opens and admin runs. |
| `local` | `false` | `true` | Absent | No example topology beans for admin to declare. |
| `prod` | `true` | `false` | Absent | Not auto-declared by example config; inspect other admins/code. |
| `prod` | `false` | `false` | Absent | Uses pre-provisioned topology. |
| No active profile | `false` | `false` | Absent | Not auto-declared by example config. |

Important note: having the beans and `RabbitAdmin` does not mean resources appear immediately on the broker. Declaration is normally triggered **when the first connection opens**. To test locally on purpose, invoke `OrderPublisher.publishCreated(...)` from a dev test/endpoint after starting the broker; never add sample publishing to every production startup.

### Environment-by-Environment Practice Steps

1. **Local:** start a dev-only broker, set `SPRING_PROFILES_ACTIVE=local` and connection env vars; verify `dynamic=true`, `declare=true`, start the app, and trigger a test publish. Verify the exchange/queue/binding in the right vhost.
2. **Local with switch off:** set `app.messaging.topology.declare=false`, use a fresh test vhost, and restart. Confirm topology beans are absent from the context and no new resources are created by this config. The consumer may report the missing queue; that is the expected outcome without provisioning.
3. **Production-like staging:** pre-provision the exchange/queue/binding via pipeline or admin tooling; enable the `staging` profile with `dynamic=false` and `declare=false`; run publish/consume and verify no unexpected resources appear.
4. **Permission check:** use publish/consume accounts without broad `configure` permissions. If startup logs declaration errors, trace which admin or declare call issued them rather than immediately granting broader permissions.
5. **Mismatch test:** in an isolated test vhost, intentionally declare a queue name with incompatible attributes and observe `PRECONDITION_FAILED`; use the test to validate your topology change process, avoiding queues with real data.
6. **Deployment inspection:** inspect profile and property values **after merging all config sources** (files, environment variables, command line, config servers, etc.) to catch unexpected overrides.

### Log and Broker Indicators

| Indicator | Interpretation to check | Next action |
| --- | --- | --- |
| `Queue` bean exists, yet queue not visible in Management UI | Connection not opened yet or no declaring admin active. | Inspect `AmqpAdmin` beans, vhost, and connection open timing. |
| Resources appear upon first publish | `RabbitAdmin` triggered on the first connection. | Confirm profile/property/admin behavior matches intent. |
| `ACCESS_REFUSED` on declare | App tried to manage resources beyond granted permissions. | Locate where declare originated and clarify ownership. |
| `PRECONDITION_FAILED` on declare | Existing resource attributes are incompatible. | Compare queue/exchange/arguments against live topology and plan migration. |
| Listener cannot find queue | Topology not provisioned, wrong vhost, or listener started before provisioning. | Ensure resources exist and enforce deployment ordering. |
| Unexpected queue appears in production | Manual admin, another declarable, listener bindings, or wrong-environment job. | Audit admin logs, broker audit trail, effective config, and involved accounts. |

## 10. Key Reminders on Message Safety and Operations

Disabling auto-declaration **does not** by itself guarantee message delivery works correctly. Before running a service in production, provision topology consistent with publishers and consumers: exchange type, routing keys, bindings, queue type (classic/quorum), DLX, TTL, prefetch, and related policies.

- **Publisher confirms** report broker acceptance per confirm semantics; they do not prove a consumer processed the message successfully.
- **Consumer acknowledgements** confirm delivery per listener mode; they do not replace idempotency when messages can be redelivered.
- **Retry/dead-lettering** must be deliberately configured in both the app and broker; they do not work automatically just by using `RabbitTemplate` and `@RabbitListener`.
- **Quorum queues** must be declared compatibly with the broker and cannot replace an existing queue's type via a simple redeclare.
- **Load limits** require combining prefetch, concurrency, worker bounds, and monitoring `ready`/`unacked`; toggling admin on/off is not a load-control tool.
- **Security** requires per-environment secrets, TLS, and user/vhost permissions.

A common production architecture has an infrastructure pipeline declare resources, application services consume/publish against pre-provisioned exchanges/queues, and CI/CD validate the contract between both sides. If an organization deliberately lets a service own its topology, document the resource list, `configure` permissions, migration path, and deployment conditions to prevent multiple services from mutating the same queue.

## 11. Exercises and Self-Assessment Questions

**Exercise 1 — Two operating modes.** Using the Java example in Section 5, run a `local` vhost permitting auto-declare and a pre-provisioned `staging` vhost. Demonstrate that the app uses the exact same `RabbitTemplate` and `@RabbitListener` while only registering `OrderTopologyConfiguration` beans under matching profile/property conditions.

**Exercise 2 — Catching dangerous configs.** Simulate forgetting to activate the profile, or setting only `spring.rabbitmq.dynamic=false` while a custom `RabbitAdmin` bean is defined. Identify exactly which guardrails still hold and which are bypassed.

**Exercise 3 — Ownership design.** One service emits order events and three consuming services each need their own queue. Assign ownership of the exchange, each consumer's queue/binding, which accounts receive `configure` permission, and how to validate the topology contract before production.

**Review questions:**

1. Why does the existence of a Spring `Queue` bean not prove the corresponding queue exists on the broker?
2. How are `@Profile({"local", "test"})` and `@ConditionalOnProperty` combined? Does missing the property activate the example configuration?
3. Does `spring.rabbitmq.dynamic=false` block Java Client `channel.queueDeclare(...)` calls? Why or why not?
4. How do `@RabbitListener(queues = "orders.created.q")` and `@RabbitListener(bindings = @QueueBinding(...))` differ regarding topology ownership?
5. Why can using `@Profile("!prod")` as the sole safeguard lead to mistakes?
6. If you replace a classic queue with a quorum queue while keeping the old name, what error can occur and what is the proper fix?
7. If code enables declaration yet the account lacks `configure` on the vhost, where should the issue be resolved?

**Completion criteria:** implement conditional configuration with profiles and properties, verify `RabbitAdmin` declares resources only in permitted environments, distinguish automatic declaration from external provisioning, and demonstrate production running against pre-provisioned topology with least-privilege permissions. These principles enable safe scaling of Spring Boot and RabbitMQ as you introduce retries, dead-lettering, quorum queues, and reliable messaging patterns.
