# Graceful Shutdown, forceStop, and Prefetched Messages

## 1. Scenario: Container Asked to Stop While the Queue Is Still Busy

In the **SPRING_AMQP** module, an application publishes work using `RabbitTemplate` to a RabbitMQ exchange; the exchange routes messages via routing keys/bindings into a queue; and the receiving side uses `@RabbitListener` or `MessageListenerContainer`. When deploying a new release, the application must **stop consumers** to hand off work to another instance.

Suppose queue `payments.work.q` holds 100 messages; consumer A is configured with:

- `prefetchCount = 10`.
- `concurrentConsumers = 1`.
- Each job takes 2 seconds to process.
- ACK after successful processing.

At deployment time, A has already received a batch of deliveries from the broker. One message is actively being processed, while the remaining ones **have been prefetched** but have not run business logic yet. If you call `container.stop()`, where do those deliveries go? When does the container finish stopping? If `forceStop=true` is enabled, can the broker deliver them to consumer B? Could duplicate processing occur?

That is the focus of the **Listener container** chapter's lesson: **"Graceful Shutdown, forceStop, and Prefetched Messages."**

**Most important takeaway:** stopping a listener does not delete the queue, yet how **ACK, NACK, requeue, and prefetched deliveries** are handled determines whether jobs are delayed, handed over cleanly, or risk executing again.

### After This Lesson, You Will Be Able To

1. Distinguish `Ready`, `Unacked`, **in-progress**, and **prefetched but not yet processed**.
2. Describe the default **graceful stop** behavior of Spring AMQP listener containers.
3. Understand `forceStop=true`: finish the current delivery, then return unprocessed prefetched deliveries to the broker through the appropriate mechanism.
4. Avoid confusing `forceStop` with `shutdownTimeout` or `forceCloseChannel`.
5. Evaluate impacts when using `AcknowledgeMode.AUTO`, `MANUAL`, or `NONE`.
6. Practice with `SimpleMessageListenerContainer`, `RabbitTemplate`, and RabbitMQ Management UI.
7. Plan consumer shutdowns during deployments/scale-downs without falsely assuming an exactly-once guarantee.

## 2. How Does Prefetch Work?

### 2.1. Prefetch Is Not a Batch of Processed Messages

RabbitMQ uses consumer prefetch to limit how many **unacknowledged** deliveries the broker can push to a consumer before waiting for processing progress.

Example with `prefetchCount=5` and one consumer:

```text
RabbitMQ queue:
  Ready:     [M6] [M7] [M8] [M9] ...

Consumer A:
  Processing:   [M1]
  Prefetched:   [M2] [M3] [M4] [M5]
  Unacked:      M1, M2, M3, M4, M5

The consumer has not processed M2..M5 yet, though the broker already delivered them.
```

Therefore:

- **Ready:** messages waiting in the queue for broker delivery to a consumer.
- **Unacked:** deliveries already sent for which the broker has not received an ACK.
- **Processing:** one or more deliveries currently executing business logic.
- **Prefetched, unprocessed:** deliveries sent by the broker and sitting in the consumer's buffer/pipeline whose business callback has not run yet.

Both of the latter groups sit inside **Unacked**, so the RabbitMQ Management UI **cannot automatically distinguish** "executing business logic" from "waiting in the prefetch buffer."

### 2.2. Prefetch Is per Consumer, Not Necessarily Application-Wide

In RabbitMQ, prefetch is normally enforced per consumer under matching QoS configuration. With 3 consumers each having prefetch 10, the application can hold **roughly up to 30 unacknowledged deliveries** distributed across consumers (absent other limits).

| Consumers | Prefetch per consumer | Nominal unacked ceiling |
| ---: | ---: | ---: |
| 1 | 1 | About 1 |
| 1 | 10 | About 10 |
| 3 | 10 | About 30 |
| 5 | 20 | About 100 |

This is a **pre-delivery credit limit**, not a promise the broker always sends that exact count. Actual counts can be lower due to queue depth, broker limits, `globalQos` settings, consumer throughput, or connection state.

Some container configurations also use batch sizes or batched ACKs, which affect ACK latency. When designing shutdown, budget for **all unacked deliveries**, not just a single message's processing time.

### 2.3. High Prefetch Has Benefits and Costs

| Potential benefit | Cost / risk |
| --- | --- |
| Fewer delivery round-trips | Many deliveries sit buffered at the consumer, unprocessed |
| Higher throughput for fast callbacks | Queue looks low on Ready even when jobs are not finished |
| Keeps consumers continuously fed | Work handoff on shutdown can take a long time |
| Reduces wait for the next message | When one consumer slows down, deliveries stay stuck on it |
| Enables pipelining | Higher Unacked count and redelivery/duplication scope on channel loss |

Hence **larger prefetch does not automatically mean better overall performance**. Measure throughput, latency, Unacked, processing duration, downstream load, and shutdown duration.

## 3. Normal Container Stop: Graceful Stop

### 3.1. What Is the Container Responsible for When Stopping?

A listener container such as `SimpleMessageListenerContainer` manages:

- Consumer subscriptions with RabbitMQ.
- Connections/channels acquired from `ConnectionFactory`.
- Thread/consumer concurrency and prefetch.
- Dispatching messages to callbacks or `@RabbitListener`.
- Acknowledgements, error handlers, retries, and start/stop lifecycles.

When the app calls `stop()` or Spring closes the context, the container tries to **stop accepting new work** and handle deliveries already in shutdown scope per container policy.

