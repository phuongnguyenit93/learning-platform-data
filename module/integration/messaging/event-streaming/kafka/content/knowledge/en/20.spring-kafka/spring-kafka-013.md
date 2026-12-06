# Listener Container Lifecycle, Pause, Resume, and Graceful Shutdown

In Spring Kafka, a listener is not just a method called when a record arrives. Spring creates and manages a listener container that sits between the Kafka Consumer and the application's handler method. The container creates the consumer, subscribes to topics, joins the consumer group, polls data, invokes the listener, manages offsets, handles rebalances, and closes the consumer when the application stops.

Understanding container lifecycle allows an application to stop receiving data proactively for maintenance, pause a topic or partition when downstream systems overload, resume processing after recovery, and shut down gracefully during deployments. Pause/resume/stop operations must be clearly distinguished: pausing keeps the consumer in the group while suspending fetches; stopping closes the consumer and leaves the group; shutting down the entire application must also coordinate with in-flight listeners and dependencies like databases or APIs.

## 1. Where Does the Listener Container Sit in Spring Kafka?

With the @KafkaListener annotation, Spring Kafka registers an endpoint and creates a corresponding container. The container owns the Kafka Consumer and coordinates polling records and invoking the listener method.

~~~mermaid
flowchart TD
    A[Spring Application Context] --> B[KafkaListenerEndpointRegistry]
    B --> C[Listener container]
    C --> D[Kafka Consumer]
    D --> E[Kafka broker]
    C --> F[@KafkaListener method]
    F --> G[Business service]
    G --> H[Database / API]
~~~

Main components:

| Component | Responsibility |
|---|---|
| @KafkaListener | Declares the endpoint, topics, group ID, concurrency, and listener method |
| KafkaListenerEndpointRegistry | Stores and manages containers created from @KafkaListener |
| MessageListenerContainer | Interface controlling lifecycle, pause/resume, and container state |
| KafkaMessageListenerContainer | Container running a single Kafka Consumer |
| ConcurrentMessageListenerContainer | Parent container creating and coordinating multiple child containers/consumers |
| ConsumerFactory | Creates Kafka Consumers configured with bootstrap servers, deserializers, group, and security |
| ContainerProperties | Configures poll timeout, ack mode, shutdown timeout, and container behavior |

When concurrency is greater than one, ConcurrentMessageListenerContainer manages multiple consumer instances. Each child container has its own consumer and thread; consumers join the same group and share partitions per Kafka assignments.

## 2. Listener Container Lifecycle

A container typically transitions through these states and activities:

1. **Created:** Spring creates the endpoint/container from listener configuration.
2. **Started:** container creates the consumer, subscribes/assigns, and starts polling.
3. **Assigned:** consumer joins the group and receives partition assignments.
4. **Running:** container polls records and invokes the listener per ack mode.
5. **Paused:** container temporarily stops fetching from one or more partitions while maintaining necessary poll loops.
6. **Resumed:** container resumes fetching once resumed.
7. **Stopping:** container stops accepting new work, drains in-flight work per lifecycle rules, and closes the consumer.
8. **Stopped:** consumer is closed; when started again, the container rejoins the group and may receive new assignments.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running: start
    Running --> Paused: pause
    Paused --> Running: resume
    Running --> Stopping: stop
    Paused --> Stopping: stop
    Stopping --> Stopped: consumer closed
    Stopped --> Running: start again
~~~

Paused is not a closed container state. The container still exists, keeping its consumer and group membership. Stopping is what ends the consumer lifecycle; when the consumer leaves the group, Kafka may rebalance and reassign partitions to other members.

## 3. How Containers Are Managed by Spring

Listener containers implement Spring lifecycle interfaces, including SmartLifecycle. This enables the Spring ApplicationContext to start containers automatically on startup and stop them when the context closes.

### Automatic Startup

Example:

