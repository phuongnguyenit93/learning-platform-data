# Handling Declaration Conflicts and Configure Permissions

A **Spring Boot** application may log into RabbitMQ successfully yet still fail to send or receive messages. Two especially common causes are **topology declaration conflicts** and **missing resource configuration permissions**:

- The broker already has queue `orders.created` with `durable=true`, while a new deployment declares the same name with `durable=false`. RabbitMQ returns `406 PRECONDITION_FAILED` and closes the **channel** carrying the declaration command.
- The application logs in with an account permitted only to `read` from a queue, yet `RabbitAdmin` attempts to declare the queue/exchange/binding. The broker returns `403 ACCESS_REFUSED` for the unauthorized command and closes the associated **channel**.

These are two distinct errors. A conflict requires **reconciling resource definitions**, whereas missing permissions require **adjusting provisioning responsibilities or account permissions**. Deleting queues automatically, retrying endlessly, or enabling modes that ignore all exceptions can leave the system silently failing to receive messages.

This lesson belongs to the **Spring Boot and topology** chapter of the RabbitMQ module. The knowledge applies to asynchronous messaging systems using exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, and DLQs over **Spring AMQP / AMQP 0-9-1** with `spring-boot-starter-rabbitmq`.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Describe when `RabbitAdmin` declares exchanges, queues, and bindings, including at application startup and on reconnection.
2. Recognize `PRECONDITION_FAILED - inequivalent arg`, `ACCESS_REFUSED`, and `NOT_FOUND` in logs and identify which AMQP command failed.
3. Distinguish immutable declaration properties, optional queue arguments, and parameters changeable via policy.
4. Accurately map `configure`, `write`, and `read` permissions to `exchange.declare`, `queue.declare`, `queue.bind`, publish, and consume.
5. Separate **topology provisioning** from producer/consumer accounts that only need runtime permissions.
6. Control `RabbitAdmin` using `spring.rabbitmq.dynamic`, `setIgnoreDeclarationExceptions`, `setShouldDeclare`, and listen for `DeclarationExceptionEvent`.
7. Safely resolve conflicts via configuration updates, policies, or versioned resources, and re-verify after fixing.

## 2. How Is a Spring Boot Application's Topology Declared?

In Spring AMQP, you typically declare `Exchange`, `Queue`, and `Binding` beans. `RabbitAdmin` issues AMQP 0-9-1 commands to the broker to create those resources inside the **virtual host** configured on the connection.

```mermaid
flowchart LR
    B["Spring Boot ApplicationContext"] --> E["DirectExchange bean"]
    B --> Q["Queue bean"]
    B --> K["Binding bean"]
    E --> A["RabbitAdmin"]
    Q --> A
    K --> A
    A -->|"exchange.declare"| R["RabbitMQ vhost: orders-dev"]
    A -->|"queue.declare"| R
    A -->|"queue.bind"| R
    R --> C["@RabbitListener / RabbitTemplate"]
```

Under standard Spring Boot configuration:

- `spring.rabbitmq.dynamic=true` (default) lets Boot create an `AmqpAdmin` bean; the RabbitMQ implementation is `RabbitAdmin`.
- With `CachingConnectionFactory` using `CHANNEL` cache mode, auto-declaration via `RabbitAdmin` happens **when the first connection opens** (lazily), not necessarily immediately when the beans are instantiated.
- `Exchange`, `Queue`, `Binding`, and `Declarables` beans are discovered in the `ApplicationContext`; the admin can redeclare them after connection recovery.
- `@RabbitListener(queues = "orders.created")` listens on that queue name, but does not mean the application always has permission to create that queue. Other annotation forms that auto-create topology, such as `queuesToDeclare` or `bindings`, have their own semantics and likewise require corresponding permissions.

Example topology runnable with an account granted sufficient permissions:

```java
package example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with("created");
    }
}
```

This example creates a **durable direct exchange** `orders.events`, a **durable queue** `orders.created`, and a binding with routing key `created`. When the resources already exist with **equivalent attributes**, calling declare again is valid; this property is essential when multiple instances of the same application start up.

## 3. Declaration Conflicts: How Does the Broker Compare Attributes?

When a client sends `queue.declare`, RabbitMQ:

1. Creates the queue if that name does not yet exist in the vhost and the client has permission.
2. If the queue already exists, checks whether the required properties/arguments are **equivalent** to the new declaration.
3. If equivalent, succeeds without creating another queue.
4. If not equivalent, returns `406 PRECONDITION_FAILED` with details such as `inequivalent arg 'durable'` or `inequivalent arg 'x-message-ttl'` and closes the channel.

