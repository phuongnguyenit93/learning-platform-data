# SpEL, Property Placeholders, and Endpoint Identifiers

## 1. Context: How a Listener Knows Which Queue to Read and How It Is Managed

In **SPRING_AMQP**, `@RabbitListener` turns a Java method into a receiver of messages from RabbitMQ. An application can use `RabbitTemplate` to publish events through exchanges, queues, and bindings; the receiving side configures a listener container to read a queue, convert the body, invoke the handler, and manage ACK/NACK, retries, or dead-lettering.

Issues arise when the same application runs across multiple environments:

- Local uses queue `billing.orders.local`, while production uses `billing.orders`.
- A queue is declared as a Spring bean; its name lives in configuration instead of hardcoded strings.
- Operators need to **stop or restart a specific listener** without affecting other listeners.
- Logs, metrics, and operations via `RabbitListenerEndpointRegistry` require **stable endpoint identifiers**.
- Listener attributes such as queue name, concurrency, and auto-startup must come from configuration.

Spring provides three complementary tools:

1. **Property placeholder** — `${...}` syntax: retrieves values from the Spring `Environment` such as `application.yml`, environment variables, or an integrated configuration server.
2. **SpEL (Spring Expression Language)** — `#{...}` syntax: evaluates expressions to access Spring beans, properties, or compute an appropriate value.
3. **Endpoint ID (`@RabbitListener.id`)**: identifies an annotation-driven listener endpoint so the registry can manage its container.

This lesson belongs to the **Declarative Listeners** chapter. After this lesson, you will be able to:

- Accurately distinguish `${...}` from `#{...}` and know when to use each.
- Configure `@RabbitListener(queues = ...)` using external properties or SpEL referencing a `Queue` bean.
- Assign clear, stable, unique `id` values to listener endpoints.
- Use `RabbitListenerEndpointRegistry` to look up, stop, and start listeners by ID.
- Distinguish `queues`, `queuesToDeclare`, and `bindings`, along with the role of `RabbitAdmin`.
- Avoid mistaking annotation expressions for **per-message** dynamic routing.
- Diagnose startup failures, wrong queues/vhosts, duplicate endpoint IDs, binding errors, and consumer failures.

## 2. Distinguishing Property Placeholders and SpEL

### 2.1. Quick Comparison Table

| Criterion | Property Placeholder `${...}` | SpEL `#{...}` |
| --- | --- | --- |
| Typical data source | Spring `Environment` / configuration properties | Spring `BeanFactory`, beans, and expressions |
| Purpose | Inject config values into annotations | Access bean properties or compute values |
| Example | `${app.messaging.billing.queue}` | `#{@billingQueue.name}` |
| Can specify a default? | Yes: `${app.messaging.billing.queue:billing.orders}` | Supports conditional/computed SpEL expressions |
| Resulting queue name | Configured string value | Evaluated return value converted to queue name |
| Evaluation time with `@RabbitListener` | When Spring processes/registers the annotation | When Spring processes/registers the annotation |
| Auto-updates after app starts? | Not by default | Not by default |
| Typical risks | Missing key, typo in property, pointing to wrong queue | Missing bean, bad expression, wrong return type, hidden dependencies |

These two syntaxes are not equivalent. `${...}` is not Java string interpolation in an annotation: Spring must resolve it when creating beans and registering listeners. `#{...}` is not a literal string sent to RabbitMQ; Spring evaluates the expression before the listener container uses the value.

### 2.2. Resolution Flow at Application Startup

```mermaid
flowchart LR
    YAML["application.yml / Environment"] --> P["Resolve placeholder ${...}"]
    BEAN["Spring bean Queue / config"] --> S["Evaluate SpEL #{...}"]
    P --> A["Register @RabbitListener endpoint"]
    S --> A
    A --> R["RabbitListenerEndpointRegistry"]
    R --> C["Listener container"]
    C --> B["RabbitMQ queue"]
```

This is a conceptual diagram: exact resolution timing and internal steps depend on the Spring AMQP version, yet the key point is that **values are resolved when endpoint configuration is processed**, not each time RabbitMQ delivers a message.

If you edit `application.yml` or an environment variable after the container has initialized, you **cannot assume** the listener will drop its old queue and automatically switch to the new one. Runtime changes require container management, subscription updates, or intentional reconfiguration.