~~~java
@KafkaListener(
    id = "ordersListener",
    topics = "orders.events",
    groupId = "order-service",
    autoStartup = "true",
    concurrency = "3"
)
public void onOrderCreated(OrderCreated event) {
    orderService.handle(event);
}
~~~

autoStartup defaults to true. You can set it to false so Spring registers the container without starting it immediately; the application calls start once operational preconditions are met.

~~~java
@KafkaListener(
    id = "ordersListener",
    topics = "orders.events",
    groupId = "order-service",
    autoStartup = "false"
)
public void onOrderCreated(OrderCreated event) {
    orderService.handle(event);
}
~~~

### Managing Containers via KafkaListenerEndpointRegistry

Containers created by @KafkaListener are normally looked up via KafkaListenerEndpointRegistry. The registry manages endpoint containers and exposes APIs to start/stop individual listeners.

~~~java
@Service
public class ListenerLifecycleService {

    private final KafkaListenerEndpointRegistry registry;

    public ListenerLifecycleService(KafkaListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void startOrdersListener() {
        MessageListenerContainer container =
            requireContainer("ordersListener");
        if (!container.isRunning()) {
            container.start();
        }
    }

    public void stopOrdersListener() {
        MessageListenerContainer container =
            requireContainer("ordersListener");
        if (container.isRunning()) {
            container.stop();
        }
    }

    private MessageListenerContainer requireContainer(String id) {
        MessageListenerContainer container =
            registry.getListenerContainer(id);
        if (container == null) {
            throw new IllegalArgumentException(
                "Unknown listener container: " + id);
        }
        return container;
    }
}
~~~

Not every container lives in the registry. Containers declared manually as beans from ConcurrentKafkaListenerContainerFactory can be injected and controlled directly. For annotation-driven listeners, using the registry is standard.

### Lifecycle Phase and Shutdown Ordering

SmartLifecycle uses phases to coordinate start/stop order across Spring components. Components with higher phase values start later and stop earlier. When listeners rely on databases or HTTP clients to finish records, configure stop ordering so listeners stop before those dependencies close.

Do not close connection pools or downstream clients before containers stop and active listeners finish. Use lifecycle phases or an application shutdown coordinator to enforce clear ordering.

## 4. Pausing and Resuming an Entire Listener Container

Pausing suspends fetching records from Kafka for the container. Resuming instructs the container to fetch again.

~~~java
MessageListenerContainer container =
    registry.getListenerContainer("ordersListener");

if (container == null) {
    throw new IllegalStateException("Listener not found");
}

container.pause();
// ... perform maintenance or wait for downstream recovery ...
container.resume();
~~~

Container APIs are designed so pause/resume can be requested from application threads. The container applies the operation to the Kafka Consumer on the appropriate consumer thread; never extract the internal KafkaConsumer and call pause/resume directly from other threads.

### Pausing Does Not Close the Consumer or Leave the Group

When a container is paused:

- The consumer fetches no more records from paused partitions.
- The container continues polling as needed to maintain group membership and heartbeats.
- The consumer remains in the group; partitions are not reassigned to other members solely due to pausing.
- Brokers continue storing new records in the topic, which the consumer reads after resuming.
- Consumer lag may grow while paused.

This makes pause well-suited for brief maintenance, backpressure, or waiting on downstream recovery. Stopping the container closes the consumer and leaves the group, allowing Kafka to rebalance partitions to other members.

### Checking Whether Pause Took Effect

Pause requests and actual consumer state do not necessarily change at the exact same instant:

~~~java
container.pause();

boolean pauseRequested = container.isPauseRequested();
boolean consumerPaused = container.isConsumerPaused();
~~~

- isPauseRequested() indicates the container received the pause request.
- isConsumerPaused() indicates the consumer thread has applied the pause.

With concurrent containers, the parent state reflects coordination across children; inspect container logs/events if diagnosing an individual child. Do not treat a pause request as proof that every partition stopped fetching on the very next line of code.

## 5. Pausing Individual Partitions

Sometimes only one partition has corrupt data, a single tenant's downstream is backed up, or one partition needs maintenance. Stopping the entire listener container disrupts other healthy partitions. Spring Kafka supports pausing/resuming by TopicPartition:

~~~java
TopicPartition partition =
    new TopicPartition("orders.events", 2);

MessageListenerContainer container =
    registry.getListenerContainer("ordersListener");

container.pausePartition(partition);

// Once the issue is resolved:
container.resumePartition(partition);
~~~

Corresponding status APIs check partition pause requests and state:

~~~java
boolean requested = container.isPartitionPauseRequested(partition);
boolean paused = container.isPartitionPaused(partition);
~~~

The partition must belong to the container's assignment for the consumer to pause it. In a concurrent container, a specific partition is owned by one child consumer; the parent container routes the request to the right child. If assignments change during a rebalance, re-check partition ownership and pause policy after reassignment.

Never assume a partition remains pinned to a fixed consumer/thread forever. Kafka can move partitions to another child or another instance after rebalances.

### When to Pause the Whole Container vs. Specific Partitions?

| Situation | Appropriate Approach |
|---|---|
| Shared database overloaded; all records affected | Pause the whole container or tune concurrency/backpressure |
| One partition has a poison record needing investigation | Pause that partition to keep other partitions moving |
| Full service maintenance or preparing for shutdown | Pause the whole container then stop per plan |
| One tenant/aggregate failing while others run normally | Consider partition pause if keys/partitioning isolate it |
| Deploying a new version and leaving the group | Stop the container cleanly, do not just pause |

## 6. Pause and Poll: Why Does the Consumer Stay Alive?

Kafka Consumers must keep calling poll to sustain the group protocol. When paused through the container, Spring Kafka invokes consumer operations on the right thread and continues the poll loop without fetching new records from paused partitions.

This differs from sleeping the consumer thread or blocking it for long periods. If the listener thread fails to return to poll within max.poll.interval.ms, the consumer can be considered stalled and trigger a group rebalance. Pausing the container is not a cure for infinitely blocking listener methods; it only controls record fetching between polls.

When downstream slows down:

1. Measure record processing time and poll intervals.
2. Use pause to stop fetching more records when backpressure is needed.
3. Ensure in-flight listener calls can finish within timeout bounds.
4. Monitor lag and group health.
5. Resume once downstream has capacity for more work.

Do not use pause/resume as a substitute for timeouts, circuit breakers, or bounded internal queues.

## 7. pauseImmediate and Records Already in a Poll Batch

A single poll can return multiple records. By default, a pause request normally takes effect after the container finishes processing records already fetched in the previous poll. This means after calling pause, the listener may still process remaining buffered records from that poll batch.

Starting in Spring Kafka 2.9, ContainerProperties supports pauseImmediate. When enabled, the container applies the pause after the current record rather than waiting for all remaining records from the previous poll. Unprocessed records from that batch are retained to be processed after resuming; pausing does not mean dropping or skipping them.

~~~java
factory.getContainerProperties().setPauseImmediate(true);
~~~

Considerations:

- pauseImmediate=false: completes the rest of the poll batch before pausing; useful for minimizing mid-batch interruptions.
- pauseImmediate=true: reacts faster to pause requests; useful when quick backpressure or maintenance stops are needed.
- For batch listeners, a batch is delivered as one unit; stopping mid-record depends on listener/container mode and version. Test with your exact listener type.

Pausing does not cancel a record that the listener has already started processing. If in-flight work must be canceled, implement application-level cancellation and ensure side effects and offsets are not recorded inaccurately.

## 8. Configuring Container Factories

The container factory defines shared settings for annotation-driven listeners. Example:

~~~java
@Bean
ConcurrentKafkaListenerContainerFactory<String, OrderCreated>
ordersKafkaListenerContainerFactory(
        ConsumerFactory<String, OrderCreated> consumerFactory) {

    var factory =
        new ConcurrentKafkaListenerContainerFactory<String, OrderCreated>();
    factory.setConsumerFactory(consumerFactory);
    factory.setConcurrency(3);

    ContainerProperties properties = factory.getContainerProperties();
    properties.setPollTimeout(1_000L);
    properties.setAckMode(ContainerProperties.AckMode.RECORD);
    properties.setShutdownTimeout(20_000L);
    properties.setPauseImmediate(true);

    return factory;
}
~~~

Properties in the example:

| Property | Purpose |
|---|---|
| concurrency | Number of child consumer containers created |
| pollTimeout | Wait timeout for a single poll |
| ackMode | When the container commits offsets after processing |
| shutdownTimeout | How long the container waits when closing consumers |
| pauseImmediate | Apply pause after the current record instead of finishing the poll batch |

Base values on actual processing times and SLOs. Never inflate shutdown timeout indefinitely to mask hung listeners; configure database/API timeouts and bound record processing duration.

## 9. What Is Graceful Shutdown?

Graceful shutdown is stopping a service so listeners have a chance to finish in-flight work, offsets commit per intended semantics, and consumers close cleanly. The goal is minimizing redeliveries, avoiding duplicate side effects, and preventing data loss from wrong commits.

Abrupt shutdowns happen when:

- The JVM is killed immediately.
- The container runtime's termination grace period expires.
- A Pod is force-deleted.
- The process crashes due to out-of-memory or native errors.
- A listener blocks and does not finish before the shutdown deadline.

Kafka retains records in topics per retention; if a consumer stops before committing offsets for processed work, records are normally redelivered when the group resumes. Therefore, shutdown must never commit offsets for unfinished work just to make the group look caught up.

### Recommended Shutdown Sequence

1. Take the instance out of receiving new traffic if the service also serves HTTP/APIs.
2. Stop accepting new commands or enqueuing new internal listener work.
3. Optionally pause listeners to stop fetching new records while backlog stays in Kafka.
4. Wait for in-flight listener work to complete within a bounded timeout.
5. Stop containers and wait for callbacks confirming consumers have closed.
6. After listeners stop, close database pools, HTTP clients, and other dependencies.
7. Exit the process before orchestration forces a kill.

Pausing is optional depending on requirements: to let listeners finish the current batch and stop, lifecycle stop suffices; to provide a controlled drain window before stopping, pause first and wait for in-flight work to finish.

## 10. Stopping Containers with a Callback

MessageListenerContainer supports stop with a callback to signal when the container has stopped. This helps when a shutdown coordinator must wait for listeners to finish before closing dependencies.

~~~java
public void stopListenerAndNotify() {
    MessageListenerContainer container =
        registry.getListenerContainer("ordersListener");

    if (container == null || !container.isRunning()) {
        shutdownSignal.complete(null);
        return;
    }

    container.stop(() -> {
        log.info("ordersListener stopped");
        shutdownSignal.complete(null);
    });
}
~~~

shutdownSignal is an application-managed completion primitive such as CompletableFuture. The callback only confirms the container finished stopping; do not treat it as proof that work in external systems finished if those operations fall outside listener lifecycle.

If calling stop from a listener thread or a callback running on the container itself, avoid blocking synchronously in a way that deadlocks. Coordinate shutdown from an application management thread and never block a consumer thread waiting for itself to stop.

## 11. Offsets and Acknowledgments During Shutdown

Offset commits depend on AckMode, transactions, and whether the listener finished.

| Ack Mode | Shutdown-Related Behavior |
|---|---|
| RECORD | Record offset commits after the listener succeeds per container policy |
| BATCH | Offsets commit once all records in the poll batch finish successfully |
| MANUAL | Application must acknowledge at the right point after side effects complete |
| MANUAL_IMMEDIATE | Acknowledge can trigger immediate commit per consumer-thread/container semantics |
| Transactional listener | Offsets enter the Kafka transaction per transaction config; transaction must commit |

If a listener has not finished and offsets remain uncommitted, the next run can re-receive the record. This is safe at-least-once behavior when consumers are idempotent. If a database updated yet offsets did not commit, inbox/unique constraints must prevent applying side effects twice.

Never commit offsets before side effects complete just to speed up shutdown. Doing so turns shutdown into a data-loss window.

### Asynchronous Processing

If a listener hands a record off to a worker pool and returns right away, the container may treat the listener method as finished and commit the offset while the actual work is still running. With asynchronous processing, design acknowledgment and work tracking so offsets advance only past contiguous completed records per partition.

During shutdown:

- Stop submitting new tasks.
- Drain the worker pool within a bounded timeout.
- Acknowledge only completed records.
- If the timeout expires, allow unfinished records to replay and guard side effects with idempotency.

## 12. Spring Boot and Shutdown Configuration

Spring Boot manages ApplicationContext shutdown and SmartLifecycle beans. Upon receiving a valid stop signal, Spring stops lifecycle beans by phase. You can enable graceful shutdown for the web server to reject new requests and wait for active ones:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
  kafka:
    listener:
      ack-mode: record
      concurrency: 3
~~~

server.shutdown: graceful controls the web server and does not automatically ensure every Kafka listener and downstream dependency drains per business policy. timeout-per-shutdown-phase bounds how long Spring waits per lifecycle phase; align it with Kafka container shutdown timeouts and orchestration termination grace periods.

For example, if a listener can take up to 8 seconds per record, the container runs several children, and downstream clients need time to close, size the shutdown budget for drain and close while keeping business timeouts bounded. Never copy one fixed number blindly across all services.

## 13. Graceful Shutdown in Kubernetes

In Kubernetes, total shutdown time is bounded by terminationGracePeriodSeconds. After a Pod enters termination, kubelet may run a preStop hook, send SIGTERM, and send SIGKILL once the grace period expires if the process has not exited.

Deployment example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: order-service
      image: example/order-service:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
~~~

Sleep only illustrates an orchestration pause before subsequent signals; production setups should use readiness/endpoints or deliberate hooks to stop traffic and drain. Do not rely on sleep alone to assume listeners paused or finished.

The Kubernetes grace period must exceed the total budget required to:

- Stop receiving new requests and update readiness.
- Drain in-flight listeners/records.
- Close Kafka consumers and dependencies.
- Leave margin for scheduling, GC, and network delays.

If terminationGracePeriodSeconds is shorter than the container needs, the Pod may be killed mid-processing; uncommitted records will be redelivered. Plan for this with idempotent consumers.

## 14. Pausing for Backpressure and Maintenance

Pausing can be used when downstream systems lack capacity for additional work:

~~~mermaid
flowchart TD
    A[Downstream latency/errors rise] --> B[Assess backlog and in-flight work]
    B --> C[Pause listener/container or partition]
    C --> D[Kafka retains incoming records]
    D --> E[Remediate database/API]
    E --> F[Verify capacity and consumer health]
    F --> G[Resume container/partition]
    G --> H[Monitor lag drain and steady throughput]
~~~

During extended pauses:

- Monitor consumer lag and retention headroom.
- Ensure the group stays healthy and containers keep polling.
- Do not pause longer than topic retention if full processing is required.
- Set alerts when a pause exceeds expected duration.
- Assign an owner or automation to resume once conditions recover.

If a consumer stays paused longer than topic retention, older records can expire before being read. Pausing does not extend retention or create duplicate storage.

## 15. Pause/Resume via Actuator or Operational APIs

An application can expose internal endpoints or operational commands to pause/resume listeners. When creating REST endpoints, protect them with authentication, authorization, and auditing; never let external users stop consumers freely.

Service-layer example:

~~~java
@Service
public class KafkaListenerOperations {