Under normal stop behavior in modern Spring AMQP listener containers, **already-prefetched messages may continue being passed to the listener for processing before the container finishes stopping**. This lets accepted work finish, at the cost of longer shutdowns when prefetch is high or processing is slow.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Listener container
    participant L as Business listener
    B->>C: Deliver M1..M5 (prefetch=5)
    C->>L: Process M1
    Note over C: Normal stop() requested
    L-->>B: ACK M1 after processing
    C->>L: May process prefetched M2..M5
    L-->>B: ACK each successful message
    Note over C: Complete shutdown per timeout/lifecycle
```

**This diagram is a conceptual model, not a guarantee that every container always processes exactly five messages before stopping.** Cancellation timing, active callbacks, ACK mode, connection errors, broker deliveries, and shutdown timeouts change real outcomes.

### 3.2. Advantages of Graceful Stop

- Jobs already received by consumers get a chance to finish before termination.
- Reduces deliveries redelivered solely because of deployments.
- Fits short tasks where minimizing redeliveries is desired.
- Integrates smoothly with rolling deployments when sufficient shutdown time is allocated.

### 3.3. When Graceful Stop Becomes Too Slow

If a consumer has prefetch 20, takes 3 seconds per job, and buffered many deliveries, attempting to drain every prefetched delivery can stretch shutdown significantly.

That impacts:

- Rolling deployment duration.
- Kubernetes termination grace periods.
- Single-active-consumer / exclusive-consumer handoffs.
- How quickly new instances start serving traffic.
- SLAs while old services are shutting down yet hoarding work.

**Never simply add replicas assuming prefetched messages will automatically rebalance.** As long as deliveries remain Unacked on the old consumer, the broker will not reassign them to an idle new replica.

## 4. forceStop: Stop After the Current Delivery, Return Unprocessed Prefetch

### 4.1. Meaning of forceStop

In Spring AMQP versions supporting `forceStop`, configuring:

```java
container.setForceStop(true);
```

instructs the container when stopped to **stop after finishing the message currently being processed**, instead of continuing through all remaining prefetched messages. Prefetched deliveries that are **unprocessed and unacknowledged** become eligible for redelivery when the consumer/channel closes per broker semantics.

This fits cases where you want to:

- Hand off the queue to another consumer sooner.
- Scale down a consumer holding many prefetched messages.
- Shorten container shutdown without abruptly interrupting the in-flight callback.
- Speed up failover when using **single active consumer** or exclusive consumers, provided other settings align.

**`forceStop=true` does not mean "kill the thread immediately."** It aims to **let the in-progress message finish** and skip draining the remaining prefetch buffer. If a business callback hangs forever, `forceStop` alone **cannot resolve** a callback that never returns.

### 4.2. Example: One Consumer with Prefetch = 5

At the moment stop is requested:

```text
Queue:
  Ready: [M6] [M7] [M8] ...

Consumer A:
  M1 : currently processing
  M2 : prefetched, unprocessed
  M3 : prefetched, unprocessed
  M4 : prefetched, unprocessed
  M5 : prefetched, unprocessed
```

Comparing the two options:

| Mode | Behavior after stop requested | Expected outcome |
|---|---|---|
| `forceStop=false` (normal stop) | Allows draining already-received/prefetched deliveries per shutdown lifecycle and timeout | M2..M5 can keep running through the callback and get ACKed |
| `forceStop=true` | Finishes M1, then stops dispatching remaining unprocessed prefetched deliveries | Remaining unacked M2..M5 can be requeued by the broker and delivered to another consumer |

Diagram:

```mermaid
flowchart LR
    Q["Queue + broker"] -->|"Prefetch M1..M5"| C["Consumer A"]
    C --> M1["M1 processing"]
    C --> BUF["M2..M5 unprocessed"]
    M1 -->|"ACK after processing"| DONE["M1 finished"]
    BUF -->|"forceStop, consumer closes"| R["Broker requeues M2..M5"]
    R --> B["Consumer B can receive"]