## 3. Property Placeholders in `@RabbitListener`

### 3.1. Example Using Queue Names from `application.yml`

```yaml
app:
  messaging:
    billing:
      queue: billing.orders
      listener-id: billing-orders-listener
      concurrency: 2
      auto-startup: true

spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
```

`${RABBITMQ_HOST:localhost}` in YAML is a Spring placeholder for an environment variable with a default of `localhost`. Keys under `app.messaging.*` are examples of **application-defined configuration**, whereas `spring.rabbitmq.*` is Spring Boot's namespace.

A listener:

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {

    @RabbitListener(
            id = "${app.messaging.billing.listener-id}",
            queues = "${app.messaging.billing.queue}",
            concurrency = "${app.messaging.billing.concurrency:2}",
            autoStartup = "${app.messaging.billing.auto-startup:true}")
    public void handleCreated(String orderId) {
        // Simple example; real business processing requires idempotency.
        System.out.println("Process order " + orderId);
    }
}
```

After resolving the configuration above:

- The registered endpoint ID is `billing-orders-listener`.
- The listener subscribes to queue `billing.orders`.
- The `concurrency` attribute requests the corresponding consumer count according to the active container factory.
- `autoStartup=true` lets the container start automatically with the application lifecycle.

**Note:** `concurrency` behaves according to the listener container type. With `SimpleRabbitListenerContainerFactory`, a string like `"2-4"` expresses a concurrent consumer range; `DirectRabbitListenerContainerFactory` structures consumers differently. Using `"2"` is clearer when not targeting a specific factory type and version.

### 3.2. When Should You Use Default Values?

Syntax:

```java
@RabbitListener(
        queues = "${app.messaging.billing.queue:billing.orders}",
        id = "${app.messaging.billing.listener-id:billing-orders-listener}")
```

The outcome still depends on environment config. Defaults speed up local testing, yet **defaulting to production queue names** can be dangerous: if a property key is misspelled in staging, the app might silently connect to an unintended queue. For critical business queues, consider **requiring configuration explicitly** and verifying the vhost and destination before consuming messages.

Example:

```java
@RabbitListener(
        id = "${app.messaging.billing.listener-id}",
        queues = "${app.messaging.billing.queue}")
```

If a required property is missing, the app typically fails during context creation/listener registration, catching misconfigurations early. The exact exception name and timing depend on Spring's placeholder resolution settings.

### 3.3. Multiple Sources for the Same Property

`app.messaging.billing.queue` can come from:

- `application.yml` or a profile file such as `application-prod.yml`.
- Environment variables, normally following Spring Boot's relaxed binding rules for configuration properties.
- A configuration management system or secret store integrated with Spring.
- Test properties supplied by the test framework.

**Precedence** when multiple sources set the same key follows Spring Boot/configuration `PropertySource` ordering. Never assume a file checked into the repository always wins when production containers also inject environment overrides.

## 4. SpEL Referencing a `Queue` Bean

### 4.1. Why Use SpEL When Placeholders Already Exist?

If you declare a queue as a Spring bean, its actual name can be configured centrally inside that bean. Instead of repeating the queue name in the listener, you can reference the bean:

```java
package example.messaging;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingQueueConfig {
    @Bean
    Queue billingQueue(
            @Value("${app.messaging.billing.queue}") String queueName) {
        return QueueBuilder.durable(queueName).build();
    }
}
```

Then, the listener:

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingQueueBeanListener {

    @RabbitListener(
            id = "billing-orders-listener",
            queues = "#{@billingQueue.name}")
    public void handle(String orderId) {
        System.out.println("Billing received: " + orderId);
    }
}
```

`#{@billingQueue.name}` means:

1. `@billingQueue`: look up the Spring bean named `billingQueue`.
2. `.name`: read its `name` property, corresponding to the queue name.
3. Supply the resulting value to the listener's `queues` configuration.

If the queue bean is built with name `billing.orders`, the listener points directly to that queue.

**Only use one of the two example listeners from Section 3 and Section 4 in the same demo app**, since both declare the same endpoint ID. The two approaches illustrate configuration alternatives, not two consumers meant to run simultaneously on the same queue.

### 4.2. When Are SpEL Expressions Useful?

