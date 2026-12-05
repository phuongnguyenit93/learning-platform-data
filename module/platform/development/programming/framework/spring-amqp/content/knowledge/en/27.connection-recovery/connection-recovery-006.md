# Re-Declaring Exchanges, Queues, and Bindings When Needed

## 1. Scenario: The Application Reconnected, Yet Still Receives No Messages

In a system using **Spring AMQP** and **RabbitMQ**, `RabbitTemplate` sends messages to an exchange; the exchange uses bindings to route to queues; and `@RabbitListener` receives and processes deliveries from a queue. After a broker restart or network outage, an application can reconnect successfully yet still run into issues:

- `@RabbitListener` repeatedly reports **the queue does not exist**.
- `RabbitTemplate` reports a missing exchange, or publishing succeeds yet messages **never reach the queue** because of a missing binding.
- A temporary `exclusive`/`auto-delete` queue disappeared when the connection dropped.
- The broker returns `PRECONDITION_FAILED` because the application declared a queue with the same name but changed its queue type or `x-message-ttl`.

To recover properly, separate two tasks: **restoring connections/channels** and **restoring topology** (exchanges, queues, bindings). In Spring AMQP, `CachingConnectionFactory` handles the connection lifecycle, while `RabbitAdmin` declares matching infrastructure objects when a connection is established. However, auto-declaration only applies under specific conditions and **does not guarantee lost messages will reappear**.

This lesson belongs to the **Connection Recovery** chapter of the `SPRING_AMQP` module. It focuses on **when exchanges, queues, and bindings need re-declaring; how Spring AMQP performs it; when manual intervention is required; and how to avoid unintended topology changes on a running system**.

## 2. Topology Definitions and Component Durability

A minimal pipeline:

```mermaid
flowchart LR
    P["Producer / RabbitTemplate"] -->|"publish<br/>routing key: jobs.run"| X["Direct exchange<br/>jobs.work.x"]
    X -->|"binding: jobs.run"| Q["Queue<br/>jobs.work.q"]
    Q -->|"delivery"| C["@RabbitListener"]
    C -->|"ACK on completion"| Q
```

Each of the three declarable objects has a distinct role:

| Object | Role | When Missing |
| --- | --- | --- |
| **Exchange** | Accepts publishes and routes by exchange type and routing key | Publishing to a non-existent exchange is rejected by the broker and closes the channel |
| **Queue** | Stores routed messages until consumed or discarded | Consumers cannot consume from a non-existent queue |
| **Binding** | Rule connecting an exchange to a queue or another exchange | Exchange and queue both exist, yet messages never reach the queue for the intended routing key |

**Durable** is an exchange/queue attribute: the object is configured to survive a broker restart. **Persistent** is a message delivery mode attribute: helps persist messages safely when routed to a suitable queue. They do not substitute for one another.

| Queue/Exchange Type | After Broker Restart | After Client Connection Loss |
| --- | --- | --- |
| Durable exchange | Typically still exists | Still exists; does not necessarily need recreation |
| Durable, non-exclusive, non-auto-delete queue | Typically still exists | Still exists |
| Non-durable queue | May be deleted on broker restart | Does not disappear solely from one client disconnect unless other conditions apply |
| `exclusive=true` queue | Not for durable storage | Deleted when the **owning connection** closes or drops |
| `auto-delete=true` queue | Not a long-term preservation mechanism | Deleted once it has had a consumer and the **last consumer** cancels; connection loss can trigger this |
| Binding | Depends on existence of linked objects and broker state | Lost when either endpoint is deleted; must be recreated alongside queue/exchange |

In particular, **both the exchange and queue can exist while the binding is missing**. Never conclude topology is healthy solely by checking that a queue appears in the Management UI.

### Topology Recovery vs. Message Recovery

