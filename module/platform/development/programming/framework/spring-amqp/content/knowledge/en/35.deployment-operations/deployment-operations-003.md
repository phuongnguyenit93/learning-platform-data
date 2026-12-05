# Starting Topology and Listeners in the Right Order in Spring AMQP

When deploying a new Spring AMQP application, the question is not just **"has the app started?"** but also **"are exchanges, queues, and bindings ready before producers send and consumers receive messages?"**. A Java process can start successfully while listeners have not registered consumers yet, or `RabbitTemplate` may publish to an existing exchange whose messages go unrouted because a binding is missing.

In the **Deployment and Operations** chapter of **SPRING_AMQP**, this lesson focuses on organizing startup ordering across:

1. RabbitMQ infrastructure and virtual hosts/accounts.
2. **Topology:** exchanges, queues, bindings, dead-letter exchanges (DLX), and dead-letter queues (DLQ).
3. **Producer:** `RabbitTemplate` publishing messages by routing key.
4. **Consumer:** listener containers opening connections, registering consumers, and invoking `@RabbitListener`.
5. **Readiness and operations:** admitting traffic only once required preconditions are verified.

Two common strategies are **provisioning topology before deploying the application** or **having Spring AMQP declare topology and then explicitly start listeners**. This lesson explains how `RabbitAdmin` ordering actually works, how to implement both strategies, common startup errors, and scenarios to test against a real RabbitMQ broker.

## 1. Topology Is More Than Just Queues

Consider a service consuming order-creation events to send emails:

```text
Producer RabbitTemplate
    |
    | exchange: orders.events
    | routing key: order.created
    v
Direct exchange (orders.events)
    |
    | binding: order.created
    v
Queue (orders.email)
    |
    v
@RabbitListener (email-worker)

When handling errors without requeue:
orders.email --DLX--> orders.dead --binding--> orders.email.dlq
```

Each component has a distinct role:

| Component | Role | If Missing or Misconfigured |
|---|---|---|
| **Virtual host + user** | Authenticates and scopes connection resources | Connection fails or `ACCESS_REFUSED` |
| **Exchange** | Accepts publishes and decides routing | Publishes can fail due to missing exchange |
| **Queue** | Holds messages for consumers | Consumers cannot subscribe to a non-existent queue |
| **Binding** | Links exchange, routing key, and queue | Publishes may succeed yet no messages reach the queue |
| **DLX + DLQ + binding** | Path for dead-lettered messages | Failed messages may drop from the main flow without appearing in the expected DLQ |
| **Listener container** | Creates consumers, receives deliveries, manages acknowledgments | Queue holds messages while nothing processes them |
| **Publisher confirms/returns** | Tells producers certain publish outcomes | Cannot distinguish failed publishes from unrouted messages |

Never treat creating a queue as completing the entire topology: **a missing binding still leaves the queue empty**. Conversely, creating the right exchange and binding while the listener uses the wrong vhost also prevents the app from receiving messages.

```mermaid
flowchart TD
    B["RabbitMQ broker and credentials ready"]
    E["Exchange and DLX declared"]
    Q["Primary queue and DLQ declared"]
    BI["Primary binding and dead-letter binding"]
    V["Verify topology and permissions"]
    L["Start listener container"]
    R["Report readiness; allow producer/ingress work"]
    B --> E --> Q --> BI --> V --> L --> R
```

This diagram illustrates **operational dependencies**; Spring does not necessarily construct each bean in exact arrow-by-arrow order. Actual declaration mechanics are explained in the following sections.

## 2. How Does Spring AMQP Start Components?

Key classes:

- `CachingConnectionFactory`: provides connections/channels to RabbitMQ, typically opening the physical connection only when first used.
- `RabbitAdmin`: uses a connection factory to declare `Exchange`, `Queue`, and `Binding` beans managed in the Spring context.
- `RabbitListenerEndpointRegistry`: holds listener containers created by `@RabbitListener` and lets you look up/start/stop them by listener id.
- `SimpleMessageListenerContainer` or `DirectMessageListenerContainer`: connects to the broker, opens consumers, and receives messages.
- `RabbitTemplate`: publishes or receives via its API, but **does not guarantee topology exists** when invoked.

### `RabbitAdmin` and Declaration Timing