- A `Queue` bean is defined and reused across topology definitions.
- A configuration bean holds validated names for multiple queues.
- Queue names come from appropriate startup logic, such as environment- or tenant-based naming resolved at startup.
- You want to avoid duplicating resource name strings between `@Bean Queue` and `@RabbitListener`.

Example with a lookup bean:

```java
package example.messaging;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component("queueCatalog")
public class QueueCatalog {
    private final String billingName;

    public QueueCatalog(
            @Value("${app.messaging.billing.queue}") String billingName) {
        this.billingName = billingName;
    }

    public String getBillingName() {
        return billingName;
    }
}
```

```java
@RabbitListener(
        id = "billing-orders-listener",
        queues = "#{@queueCatalog.billingName}")
public void handle(String orderId) {
    // Reads from the queue configured in the bean.
}
```

The bean here only returns the **queue name**; it does not create the queue on the broker. If real topology is needed, declare the queue/exchange/binding via `RabbitAdmin`, IaC, or an appropriate management tool.

### 4.3. Avoid Overusing Complex Expressions

SpEL supports full expression syntax, property access, and method calls, yet listener annotations should favor simple, readable values. Avoid:

- Multi-branch logic deciding queues based on continuously changing runtime state.
- Network or database calls inside bean methods invoked by SpEL during startup.
- Non-conventional queue-name expressions that are hard to reproduce across environments.
- Assuming expressions are re-evaluated on **every message**.
- Expressions using untrusted input to drive broker topology.

If you must listen to hundreds of dynamically lifecycled queues, manage containers/endpoint registrations via Spring APIs instead of cramming everything into a single SpEL string.

## 5. Combining Property Placeholders and SpEL

Both mechanisms can appear inside the same annotation, provided you understand the **value source** and **resolution timing**.

Standalone example:

```java
@RabbitListener(
        id = "${app.messaging.billing.listener-id}",
        queues = "#{@billingQueue.name}")
public void handle(String orderId) {
    // ID comes from Environment; queue comes from Spring bean.
}
```

This separation is often clean: the endpoint ID belongs to operational config, while the queue name comes from the topology-declaring bean.

A mixed-syntax expression like:

```java
@RabbitListener(
        queues = "#{'${app.messaging.queue-prefix}' + '.orders'}",
        id = "${app.messaging.billing.listener-id}")
```

can be resolved by Spring during configuration processing, but it is harder to read and more error-prone with quotes/braces. Prefer configuring the **complete name** `app.messaging.billing.queue` or a **dedicated naming bean**. Only mix syntaxes when there is a practical need backed by an integration test on your Spring version.

### 5.1. Distinguishing Config Strings from Java Values

These forms differ:

| Annotation | Meaning |
| --- | --- |
| `queues = "billing.orders"` | Literal string, no resolution needed |
| `queues = "${app.messaging.billing.queue}"` | Queue name from property |
| `queues = "#{@billingQueue.name}"` | Queue name from Spring bean |
| `id = "billing-orders-listener"` | Literal endpoint ID |
| `id = "${app.messaging.billing.listener-id}"` | Endpoint ID from property |
| `queues = "#{T(java.lang.Math).random()}"` | Expression yielding a random value; **unsuitable** for stable queue names |

SpEL may be supported on several other listener attributes, though accepted data types and support depend on the annotation attribute/API. Favor standard `queues`/`id` patterns and check your version's docs before writing complex expressions.

## 6. Endpoint Identifier: What Is `@RabbitListener.id`?

When Spring processes `@RabbitListener`, it creates an endpoint and an associated listener container. **`id` is the endpoint's identifier**, allowing the registry to look up the container and control its lifecycle. It is **not**:

- A RabbitMQ queue name.
- An exchange or routing key.
- An event's message ID.
- A consumer delivery tag.
- A correlation ID for publisher confirms.
- A guarantee of consumer count or message ordering.

```mermaid
flowchart TD
    METHOD["@RabbitListener(id='billing-orders-listener')"] --> END["Listener endpoint"]
    END --> REG["RabbitListenerEndpointRegistry"]
    REG --> CONT["Message listener container"]
    CONT --> Q["billing.orders queue"]
    EX["orders.events exchange"] -->|"orders.created binding"| Q
```

### 6.1. Choosing an Endpoint ID

A good endpoint ID should be:

1. **Unique** within the registry/application context registering the listener.
2. **Stable** across restarts and rollouts of the same role.
3. **Business-meaningful**, such as `billing-orders-created` instead of `listener1`.
4. **Free of secrets or personal data**.
5. **Easy to find in logs, metrics, and runbooks**.
6. **Independent of instance count** when you only need to manage containers **per instance**.

For example, three Billing Service pods can all share endpoint ID `billing-orders-created`. That is valid because they run in **three separate application contexts**. Each pod has its own registry; calling stop via pod A's registry **does not stop** listeners on pods B or C.

### 6.2. Avoid Duplicate IDs Across Two Listeners in the Same App

Anti-example:

```java
@Component
public class DuplicateIds {

    @RabbitListener(id = "billing-handler", queues = "billing.orders")
    public void first(String payload) {}

    @RabbitListener(id = "billing-handler", queues = "billing.refunds")
    public void second(String payload) {}
}
```

Two endpoints with the same `id` risk registration conflicts; depending on the Spring AMQP version, application context startup may fail. **Never reuse an ID to indicate two consumers belong to the same group**. When two endpoints serve distinct functions, give them distinct IDs; to manage a group intentionally, inspect group features or build a registry-control service.

### 6.3. Do Not Confuse `id` with `group`

Some `@RabbitListener` configurations support a `group` attribute to group listener containers. Still, `id` remains the identifier of **one endpoint**; `group` does not merge listeners into a single endpoint or replace unique IDs. How group beans/collections are registered varies across API versions, so check your project's version if you plan to control whole groups.

## 7. `RabbitListenerEndpointRegistry`: Finding and Controlling Containers by ID

Spring AMQP provides `RabbitListenerEndpointRegistry` to access containers created for annotation-driven listener endpoints. They are typically **not registered as standalone Spring beans** the way a manually declared `SimpleMessageListenerContainer` is, so looking them up via the registry is the right approach.

### 7.1. Example: Stopping and Starting a Listener

```java
package example.messaging;

import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ListenerControlService {

    private final RabbitListenerEndpointRegistry registry;

    public ListenerControlService(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public boolean stopBilling() {
        var container = registry.getListenerContainer("billing-orders-listener");
        if (container == null) {
            return false; // Wrong ID or endpoint not registered yet.
        }
        container.stop();
        return true;
    }

    public boolean startBilling() {
        var container = registry.getListenerContainer("billing-orders-listener");
        if (container == null) {
            return false;
        }
        container.start();
        return true;
    }

    public boolean isRunning() {
        var container = registry.getListenerContainer("billing-orders-listener");
        return container != null && container.isRunning();
    }
}
```

This code is only an internal service demonstrating the **lifecycle management API**. In production, never expose `startBilling()/stopBilling()` over a public HTTP endpoint without authentication, authorization, and auditing. Stopping a container may not make in-flight deliveries disappear instantaneously; review the stop/shutdown, acknowledgement, and retry semantics in use.

**Meaning of `start()/stop()`:** controls the corresponding listener container inside the **current application process**. It does not pause the broker queue, alter bindings, or stop consumers on other service instances.

### 7.2. Reading the ID from a Property When Managing the Registry

If the annotation pulls its ID from `${app.messaging.billing.listener-id}`, the control service should read from the **same configuration source** instead of hardcoding the string again:

```java
package example.messaging;

import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class ConfiguredListenerControl {
    private final RabbitListenerEndpointRegistry registry;
    private final String listenerId;

    public ConfiguredListenerControl(
            RabbitListenerEndpointRegistry registry,
            @Value("${app.messaging.billing.listener-id}") String listenerId) {
        this.registry = registry;
        this.listenerId = listenerId;
    }

    public boolean isRunning() {
        var container = registry.getListenerContainer(listenerId);
        return container != null && container.isRunning();
    }
}
```

Avoid letting the listener declaration and control service diverge on IDs. If they read different properties or define conflicting defaults, registry lookup returns `null` even while the container is running.

### 7.3. How Do Stable IDs Help Operations?

- Runbooks can state clearly: "Inspect listener `billing-orders-listener` on pod X."
- Endpoint names can be attached to logs or observability systems **explicitly configured by the app**.
- You can set `autoStartup=false` and start the listener only after dependencies are ready.
- Health/readiness checks can query by ID, though you must inspect both **container running** and broker connectivity/consumer state; a single boolean does not replace end-to-end checks.

