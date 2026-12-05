# ThreadChannelConnectionFactory and Thread-Bound Channel Lifecycle

## Lesson Objectives

In the **SPRING_AMQP** module, `RabbitTemplate` sends messages to RabbitMQ, while `@RabbitListener` receives messages through listener containers. Both need AMQP connections and channels to interact with the broker. Spring AMQP offers multiple ways to manage these resources; **`ThreadChannelConnectionFactory`** is a specialized option when an application wants a **channel bound to the current Java thread** and reusable across multiple operations on that very thread.

This lesson belongs to the **Connections and Channels** chapter. After studying it, you will be able to:

- Distinguish **TCP connections**, **AMQP channels**, **Java threads**, and the lifecycle of a `RabbitTemplate` call.
- Explain how `ThreadChannelConnectionFactory` retains channels via thread-binding and how it differs from `CachingConnectionFactory`.
- Call `closeThreadChannel()` in the right place, especially when using thread pools.
- Create a Spring Boot example sending multiple sequential messages on a worker thread and verify channel reuse.
- Recognize limits around message ordering, thread safety, publisher confirms, transactions, recovery, and resource management.

> **Scope:** This content uses Spring AMQP APIs to communicate with RabbitMQ over AMQP 0-9-1. `ThreadChannelConnectionFactory` is an **application-side** channel management mechanism, not a new connection or channel type defined in the AMQP protocol.

## 1. Reviewing Connections, Channels, and Threads

When an application sends messages, these three layers play different roles:

| Component | Actual Object | Responsibility |
|---|---|---|
| **Connection** | A TCP/AMQP connection to the RabbitMQ broker | Authenticates, establishes the AMQP session, and carries frames for multiple channels. |
| **Channel** | Logical channel multiplexed over a connection | Executes `basic.publish`, `basic.consume`, `basic.ack`, `queue.declare`, transactions, or publisher confirms per channel state. |
| **Thread** | Java execution thread in the application | Runs code calling `RabbitTemplate` or listener/executor work; not an AMQP resource itself. |
| **ConnectionFactory** | Spring AMQP bean providing connections/channels | Determines how the application creates, reuses, and closes resources. |

One connection can have **multiple channels**. Using channels saves the application from opening a separate TCP connection for every publish. However, **RabbitMQ Java client channels must not be used concurrently by arbitrary threads**: sharing a single channel across multiple threads can interleave commands and protocol state, causing hard-to-reproduce errors.

```mermaid
flowchart TB
    APP["Spring Boot Application"] --> F["ConnectionFactory"]
    F --> C["TCP/AMQP Connection"]
    C --> CH1["Channel 1"]
    C --> CH2["Channel 2"]
    C --> CH3["Channel 3"]
    CH1 --> R[("RabbitMQ broker")]
    CH2 --> R
    CH3 --> R
```

**Do not conflate the three concepts:** a connection is the transport link; a channel is a logical session; a thread is a code execution unit. `ThreadChannelConnectionFactory` adds one management rule: **a thread can retain its channel across operations**.

## 2. Why Does Spring AMQP Provide `ThreadChannelConnectionFactory`?

Spring Boot normally auto-configures `CachingConnectionFactory` when `spring-boot-starter-amqp` is present. In its common mode, that factory **caches channels for reuse** after code returns them to the factory; a subsequent call does not necessarily get the exact same channel on the same thread.

Sometimes an application has a sequence of publish operations running sequentially on **one thread** and needs to keep using **the exact same channel** for that sequence. For example, a worker sequentially processes events for the same business key and publishes them in order:

```text
Worker thread: order-42
  publish(order.created)
  publish(order.paid)
  publish(order.shipped)
```

`ThreadChannelConnectionFactory` uses **thread-bound** channels so operations on the same thread can re-acquire the same channel for as long as the thread retains it. This mechanism is useful when you need to control operation ordering on a channel and avoid threads accidentally sharing a channel.

However, this is a **specialized** tool. If an application simply performs ordinary publish/consume without thread affinity requirements, `CachingConnectionFactory` is the familiar and easier-to-manage starting point.

### Comparing the Two Channel Management Approaches