Declaring a queue with the same name recreates an **empty queue object**; it does not bring back messages that were inside a deleted queue. When a temporary queue is deleted, any remaining messages in it are usually lost too. When a consumer disconnects while holding unacked deliveries, the broker can requeue those messages **if the queue still exists**. Publisher confirms, consumer ACKs, retries, and idempotency must still be designed separately.

## 3. `RabbitAdmin` Automatically Re-Declares on Connection Establishment

Spring AMQP uses `RabbitAdmin` (implementing `AmqpAdmin`) to declare `Exchange`, `Queue`, `Binding`, and `Declarables` beans inside the Spring `ApplicationContext`.

With `CachingConnectionFactory` in **`CHANNEL`** cache mode (the default), `RabbitAdmin`:

1. Registers a listener watching connection creation.
2. When the first connection to the broker opens, locates declarable infrastructure beans in the context.
3. Sends exchange, queue, and binding declarations to the broker.
4. When a broken connection is re-established, re-declares the managed resources accordingly.

This process is **lazy**: having a `RabbitAdmin` bean does not mean declaration commands have been sent if no broker connection has opened yet. In Spring Boot with `spring-boot-starter-amqp`, `spring.rabbitmq.dynamic=true` (the default) lets Boot auto-create an `AmqpAdmin` bean when appropriate and none is supplied by the app.

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    dynamic: true
    listener:
      simple:
        acknowledge-mode: auto
```

> **Important condition:** Spring AMQP's connection-listener auto-declaration works when `CachingConnectionFactory` uses `cacheMode=CHANNEL`. If you switch to `CONNECTION` cache mode, **do not assume the same auto-declare behavior as shown here**. Verify how topology is managed for that setup.

Spring AMQP already handles its own connection/channel recovery. Do not additionally enable **RabbitMQ Java client automatic topology recovery** "just to be safe," because the two mechanisms can overlap. For standard Spring Boot apps, rely on `CachingConnectionFactory`, listener containers, and `RabbitAdmin` as managed by Spring.

### When Does `RabbitAdmin` **Not** Know What to Create?

```java
@RabbitListener(queues = "jobs.work.q")
public void receive(String jobId) {
    // Process job
}
```

`@RabbitListener(queues = "...")` above only **references the queue name** to subscribe. That string **does not automatically create** exchange, queue, and binding beans in the context. If the broker lacks the queue or its binding, specifying the queue name in the annotation alone is insufficient.

For `RabbitAdmin` to actively manage topology, **declare the infrastructure beans** (or use `@QueueBinding`/`queuesToDeclare` on the annotation where appropriate).

## 4. Full Example: A Redeclarable Durable Topology

Suppose the system accepts report-generation requests. Producers send to `jobs.work.x` with routing key `jobs.run`; listeners read from `jobs.work.q`. When a message cannot be processed and is rejected with `requeue=false`, it dead-letters to `jobs.dead.q`.

### 4.1. Declaring with `Declarables`

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JobsTopology {

    @Bean
    public Declarables jobsDeclarables() {
        DirectExchange workExchange =
                new DirectExchange("jobs.work.x", true, false);
        DirectExchange deadExchange =
                new DirectExchange("jobs.dead.x", true, false);

        Queue workQueue = QueueBuilder.durable("jobs.work.q")
                .deadLetterExchange("jobs.dead.x")
                .deadLetterRoutingKey("jobs.failed")
                .build();

        Queue deadQueue = QueueBuilder.durable("jobs.dead.q").build();

        return new Declarables(
                workExchange,
                deadExchange,
                workQueue,
                deadQueue,
                BindingBuilder.bind(workQueue)
                        .to(workExchange).with("jobs.run"),
                BindingBuilder.bind(deadQueue)
                        .to(deadExchange).with("jobs.failed")
        );
    }
}
```

`Declarables` registers multiple AMQP objects inside a single bean. When `RabbitAdmin` scans the context, it processes these objects and declares them on the broker. The exchanges and queues here are all **durable**; re-declaring with the same names and attributes is safe and idempotent.

