# Messages Stuck in Ready Because the Listener Is Stopped or Cancelled

A very common symptom when operating **Spring AMQP** is that the producer sends successfully and RabbitMQ Management shows **`messages_ready` climbing steadily** on a queue, yet the consumer side processes zero events. Development teams often jump to "RabbitMQ is congested" or "messages aren't routing," when the real cause is simply that **`@RabbitListener` never started**, was stopped by the application, or had its **consumer cancelled by the broker** (*consumer cancellation*) after a queue deletion or channel closure.

This article belongs to the **Troubleshooting** chapter of the **SPRING_AMQP** module. We combine knowledge of `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, retries, dead-lettering, and system observability to distinguish accurately between:

- Messages sitting in the queue and currently **ready**.
- Messages already delivered to a consumer but still **unacknowledged**.
- Whether the Spring listener/container **is running or stopped**.
- Whether the broker has consumers registered on the **right queue and virtual host**.
- Whether the broker **cancelled the consumer**, closed the channel, lost the connection, or lost queue availability.
- Once the listener starts again, how the backlog drains and when duplicates may occur.

**Goal:** Establish a disciplined workflow—read metrics -> inspect topology/connection -> check listener lifecycle -> pinpoint root cause -> recover safely -> verify backlog drainage—without purging or deleting queues to mask an incident.

> Examples target Java 17+, Spring Boot 3.x, Spring AMQP 3.x, and RabbitMQ AMQP 0-9-1. Exact metric names, logs, some container properties, and recovery behaviors depend on RabbitMQ/Spring AMQP versions; verify against the actual versions you run.

## 1. Understanding Ready, Unacked, and Consumer Count Correctly

### 1.1. What States Does a Message Move Through?

```text
RabbitTemplate / publisher
          |
          v
     exchange + binding
          |
          v
     RabbitMQ queue
   +-------------------+
   | messages_ready    |  <-- message not yet delivered
   +-------------------+
          |
          | eligible consumer with credit/prefetch
          v
   +-------------------+
   | unacknowledged    |  <-- delivered, broker awaiting ACK
   +-------------------+
          |
          +--- ACK -------------> delivery settled
          |
          +--- NACK/requeue ----> may return to ready
          |
          +--- reject/no requeue -> DLX or drop per config
          |
          +--- channel lost ------> may redeliver after recovery
```

Metrics commonly displayed by RabbitMQ Management/CLI:

| Metric | Interpretation | Do NOT infer |
|---|---|---|
| `messages_ready` | Messages currently in the queue, **ready for the broker to deliver** given queue/consumer eligibility | Not the count of processed messages, and does not measure exact wait seconds |
| `messages_unacknowledged` (unacked) | Deliveries sent out without an ACK yet | Does not mean all are executing inside Java methods; some may sit buffered by prefetch |
| `messages` | Total `ready + unacked` | Does not distinguish broker backlog from consumer in-flight deliveries |
| `consumers` | Number of consumers currently registered with the broker on **this queue** | Does not guarantee every consumer is fast or is the Spring app you expect |
| Publish rate | Rate of messages entering the exchange/queue | Not the consumer business commit rate |
| Deliver/get rate | Rate of broker deliveries to consumers | Not the rate of successful business processing |
| Ack rate | Rate of consumer delivery acknowledgements | Does not prove business logic succeeded if a listener swallows exceptions |

**The strongest initial evidence for this article's topic:** On the **right queue/vhost**, `messages_ready > 0`, `consumers = 0`, and publish rate keeps rising. That means no registered consumer is pulling messages from the queue. Check for an uninitialized, stopped, or cancelled listener before raising `prefetch` or tuning SQL.

**However:** If `consumers > 0` and `ready > 0`, do not immediately assume the listener was "cancelled." Consumers may be busy, prefetch-saturated, DB-blocked, or constrained by **Single Active Consumer** where only one consumer actually receives deliveries.

### 1.2. Sample Numbers and Interpretations

| Ready | Unacked | Consumers | Primary assessment |
|---:|---:|---:|---|
| 8,000 | 0 | 0 | No registered consumers; check lifecycle, queue/vhost, registration errors |
| 8,000 | 10 | 1 | Consumer exists but capacity/ACK is slow or prefetch is full |
| 0 | 100 | 4 | Messages delivered, awaiting ACK; investigate handler/DB/prefetch |
| 0 | 0 | 2 | No visible backlog; if business state is missing, investigate publisher/routing/outbox |
| 3,000 | 0 | 2 | Consumers exist yet delivery stalls; check active consumer, queue availability, channel flow |
| 200 | 0 | 0 | Could be a DLQ/quarantine intentionally without consumers, not necessarily a production outage |

Numbers are illustrative. Compare **trends over several minutes**, not a single snapshot. On queues experiencing retry/requeue loops, ready can fluctuate rapidly while business processing still fails.

## 2. Quick Diagnostic Flowchart from RabbitMQ

When backlog rises:

```text
RabbitMQ: messages_ready rising?
         |
         v
Right vhost + right queue + queue exists?
         |
       NO --> Wrong endpoint config, queue name,
         |    topology, permissions, or viewing wrong queue
         |
        YES
         |
         v
Does broker show consumers > 0?
         |
      +--+--------------------------+
      |                             |
     NO                            YES
      |                             |
      v                             v
Listener in Spring registry?   Is unacked high?
container isRunning()?              |
      |                         +---+---+
      v                         |       |
autoStartup, @EnableRabbit,     YES     NO
component scan, stop(),         |       |
broker basic.cancel             v       v
connection/vhost,               Handler/DB/  Check active
permission, queue missing       prefetch/ACK  consumer, SAC,
      |                         recovery     network/queue
      v                             |
Restore registration                v
      |                        Real consumption capacity
      v
RabbitMQ consumers > 0?
      |
      v
Deliver/ACK rate > 0 and ready dropping?
      |
      v