**Do not assume** merely setting `id` causes Spring to automatically emit full metrics/traces or register RabbitMQ consumer tags matching that exact ID. Tag naming and meters depend on container factories, Observation/Micrometer, and your version/configuration.

## 8. Distinguishing `queues`, `queuesToDeclare`, and `bindings`

A common mistake is writing `queues = "billing.orders"` and assuming Spring will automatically create the queue, exchange, and binding. These three attributes have distinct meanings.

| `@RabbitListener` Attribute | Purpose | Declaration Responsibility |
| --- | --- | --- |
| `queues` | Specifies **queue names to listen to** | A queue name string alone does not describe exchanges/bindings. Resources must already exist or be managed outside the annotation |
| `queuesToDeclare` | Specifies queues to be declared via `@Queue` | Lets the framework/admin declare the queue; does not describe bindings to a custom exchange |
| `bindings` | Describes `@QueueBinding` combining queue, exchange, and binding key | Framework/admin can declare the corresponding topology if configuration and permissions allow |

### 8.1. Approach A: Topology via `@Bean`, Listener References the Queue Only

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {

    @Bean
    TopicExchange orderEvents(
            @Value("${app.messaging.orders.exchange}") String exchangeName) {
        return new TopicExchange(exchangeName, true, false);
    }

    @Bean
    Queue billingOrdersQueue(
            @Value("${app.messaging.billing.queue}") String queueName) {
        return QueueBuilder.durable(queueName).build();
    }

    @Bean
    Binding billingOrdersBinding(
            @Qualifier("billingOrdersQueue") Queue queue,
            @Qualifier("orderEvents") TopicExchange exchange,
            @Value("${app.messaging.orders.routing-key}") String routingKey) {
        return BindingBuilder.bind(queue).to(exchange).with(routingKey);
    }
}
```

```yaml
app:
  messaging:
    orders:
      exchange: orders.events
      routing-key: orders.created
    billing:
      queue: billing.orders
      listener-id: billing-orders-listener
```

And the listener:

```java
@RabbitListener(
        id = "${app.messaging.billing.listener-id}",
        queues = "#{@billingOrdersQueue.name}")
public void handle(String orderId) {
    // Receives events routed to the corresponding Queue bean.
}
```

**This is a standalone example** replacing the earlier configuration/listener classes—do not copy all of them at once and cause duplicate IDs or conflicting queue declarations. Auto-declaring `RabbitAdmin` (when appropriately configured) uses `Queue`, `Exchange`, and `Binding` beans to create topology. Having the beans does not guarantee the broker accepted the declarations: credentials, vhost, configure permissions, and resource compatibility must still be verified.

### 8.2. Approach B: Declaring Bindings Directly in `@RabbitListener`

When you want topology kept close to the listener:

```java
package example.messaging;

import org.springframework.amqp.core.ExchangeTypes;
import org.springframework.amqp.rabbit.annotation.Exchange;
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.QueueBinding;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AnnotationDefinedBillingListener {

    @RabbitListener(
            id = "${app.messaging.billing.listener-id}",
            bindings = @QueueBinding(
                    value = @Queue(
                            value = "${app.messaging.billing.queue}",
                            durable = "true"),
                    exchange = @Exchange(
                            value = "${app.messaging.orders.exchange}",
                            type = ExchangeTypes.TOPIC,
                            durable = "true"),
                    key = "${app.messaging.orders.routing-key}"))
    public void handle(String orderId) {
        System.out.println("Received order: " + orderId);
    }
}
```

Here `org.springframework.amqp.rabbit.annotation.Queue` is a declaration **annotation**, distinct from the `org.springframework.amqp.core.Queue` class used in `@Bean`. `@QueueBinding` describes the queue, exchange, and routing key.

When copying these examples, pick **Approach A or B** as your single source of topology management to avoid duplicate definitions with conflicting durability, arguments, or exchange types. In production, IaC/policies may serve as the declaration source instead of creating topology from consumers.

### 8.3. Approach C: `queuesToDeclare` Only Creates the Queue

```java
@RabbitListener(
        id = "${app.messaging.billing.listener-id}",
        queuesToDeclare = @Queue(
                value = "${app.messaging.billing.queue}",
                durable = "true"))