Flow:

```mermaid
flowchart TD
    TX["jobs.work.x"] -->|"jobs.run"| WQ["jobs.work.q (durable)"]
    WQ --> L["@RabbitListener"]
    L -->|"ACK"| OK["Completed"]
    L -->|"reject(false)"| DX["jobs.dead.x"]
    DX -->|"jobs.failed"| DQ["jobs.dead.q (durable)"]
```

If an existing queue changes from **no DLX** to having `x-dead-letter-exchange`, RabbitMQ may reject it for inequivalent arguments. That is a **topology schema change**, not routine connection recovery. Prefer RabbitMQ policies and a migration plan instead of abruptly overwriting existing definitions.

### 4.2. Listener and Producer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class JobsListener {

    @RabbitListener(queues = "jobs.work.q")
    public void handle(String jobId) {
        // Illustrative; production code must persist business state
        // and enforce idempotency by jobId.
        System.out.println("Processing " + jobId);
    }
}
```

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class JobsPublisher {
    private final RabbitTemplate rabbitTemplate;

    public JobsPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void submit(String jobId) {
        rabbitTemplate.convertAndSend(
                "jobs.work.x", "jobs.run", jobId);
    }
}
```

When the application starts, a connection opens and `RabbitAdmin` gets a chance to declare topology before or as listeners start consuming. If the broker is offline, the app may hit listener startup or publish errors; when the broker returns, recovery and declaration follow container lifecycle and settings.

**Do not mistake this for a delivery guarantee:** `convertAndSend(...)` here only shows the happy path. Critical flows need **publisher confirms**, `mandatory=true` with returned messages, uncertain-outcome handling, and `deliveryMode=PERSISTENT`. Re-declaring exchanges/queues **does not resend messages a producer failed to publish**.

## 5. Three Distinct Recovery Scenarios

### 5.1. Broker Restarts While Durable Topology Remains Intact

If the broker restarts cleanly and durable exchanges/queues/bindings are restored from broker metadata, `RabbitAdmin` can send equivalent declarations when the connection reopens. Seeing identical names and attributes, the broker accepts them idempotently.

```text
Before restart:
  jobs.work.x ──jobs.run──> jobs.work.q

Broker restart:
  Old connection closes; consumers pause.

After restart:
  Broker reloads durable topology.
  CachingConnectionFactory creates a new connection.
  RabbitAdmin declares topology defined in the Spring context.
  Listener container restores consumers when ready.
```

In this case, **never delete and recreate queues**. Deleting a queue to "fix errors" can wipe queued messages.

### 5.2. `exclusive`/`auto-delete` Queue Gets Deleted

Suppose an instance creates a temporary queue for signals, tied to its connection. When the connection drops, the broker deletes the queue and its bindings. After reconnecting, restoring the connection alone is **not enough**: the queue must be recreated and its binding restored.

`RabbitAdmin` handles this if the queue and binding are Spring context `Declarable` beans. For temporary queues, **`AnonymousQueue`** is often convenient because Spring generates a unique name at bean creation and retains that name throughout the application context's lifetime, aiding recovery after reconnect without updating references.

### 5.3. Queue Deleted While the Connection Remains Alive

Not every disappearing queue coincides with a **new connection**. An administrator might delete a queue via the Management UI or a script while the application stays connected.

`RabbitAdmin` does not continuously poll every queue on the broker. Without a new connection event, do not expect it to immediately notice and recreate arbitrary deleted topology. Listener containers have mechanisms to detect missing queues and re-declare via `RabbitAdmin` during consumer startup/recovery, depending on container configuration, selected `RabbitAdmin`, and queue state.

When active intervention is required, you can invoke `RabbitAdmin.initialize()` to re-declare admin-managed beans (see section 7). First determine **why the topology was deleted**: if an intentional deployment removed it, recreating it automatically could conflict with a migration plan.