Verify DB/business effect + duplicates/DLQ
```

**Note:** `consumers=0` is a **broker-side observation**. `container.isRunning()=true` is **Spring's local state**. These two can temporarily disagree: the container may be trying to reconnect, the queue may be missing, the consumer may have been cancelled, or registration has not completed yet. Combine both sides before concluding.

## 3. Step 1: Confirm the Right Queue and Virtual Host

An easily overlooked bug is the producer sending to broker/vhost A while the listener connects to broker/vhost B, with queues of the **same name** existing in both places.

### 3.1. Inspect RabbitMQ Management

On the specific queue page, record:

- Exact vhost and queue name.
- Queue type (classic/quorum/stream), state, and node/leader if applicable.
- `Ready`, `Unacked`, `Total`, consumer count.
- Publish, deliver/get, and ack rates.
- Consumer list, consumer tags, ACK mode, prefetch, and connection/channel if shown by the UI.
- Bindings: from which exchange, with which routing keys.
- Whether the queue has **Single Active Consumer** or exclusive consumers.

If consumer count is 0, do not hastily "purge ready messages"—that **destroys unprocessed backlog**.

### 3.2. Read-Only CLI for Gathering Data

Run CLI commands on an authorized node/cluster:

```bash
# Queue stats in vhost "/" (replace with actual vhost).
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers state

# Consumers currently known to the broker in vhost "/".
rabbitmqctl list_consumers -p /

# Connection metadata: verify user, vhost, and state.
rabbitmqctl list_connections name peer_host user vhost state

# Verify exchanges and bindings are defined as expected.
rabbitmqctl list_exchanges -p / name type
rabbitmqctl list_bindings -p / source_name destination_name routing_key
```

During an incident, use RabbitMQ Management API or `rabbitmqctl list_consumers` to see which connection/channel owns each consumer. Note that data from a partitioned node may not reflect the full cluster state.

**A queue having ready messages means at least one routing path placed messages into that queue.** If business code is not executing, the root cause is usually consumption or you are observing the wrong target; ready messages alone cannot prove all other routing keys or publishers work.

### 3.3. Cross-Check Spring Connection Config

Spring Boot example:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5672,rabbit-b.internal:5672
    virtual-host: /orders
    username: orders-consumer
    password: REPLACE_FROM_SECRET_MANAGER
```

When targeting one cluster, `addresses` provides failover endpoints for connect/reconnect, **not two independent brokers to fan out from**. If the app defines multiple `ConnectionFactory` beans, verify the exact `containerFactory` assigned to the listener.

Never log passwords or connection URIs with credentials. Logical broker name, vhost, queue, connection factory, and listener ID are usually enough to identify mismatches.

## 4. Step 2: Check Whether Spring `@RabbitListener` Was Created and Started

### 4.1. Cases Where a Listener Fails to Register

Example listener:

```java
@Component
public class OrdersConsumer {

    private final OrderProcessingService orderService;

    public OrdersConsumer(OrderProcessingService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
            id = "ordersCreatedListener",
            queues = "orders.created.work")
    public void consume(String eventJson) {
        orderService.process(eventJson);
    }
}
```

`OrderProcessingService` is a hypothetical business service registered as a Spring bean. Constructor injection clearly exposes the listener's dependency.

Reasons a method **fails to become an active consumer**:

1. Class lies outside Spring component-scan packages, lacks `@Component`/`@Bean`, or is excluded by `@Profile`/`@Conditional`.
2. `@RabbitListener` processing infrastructure is not enabled/configured properly. In plain Spring, `@EnableRabbit` is typically required; Spring Boot auto-configures it, yet you must still verify how the app bootstraps listener infrastructure.
3. `@RabbitListener` sits on an object not managed as a Spring bean or instantiated manually via `new`.
4. No `RabbitListenerContainerFactory` matches the specified `containerFactory` name.
5. The factory uses a `ConnectionFactory` pointing to the wrong broker/vhost or credentials lacking permissions.
6. The queue does not exist at container startup, the broker rejects consume, or topology declaration fails.
7. Duplicate listener IDs or invalid endpoint config prevent the Spring context from starting.
8. Startup was intentionally disabled via `autoStartup=false` on the annotation/factory or via lifecycle controls.

**Distinction:** An exception thrown **inside the listener method** is normally handled by the container's error/ack/retry policy and **does not permanently destroy all consumers**. If consumer count drops to 0, look for lifecycle/channel/queue events rather than blaming any random business exception.

### 4.2. `autoStartup=false` and Stopped Listeners

Example listener intentionally configured not to auto-start:

```java
@Component
public class PausedOrdersConsumer {

    @RabbitListener(
            id = "ordersCreatedListener",
            queues = "orders.created.work",
            autoStartup = "false")
    public void onOrder(String payload) {
        // App logic; method will not run until container starts.
    }
}
```

Or on the container factory configuration:

```java
@Bean("ordersListenerFactory")
SimpleRabbitListenerContainerFactory ordersListenerFactory(
        ConnectionFactory connectionFactory) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setAutoStartup(false); // Manual start only.
    factory.setConcurrentConsumers(2);
    factory.setPrefetchCount(10);
    return factory;
}
```

If using both examples in the same context, avoid defining **two listeners with the same ID**; treat them as **two alternative ways of configuring**. In an app using `@RabbitListener(..., containerFactory="ordersListenerFactory")`, a factory with auto-start disabled prevents every listener using that factory from running until explicitly started.

Spring Boot properties `spring.rabbitmq.listener.simple.auto-startup` or `spring.rabbitmq.listener.direct.auto-startup` also affect **Boot-auto-configured factories**, depending on container type. Never read YAML alone to guess final config if the app defines custom factories or bean overrides.

### 4.3. Runtime Inspection via `RabbitListenerEndpointRegistry`

Spring AMQP provides `RabbitListenerEndpointRegistry` for containers created from `@RabbitListener` endpoints:

```java
@Component
public class OrdersListenerStatus {

    private final RabbitListenerEndpointRegistry registry;

    public OrdersListenerStatus(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public boolean isRunningLocally() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersCreatedListener");

        return container != null && container.isRunning();
    }

    public void startForControlledRecovery() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersCreatedListener");

        if (container == null) {
            throw new IllegalStateException(
                    "Listener ID is not registered in the registry");
        }
        if (!container.isRunning()) {
            container.start();
        }
    }

    public void pauseByOperator() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersCreatedListener");
        if (container != null && container.isRunning()) {
            container.stop();
        }
    }
}
```