```

**Do not treat specific message counts as absolute guarantees.** ACKs may arrive right around stop time, the broker may have pushed another delivery, some deliveries may have just started processing, and another consumer may pick up requeued messages almost instantly.

### 4.3. Why Say "Requeue" Instead of "Stays Ready"?

When a delivery is unacknowledged and its consumer/channel closes, the broker returns the message to redeliverable queue state. It may appear briefly in **Ready**, then immediately move to **Unacked** as consumer B picks it up.

Thus dashboards may **not catch a Ready spike** even though a handoff happened. Combine:

- Delivery/ACK and redelivery counts.
- Business message IDs.
- Stop/start timestamps.
- Consumer counts and container IDs.
- Application logs from both A and B.
- Final unprocessed message counts, not a single metric snapshot.

### 4.4. forceStop Is Not a "Zero Duplicates" Policy

Suppose consumer A wrote M1 to the database, then lost its connection before ACKing. The broker can redeliver M1 to B regardless of whether `forceStop` is true or false.

Therefore the system still requires:

- `eventId`/`commandId` or a stable idempotency key.
- Unique constraints or deduplication wherever side effects occur.
- Clear transaction boundaries.
- Bounded retries and dead-lettering for unprocessable errors.

**`forceStop` optimizes delivery handoff; it does not provide end-to-end exactly-once.**

## 5. Four Attributes Easily Confused with One Another

| Attribute / operation | What question does it answer? | Primary effect |
|---|---|---|
| `prefetchCount` | How many unacked deliveries can the broker push ahead? | Limits how much work sits "on the consumer" |
| `forceStop` | On stop, should the container keep processing already-prefetched but unstarted deliveries? | Stops after current message and returns remaining prefetch to the broker per mechanism |
| `shutdownTimeout` | How long can the container wait for consumers to finish shutting down? | Caps shutdown wait duration |
| `forceCloseChannel` | When `shutdownTimeout` expires and consumers haven't stopped, should the container force-close channels? | Lets shutdown finish; unacked deliveries may redeliver |

### 5.1. shutdownTimeout Does Not Enable forceStop

Example:

```java
container.setShutdownTimeout(45_000L);
```

This gives the container a configured shutdown wait window—it **does not** mean every message is guaranteed to finish within 45 seconds. If a callback outlasts the timeout, behavior follows `forceCloseChannel`, lifecycle rules, and runtime conditions.

Too short a timeout can close channels before side effects/ACKs finish, triggering redeliveries. Too long a timeout delays deployments.

### 5.2. forceCloseChannel Differs from forceStop

- **`forceStop=true`:** changes how **prefetched messages** are handled on stop; does not intentionally interrupt the active message.
- **`forceCloseChannel=true`:** governs what happens when consumers fail to stop within `shutdownTimeout`; forcing channels closed can cause **unacknowledged in-progress deliveries** to redeliver.

These two flags solve **two separate problems**. For graceful handoffs, tune `forceStop` and prefetch first; never pair an ultra-short timeout with force-close as a way to "guarantee a clean stop."

### 5.3. Stopping a Container Does Not Delete the Queue

Calling `container.stop()`:

- Does not delete exchanges.
- Does not delete queues.
- Does not alter bindings.
- Does not delete Ready messages just because consumers stopped.
- Does not stop producers from publishing.

If publishers keep sending, backlog grows while consumers are down. Surviving restarts depends on queue durability, message persistence, publisher confirms, queue type, and infrastructure.

### 5.4. Disabling autoStartup Differs from Runtime Stop

`autoStartup=false` prevents the listener container from auto-starting when the Spring context boots. `stop()` acts on an **already-running** container.

If you want to publish messages and observe them sitting Ready before starting consumers, `autoStartup=false` works in a lab; however, it does not exercise `forceStop` because the container has not prefetched anything yet.

## 6. Acknowledge Mode Decides What Can Be Redelivered

### 6.1. AUTO: Container ACKs After Callback Success

With `AcknowledgeMode.AUTO`:

```java
@RabbitListener(queues = "orders.work.q")
public void handle(String orderId) {
    orderService.process(orderId);
    // Container ACKs after method succeeds, under this mode.
}
```

If the callback throws an exception, the container rejects/NACKs, requeues, or dead-letters per error-handling config.

When `forceStop=true`, prefetched messages not yet handled by the callback and still unacked can be redelivered. The active message should be allowed to finish, though if the connection/channel drops before ACK, redelivery remains possible.

**Never swallow exceptions and return normally** when business processing failed: the container will mistakenly ACK incomplete work.

### 6.2. MANUAL: Application Must Acknowledge Each Delivery

With `AcknowledgeMode.MANUAL`, application code calls:

```java
long deliveryTag = message.getMessageProperties().getDeliveryTag();

// After transaction/side effect succeeds:
channel.basicAck(deliveryTag, false);

// Or when explicitly declining to process without requeue:
channel.basicReject(deliveryTag, false);
```

These are **mutually exclusive alternatives**—never call both on the same delivery. A delivery tag is valid only on the **channel that delivered the message**.

During `forceStop`:

- **Already-ACKed** deliveries will not be requeued.
- Still-**Unacked** deliveries can be redelivered by the broker when the consumer/channel closes.
- If code forgets to ACK while the channel stays open, messages stay Unacked until the channel closes.
- If the callback performed side effects without ACKing, redelivery will repeat side effects without idempotency.

**Never pass a RabbitMQ `Channel` to arbitrary background threads** for deferred ACKs. Once a channel closes or recovers, old delivery tags are invalid on new channels.

### 6.3. NONE: No Requeue Guarantee for Auto-Acked Deliveries

`AcknowledgeMode.NONE` corresponds to RabbitMQ consumer auto-ack: the broker treats deliveries as accepted immediately without waiting for business callback ACKs.

Once the broker auto-acks a message, on shutdown or process crash you **cannot expect the broker to recover messages just because business logic didn't finish**. Specifically, never turn on `NONE` and assume `forceStop=true` will rescue the prefetch backlog.

| Mode | Unprocessed message when consumer stops | Key caveat |
| --- | --- | --- |
| AUTO | If unacked, broker can redeliver | Consumer must be idempotent |
| MANUAL | If unacked, broker can redeliver | Application code is responsible for proper ACK/NACK |
| NONE | May already be treated as delivered/acknowledged by broker | Unsuitable when unfinished work must be recovered |

**A prerequisite for requeueing is that the message is actually still unacknowledged.** `forceStop` cannot recover messages already ACKed or deleted.

## 7. Prefetch, Requeue, and Processing Order

### 7.1. Prefetched Messages Can Switch Consumers

Two replicas subscribed to `payments.work.q`:

```text
Before shutdown:
  Consumer A: Unacked [M1 ... M10]
  Consumer B: Active, has capacity for more

A receives stop(forceStop=true):
  M1 in progress -> if it completes, ACK
  M2..M10 unprocessed -> eligible for requeue
  B may receive part or all of them

After shutdown:
  B receives requeued messages and processes them per business rules.