## 6. Temporary Queue Example: `AnonymousQueue` and Binding

An instance needs to receive internal configuration broadcasts. Each instance wants its own private queue and does not need messages retained once the instance stops.

```java
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InstanceSignalTopology {

    @Bean
    public FanoutExchange instanceSignalExchange() {
        return new FanoutExchange("instances.signals.x", true, false);
    }

    @Bean
    public AnonymousQueue instanceSignalQueue() {
        return new AnonymousQueue();
    }

    @Bean
    public Binding instanceSignalBinding(
            AnonymousQueue instanceSignalQueue,
            FanoutExchange instanceSignalExchange) {
        return BindingBuilder.bind(instanceSignalQueue)
                .to(instanceSignalExchange);
    }
}
```

`AnonymousQueue` defaults to **non-durable, exclusive, auto-delete**, with a Spring-generated name like `spring.gen-...`. If the application context remains alive and the connection reopens, `RabbitAdmin` can re-declare the same queue name and binding. If the application context **is recreated after a process restart**, a new queue name is typically generated—which fits ephemeral queues well.

To have the listener reference this bean rather than hardcoding a name:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InstanceSignalListener {
    @RabbitListener(queues = "#{instanceSignalQueue.name}")
    public void receive(String payload) {
        System.out.println("Signal: " + payload);
    }
}
```

Spring Expression Language reads the actual name from the `instanceSignalQueue` bean, keeping the listener aligned with what `RabbitAdmin` declares. Never use an `exclusive` queue as a **shared work queue** across instances: other connections will be rejected with `RESOURCE_LOCKED`, and queued messages will vanish when the owning connection drops.

### `auto-delete` vs. `x-expires`

- `auto-delete=true`: the queue is generally deleted when the **last consumer disconnects** after the queue has had at least one consumer.
- `x-expires`: expires the queue after a period of **inactivity**, often used to garbage-collect temporary queues.
- `x-message-ttl`: bounds the lifetime of **messages** inside the queue; does not automatically delete the queue itself.

Changing arguments arbitrarily on an existing queue triggers declaration mismatches. For dynamic topology, establish clear ownership and cleanup rules.

## 7. When to Invoke `RabbitAdmin` Manually?

Spring context beans fit relatively static topology. Some systems must declare queues dynamically at runtime, such as creating a dedicated queue per tenant. In those cases, `AmqpAdmin` exposes direct APIs:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.stereotype.Service;

@Service
public class TenantTopologyService {
    private final AmqpAdmin admin;

    public TenantTopologyService(AmqpAdmin admin) {
        this.admin = admin;
    }

    public void declareTenantQueue(String tenantId) {
        // Accept only validated, normalized tenantIds.
        if (!tenantId.matches("[a-zA-Z0-9_-]{1,32}")) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        String exchangeName = "tenant.jobs.x";
        String queueName = "tenant." + tenantId + ".jobs.q";
        String routingKey = "tenant." + tenantId + ".run";

        DirectExchange exchange =
                new DirectExchange(exchangeName, true, false);
        Queue queue = QueueBuilder.durable(queueName).build();

        admin.declareExchange(exchange);
        admin.declareQueue(queue);
        admin.declareBinding(
                BindingBuilder.bind(queue).to(exchange).with(routingKey));
    }
}
```

The code above **creates infrastructure immediately on the broker when called**. If the application only calls `admin.declare...` once and later loses its connection, **by default `RabbitAdmin` only re-declares Spring context beans**; manually declared resources are **not automatically registered for recovery**.