    private final KafkaListenerEndpointRegistry registry;

    public KafkaListenerOperations(KafkaListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public ListenerStatus pause(String listenerId) {
        MessageListenerContainer container = require(listenerId);
        container.pause();
        return status(listenerId, container);
    }

    public ListenerStatus resume(String listenerId) {
        MessageListenerContainer container = require(listenerId);
        container.resume();
        return status(listenerId, container);
    }

    private MessageListenerContainer require(String id) {
        MessageListenerContainer container =
            registry.getListenerContainer(id);
        if (container == null) {
            throw new IllegalArgumentException("Unknown listener: " + id);
        }
        return container;
    }

    private ListenerStatus status(
            String id, MessageListenerContainer container) {
        return new ListenerStatus(
            id,
            container.isRunning(),
            container.isPauseRequested(),
            container.isConsumerPaused());
    }
}
~~~

ListenerStatus is an application-defined DTO. Operational endpoints should return requested status and applied status separately because pause/resume can take a brief moment to execute on the consumer thread.

Do not let pause/resume endpoints accept arbitrary topics/partitions without an allowlist check. Audit who requested the action, which listener, the reason, timestamp, and outcome.

## 16. Monitoring Lifecycle and Listener Health

Signals to monitor:

| Signal | Meaning |
|---|---|
| Container running/stopped | Whether the listener is active |
| Pause requested / consumer paused | Whether pause requests have taken effect |
| Assigned partitions | Which partitions the container currently owns |
| Consumer lag | Whether backlog is growing or shrinking |
| Record processing duration | Whether the listener is slow or blocked |
| Poll interval / max poll violations | Whether consumers risk eviction from taking too long |
| Rebalance count/duration | Whether group membership is churning |
| Commit success/failure | Whether group progress is being saved |
| Shutdown duration | Whether containers stop within budget |
| In-flight work at shutdown | Whether records are active when stop signals arrive |

Spring Kafka publishes application events for container/consumer lifecycles and idle states depending on version. You can use event listeners for logging or operational state updates; never rely solely on async events to guarantee offset commits or side-effect completion.

Example observing idle events:

~~~java
@Component
public class KafkaContainerEvents {