```

How many messages get redelivered depends on exact state at stop time. Never build dashboards assuming "`forceStop` always creates exactly `prefetchCount - 1` redeliveries."

### 7.2. Publish Order Is Not Completion Order

All of these cause completion order to differ from publish order:

- Multiple competing consumers reading one queue.
- Consumer B receiving requeued messages while processing other messages.
- A message hitting retries or moving to a DLQ.
- Callbacks having varying durations.
- Consumer A ACKing an earlier message after B already finished a later one.

If business logic requires ordering per `orderId`, design key partitioning/serialization or an appropriate single-active-consumer setup. **`forceStop` does not preserve global completion order.**

### 7.3. Is the Redelivered Flag Useful?

When the broker redelivers a message, the delivery carries a `redelivered` flag:

```java
boolean redelivered =
        message.getMessageProperties().isRedelivered();
```

This flag aids diagnostics, yet **does not replace an idempotency key**:

- It is not an exact retry counter.
- A message may be reprocessed because the producer published another copy, not only via queue redelivery.
- It does not prove whether side effects previously ran or not.

Use a **stable business event ID** to detect duplicate work, not delivery tags or the redelivered bit.

## 8. SimpleMessageListenerContainer and DirectMessageListenerContainer

Spring AMQP has two common containers:

- **`SimpleMessageListenerContainer` (SMLC):** uses internal threads/queues to pass deliveries from the RabbitMQ client to the listener, supporting dynamic concurrency in certain configurations.
- **`DirectMessageListenerContainer` (DMLC):** listener callbacks typically run directly on RabbitMQ client threads; consumer concurrency is configured differently from SMLC.

Both manage deliveries, ACKs, and lifecycle. However, **thread layout and the exact timing of when callbacks pull prefetched deliveries differ**; when testing `forceStop`, test with the exact container type running in production.

| Question | SMLC | DMLC |
|---|---|---|
| Listener container managing consumers and ACK? | Yes | Yes |
| Prefetch configuration? | Yes | Yes |
| Works with `@RabbitListener`? | Yes, via matching factory | Yes, via matching factory |
| Concurrency config | `concurrentConsumers` / `maxConcurrentConsumers` | `consumersPerQueue` and dedicated settings |
| Callback execution | Dispatched through container/worker threads | Closer to RabbitMQ client delivery threads |
| Force-stop when supported by version | Supports stopping after current message | Verify behavior on your version/factory |
| Verifying unprocessed prefetched count | Via ACKs + logs/metrics | Via ACKs + logs/metrics |

**Never port SMLC concurrency code to DMLC without checking the API.** Factories and properties differ by container type.

When reading `forceStop` docs, check your exact Spring AMQP version: this property was added in updates to modern Spring AMQP branches. If an older project lacks the setter/property, do not assume shutdown behaves identically to newer versions.

## 9. Spring Boot Demo: Normal Stop vs. forceStop

The lab below uses an SMLC with **one consumer**, `prefetch=10`, 20 work messages, and a callback taking ~1.5 seconds per message. The app triggers `container.stop()` after publishing to compare prefetched work handling.

**Run tests on a clean lab queue with no stray consumers.** Never run fault-injection exercises or discard data on real production queues.

### 9.1. Prerequisites

- Java 17+ and Spring Boot compatible with a Spring AMQP version providing `setForceStop`.
- Local RabbitMQ, e.g., via Docker.
- Maven or Maven Wrapper.

Start a lab RabbitMQ if no broker occupies those ports:

```bash
docker run -d --name rabbitmq-force-stop-demo \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

RabbitMQ Management UI is at `http://localhost:15672`, with default local credentials `guest/guest`. Production must use dedicated accounts/secrets; `guest` restricts remote connections.

Maven dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

If running the app in its own container, `localhost` in `application.yml` points to the **app container**, not RabbitMQ. Use the Docker network service name or proper host instead.

### 9.2. application.yml Configuration

```yaml
spring:
  application:
    name: rabbitmq-force-stop-lab
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

lab:
  force-stop: false
  prefetch: 10
```

Set `force-stop: false` to run the graceful scenario first. For the force-stop run, switch it to `true`. `lab.force-stop` is a **custom demo config variable**, not a built-in Spring Boot property.

Enabling publisher confirms and returns merely configures signal collection; this demo omits handlers checking each publish. In production, actually monitor confirms/returns before assuming the broker accepted and routed messages.

### 9.3. Declaring Exchange, Queue, and Binding

Create `LabTopology.java`:

```java
package com.example.forcestop;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LabTopology {

    public static final String EXCHANGE = "lab.shutdown.events";
    public static final String QUEUE = "lab.shutdown.work.q";
    public static final String ROUTING_KEY = "jobs.run";

    @Bean
    DirectExchange shutdownExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue shutdownQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding shutdownBinding(
            Queue shutdownQueue,
            DirectExchange shutdownExchange) {

        return BindingBuilder.bind(shutdownQueue)
                .to(shutdownExchange)
                .with(ROUTING_KEY);
    }
}
```

This demo omits a DLQ to focus on the happy path; errors/retries/DLQ are covered in section 12. In production, if a listener throws and rejects without requeue while **no DLX exists**, messages may be lost. The lab assumes normal callbacks succeed.

Spring Boot's standard `RabbitAdmin` declares topology on broker connect. If a resource with the same name exists with different arguments, pick a fresh lab name or plan a migration; never delete a queue containing real messages.

### 9.4. Container with Configurable prefetch and forceStop

Create `LabContainerConfig.java`:

```java
package com.example.forcestop;

import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.MessageListener;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LabContainerConfig {

    @Bean
    SimpleMessageListenerContainer labContainer(
            ConnectionFactory connectionFactory,
            @Value("${lab.force-stop:false}") boolean forceStop,
            @Value("${lab.prefetch:10}") int prefetch) {

        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);

        container.setQueueNames(LabTopology.QUEUE);
        container.setConcurrentConsumers(1);
        container.setPrefetchCount(prefetch);
        container.setAcknowledgeMode(AcknowledgeMode.AUTO);

        container.setForceStop(forceStop);
        container.setShutdownTimeout(45_000L);
        container.setForceCloseChannel(true);

        // Use this lab only to process valid messages successfully.
        MessageListener listener = message -> {
            String jobId = new String(
                    message.getBody(),
                    StandardCharsets.UTF_8
            );

            System.out.printf(
                    "[CONSUMER] start job=%s redelivered=%s%n",
                    jobId,
                    message.getMessageProperties().isRedelivered()
            );

            try {
                Thread.sleep(1_500L);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Interrupted while processing " + jobId, ex
                );
            }

            System.out.println("[CONSUMER] done job=" + jobId);
            // AUTO container sends ACK after callback succeeds.
        };

        container.setMessageListener(listener);
        return container;
    }
}
```

Explanation:

- `setConcurrentConsumers(1)` keeps observation straightforward.
- `setPrefetchCount(10)` lets the broker push multiple messages ahead before ACKs.
- `setAcknowledgeMode(AUTO)`: container ACKs after each callback completes normally per rules.
- `setForceStop(forceStop)`: selects graceful drain vs. stopping after the active delivery.
- `setShutdownTimeout(45_000L)`: gives shutdown ample time in the demo to observe differences rather than timing out prematurely.
- `setForceCloseChannel(true)`: if shutdown timeout expires, the container can force-close channels; this is **distinct** from `forceStop`.
- Callback sleeps 1.5 seconds to visualize slow work—**not a production business pattern**.

With real data, never equate finishing a sleep with business success; ACK only after essential side effects succeed safely with redelivery tolerance.

### 9.5. Publisher and Stop Trigger in ApplicationRunner

Create `StopScenario.java`:

```java
package com.example.forcestop;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;

@Configuration
public class StopScenario {

    @Bean
    ApplicationRunner runScenario(
            RabbitTemplate rabbitTemplate,
            @Qualifier("labContainer")
                    SimpleMessageListenerContainer container) {

        return args -> {
            System.out.println("[LAB] publish 20 jobs");

            for (int i = 1; i <= 20; i++) {
                rabbitTemplate.convertAndSend(
                        LabTopology.EXCHANGE,
                        LabTopology.ROUTING_KEY,
                        "job-" + i
                );
            }

            Thread.sleep(1_000L);

            System.out.println("[LAB] requesting container.stop()");
            long startedAt = System.nanoTime();

            container.stop();

            long elapsedMillis =
                    (System.nanoTime() - startedAt) / 1_000_000L;

            System.out.printf(
                    "[LAB] stop() returned, elapsed=%d ms%n",
                    elapsedMillis
            );
        };
    }
}
```

Create `ForceStopLabApplication.java`:

```java
package com.example.forcestop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ForceStopLabApplication {

    public static void main(String[] args) {
        SpringApplication.run(ForceStopLabApplication.class, args);
    }
}
```

All classes sit under package `com.example.forcestop` for Spring Boot component scanning. The listener container is a `@Bean` managed by Spring's lifecycle; `ApplicationRunner` executes after the context starts.

**Exact timing can vary:** consumers may begin receiving messages as soon as they are published, even before the loop finishes publishing all 20 jobs. Therefore, never predict exact Unacked or Ready counts at the 1-second mark.

### 9.6. Scenario A — forceStop=false

Keep:

```yaml
lab:
  force-stop: false
  prefetch: 10
```

Run:

```bash
./mvnw spring-boot:run
```

When `container.stop()` is called, the container shuts down under **graceful lifecycle**: it can keep processing already-prefetched messages before exiting, within timeout and runtime conditions.

Observe:

- `[CONSUMER] start/done` logs appearing after `[LAB] requesting container.stop()`.
- How many messages finish before stop completes.
- Elapsed time until `container.stop()` returns.
- Ready/Unacked counts before and after shutdown.
- Undelivered messages staying Ready if no other consumer exists.

**Key observation:** normal stop **takes longer** because it tries to complete prefetched deliveries.

### 9.7. Scenario B — forceStop=true

For a fair comparison, use a **clean lab queue** with no stray consumers, publish the same number of messages, and keep prefetch and processing duration identical. Switch to:

```yaml
lab:
  force-stop: true
  prefetch: 10
```

Re-run the application. When the container stops:

- The message currently inside the callback gets a chance to finish.
- The container does not drain the rest of the buffered prefetch.
- Unacked deliveries in the prefetch buffer can be requeued when the consumer/channel closes.
- Without another consumer, they remain Ready for the next startup.
- If consumer B is active on the same queue, B can immediately receive the returned messages.

**Never claim exactly 19 messages will stay Ready.** By stop time, several messages may have run, ACKed, or been in transit; outcomes depend on scheduling and ACK timing.

### 9.8. How to Inspect the Queue in RabbitMQ

In the Management UI at `http://localhost:15672`, open queue `lab.shutdown.work.q`:

- `Ready`: waiting for delivery.
- `Unacked`: delivered, awaiting ACK.
- `Consumers`: active consumers recorded by the broker.
- `Deliver / Ack / Redeliver rates`: verify progress and redeliveries.