Key imports:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.stereotype.Component;
```

**Practical meaning:**

- `getListenerContainer(id) == null`: Endpoint ID is absent from the registry. Check component scan, conditions/profiles, `@RabbitListener` infrastructure, and ID; do not rush to call `start()`.
- `container.isRunning() == false`: Local container is stopped. Verify whether this is an **intentional pause** or a startup failure before starting.
- `container.isRunning() == true`: Container lifecycle is running, **not proof** that the broker accepted `basic.consume` or is delivering. Still cross-check consumer count on the queue/vhost.
- The registry covers only listener containers it manages. Containers created as **standalone beans** or via other integrations may not appear in the registry; inspect their beans/lifecycles directly.

**Warning:** Exposing `startForControlledRecovery()`/`pauseByOperator()` via a production management endpoint requires authentication, authorization, audit logs, and protection against unauthorized calls. This example illustrates lifecycle APIs, not a recommendation to expose public HTTP "start/stop listener" endpoints.

### 4.4. Spring Boot Startup Logs and Profiles

Check startup logs from before the queue began accumulating ready messages:

- Did the Spring application context initialize cleanly?
- Was the `@RabbitListener` class instantiated under the active profile?
- Does `RabbitListenerEndpointRegistry` contain the expected endpoint ID?
- Is the chosen factory simple or direct, and which connection factory does it use?
- Did the container attempt consumer registration? Is it stuck in retry/recover loops?
- Are there credential, vhost, certificate, hostname, or missing-queue errors?

You can **temporarily** enable DEBUG on relevant packages to collect lifecycle logs:

```yaml
logging:
  level:
    org.springframework.amqp.rabbit.listener: DEBUG
    org.springframework.amqp.rabbit.connection: DEBUG
    org.springframework.amqp.rabbit.core.RabbitAdmin: DEBUG
```

Watch log volume and sensitive information; do not leave DEBUG enabled long-term on high-traffic flows. Exact log lines vary by Spring AMQP version.

## 5. Step 3: Identify Who Cancelled the Consumer and When

### 5.1. Application-Initiated Cancel vs Broker-Initiated Cancel

In AMQP 0-9-1, consumers register via `basic.consume`. A consumer can disappear because of:

| Source | Scenario | What to look for |
|---|---|---|
| **Application** | Calling `container.stop()`, context shutdown, rolling deployment | Deployment events, lifecycle logs, `registry.isRunning` |
| **Broker** | Queue deleted; broker sends asynchronous `basic.cancel` notification if client supports it | RabbitMQ logs, queue deletion audit, cancellation callbacks/events |
| **Broker/channel** | Channel closed due to protocol error, permissions, or consumer ack timeout | `Channel.close` reason, `404 NOT_FOUND`, `403 ACCESS_REFUSED`, `PRECONDITION_FAILED` |
| **Network** | Connection lost, heartbeat timeout, TLS/socket error | Connection/shutdown logs, client reconnects |
| **Cluster/queue** | Quorum leader election or queue temporarily unavailable | Queue leader/quorum health, connection/consumer re-registration |
| **Exclusive consumer** | Another consumer claimed exclusive access or queue policy restricts it | `RESOURCE_LOCKED`/`ACCESS_REFUSED` and consumer list |
| **Application startup** | No container created or `autoStartup` disabled | Registry, bean conditions, factory config |

**A broker-cancelled consumer** does not automatically imply the queue was deleted. However, **deleting a queue** with active consumers forces the broker to cancel those registrations. If the queue was deleted, **its old messages are also lost**; recreating a queue with the same name does not mean old messages survived.

Conversely, a client stopping its own consumer via `basic.cancel` or closing a channel **does not delete a durable queue**, so ready messages remain safely in the queue and continue piling up.

### 5.2. Queue Deleted While Consumer Is Running

```text
RabbitMQ                       Spring listener container
   |                                      |
   |<------------ basic.consume ----------|
   |------------- consume-ok ------------>|
   |                                      |
   |   operator deletes queue             |
   X  queue deleted                       |
   |------------- basic.cancel ---------->|
   |                                      |
   |                         consumer registration lost
   |                         starts recovery per policy
   |
   |   queue recreated                    |
   |<---------- basic.consume -----------|
   |------------- consume-ok ------------>|