public void handle(String body) {
    // Queue is described; still needs an appropriate route/binding if publishing via a custom exchange.
}
```

This snippet **does not automatically bind** the queue to `orders.events` with key `orders.created`. If the producer calls `RabbitTemplate.convertAndSend("orders.events", "orders.created", ...)`, you must create the exchange/binding separately. Never treat "listener started" as proof that events will arrive.

## 9. Complete Combined Example with Publisher and Listener

Choose **Approach A** from Section 8 for topology and a listener accepting `String`. A publisher:

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate template;
    private final String exchangeName;
    private final String routingKey;

    public OrdersPublisher(
            RabbitTemplate template,
            @Value("${app.messaging.orders.exchange}") String exchangeName,
            @Value("${app.messaging.orders.routing-key}") String routingKey) {
        this.template = template;
        this.exchangeName = exchangeName;
        this.routingKey = routingKey;
    }

    public void publish(String orderId) {
        template.convertAndSend(exchangeName, routingKey, orderId);
    }
}
```

A listener with configured ID and queue name:

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersBillingConsumer {

    @RabbitListener(
            id = "${app.messaging.billing.listener-id}",
            queues = "#{@billingOrdersQueue.name}")
    public void receive(String orderId) {
        // Real consumers must check event ID and process idempotently.
        System.out.println("Billing received: " + orderId);
    }
}
```

```mermaid
sequenceDiagram
    participant P as OrdersPublisher
    participant X as orders.events
    participant Q as billing.orders
    participant C as billing-orders-listener
    participant R as RabbitListenerEndpointRegistry
    P->>X: RabbitTemplate.convertAndSend("orders.created", orderId)
    X->>Q: Route via binding
    Q->>C: Delivery
    C->>C: Business handler
    C-->>Q: Container ACK if processing succeeds
    R->>C: Lookup by endpoint ID to start/stop
```

Related concerns:

- **Routing:** the publisher's routing key property must match the binding; the listener ID takes no part in exchange routing.
- **Data conversion:** the payload here is `String`, where the default converter is usually `SimpleMessageConverter`. When using JSON DTOs, align converters and contracts.
- **Publisher confirms/returns:** must be configured separately to know whether the broker ACKed/NACKed or failed to route a message; registering a listener does not enable them.
- **Consumer ACK/NACK:** decided by the listener container based on ack mode. Spring `AUTO` acks after the handler finishes without error; exceptions trigger requeue/reject per policy.
- **Retry/DLX:** require declaring dead-letter exchanges, queues, and error handling to move failed messages to a DLQ; SpEL or IDs do not do this automatically.
- **Transactions:** a listener can invoke a `@Transactional` service, yet an endpoint ID does not create distributed ACID across RabbitMQ and the DB.

## 10. Lifecycle States: `autoStartup`, `start`, `stop`, and Running Multiple Instances

### 10.1. `autoStartup` Is Not a Queue Property

You can configure:

```yaml
app:
  messaging:
    billing:
      auto-startup: false
      listener-id: billing-orders-listener
      queue: billing.orders
```

```java
@RabbitListener(
        id = "${app.messaging.billing.listener-id}",
        queues = "${app.messaging.billing.queue}",
        autoStartup = "${app.messaging.billing.auto-startup:false}")