Or check via RabbitMQ CLI inside the container:

```bash
docker exec rabbitmq-force-stop-demo rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged consumers
```

Metrics update periodically; inspect across multiple timestamps and correlate with log IDs. If another consumer runs, queue Ready stays low because deliveries shift straight to B.

### 9.9. Re-Testing with Clean Data

Every `ApplicationRunner` execution **adds 20 more messages**. Reusing the old queue mixes the second run with the first run's leftover backlog.

Only in non-critical lab environments, you can purge the queue in the Management UI before each experiment. **Purge deletes Ready messages and is not a backup; never run it on production queues.**

Alternatively, use a fresh queue name per run, updating topology/routing and observing the right queue. Never delete real queues merely to reset message counts.

## 10. Using forceStop with @RabbitListener

Earlier examples used an SMLC bean directly. With `@RabbitListener`, apps typically configure `SimpleRabbitListenerContainerFactory` to apply settings when containers are created.

An **alternative** demo configuration—do not run another listener on the same queue concurrently:

```java
@Configuration
@EnableRabbit
public class ListenerFactoryConfig {

    @Bean("handoverListenerFactory")
    SimpleRabbitListenerContainerFactory handoverListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setForceStop(true);
        factory.setShutdownTimeout(45_000L);

        return factory;
    }
}
```

Required imports:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
```

Method registration:

```java
@Component
public class OrderWorker {

    @RabbitListener(
        id = "handover-worker",
        queues = "lab.shutdown.work.q",
        containerFactory = "handoverListenerFactory"
    )
    public void handle(String jobId) {
        process(jobId);
    }
}
```

**Note:** `process(jobId)` in the snippet represents business logic you must implement. This example shows factory selection, not a standalone runnable class. If your Spring AMQP version lacks `setForceStop` on the factory, consult that version's API and configure the container appropriately.

### Controlling the @RabbitListener Container by ID

Instead of holding a direct `SimpleMessageListenerContainer` reference like in the lab, use `RabbitListenerEndpointRegistry`:

```java
@Autowired
RabbitListenerEndpointRegistry registry;

public void pauseConsumer() {
    MessageListenerContainer container =
            registry.getListenerContainer("handover-worker");

    if (container != null && container.isRunning()) {
        container.stop();
    }
}
```

For annotation listeners, `handover-worker` is the **endpoint ID**, not the queue name. Calling `stop()` on that container honors the `forceStop` configuration from the factory that created it.

**Never run a raw SMLC bean and a `@RabbitListener` on the same queue simultaneously in the same lab** when making controlled comparisons; they act as competing consumers and split messages.

## 11. Rolling Deployment, Kubernetes, and Single Active Consumer

### 11.1. Consumer Handoff During a Rolling Update

A desirable timeline:

```text
T0  Replica A is receiving and processing messages.
T1  Replica B starts and connects to RabbitMQ.
T2  Orchestrator sends stop signal to A.
T3  Container A stops accepting new deliveries.
T4  A finishes the in-progress delivery.
T5  With forceStop, unprocessed prefetched deliveries return to broker.
T6  B receives Ready/requeued messages and continues work.
```

Prerequisites:

- B is genuinely ready to consume with queue permissions.
- The queue is not deleted when A stops.
- Producers/consumers share compatible topology and message schemas.
- B processes idempotently when messages redeliver.
- Sufficient **termination grace period** exists for A to finish its callback and shut down.

### 11.2. Kubernetes terminationGracePeriodSeconds

On Kubernetes, when a Pod terminates, the app receives a shutdown signal. Still, **containers can shut down gracefully only if enough time remains and the process handles shutdown properly**.

Illustrative deployment snippet:

```yaml
spec:
  terminationGracePeriodSeconds: 60