    @EventListener
    public void onIdle(ListenerContainerIdleEvent event) {
        log.info(
            "Listener idle: id={}, topicPartitions={}",
            event.getListenerId(),
            event.getTopicPartitions());
    }
}
~~~

An idle event only indicates the container received no records within the configured idle interval; it does not prove the consumer is paused or the group is broken. Correlate with assignments, lag, and broker state.

## 17. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Called pause yet listener still processes a few records | Records were already polled before pause took effect | Consider pauseImmediate, understand poll batches, and wait for consumer paused state |
| Called resume yet no records appear | Consumer has not applied resume, partition is empty, or group is rebalancing | Check container status, assignments, lag, and polling |
| Pausing container stops every partition | Pause applies to all children/partitions of the listener | Use pausePartition when isolating a single partition |
| Stopping triggers a group rebalance | Consumer closes and leaves the group | Expected behavior; use pause if only suspending fetches |
| Consumer evicted during slow processing | Poll thread missed max.poll.interval.ms | Reduce processing time, split batches, or use controlled async |
| Shutdown times out and Pod is killed | Hung listener/downstream or short grace period | Configure business timeouts, size shutdown budgets properly, inspect in-flight work |
| Records redelivered after restart | Offsets were not committed before stopping | Design at-least-once and idempotent side effects |
| Offsets committed before side effects finished | Ack/commit too early or async listener returned before worker | Adjust ack/transaction settings and track actual work |
| Partition pause has no effect | Partition not in container assignment or assignment shifted | Check owner and re-apply pause after rebalance |

## 18. Listener Maintenance Runbook

A short maintenance procedure can follow these steps:

1. Identify listener ID, consumer group, and assigned partitions.
2. Inspect consumer lag, active processing, and downstream health.
3. Mark the instance out of service for new requests if needed.
4. Pause the container or specific partitions per maintenance scope.
5. Verify pause requested and consumer paused states.
6. Perform database/API maintenance or configuration updates.
7. Verify dependencies have recovered and can handle backlog.
8. Call resume.
9. Monitor lag, throughput, commits, and rebalances until stable.
10. Record pause duration, reason, operator, and outcome.

If deploying a new version, after draining and stopping containers, let ApplicationContext restart listeners with the new configuration. Never leave consumers paused indefinitely and assume a deployment completed cleanly.

## 19. Lab: Pause, Resume, and Graceful Shutdown

Create a Spring Boot service with a @KafkaListener on topic orders.events, concurrency two, and a dedicated group ID in a lab environment.

1. Start the application and verify two consumer instances are created.
2. Use the Kafka CLI to inspect group members and partition assignments.
3. Use the registry to pause the listener; confirm pause requested and then consumer paused.
4. Send additional records while paused and confirm backlog grows while the listener fetches no new records.
5. Resume the listener and observe lag draining.
6. Pause one partition, send records across multiple partitions, and confirm other partitions keep processing.
7. Enable pauseImmediate and compare how many records process after requesting pause.
8. Call stop with a callback; confirm the callback executes only after the container stops.
9. Stop the application mid-record; test crashing before commit in the lab and verify redelivery.
10. Enable database inbox/idempotency and repeat the test to confirm side effects do not duplicate.
11. Simulate downstream timeouts and measure shutdown duration against lifecycle/Kubernetes budgets.

Test only in lab environments. Never pause or stop production consumers without confirming impact on lag, retention, SLAs, and remaining group members.

## 20. Implementation Checklist

- Assign explicit IDs to every @KafkaListener needing individual control.
- Use KafkaListenerEndpointRegistry to control annotation-driven listeners.
- Distinguish pause/resume from start/stop.
- Verify both pause requested and consumer paused states.
- Use pausePartition when isolating individual partitions and track rebalances.
- Understand that already-polled records can still process after a pause request.
- Enable pauseImmediate only when semantics fit record/batch listeners and after testing.
- Enforce bounded timeouts on listeners and downstream calls.
- Choose AckMode/transactions carefully; never commit offsets before side effects.
- Ensure consumers are idempotent to handle redelivery after crashes.
- Size shutdownTimeout and Spring lifecycle timeouts to real processing budgets.
- Size Kubernetes terminationGracePeriodSeconds to cover drain and close.
- Stop listeners before closing database pools or HTTP clients they depend on.
- Secure pause/resume operational endpoints and log audits.
- Monitor lag, rebalances, commits, pause duration, and shutdown duration.

## 21. Common Misconceptions

- **Pause equals stop:** pausing keeps consumers in the group; stopping closes consumers and can trigger rebalances.
- **Pause stops heartbeats:** containers keep polling to preserve group membership while paused.
- **Pause takes effect instantaneously:** already-polled records may continue processing; pauseImmediate alters when pause takes effect.
- **Resume creates a new consumer:** resume continues the existing consumer; start initializes the lifecycle of a stopped container.
- **Partition pause keeps a permanent owner:** rebalances can move partitions to another consumer.
- **Stop guarantees all records finished:** uncommitted records can be redelivered.
- **Graceful shutdown guarantees exactly-once:** it only coordinates lifecycle; idempotency/transactions are still needed for failure windows.
- **Raising shutdown timeout fixes hung listeners:** configure downstream timeouts and processing bounds rather than simply extending waits.
- **Spring Boot graceful web shutdown automatically stops Kafka per business needs:** web server and Kafka listeners are separate lifecycles that must be coordinated.
- **Long pauses do not affect data:** topic retention still runs; records can expire before the consumer resumes.

Spring Kafka listener containers govern consumer lifecycles, polling, assignments, acknowledgments, and shutdown. Pause/resume throttles fetching while retaining group membership; per-partition pauses limit disruption scope; stopping terminates consumers and allows group rebalances. Proper graceful shutdown drains in-flight work, commits offsets based on real outcomes, closes containers before dependencies, and reserves sufficient orchestration time. Whenever crashes or timeouts remain possible, consumers must be idempotent so redelivered records do not duplicate side effects.