In typical configurations, `RabbitAdmin` can auto-declare topology when the matching connection first opens; it also supports explicit declaration calls. This mechanism relies on the **connection lifecycle**, not magic like "having `@Bean Queue` means the queue already exists on the broker the moment the Java object is constructed."

Spring instantiating a `Queue` Java bean first does not mean the broker has received a `queue.declare` command. Distinguish these steps:

```text
new Queue("orders.email")       -> only an object exists in ApplicationContext
rabbitAdmin.initialize()        -> instructs admin to run configured declarations
RabbitMQ accepts declaration    -> resource actually exists on the broker
consumer basic.consume          -> listener can now receive deliveries
```

By default, listener containers are also lifecycle components that auto-start on context refresh. Opening a connection to register a consumer can trigger `RabbitAdmin` auto-declaration, but **you should not rely on this side effect to mask missing permissions, misconfiguration, or bad deployment ordering**.

### `@DependsOn` Is Not a Complete Guarantee

`@DependsOn("rabbitAdmin")` only tells Spring to instantiate the target bean first. Because AMQP declarations may happen **later when a connection opens**, this annotation alone does not prove exchanges/queues/bindings exist on the broker before another `ApplicationRunner` publishes.

Similarly, tuning `SmartLifecycle` phases helps order lifecycle bean start/stop, but **does not replace checking real topology state** when the broker or network is unavailable.

## 3. Common Errors When Ordering Is Wrong

| Symptom | Possible Cause | First Check |
|---|---|---|
| Listener fails to start due to missing queue | Queue not provisioned, wrong vhost, `RabbitAdmin` did not run | Queue name and vhost, `configure/read` permissions |
| Publishing to exchange fails | Exchange not created yet or producer uses wrong vhost | Exchange, connection factory, `NOT_FOUND` |
| Publish returns normally but queue stays empty | Wrong binding/routing key; unroutable message | Bindings, `mandatory`/returns |
| `PRECONDITION_FAILED` on queue declare | Queue properties differ from existing queue (durable, arguments, queue type) | Compare app declaration against live topology |
| `ACCESS_REFUSED` | Runtime account lacks declare or consume/publish permissions | User, vhost, configure/write/read |
| App reports "UP" but has zero consumers | Container never started, recovery retrying, or stopped | Container registry, broker consumer count |
| Failed messages do not reach DLQ | Missing DLX/DLQ/binding or incompatible policy | Actual dead-letter topology |
| Multiple instances fail randomly on startup | Concurrent deployments declaring differing properties or migrating topology together | Compare config/topology versions |

**Startup errors cannot be "fixed" by blindly adding infinite retries.** A transient broker outage is recoverable; a mismatched queue type, missing permission, or wrong binding requires fixing configuration, permissions, or migration processes.

## 4. Strategy A: Provision Topology Before Running the Application

This is usually the clearest option for production environments enforcing strict permissions: an infrastructure pipeline creates exchanges, queues, bindings, and DLX/DLQ **before** deploying the application runtime.

```mermaid
flowchart LR
    D["IaC pipeline / topology job"] --> BR["RabbitMQ"]
    BR --> V["Verify topology"]
    V --> A["Deploy application"]
    A --> L["Start @RabbitListener"]
    L --> H["Readiness met"]
```

Recommended sequence:

1. Create environment-specific broker/vhost and users.
2. Run a topology management job using a **provisioning credential** with permissions to declare exchanges, queues, bindings, and policies.
3. Verify exchange types, queue types, durability, arguments, and routing bindings.
4. Deploy the application with a **runtime credential** restricted to publish/consume permissions.
5. Listeners connect and subscribe to pre-existing queues.
6. Readiness admits traffic only after required business preconditions are met.

### Advantages

- Consumers do not need `configure` permissions when topology is pre-created and runtime does not self-declare.
- Provides a clear approval gate for incompatible changes, such as changing queue types.
- Allows running topology migrations prior to rolling deployments.
- Reduces sensitivity to which container happens to open a connection first.

### Things You Still Must Verify

- Did the pipeline actually create **bindings**, not just queues/exchanges?
- Does runtime config target the exact broker, vhost, queue, and routing key?
- Producers may run before listeners start: queues must be durable enough and backed by retention/recovery procedures.
- On broker restart, do durable resources and message persistence policies truly meet durability expectations?
- If someone deletes a queue while the app is running, does the service detect and recover safely?