```

60 is just an example. Size it from **p99 single-message processing duration**, connection/channel close overhead, Spring lifecycle, and external dependencies rather than a single fixed formula.

**Spring Boot's `server.shutdown=graceful` mainly applies to the HTTP web server**, not a dedicated guarantee for RabbitMQ consumers. Verify listener container lifecycle and real Pod termination behavior.

### 11.3. Single Active Consumer and forceStop

RabbitMQ provides **single active consumer** on supported queue types/scenarios, allowing only one consumer to receive deliveries at a time. When consumer A leaves, consumer B can be promoted to active.

If A holds many prefetched messages and tries to drain all of them during shutdown, failover drags out. `forceStop=true` can speed up handoff by finishing only the active delivery and returning the rest to the queue.

However:

- `forceStop` does not enable single active consumer by itself.
- Running multiple pods does not make the broker enforce a single active consumer automatically.
- B still waits for the broker's active-selection rules per queue type/topology.
- Redeliveries and post-failover completion order must still be tested.

### 11.4. Exclusive Consumers Have Their Own Constraints

An exclusive consumer grants queue consumption exclusively to one consumer within broker feature scope. While A holds exclusivity, B cannot consume until A actually cancels its subscription or closes its connection.

`forceStop` can help A return prefetched messages faster, yet **does not replace properly releasing exclusive consumers** or resolve cluster-level contention.

## 12. Errors, Retries, and Dead-Lettering During Container Stop

### 12.1. forceStop Does Not Replace Listener Error Handlers

`forceStop` primarily governs how shutdown handles prefetched deliveries. Once a callback starts and throws an exception, the container still applies its error policy:

- Requeue per configuration.
- Bounded retries with backoff.
- Reject without requeue.
- Dead-letter to DLX/DLQ when topology is configured.

That policy is **distinct** from returning unprocessed prefetched deliveries on consumer stop. Never treat `forceStop` as a substitute for retries/DLQ.

### 12.2. DLQ Model for Poison Messages

~~~mermaid
flowchart TD
    Q["Work queue"] --> C["Consumer"]
    C --> D{"Callback processing"}
    D -->|"Success"| A["ACK"]
    D -->|"Transient error"| R["Bounded retry + backoff"]
    R --> C
    D -->|"Unprocessable"| N["Reject/NACK requeue=false"]
    N --> X["Dead-letter exchange"]
    X --> DLQ["Dead-letter queue"]
    Q -.->|"forceStop + unacked<br/>unprocessed prefetch"| Q
~~~

**Messages do not go to the DLQ simply because they were requeued during shutdown.** Requeue returns messages to the main queue for delivery; dead-lettering occurs only under matching reject/TTL/limit conditions and DLX policy.

### 12.3. Never Use Infinite Requeues for Structural Errors

Malformed JSON or schema violations will not heal on retry. If default requeue stays on without retry limits, consumers can get trapped in a hot error loop after restarting.

Distinguish clearly:

| Cause | Sensible handling |
| --- | --- |
| Consumer stopped, delivery unacked | Broker can redeliver; consumer is idempotent |
| Transient DB timeout | Bounded retry with backoff |
| Broken JSON / schema | Quarantine/DLQ; fix producer/contract |
| Callback finished yet ACK lost | Redelivery may occur; deduplicate by ID |
| Publisher unsure if broker accepted | Publisher confirms/returns, outbox, and safe retry |
| Broker lost queue/disk | Check durability, queue type, backups, and infra |

### 12.4. Transactions and ACK

Suppose a business listener updates the database and then ACKs:

```text
Receive OrderPaid(eventId=E1)
  -> DB transaction commits
  -> Container sends RabbitMQ ACK
