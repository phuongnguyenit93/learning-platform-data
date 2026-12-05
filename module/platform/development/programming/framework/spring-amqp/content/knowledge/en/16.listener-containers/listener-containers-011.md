# Missing Queues, Queue Property Mismatches, and Container Stop Policies

In the **Listener container** chapter of **SPRING_AMQP**, a **@RabbitListener** method does not itself manage connections, consumers, queue discovery, or recovery when RabbitMQ encounters errors. Most of that work is performed by the **message listener container**. The container starts, checks queues, creates consumers, receives messages, sends ACK/NACK, and attempts recovery when connections drop.

A very common operational scenario is when the application runs cleanly, yet **the queue has not been created yet**, or a queue already exists on the broker with **different properties** than defined in code. The question then is not merely "how do we silence the 404/406 error?", but **should the container keep waiting, stop the consumer, or fail application startup?**

This lesson teaches how to diagnose missing queues and inequivalent queue errors, distinguish **RabbitAdmin declaring resources** from the **container consuming resources**, choose between **missingQueuesFatal**, **mismatchedQueuesFatal**, **autoDeclare**, and **autoStartup**, and build safe verification and recovery workflows. These concepts support handling `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings, ACK, retries, dead-lettering, and monitoring in reliable asynchronous flows.

> **Key point to remember:** **missingQueuesFatal=true** does not mean "if any single queue is missing, every container always stops"; in a multi-queue setup, having at least one usable queue changes behavior. Likewise, **mismatchedQueuesFatal=false** **does not** make RabbitMQ accept a queue with wrong properties. The two flags govern different situations.

## 1. What Does a Listener Container Do?

~~~mermaid
flowchart LR
    A["Spring application<br/>@RabbitListener"] --> C["Listener container"]
    C -->|"Open connection/channel"| B["RabbitMQ"]
    C -->|"Passive queue checks"| Q[("Queue")]
    C -->|"basic.consume"| Q
    Q -->|"Deliveries"| C
    C -->|"Invoke handler"| L["Business logic"]
    L -->|"Success/error"| C
    C -->|"ACK/NACK per policy"| B
    R["RabbitAdmin"] -.->|"Active declare<br/>when configured"| Q
~~~

The container provides functions such as:

- Managing the **start/stop** lifecycle, creating consumers and associated threads.
- Verifying availability of configured queues and registering **basic.consume**.
- Invoking **@RabbitListener** handlers when messages arrive.
- Managing **ACK**, **prefetch**, concurrency, and retry/requeue per configuration.
- Attempting consumer recovery after **non-fatal** errors.
- Emitting **application events** for operational monitoring.

**`RabbitAdmin` and the listener container do not have the same role.** `RabbitAdmin` declares exchanges, queues, and bindings; the listener container attaches to queues and receives messages. However, the container can **ask `RabbitAdmin` to redeclare resources** when it detects missing queues, depending on `autoDeclare` settings and available AMQP beans.

### 1.1. Two Common Container Types

| Characteristic | SimpleMessageListenerContainer (SMLC) | DirectMessageListenerContainer (DMLC) |
|---|---|---|
| How listener is invoked | Hands deliveries from RabbitMQ client to Spring consumer threads | Invokes listener closer to RabbitMQ client threads |
| Concurrency | **concurrentConsumers**, **maxConcurrentConsumers** | **consumersPerQueue** |
| Multiple queues | One SMLC consumer can serve multiple queues | Consumers are organized per individual queue |
| Changing queue list at runtime | May need to recreate affected consumers | Can update target queue's consumers with minimal impact on other queues |
| Recovery after consumer failure | **recoveryInterval/recoveryBackOff** | Monitored and recovered via **monitorInterval** |
| Queue mismatch checks | Supports `mismatchedQueuesFatal` | Supports `mismatchedQueuesFatal` |

Spring Boot commonly creates a **SimpleRabbitListenerContainerFactory** automatically if no custom factory is specified. You can switch to the direct container via **spring.rabbitmq.listener.type=direct**. Check exact option names and behaviors against your project's Spring Boot / Spring AMQP version.

## 2. What Error Is a Missing Queue?

A listener might declare:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TaskConsumer {
    @RabbitListener(queues = "orders.tasks.q")
    public void handle(String jobId) {
        System.out.println("Processing job " + jobId);
    }
}
~~~

If **orders.tasks.q** does not exist in the connection's vhost, the consumer cannot subscribe to receive messages from that queue.

A broker log may contain a message like:

~~~text
NOT_FOUND - no queue 'orders.tasks.q' in vhost 'app_dev'
reply-code=404
channel.close
~~~

At the protocol level, a **passive queue declare** on a nonexistent queue triggers **404 NOT_FOUND** and the broker closes the active **channel**. This differs from receiving a message and failing to process it.

Common causes:

1. The provisioning pipeline has not created the queue or binding yet.
2. The app is connecting to the wrong **virtual host**, host, or RabbitMQ cluster.
3. Queue name typo, case mismatch, or wrong environment profile.
4. An auto-delete or expiring queue vanished after a period with zero consumers.
5. The queue was deleted via admin tooling or during a rollout/migration.
6. The consumer only names the queue without permissions or an auto-creation mechanism for that resource.

**Not seeing messages arrive at a listener does not always mean the queue is missing.** If the queue exists yet producers use the wrong exchange/routing key, messages will not be routed. If the queue holds messages yet consumers receive none, check consumer count, read permissions, ACKs, and container state.

### 2.1. Missing Queue vs. Unreachable Broker

| Incident | Typical symptom | Verification step |
|---|---|---|
| **Queue does not exist** | 404 NOT_FOUND on passive declare; queue absent in vhost | Queue name, vhost, provisioning |
| **Broker unavailable** | Connection refused, timeout, DNS/TLS failure | Host/port, network, TLS, broker readiness |
| **Wrong credentials / permissions** | ACCESS_REFUSED or authentication failure | Username, vhost permissions |
| **Exclusive queue occupied** | RESOURCE_LOCKED / exclusive consumer conflict | Owning connection/consumer |
| **Queue exists without binding** | Consumer runs yet receives no new messages | Exchange, routing key, binding |
| **Queue has messages yet consumers stopped** | Ready climbs, Consumers = 0 | Lifecycle, container events, logs |

Do not merely lengthen wait times or enable infinite retries to "cure" a wrong vhost or missing permissions.

## 3. Queue Property Mismatches: Why Does RabbitMQ Return 406?

Suppose RabbitMQ already has the queue:

~~~text
Queue: orders.tasks.q
durable: true
exclusive: false
autoDelete: false
x-queue-type: classic
x-message-ttl: 60000
~~~

A new application release actively declares the same name with:

~~~text
Queue: orders.tasks.q
durable: false
x-message-ttl: 30000
~~~

RabbitMQ does not silently alter an existing queue to match the new definition. The broker closes the declaring channel with:

~~~text
PRECONDITION_FAILED - inequivalent arg 'durable'
for queue 'orders.tasks.q' in vhost 'app_dev'
reply-code=406
~~~

Depending on the mismatch, the error message names **x-message-ttl**, **x-queue-type**, **auto-delete**, or another argument.

### 3.1. Properties Worth Comparing

| Property | Example | Note |
|---|---|---|
| **durable** | true / false | Cannot be altered arbitrarily by redeclaring |
| **exclusive** | true / false | Tied to connection ownership and queue lifecycle |
| **autoDelete** | true / false | May be deleted by broker when qualifying consumers disconnect |
| **x-queue-type** | classic / quorum | Cannot convert classic to quorum by redeclaring the same name |
| **x-max-priority** | 4 / 8 | Configured when creating classic priority queues |
| **x-message-ttl** | 60000 | Can involve policies/arguments; check actual config source |
| **x-dead-letter-exchange** | tasks.dlx | Affects retry/DLQ; verify topology |
| **x-max-length** | 10000 | Can be managed by policy or argument |

Not every argument follows identical equivalence rules across RabbitMQ versions. **Read the exact reply-text of the 406 error** and compare the broker's actual definition, policies/operator policies, and Java beans. Never assume editing `application.yml` automatically updates an existing queue.

### 3.2. Passive Declare Does Not Validate All Properties

**queueDeclarePassive(name)** only confirms the queue exists and returns current counts such as Ready/consumers. It **does not fully validate** `durable`, `autoDelete`, `x-dead-letter-exchange`, or arguments.

**Active declare** performs equivalence checks and can return 406. Therefore, if you want to **fail-fast when topology disagrees**, you need an appropriately permissioned check/declaration strategy rather than passive checks alone.

## 4. Two Fatal Flags with Different Purposes

Key properties of a Spring AMQP listener container:

| Property | Common default | Detection | Outcome when enabled |
|---|---|---|---|
| **missingQueuesFatal** | **true** | No usable queue among the container's configured queues after retries | Startup can fail; at runtime container can stop when unrecoverable |
| **mismatchedQueuesFatal** | **false** | Declarable queues in context are inequivalent to broker, via matching `RabbitAdmin` | Can fail startup or stop container during recovery |
| **autoDeclare** | **true** | Container sees its queues missing and has a matching `RabbitAdmin` | Attempts to redeclare AMQP objects |
| **autoStartup** | **true** | Container participates in Spring lifecycle | Auto-starts when application context starts |

**Fatal** is a container policy, not a switch telling RabbitMQ to ignore errors. If the container stops, producers can still publish to surviving queues, growing backlog; ACK/retry of prior deliveries depends on stop timing and channel state.

### 4.1. missingQueuesFatal = true

Per Spring AMQP documentation, when **none** of the queues the container listens to are usable, that state is treated as fatal if **missingQueuesFatal=true**. During normal startup, the application context can fail when consumers cannot be created.

If a queue is deleted while consumers are running, the container retries re-registration/checks before stopping. For example, default config typically makes **3 retry attempts after the first failure**, spaced roughly 5 seconds apart. These parameters are tunable; do not treat those timings as a strict SLA across every version and environment.

**Subtle detail:** A container listening to **multiple queues** does not necessarily stop completely if only **some queues are missing**. It can keep consuming from available queues and periodically re-check the missing ones.

### 4.2. missingQueuesFatal = false

When **false**, the container continues its **recovery** loop after initial passive-declare attempts fail instead of treating all-missing queues as fatal. With SMLC, it retries via **recoveryInterval/recoveryBackOff**; with DMLC, consumers are monitored/recovered via **monitorInterval**.

This helps when queue provisioning happens **after application startup**, or when a queue vanishes temporarily during a planned workflow. Still, the container cannot receive messages until the queue exists and a consumer registers successfully.

**False does not mean connected or actively consuming.** Without alerts on consumer and queue health, the app can appear healthy while processing zero messages.

### 4.3. mismatchedQueuesFatal = true

When enabled, the listener container uses `RabbitAdmin` to verify equivalence between queues declared in the **ApplicationContext** and the broker. If an attribute conflict is detected, the container can **fail startup** or **stop when detected during recovery**.

Notable preconditions:

- Requires **a single `RabbitAdmin`** in the context, or an explicit `RabbitAdmin` assigned to the container.
- Validation can cover **all declarable queues in the entire context**, not only queues this listener uses. To narrow scope, configure a dedicated `RabbitAdmin` and conditional declarations.
- When the broker is offline at application startup, checks may run **once connection is established**; do not assume startup fails immediately while the broker is unreachable.
- For **@RabbitListener beans marked @Lazy**, mismatch/missing checks at initialization have limits to avoid deadlocks; preflight queues before accessing lazy beans.

### 4.4. mismatchedQueuesFatal = false Does Not Suppress 406 Errors

A serious misconception is thinking **mismatchedQueuesFatal=false** lets the app overwrite an existing queue. False.

If **RabbitAdmin** or another component executes an **active declare** with inequivalent attributes, RabbitMQ still returns **406 PRECONDITION_FAILED** and closes the channel. The mismatch fatal flag only controls one container check/policy layer; it does not disable broker validation.

Hence, **"turning off the fatal flag so the app starts" is never a topology fix**.

## 5. Containers Can Redeclare Missing Queues: autoDeclare

Spring AMQP lets the container ask **RabbitAdmin** to redeclare queues/exchanges/bindings when missing queues are detected—for example, an **auto-delete** or expiring queue removed by the broker.

~~~mermaid
flowchart TD
    S["Listener container start"] --> Q{"Queue available?"}
    Q -->|"Yes"| C["Register consumer"]
    Q -->|"Missing"| A{"autoDeclare and RabbitAdmin configured?"}
    A -->|"Yes"| D["RabbitAdmin actively declares topology"]
    D --> E{"Declare succeeded?"}
    E -->|"Yes"| C
    E -->|"No"| R["Retry/fatal per error and config"]
    A -->|"No"| R
~~~

Notes:

1. **autoDeclare** is a **listener container** property. It controls whether the container actively requests redeclaration when needed.
2. **RabbitAdmin** also has its own auto-declare lifecycle when connections open. Disabling container `autoDeclare` **does not necessarily disable** all `RabbitAdmin` auto-declaration behavior.
3. `RabbitAdmin` must map properly to declarables. With multiple `RabbitAdmin`s without clear ownership, auto-declaration may behave unexpectedly.
4. Having the container call `RabbitAdmin` cannot convert an existing queue with mismatched properties into the right queue; 406 still occurs.

### 5.1. Two Ownership Models

| Model | Who creates queues/exchanges/bindings? | Configuration direction |
|---|---|---|
| **Application owns topology** | `RabbitAdmin` / `Queue`, `Exchange`, `Binding` beans | Allow controlled auto-declaration; monitor 406 when code and broker diverge |
| **Infrastructure owns topology** | Terraform, Helm, operator, deployment job, RabbitMQ definitions | Consumers only use pre-provisioned queues, with preflight checks and explicit fatal/recovery rules |

When infrastructure owns topology, **never silently create a new queue with bare defaults lacking DLX, TTL, queue type, or bindings** just to let a consumer start. A misconfigured queue can accept messages along routes lacking durability, retry, and dead-letter guarantees.

### 5.2. Do Not Let RabbitAdmin Mask a Missing-Queue Test

If you declare:

~~~java
@Bean
public Queue ordersQueue() {
    return QueueBuilder.durable("orders.tasks.q").build();
}
~~~

and Spring Boot auto-created `RabbitAdmin`, the queue bean may be actively declared **before the listener checks**. Your "what happens when the queue is missing?" experiment will no longer test the missing state because the queue was already recreated.

To test a **true missing queue**:

- Use a profile/app containing only **@RabbitListener(queues = "...")**, **without registering a `Queue`/`Declarables` bean** for that queue.
- Disable **Spring Boot's auto-created `AmqpAdmin`** via **spring.rabbitmq.dynamic=false** if needed, ensuring no manual `RabbitAdmin` exists.
- Use a dedicated dev vhost and verify the queue does not exist in the Management UI.
- Set `missingQueuesFatal` explicitly to observe fail-fast vs. recovery.

**spring.rabbitmq.dynamic=false** only prevents **Spring Boot from auto-creating `AmqpAdmin`**; if your app manually declares a `RabbitAdmin` bean, manage that bean's lifecycle separately.

## 6. Lab A: Distinguishing Fail-Fast and Wait-for-Recovery Policies

This example uses **Spring Boot 3.x + Spring AMQP 3.x**, though the concepts also apply to newer versions after checking APIs. We use **SimpleMessageListenerContainer** for illustration.

### 6.1. Maven and Connection

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: app_dev
    username: learn_amqp
    password: ${RABBITMQ_PASSWORD}
    dynamic: false
    listener:
      type: simple
~~~

In this example, **dynamic=false** combined with **no `Queue` bean declaration** lets us observe missing-queue behavior on container start. Provide the password via environment variables and ensure the user/vhost has permissions.

### 6.2. Two Container Factories with Two Policies

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerPoliciesConfig {

    @Bean("strictListenerFactory")
    public SimpleRabbitListenerContainerFactory strictListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMissingQueuesFatal(true);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(10);
        return factory;
    }

    @Bean("recoveringListenerFactory")
    public SimpleRabbitListenerContainerFactory recoveringListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMissingQueuesFatal(false);
        factory.setRecoveryInterval(5_000L);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(10);
        return factory;
    }
}
~~~

**Two factories do not mean two consumers will run.** They are two configuration options; a listener selects one factory via **containerFactory**. When testing, run **one listener and one policy at a time** to avoid interference.

Create a listener for a fixed-name queue:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersTaskListener {

    @RabbitListener(
            id = "ordersTaskListener",
            queues = "orders.tasks.q",
            containerFactory = "recoveringListenerFactory"
    )
    public void receive(String jobId) {
        System.out.println("Received task " + jobId);
    }
}
~~~

To test fail-fast, switch **containerFactory** to **strictListenerFactory** and restart. Never alter an existing queue just to "create an error"—use a test vhost/broker where you fully control data.

### 6.3. Expected Outcomes

| Case | `strictListenerFactory` | `recoveringListenerFactory` |
|---|---|---|
| Queue exists | Consumer registers and receives | Consumer registers and receives |
| Queue missing, broker running | After retries, startup can fail due to `missingQueuesFatal=true` | Missing is non-fatal; continues recovery loop |
| Queue created **after** app starts | If app failed startup, requires restart/orchestration | Waiting container can recover consumer |
| Wrong read permission or wrong vhost | Not a simple missing-queue retry | Cannot self-heal permissions or vhost |

Procedure:

1. Leave queue **orders.tasks.q** uncreated in vhost **app_dev**.
2. Run with **strictListenerFactory** and observe startup, broker, and container logs.
3. Run with **recoveringListenerFactory** and observe connection/retry logs with zero consumers receiving messages.
4. Before creating the queue properly via the Management UI or your test environment's provisioning, inspect vhosts and queues:
   
   ~~~bash
   rabbitmqctl list_vhosts
   rabbitmqctl list_queues -p app_dev name durable auto_delete arguments
   ~~~

   These commands are **read-only**. Then create the queue via Management UI or official test provisioning.
5. Once the queue exists with proper permissions, observe the recovering factory's consumer register automatically and start receiving messages.
6. Publish a test message via `RabbitTemplate` to the **default exchange**:

   ~~~java
   rabbitTemplate.convertAndSend(
           "",
           "orders.tasks.q",
           "job-001"
   );
   ~~~

7. Verify the listener prints **Received task job-001**.

**Note:** A queue appearing automatically could come from `RabbitAdmin` or another provisioner. The test truly reflects recovery only when you control all queue-creation sources.

## 7. Lab B: Queue Mismatch and Stop Policies

This section uses an **isolated dev vhost**, never queues containing important messages. The goal is demonstrating 406 errors and mismatch detection, **not** modifying production queues.

### 7.1. Pre-Create a Queue with Conflicting Properties

For example, create via admin tooling:

~~~text
Queue name: orders.tasks.strict.q
durable: false
autoDelete: false
queue type: classic
~~~

Keep this queue empty. On the Spring AMQP side, declare:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StrictQueueTopology {

    @Bean
    public Queue ordersStrictQueue() {
        return QueueBuilder
                .durable("orders.tasks.strict.q")
                .build();
    }
}
~~~

When `RabbitAdmin` actively declares **durable=true** against an existing queue with **durable=false**, the broker returns **406 PRECONDITION_FAILED**. The existing queue is not silently converted to durable.

### 7.2. Enabling Mismatch Fatal on the Container Factory

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StrictQueueCheckConfig {

    @Bean("verifiedFactory")
    public SimpleRabbitListenerContainerFactory verifiedFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMissingQueuesFatal(true);
        factory.setMismatchedQueuesFatal(true);
        factory.setConcurrentConsumers(1);
        return factory;
    }
}
~~~

Example listener:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class StrictOrdersListener {

    @RabbitListener(
            id = "strictOrdersListener",
            queues = "orders.tasks.strict.q",
            containerFactory = "verifiedFactory"
    )
    public void handle(String message) {
        System.out.println(message);
    }
}
~~~

**Precondition for mismatch detection:** the application needs exactly one **`RabbitAdmin`** able to inspect declarable queues in the context, or the container must reference a matching `RabbitAdmin`. If you run this example with **spring.rabbitmq.dynamic=false** and no custom `RabbitAdmin`, mismatch fatal checks **cannot run**. Run this section in a **separate profile** with `RabbitAdmin`/auto-declaration enabled.

**Failure timing and severity depend on the declaration path**:

- `RabbitAdmin` may hit **406** before the listener reaches its mismatch check.
- The container may detect inequivalence when **mismatchedQueuesFatal=true**.
- In both cases, the root cause is **inequivalent queue declarations**; disabling `mismatchedQueuesFatal` does not fix it.

### 7.3. Fixing a Mismatch Properly

1. Read the reply-text to identify the conflicting attribute.
2. Inspect the actual queue in the **right vhost** and compare with the `Queue` bean.
3. Determine the source of truth: broker provisioning or application definition.
4. If the code is wrong, fix the bean to **match** the business-approved queue.
5. If an **immutable attribute** must change, create a new queue name, set up bindings, and migrate backlogs carefully.
6. Verify pending messages and consumers finished draining before retiring the old queue.

**Never delete a queue holding data to solve a 406.** Deletion can lose Ready/Unacked messages and disrupt other services.

## 8. AutoStartup and Intentional Stop Policies

Some systems require listeners to run **only after** topology, databases, and downstream services are ready. Use **autoStartup=false** to defer startup instead of letting the listener fail repeatedly.

### 8.1. Configuring from application.yml

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        auto-startup: false
~~~

When applied to the default factory, the listener container is created yet does not begin receiving messages when the context starts. The application or orchestrator must invoke `start()` once preconditions are met.

You can also specify it on an individual listener:

~~~java
@RabbitListener(
        id = "manualOrdersListener",
        queues = "orders.tasks.q",
        autoStartup = "false"
)
public void handleManuallyStarted(String jobId) {
    System.out.println(jobId);
}
~~~

**Note:** This is a **different listener** from `OrdersTaskListener` in section 6, meant for isolated testing. Enabling both on the same queue turns them into competing consumers.

### 8.2. Start/Stop via RabbitListenerEndpointRegistry

~~~java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ListenerLifecycleControl {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerLifecycleControl(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void startOrdersListener() {
        MessageListenerContainer container =
                registry.getListenerContainer("manualOrdersListener");
        if (container == null) {
            throw new IllegalStateException("Listener ID not found");
        }
        container.start();
    }

    public void stopOrdersListener() {
        MessageListenerContainer container =
                registry.getListenerContainer("manualOrdersListener");
        if (container != null) {
            container.stop();
        }
    }
}
~~~

**`start()` does not prove the queue exists or consumers are ready**; verify events/metrics and broker state. Never toggle start/stop on every request; use a clear stateful lifecycle workflow.

### 8.3. Normal Stop, forceStop, and Unacked Messages

Listener containers can hold multiple received messages before ACKing, depending on **prefetch** and acknowledgement mode.

| Option | Behavior to understand |
|---|---|
| **container.stop()** | Requests stopping consumption; handling of already-prefetched messages depends on container type and config |
| **forceStop=false** (default in SMLC in current versions) | Container generally finishes processing prefetched messages before stopping |
| **forceStop=true** | Can stop after the current message and allow remaining prefetched messages to requeue |
| **shutdownTimeout** | Maximum wait time for graceful shutdown |
| **forceCloseChannel** | When consumers do not stop within timeout, closing channels lets the broker requeue Unacked messages |

These are **lifecycle controls**, not missing-queue policies. Never confuse **forceStop** with **missingQueuesFatal**. During rolling deployments, ensure consumers do not ACK prematurely, remain idempotent on redeliveries, and have enough time for in-flight jobs to complete.

## 9. When Listening to Multiple Queues, What Happens If One Queue Goes Missing?

Suppose a listener container is configured with two queues:

~~~java
@RabbitListener(
        id = "multiQueueListener",
        queues = {"orders.tasks.q", "orders.audit.q"},
        containerFactory = "recoveringListenerFactory"
)
public void process(String body) {
    System.out.println(body);
}
~~~

If **orders.tasks.q** exists while **orders.audit.q** is temporarily missing, the container can **keep consuming the available queue** and periodically passive-check the missing queue. Do not generalize that a single missing queue halts every listener in the application immediately.

Spring AMQP also allows adding/removing queues at runtime:

- **SimpleMessageListenerContainer** may recreate consumers when queue configuration changes.
- **DirectMessageListenerContainer** manages each queue's consumers separately, reducing impact on other queues.
- If a queue is retired permanently, **update the listener configuration** instead of leaving the container polling an unused queue forever.

In practice, a multi-queue container can produce **partial availability**: one message type keeps flowing while another stalls. For critical business domains, maintain **per-queue metrics/alerts**, not just a single "container running" flag.

## 10. DMLC, SMLC, and Recovery Policies

Both SMLC and DMLC support queue and consumer management, but differ when consumers fail or queues are added/removed.

| Condition | SMLC | DMLC |
|---|---|---|
| Non-fatal error retries | **recoveryInterval/recoveryBackOff** | **monitorInterval** checks and recreates consumers |
| Consumer concurrency | `concurrentConsumers` / `maxConcurrentConsumers` | `consumersPerQueue` |
| Multi-queue with partial missing queues | Can continue on surviving queues | Can recover missing queue's consumers independently |
| Runtime queue config changes | May recycle consumers | Can update target queue's consumers |
| Missing queues fatal | Yes | Yes |
| Mismatched queues fatal | Yes | Yes |

To select DMLC in Spring Boot:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        missing-queues-fatal: false
        consumers-per-queue: 2
~~~

This snippet illustrates choosing **DMLC** with a missing-queue policy. Avoid setting SMLC-specific concurrency properties expecting them to control DMLC. **mismatchedQueuesFatal** can be configured via factory/container or controlled topology validation; do not assume every Java attribute has a direct Boot YAML key.

Verify against your exact Spring Boot release: property names and API support evolve across releases.

## 11. Reading Container State from Spring Application Events

Spring AMQP emits application events for conditions such as **MissingQueueEvent**, **ListenerContainerConsumerFailedEvent**, consumer start/recovery, and listener idle.

Observability example:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.amqp.rabbit.listener.MissingQueueEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ListenerEventsLogger {
    private static final Logger log =
            LoggerFactory.getLogger(ListenerEventsLogger.class);

    @EventListener
    public void missingQueue(MissingQueueEvent event) {
        log.warn("Missing RabbitMQ queue: {}", event.getQueue());
    }

    @EventListener
    public void consumerFailed(ListenerContainerConsumerFailedEvent event) {
        log.error(
                "Listener consumer failed: fatal={}, reason={}",
                event.isFatal(),
                event.getReason(),
                event.getThrowable()
        );
    }
}
~~~

This is purely observability—**it does not fix missing queues**. Fatal vs. non-fatal events distinguish errors that stop the container from errors the container will retry recovering from.

Log and increment metrics tagged by **queue, listener id, vhost, error type, and fatal flag**. Avoid emitting unbounded logs on every retry cycle so logs do not flood when a queue stays missing for hours.

### 11.1. Metrics and Readiness

| Metric | Meaning |
|---|---|
| **Queue exists** | Does the resource exist in the right vhost? |
| **Consumer count** | Are consumers registered on the broker? |
| **Container running** | Has the container started? |
| **Listener failure events** | Did fatal/non-fatal errors occur recently? |
| **Queue Ready** | Are undelivered messages piling up? |
| **Queue Unacked** | Are messages delivered yet unacknowledged? |
| **Oldest message age** (if available) | How long has the oldest message waited? |
| **Mismatch / 406 count** | Has topology drifted from definitions? |
| **Missing / 404 count** | Which queues are repeatedly missing? |

**`Container.isRunning()` does not prove consumers registered successfully on every queue.** Readiness for critical message-processing services should validate queue/consumer contracts or combine active-consumer confirmation events with broker metrics.

If you set **missingQueuesFatal=false** so the app starts while queues are absent, ensure your readiness check **does not mislead orchestrators** into assuming all business capabilities are ready.

## 12. Diagnostic Workflow from Logs to Root Cause

~~~mermaid
flowchart TD
    A["Listener receives no messages"] --> B{"Connected to right RabbitMQ/vhost?"}
    B -->|"No"| C["Fix host/port/vhost/TLS/user/permissions"]
    B -->|"Yes"| D{"Does queue exist?"}
    D -->|"No"| E["404 missing queue<br/>check provisioning/RabbitAdmin"]
    D -->|"Yes"| F{"Queue properties match contract?"}
    F -->|"No"| G["406 / topology mismatch<br/>fix definition or migrate"]
    F -->|"Yes"| H{"Consumer count > 0?"}
    H -->|"No"| I["Container lifecycle, fatal/recovery, permissions"]
    H -->|"Yes"| J["Check exchange/binding,<br/>Ready/Unacked, ACK, and handler"]
~~~

Step-by-step procedure:

1. Record **listener ID**, queue name, exchange, routing key, vhost, and timestamp.
2. Inspect **RabbitMQ Management UI** in the **exact vhost**.
3. Confirm the queue exists and `durable`/`autoDelete`/type/arguments match the contract.
4. Check **`RabbitAdmin`**, **listener container** logs, and the *first* channel error—do not read only the final stack trace.
5. For **404**, identify why the queue is missing; never manually create an out-of-contract queue.
6. For **406**, compare broker attributes against code; never delete a queue containing messages.
7. If the queue is valid yet the listener stopped, inspect **missingQueuesFatal/mismatchedQueuesFatal**, `autoStartup`, and fatal events.
8. If consumers are running yet receive nothing, check producer `RabbitTemplate`, bindings, Ready/Unacked, and permissions.

These read-only CLI commands are useful when you have broker admin access:

~~~bash
rabbitmq-diagnostics server_version
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p app_dev name durable auto_delete arguments consumers messages_ready messages_unacknowledged
rabbitmqctl list_bindings -p app_dev source_name destination_name routing_key
~~~

Depending on your infrastructure, RabbitMQ CLI runs on a broker node or inside a container. Never run queue deletion commands to "test" systems carrying real data.

### 12.1. Quick Reference: Symptoms and Related Policies

| Symptom | Cause / config to examine |
|---|---|
| **404 NOT_FOUND on `queueDeclarePassive`** | Queue does not exist in vhost, typo, or deleted |
| **406 PRECONDITION_FAILED on `RabbitAdmin` declare** | Existing queue has different durable/type/arguments |
| App fails startup with missing queue | `missingQueuesFatal=true` when all queues are unavailable |
| App runs yet zero consumers | `missingQueuesFatal=false` recovering, `autoStartup=false`, or other error |
| Container stops after queue disappears | Fatal policy and failed retry/recovery attempts |
| One queue missing yet listener still handles another | Partial availability in a multi-queue listener |
| Mismatch flag false yet 406 still occurs | Broker always validates active declarations |
| Container running yet backlog climbs | Insufficient consumers, handler errors, prefetch/ACK, routing |
| No `MissingQueueEvent` at startup for `@Lazy` bean | Lazy initialization defers checks; add separate preflight |

## 13. Choosing Policies by Workload Type

| Context | Policy to consider | Reason |
|---|---|---|
| Queue **mandatory** for a core feature | Fail-fast + strict readiness, mismatch detection | Prevent service from accepting traffic with broken topology |
| Queue created by infra after app starts | `missingQueuesFatal=false` + alerts and provisioning deadline | Allows recovery without constant crash loops |
| Auto-delete / ephemeral queue | Recovery + matching `RabbitAdmin` | Queue can disappear per lifecycle |
| Auxiliary consumer queue, non-blocking for core features | Separate container, separate recovery, partial-outage monitoring | Avoid bringing down unrelated features |
| Queue handling critical financial flows | Fail-fast on schema/topology drift, controlled migrations | Wrong DLX/TTL/type can lose or delay messages |
| Many queues across bounded contexts | Separate listener containers/factories per SLA | Prevent one missing queue from obscuring whole-system state |

### 13.1. What Should a Proper Policy Document?

Go beyond setting true/false flags; specify:

- Who **owns topology** and the authoritative definition source.
- Which queues are **mandatory** for the service to count as ready.
- Which queues may be temporarily absent and for **how long**.
- Whether **`autoDeclare`** is used or provisioning is strictly external.
- On **404, 406, ACCESS_REFUSED**, who is paged and whether retries occur.
- When recovery exceeds SLO, whether containers stop, deployments restart, or operators intervene.
- When immutable queue types/arguments must change, the **migration** and backlog-preservation plan.

**Unbounded retries without alerts** can hide a broken consumer pipeline for hours. **Fail-fast on every queue** can let an auxiliary component take down the whole service. Tune policies to each business flow's criticality.

## 14. Controlled Practice Labs

Run experiments only on RabbitMQ/vhosts **dedicated to development**. Never delete or alter queues carrying important messages.

### Lab A — Missing Queue and Fail-Fast

1. Set **spring.rabbitmq.dynamic=false**, with no `Queue` bean for **orders.tasks.q**.
2. Use **strictListenerFactory**.
3. Start the listener while the queue does not exist.
4. Record the 404 logs, retry count, and startup/container outcome.
5. Create the queue properly, retry, and compare results.

### Lab B — Missing Queue and Self-Recovery

1. Use **recoveringListenerFactory** with **missingQueuesFatal=false**.
2. Start while the queue does not exist.
3. Observe that the app does not treat missing as fatal, yet **no consumer processes messages**.
4. Provision the queue afterward and watch the consumer recover.
5. Publish **job-001**, confirm the listener receives it and Ready drops.

### Lab C — Mismatch and 406 Error

1. Create empty queue **orders.tasks.strict.q** with **durable=false**.
2. Run a profile with a **durable=true** `Queue` bean and matching `RabbitAdmin`.
3. Observe **PRECONDITION_FAILED / inequivalent arg**.
4. Verify the broker queue keeps its original `durable` attribute.
5. Align definitions/provisioning consistently **without deleting production queues**.
6. Explain why **mismatchedQueuesFatal=false** does not disable RabbitMQ's validation.

### Lab D — Multi-Queue Partial Availability

1. Create **orders.tasks.q**, leaving **orders.audit.q** uncreated.
2. Use the multi-queue listener from section 9 with the recovery factory.
3. Send messages to tasks and verify they still arrive.
4. Create the audit queue and observe the listener begin consuming from both.
5. Record per-queue metrics; explain why a single `running` flag is insufficient.

### Lab E — Lifecycle Control

1. Set **@RabbitListener(autoStartup="false")** on a test listener.
2. Start the app and confirm zero consumers exist.
3. Call **RabbitListenerEndpointRegistry.getListenerContainer(id).start()** once the queue exists.
4. Observe consumer count rise; publish messages and verify processing.
5. Call `stop()` while a backlog remains; observe Ready/Unacked and how any unacked messages are handled.

### Self-Assessment Questions

1. Why does **404 NOT_FOUND** on passive declare differ from **406 PRECONDITION_FAILED** on active declare?
2. Does **missingQueuesFatal=true** always stop the entire container when exactly one of three queues is missing?
3. Why can setting **missingQueuesFatal=false** make an app appear healthy while still processing zero messages?
4. Why does setting **mismatchedQueuesFatal=false** not allow changing a durable queue by redeclaring it?
5. How can `RabbitAdmin` auto-creating queues invalidate a missing-queue test?
6. When would you choose **autoStartup=false** instead of letting the container auto-recover?
7. Why check **Consumer count** alongside **container running** when evaluating readiness?
8. If a queue holding messages must move from classic to quorum, why is a migration required?

## 15. Summary

- **Listener containers** manage consumer lifecycle, passive queue checks, ACKs, and recovery; **`RabbitAdmin`** manages resource declarations, though containers can request redeclaration.
- **Missing queues** typically surface as 404 on passive declaration; **queue property mismatches** surface as 406 when active declaration is inequivalent.
- **missingQueuesFatal=true** treats **all queues unavailable** as fatal after retries; **false** lets recovery continue.
- **mismatchedQueuesFatal=false** is the default, yet does not stop RabbitMQ from rejecting mismatched active declarations. Enabling **true** requires an appropriate `RabbitAdmin` and awareness of validation scope.
- **autoDeclare** is distinct from all `RabbitAdmin` auto-declaration behavior; **autoStartup** only controls when the container starts.
- **SMLC** recovers via recovery interval/backoff; **DMLC** monitors consumers via monitor interval and manages individual queues more flexibly.
- **Container running** does not prove every queue has active consumers. You need events, metrics, and per-queue/bounded-context readiness.
- When topology is wrong, **fix the definition or run a controlled migration** instead of disabling fatal flags or deleting queues; this is the foundation for reliable `RabbitTemplate`/`@RabbitListener` flows with retries and dead-lettering.

### Official References

- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `missingQueuesFatal`, `mismatchedQueuesFatal`, `autoDeclare`, `autoStartup`, and recovery.
- [Spring AMQP — Listener Container Queues](https://docs.spring.io/spring-amqp/reference/amqp/listener-queues.html): multiple queues, partial availability, and runtime queue add/remove.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC vs. DMLC comparison.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): `ListenerContainerConsumerFailedEvent` and `MissingQueueEvent`.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `@RabbitListener`, default factories, and listener types.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declaration, lifecycle, properties, and consumers.