public void handle(String orderId) {
    // Does not consume automatically when autoStartup=false.
}
```

When a container does not auto-start, **the queue still exists** if declared on the broker; producers can keep sending messages to it and backlog grows. Once dependencies are ready, an operator or the app can invoke `RabbitListenerEndpointRegistry.getListenerContainer(id).start()` under appropriate controls.

This controls the **consumer container**, not whether a RabbitMQ exchange or policy is enabled.

### 10.2. Concurrency and Competition on a Queue

When multiple consumers read from **the same queue**, RabbitMQ distributes deliveries among them as competing consumers. Increasing concurrency improves throughput when handlers are independent enough, without giving each consumer its own copy of every message.

- **One queue, multiple consumers:** consumers split the messages.
- **Multiple queues bound to the same exchange/routing key:** each queue receives a routed copy; ideal for independent functions like Billing and Inventory.
- **Same endpoint ID across three pods:** each pod runs its own container; they still compete on the queue if pointing to the same queue.

If business logic demands strict ordering, inspect publisher ordering, consumer counts, prefetch, redeliveries, and transaction handling. A unique `id` does not guarantee processing order.

### 10.3. Changing Queue Names in Operation

Suppose you change config from `billing.orders` to `billing.orders.v2`. After restarting with the new config:

1. The listener bean/annotation points to the new queue.
2. The new queue and binding must exist with valid arguments.
3. Messages still sitting in the old queue **do not move automatically to the new queue**.
4. Instances running the older version may still consume from the old queue.
5. You need a migration plan: create the new queue/binding, roll out publisher/consumer, drain the backlog, update metrics/alerts, and safely retire old resources.

Never assume refreshing a property automatically switches an already-running listener/container without an explicit lifecycle operation.

## 11. Typical Errors and Diagnostics

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| App fails resolving `${app.messaging.billing.queue}` | Missing property or wrong key name | Check profiles, Environment, and config; consider validating required keys |
| SpEL error: `@billingOrdersQueue` not found | Bean not scanned/imported or bean name differs | Check `@Configuration`/`@Bean`, bean name, and expression |
| SpEL returns the wrong name | Config bean returned wrong queue/vhost or invalid value | Log resolved name at startup; unit test queue bean and annotation |
| Registry returns `null` | Wrong endpoint ID, annotation not registered, or different context | Check actual `@RabbitListener.id`, startup logs, registry, and active profile |
| Duplicate listener endpoint ID | Two annotations use the same ID in one context | Give each endpoint a unique ID or configure explicit groups |
| Listener starts but receives no messages | Publisher routes to wrong exchange/key, missing queue/binding, or wrong vhost | Inspect RabbitMQ bindings, publisher returns, queue metrics, and consumer count |
| Queue missing on listener startup | `queues` only references a name; resource undeclared or admin lacks permissions | Create queue/topology properly; check `RabbitAdmin`/vhost/credentials |
| `PRECONDITION_FAILED` when creating queue | Queue already exists with different durability/arguments | Plan a migration; never delete production queues as a quick fix |
| Listener has an ID, but consumer count is 0 | Container not started, connection failed, missing read permission, or incomplete init | Check `registry.isRunning`, broker logs, connections/channels, and listener logs |
| Changed property, but listener still reads old queue | Expression resolved at endpoint initialization | Reconfigure/restart in a controlled way; do not expect runtime hot-switching |
| Stopped listener on one pod, yet queue still drains | Other instances run their own consumers | Check all service instances and RabbitMQ consumer count |
| Conversion exception before handler | Body/contentType mismatches method parameter | Check `MessageConverter`, headers, error handler, retry, and DLQ |
| Listener loops endlessly on failing message | Unbounded requeue/retry | Design bounded retries, nack/reject, and DLX/DLQ |

**Separate two diagnostics:** (1) is the endpoint registered and its container running? (2) are messages actually routed to the queue by the publisher and processed? `RabbitListenerEndpointRegistry` mainly answers (1); RabbitMQ Management metrics and publisher/consumer telemetry answer (2).

## 12. Testing Endpoint Configuration

### 12.1. Registry Test to Verify Registered ID

In an integration test with a Spring Boot context and matching RabbitMQ config:

```java
package example.messaging;