**External provisioning does not eliminate the need to test against real RabbitMQ.** A pipeline job can succeed while declaring the wrong binding; runtime still needs metrics verifying publish and consumer paths.

### Spring Boot When Topology Is Externally Managed

If you do not want Spring Boot to auto-configure `RabbitAdmin`, disable dynamic AMQP admin support where supported:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: /orders
    username: orders_runtime
    password: ${AMQP_ORDERS_PASSWORD}
    dynamic: false
```

`spring.rabbitmq.dynamic: false` controls Spring Boot's **auto-configuration of `AmqpAdmin`**; it does not "freeze all RabbitMQ changes" or remove `RabbitAdmin` beans declared explicitly by your application. If the app creates its own admin bean, manage its lifecycle and permissions separately.

Real environments require TLS and proper secret management. The `orders_runtime` credential should be granted only `write` on required exchanges and/or `read` on required queues. If producer and consumer are independent services, separate accounts by role.

## 5. Strategy B: Let the App Declare Topology, Then Start Listeners

For smaller projects, test environments, or systems where the application **is permitted to manage topology**, Spring AMQP can declare resources using `RabbitAdmin`.

Still, clearly separate three phases:

1. **Register topology beans** in `ApplicationContext`.
2. **Explicitly declare/verify** them with `RabbitAdmin` and inspect the broker.
3. **Start listener containers** only after phase 2 succeeds; then complete readiness.

### Why Disable Listener Auto-Start in the Example?

If listeners auto-start on context refresh, they can begin connecting/consuming before your custom provisioning step runs. To demonstrate **intentional ordering**, the example uses `factory.setAutoStartup(false)` and then calls `start()` via `RabbitListenerEndpointRegistry`.

**This configuration is not mandatory for every application.** With the default `RabbitAdmin` and stable topology, auto-declaration combined with listener startup is often sufficient. Explicit orchestration shines when you need readiness gating, permission preflighting, or complex topology migrations.

## 6. Complete Example: Topology with Exchange, Queue, and DLQ

The code below targets **Spring Boot 3.x, Java 17+, Spring AMQP**. Place each `public class` in its correspondingly named Java file within the same package; configuration beans share a single `ConnectionFactory`.

Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

### 6.1. Declaring the Full Topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarable;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.email";
    public static final String ROUTING_KEY = "order.created";

    public static final String DEAD_EXCHANGE = "orders.dead";
    public static final String DEAD_QUEUE = "orders.email.dlq";
    public static final String DEAD_KEY = "order.failed";

    @Bean
    public Declarables ordersDeclarables() {
        DirectExchange exchange = new DirectExchange(EXCHANGE);
        DirectExchange deadExchange = new DirectExchange(DEAD_EXCHANGE);

        Queue queue = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
        Queue deadQueue = QueueBuilder.durable(DEAD_QUEUE).build();

        Binding incoming = BindingBuilder.bind(queue)
                .to(exchange).with(ROUTING_KEY);
        Binding deadLetter = BindingBuilder.bind(deadQueue)
                .to(deadExchange).with(DEAD_KEY);

        // Only the designated admin should declare these resources.
        Declarable[] resources = {
                exchange, deadExchange, queue, deadQueue,
                incoming, deadLetter
        };
        for (Declarable resource : resources) {
            resource.setAdminsThatShouldDeclare("ordersRabbitAdmin");
        }
        return new Declarables(resources);
    }
}
```

This example uses durable queues and declares DLX/DLQ so rejected messages have a failure destination. This is an **illustrative topology**, not a universal production default: systems needing quorum queues, different queue types, dead-letter policies, retention, or delivery limits require dedicated design.

**Core takeaway:** create all **exchanges, queues, bindings**, and error topology before starting listeners. Without `incoming`, producers may publish to the exchange while workers receive nothing. Without `deadLetter`, dead-lettered messages will not appear in the intended DLQ.