| Criterion | `CachingConnectionFactory` | `ThreadChannelConnectionFactory` |
|---|---|---|
| Core idea | Reuses channels from a factory-level cache | Keeps channels bound to a Java thread |
| Sequential operations on one thread | **May** get the same channel, but has no affinity guarantee like the thread-bound factory | Continues getting **the same channel** on that thread until released/unusable |
| After `RabbitTemplate` finishes a call | Channel returns to the appropriate management/cache mechanism | Channel can remain in the thread's `ThreadLocal` |
| Where channels are held | Factory-level pool/cache | State bound to each thread |
| Resource management | Tune cache, checkout, connections per mode and version | Actively end channel lifecycle on the thread with `closeThreadChannel()` |
| Usage with thread pools | Common, provided properly configured | **Must actively clean up the channel at task end** to avoid holding it long-term on reused workers |
| Best fit | Most Spring Boot apps with standard publishing and listeners | Publish flows needing the same channel for a sequence of operations on one thread |

Do not assume `ThreadChannelConnectionFactory` will **increase throughput** or **guarantee system-wide ordering** in every scenario. Choosing a factory should be driven by channel usage requirements, observability, and broker resources.

## 3. How `ThreadChannelConnectionFactory` Holds Channels

This factory manages **one shared connection** along with channels stored per thread. It maintains separate paths for **transactional channels** and **non-transactional channels**; the same thread can use both kinds depending on what operations request.

Imagine two worker threads performing publish operations:

```mermaid
flowchart LR
    A["Thread A"] --> TA["ThreadLocal channel A<br/>non-transactional"]
    B["Thread B"] --> TB["ThreadLocal channel B<br/>non-transactional"]
    TA --> C["Shared AMQP connection"]
    TB --> C
    C --> R[("RabbitMQ")]
```

In the operation sequence:

```text
Thread A:
    RabbitTemplate.publish(A1) ---> channel A
    RabbitTemplate.publish(A2) ---> channel A
    RabbitTemplate.publish(A3) ---> channel A
    closeThreadChannel()      ---> remove channel A from thread A's state

Thread B:
    RabbitTemplate.publish(B1) ---> channel B
    RabbitTemplate.publish(B2) ---> channel B
    closeThreadChannel()      ---> remove channel B from thread B's state
```

Publishes on **the same thread A** are sent over one channel as long as the channel remains valid and unclosed. **Thread B** does not use channel A just because both use the same `RabbitTemplate`. `RabbitTemplate` itself is normally safe to share across multiple threads because it delegates channel allocation to the factory.

### Per-Thread Lifecycle

A typical lifecycle with this factory:

1. Worker thread T calls `RabbitTemplate.convertAndSend(...)`.
2. `RabbitTemplate` requests a connection and channel via `ConnectionFactory`.
3. If thread T does not yet have a suitable channel, the factory opens a new channel and stores it in thread T's bound state.
4. Subsequent operations on T can retrieve that same channel.
5. When the task on T finishes, code calls **`closeThreadChannel()` on T itself** to release T's channel.
6. The next operation on T can request a new channel; the factory can still reuse the physical connection.

The crucial part is **step 5**. If the application forgets to call `closeThreadChannel()`, the channel can remain held by that thread, especially with long-lived threads in an executor pool. That is both a resource management issue and keeps channel state alive beyond a single business task.

> **Whichever thread holds the channel must clean it up.** Calling `closeThreadChannel()` from the main thread does not release channels bound to other worker threads.

## 4. Declaring `ThreadChannelConnectionFactory` in Spring Boot

### 4.1. Dependency

The project needs Spring AMQP via the Spring Boot starter. With Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Let Spring Boot's parent/BOM or corresponding dependency management pick compatible versions. The primary API used here is `org.springframework.amqp.rabbit.connection.ThreadChannelConnectionFactory`. If a project uses an older Spring AMQP version lacking this class, upgrade Spring Boot/Spring AMQP components together rather than forcing a single library version.

### 4.2. Intentional Factory Configuration

The following example creates the factory from a **RabbitMQ Java Client ConnectionFactory**, then creates a `RabbitTemplate` using it. Place the class in a Spring Boot-scanned package, such as `com.example.threadchannels`:

```java
package com.example.threadchannels;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ThreadChannelConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ThreadChannelConfiguration {

    public static final String QUEUE = "demo.thread.channel";

    @Bean
    ThreadChannelConnectionFactory threadChannelConnectionFactory() {
        com.rabbitmq.client.ConnectionFactory clientFactory =
                new com.rabbitmq.client.ConnectionFactory();
        clientFactory.setHost("localhost");
        clientFactory.setPort(5672);
        clientFactory.setUsername("guest");
        clientFactory.setPassword("guest");

        return new ThreadChannelConnectionFactory(clientFactory);
    }

    @Bean
    RabbitTemplate rabbitTemplate(
            ThreadChannelConnectionFactory connectionFactory) {
        return new RabbitTemplate(connectionFactory);
    }

    @Bean
    Queue demoThreadChannelQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }
}
```

Here there is **one explicitly declared Spring AMQP `ConnectionFactory`**. Spring Boot normally skips auto-configuring an extra `CachingConnectionFactory` when a matching bean already exists. The `RabbitTemplate` bean is also registered explicitly so the example shows clearly which factory is in use.

**Configuration note:** the example sets host, port, username, and password directly on the **RabbitMQ client factory**. When you instantiate the factory manually like this, **not all `spring.rabbitmq.*` properties in `application.yml` apply to it automatically**. In a real project, load configuration from an appropriate source and configure TLS, virtual host, heartbeat, timeouts, and credentials as required by your environment.

The `guest/guest` account is only for testing on a local RabbitMQ broker; default policies normally restrict this account to loopback connections.

### 4.3. Running a Broker for Practice

If you do not have RabbitMQ running locally and Docker is installed, you can run:

```bash
docker run -d --name rabbitmq-thread-channel-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

The application connects on port **5672**; RabbitMQ Management can be opened at `http://localhost:15672`. If this port is already used by another RabbitMQ instance, use the existing one or adjust the lab configuration accordingly.

## 5. Example: Publishing Multiple Messages on One Thread

The most important rule when using `ThreadChannelConnectionFactory` is **ending work on the current thread with `closeThreadChannel()`**. Let's create a batch publishing service:

```java
package com.example.threadchannels;

import java.util.List;
import org.springframework.amqp.rabbit.connection.ThreadChannelConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ThreadBoundPublisher {

    private final RabbitTemplate rabbitTemplate;
    private final ThreadChannelConnectionFactory connectionFactory;

    public ThreadBoundPublisher(
            RabbitTemplate rabbitTemplate,
            ThreadChannelConnectionFactory connectionFactory) {
        this.rabbitTemplate = rabbitTemplate;
        this.connectionFactory = connectionFactory;
    }

    public void publishBatchOnCurrentThread(List<String> messages) {
        try {
            for (String payload : messages) {
                rabbitTemplate.convertAndSend(
                        "",
                        ThreadChannelConfiguration.QUEUE,
                        payload
                );
            }
        } finally {
            // Runs on the exact thread that called RabbitTemplate.
            connectionFactory.closeThreadChannel();
        }
    }
}
```

Explanation:

- `RabbitTemplate` remains the standard message-sending API.
- Because the default exchange `""` is used, the routing key is the **queue name** `demo.thread.channel`. RabbitMQ automatically binds every queue to the default exchange when declared.
- Inside the loop on **one thread**, the factory can reuse the same channel for each `convertAndSend(...)` call.
- The `finally` block always attempts to clean up the thread's channel, even if one send throws an exception.
- If the app uses Spring Boot's `RabbitAdmin`, the `Queue` bean can be declared when the first connection forms; this requires a running broker and appropriate declare permissions.

Sample usage in an `ApplicationRunner`:

```java
package com.example.threadchannels;

import java.util.List;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class ThreadChannelApplication {

    public static void main(String[] args) {
        SpringApplication.run(ThreadChannelApplication.class, args);
    }

    @Bean
    ApplicationRunner sendSamples(ThreadBoundPublisher publisher) {
        return args -> publisher.publishBatchOnCurrentThread(
                List.of("event-1", "event-2", "event-3"));
    }
}
```

When running the application:

```bash
./gradlew bootRun
```

or with Maven:

```bash
./mvnw spring-boot:run
```

After publishing, open RabbitMQ Management and find the `demo.thread.channel` queue. If no consumer is attached yet, the queue should hold three messages for inspection. If another consumer is already reading the queue, messages may be consumed immediately.

**Verification limit:** seeing three messages in the queue proves the publish flow reached the queue, **not by itself** that they used the same channel. To verify affinity, inspect the channel via `RabbitTemplate.execute(...)` or appropriate measurement/logging tools.