Since Spring AMQP 2.4, `RabbitAdmin` provides an option:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitAdminConfiguration {

    @Bean
    public RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
        RabbitAdmin admin = new RabbitAdmin(connectionFactory);
        admin.setRedeclareManualDeclarations(true);
        return admin;
    }
}
```

With `setRedeclareManualDeclarations(true)`, that admin **also tracks `Declarable` instances declared via its API** so they are re-declared on connection recovery. You must invoke manual commands on the **same `RabbitAdmin` bean**. If the app defines multiple `RabbitAdmin` beans, make injection explicit so multiple admins do not manage infrastructure unpredictably.

> **Do not overuse:** keeping every dynamic queue in admin memory over years can bloat the declaration list. Long-lived tenant queues are often better managed via a registry/database or external provisioning. Remove declarations from recovery tracking once infrastructure is intentionally decommissioned.

### Re-Running Bean Declarations via `initialize()`

If you need to re-initialize topology from configured beans, you can use:

```java
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.stereotype.Service;

@Service
public class TopologyRepairService {
    private final RabbitAdmin admin;

    public TopologyRepairService(RabbitAdmin admin) {
        this.admin = admin;
    }

    public void repairManagedTopology() {
        admin.initialize();
    }
}
```

`initialize()` resends declarations managed by that admin at that moment; it does not restore deleted messages, bypass broker attribute equivalence checks, or fix permission errors. Call it only after understanding why topology went missing; never call it in an infinite loop hammering the broker.

When using **multiple connection factories**, **multiple virtual hosts**, or **multiple `RabbitAdmin` beans**, specify clearly which admin owns which objects. `Declarable` objects let you set permitted admins (`setAdminsThatShouldDeclare(...)`) or disable auto-declaration (`setShouldDeclare(false)`). `RabbitAdmin` also offers `explicitDeclarationsOnly` to manage only explicitly assigned beans. This is a topology ownership concern, not a message retry mechanism.

## 8. Topology Changes Are Not Connection Recovery

Calling `queue.declare` or `exchange.declare` with an existing name **does not make the broker overwrite the old config**. RabbitMQ enforces attribute equivalence:

```text
Previous deploy:
  queue jobs.work.q
  durable=true
  x-message-ttl: (none)

New deploy:
  queue jobs.work.q
  durable=true
  x-message-ttl=60000

Possible result:
  channel error 406 PRECONDITION_FAILED
  inequivalent arg 'x-message-ttl' for queue 'jobs.work.q'
```

Common attributes that trigger mismatches:

| Attribute | Example Change | How to Handle |
| --- | --- | --- |
| `durable`, `autoDelete`, `exclusive` | Changing a durable queue to exclusive under the same name | Create a new resource or run a controlled migration |
| `x-queue-type` | Classic to quorum | Plan a queue migration; do not treat as restart repair |
| `x-message-ttl` or `x-max-length` | Adding or editing message limits | Prefer RabbitMQ policies where appropriate; verify equivalence |
| DLX/routing key | Adding `x-dead-letter-exchange` | Use policies or migration; check impact on queued messages |
| Exchange `type`/durability | Switching direct to topic with the same name | Replace exchange via a proper cutover plan |
| Virtual host/permissions | App points to a different vhost | Configure the right vhost and permissions; avoid deleting old resources by mistake |

If `RabbitAdmin` encounters a declaration error, by default it may **abort remaining declarations**, leaving subsequent queues undeclared as well. `RabbitAdmin#setIgnoreDeclarationExceptions(true)` (or the per-`Declarable` option) logs and continues, yet **does not resolve the mismatch**. In environments requiring strict topology consistency, **surface the error clearly** and fix config/infrastructure instead of masking issues globally.

Spring AMQP also emits `DeclarationExceptionEvent` when a declaration fails. Use this event for metrics, alerting, and diagnostics—never have the application automatically delete a queue upon receiving the exception.

## 9. Not Every "Missing Queue" Means RabbitMQ Is Down

When a listener reports a missing queue, classify the cause first:

| Symptom | Likely Cause | Verification |
| --- | --- | --- |
| `NOT_FOUND - no queue` | Queue not created; created on wrong vhost; queue deleted | Check vhost, queue list, and bean declarations |
| `NOT_FOUND - no exchange` on publish | Exchange undeclared or wrong name/vhost | Inspect exchange and publish target |
| Messages never arrive even if publish confirms | Wrong or missing binding or routing key | Check exchange type, bindings, and `mandatory`/returns |
| `PRECONDITION_FAILED - inequivalent arg` | Existing queue/exchange has different attributes | Compare old vs. new definitions; prepare migration |
| `RESOURCE_LOCKED` | Another connection owns the exclusive queue | Check `exclusive`, owning connection, and queue name |
| `ACCESS_REFUSED` / `403` | RabbitMQ user lacks configure/read/write permissions or wrong vhost | Check user permissions and vhost |
| Repeated reconnects with no declarations | Missing `RabbitAdmin`, `dynamic=false`, non-context bean, or different cache mode | Check `AmqpAdmin` bean, cache mode, and ownership |
| Queue created via `admin.declareQueue(...)` does not recover | Manual declarations are not tracked by default | Register as managed beans or enable `redeclareManualDeclarations` |
| Queue returned, but old messages are gone | Ephemeral queue was deleted or messages were not durably published | Audit queue lifetime, confirms, and producer logs/journal |

### Investigation Order

1. Confirm the app connects to the right **host, port, virtual host, and RabbitMQ user**.
2. Verify `jobs.work.x`, `jobs.work.q`, and binding `jobs.run` all exist **inside the same vhost**.
3. Compare queue/exchange attributes against deployed beans.
4. Confirm the app has a `RabbitAdmin`, uses an appropriate `CachingConnectionFactory`, and opened a fresh connection after the outage.
5. Check logs/`DeclarationExceptionEvent`, plus `404 NOT_FOUND`, `403 ACCESS_REFUSED`, and `406 PRECONDITION_FAILED` errors.
6. Only after identifying the root cause should you run `initialize()` or restart listeners; never delete queues blindly to test.

If queues are managed via **IaC** (Terraform/operator/Helm/definitions import), establish a single source of truth. Letting both Spring AMQP and an IaC tool declare the same name with conflicting attributes causes recurring failures on every reconnect.

## 10. Listener Containers and Recovering Missing Queues

Spring AMQP listener containers attempt to recreate consumers when connections drop. Additionally, for certain temporary or `auto-delete` queues, the container can use `RabbitAdmin` during **container startup** to re-declare missing queues. This differs from the connection-creation declaration callback.