### 6.2. A `RabbitAdmin` Owning the Topology

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersAdminConfiguration {

    @Bean("ordersRabbitAdmin")
    public RabbitAdmin ordersRabbitAdmin(ConnectionFactory cf) {
        RabbitAdmin admin = new RabbitAdmin(cf);

        // Declare only resources explicitly assigned to ordersRabbitAdmin.
        admin.setExplicitDeclarationsOnly(true);

        // In this example, explicitly initialize during orchestration.
        admin.setAutoStartup(false);
        return admin;
    }
}
```

`setExplicitDeclarationsOnly(true)` prevents the admin from declaring resources not explicitly tagged for it. Calling `setAdminsThatShouldDeclare("ordersRabbitAdmin")` in Section 6.1 binds each declarable to the intended admin.

In this example, the `ConnectionFactory` credential must hold **`configure` permission** along with permissions needed to declare bindings. If runtime uses an account with only read/write access, `RabbitAdmin.initialize()` cannot create topology with that same account. When strict separation of privileges is desired, prefer **Strategy A** or configure a dedicated provisioning connection/identity.

### 6.3. Preventing Listeners from Auto-Starting Before Topology Is Ready

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class OrdersListenerConfiguration {

    @Bean("ordersListenerFactory")
    public SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setAutoStartup(false);
        factory.setMissingQueuesFatal(true);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

In `AUTO` acknowledgment mode, the container acknowledges deliveries once the listener completes normally under its policy. If processing fails and `defaultRequeueRejected=false`, the message can be rejected without requeuing and routed to the DLX if properly configured.

`missingQueuesFatal=true` expresses that **missing queues at startup are fatal**, though exact startup/recovery error handling depends on version, container type, and related parameters. Do not treat it as a check for all bindings, DLXs, or business readiness.

### 6.4. Business Listener and Producer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersEmailListener {

    @RabbitListener(
            id = "orders-email-consumer",
            queues = OrdersTopology.QUEUE,
            containerFactory = "ordersListenerFactory")
    public void onOrderCreated(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is blank");
        }

        // Demo: replace with email sending logic deduplicated by eventId.
        System.out.println("OrderCreated event: " + eventId);
    }
}
```

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrdersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId) {
        rabbitTemplate.convertAndSend(
                OrdersTopology.EXCHANGE,
                OrdersTopology.ROUTING_KEY,
                eventId);
    }
}
```

Note that `RabbitTemplate` **does not require a running listener** to publish. However, if the exchange does not exist yet, publishing may fail; if the binding is wrong, the broker may not route messages to the queue. In deployment, HTTP/scheduler flows should not begin emitting messages merely because `OrdersPublisher`'s constructor ran.

## 7. Orchestration: Declare, Verify, Then Start Listeners

With these beans in place, an `ApplicationRunner` can orchestrate startup after the Spring context registers listener endpoints and before Spring Boot's lifecycle considers the app ready.

```java
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersStartupCoordinator {

    @Bean
    ApplicationRunner prepareTopologyAndStartListener(
            @Qualifier("ordersRabbitAdmin") RabbitAdmin admin,
            RabbitTemplate rabbitTemplate,
            RabbitListenerEndpointRegistry registry) {

        return args -> {
            // Phase 1: ask admin to declare assigned Declarables.
            admin.initialize();

            // Phase 2: check minimal resources via AMQP passive declare.
            // Do not redeclare or alter properties in the check phase.
            rabbitTemplate.execute(channel -> {
                channel.exchangeDeclarePassive(OrdersTopology.EXCHANGE);
                channel.exchangeDeclarePassive(OrdersTopology.DEAD_EXCHANGE);
                channel.queueDeclarePassive(OrdersTopology.QUEUE);
                channel.queueDeclarePassive(OrdersTopology.DEAD_QUEUE);
                return null;
            });

            // Phase 3: only now start receiving deliveries.
            MessageListenerContainer container =
                    registry.getListenerContainer("orders-email-consumer");
            if (container == null) {
                throw new IllegalStateException(
                        "Missing listener orders-email-consumer");
            }
            container.start();
        };
    }
}
```

For a local test application, you might configure:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

`guest/guest` is strictly for local RabbitMQ defaults; production requires dedicated credentials, TLS, and a proper virtual host. The `ApplicationRunner` above **does not have infinite retries**: if the broker is down, declaration or verification fails and startup aborts. This is an intentional *fail-fast* design; environments tolerating temporary outages need bounded retries, alerting, or external orchestration.

### What This Code Guarantees—and What It Does Not

- `RabbitAdmin.initialize()` requests declaration of declarables managed by this admin.
- `exchangeDeclarePassive(...)` and `queueDeclarePassive(...)` verify the broker sees those exchanges/queues. If a resource is missing, passive declaration raises a channel exception; startup should treat this as an error.
- **Passive declaration does not validate all bindings/routing keys or every resource parameter.** To verify bindings, use publish/returns tests, the Management API, or a topology validator with appropriate permissions.
- `container.start()` asks the listener container to begin running; **upon return it is not a guarantee that the broker has already registered consumers and the listener is actively processing**. Monitor broker/consumer status, health/readiness, and startup telemetry.
- An independent producer in another service may begin publishing before this startup coordinator finishes. Service boundaries must be protected by deployment pipelines and durable topology.

Never add `Thread.sleep(...)` to "wait for topology" for a guessed duration. A fixed sleep does not prove the broker accepted the required resources.

## 8. Distinguishing Bean Lifecycle, Container Lifecycle, and Readiness

These three states **are not equivalent**:

| Condition | What It Means | What It Does Not Prove |
|---|---|---|
| Spring `ApplicationContext` refreshed | Java beans constructed and lifecycle invoked | RabbitMQ resources/bindings exist |
| `MessageListenerContainer.isRunning()` | Container is running per framework lifecycle | Broker has expected consumers or messages are succeeding |
| Broker reports `consumer_count` on queue | Consumers are registered at sample time | Downstream business dependencies are healthy and succeeding |

For instance, a listener can register a consumer successfully while the service's database has lost connectivity. RabbitMQ sees a consumer, yet every message fails, retries, or lands in the DLQ. Business-appropriate readiness should account for mandatory dependencies too.

### Spring Boot / Kubernetes Readiness

With Spring Boot Actuator, you can expose health/readiness probes and add conditions for AMQP dependencies:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

In Kubernetes, configure the readiness probe to hit the appropriate readiness endpoint (commonly `/actuator/health/readiness` under default Actuator paths). **Always verify the actual endpoint and application security policy.**

Readiness criteria may include:

- Required provisioning/verification has completed.
- Critical listeners have started and the broker shows consumers registered on the right vhost/queue.
- Mandatory dependencies (such as the database) are healthy.
- The service is not intentionally paused from receiving messages.

Do not tie liveness directly to brief broker outages and continuously restart every pod. **Liveness** answers "is this process still capable of operating?", while **readiness** answers "can it accept work right now?". Temporary broker disconnects should be handled via recovery/backoff rather than assuming the Java process is broken.

Note that `ApplicationRunner` executes during startup before Spring Boot's application-ready event, though the web server socket may already be open. In ingress-fronted systems, ensure **load balancers honor the readiness probe**, and protect schedulers/background producers from firing prematurely.

## 9. Listener Startup When the Broker Is Missing or Unavailable

Containers provide mechanisms for missing queues and connection recovery; choose policies matching your deployment goals:

| Policy | Consequence | When to Use |
|---|---|---|
| **Fail fast** on missing queue/topology | Startup fails clearly, exposing bad deployments | Queues must be provisioned accurately before runtime |
| Retry connect with capped BackOff | Smooths retry rate, self-heals after brief outages | Broker may be briefly offline |
| Long-term retry with alerting | App does not give up during extended outages | Self-healing required with thorough monitoring |
| Keep listener stopped and start after verify | Explicit topology → consumer orchestration | Startup gates or provisioning workflows exist |

Relevant `SimpleMessageListenerContainer` settings include:

- `missingQueuesFatal`: whether missing queues at startup are treated as fatal.
- `autoDeclare`: supports redeclaration when a matching `AmqpAdmin` is present.
- `recoveryInterval` or `recoveryBackOff`: delay between consumer recovery attempts after non-fatal errors.
- `mismatchedQueuesFatal`: option to fail on mismatched queue declarations if supported by your version/setup.
- Retry settings for queue declaration/consumption and authentication failures: read error messages carefully and understand each property's **actual scope**.

Not every error can be solved by a reconnect loop. If the queue name or queue type is wrong, **fix the topology or deployment**.

### Example of a Precondition Error That Cannot Be "Retried Away"

Suppose `orders.email` is a quorum queue, while new code attempts to declare the same name as a classic queue with a different `x-queue-type`. RabbitMQ can return `PRECONDITION_FAILED` due to incompatible attributes. Enabling more retries will not convert an existing queue into another type.

Changing queue types requires a dedicated migration plan: create a new queue, switch bindings/cut over, drain existing data, check DLX, and plan rollback. Never delete a populated queue for a "quick fix" without a message preservation plan.

## 10. Starting Producers at the Right Time

For producers, distinguish three levels:

1. **`RabbitTemplate` bean exists:** only means the code has an API to send.
2. **Broker accepts publishes:** verified via publisher confirms and connection error handling.
3. **Messages reach a destination:** verified via bindings, `mandatory`/returned messages, or an appropriate probe.

Example of premature production publishing:

```text
T0  Producer pod starts, creates RabbitTemplate
T1  Producer publishes orders.events / order.created
T2  Exchange does not exist -> publish fails, or binding missing
T3  Topology job later declares exchange, queue, and binding
T4  Consumer starts running
```

At T3, creating topology **does not replay an earlier failed publish**. When you must guarantee no lost events during producer crashes or broker outages, use a **transactional outbox**, publisher confirmations, and bounded retries/reconciliation; do not rely on listener connection recovery to resend producer messages.

### Producer Readiness Differs from Consumer Readiness

A producer service may not run any listeners, so its readiness cannot rely on its own `consumer_count`. Check AMQP target reachability, connectivity, outbox status, and relevant dependencies; never emit **probe messages with real business side effects** in production just to check health.

If using a publish probe to verify bindings, use a dedicated test exchange/queue or a clearly distinguished no-op event with TTL/cleanup that never triggers payments, emails, or external systems.

## 11. Multiple Replicas and Rolling Deployments

When 10 pods boot simultaneously, all 10 open connections and multiple instances may attempt to declare topology concurrently:

```mermaid
flowchart TB
    P1["Pod v1"]
    P2["Pod v1"]
    P3["Pod v2"]
    R["RabbitMQ"]
    P1 -->|"declare orders.email"| R
    P2 -->|"declare orders.email"| R
    P3 -->|"declare orders.email with new args"| R