import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ListenerRegistrationTest {
    @Autowired
    RabbitListenerEndpointRegistry registry;

    @Value("${app.messaging.billing.listener-id}")
    String listenerId;

    @Test
    void endpointRegisteredByConfiguredId() {
        assertNotNull(registry.getListenerContainer(listenerId));
    }
}
```

This test proves **the container is registered under that ID**; it does not prove the queue exists, exchange bindings are right, or end-to-end messaging works. The Spring Boot context may need a local/test RabbitMQ instance if containers auto-start during test boot.

### 12.2. Testing Against Real RabbitMQ

An end-to-end integration test should:

1. Start a local/test broker (e.g., RabbitMQ running in the project's test environment).
2. Use `application-test.yml` to isolate queue/exchange/routing key and listener ID for tests.
3. Boot the context and verify `registry.getListenerContainer(testListenerId) != null`.
4. Confirm the topology has the exact queue and binding on the broker.
5. Call `RabbitTemplate.convertAndSend` with the configured routing key.
6. Wait for the listener to receive and record the event (via latch/test repository) rather than polling instantaneous message counts.
7. Stop the container via the registry, publish another event, and observe backlog accumulating with no other consumers; start it back up and verify processing resumes.
8. Test a misconfigured queue or missing binding **in the lab only**, inspecting logs/returns and error handling.

### 12.3. Fail-Fast Checks for Misconfigured Environments

Cases worth testing:

| Case | Condition | Expected Result |
| --- | --- | --- |
| Missing `app.messaging.billing.queue` | No default | Startup fails with missing config / cannot register listener |
| Wrong bean name in SpEL | `#{@unknownQueue.name}` | Startup fails to resolve expression |
| Two listeners share the same ID | Duplicate `id` in one context | Conflict detected rather than silently mismanaging containers |
| Queue exists without exchange binding | Listener can still subscribe to queue | Publisher events never reach the queue without a matching binding |
| `autoStartup=false` | Endpoint is registered | Registry holds container, initially not running |
| Queue config edited after startup | Container not recreated | Listener is not expected to switch queues automatically |
| One of two pods stopped | One pod stops its container | Remaining pod continues consuming the same queue |

## 13. Checklist for Operable Listener Design

- [ ] Queue/exchange/routing key names have one clear configuration source per environment.
- [ ] `${...}` is used for external properties; `#{...}` only when retrieving values from beans/expressions is truly needed.
- [ ] Avoid convoluted SpEL just to concatenate queue name strings; favor readable beans/config.
- [ ] Every `@RabbitListener` has a unique, stable, meaningful `id`.
- [ ] All code querying `RabbitListenerEndpointRegistry` uses the exact resolved ID.
- [ ] Distinguish `queues` from `queuesToDeclare` and `bindings`; never assume a queue name creates the entire topology.
- [ ] Plan `RabbitAdmin`, configure/read permissions, vhosts, and resource migrations.
- [ ] `autoStartup`, concurrency, prefetch, and ack mode fit consumer capacity.
- [ ] Define when starting/stopping listeners is permitted and secure control APIs.
- [ ] Never equate a running container with messages being routed or processed successfully.
- [ ] Configure publisher confirms/returns, consumer error handling, retries, and DLQs per business needs.
- [ ] Handlers enforce idempotency because messages can redeliver after connection or ACK loss.
- [ ] Emit logs/metrics tagged by listener ID, queue, pod/instance, and broker state.
- [ ] Test profile configurations, endpoint registration, and message flow against real RabbitMQ.

## 14. Self-Assessment Questions

1. How do `queues = "${app.messaging.billing.queue}"` and `queues = "#{@billingQueue.name}"` differ in value source and resolution?
2. If you edit `application.yml` without restarting/reconfiguring the listener, does the listener automatically switch to another queue?
3. Why is a stable endpoint ID useful for `RabbitListenerEndpointRegistry`, runbooks, and observability?
4. An app has two `@RabbitListener(id = "billing-worker")` methods. What is the risk, and how do you fix it?
5. When should you use `queuesToDeclare`, and when should you use `bindings = @QueueBinding(...)`?
6. Why doesn't `queues = "billing.orders"` guarantee exchange `orders.events` has an `orders.created` binding to that queue?
7. The registry returns `null` for an ID: how do you distinguish a wrong property, a missing bean/annotation, and a wrong context?
8. Does `autoStartup=false` delete the queue or stop publishers from sending messages to it?
9. Is the same endpoint ID appearing on three pods necessarily a conflict? Why doesn't `stop()` on one pod stop the other two?
10. If you raise concurrency to 4, does each consumer get a copy of every message in the same queue?
11. A consumer is running normally yet receives no events. Should you inspect the endpoint registry or exchanges/bindings first, and why?
12. When renaming a queue to `billing.orders.v2`, how do you avoid losing backlog remaining in the old queue?

**Key takeaway:** In `@RabbitListener`, **`${...}` reads configuration**, **`#{...}` evaluates SpEL**, and **`id` identifies the endpoint so containers can be managed via `RabbitListenerEndpointRegistry`**. They make listener declarations flexible, consistent, and operable, yet they do not replace exchange/queue/binding topology, publisher confirms/returns, consumer ACK/NACK, retries, dead-lettering, or idempotent processing. Verify both endpoint registration and actual message paths before deploying a Spring AMQP application to production.