Example configuration for environments where the broker starts slowly:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        missing-queues-fatal: false
```

Setting `missing-queues-fatal=false` lets the listener container **keep attempting recovery** when queues are not yet ready instead of treating a missing queue as immediately fatal. This is not a full provisioning engine: if **no queue/binding definition exists** or the broker rejects it for permissions/mismatches, retrying indefinitely just repeats the error.

In complex setups with multiple `RabbitAdmin` beans, the listener container may need the **right admin explicitly assigned** to re-declare temporary queues. Check `autoDeclare`, `missingQueuesFatal`, and declaration retry/backoff properties for your container type (`SimpleMessageListenerContainer` vs. `DirectMessageListenerContainer`) and Spring AMQP version.

### When Should the System Self-Recover?

**Appropriate** when the broker was temporarily offline, connectivity returns, the application owns the topology, and redeclaration is attribute-equivalent.

**Requires operational intervention** when a queue has misconfigured arguments, missing permissions, a changed queue type, intentional routing changes, or a shift in topology ownership. Retrying cannot make an invalid declaration valid.

## 11. Hands-On Lab: Observing Re-Declaration After Failures

Prepare RabbitMQ (with the management plugin if inspecting via UI) and a Spring Boot app with `spring-boot-starter-amqp`, `JobsTopology`, `JobsListener`, `JobsPublisher`, and RabbitMQ permissions to declare exchanges, queues, and bindings.

**Exercise A — Initial Startup**

1. Start the broker, then the application.
2. Wait for the app to open a connection. Open Management UI and locate `jobs.work.x`, `jobs.work.q`, `jobs.dead.x`, and `jobs.dead.q`.
3. Verify bindings `jobs.work.x --jobs.run--> jobs.work.q` and `jobs.dead.x --jobs.failed--> jobs.dead.q`.
4. Call `jobsPublisher.submit("job-42")`; observe the listener receiving and ACKing it.

**Exercise B — Broker Restart**

1. Keep the application running and restart the broker.
2. Observe connection failure/reconnect logs and listener consumer recovery.
3. Verify durable topology remains intact after restart; publish `job-43`.
4. If publishing during the outage, handle exceptions and verify publish outcomes before retrying, since resending after a lost confirmation can create duplicates.

**Exercise C — Temporary Queue Deleted**

1. Add `InstanceSignalTopology` and its listener, then start the app.
2. Record the generated `spring.gen-...` queue name and its binding.
3. Close the connection owning the queue and let Spring open a new connection.
4. Confirm the temporary queue is re-declared with the same name **while the application context stays alive**; check the `instances.signals.x` binding returns.
5. Restart the entire process: a new `AnonymousQueue` typically gets a new name and carries no old messages.

**Exercise D — Queue Deleted While Connection Is Alive**

1. In an isolated test environment, pause consumers and delete a **test queue with no data worth keeping**.
2. Observe how the listener checks for missing queues and whether container restart re-declares it.
3. If needed, invoke `TopologyRepairService.repairManagedTopology()` to call `RabbitAdmin.initialize()`, then re-verify both the **queue and binding**.
4. Send a new message and confirm proper routing. Recreating the queue does not bring back messages lost with the deleted queue.

**Exercise E — Mismatch to Understand `PRECONDITION_FAILED`**

1. Create `jobs.work.q` with a different TTL in a test environment.
2. Deploy a Spring config defining the same name with a non-equivalent TTL.
3. Observe the broker rejecting the declaration and closing the channel.
4. Restore **the matching definition or follow a migration process**—never delete a queue holding data just to clear the error.

### Checking via CLI in a Test Environment

If you have access to RabbitMQ CLI tools inside the container/broker:

```bash
rabbitmqctl list_queues -p / name durable auto_delete exclusive messages consumers
rabbitmqctl list_exchanges -p / name type durable auto_delete
rabbitmqctl list_bindings -p / source_name destination_name routing_key
```

These commands **read broker state**; they neither create nor delete queues. For Dockerized brokers, run them inside the RabbitMQ container or use the management UI/API.

Also track connection/channel counts, consumer counts, `messages_ready`, `messages_unacknowledged`, declaration failure logs, and publisher return rates. Even a completely declared topology will not process traffic if no consumers are attached or producers publish with the wrong routing key.

## 12. Production Readiness Checklist

| Decision | Verification Required |
| --- | --- |
| Who owns topology? | Choose Spring `RabbitAdmin`, broker definitions, or IaC as the single source of truth; avoid conflicting definitions |
| Must queues survive restarts? | Use durable queues/exchanges; set persistent delivery and configure publisher confirms properly |
| Is the queue tied to one instance? | Consider `AnonymousQueue` for ephemeral queues; never use it for shared work queues |
| Are there multiple app instances? | Align queue definitions across replicas; never share an exclusive queue name across connections |
| Are there multiple brokers/vhosts? | Wire each `Declarable` group to the right connection factory/admin and permissions |
| Are there manual declarations? | Declare via config beans or enable `redeclareManualDeclarations` on the **same admin** |
| Are TTL, DLX, or queue types changing? | Design migrations/policies; never rely on auto-redeclaration to fix mismatches |
| Could connections drop while publishing? | Catch exceptions, enable publisher confirms/returns, use backed-off retries and idempotency |
| Could consumers lose an ACK? | Account for duplicates/redeliveries, ACK after business commit, route exhausted retries to DLQ |
| Is recovery monitored? | Add metrics, logs, and alerts for declaration failures, missing topology, and prolonged reconnects |

## 13. Common Misconceptions

1. **"Reconnecting successfully guarantees exchanges, queues, and bindings exist."** Not necessarily: topology may have been deleted or lack a binding.
2. **"Durable queues must always be recreated after a broker restart."** No: durable queues generally persist across restarts; equivalent re-declarations simply verify topology rather than deleting and recreating.
3. **"`@RabbitListener(queues = "...")` creates the queue automatically."** No: the annotation only references a queue name; creation requires beans/`@QueueBinding`/`queuesToDeclare` or external provisioning.
4. **"Everything created with `admin.declare...` recovers by default."** No: manual declarations require explicit tracking or declaration as Spring beans.
5. **"Recovering a temporary queue brings back its old messages."** No: deleting a queue deletes its contents.
6. **"Enabling `ignoreDeclarationExceptions` makes RabbitMQ apply the new config."** No: the mismatch remains and may simply be hidden in logs.
7. **"Without a binding, publishers always get an error."** No: a publish can still receive a broker confirm with no target queue; enable `mandatory` and returned messages to catch unroutable publishes.
8. **"`RabbitAdmin.initialize()` fixes permission errors and queue-type mismatches."** No: it sends declarations; the broker still enforces permissions and attribute equivalence.
9. **"Turning on RabbitMQ Java client auto-recovery as well is definitely safer."** No: Spring already manages recovery; overlapping configurations must be evaluated carefully.
10. **"Re-declaring exchanges/queues guarantees exactly-once delivery."** No: reliable delivery also requires ACKs, retries, DLQs, and business-layer idempotency.

## 14. Self-Check Questions

1. Distinguish **connection recovery** from **topology recovery** after a RabbitMQ restart. What roles do `CachingConnectionFactory` and `RabbitAdmin` play?
2. A durable queue can survive a broker restart yet consumers still fail. What components besides the queue must you inspect?
3. Why is `@RabbitListener(queues = "jobs.work.q")` not enough to create the exchange, queue, and binding?
4. When does `RabbitAdmin` auto-declare beans? Which `CachingConnectionFactory` cache mode supports this lazy auto-declaration?
5. Upon connection loss, how does `AnonymousQueue` differ from a durable queue in lifecycle and data retention?
6. What does a queue created at runtime via `AmqpAdmin.declareQueue(...)` need in order to be re-declared by `RabbitAdmin` after reconnect?
7. When a queue exists but its binding is missing, is a publisher confirm enough to guarantee the consumer will receive the message?
8. Why can changing `x-message-ttl` in code trigger `PRECONDITION_FAILED` from the broker? How should migrations or policies handle this?
9. When a queue is deleted while the connection stays alive, why isn't `RabbitAdmin` guaranteed to recreate it immediately? When would you consider calling `initialize()`?
10. Plan sequential tests for: broker loss, temporary-queue connection loss, missing binding, argument mismatch, and missing `configure` permissions.

**Key takeaway:** Re-declaring exchanges, queues, and bindings is **topology recovery**, not message recovery or transaction safety. With Spring AMQP, the cleanest approach is having `RabbitAdmin` manage `Declarable` beans and re-declare them when connectivity returns. Pay close attention to ephemeral queues, manual declarations, attribute equivalence, RabbitMQ permissions, and verifying the **full exchange → binding → queue path** after an outage.

### Official References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): reconnecting and auto-declaration.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables`, manual declarations, conditional declarations, mismatches, and `redeclareManualDeclarations`.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): relationship between `CachingConnectionFactory` and Java client recovery.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): handling missing queues and `auto-delete` during listener container startup.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable, exclusive, auto-delete, arguments, and `PRECONDITION_FAILED`.
- [RabbitMQ — AMQP Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts): exchanges, queues, bindings, and declaration rules.