```

Declaring the same resource with **compatible, identical** properties is normally idempotent. However, if v1 and v2 pods specify differing arguments—such as changing queue type, durability, or DLX arguments—it can trigger `PRECONDITION_FAILED`. This is why topology migrations must be executed **controllably prior to rollout**, rather than letting multiple revisions mutate a shared queue under conflicting assumptions.

### Safe Rollout Sequence

1. Prepare a topology version **backward-compatible** with both old and new producers/consumers.
2. Apply topology changes first; verify exchanges, queues, bindings, and permissions.
3. Deploy new consumers able to handle both old and new formats if evolving schemas.
4. Update producers to emit the new format/routing once consumers are ready.
5. Monitor ready/unacked counts, DLQ, retries, confirms, and latency.
6. Remove old topology only after backlogs drain and a rollback/replay plan exists.

This follows an **expand → migrate → contract** pattern. In some domains, producer/consumer deployment order may vary, but the rule remains: **coexisting versions must be compatible**.

### Graceful Shutdown Is Also Part of Ordering

When a pod terminates, it should:

- Stop admitting new traffic and pause producers/schedulers per application policy.
- Stop listener containers cleanly, waiting within shutdown limits for in-flight work to finish.
- Allow containers to ack successfully processed deliveries; unacked deliveries when connections close may be redelivered by the broker.
- Size `terminationGracePeriodSeconds` to fit message processing times and app shutdown; never assume every task always finishes before SIGKILL.
- Keep logic **idempotent**, because connection loss or termination between business commit and ack can still cause redelivery.

Never automatically call `purgeQueue()` on startup or shutdown to "clear backlog" in production. Purging deletes waiting ready messages and is not a valid topology synchronization step.

## 12. Deploying Across Multiple Brokers or Vhosts

One service may connect to multiple brokers/vhosts: tenant A uses RabbitMQ A, tenant B uses RabbitMQ B. In that case, **each `RabbitAdmin` must bind to its matching `ConnectionFactory`**, and listener factories must also use the corresponding connection factory/vhost.

Architectural example:

```text
alphaConnectionFactory -> alphaRabbitAdmin -> alphaTopology
                       -> alphaListenerFactory -> alphaListener