## 6. Verifying Channel Reuse on the Same Thread

`RabbitTemplate.execute(ChannelCallback<T>)` lets you run a callback on the AMQP channel the template obtained from the factory. In this example, we print **thread name** and **channel number**:

```java
package com.example.threadchannels;

import org.springframework.amqp.rabbit.connection.ThreadChannelConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ChannelAffinityProbe {

    private final RabbitTemplate rabbitTemplate;
    private final ThreadChannelConnectionFactory connectionFactory;

    public ChannelAffinityProbe(
            RabbitTemplate rabbitTemplate,
            ThreadChannelConnectionFactory connectionFactory) {
        this.rabbitTemplate = rabbitTemplate;
        this.connectionFactory = connectionFactory;
    }

    public void inspectOnCurrentThread() {
        try {
            printChannel("first");
            printChannel("second");
        } finally {
            connectionFactory.closeThreadChannel();
        }
    }

    private void printChannel(String label) {
        rabbitTemplate.execute(channel -> {
            System.out.printf(
                    "%s: thread=%s channelNumber=%d%n",
                    label,
                    Thread.currentThread().getName(),
                    channel.getChannelNumber()
            );
            return null;
        });
    }
}
```

When `inspectOnCurrentThread()` executes two consecutive callbacks on the same thread without the channel closing unexpectedly, you will normally observe **the same channel number** in both prints. A channel number is only meaningful **within that connection**; if the connection/channel closes and is recreated, numbers can be reassigned. So do not rely on the number alone to conclude channel continuity across broker reconnects.

You can temporarily call `inspectOnCurrentThread()` from `ApplicationRunner` or a test command. Do not leave noisy debug logging running continuously in production.

### Note on Transactions

In Spring AMQP, a `RabbitTemplate` can use **non-transactional channels** or **transactional channels** depending on configuration. `ThreadChannelConnectionFactory` manages these two channel branches separately per thread; the same thread does not always hold **only one single channel in all situations**.

In particular, do not arbitrarily switch transaction modes mid-sequence and assume all commands belong to the same AMQP transaction. `channelTransacted` and Spring transactions decide which operations use a transactional channel; per-thread channel management **does not create transactions** and does not guarantee atomicity with a database.

## 7. Thread Pools: The Easiest Place to Leak Channels

Servers commonly reuse worker threads in an `ExecutorService`, `ThreadPoolTaskExecutor`, or request-handling container. For example:

```text
Executor pool
  Worker-1: task A -> task C -> task E -> ...
  Worker-2: task B -> task D -> task F -> ...
```

If task A uses `RabbitTemplate` but **fails to call `closeThreadChannel()`**, task A's channel can stay attached to Worker-1 when tasks C and E are dispatched to that same thread. Performance-wise this may avoid opening a new channel, but it also extends channel resources and state beyond the scope intended by business logic.

### Correct Pattern: Clean Up at the End of Each Worker Task

Because `ThreadBoundPublisher.publishBatchOnCurrentThread(...)` already has a `finally` block, we can call it inside each worker:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class BatchDispatchExample {

    private final ThreadBoundPublisher publisher;

    public BatchDispatchExample(ThreadBoundPublisher publisher) {
        this.publisher = publisher;
    }

    public void publishConcurrently() throws Exception {
        ExecutorService workers = Executors.newFixedThreadPool(2);
        try {
            Future<?> first = workers.submit(() ->
                    publisher.publishBatchOnCurrentThread(
                            List.of("order-A1", "order-A2")));

            Future<?> second = workers.submit(() ->
                    publisher.publishBatchOnCurrentThread(
                            List.of("order-B1", "order-B2")));

            first.get();
            second.get();
        } finally {
            workers.shutdown();
        }
    }
}
```

Each lambda executes on **its own worker thread**, and that worker calls `closeThreadChannel()`. Both batches can run concurrently. **Within each batch**, publishes are invoked sequentially; **between the two batches**, arrival order at the broker is not guaranteed.

**A common mistake** is:

```java
// Not enough: this runs on the thread calling submit, which may
// differ from the thread actually executing the publishes.
workers.submit(() -> rabbitTemplate.convertAndSend("", "queue", "A"));
connectionFactory.closeThreadChannel();
```

Calling `closeThreadChannel()` on the thread calling `submit` **does not clear the channel bound to the worker thread** inside the executor. If using a long-running task, identify the end of the **unit of work on the worker** after which the channel should be released.

### What When a Thread Terminates on Its Own?

When a thread terminates completely, its `ThreadLocal` state can be reclaimed with the thread. However, **do not rely on thread termination** to manage channels on the broker, especially when worker pools stay alive long-term. Actively calling `closeThreadChannel()` reduces the risk of keeping channels open, ensures clear resource lifecycles, and prevents one task from accidentally inheriting a previous task's channel on the same worker.

## 8. When Does Sharing One Channel Preserve Ordering?

Suppose a publisher emits three consecutive events on **the same thread and same channel**:

```text
Thread order-42
    basic.publish(order.created)
    basic.publish(order.paid)
    basic.publish(order.shipped)