```

If a crash happens after commit but before ACK, E1 can be redelivered. **Neither graceful stop nor `forceStop` completely closes this window.** To avoid double writes, use unique event IDs, DB transactions, and idempotency.

Likewise, `@Transactional` on a producer method that writes to the DB and calls `RabbitTemplate.convertAndSend` **does not** automatically create a distributed atomic transaction between database and RabbitMQ. For critical event sources, consider a transactional outbox.

## 13. Measuring Shutdown: Which Metrics to Watch?

| Metric or signal | Meaning | How to use |
| --- | --- | --- |
| `messages_ready` | Messages waiting in queue | Unpushed broker backlog |
| `messages_unacknowledged` | Messages delivered, awaiting ACK | Reveals prefetch / in-flight work |
| Consumer count | Registered consumers | Verify A detached and B attached |
| ACK rate | Rate of confirmed deliveries | Distinguishes active work from completed work |
| Redelivery rate / `redelivered` flag | Redelivered messages | Helps observe handoff |
| Time to stop | Duration from stop request to container stopped | Compare graceful vs. `forceStop` |
| Callback duration | Business processing time per message | Size prefetch and termination window |
| DLQ length/rate | Dead-lettered failed messages | Detect poison messages / exhausted retries |
| Business completed IDs | Work committed successfully | Avoid misreading broker counters alone |

### Misleading Dashboard Snapshots

**Before stop:** Low Ready, high Unacked. Operators think the queue is nearly empty while consumer A actually holds a batch of work.

**After `forceStop`:** Ready may spike briefly and drop immediately as B consumes. Never conclude "messages were lost" from a single Ready snapshot.

**After a crash:** Redeliveries rise, possibly including messages whose side effects A already committed before losing ACK. That is why you must **track unique completed business IDs**, not just delivery counts.

### Helpful Logging

Log in structured fields:

```text
timestamp | instance | listenerId | queue | eventId | phase
10:01:00  | A        | worker-1   | work  | E101    | received
10:01:02  | A        | worker-1   | work  | E101    | completed
10:01:02  | A        | worker-1   | work  | -       | stop-requested
10:01:03  | B        | worker-1   | work  | E102    | received-redelivered
```

These log lines are illustrative only. Never log full payloads containing personal data or secrets; log correlation IDs, event IDs, queues, and latencies.

## 14. Extended Hands-On Scenarios

### Scenario A — Prefetch=1 Then Stop

Set `lab.prefetch=1`, keeping one consumer and the same processing time. With only one Unacked delivery, virtually nothing sits in the prefetch buffer to return. **`forceStop` makes much less difference** compared to graceful stop.

Question: is the throughput/latency trade-off acceptable?

### Scenario B — Prefetch=20, Slow Processing

Raise prefetch to 20, keep one consumer, and compare stop duration. With `forceStop=false`, the container drains a large prefetch batch before stopping; `forceStop=true` returns unprocessed deliveries to the broker.

Question: does higher prefetch improve throughput enough to justify the shutdown latency?

### Scenario C — Two Consumers on the Same Queue

Run two application instances on the same RabbitMQ queue. Request A to stop with `forceStop` while watching B.

Questions:

1. Do messages prefetched on A appear on B?
2. Does B reprocess any message ID for which A already wrote side effects?
3. Does completion order still match publish order?

### Scenario D — Hung Callback

Simulate a business API lacking a read timeout so the callback hangs. Trigger `forceStop`.

Question: does `forceStop` automatically kill the callback immediately? **Never assume it does.** Configure timeouts on HTTP/DB clients, monitor callback duration, design cancellation, and avoid infinite waits.

### Scenario E — MANUAL Mode Forgetting to ACK

On a dedicated lab queue, create a MANUAL listener that skips ACKing. Watch Unacked climb up to prefetch, then stop the container and observe requeueing once the channel closes.

Question: while the consumer runs without ACKing, why don't messages return to Ready yet? Because the broker holds deliveries **Unacked on an open channel**.

### Scenario F — AUTO ACK Before/After DB Commit

In a test environment, distinguish:

- Callback writes DB and returns normally → container ACKs.
- Callback writes DB then crashes before ACK → possible redelivery.
- Callback swallows DB write failure and returns normally → container may wrongly ACK.

Question: which idempotency and transaction boundaries prevent duplicate execution while preserving retries for transient failures?

## 15. Troubleshooting

| Symptom | Possible causes | Resolution |
| --- | --- | --- |
| `stop()` takes long to exit | Container draining prefetched deliveries; slow callback | Measure Unacked/duration, lower prefetch if suitable, consider `forceStop` |
| `forceStop` enabled yet current job still runs long | `forceStop` does not forcibly interrupt in-progress message | Enforce business timeouts; align shutdown grace period |
| B still does not receive A's prefetched messages | A hasn't closed consumer; deliveries still Unacked; exclusive/SAC active | Inspect lifecycle/channels/consumer count and ownership rules |
| No Ready spike seen after `forceStop` | B picked them up too quickly | Check redelivery/delivery logs, IDs, and multiple snapshots |
| Message reprocessed after shutdown | Side effect finished yet ACK never reached broker | Enforce business-ID idempotency |
| `forceCloseChannel` triggers reprocessing | Shutdown timeout closed channel before broker received ACK | Raise timeout appropriately, fix callbacks, enforce idempotency |
| `forceStop` setting fails to compile | Spring AMQP version lacks the API or uses a different factory | Check actual container API/version |
| Stopping `@RabbitListener` does not affect right consumer | Wrong endpoint ID or wrong registry | Verify `RabbitListenerEndpointRegistry` and container ID |
| Low Ready yet large business backlog | Many deliveries sitting Unacked due to prefetch | Inspect Ready + Unacked and callback progress |
| Messages not requeued on consumer crash | ACK mode `NONE` or already ACKed | Verify acknowledge mode and ACK timing |
| Failing message loops endlessly after restart | Poison message + unbounded requeue | Bounded retries, dead-lettering, alerts |
| DLQ stays empty on `forceStop` | Requeue is not dead-lettering | Check Ready/Unacked on work queue instead of expecting DLQ growth |
| Shutdown killed mid-processing | Pod/service manager timeout shorter than work duration | Adjust termination window and business timeouts |
| Changing prefetch did not change stop time | Few prefetched deliveries existed at stop time | Check Unacked, consumer count, and actual traffic |
| Publisher confirmed yet consumer hasn't processed | Confirm and consumer ACK are two independent mechanisms | Track business completion separately |

## 16. Pre-Rolling-Deploy Production Checklist

1. **Which queue type?** Classic/quorum/stream have distinct consumption and redelivery semantics; this lesson focuses on AMQP work queues.
2. **Which container?** `SimpleMessageListenerContainer` or `DirectMessageListenerContainer`? Does your version support `forceStop`?
3. **What prefetch and concurrency?** How many deliveries at most can sit Unacked when stopping?
4. **Which ACK mode?** Does AUTO/MANUAL protect unfinished deliveries? Was `NONE` enabled by mistake?
5. **What is callback p99 duration?** Are external DB/HTTP timeouts short enough to finish within the grace period?
6. **Is fast handoff needed?** During scale-down or with single active consumer, is `forceStop` appropriate?
7. **How are `shutdownTimeout` and `forceCloseChannel` tuned?** Could channels close before side effects/ACKs complete?
8. **Is idempotency in place?** Will redeliveries after crash/force-close double-charge or send duplicate emails?
9. **Are retry/DLQ ready?** Never infinitely requeue poison messages, and never confuse `forceStop` with routing to DLQ.
10. **Tested on staging?** Verify Ready, Unacked, redeliveries, stop duration, consumer B pickup, and completed business IDs.

## 17. Conclusion

Stopping a Spring AMQP consumer involves three distinct questions:

**First, how many messages did the broker push ahead?** That is **prefetch**. Prefetched but unacked messages stay in **Unacked**, even when business callbacks haven't run yet.

**Second, on stop, should remaining prefetched messages be drained?** Graceful stop generally tries to finish accepted deliveries per lifecycle and timeout. `forceStop=true` directs the container to **finish the in-progress message and stop**, returning unprocessed prefetched deliveries to redelivery instead of draining everything.

**Third, if shutdown takes too long, should channels be closed?** `shutdownTimeout` and `forceCloseChannel` govern wait limits and force-closing connections/channels; they are **separate** from `forceStop`.

```text
RabbitTemplate -> Exchange -> Queue -> ListenerContainer(prefetch=N)
                                        |
                                        +-- active callback -> ACK on success
                                        |
                                        +-- unprocessed prefetched messages
                                              |
                           graceful stop -----+--> may continue processing
                           forceStop=true ----+--> returned to broker if unacked
```

**The right choice is not "always enable `forceStop`," but balancing throughput, shutdown latency, and handoff responsiveness.** For reliable asynchronous processing, combine proper topology, publisher confirms/returns, well-timed ACKs, retry/dead-lettering, transactions/outbox, idempotency, and end-to-end observability.

### Official References

- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Cancel Notifications](https://www.rabbitmq.com/docs/consumer-cancel)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