betaConnectionFactory  -> betaRabbitAdmin  -> betaTopology
                       -> betaListenerFactory  -> betaListener
```

Critical safeguards:

- Use explicit `@Qualifier` annotations to avoid injecting the wrong connection factory when multiple beans share the type.
- Set `setAdminsThatShouldDeclare(...)` and `setExplicitDeclarationsOnly(true)` so admin A never declares resources belonging exclusively to broker B.
- Verify topology and consumers **per vhost**, because identical queue names on two vhosts are separate resources.
- Prevent a transient fault on broker B from making the startup coordinator invoke A's `RabbitTemplate` to send B's messages.
- If using a single readiness check for a multi-tenant service, explicitly decide whether losing one broker makes the service **completely unready** or only halts requests for that tenant.

Whole-service vs. per-tenant readiness depends on API architecture and SLOs. There is no single answer valid for all systems.

## 13. Observing Startup via Metrics and Logs

To separate topology declaration faults from listener processing errors, observe each phase:

| Signal | Meaning | What to Alert On |
|---|---|---|
| Topology provisioning job status | Whether exchanges/queues/bindings were declared as planned | Job failed, topology drift |
| Connection/permission errors | Unable to connect or lacking permissions | `ACCESS_REFUSED`, TLS/authentication failures |
| Channel protocol exceptions | Missing or mismatched resource config | `NOT_FOUND`, `PRECONDITION_FAILED` |
| Listener container start/error events | Whether containers can start/recover | Listener stopped, repeated restarts |
| RabbitMQ `consumer_count` | Broker has active consumers registered | 0 consumers while app should be processing |
| Queue `messages_ready` / `messages_unacknowledged` | Backlog / in-flight messages | Growing backlog, stuck unacked, lost consumers |
| Publish confirms `ack/nack` + returns | Publish and routing outcomes | Nacks, unrouted returns, slow confirms |
| DLQ depth/redelivery | Processing failures after consumer startup | Poison messages, retry storms |
| JVM readiness and downstream health | Whether process can actually perform work | Unhealthy DB/external APIs |

Logs should record **operational broker name, vhost, exchange/queue, listener id, and error cause**, while **excluding** passwords, tokens, and sensitive payloads. With multiple replicas, attach release version/instance ID to pinpoint which revision is declaring incompatible topology.

### Do Not Use "Application started" as the Sole Indicator

A Spring Boot log line saying:

```text
Started OrdersApplication in 3.2 seconds
```

does not prove queues exist or consumers are working. To confirm operational health, inspect readiness and RabbitMQ Management metrics; if a listener repeatedly fails on malformed payloads, consumers may stay registered while every delivery errors out.

## 14. Startup Failure Runbook

Follow the dependency chain so you do not fix the wrong layer:

1. **Check broker endpoint:** Is RabbitMQ reachable, DNS/TLS/port accurate, and network traffic allowed?
2. **Verify vhost/account:** Are vhost name, user, and `configure`/`write`/`read` permissions accurate?
3. **Compare exchanges/queues:** Do resources exist, and are durability/type/arguments compatible with the app version?
4. **Verify bindings:** Are routing keys, exchange types, DLX/DLQ, and failure bindings configured correctly?
5. **Inspect `RabbitAdmin`:** Auto-startup or manual initialize, bound to the right factory, and resources tagged for the right admin?
6. **Inspect listener registry:** Does `@RabbitListener` have the right id/queue/factory, is the container running, and does the broker show consumers?
7. **Inspect producer:** Are publishes broker-confirmed, returned as unroutable, or needing outbox retries?
8. **Inspect error path:** Do listener exceptions retry/requeue sensibly, do failed messages reach the DLQ, and do alerts fire?
9. **Only after identifying root cause**, perform a controlled restart or redeploy; never delete queues or grant blanket admin permissions as a workaround.

Example diagnostic commands from a host with administrative privileges:

```bash
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p /orders
rabbitmqctl list_queues -p /orders \
    name durable messages_ready messages_unacknowledged consumers