Exchanges undergo equivalence checks too—for instance, you cannot declare the same name once as `direct` and later as `topic` and expect them to be treated as the same exchange.

| Attribute | Conflict example | Resolution |
|---|---|---|
| Queue `durable` | Broker has `true`; new code has `false` | Update code to match broker or create a new queue with a different name |
| Queue `auto-delete` | Broker has `false`; new code has `true` | Clarify desired lifecycle and align configuration |
| Queue `exclusive` | Two connections compete over the same exclusive queue | Use a connection-scoped queue or a shared non-exclusive queue |
| `x-queue-type` | Broker has `quorum`; code requests `classic` | Cannot change queue type in place; perform a migration |
| `x-message-ttl` | Broker has no TTL; code hardcodes TTL via x-argument | Consider a policy or configuration migration |
| `x-max-priority` | Declared priority levels differ | Create a new queue if an immutable change is required |
| Exchange `type` | Broker has `direct`; code has `topic` | Revert code or create a new versioned exchange |
| Exchange `durable` / `auto-delete` | Two services use the same name with different settings | Align the declaration contract across services |

**Note on queue types:** Newer RabbitMQ versions support a **default queue type (DQT)** and may have specific equivalence-relaxation settings for queue type. Do not rely on such exceptions to treat `classic`, `quorum`, and `stream` as interchangeable. **An existing queue's type remains immutable.** Changing queue type means creating another queue and migrating data and consumers in a controlled way.

### Reading Error Messages Focused on the Root Cause

A common error looks like:

```text
Shutdown Signal: channel error
reply-code=406, reply-text=
PRECONDITION_FAILED - inequivalent arg 'durable'
for queue 'orders.created' in vhost 'orders-dev':
received 'false' but current is 'true'
class-id=50, method-id=10
```

Values in this example are illustrative. Actual messages identify **which queue/exchange**, which vhost, which attribute, and what value the broker currently holds. Extract those facts before modifying Spring config.

Do not confuse topology declaration `406 PRECONDITION_FAILED` with `406` caused by acknowledging a duplicate delivery tag or other protocol errors: the code is the same, while the **command, `method-id`, and `reply-text` content** differ.

### What Impact Does Closing the Channel Have?

A channel-level equivalence failure causes the broker to close **the offending channel**, rather than necessarily closing the entire TCP connection. Subsequent publish/consume calls on that channel are invalid. In Spring, the error may be wrapped in `AmqpIOException`, `AmqpConnectException`, `AmqpException`, or listener/container exceptions depending on the call path. Inspect the **nested cause / `ShutdownSignalException` / `reply-text`** to find the true AMQP code.

The application may still stay up even if auto-declaration failed at some point, especially when declaration is triggered lazily. Merely seeing the Java process alive or HTTP health checks responding **does not prove the topology is valid**.

## 4. Why Do TTL or DLX Changes Easily Cause Conflicts?

Optional queue arguments prefixed with `x-` are often set in code via `QueueBuilder`:

```java
@Bean
Queue ordersQueue() {
    return QueueBuilder.durable("orders.created")
            .ttl(60_000)                     // x-message-ttl = 60000 ms
            .deadLetterExchange("orders.dlx") // x-dead-letter-exchange
            .build();
}
```

If `orders.created` already exists **without those corresponding x-arguments**, changing the declaration to the snippet above can trigger `inequivalent arg`. Having the same queue name does not cause RabbitMQ to add or alter optional arguments automatically.

Distinguish two categories:

| Category | Examples | How to manage |
|---|---|---|
| Immutable upon declaration | `x-queue-type`, `x-max-priority` | Must be decided at creation time; change via migration |
| Dynamically updatable via policy | Message TTL, queue length limit, DLX in supported cases | Prefer policies for operational settings that vary by environment |

RabbitMQ **policies** let you adjust applicable settings across many queues without changing x-arguments in every service. For a given configuration key, **client-provided x-arguments normally take precedence over user policies**; operator policies have their own precedence and guardrail rules. Therefore, if you intend to manage TTL via policy, **do not simultaneously hardcode `x-message-ttl` in code** expecting the policy to override it.

Example setting TTL via a policy in vhost `orders-dev`, run inside the RabbitMQ container shell:

```bash
# Run these commands inside the RabbitMQ container.
rabbitmqctl set_policy \
  -p orders-dev orders-ttl \
  '^orders[.]created$' \
  '{"message-ttl":60000}' \
  --apply-to queues

rabbitmqctl list_policies -p orders-dev
```

Here `message-ttl` is a **policy key**, distinct from `x-message-ttl` in queue arguments. If the queue already existed with a hardcoded TTL declared by a service earlier, resolve that configuration source before handing ownership over to a policy.

> **Caution with DLX:** When declaring a queue with `x-dead-letter-exchange`, in addition to `configure` permission on the queue, RabbitMQ permission checks can also involve `write` on the DLX and `read` on the queue. Do not grant only `read` on a queue, add a DLX in Spring, and expect auto-declare to succeed.

## 5. RabbitMQ Permissions: `configure`, `write`, `read`

RabbitMQ enforces permissions by **user + virtual host + resource name**. Each user has three distinct regexes: `configure`, `write`, and `read`. These regexes are evaluated against the exchange/queue names in the AMQP command, not against Java class names or routing keys.

| AMQP command | configure | write | read |
|---|---|---|---|
| `exchange.declare("orders.events")` | On exchange `orders.events` | — | — |
| `queue.declare("orders.created")` | On queue `orders.created` | — | — |
| `queue.bind(queue, exchange, "created")` | — | On **destination queue** `orders.created` | On **source exchange** `orders.events` |
| `basic.publish(exchange, key, ...)` | — | On target exchange being published to | — |
| `basic.consume(queue, ...)` | — | — | On queue being consumed |
| `basic.get(queue)` | — | — | On queue |
| `queue.delete(queue)` | On queue | — | — |

For queues with DLX, alternate exchanges, or special attributes, additional permission checks apply to dependent objects. This table lists the most common commands for determining least-privilege permissions.

**A frequent point of confusion:** for `queue.bind`, the user needs **write on the destination queue and read on the source exchange**—not write on the exchange and read on the queue as in publish/consume flows. Conversely, producers need write on the exchange and consumers need read on the queue.

### Passive Declaration and RabbitMQ Versions

The `queueDeclarePassive()` command verifies whether a queue exists; it **does not** create a new queue and does not check full attribute equivalence like active declare. As of RabbitMQ **4.3.1**, passive declaration requires the user to hold **at least one** of `configure/write/read` on the target resource, whereas active declaration requires `configure`. Older broker versions may enforce different permission checks; verify the exact behavior of the version you operate.

Thus, passive checking and topology declaration are distinct actions. **Do not grant extra `configure` permission to a consumer just to check if a queue exists.**

## 6. Creating a Vhost and Three Accounts with Clear Responsibilities

Suppose RabbitMQ has vhost `orders-dev`, exchange `orders.events`, and queue `orders.created`. A clean permission model is:

| Role | configure regex | write regex | read regex |
|---|---|---|---|
| `orders_topology` (provisioner) | `^orders[.](events\|created)$` | `^orders[.]created$` | `^orders[.]events$` |
| `orders_publisher` (runtime) | `^$` | `^orders[.]events$` | `^$` |
| `orders_consumer` (runtime) | `^$` | `^$` | `^orders[.]created$` |

The provisioner's permissions cover declaring the exchange, queue, and binding in the Section 2 example. For additional DLX/retry queues, expand the resource names and dependent permissions accordingly. The `^$` regex disallows matching normal resource names for that permission category.

