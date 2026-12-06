# Concurrency, Prefetch, and Business Flow Limits

> **Chapter:** Messaging with Spring AMQP  
> **Scope:** Tuning parallel consumer counts in Spring Boot/Spring AMQP, throttling unacknowledged messages via RabbitMQ prefetch (QoS), aligning with business resource limits, error handling, and performance monitoring.

## 1. Problem: Why Doesn't Adding Consumers Always Increase Throughput?

An application processes `orders.created` events from RabbitMQ. Each message queries a database, checks inventory, and calls a shipping service API. With one consumer, the queue builds a backlog of 20,000 messages. The team raises consumers from 2 to 20 to go faster. The result: database connections run out, the shipping API returns `429 Too Many Requests`, processing latency rises, and RabbitMQ repeatedly redelivers failing messages.

The issue lies across **three distinct quantities**:

1. **Concurrency**: how many consumers can process in parallel.
2. **Prefetch**: how many unacknowledged messages the broker allows one consumer to hold simultaneously.
3. **Business capacity limits**: how many DB operations, HTTP requests, transactions, or CPU tasks downstream systems can actually sustain.

Changing one metric without accounting for the other two easily creates a new bottleneck.

### Learning Objectives

After this lesson, learners can:

- Explain how concurrency and prefetch work and how they affect `unacked` message counts.
- Configure `SimpleRabbitListenerContainerFactory` or `DirectRabbitListenerContainerFactory`, as well as `spring.rabbitmq.listener.*` properties in Spring Boot.
- Choose concurrency and prefetch based on processing duration, arrival rate, and database/API capacity limits.
- Distinguish Spring acknowledgement modes from AMQP auto-ack and know when manual acknowledgement is needed.
- Design backpressure, retries, and observability so throughput scales safely under control.

## 2. Processing Flow from RabbitMQ to Business Logic

```mermaid
flowchart LR
    P[Producer] --> E{Exchange}
    E --> Q[(orders.created.q)]
    Q --> C1[Consumer 1]
    Q --> C2[Consumer 2]
    Q --> C3[Consumer N]
    C1 --> B[Business Service]
    C2 --> B
    C3 --> B
    B --> D[(Database pool)]
    B --> H[External HTTP API]
    C1 -.->|ACK / NACK| Q
    C2 -.->|ACK / NACK| Q
    C3 -.->|ACK / NACK| Q
```

A single RabbitMQ queue can have multiple registered consumers. The broker distributes deliveries among them; **one message in a queue is not processed by every consumer by default**. This is the competing consumers pattern. If multiple distinct services each need every event, create separate queues per service bound to the same exchange.

When using `@RabbitListener` with a synchronous listener container, each consumer normally runs **one listener invocation at a time**. Adding consumers increases parallel message execution, yet creates zero extra capacity in the database or downstream API.

Commonly confused metrics:

| Quantity | Unit | Meaning |
| --- | --- | --- |
| `concurrency` | consumers | Active consumers in a listener container |
| `prefetch` | messages/consumer | Limit of unacked deliveries the broker may grant a consumer |
| `ready` | messages | Messages waiting in the queue, not yet delivered |
| `unacked` | messages | Messages delivered but awaiting final ACK from a consumer |
| `throughput` | messages/second | Rate of successful processing/ACKs, not just receive rate |
| `processing latency` | time/message | Business execution duration per delivery |
| `backlog age` | time | Age of messages waiting to be processed |

**Example:** 5 consumers with prefetch 8 can have up to roughly **40 messages awaiting ACK** for that queue in one instance, assuming per-consumer QoS and no other constraints. This **does not mean 40 business tasks execute concurrently**: for synchronous listeners, only about 5 invocations are actively running while the rest sit buffered in the consumer delivery pipeline.

## 3. Concurrency: Tuning Parallel Consumers

In Spring AMQP, `@RabbitListener` is backed by a listener container. The two common container types are:

- **`SimpleMessageListenerContainer` (SMLC):** dynamically scales consumers up and down between `concurrentConsumers` and `maxConcurrentConsumers` based on consumer activity and tuning intervals.
- **`DirectMessageListenerContainer` (DMLC):** sets consumer counts per queue via `consumersPerQueue`, without SMLC's min-max dynamic scaling range.

Container selection directly changes how concurrency settings behave.

### 3.1. Configuring Simple Container via `application.yml`

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 8
        prefetch: 10
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Meaning:

- `concurrency: 2`: starts with a baseline of 2 consumers for applicable listeners.
- `max-concurrency: 8`: SMLC can scale up to 8 consumers when scale-up triggers are met.
- `prefetch: 10`: each consumer may hold up to 10 unacked deliveries under default per-consumer QoS.
- `acknowledge-mode: auto`: Spring AMQP ACKs after the listener **completes successfully**; this is not AMQP auto-ack on dispatch.
- `default-requeue-rejected: false`: if the listener throws an exception unhandled by retry/special error handlers, the container rejects without requeue; if the queue has a matching DLX, the message can move to the DLQ.

These numbers are starting points for load testing, **not universal optimal defaults**.

Simple listener:

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    private final OrderWorkflow workflow;

    public OrderCreatedListener(OrderWorkflow workflow) {
        this.workflow = workflow;
    }

    @RabbitListener(queues = "app.orders.created.q")
    public void onMessage(String body) {
        // Synchronous invocation; returns control only after completing cleanly.
        workflow.process(body);
    }
}
```

`OrderWorkflow` is your application-implemented business service; the queue and binding must already exist or be declared by the app/infrastructure prior to consumption.

### 3.2. Overriding Concurrency per Listener

You can specify a concurrency range directly on the annotation when using SMLC:

```java
@RabbitListener(
        queues = "app.orders.created.q",
        concurrency = "3-6")