```

Exact commands vary by RabbitMQ version and management backend; always match output against the actual vhost and broker your application uses.

## 15. Testing Startup Ordering Against Real RabbitMQ

Unit tests calling `OrdersEmailListener.onOrderCreated(...)` directly do not test `RabbitAdmin` declarations or container startup. `TestRabbitTemplate` likewise does not simulate broker exchanges/bindings, permissions, or networking. For **startup ordering**, write integration tests against real RabbitMQ (e.g., Testcontainers) with full lifecycle control.

| Scenario | Expected Outcome |
|---|---|
| Broker ready, topology absent, admin permitted | Initialize declares resources before listeners start |
| Broker down at startup in fail-fast mode | Startup fails clearly and never reports ready |
| Broker down in capped BackOff retry mode | Bounded retry cadence, alerts emitted, listeners recover when broker returns |
| Exchange/queue present but binding missing | Topology check or publish probe catches unroutable messages |
| User lacks `configure` while app runs initialize | Clear permission error; listener does not silently start and ignore failure |
| Runtime relies on external provisioning | No `configure` required; uses only consume/publish permissions |
| Queue exists with differing type/arguments | Detects `PRECONDITION_FAILED` or drift without deleting data |
| Two replicas declare identical topology | Succeeds cleanly when declarations are compatible |
| Two revisions declare differing args | Conflict caught pre-rollout and handled via migration |
| Restart consumer while queue has backlog | Consumer resumes processing; throughput/lag monitored |
| Pod shuts down between processing and ack | Message may redeliver; idempotency preserves single side effect |
| Wrong broker/vhost or user lacks read | Listener fails to register; readiness and alerts catch it |
| Missing DLX/DLQ declaration | Failure-path test reveals failed messages do not reach expected DLQ |

### Example Testcontainers Skeleton

The template below only starts a broker for integration testing. You must add real assertions for exchanges/queues/bindings and container lifecycles in a test running with the Spring context.

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrdersStartupIntegrationTest {

    @Container
    static RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:3.13-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Test
    void topologyAndListenerMustBeVerified() {
        // 1. Assert queues/exchanges exist after startup coordinator runs.
        // 2. Publish via production exchange + routing key.
        // 3. Await listener processing using latch/Awaitility with timeout.
        // 4. Verify failure cases and DLQ against the real broker.
    }
}
```