Illustrative commands inside a RabbitMQ Linux shell (replace passwords using your environment's secret management workflow):

```bash
# Run only on a test broker or through a provisioning pipeline.
rabbitmqctl add_vhost orders-dev

# Prompts for password interactively.
rabbitmqctl add_user orders_topology
rabbitmqctl add_user orders_publisher
rabbitmqctl add_user orders_consumer

# Parameters after username are configure, write, read respectively.
rabbitmqctl set_permissions -p orders-dev orders_topology \
  '^orders[.](events|created)$' '^orders[.]created$' '^orders[.]events$'

rabbitmqctl set_permissions -p orders-dev orders_publisher \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p orders-dev orders_consumer \
  '^$' '^$' '^orders[.]created$'

rabbitmqctl list_permissions -p orders-dev
rabbitmqctl list_user_permissions orders_consumer
```

In practice, use a provisioning system such as definitions import, HTTP API, or IaC with a secret manager. **Never hardcode passwords in CLI shell history, source code, or repository YAML files.** A runtime account does not need the `administrator` tag and should not be given blanket `.*` permissions on all resources just to silence a missing `configure` error.

**Note:** permissions may be cached on connections/channels in certain scenarios. After changing `set_permissions`, recreate application connections if old permission errors persist. Double-check the vhost; two queues with the same name in two vhosts are **two separate resources**.

## 7. Spring Boot: Connection and Declaration Configuration

In `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Development configuration when the app **is responsible for declaring topology**:

```yaml
# application-topology.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders-dev
    username: ${RABBITMQ_USERNAME:orders_topology}
    password: ${RABBITMQ_PASSWORD}
    dynamic: true
```

With `dynamic=true`, the auto-configured `AmqpAdmin` can declare `Queue`, `Exchange`, and `Binding` beans from the `ApplicationContext`. If both `orders_publisher` and `orders_consumer` load the same Java configuration beans without disabling auto-declare, both will issue declare commands; neither runtime account in Section 6 **has sufficient permissions** for that.

Configuration for **runtime-only** applications once topology has been provisioned by a dedicated account:

```yaml
# application-runtime.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders-dev
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: false
```

`spring.rabbitmq.dynamic=false` stops **Spring Boot from auto-creating the default `AmqpAdmin` bean**; it **does not remove** a custom `RabbitAdmin` bean declared by the application itself. If you still define a `RabbitAdmin` with auto-startup enabled, it can continue declaring topology. Inspect the `ApplicationContext` to see which admins are active.

Example publisher and consumer using pre-provisioned topology:

```java
package example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderMessaging {
    private final RabbitTemplate rabbitTemplate;

    public OrderMessaging(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events", "created", "order-created:" + orderId);
    }

    @RabbitListener(queues = "orders.created")
    public void receive(String payload) {
        System.out.println("Received: " + payload);
        // Production: idempotent business handling + errors/retries.
    }
}
```

The snippet above shows the shared API. In a role-separated deployment, producer and consumer are distinct services/deployments, each invoking only the operations allowed by its permissions. A **service that both publishes and consumes** needs the combined permissions of `write` on the exchange and `read` on the queue for its account.

When not auto-declaring topology, verify the queue already exists before starting listeners; otherwise the listener container may retry or report the missing queue. `dynamic=false` neither creates queues nor blocks every form of declaration originating from custom code or annotations.

## 8. Resolving Conflicts: Safe Step-by-Step Procedure

When encountering `PRECONDITION_FAILED`, **do not immediately delete the queue**. The queue may hold unprocessed messages while other consumers rely on it and have existing ACK/offset state, DLQs, or retention policies.

Recommended procedure:

1. **Capture the exact root error**: reply code, reply text, resource name, vhost, conflicting attribute, and executing command.
2. **Inspect broker state**: query exchange/queue arguments, durable flag, type, auto-delete, active policies, queue depth, and consumer count.
3. **Compare desired topology** across Spring beans, `@RabbitListener(bindings = ...)`, provisioning definitions, and running app versions.
4. **Identify the authoritative configuration source**: code, broker policy, or provisioning pipeline; avoid two services managing one queue with conflicting contracts.
5. **Choose the remediation**: update code to match existing topology; move dynamically changeable parameters to policy; or create a versioned queue/exchange for migration.
6. **Test in an isolated environment**: verify declarations, publish/consume, DLX, and durability before rollout.
7. **Deploy and re-verify**: confirm the broker no longer raises 406, listener containers are healthy, bindings are accurate, and no unprocessed messages were dropped.

### Scenario A: Code Is Wrong, Broker Is Already Right

The broker has `orders.created` as a durable queue. A new service accidentally declares `QueueBuilder.nonDurable("orders.created")`. Fix it to:

```java
@Bean
Queue ordersQueue() {
    return QueueBuilder.durable("orders.created").build();
}
```

Keep the queue and its data; roll out the aligned code version. No queue deletion is needed.

### Scenario B: Queue TTL Needs to Change

The queue is running without a hardcoded `x-message-ttl` and policies are applicable. Move operational TTL into the `message-ttl` policy as in Section 4, and remove hardcoded TTL arguments from the bean to avoid dual configuration sources. Check how changing TTL affects existing messages: expired messages may be dropped or dead-lettered depending on setup, so evaluate business impact before applying.

### Scenario C: Migrating from Classic to Quorum

You cannot update `x-queue-type` on an existing queue by redeclaring it. A feasible migration:

1. Create a new quorum queue `orders.created.v2` via provisioning while keeping the old queue.
2. Create matching routing bindings and schedule the producer/consumer cutover to avoid losing or duplicating messages.
3. Let consumers drain the old backlog or run a reconciled data migration.
4. Verify idempotency and confirm the new flow runs stably.
5. Retire/delete the old resource **only after data inventory and operational approval**.

Transitions may require dual-publishing or phased routing switches depending on SLA, producer confirms, DLX, and business ordering requirements. Never treat renaming a queue as an automatic in-place type conversion.

### Scenario D: Two Services Declare the Same Name with Different Attributes

Service A declares `orders.created` with `durable=true`; Service B declares `durable=false`. These two definitions are incompatible even if both accounts hold `configure` permission. The durable fix is **one versioned topology contract** and one clear provisioning owner. Each runtime service simply uses resources per contract rather than re-declaring its own definition.

## 9. `RabbitAdmin`: Controlling Declaration Errors Instead of Blindly Ignoring Them

By default, `RabbitAdmin` **aborts the declaration chain** upon hitting a declaration exception. That can prevent subsequent exchanges/queues/bindings from being created and leave listeners waiting for missing queues.

Spring AMQP lets you configure:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RabbitAdminConfiguration {
    @Bean
    RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
        RabbitAdmin admin = new RabbitAdmin(connectionFactory);

        // Default is false: declaration errors must be investigated.
        admin.setIgnoreDeclarationExceptions(false);
        return admin;
    }
}
```

If set to `admin.setIgnoreDeclarationExceptions(true)`, the admin **logs the error and continues declaring remaining elements**. That mode can help with optional components, yet it does not turn a broken declaration into a success; the failing resource stays unmodified. For critical order queues, keep `false` and halt rollout/alert when topology is incompatible.

Beyond the global setting, individual `Declarable` items (queue/exchange/binding) support `setIgnoreDeclarationExceptions(true)` **for that element alone**. That too only ignores declaration errors and does not bypass RabbitMQ's equivalence checks.

### Listening for `DeclarationExceptionEvent`

Spring AMQP publishes `DeclarationExceptionEvent` on declaration failures. Applications can log the resource name and root cause:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Declarable;
import org.springframework.amqp.rabbit.core.DeclarationExceptionEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class TopologyDeclarationObserver {
    private static final Logger log =
            LoggerFactory.getLogger(TopologyDeclarationObserver.class);

    @EventListener
    public void onDeclarationFailure(DeclarationExceptionEvent event) {
        Declarable element = event.getDeclarable(); // may be null
        log.error("RabbitMQ topology declaration failed, element={}",
                element, event.getThrowable());
        // Production: emit metric/alert, mark unhealthy if critical.
    }
}
```

Logs should preserve the root cause: `inequivalent arg` vs. `ACCESS_REFUSED`, resource name, vhost, and the auto-declare phase. Never log passwords or full URIs containing credentials.

### Do Not Treat `ignore-declaration-exceptions` as a Fix

| Practice | Consequence |
|---|---|
| `ignoreDeclarationExceptions=true` on admin when a critical queue is wrong | App keeps running while queue/binding is wrong; data fails to route as intended |
| Deleting the queue to redeclare | Risks losing every message in the queue and disrupting other consumers |
| Granting runtime user `.*` permission to stop `ACCESS_REFUSED` | Expands permissions beyond business requirements |
| Continuously retrying the same conflicting declaration | Broker keeps closing channels, increasing log noise and latency |
| Aligning contract, using policies, or versioned migration | Changes stay controlled and data is preserved |

## 10. Multiple `RabbitAdmin` Instances: Preventing One Bean from Being Declared on Every Broker

An application may connect to multiple brokers or vhosts, or use a dedicated admin for provisioning. By default, `RabbitAdmin` instances can process all `Declarable` beans in the same context, causing a queue to be declared on an unintended broker/vhost.

Controls available:

- `RabbitAdmin#setExplicitDeclarationsOnly(true)`: the admin only processes objects explicitly assigned to it.
- `Declarable#setAdminsThatShouldDeclare(...)`: binds a queue/exchange/binding to chosen admin(s).
- `Declarable#setShouldDeclare(false)`: keeps the bean in the context for referencing, while **not** auto-declaring it via `RabbitAdmin`.
- `RabbitAdmin#setAutoStartup(false)`: does not auto-declare on connection open; allows manual declaration under a dedicated lifecycle.

Example when a queue is provisioned externally yet you still want to inject a queue-name bean:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RuntimeQueueReference {
    @Bean
    Queue ordersQueueReference() {
        Queue queue = new Queue("orders.created", true);
        queue.setShouldDeclare(false);
        return queue;
    }
}
```

Note: if the same context also holds `DirectExchange` and `Binding` beans, they can still be auto-declared by the admin **unless** configured similarly or omitted at runtime. Runtime-only permissions should go hand-in-hand with clear topology governance. With multiple admins, map which admin connects to which vhost and which resources it may declare.

## 11. Diagnosing by Root Error: 403, 404, or 406?

These three messages frequently appear in Spring AMQP logs and require different actions:

| AMQP error | Example | Interpretation | First step |
|---|---|---|---|
| `403 ACCESS_REFUSED` | `access to queue 'orders.created' refused for user ...` | Lacks permission for the current operation or vhost | Check username, vhost, and AMQP command; inspect permissions |
| `404 NOT_FOUND` | `no queue 'orders.created' in vhost 'orders-dev'` | Resource does not exist (or wrong vhost) | Check name, vhost, and provisioning |
| `406 PRECONDITION_FAILED` | `inequivalent arg 'durable' ...` | Resource name exists, but attributes/arguments mismatch | Compare broker state against Spring topology |

For `403`, identify whether the command was `queue.declare`, `queue.bind`, or `basic.consume`. A user allowed to consume may still lack bind or declare permissions. For `404`, do not grant `configure` as a reflex: if the service only consumes, the queue must be created by provisioning in the right vhost. For `406`, granting higher permissions will not resolve an attribute mismatch.

### Direct Broker Inspection Commands

Example commands run on a RabbitMQ node/container with operator privileges:

```bash
rabbitmqctl list_vhosts
rabbitmqctl list_user_permissions orders_consumer
rabbitmqctl list_permissions -p orders-dev

rabbitmqctl list_queues -p orders-dev \
  name type durable auto_delete arguments messages consumers

rabbitmqctl list_exchanges -p orders-dev \
  name type durable auto_delete arguments

rabbitmqctl list_bindings -p orders-dev \
  source_name destination_name routing_key

rabbitmqctl list_policies -p orders-dev
```

Also inspect the RabbitMQ Management UI in the right vhost; do not confuse **policies** with client-declared x-arguments. In RabbitMQ Management, each queue displays its type, current arguments, effective policy, and message counts. CLI options/columns can vary by version; run `rabbitmqctl list_queues --help` if your broker does not support a column.

### Helpful Investigation Sequence

```mermaid
flowchart TD
    S["Spring log: declare/consume failed"] --> C{"Broker error code?"}
    C -->|"403 ACCESS_REFUSED"| P["Check user/vhost/regex and command"]
    C -->|"404 NOT_FOUND"| N["Check resource existence, vhost, provisioning"]
    C -->|"406 PRECONDITION_FAILED"| M["Compare durable/type/arguments"]
    C -->|"Other code"| O["Read reply-text, root cause, network/connection"]
    P --> V["Fix permissions or split runtime/provisioner"]
    N --> V2["Provision proper topology"]
    M --> V3["Align contract, policy, or migration"]
    V --> R["Redeploy + verify routing, consumers, data"]
    V2 --> R
    V3 --> R
```

## 12. Hands-On: Intentionally Triggering Conflicts in a Demo Environment

Perform labs on a **dedicated test broker**, never on business queues holding live data.

### Step 1: Create the Broker and Vhost

```bash
docker run -d --name rabbitmq-declaration-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management

docker exec rabbitmq-declaration-lab rabbitmqctl add_vhost orders-dev
docker exec -it rabbitmq-declaration-lab rabbitmqctl add_user orders_topology
docker exec rabbitmq-declaration-lab rabbitmqctl set_permissions \
  -p orders-dev orders_topology \
  '^orders[.](events|created)$' \
  '^orders[.]created$' '^orders[.]events$'
```

Default ports: AMQP 5672, Management 15672. Run in a Docker environment where those ports are free; `add_user` prompts for a password interactively.

### Step 2: Declare the Standard Topology

Create a Spring Boot project with the RabbitMQ starter, the `OrdersTopology` bean from Section 2, and `application-topology.yml` from Section 7. Provide the `orders_topology` password via `RABBITMQ_PASSWORD` and run the app until it opens a RabbitMQ connection.

Verify in Management under vhost `orders-dev`: `orders.events` is a durable direct exchange, `orders.created` is a durable queue, and the binding uses key `created`.

### Step 3: Trigger a 406 Error and Observe

Only in a demo branch, edit the bean:

```java
@Bean
Queue ordersQueue() {
    // INTENTIONALLY WRONG: broker already created durable=true.
    return QueueBuilder.nonDurable("orders.created").build();
}
```

Start this version and look in the logs for `PRECONDITION_FAILED - inequivalent arg 'durable'`. Check RabbitMQ Management: the existing queue still has `durable=true`. Then **revert the code back to `QueueBuilder.durable(...)`** and confirm declaration succeeds.

### Step 4: Trigger a 403 Error Due to Missing `configure`

Create a consumer user with read-only permissions:

```bash
docker exec -it rabbitmq-declaration-lab rabbitmqctl add_user orders_consumer
docker exec rabbitmq-declaration-lab rabbitmqctl set_permissions \
  -p orders-dev orders_consumer '^$' '^$' '^orders[.]created$'
```

Switch Spring credentials to `orders_consumer` while **keeping `dynamic=true` and the topology beans**. During auto-declare, you will see permission errors on declare/bind instead of a 406 mismatch. Observe whether the error occurs on the exchange, queue, or binding.

Proper fix: provisioning already completed in Step 2, so set `dynamic=false`, remove any custom auto-declaring `RabbitAdmin`, and keep the runtime listener `@RabbitListener(queues = "orders.created")`. The account holding only `read` on the queue can then consume, provided the queue and binding already exist and the broker/client support the required permission checks for passive commands.

### Step 5: Verify Messages Route and Consume

Use a publisher with `write` permission on `orders.events` to send a message with routing key `created`. The consumer receives the message from `orders.created`; verify in RabbitMQ Management that `Ready/Unacked` drops once processing/ACK completes.

**Expected lab outcome:** you distinguish the two error patterns by reply code and root cause, fixing them by **aligning the topology contract** and **separating runtime/provisioning permissions**. Afterward, stop/remove the test broker per your cleanup process so it does not interfere with other local environments.

## 13. Advanced Production Scenarios

### Multiple Application Versions Coexisting

During rolling deployments, old and new versions can run concurrently. If they declare **the same queue name with different arguments**, whichever starts first does not resolve the conflict for the other; the remaining instances will receive `406`. Ensure topology schemas stay compatible across rollouts or move queues/exchanges to versioned names with a cutover plan.

### Permission Changes While Connections Are Open

A user may be granted additional permissions while an existing channel still reflects cached access control decisions. After adjusting permissions, reconnect to confirm they take effect and verify containers re-register properly. During credential rotation, ensure new connections succeed before closing old ones.

### DLX, Retries, and Quorum Queues

When queues have DLX, retry TTL, delivery limits, or quorum type, conflicts can occur in **arguments of the main queue, retry queue, DLQ, or DLX exchange**. Audit **the entire topology chain**. Changing retry policies may cause some messages to be dead-lettered sooner; never modify or delete a queue just to clear alerts without assessing the impact on in-flight messages.

### Permissions for the Default Exchange

RabbitMQ maps the empty default exchange name (`""`) to `amq.default` during ACL checks. Producers publishing directly via the default exchange may require `write` on `amq.default`; having `write` only on `orders.events` is not enough for default-exchange publishing.

### Readiness Cannot Rely on Connection Alone

An AMQP connection can open while a missing binding still allows a producer to publish successfully at the protocol level without routing any message. For critical flows, combine monitoring declaration events, checking consumer counts, publishing with `mandatory` + returns/publisher confirms, and end-to-end routing checks. Publisher confirms **do not by themselves guarantee** a message reached the intended queue.

## 14. Quick Troubleshooting Table

| Symptom | First cause to check | Proper fix |
|---|---|---|
| `inequivalent arg 'durable'` | Queue durable flag mismatch | Fix code to match; do not delete queues holding data |
| `inequivalent arg 'x-queue-type'` | Queue type mismatch | Migrate to a new queue; do not convert type in place |
| `inequivalent arg 'x-message-ttl'` | Code and broker have inequivalent TTL arguments | Use a policy if appropriate; remove conflicting hardcoded argument |
| `inequivalent arg 'type'` on exchange | Exchange name exists with a different type | Align exchange type or version it |
| `ACCESS_REFUSED` on `queue.declare` | User lacks `configure` on the queue | Split provisioning or grant scoped `configure` |
| `ACCESS_REFUSED` on `queue.bind` | Missing `write` on queue or `read` on source exchange | Grant binding permissions on the exact resources |
| `ACCESS_REFUSED` on `basic.consume` | Missing `read` on queue | Fix vhost/resource ACL |
| `NOT_FOUND` on `basic.consume` | Queue missing or wrong vhost | Provision beforehand; check name/vhost |
| App reports no errors yet consumer gets nothing | `RabbitAdmin` disabled/ignoring exceptions; missing queue | Check declaration events, beans, health, broker state |
| One instance runs, another gets 406 | Two deployments carry conflicting topology contracts | Align versions/config; fix rollout |
| Still seeing 403 after changing permissions | Wrong vhost/regex or connection cached permissions | Verify actual permissions; perform controlled reconnect |
| DLX doesn't work after config change | DLX undeclared/binding missing, or wrong permissions/arguments/policy | Audit entire retry/DLX topology and effective policy |

## 15. Self-Check Questions

1. Why is redeclaring an existing queue valid when attributes match, yet returns `406 PRECONDITION_FAILED` if `durable` changes?
2. If the broker has a quorum queue and code declares a classic queue with the same name, does increasing `configure` permission solve it?
3. What permissions on the queue and exchange are required by `queue.bind("orders.created", "orders.events", "created")`?
4. Why can a user with only `read` permission on a queue hit `ACCESS_REFUSED` when Spring Boot starts up?
5. What is the difference between `spring.rabbitmq.dynamic=false` and `RabbitAdmin#setIgnoreDeclarationExceptions(true)`?
6. If an admin sets `ignoreDeclarationExceptions=true` and a mandatory queue fails to declare, is the system automatically safe?
7. Why should TTL be managed via policies, and why can a hardcoded `x-message-ttl` prevent a user policy from taking effect?
8. What must be done if `orders.created` needs to change from classic to quorum while preserving waiting messages?
9. Can there be an `orders.created` queue in vhost `orders-dev` and another queue of the same name in `orders-prod`?
10. When logs only show `AmqpException`, what root-cause details distinguish 403, 404, and 406?

**Suggested answers:** (1) RabbitMQ checks equivalence against existing resource attributes; (2) no, queue type is immutable; (3) `write` on destination queue and `read` on source exchange; (4) Spring's `RabbitAdmin` auto-declaration requires `configure`; (5) the former disables creating Boot's default admin, while the latter still declares and suppresses errors; (6) no, effective topology must be verified; (7) policies are more flexible, and client x-arguments normally take precedence; (8) versioned migration, drain/backfill, and cutover; (9) yes, the two vhosts are isolated; (10) `reply-code`, `reply-text`, command, resource name, and vhost.

## 16. Key Takeaways

- **`406 PRECONDITION_FAILED`** indicates inequivalent declaration attributes; **`403 ACCESS_REFUSED`** indicates a permission error; **`404 NOT_FOUND`** indicates a missing resource. Read the root cause before changing anything.
- `configure` is required to declare exchanges/queues; `queue.bind` requires **`write` on queue** and **`read` on exchange**; publishing requires `write` on exchange, and consuming requires `read` on queue.
- `RabbitAdmin` can auto-declare topology beans on connection open; `spring.rabbitmq.dynamic=false` disables Boot's default `AmqpAdmin`, but does not disable custom admins.
- `ignoreDeclarationExceptions` allows declaring subsequent items after a failure; it **does not resolve conflicts or grant missing permissions**.
- Use a **consistent topology contract**, policies for dynamically updated parameters, and controlled migrations for immutable changes.
- Separate **provisioning** from **runtime** so producers/consumers hold least-privilege permissions; verify results on the broker and via end-to-end publish/consume tests.

## References

- [RabbitMQ — Queues: Declaration and Property Equivalence](https://www.rabbitmq.com/docs/queues): property equivalence, `PRECONDITION_FAILED`, x-arguments, policies, and queue types.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): `configure/write/read` permission table by AMQP 0-9-1 command, including `queue.bind` and passive declaration.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): vhosts, default queue type, and resource scoping.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user policies, operator policies, and dynamic configuration.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables`, `ignoreDeclarationExceptions`, conditional declaration, and `DeclarationExceptionEvent`.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): AMQP 0-9-1 starter, Spring Boot auto-configuration, and broker topology.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.dynamic` and connection properties.
- [Spring AMQP — Resilience](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener recovery and automatic declaration upon connection recovery.