```

On **a single channel**, publish commands are written in the order the application invokes them. This can help preserve **publish order** for an event sequence when all operations execute sequentially and the channel stays healthy.

However, **publish order does not equal business processing order**. Distinguish carefully:

| Stage | What Can You Expect? | What Is Not Automatically Guaranteed? |
|---|---|---|
| Publisher invokes multiple commands on one channel | Order of publish commands on the channel is preserved | Does not guarantee the publisher won't emit duplicates after retry/reconnect |
| Broker routes to a queue | Queue receives the message stream per broker rules and queue type | Does not guarantee strict simple FIFO under all real conditions when priorities, requeues, or multiple publishers exist |
| Multiple consumers read one queue | Messages are dispatched to consumers per broker policy | Does not guarantee consumers **finish processing** in message order |
| Consumer retry/requeue | Messages may be redelivered | Does not guarantee unchanged end-to-end processing order |
| Multiple publisher threads | Each thread has its own channel | No automatic global ordering across threads |

**Example:** Worker A uses channel A to publish `order.created`, while Worker B uses channel B to publish `order.cancelled`. Even though calls inside each worker are sequential, the system has no automatic mechanism ensuring A's message definitely arrives before B's.

When ordering by **order ID** or a business key is required, you typically must:

1. Choose a **key-based partitioning strategy** so events with the same key are published sequentially along one path.
2. Control publisher and consumer concurrency.
3. Design idempotent handling, versioning, or sequence numbers to detect stale/duplicate events.
4. Account for requeues, retries, and dead-letter routing.

`ThreadChannelConnectionFactory` can support **one piece** of that strategy, but **it does not partition work**, guarantee exactly-once delivery, or serialize multiple consumers.

## 9. Coordinating with `RabbitTemplate`, Listeners, and Delivery Mechanisms

### 9.1. `RabbitTemplate` and Operation Boundaries

`RabbitTemplate` is an abstraction that keeps you from manipulating `Channel` directly. With the thread-bound factory, template calls on the same thread can reuse the channel. Even so:

- Do not hold a reference to a `Channel` and pass it to another thread to use.
- Do not assume calling the template from some thread starts a new transaction.
- Clean up the channel in `finally` when work on the thread finishes.
- If an exception leaves the channel/connection closed, let the connection management layer handle recovery appropriately; do not reuse a broken channel.

### 9.2. Should the Same Factory Be Used for `@RabbitListener`?

Listener containers normally manage their own **connection, channel, and consumer lifecycle**. For a Spring Boot application doing regular message processing, the default `CachingConnectionFactory` mechanism is usually a better fit.

Using `ThreadChannelConnectionFactory` does not mean listeners automatically "bind messages to the publisher's thread". Publishers and consumers are independent sides with separate threads and channels. When using multiple connection factories for publish/consume flows, explicitly route `RabbitTemplate` beans and listener containers to the appropriate factory.

Only use the thread-bound factory for listeners after verifying compatibility and resource lifecycles with **your specific listener container type**. Do not configure it across all listeners hoping to magically get sequential processing.

### 9.3. Publisher Confirms and Returns

Channel lifecycles also interact with publish confirmation mechanisms:

- **Publisher confirms** notify the publisher that the broker confirmed handling the publish per the confirm protocol.
- **Publisher returns** help detect unroutable messages when configured appropriately, e.g., `mandatory`.
- **Consumer acknowledgements** confirm message delivery/acceptance on the consumer side.

These three concepts are not the same. Keeping the same channel **does not turn** a `convertAndSend(...)` call into proof that the message entered a queue and was processed by a consumer.

When configuring confirms or returns, verify the callbacks and features supported by the **Spring AMQP version and `ConnectionFactory` type** in use. Specifically, **AMQP transactions and publisher confirms cannot be enabled simultaneously on the same channel**. When reliable message emission is needed, design confirmations and error handling independently of choosing a factory with thread affinity.

### 9.4. Transactional and Non-Transactional Channels

An AMQP channel used in transactional mode differs from a channel used for regular publishes. The thread-bound factory stores these two kinds separately per thread. Therefore:

- `closeThreadChannel()` must follow the thread's unit-of-work lifecycle properly.
- Do not use the same `Channel` for operations concurrently requiring incompatible modes.
- `channelTransacted` and transaction manager setup must be designed at the business layer; `ThreadLocal` **does not** provide database transactions.

If you both update a database and publish a message, keeping a channel on the same thread **does not solve** cross-system atomicity. Options such as the transactional outbox or dedicated transaction designs still need to be evaluated.

## 10. Observing Channel Lifecycle on RabbitMQ

After running the example with RabbitMQ Management, you can inspect:

1. **Connections:** a connection from the Java app to the broker exists.
2. **Channels:** open channel count and their states.
3. **Queues and Streams:** the `demo.thread.channel` queue and `Ready` / `Unacked` message counts.
4. **Publish/deliver/ack metrics:** depending on management UI version, observe throughput and delivery status.

Suggested experiment:

| Step | Action | Expected Observation |
|---|---|---|
| 1 | Run two consecutive `RabbitTemplate.execute(...)` calls on the same thread without cleanup | Both calls typically use the thread's same channel |
| 2 | Call `closeThreadChannel()` on that thread | The thread's channel is released |
| 3 | Call `execute(...)` again on that thread | Factory may create a new channel; **channel numbers can be reused**, do not treat numbers as permanent IDs |
| 4 | Run two worker threads publishing together, each cleaning up in `finally` | Each worker manages its own channel |
| 5 | Intentionally omit cleanup in a test thread pool | Channels can remain on workers after tasks finish; observe channel count and lifecycle as workers are reused |

Do not intentionally leak channels in production to "measure performance". Test in an isolated RabbitMQ environment and clean up created resources afterward.

### Observations That Can Be Misleading

- **No new channel appears after every publish:** Likely because the channel is retained bound to the thread; this is the intended factory behavior.
- **Not seeing many connections when there are many threads:** Normal; channels can share a single connection.
- **Seeing the same channel number after close/reopen:** The broker can reuse channel numbers; this **does not** prove the exact same channel object lived forever.
- **Messages sit in the queue unprocessed:** Open channel count does not reflect business processing. Check listeners, acks, retries, DLX, and queue metrics.
- **Some channels stay open after tasks finish:** Verify whether workers called `closeThreadChannel()` on the worker thread itself.

## 11. Common Errors and How to Fix Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Channel count grows as a thread pool runs many tasks | Forgot to call `closeThreadChannel()`; workers hold channels long-term | Place cleanup in `finally` inside the **worker task**; monitor channel count |
| Called `closeThreadChannel()` yet worker channels still linger | Cleanup ran on a different thread than the one that used the channel | Move cleanup to the end of the lambda/method actually running on the worker |
| Two publishes used two channels despite expecting the same thread | Tasks ran on two different threads; channel closed; different factory/transaction config | Log thread name, connection/channel, and template call path |
| Channel errors when used concurrently by multiple threads | A `Channel` was shared directly between threads instead of going through the factory | Do not pass a mutable channel across multiple workers |
| `Connection refused` error | RabbitMQ broker not running or wrong host/port | Check port 5672, connection details, and container networking |
| No queue appears after publishing | Queue not declared, `RabbitAdmin` not running, or wrong routing key | Check `Queue` bean, admin, default exchange, and actual queues on broker |
| Publisher reports success yet consumer hasn't received | Message didn't enter queue, consumer stopped, retrying, or processing error | Check routing, publisher confirms/returns, queue metrics, and consumer acks |
| Events processed out of order | Multiple producer threads/consumers; redelivery or requeue | Design key-based ordering and control concurrency, not just swapping connection factories |
| Transaction or confirm errors | Combining incompatible AMQP modes on a channel | Check `channelTransacted`, confirm settings, and factory capabilities |

### Pre-Production Review Checklist

- [ ] Clear requirement for channel **thread affinity**; `CachingConnectionFactory` has been evaluated.
- [ ] Factory configured properly for host, virtual host, credentials, TLS, and timeouts.
- [ ] Tasks using thread-bound channels call `closeThreadChannel()` in `finally`.
- [ ] When using thread pools, cleanup executes on the **worker thread**, not the submitting thread.
- [ ] No direct sharing of a `Channel` across multiple threads.
- [ ] Metrics/observability exist for open connections/channels and channel creation errors.
- [ ] Publisher confirms/returns, consumer acks, retries, dead-lettering, and transactions match reliability requirements.
- [ ] Ordering and duplicate-handling strategies are designed independently of the connection factory.

## 12. Self-Check Exercises

### Exercise 1. Same Thread, Two Publishes

A worker calls:

```java
rabbitTemplate.convertAndSend("", "orders.queue", "A");
rabbitTemplate.convertAndSend("", "orders.queue", "B");
```

Assume the template uses `ThreadChannelConnectionFactory`, no channel close occurs between the two calls, and no connection errors happen. Can both publishes use the same channel?

**Answer:** Yes. The factory keeps the channel bound to the current thread, so two consecutive publishes usually use the same eligible channel. That only supports publish command ordering on the channel; it does not guarantee consumers finish processing A before B when multiple consumers exist.

### Exercise 2. Cleanup on the Wrong Thread

Code:

```java
executor.submit(() -> rabbitTemplate.convertAndSend("", "orders.queue", "A"));
connectionFactory.closeThreadChannel();
```

Why might the worker's channel fail to be released?

**Answer:** `submit(...)` only schedules work on the executor; the publish executes on a **worker thread**. The outer `closeThreadChannel()` runs on the **submitting thread**, cleaning a different thread's state. Cleanup must be placed in `finally` inside the submitted task.

### Exercise 3. Transactional and Non-Transactional

A thread sends a normal message, then another operation requests a transactional channel. Are both guaranteed to use one single channel?

**Answer:** No. The factory manages transactional and non-transactional channels separately on a thread. Same thread does not mean all operation modes share one channel.

### Exercise 4. Ordering Between Two Workers

Worker A emits `order.created` and Worker B emits `order.paid`, both using `ThreadChannelConnectionFactory`. Is the broker guaranteed to receive `order.created` before `order.paid`?

**Answer:** No. The two workers use separate channels and can publish in parallel. Guaranteeing ordering by a business key requires serializing, partitioning, or synchronizing related publish tasks.

### Exercise 5. Diagnosing Missing Messages

An application enables the thread-bound factory, `RabbitTemplate.convertAndSend(...)` throws no exception, yet `@RabbitListener` does not process the message. Should we conclude `closeThreadChannel()` deleted the message?

**Answer:** No. Closing a channel after sending does not issue a command to delete messages already in a queue. Check the exchange/queue/binding routing path, publisher confirms/returns, queue state, consumer acknowledgements, retries, and dead-lettering. Success of the publish call does not mean business processing succeeded.

## Remember

- A **connection** is the AMQP link to the broker; a **channel** is a logical session; a **thread** is a Java execution thread.
- `ThreadChannelConnectionFactory` binds channels per thread, managing transactional and non-transactional channels separately. Sequential `RabbitTemplate` calls on the same thread can reuse the same channel.
- **`closeThreadChannel()` is a critical application responsibility** when a unit of work on a thread ends. In thread pools, clean up on the worker thread itself, typically in `finally`.
- Holding the same channel can support publish command ordering **on one thread**, but does not automatically guarantee multi-consumer processing order, exactly-once delivery, database transactions, or duplicate prevention.
- For most Spring Boot applications using `RabbitTemplate` and `@RabbitListener`, `CachingConnectionFactory` is the standard choice. Use the thread-bound factory when there is a clear affinity requirement and matching resource cleanup discipline.
- To build reliable asynchronous processing, combine connection/channel management with **routing, publisher confirms/returns, consumer acknowledgements, retries, dead-lettering, transactions, and monitoring**.