**This is a skeleton, not a complete test suite with assertions.** When using `@SpringBootTest`, verify the test context actually loads these configurations without inadvertently executing another environment's initializer. Testcontainers requires a container runtime; pin image versions matching production and vendor support, and do not assume every CI runner provides Docker.

## 16. Safe Deployment Checklist

Before rollout:

- [ ] Vhosts, accounts, and provisioning/runtime permissions are properly created.
- [ ] Exchanges, queues, bindings, and DLX/DLQ are declared under a version-controlled topology.
- [ ] Incompatible queue type/argument changes have a migration plan without ad-hoc queue deletion.
- [ ] `RabbitAdmin` binds to the right connection factory and does not cross-declare resources.
- [ ] Clear strategy chosen: **pre-provision** or **app declares then starts listeners**.
- [ ] Listeners specify exact queues/factories/ids; startup/recovery tested with broker offline.
- [ ] Producers implement publisher confirms/returns and outbox/retries where reliability requires.
- [ ] Consumers implement acknowledgments, retries, DLQ, and idempotency.
- [ ] Readiness/alerting reflect real operational state, not merely process "UP."
- [ ] Rolling deploys, rollbacks, and graceful shutdowns tested on real RabbitMQ.

### Self-Check Questions

1. Why doesn't creating a `@Bean Queue` prove the queue exists on the broker?
2. Does `@DependsOn("rabbitAdmin")` guarantee bindings are declared before a producer publishes? Why or why not?
3. How does `RabbitAdmin.initialize()` differ from `RabbitListenerEndpointRegistry.getListenerContainer(...).start()`?
4. Why is passively declaring queues/exchanges insufficient to validate the entire topology?
5. When should you provision topology externally instead of granting `configure` permission to every runtime?
6. If a Spring Boot pod has a listener container reporting `isRunning()`, is the broker guaranteed to have an active consumer?
7. When changing queue types or arguments across rolling versions, why can't retries fix `PRECONDITION_FAILED`?
8. Why can publishing before a binding exists lose messages even if the listener later starts successfully?
9. If a pod dies after a DB update but before acking, what else must the system have besides startup ordering?

**Key takeaway:** **topology and permissions must be valid before listeners are considered ready**. In Spring AMQP, `RabbitAdmin` manages exchange/queue/binding declarations while listener containers manage consumer registration and acknowledgments. Pick a clear deployment strategy, verify resources and routing on a real broker, orchestrate startup/readiness deliberately, and monitor publisher confirms, queue backlogs, retries, DLQs, and idempotency. Proper startup ordering is necessary for reliable async systems, though it does not replace delivery guarantees at later stages.