public void onMessage(String body) {
    workflow.process(body);
}
```

This listener then uses 3 to 6 consumers instead of the global `application.yml` setting. Useful when queues have differing profiles—for instance, email sending allowing higher parallelism than money-transfer workflows.

**Do not miscount totals:** if an app has two listener containers each running 6 consumers, total consumers per instance can reach 12. Across 3 identical pods/instances, total consumers can reach 36. `max-concurrency` is a **per-container** limit, not a cluster-wide deployment quota.

### 3.3. Declaring a Dedicated `SimpleRabbitListenerContainerFactory`

For critical queues needing non-default settings, define a dedicated factory:

```java
package com.example.orders.config;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersListenerConfig {

    @Bean
    public SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(3);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Usage:

```java
@RabbitListener(
        queues = "app.orders.created.q",
        containerFactory = "ordersListenerFactory")
public void onMessage(String body) {
    workflow.process(body);
}
```

A manually instantiated factory like this **does not automatically inherit all `spring.rabbitmq.listener.simple.*` properties**. To inherit Boot settings and override only specific values, use the `SimpleRabbitListenerContainerFactoryConfigurer` matching your Spring Boot version, or declare every needed setting explicitly on the factory. Avoid editing multiple places blindly without understanding precedence.

### 3.4. Configuring Direct Container

When choosing `DirectMessageListenerContainer`:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 3
        prefetch: 10
        acknowledge-mode: auto
```

Here `consumers-per-queue: 3` defines the number of consumers **per queue** handled by the container. If a listener subscribes to multiple queues, total consumers scale accordingly. Unlike SMLC, DMLC does not scale across a `concurrency: min-max` range.

You can define a factory directly when needed:

```java
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean
public DirectRabbitListenerContainerFactory directListenerFactory(
        ConnectionFactory connectionFactory) {

    DirectRabbitListenerContainerFactory factory =
            new DirectRabbitListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setConsumersPerQueue(3);
    factory.setPrefetchCount(10);
    return factory;
}
```

Place the bean inside a `@Configuration` class and reference `directListenerFactory` in `@RabbitListener(containerFactory = "...")`. Exact configuration options and scheduling algorithms vary across Spring AMQP versions; always verify which container type your app actually instantiates before interpreting a concurrency setting.

## 4. Prefetch: RabbitMQ QoS and Unacked Message Limits

In AMQP 0-9-1, consumers settle each delivery after processing. Until ACKed, the broker marks deliveries as **unacknowledged**. The `basic.qos` / prefetch mechanism caps how many unacknowledged deliveries can be issued to a consumer.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer (prefetch = 3)
    B->>C: delivery #1
    B->>C: delivery #2
    B->>C: delivery #3
    Note over C: All 3 unacked credits used
    Note over B: Pause further deliveries to this consumer
    C-->>B: ACK #1
    B->>C: delivery #4
    Note over C: Resume as credit frees up
```

In RabbitMQ, when QoS does not set the `global` flag, prefetch count applies **per consumer**. This differs from the channel-wide interpretation in general AMQP specs. When running multiple consumers on one channel or enabling global QoS, verify actual behavior and overhead for your broker/client version.

Examples:

| Active Concurrency | Prefetch/Consumer | Approx. Unacked Limit | Concurrent Sync Business Invocations |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | At most 1 |
| 2 | 10 | 20 | At most 2 |
| 4 | 20 | 80 | At most 4 |
| 8 | 50 | 400 | At most 8 |

These figures assume **one listener/container, one queue**, with no other broker caps blocking delivery. Across multiple instances, total bounds multiply by instance count. Real totals also depend on ack timing, batching, listener types, and topology.

### Prefetch Is Not Concurrency

- Raising **concurrency** allows more business tasks to execute in parallel.
- Raising **prefetch** lets the broker pre-deliver more messages to the consumer, hiding network round-trips when processing is very fast.
- For **synchronous, slow-running** listeners, raising prefetch high does not make a single consumer run more concurrent method invocations.
- Overly high prefetch keeps many messages `unacked`, consumes memory, and skews load balancing across consumers—especially when message durations vary widely.
- Overly low prefetch can throttle throughput when messages process in microseconds while network RTT for ACKs is significant.

Spring AMQP's default prefetch value has changed across releases. **Do not rely on an implicit default when tuning**: declare an explicit value and measure `unacked` counts, processing latency, and ACK rates on the running system.

### What Does `Prefetch = 0` Mean?

At RabbitMQ's `basic.qos` level, a prefetch count of 0 means **no prefetch limit** via this mechanism. Never set 0 thinking it tells the broker to deliver 0 messages. For heavy workloads, start with a small positive number to throttle load.

### Small Prefetch for Heavy Messages

For image processing, report generation, or multi-second API calls, `prefetch=1` or `prefetch=2-5` is easier to control and distributes work more fairly across consumers. For tiny, rapid messages, `prefetch=10-50` may perform better; tune experimentally using actual latencies and capacity.

`prefetch=1` is not universally optimal. If a consumer takes a couple of milliseconds to process while network RTT is larger, pre-buffering a handful of messages can raise throughput significantly.

## 5. Acknowledgement Mode Determines What Prefetch Means

### Spring `AUTO`

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
```

Spring AMQP's `AcknowledgeMode.AUTO` makes the container send an ACK when the listener method **completes cleanly**, and apply rejection handling on failure. It is **not** broker `autoAck=true`.

This fits synchronous listeners that complete business work before returning. If the process crashes mid-execution, unacked deliveries are eligible for broker redelivery once the connection closes.

### Spring `MANUAL`

When explicit ACK/NACK/REJECT control is required, configure:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 5
        acknowledge-mode: manual
```

And settle via the delivery's channel:

```java
package com.example.orders.messaging;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckOrderListener {

    private final OrderWorkflow workflow;

    public ManualAckOrderListener(OrderWorkflow workflow) {
        this.workflow = workflow;
    }

    @RabbitListener(queues = "app.orders.created.q")
    public void onMessage(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            String body = new String(message.getBody(), StandardCharsets.UTF_8);
            workflow.process(body);
            // ACK only after business requirements have completed.
            channel.basicAck(tag, false);
        } catch (Exception processingError) {
            // Example: route failure to configured DLX rather than immediate requeue.
            // Do not rethrow processingError after already sending NACK for this delivery.
            channel.basicNack(tag, false, false);
        }
    }
}
```

`OrderWorkflow` represents custom business logic; this snippet highlights the ACK boundary and should include logging, error classification, transactions, and retry policies in real apps. If `basicAck` or `basicNack` fails due to a channel error, do not assume the broker received it; the message may redeliver. `deliveryTag` is valid only on the **channel that received the delivery**—do not treat it as an event ID or reuse it across channels.

### Spring `NONE`

`AcknowledgeMode.NONE` enables broker-level auto-ack, meaning the broker considers the delivery settled as soon as it is sent and **does not wait for consumer success**. You cannot rely on redelivery if the app crashes mid-processing. Prefetch caps on unacked messages also lose their normal meaning compared to explicit ack modes.

| Spring Mode | When Broker Considers Settled | Redelivery on Mid-Flight Crash? | Best Suited For |
| --- | --- | --- | --- |
| `AUTO` | Container ACKs after clean return | Yes, for unacked messages | Standard synchronous business listeners |
| `MANUAL` | Code explicitly calls `basicAck/basicNack` | Yes, if not yet settled | Custom ACK coordination |
| `NONE` | Upon dispatch via broker auto-ack | No guarantee for that delivery | Non-critical messages where loss is acceptable |

**Crucial note on async execution:** if a listener hands work off to an `Executor` and returns immediately under `AUTO`, the container can ACK **before the actual work completes**. For async processing, use async listener return types supported by your Spring AMQP version and settle upon completion, or implement manual acknowledgement carefully. Never ACK a delivery tag on a closed or different channel.

## 6. Formula for Choosing Initial Concurrency from Load

Start with an approximation from Little's Law assuming steady-state flow:

```text
Required concurrent workers ≈ Target throughput (messages/s)
                            × Mean processing time (s/message)
```

Example:

- Producers emit on average **60 messages/second**.
- Each message takes on average **200 ms = 0.2 seconds** in the business service.
- Approximately `60 × 0.2 = 12` concurrent workers are needed to keep pace in steady state.

This is a baseline estimate, **excluding** p95/p99 latency spikes, traffic bursts, retries, database pool contention, network latency, and outages. If the shipping API allows only 10 concurrent requests, raising consumers to 20 still will not sustain 60 messages/second.

Sanity checks for that scenario:

| Constraint | Example Value | Implication |
| --- | ---: | --- |
| Arrival rate | 60 msg/s | Inbound demand |
| Mean processing time | 0.2 s | Concurrency demand ≈ 12 |
| Database pool | 16 connections | Must reserve connections for web requests and other tasks |
| Downstream API | Max 10 concurrent requests | Bottleneck when all messages call this API |
| Retry/backoff | Enabled | Effective load can exceed initial event arrival rate |
| Instance count | 3 | Per-instance concurrency must be totaled across the cluster |

**You cannot pick concurrency from prefetch alone.** Size to the actual bottleneck and measure. For CPU-bound messages, parallelism is capped by CPU cores and GC/context-switching overhead. For I/O-bound messages, more consumers may help, yet the database or external API usually forms the hard ceiling.

### Another Useful Formula for Backlog Growth

When average arrival rate `λ_in` exceeds successful completion rate `λ_out`, backlog grows at roughly:

```text
Backlog growth / second ≈ λ_in - λ_out
```

For example, at 60 msg/s inbound and 45 msg/s ACKed, the queue grows by ~15 msg/s, or ~900 msg/minute in steady state. Once inbound traffic drops, consumers must drain the backlog; looking solely at instantaneous queue depth misses how long messages have already waited.

## 7. Capping Business Flows by Real Resource Limits

### 7.1. Never Size Each Listener in Isolation

Suppose a single pod runs two listeners:

- Listener `orders.created`: 8 consumers.
- Listener `payments.completed`: 8 consumers.

Both hit the same database, bringing simultaneous executions up to 16 per pod. Across 3 pods, up to 48 tasks can compete for resources. Having `prefetch=5` on each listener caps **unacked deliveries**, not database connections or HTTP requests across the application.

### 7.2. Using a Semaphore for Shared Resources

Inside one JVM, you can share a limiter across listeners. For instance, allowing at most 8 concurrent operations against a scarce resource **per instance**:

```java
package com.example.orders.messaging;

import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Component;

@Component
public class BusinessCapacityGuard {

    private final Semaphore permits = new Semaphore(8, true);

    public void run(CheckedAction action) throws Exception {
        permits.acquire();
        try {
            action.execute();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface CheckedAction {
        void execute() throws Exception;
    }
}
```

Usage across synchronous listeners:

```java
@RabbitListener(queues = "app.orders.created.q", concurrency = "6")
public void onOrder(String body) throws Exception {
    capacityGuard.run(() -> orderWorkflow.process(body));
}

@RabbitListener(queues = "app.payments.completed.q", concurrency = "6")
public void onPayment(String body) throws Exception {
    capacityGuard.run(() -> paymentWorkflow.process(body));
}
```

This assumes both methods reside in a bean injecting `BusinessCapacityGuard`, `orderWorkflow`, and `paymentWorkflow`. If 12 consumers try to enter concurrently, at most 8 proceed while the others wait for a permit. Waiting still ties up consumer threads and unacked deliveries; monitor wait durations to avoid building hidden client-side queues.

**A semaphore bounds *concurrency*, not *requests per second*.** For an API capped at 100 requests/second, you need a proper rate limiter/token bucket rather than just a semaphore. An in-JVM semaphore also does not enforce a deployment-wide cap: 3 pods × 8 permits = 24 concurrent calls. For cluster-wide quotas, budget per instance, cap pod replicas, or use a properly designed distributed rate limiter.

### 7.3. Be Careful Offloading to a Custom Executor

An anti-pattern:

```java
// Do NOT use this pattern with Spring AUTO ACK if completion guarantees are needed.
@RabbitListener(queues = "app.orders.created.q")
public void unsafe(String body) {
    executor.execute(() -> workflow.process(body));
    // Method returns; container can ACK while work still runs on another thread.
}
```

Using a custom executor with an **unbounded** internal task queue also tricks RabbitMQ into thinking the consumer is ultra-fast while tasks pile up in application RAM. If async processing is required, choose a bounded-concurrency model that ties ACK to final completion and supports crash recovery; never pass `Channel` unsafely across threads.

## 8. Prefetch, Fairness, and Ordering

### High Prefetch Can Cause Imbalance

Suppose two consumers share one queue:

- Consumer A receives 100 messages upfront (`prefetch=100`) and processes slowly.
- Consumer B sits idle, yet the broker cannot unilaterally claw back the 100 deliveries already dispatched to A.
- The queue may show low `ready` alongside high `unacked`, leaving A's buffered messages waiting a long time.

Lowering prefetch for slow tasks reduces how many deliveries a slow consumer hoards, letting the broker distribute work more fairly. For tiny messages, a higher prefetch reduces round-trip overhead.

### Multiple Consumers Weaken Side-Effect Ordering

RabbitMQ preserves queue FIFO order under certain conditions, yet when **multiple consumers process concurrently**, their completion times can invert order.

Example:

```text
Queue: order.updated(v1), order.updated(v2)

Consumer A receives v1 → API call takes 3 seconds
Consumer B receives v2 → API call takes 100 ms

Side-effect outcome: v2 may be applied before v1.
```

If updates must stay ordered per `orderId`, design explicitly for it:

- Partition into queues/shards by business key and process each partition sequentially.
- Or enforce version checks and transactional guards to reject stale updates.
- Or reduce concurrency to a single consumer for flows requiring strict serialization, considering `prefetch=1`.

Even one consumer with `prefetch=1` **does not guarantee exactly-once or absolute ordering across every failure**, especially with retries, dead-lettering, priority queues, or multiple publishers. Enforce ordering at the business layer and handle redeliveries properly.

## 9. Retries, NACKs, DLQs, and Overload Loops

A failing message can be redelivered by the broker. In Spring AMQP, when a listener throws an exception, ACK/reject/requeue behavior depends on the acknowledgement mode, error handler/retry advice configuration, and exception type.

If a message always fails and gets `requeue=true` repeatedly, it can cycle through the consumer at high speed:

```mermaid
flowchart LR
    Q[(Queue)] --> C[Consumer]
    C -->|business exception| N{NACK requeue=true}
    N -->|immediate redelivery| Q
```

Consequences include CPU spikes, log flooding, surging `redeliveries`, starvation of valid messages, and zero forward progress. Small prefetch does not break this loop.

A controlled strategy:

1. **Classify errors**: malformed data or permission errors generally need investigation; transient downstream network failures can be retried.
2. **Bounded retries** with backoff and jitter via consumer retry interceptors, DLX + TTL/delayed mechanisms, or persistent retry schedules.
3. **Quarantine/DLQ** messages exhausting retry budgets or permanently unprocessable, paired with alerts and replay tooling.
4. **Never scale concurrency endlessly** when failures stem from an overloaded downstream system.
5. **Idempotent consumers** so redeliveries after a successful commit but lost ACK remain safe.

Example disabling default requeue for unhandled listener exceptions:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
```

With this setting, rejected messages (no requeue) route to a DLX **if the queue has a matching DLX configured**; otherwise they may be dropped. Always define your failure path before enabling this in production.

### Why Doesn't `prefetch` Replace a Retry Policy?

Prefetch caps **concurrent unacked deliveries**; it does not limit how many times the same message can be requeued over time. A poison message can still loop thousands of times even with `prefetch=1`. Dedicated retry policies, DLQs, and monitoring are required.

## 10. End-to-End Backpressure Along the Pipeline

In asynchronous messaging, backpressure prevents upstream stages from feeding work faster than downstream stages can sustainably process it.

```mermaid
flowchart TD
    P[Publish rate] --> B[(RabbitMQ backlog)]
    B --> C[Consumer credits = concurrency x prefetch]
    C --> W[Business workflow]
    W --> D[(Database)]
    W --> X[External API]
    D --> M[ACK / NACK]
    X --> M
    M --> B
    L[Concurrency limit / Semaphore / Rate limiter] -.-> W
    O[Metrics & Alerts] -.-> B
    O -.-> W
```

Controls at each layer:

| Layer | Mechanism | Role |
| --- | --- | --- |
| Broker → consumer | Prefetch/QoS | Caps unacked deliveries |
| Spring listener | Concurrency / container type | Caps parallel invocations |
| Inside JVM | Bounded worker pools, semaphores | Caps CPU/connection usage |
| API or DB | Rate limiters, connection pools, timeouts, circuit breakers | Protects downstream dependencies |
| Queue | TTL, max-length/overflow, DLX, or retention policies | Controls backlog per business decision |
| Publisher | Publisher confirms, publish rate limits, outbox | Regulates publish rate and handles broker slowdowns |

Do not assume RabbitMQ holds an **infinitely safe buffer**: deep backlogs consume disk, increase latency, and can trigger resource alarms and flow control. If business rules forbid losing messages, explicitly understand which overflow/TTL policies drop messages and how stale events should be handled.

## 11. Calculating Total Concurrency When Scaling Instances

Suppose a listener on each pod has:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 3
        max-concurrency: 6
        prefetch: 10
```

And the deployment scales from 1 to 4 pods, each running one listener container on one queue.

| Running Pods | Baseline Consumers (3/pod) | Max Consumers (6/pod) | Approx. Unacked Cap at Max, prefetch=10 |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 6 | ~60 |
| 2 | 6 | 12 | ~120 |
| 4 | 12 | 24 | ~240 |

SMLC reaches its max only when scale-up conditions trigger; it is a **configured ceiling**, not an always-active count.

If the database allows only 30 connections, 24 synchronous consumers cluster-wide might work if connections are held briefly, or might exhaust the pool alongside web traffic and other services. Size by measuring **concurrent DB acquisitions**, pool wait times, and p95 latency—not merely counting consumers.

With hundreds of queues each running multiple consumers, total consumers, channels, and threads can grow huge. With DMLC watch `consumersPerQueue × queue count × instance count`; with SMLC account for how many containers and queues each container handles.

## 12. Tuning Process from Measurement to Verification

### Step 1: Define SLOs and Limits

For example: 99% of `orders.created` processed within 30s, target throughput 60 msg/s, max 12 DB connections allocated to workers, shipping API capped at 10 concurrent requests, max 5 automatic retries per event.

Define invariants too: each `eventId` applies at most once, failed messages land in a DLQ for inspection, queues must not accumulate undetected hours-long backlogs.

### Step 2: Measure Baseline Before Scaling Up

Start conservatively:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
        acknowledge-mode: auto
```

Run a realistic workload and measure at least:

| Metric | Question Answered |
| --- | --- |
| `messages_ready` | How many messages remain undelivered in the queue? |
| `messages_unacknowledged` | How many deliveries are awaiting ACK? |
| `deliver_get`, `ack`, and `redeliver` rates | How quickly is the system receiving, finishing, and reprocessing? |
| Listener latency p50/p95/p99 | How long does business logic take per message? |
| Error, retry, DLQ counts | Is load growing due to errors or poison messages? |
| DB pool active/waiters/timeouts | Is the database saturated? |
| HTTP concurrent requests, latency, `429`, `5xx` | Is the downstream API overloaded? |
| CPU, memory, GC, thread count | Are instances hitting resource limits? |
| Oldest message age or queue wait time | Is backlog breaching target latency SLOs? |

Collect these via RabbitMQ Management/Prometheus, Spring Boot Actuator/Micrometer, and DB/API metrics. Some metrics require custom application instrumentation; exact metric names vary by integration rather than existing automatically.

### Step 3: Change One Variable at a Time

- If consumers are mostly **I/O-bound**, raise concurrency in small steps while monitoring pools and latency.
- If consumers process **very fast** yet delivery feed lags, try raising prefetch from 5 → 10 → 20.
- If `unacked` stays high, load skews unevenly, or RAM climbs, lower prefetch.
- If the API returns `429`, adding concurrency usually hurts; enforce rate limits and backoff retries.
- If CPU exceeds targets, reduce concurrent CPU work or scale instances within downstream capacities.

### Step 4: Test Failure Modes

Simulate traffic bursts, slow databases, downstream 5xx responses, timeouts, crashes after DB commit before ACK, and broker disconnects. Verify queues buffer temporarily without **infinite business loops or silent loss of critical events**, and that backlogs drain once dependencies recover.

### Step 5: Put Release Guardrails in Place

Configure timeouts, rate limits, max attempts, DLQ alerts, backlog-age thresholds, and deployment scale caps. Build dashboards showing `ready`, `unacked`, ACK rate, retry rate, and wait times together—letting operators tell missing consumers apart from DB saturation or poison messages.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting `prefetch=500` expecting 500 parallel jobs | High unacked count, parallelism unchanged | Tune concurrency for parallelism; set prefetch from measurements |
| Adding consumers while ignoring DB connection pool | Pool timeouts, surging retries | Cap total concurrency within DB capacity |
| Treating Spring `AUTO` as broker autoAck | Misunderstanding ACK timing | `AUTO` ACKs after listener success; `NONE` skips consumer ACKs |
| Calling `Executor.execute` and returning under `AUTO` | Premature ACK before job finishes | Use lifecycle-aware async listeners or carefully designed manual ack |
| Raising `max-concurrency` without understanding SMLC scaling | Expected consumer count doesn't appear instantly | Understand min/max and active/idle scaling triggers |
| Forgetting to multiply consumers by pod count | Breaching cluster-wide DB/API quotas | Sum across instances, listeners, and queues |
| Repeated `NACK(requeue=true)` on poison messages | Tight redelivery loops, CPU/log spikes | Backoff, retry caps, DLQ |
| Setting `default-requeue-rejected=false` without a DLX | Failed messages can be discarded | Provision the error routing path first |
| Raising consumers for strictly ordered workflows | Out-of-order side effects | Partition by business key or enforce versions/serialization |
| Setting `prefetch=0` thinking it stops consumption | Removes QoS cap | Use positive values; stop container to pause consumption |
| Assuming a per-pod semaphore enforces a global cap | Scaling pods exceeds quota | Use distributed quotas or divide budget across pods |
| Monitoring only `ready` while ignoring `unacked` | Misses hung/non-acking consumers | Track ready, unacked, ACK rate, and latency together |

## 14. Comprehensive Exercise

**Scenario:** An ordering system consumes from `app.orders.created.q`. Each message writes to a DB and calls a shipping API. Average load is 30 msg/s; average processing takes 150 ms, with p95 spiking to 1.2s when the API slows down. Two pods consume the queue, and the shipping API permits at most 12 concurrent requests system-wide.

Tasks:

1. Create a Spring AMQP listener configured with SMLC using `concurrency=2`, `max-concurrency=4`, `prefetch=5` per pod.
2. Observe `ready`, `unacked`, execution durations, and API concurrency via logs/metrics.
3. Raise prefetch to 20 **without changing concurrency**, and observe how unacked and throughput respond.
4. Raise concurrency to 4–6 per pod and measure whether the API exceeds its 12-concurrent-request limit.
5. Add a business workflow limiter. Using a 6-permit semaphore per pod caps 2 pods at 12 concurrent calls through the guarded section, **provided exactly 2 pods run that config**.
6. Shut down one pod mid-processing; observe redelivery and verify consumer idempotency.
7. Inject transient errors into the shipping API; verify backoff, DLQ routing, and absence of hot requeue loops.
8. Document the optimal configuration backed by collected metrics, justifying concurrency, prefetch, ACK mode, and API quota settings.

### Self-Check Questions

1. How do SMLC and DMLC differ in concurrency models?
2. With 4 consumers and prefetch 25, what is the maximum unacked deliveries? Does that equal 100 parallel method invocations?
3. Why can raising prefetch lift throughput for fast tasks yet fail to help tasks blocked on slow DB queries?
4. Is Spring's `acknowledge-mode: auto` the same as broker `autoAck=true`?
5. When a listener submits to an executor and returns immediately, what risk arises under AUTO ACK?
6. Why must consumer counts be multiplied by pod count when evaluating downstream quotas?
7. If processing latency is 0.2s and arrival rate is 60 msg/s, what is the ideal initial concurrency estimate?
8. How can you distinguish a queue backing up due to too few consumers from one backing up due to an exhausted DB pool?
9. Does prefetch prevent infinite redelivery of a poison message?
10. When two consumers process `order.version=1` and `order.version=2`, can you assume business effects always occur in order?

## 15. Summary

In Spring AMQP, **concurrency determines how many consumers process in parallel**, while **prefetch bounds how many unacked deliveries the broker issues ahead of time**. These two settings interact, yet neither overcomes hard bottlenecks in CPU, database connection pools, or downstream APIs.

To tune effectively, account for **all listeners and all instances**, pick an acknowledgement mode aligned with business completion boundaries, apply bounded retries, keep consumers idempotent, and monitor both backlogs and latency. The goal is never merely pulling messages fast—it is **completing work steadily within SLOs without overwhelming downstream dependencies**.

## References

- [Spring AMQP Reference — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP Reference — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/choose-container.html)
- [Spring AMQP Reference — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP Reference — Asynchronous Consumer / RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring Boot Reference — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