```

In this incident, investigate **who deleted the queue** (IaC rollout, operator, API, auto-delete lifecycle, temporary/exclusive queue). Do not just restart the listener and ignore the cause, or it will happen again.

**For durable, non-auto-delete queues**, stopping consumers normally **does not delete the queue**. If the queue disappeared, check queue declarations, vhosts, policies, queue type, and audit trails.

### 5.3. Missing Queue at Startup

If a listener subscribes to `orders.created.work` before the queue is declared:

- The broker may return `404 NOT_FOUND` when the client attempts consume/passive declare.
- The container may log missing queue, retry per configuration, or fail startup; exact defaults depend on container type and Spring AMQP version.
- `RabbitAdmin` may not have run, `spring.rabbitmq.dynamic=false` may be set, auto-declaration may be disabled, or the service account lacks `configure` permission.
- The queue may be provisioned by IaC and the app deployed **before** topology creation ran.
- If using `queuesToDeclare`/`bindings`, verify the admin targets the **right broker/vhost**, especially with multiple `ConnectionFactory` beans.

Properties like `missingQueuesFatal` adjust container behavior when queues are missing, **not to mask topology defects**. A critical system needs readiness checks/alerts surfacing that listeners failed to subscribe rather than silently reporting "running" with zero consumers.

### 5.4. Ack Timeout or Protocol Error Closing the Channel

If a consumer receives a message and fails to ACK within the broker policy/consumer timeout, RabbitMQ can close the channel with `PRECONDITION_FAILED`. Unacknowledged deliveries are handled per broker rules, typically returning to ready/redelivery after connection/channel recovery.

Symptoms:

- Prior to the incident, `messages_unacknowledged` climbs without ACKs.
- Channel shutdown logs cite delivery acknowledgement timeout.
- After channel closure, consumer count drops or fluctuates during container recovery.
- `messages_ready` rises again due to redelivery, then drops once the consumer re-registers.

**Do not conclude "the listener never started"** simply because after the incident you see ready messages and `consumers=0`. Inspect the earlier timeline to distinguish **never started** from **started then cancelled**.

## 6. Step 4: Check Permissions, Queue Type, and Connection Errors

### 6.1. Wrong Credentials and Virtual Host

Common errors:

- Invalid username/password or credentials rotated without the app reloading them.
- User lacks access to the vhost.
- App connects to `/orders` while the queue is provisioned in `/billing`.
- User lacks **read** permission on the queue, causing `basic.consume` to fail; topology-provisioning accounts may need **configure** depending on deployment design.
- Wrong TLS CA/hostname; network firewall blocking ports; DNS pointing to the wrong cluster or environment.

Even if the publisher works, the consumer can fail because **the two components use different accounts, vhosts, or connection factories**. Inspect both publisher and listener rather than assuming one healthy service proves the other has permissions.

### 6.2. Quorum Queues and Leader Election

For quorum queues, consumers can temporarily stall while the queue elects a leader or loses a majority of members. A node may retain TCP connectivity and RabbitMQ Management may still respond, yet that specific queue cannot serve deliveries.

Check specifically:

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p / orders.created.work
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Run `quorum_status` only on queues that are actually **quorum** queues. For classic queues, inspect the node hosting the queue and node/connection health according to queue type. Never fix quorum loss by arbitrarily deleting and redeclaring the queue, as that risks data loss.

### 6.3. Exclusive and Single Active Consumer

RabbitMQ has modes that restrict how many consumers can actually receive deliveries:

- **Exclusive consumer:** Configures a single exclusive consumer, rejecting a second consumer on contention. Failures appear at registration rather than inside Java handler execution.
- **Single Active Consumer (SAC):** A queue can have **multiple registered consumers**, yet only one active consumer receives deliveries at a time; others stay on standby. If the active consumer is slow, ready can still climb even with `consumers > 0`.
- **Prefetch limit:** The broker has already sent the maximum unacked deliveries to a consumer and withholds more until ACKs arrive; ready messages continue accumulating.

Therefore read **consumer count, active status, prefetch, unacked, and deliver/ack rates together**. Never look only at running pod counts.

## 7. Listener Configuration Examples That Avoid Target Mismatches

### 7.1. Explicitly Declared Topology

```java
@Configuration
public class OrderTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events");
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable("orders.created.work").build();
    }

    @Bean
    Binding ordersBinding(
            DirectExchange ordersExchange,
            Queue ordersQueue) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange).with("orders.created");
    }
}
```

Key imports: `org.springframework.amqp.core.DirectExchange`, `Queue`, `QueueBuilder`, `Binding`, `BindingBuilder`, `org.springframework.context.annotation.Configuration`, and `Bean`.

**Never use auto-declare to "fix" a missing critical queue before understanding why it vanished.** In production, topology can be pre-provisioned via IaC, enabling or disabling auto-declaration per operational policy. For existing queues, incompatible queue type/argument changes return `PRECONDITION_FAILED`; plan a migration instead of restarting indefinitely.

### 7.2. Transparent Listener Container Factory

```java
@Configuration
@EnableRabbit
public class OrderListenerConfiguration {

    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        factory.setAutoStartup(true);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

And the listener:

```java
@Component
public class OrderCreatedConsumer {

    private final OrderProcessingService processingService;

    public OrderCreatedConsumer(OrderProcessingService processingService) {
        this.processingService = processingService;
    }

    @RabbitListener(
            id = "ordersCreatedListener",
            queues = "orders.created.work",
            containerFactory = "ordersListenerFactory")
    public void consume(String payload) {
        processingService.applyOnce(payload);
    }
}
```

Relevant imports: `org.springframework.amqp.rabbit.annotation.EnableRabbit`, `RabbitListener`, `org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory`, `org.springframework.amqp.rabbit.connection.ConnectionFactory`, `org.springframework.amqp.core.AcknowledgeMode`, `org.springframework.context.annotation.Bean`/`Configuration`, and `org.springframework.stereotype.Component`.

This is an illustrative configuration. It requires a real `OrderProcessingService` bean with `applyOnce`. `defaultRequeueRejected(false)` is only safe when **a DLX/DLQ and retry policy are designed**; rejecting without requeue and without a DLX discards messages. Never tweak ACK modes to cover up an unregistered container.

### 7.3. When There Are Multiple RabbitMQ Brokers

In multi-connection-factory environments, listeners must explicitly name the right factory:

```java
@RabbitListener(
        id = "ordersCreatedListener",
        queues = "orders.created.work",
        containerFactory = "ordersListenerFactory")
public void consume(String payload) {
    // Consumer belongs to ordersListenerFactory -> ordersConnectionFactory.
}
```

Verify `ordersListenerFactory` injects `ordersConnectionFactory` for the right cluster/vhost. A queue with the same name on an Audit broker will not magically receive Orders events. Omitting `containerFactory` when a different default listener factory exists can cause the listener to consume from the wrong broker without any compile error.

## 8. Recovery After `basic.cancel` and Connection Loss

### 8.1. A "Running" Container May Actually Be Retrying

`SimpleMessageListenerContainer` and `DirectMessageListenerContainer` implement different consumer recovery and monitoring mechanisms. When the broker cancels a consumer or drops a connection, Spring normally attempts to re-create consumers per configuration; however, **there is no guarantee of self-healing if the root cause persists**.

Thus a container with `isRunning()=true` can still temporarily have zero broker-side consumers when:

- The queue does not exist yet or cannot be consumed.
- The app is reconnecting to another node.
- A quorum queue is temporarily unavailable.
- Permissions/credentials have not been fixed.
- The broker just sent `basic.cancel` and the container has not re-registered yet.
- Consumer declarations keep hitting `404`/`403` or inequivalent queue arguments.

Monitor **recovery attempts, duration without consumers, `messages_ready` growth, and listener failed/cancelled counts**. Do not check only once right at application startup.

### 8.2. Spring Lifecycle Events

Spring AMQP emits application events for listener container lifecycle and failures, such as `ListenerContainerConsumerFailedEvent`; depending on container/version, consumer started/terminated or missing-queue events may also exist.

An incident observer listener can use:

```java
@Component
public class RabbitConsumerFailureObserver {

    private static final Logger log =
            LoggerFactory.getLogger(RabbitConsumerFailureObserver.class);

    @EventListener
    public void onFailure(ListenerContainerConsumerFailedEvent event) {
        log.warn(
                "Rabbit consumer failed: reason={} fatal={} source={}",
                event.getReason(),
                event.isFatal(),
                event.getSource());
    }
}
```

Typical imports: `org.springframework.context.event.EventListener`, `org.springframework.stereotype.Component`, `org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent`, `org.slf4j.Logger`, and `org.slf4j.LoggerFactory`.

The event signals a consumer/container problem, **yet does not fully pinpoint** which queue is affected if a container listens to multiple queues. Include listener ID, connection factory alias, and queue/vhost (from config/runtime metadata) in structured logs whenever possible. Never log payloads or credentials.

### 8.3. When Should You Restart via API?

If a listener was **intentionally stopped** for maintenance/pause, calling `RabbitListenerEndpointRegistry.getListenerContainer(id).start()` is appropriate after change authorization and verifying broker/queue health.

If the failure is a **missing queue or missing read permission**, calling `start()` alone will not fix it. Fix the root cause first, then verify the broker receives `basic.consume` and `consumers` increases.

If a queue was deleted, restore topology **with the exact definition** and assess data loss; never claim old ready messages automatically return just because a new queue was created.

## 9. Do Not Confuse a Cancelled Listener with a Slow Listener

When the broker shows `consumers > 0` yet `messages_ready` continues climbing:

```text
Queue ready=5000
    |
    +-- consumer #1: prefetch=20, unacked=20
    |                    |
    |                    +-- handler waiting on DB lock
    |
    +-- consumer #2: prefetch=20, unacked=20
                         |
                         +-- handler waiting on HTTP timeout
```

Both consumers **registered successfully**. The broker cannot dispatch more messages because prefetch is full and ACKs are not arriving. Looking only at ready depth tempts operators into restarting listeners, triggering additional redeliveries and making the problem worse.

To distinguish:

- `consumers=0`: prioritize investigating **registration/lifecycle/cancellation**.
- `consumers>0, high unacked`: prioritize investigating **handlers, DB, prefetch, ACK, thread pools**.
- `consumers>0, low unacked, high ready`: check active consumers, SAC/exclusive, consumer capacity, queue state, blocked connections, workload distribution.
- `consumers>0, high deliver rate, low ACK rate`: messages are being delivered but not completing—possible retry/requeue loop.
- `ready=0, high unacked`: backlog moved in-flight; processing is not finished yet.

**A message moving from `ready` to `unacked` does not prove the business method completed.** Increasing `prefetch` can lower ready counts while buffering even more messages inside consumers.

## 10. Collecting Evidence: Timeline Before and After the Incident

A solid incident evidence bundle:

| Timestamp | What to capture | Why |
|---|---|---|
| Before deployment/restart | Consumer count, ready/unacked, listener IDs | Was it operating normally beforehand? |
| When backlog began | Publish/deliver/ACK rates, queue/vhost | Pinpoints when consumption stopped |
| When consumers vanished | Application logs, broker cancellation/channel close | Finds the lifecycle event |
| When app reconnected | Connection factory endpoint, vhost, credential status | Separates wrong broker from unavailable queue |
| When config was fixed | Profile, factory, topology, queue policy changes | Confirms the root cause was addressed |
| After recovery | Consumer count, ready falling, ACK rising, business DB commits | Proves backlog is truly draining |

### 10.1. What Should Structured Logs Contain?

Illustrative example:

```text
timestamp=2026-11-26T03:05:00Z
service=orders-consumer
listenerId=ordersCreatedListener
brokerAlias=orders-cluster
vhost=/orders
queue=orders.created.work
containerRunning=true
brokerConsumerCount=0
ready=14523
unacked=0
exceptionCategory=QUEUE_NOT_FOUND
recoveryAttempt=12
```

This is a **composite diagnostic event you instrument/emit**, not a single raw Spring log line. Correlating listener ID, queue, and connection with broker-side events prevents inspecting the wrong container among dozens of microservices.

Never log passwords, URIs with credentials, JWTs, sensitive business payloads, or unnecessary customer PII.

## 11. Metrics and Alerts Dedicated to Consumer Registration

| Metric/alert | When is it meaningful? | Notes |
|---|---|---|
| `rabbitmq_queue_messages_ready` or equivalent | Ready backlog is rising | Verify metric name and endpoint by plugin/version |
| `rabbitmq_queue_consumers` or `rabbitmq_detailed_queue_consumers` | Consumer count drops to 0 | Series names vary by Prometheus endpoint/config |
| `rabbitmq_queue_messages_unacked` | Detects in-flight deliveries awaiting ACK | Do not confuse with ready |
| `app.rabbit.listener.running` | Local container running/stopped | Observes lifecycle only; does not prove broker registration |
| `app.rabbit.listener.registration.failures` | Missing queue, auth failures, cancel/recover loops | Derived from app events/logging |
| `app.rabbit.listener.recovery.attempts` | Container repeatedly attempting reconnect | Classify exceptions to avoid noisy alerts |
| `app.rabbit.business.processed.total` | Business logic actually committed | Do not rely solely on consumer ACK |
| `app.rabbit.consumer.effective.lag` | Message age from origin to business commit | Requires a clearly defined source timestamp |

**Important:** RabbitMQ's Prometheus plugin offers detailed metric families/endpoints; do not assume every `rabbitmq_detailed_*` metric appears on `/metrics` in every environment. Inspect your actual exposition endpoint and Prometheus scrape config.

### 11.1. Business-Meaningful Alerts

A strong alert condition:

> Queue `orders.created.work` has ready > 100 for 5 minutes **and** consumer count equals 0 while publish rate remains positive.

Combining conditions avoids false positives when consumers briefly pause for a few seconds during rolling deployments. However, for critical queues, **sustained consumer count=0** can warrant alerting even before messages arrive, because the system has lost ingestion readiness.

Separate alerts cleanly:

- **Critical:** Critical queue has zero consumers outside a maintenance window.
- **Critical:** Queue has rising ready messages + `consumers=0`.
- **Warning:** Consumer recovery loops or repeated broker cancellations.
- **Warning:** High unacked + low ACK rate, indicating a different bottleneck.
- **Critical:** End-to-end business event age exceeds SLO, even if RabbitMQ queue depth looks low.

**Readiness/health caveat:** Spring Boot's Rabbit health contributor usually checks connectivity or a lightweight broker operation, **not whether every `@RabbitListener` is registered and actively consuming the right queue**. Add custom health checks for critical listeners or broker-side metrics when that guarantee is required.

## 12. Recovery Runbook Without Losing Messages

### 12.1. Triage Before Acting

| Case | Right action | What to avoid |
|---|---|---|
| Intentional `autoStartup=false` | Confirm maintenance/change finished; start container cleanly | Restarting the entire RabbitMQ cluster unnecessarily |
| Wrong component scan/profile | Fix deploy config/code, roll out the right artifact | Purging the queue to reset ready to 0 |
| Wrong vhost/credentials | Fix secret, permissions, endpoint, then reconnect | Uselessly increasing prefetch/concurrency |
| Queue missing because unprovisioned | Restore right topology, verify permissions and older data | Creating a queue with the same name but different type/args |
| Queue deleted mid-consumption | Audit who deleted it, recreate via approved procedure, assess data loss | Claiming old backlog will restore itself |
| Channel ack timeout | Fix handler/DB, timeout config, ACK mode; then recover | Raising timeouts infinitely without fixing the handler |
| Quorum queue unavailable | Restore majority/leader per broker runbook | Arbitrarily deleting/force-recreating the queue |
| Consumers present but high unacked | Optimize downstream, prefetch, retry/backpressure | Treating it as a "listener not running" bug |

### 12.2. Step-by-Step Procedure

1. **Preserve the backlog:** Do not purge, delete, or alter queue arguments. If business-critical, declare an incident and protect evidence.
2. **Capture baselines:** Ready/unacked/consumers, queue type, vhost, publish/deliver/ack rates, and logs from when consumer count dropped.
3. **Check local lifecycle:** Bean/listener ID, registry `isRunning()`, `autoStartup`, profiles, app pod status.
4. **Check broker registration:** `list_consumers` in the right vhost; consumer tags, connection/channel, exclusive/SAC if enabled.
5. **Identify the failure reason:** `basic.cancel`, `404` missing queue, `403` permission, `PRECONDITION_FAILED`, network/heartbeat, or quorum leader.
6. **Fix the root cause:** Provision topology, restore permissions, fix factory/vhost, heal cluster, or start listener per procedure.
7. **Rate-limit recovery:** For large backlogs, ramp concurrency/prefetch gradually, protect downstream DB/HTTP services, and enforce idempotency.
8. **Verify progress:** Consumer count > 0, positive deliver/ACK rates, ready steadily declining, unacked not piling up indefinitely.
9. **Reconcile business state:** Committed event IDs, duplicate skips, DLQ, and retry backlogs—not just queue depth.
10. **Close the incident:** Document root cause, timeline, preventive actions, alerts, and regression tests.

### 12.3. Backlog Surge Once the Listener Resumes

If a listener was down for 30 minutes, hundreds of thousands of ready messages may be waiting. On recovery:

- Do not immediately crank `concurrentConsumers` to the ceiling; the DB may hit connection starvation and turn ready backlog into an unacked backlog.
- Apply backpressure/rate limiting when downstream services have quotas.
- Compare publish rate vs ACK rate; if publish rate still exceeds ACK rate, backlog continues growing even with healthy listeners.
- Keep retries bounded with backoff and isolate poison messages so one bad message does not crash-loop containers.
- Keep consumers idempotent: deliveries unacknowledged before the incident may be redelivered after reconnect.

**A "recovered" verdict must rest on advancing business state**, not merely `isRunning()=true` or ready dropping to 0 via purge.

## 13. Integration Test Simulating an Unstarted Listener

Mockito unit tests only verify which methods app code called on `RabbitTemplate` or handlers; they **cannot prove the broker has a registered consumer or that ready backlog drains after `container.start()`**. Write integration tests against real RabbitMQ, for example using Testcontainers.

### 13.1. Test Model

```text
Spring Boot test -> RabbitTemplate -> direct exchange -> durable test queue
                                                 |
                                       listener autoStartup=false
                                                 |
                                   before start: ready=1, consumers=0
                                                 |
                               RabbitListenerEndpointRegistry.start()
                                                 |
                                   after start:  handled=1, ready=0
```

Required test dependencies: Spring Boot AMQP, `spring-boot-starter-test`, Testcontainers RabbitMQ + JUnit Jupiter; Awaitility works well for async assertions. Examples target Testcontainers 1.x; container package names changed in Testcontainers 2.x.

### 13.2. Listener for the Test

```java
@Component
public class TestOrdersListener {
    private final List<String> processed =
            new CopyOnWriteArrayList<>();

    @RabbitListener(
            id = "testOrdersListener",
            queues = "it.listener.orders",
            autoStartup = "false")
    public void handle(String body) {
        processed.add(body);
    }

    public List<String> processed() {
        return processed;
    }
}
```

In the test, declare isolated topology:

```java
@TestConfiguration
public class TestOrderTopology {

    @Bean
    Queue testQueue() {
        return QueueBuilder.durable("it.listener.orders").build();
    }

    @Bean
    DirectExchange testExchange() {
        return new DirectExchange("it.listener.events");
    }

    @Bean
    Binding testBinding(Queue testQueue, DirectExchange testExchange) {
        return BindingBuilder.bind(testQueue)
                .to(testExchange).with("created");
    }
}
```

Ensure `@Component`/`@TestConfiguration` classes are included in the integration test context. Use a **dedicated** test queue with no other service consuming from it. Never run against production queues.

### 13.3. Test Starting the Listener and Draining Backlog

Core test steps (inside a `@SpringBootTest` class with a RabbitMQ Testcontainer and `@DynamicPropertySource` pointing to the mapped port):

```java
@Autowired RabbitTemplate template;
@Autowired RabbitAdmin admin;
@Autowired RabbitListenerEndpointRegistry registry;
@Autowired TestOrdersListener testListener;

@Test
void queuedMessageWaitsUntilListenerStarts() throws Exception {
    // Ensure topology is declared while the listener remains stopped.
    admin.initialize();

    MessageListenerContainer container =
            registry.getListenerContainer("testOrdersListener");
    assertThat(container).isNotNull();
    assertThat(container.isRunning()).isFalse();

    template.convertAndSend(
            "it.listener.events", "created", "ORDER-501");

    // Do not use Thread.sleep. Wait for broker to report ready message.
    await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
        Map<String, Object> stats =
                admin.getQueueProperties("it.listener.orders");
        assertThat(stats).isNotNull();
        int ready = ((Number) stats.get(
                RabbitAdmin.QUEUE_MESSAGE_COUNT)).intValue();
        int consumers = ((Number) stats.get(
                RabbitAdmin.QUEUE_CONSUMER_COUNT)).intValue();

        assertThat(ready).isEqualTo(1);
        assertThat(consumers).isZero();
    });

    // Start consumer in a controlled manner.
    container.start();

    await().atMost(Duration.ofSeconds(10)).untilAsserted(() ->
            assertThat(testListener.processed())
                    .containsExactly("ORDER-501"));

    await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
        Map<String, Object> stats =
                admin.getQueueProperties("it.listener.orders");
        assertThat(((Number) stats.get(
                RabbitAdmin.QUEUE_MESSAGE_COUNT)).intValue()).isZero();
    });

    container.stop();
}
```

**Data type note:** Values returned by `RabbitAdmin.getQueueProperties` are `Number`; convert via `intValue()` before calling AssertJ `isEqualTo(...)` or `isZero()` as shown. This method queries the queue via passive declaration and can return `null` if the queue does not exist, so check for null before reading stats. Use this query strictly for bounded diagnostics/tests, never at high frequency on every message path.

Real projects should clean up queues after tests and isolate listener IDs and queue names to avoid collisions during parallel CI runs. Use unique suffixes/properties or dedicated test contexts. Keep processed-message tracking thread-safe with `CopyOnWriteArrayList`; if the handler executes DB transactions, assert DB commits and idempotency instead.

### 13.4. Pitfalls to Avoid in Integration Tests

- **Do not** call `Thread.sleep(1000)` and assert readiness; use `Awaitility` or bounded polling.
- **Do not** call `RabbitTemplate.receive(...)` to inspect ready count during a lifecycle test: that **consumes the message itself** and skews test state.
- **Do not** let another live consumer compete on the test queue.
- **Do not** assert immediate broker count changes: registration, delivery, and ACK are asynchronous.
- **Do not** test "stop listener" by deleting a real queue and expecting old messages to survive.
- **Do not** use `autoStartup=false` while expecting broker `consumers=1` before calling `start()`.
- **Do not** assert only that ready dropped: verify handler/business side effects to prove messages were processed rather than purged or dropped.

## 14. Testing Broker Cancel and Recovery

### 14.1. Testing Broker-Side Consumer Cancellation

Run in an **isolated lab**:

1. Create a fixed-name test queue, start the listener, and wait until the broker shows `consumers=1`.
2. Temporarily **delete the test queue** via broker API/control to trigger consumer cancellation.
3. Observe Spring logs/events: consumer receives cancellation or registration failure, `consumers=0` (or queue no longer exists).
4. Observe how the container retries/recovers under your version and settings.
5. Redeclare the queue with **matching arguments**, bindings, and permissions.
6. Wait for the consumer to re-register and publish **a new message**; verify the handler receives it.
7. Never claim old messages from the deleted queue were preserved: queue deletion destroys queue contents.

**Never run this scenario in production** or on queues holding real data. It tests the app's ability to **detect cancellations and recover**, not backup durability.

### 14.2. Testing Application-Initiated Stop/Start

1. Create a durable queue and running listener with a fixed ID.
2. Call `registry.getListenerContainer(id).stop()` in the lab.
3. Verify broker consumer count drops to 0.
4. Publish a new message; it stays `ready`.
5. Call `start()`; the message is delivered and ACKed after processing.
6. Correlate stop/start timestamps with app audit logs to distinguish intentional maintenance from broker cancellations.

Stopping a listener does not delete a durable queue. If data goes missing after stop/start, investigate TTL, expiration, DLX, purge, auto-delete queues, or alternate routing.

### 14.3. Testing Permissions and Missing Queues

In a test environment:

- Run a consumer with a service account lacking `read` permission on the queue; verify registration error, broker `consumers=0`, and permission logs.
- Start the app before provisioning the queue; observe missing-queue logs and retry/fatal policy.
- Provision the queue with right type/vhost, grant required permissions, and verify the consumer works.
- Intentionally point to the wrong vhost and create an identically named queue in another vhost to demonstrate why you must always verify both vhost and queue name.

These tests prevent teams from misdiagnosing "RabbitMQ isn't delivering" when the consumer never even subscribed.

## 15. Capstone Scenario: Handling a Real Incident

Suppose on a deployment day, RabbitMQ shows:

```text
vhost=/orders
queue=orders.created.work
messages_ready=24870
messages_unacknowledged=0
consumers=0
publish_rate=120 msg/s
deliver_rate=0 msg/s
ack_rate=0 msg/s
```

The Spring Boot pod still reports `UP` on its health endpoint. An operator assumes "the app is healthy, the broker is lagging."

Right steps:

1. Match **RabbitMQ queue/vhost** against the Spring app's config. If the vhost is wrong, fix the endpoint first.
2. Inspect `RabbitListenerEndpointRegistry`: `ordersCreatedListener` is registered yet `isRunning()=false`.
3. Inspect the new deployment config and discover `spring.rabbitmq.listener.simple.auto-startup=false` in the production profile, or an operator called `stop()` and never resumed it.
4. Confirm it is not an intentional maintenance pause; fix config / coordinate restart or invoke controlled `start()`.
5. Wait for broker consumer count to rise (e.g., to 2 with `concurrentConsumers=2`) and deliver/ack rates to recover.
6. Measure ready trend: if ACK rate exceeds publish rate, backlog drains; if not, capacity planning is needed.
7. Watch DB latency, unacked, and DLQ; avoid scaling concurrency too aggressively and overloading the DB.
8. Reconcile processed event IDs, duplicate skips, and business state.

**Conclusion:** Pod "UP" or `container.isRunning()` is insufficient. Only **broker-side consumer registration + ACK throughput + business commits** confirm the processing pipeline has recovered.

### 15.1. A Similar-Looking Incident with a Different Root Cause

```text
messages_ready=24870
messages_unacknowledged=40
consumers=2
publish_rate=120/s
deliver_rate=1/s
ack_rate=1/s
```

Here listeners **are registered**, yet the broker has 40 unacked deliveries; if each consumer has `prefetch=20`, both are prefetch-saturated. Inspect DB/HTTP calls, lock contention, listener threads, and timeouts. The fix is **not** "add `@EnableRabbit`"—it is resolving the downstream/business bottleneck.

## 16. Common Misconceptions

| Misconception | Reality to keep in mind |
|---|---|
| "Ready is rising so the broker isn't routing." | Ready messages are already **in the queue**; check consumers and right queue/vhost. |
| "Spring pod UP means `@RabbitListener` is consuming." | Health checks may only verify connectivity, not broker consumer registration. |
| "`isRunning()=true` means broker `consumers > 0`." | The container may be reconnecting or failing registration. |
| "With `consumers > 0`, ready cannot rise." | Full prefetch, slow handlers, SAC, or low consumer capacity still build backlogs. |
| "Unacked means messages finished processing." | Delivered without ACK yet; may still be executing or buffered. |
| "Any listener exception permanently cancels consumers." | Containers normally handle reject/requeue per policy; check specific lifecycle errors. |
| "Setting `prefetch=1000` restarts a stopped listener." | Prefetch neither starts nor registers consumers. |
| "Deleting and recreating a queue preserves old messages." | Deleting a queue destroys all its existing contents. |
| "No consumers visible means the queue does not exist." | The queue may still exist and accumulate ready messages. |
| "Publisher and listener share a queue name, so it's the same queue." | Queue names live inside vhosts/brokers; endpoints may differ. |
| "Consumer cancelled means all durable queue messages are lost." | Stopping/cancelling a consumer does not delete a durable queue; **queue deletion** does. |
| "Quorum leader election is the same as `autoStartup=false`." | One is broker queue availability; the other is local app lifecycle. |
| "Ready dropping to 0 means the incident is solved." | Could be purge/reject; verify DB business commits/ACKs and DLQ. |
| "Restarting the app repeatedly fixes everything." | Wrong permissions/topology/quorum will just prolong the recovery loop. |

## 17. Self-Check Questions

1. How does `messages_ready` differ from `messages_unacknowledged`?
2. If a queue has `ready=5000`, `unacked=0`, `consumers=0`, which check comes first?
3. Why must you verify the virtual host even when publisher and listener share the exact same queue name?
4. What does `RabbitListenerEndpointRegistry.getListenerContainer(id)` returning `null` indicate?
5. Why does `container.isRunning()=true` not guarantee the broker has a consumer?
6. Where can `autoStartup=false` be configured?
7. When the broker deletes a queue with active consumers, what happens to consumer registrations and queue data?
8. When an app stops a consumer without deleting a durable queue, what happens to newly routed messages?
9. Why can `ready` keep growing even when `consumers > 0`?
10. If a channel closes due to consumer ACK timeout, why can `ready` climb again?
11. How does `basic.cancel` differ from a business exception thrown inside `@RabbitListener`?
12. Why is a RabbitMQ TCP health check or Spring Boot health `UP` insufficient?
13. If a quorum queue loses majority, will increasing listener concurrency resolve it?
14. During a large backlog recovery, why should you not immediately max out prefetch/concurrency?
15. What three conditions should a strong integration test assert for an "unstarted listener"?
16. Which metrics prove the processing pipeline has **truly** recovered?

**Suggested answers:** (1) Not yet delivered vs delivered and awaiting ACK. (2) Broker consumer registration and local lifecycle. (3) Same queue name in different vhosts is a different namespace. (4) Endpoint is not registered/managed by the registry. (5) It may be recovering or failing `basic.consume`. (6) Annotation/factory/Boot config/lifecycle control. (7) Registrations are cancelled; deleting the queue loses old messages. (8) They wait ready in the durable queue. (9) Slow handlers, prefetch, SAC, capacity. (10) Unacked deliveries may be requeued/redelivered. (11) Cancel is a consumer lifecycle event, not a normal business exception. (12) Does not prove critical queues are actively consumed. (13) No, quorum must be restored. (14) Easily causes DB overload and duplicate/retry storms. (15) Before start: `consumers=0` + `ready > 0`; after start: handler receives, `ready` drops. (16) Consumer count, deliver/ACK throughput, backlog trend, DB commits, DLQ, and event ID reconciliation.

## 18. Summary

When messages sit in **ready** because a listener never started or was cancelled, the first question is not "Is RabbitMQ sending fast enough?"—it is **whether the broker actually has consumers registered on the right queue and vhost**. `messages_ready` differs from `messages_unacknowledged`, and Spring's `container.isRunning()` differs from the **`consumers`** count seen by the broker. Together, these signals separate an uninitialized, stopped/cancelled, or disconnected listener from a running-but-slow consumer.

In **Spring AMQP**, inspect `@RabbitListener`, `RabbitListenerEndpointRegistry`, `autoStartup`, component scan, container factories, connection/vhost/permissions, queue topology, and broker cancellation/channel shutdown logs. After fixing the root cause, do not stop at starting the listener: verify consumer count, deliver/ACK rates, ready trend, DB commits, duplicates, and DLQ. Avoid purging/deleting backlogs just to make dashboards look clean.

**Operational principle:** A healthy listener must **exist in the app, register on the broker, and drive business progress**. Missing any link leaves messages piling up in ready even while both Spring Boot pods and RabbitMQ nodes report UP.

### References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queues, consumers, queue lifecycle, and auto-delete/exclusive behavior.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer registration, cancellation, acknowledgements, and prefetch.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ready/unacked, ACK/NACK, and redelivery.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue depth, consumer counts, and delivery/ack rates.
- [RabbitMQ — Prometheus Monitoring](https://www.rabbitmq.com/docs/prometheus): detailed metrics and Prometheus integration.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, listener endpoints, and container factories.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/simple-message-listener-container.html): startup/recovery, missing queues, and container behavior.
- [Spring AMQP — Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer-events.html): consumer failure/recovery application events.
