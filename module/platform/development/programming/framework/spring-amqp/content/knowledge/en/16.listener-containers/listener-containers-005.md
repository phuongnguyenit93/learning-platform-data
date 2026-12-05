# concurrentConsumers, maxConcurrentConsumers, and consumersPerQueue

**Chapter:** Listener container

In Spring AMQP, writing a `@RabbitListener` method to receive messages is only the most visible part. Underneath it, the **listener container** registers consumers with RabbitMQ, holds channels, dispatches deliveries to handlers, and manages acknowledgements, retries, recovery, and the number of consumers running in parallel. As traffic grows, three configuration names are very easy to confuse: **`concurrentConsumers`**, **`maxConcurrentConsumers`**, and **`consumersPerQueue`**. They are **not synonymous** and belong to **two different container types**.

This lesson belongs to the **SPRING_AMQP** module, focusing on RabbitMQ integration via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, and building reliable asynchronous processing with ACKs, retries, dead-lettering, transactions, and monitoring. The technical scope here is **`spring-rabbit` using RabbitMQ AMQP 0.9.1**, not generic AMQP 1.0 (`spring-amqp-client`).

**Objective:** After this lesson, you will be able to select the right parameter for each container, calculate total consumers/channels across multiple queues and instances, understand when SMLC scales up or down automatically, configure via Java and Spring Boot, and avoid raising concurrency in ways that break ordering, spike `unacked`, or overload downstream systems.

## 1. Big Picture: Listener, Container, and Consumer

An order-processing example:

```mermaid
flowchart LR
    P[order-service<br/>RabbitTemplate]
    E{{orders.events<br/>Exchange}}
    Q[(orders.work.q)]
    LC[Spring listener container]
    C1[Consumer 1]
    C2[Consumer 2]
    C3[Consumer 3]
    H["@RabbitListener<br/>Business handler"]
    P -->|order.created| E
    E -->|binding| Q
    Q --> LC
    LC --> C1 & C2 & C3
    C1 & C2 & C3 --> H
```

When `@RabbitListener(queues = "orders.work.q")` is present, Spring AMQP creates a **listener endpoint** and uses a `RabbitListenerContainerFactory` to build a container. The container uses `basic.consume` to register long-lived consumers. RabbitMQ pushes deliveries to consumers that have capacity; **this is a push mechanism**, not each worker repeatedly calling `basic.get`.

Distinguish these quantities:

| Term | Meaning | Example |
| --- | --- | --- |
| **Queue** | Where messages wait and are delivered to consumers | `orders.work.q` |
| **Consumer registration** | A `basic.consume` subscription on a queue, with a consumer tag | RabbitMQ Management UI reports 4 consumers |
| **AMQP channel** | Logical session inside a TCP connection, serving consume/publish | One channel can subscribe to multiple queues in SMLC |
| **Worker / concurrent invocation** | Number of handler executions that can run simultaneously | 2–6 workers in SMLC |
| **Service instance** | One application JVM/pod; each instance can create multiple consumers | 3 replicas running the same listener |

One instance does not necessarily equal one consumer, and one consumer does not necessarily equal one TCP connection. With `CachingConnectionFactory` in its default `CHANNEL` mode, many consumers can use multiple channels over **one shared physical connection**.

### 1.1. Which Container Owns Which Knob?

| Parameter | Supported container | Meaning | Auto-scales with load? |
| --- | --- | --- | --- |
| `concurrentConsumers` | **`SimpleMessageListenerContainer` (SMLC)** | Initial consumer count and minimum floor | No unless a higher ceiling is set |
| `maxConcurrentConsumers` | **SMLC** | Consumer ceiling for the activity-based scale-up/scale-down algorithm | **Yes**, when greater than `concurrentConsumers` |
| `consumersPerQueue` | **`DirectMessageListenerContainer` (DMLC)** | Number of consumers registered **for each queue** in the container | No SMLC-style min–max auto-scaling; adjustable via code |
| `concurrency` on `@RabbitListener` | Both, but **semantics depend on container** | For SMLC, fixed count or `m-n` range; for DMLC, **a single integer** for `consumersPerQueue` | Depends on the interpretation above |

Do not set `maxConcurrentConsumers` expecting it to control DMLC: DMLC does not use that parameter. Conversely, `consumersPerQueue` is not how SMLC sizes consumers.

## 2. `SimpleMessageListenerContainer`: `concurrentConsumers` and `maxConcurrentConsumers`

### 2.1. `concurrentConsumers` Is the Baseline

`SimpleMessageListenerContainer` typically starts with **one consumer** if left unconfigured. When you set:

```java
factory.setConcurrentConsumers(3);
```

SMLC creates **three execution consumers** to process messages; with **one queue**, there are usually three corresponding subscriptions on the broker. If you do **not** set `maxConcurrentConsumers` higher than the baseline, the consumer count will not scale up automatically just because the queue grows.

Each SMLC consumer has its **own processing thread** supplied via `TaskExecutor`. In SMLC's architecture, the RabbitMQ Java client receives a delivery and passes it through the **container's internal queue** so this thread can invoke the listener. The internal queue is purely an in-JVM handoff mechanism; **the broker still uses `basic.consume` push**.

```mermaid
flowchart TD
    Q[(RabbitMQ queue)]
    J[RabbitMQ Java client delivery threads]
    I[SMLC internal handoff queue]
    W1[Consumer thread 1]
    W2[Consumer thread 2]
    W3[Consumer thread 3]
    Q --> J --> I
    I --> W1 & W2 & W3
    W1 & W2 & W3 --> H[Business handler]
```

The diagram only illustrates the concept; the number of handoff queues and internal consumer structures in code need not map to literally a single queue shown in the figure.

### 2.2. `maxConcurrentConsumers` Opens the Ceiling for Auto-Scaling

When you set:

```java
factory.setConcurrentConsumers(2);
factory.setMaxConcurrentConsumers(6);
```

SMLC maintains **at least 2** consumers and **at most 6** consumers **within that container**. When load persists long enough, it can add consumers; when idle long enough, it can scale back down toward 2.

**Exact meaning:**

- `concurrentConsumers=2` **does not mean only 2 may ever run** when the ceiling is higher.
- `maxConcurrentConsumers=6` **does not mean 6 consumers are created immediately at startup**.
- `maxConcurrentConsumers` is an **upper bound**, not a guarantee that the broker will push enough messages to saturate all 6.
- You need `concurrentConsumers > 0` and `maxConcurrentConsumers >= concurrentConsumers`. Invalid values can cause startup failure.
- If **exclusive consumer** is enabled for a queue, concurrency must generally be 1; you cannot combine exclusivity with multiple competing consumers.

For example, suppose a queue holds 10,000 jobs with `concurrentConsumers=2` and `maxConcurrentConsumers=6`. SMLC **does not necessarily jump straight to 6** upon seeing the backlog. The scale-up decision depends on **consumer active cycles and time intervals**, not solely on queue depth.

### 2.3. `concurrency="2-6"` Is Shorthand Syntax

Since Spring AMQP 2.0, with SMLC you can write:

```java
@RabbitListener(
        id = "orders-worker",
        queues = "orders.work.q",
        concurrency = "2-6")
public void onMessage(String orderId) {
    // ...
}
```

Here:

- `2` maps to `concurrentConsumers = 2`.
- `6` maps to `maxConcurrentConsumers = 6`.
- `concurrency = "4"` means **a fixed 4 consumers**, not "auto-scale up to 4."

The annotation attribute **overrides the corresponding concurrency setting on the factory for this endpoint**. If the factory sets `2–6` while the annotation sets `"4"`, the endpoint runs with a fixed 4 rather than the factory's range.

## 3. SMLC's Auto-Scale Algorithm

SMLC does not scale consumers up or down from a simple arithmetic check on `ready` or `unacked`. The algorithm inspects **active/idle processing cycles** of consumers and enforces minimum intervals between adjustments.

### 3.1. Four Governing Parameters

| Parameter | Typical default | When is it evaluated? |
| --- | --- | --- |
| `consecutiveActiveTrigger` | **10** | A consumer must be active for enough consecutive cycles before triggering scale-up |
| `startConsumerMinInterval` | **10,000 ms** | Minimum interval between starting two additional consumers |
| `consecutiveIdleTrigger` | **10** | A consumer must be idle for enough consecutive cycles before triggering scale-down |
| `stopConsumerMinInterval` | **60,000 ms** | Minimum interval between stopping consumers during scale-down |
| `receiveTimeout` (related) | Often **1,000 ms** | Duration of each receive wait |
| `batchSize` (related) | Config-dependent | Contributes to the duration of an active/idle cycle |

According to Spring AMQP documentation, an active cycle occurs when a consumer **receives at least one message** within up to `batchSize × receiveTimeout`; an idle cycle is one without messages. For example, with `receiveTimeout=1s` and `batchSize=4`, one idle cycle can take up to roughly **4 seconds**. After 10 idle cycles, the first condition may be met around **40 seconds**, though the minimum stop interval must also pass.

Note: the values above are **documented defaults**. Factors such as batch settings, retries, handler latency, and library version can affect observed behavior; do not treat the table as an SLA claiming "every 10 seconds exactly one consumer is added."

### 3.2. How Scale-Up Happens

SMLC only considers adding **one consumer** when all of the following hold simultaneously:

1. A consumer reaches the **consecutive active** threshold (default 10).
2. Current consumer count has **not reached `maxConcurrentConsumers`**.
3. At least `startConsumerMinInterval` has elapsed since the last additional consumer was started.

Illustrative timeline:

```text
Configuration: concurrentConsumers = 2
               maxConcurrentConsumers = 5
               consecutiveActiveTrigger = 10
               startConsumerMinInterval = 10 seconds

Startup:       2 consumers
Sustained load
   after conditions met -> 3 consumers
   after more conditions  -> 4 consumers
   after more conditions  -> 5 consumers
Ceiling reached:           no further increase
```

This is a **conditional timeline**, not an exact timing guarantee: if a consumer pauses waiting on the DB or does not receive continuously, the active counter can reset and fail to scale up even when a backlog exists.

### 3.3. How Scale-Down Happens

When running above the `concurrentConsumers` floor, SMLC considers stopping one consumer if:

1. A consumer reaches the **consecutive idle** threshold (default 10).
2. At least `stopConsumerMinInterval` has elapsed since the last extra consumer was stopped.
3. Stopping it keeps consumer count at or above `concurrentConsumers`.

For instance, a container is at 5 consumers with min = 2. When load stops, the container gradually steps down `5 → 4 → 3 → 2`. It does not instantly drop from 5 to 2. Because RabbitMQ distributes messages across consumers, identifying an actually idle consumer may not happen until the **entire container is nearly idle**.

### 3.4. Why Might a Container Not Scale to Max Despite a Long Queue?

Several common reasons:

- **Slow handler processing** or API waits prevent consecutive receive cycles from qualifying as expected.
- Load burst has not lasted long enough to satisfy `consecutiveActiveTrigger` and `startConsumerMinInterval`.
- **Very high prefetch** lets some consumers buffer many deliveries while others receive fewer; distribution cannot be inferred from ready depth alone.
- `TaskExecutor` lacks enough threads to spawn new consumers.
- `maxConcurrentConsumers` equals min, or `@RabbitListener(concurrency="n")` overrides the intended range.
- The real bottleneck is DB, CPU, connection pools, or rate limits; adding concurrency will not speed up business work.

**Recommendation:** if you need to absorb a short few-second burst, do not expect SMLC's algorithm to hit max before the burst ends. Choose a higher fixed consumer count or external instance scaling after measuring cost.

## 4. `DirectMessageListenerContainer`: `consumersPerQueue`

DMLC uses a different architecture from SMLC: listener callbacks are triggered **more directly on the RabbitMQ Java client's dispatch thread**, without SMLC's handoff queue and consumer worker threads.

Primary concurrency parameter:

```java
factory.setConsumersPerQueue(3);
```

This means **each queue** monitored by the container gets **three registered consumers**.

### 4.1. Single Queue

```text
queues = ["jobs.fast.q"]
consumersPerQueue = 3

=> 3 consumer registrations
=> 3 consumer channels (roughly, under the DMLC model)
```

### 4.2. Three Queues in the Same Container

```text
queues = ["jobs.fast.q", "jobs.slow.q", "jobs.audit.q"]
consumersPerQueue = 3

=> 3 queues × 3 consumers/queue = 9 consumer registrations
=> 9 consumer channels for this DMLC group
```

```mermaid
flowchart LR
    C[DirectMessageListenerContainer<br/>consumersPerQueue = 2]
    Q1[(jobs.fast.q)]
    Q2[(jobs.slow.q)]
    A1[fast consumer 1]
    A2[fast consumer 2]
    B1[slow consumer 1]
    B2[slow consumer 2]
    Q1 --> C
    Q2 --> C
    C --> A1 & A2
    C --> B1 & B2
```

DMLC has no `maxConcurrentConsumers` to auto-scale from 2 to 6 under load. You can change `consumersPerQueue` while the container is running via DMLC's API; the framework adjusts consumers accordingly. However, **who decides to change it** (autoscaler/policy/operator) belongs to your orchestration layer, not an SMLC min/max algorithm.

### 4.3. `@RabbitListener(concurrency = "3")` with DMLC

```java
@RabbitListener(
        queues = {"jobs.fast.q", "jobs.slow.q"},
        containerFactory = "directJobsFactory",
        concurrency = "3")
public void handle(String jobId) {
    // ...
}
```

In DMLC, `"3"` means **3 consumers per queue**. Do not use `"2-6"` because DMLC only accepts **a single integer** for `consumersPerQueue`. With two queues in the annotation above, consumer registrations total roughly **6** for one instance.

### 4.4. How SMLC and DMLC Differ When Listening to Multiple Queues

This is crucial for capacity sizing:

| Scenario | SMLC `concurrentConsumers=2` | DMLC `consumersPerQueue=2` |
| --- | --- | --- |
| One queue | 2 consumer workers, typically 2 channels | 2 registrations, 2 channels |
| Two queues in one container | 2 consumer workers; each worker subscribes to both queues on its channel | 2 consumers/queue × 2 queues = **4** consumers/channels |
| Four queues in one container | 2 worker threads/channels; workers subscribe to all four queues | 2 × 4 = **8** consumers/channels |
| Broker consumer tags shown | Can show **2 × queue count** subscriptions because each SMLC worker has a subscription per queue | **2 × queue count** |
| Handlers able to run concurrently by design | Primarily bounded by **2 worker threads** in the SMLC container | Depends on consumer count and **client executor threads** in DMLC |

With SMLC on multiple queues, **one consumer worker can subscribe to multiple queues while using only one channel**; hence the number of consumer tags shown by the broker **does not equal the number of worker threads**. With DMLC, each per-queue consumer typically has its own channel. To measure accurately, check **broker consumer tags, channels, and active threads/callbacks together**.

### 4.5. DMLC Thread Pool

DMLC invokes listeners on threads from the RabbitMQ Java client executor. That eliminates a handoff step, with one consequence: **long-blocking handlers tie up dispatch threads**. If multiple DMLCs share a connection factory, account for their combined thread demand.

Do not blindly set `consumersPerQueue=50` expecting 50 concurrent business handlers to perform well. Thread pools, broker channels, CPU, DB pools, and downstream services bound real capacity. Different RabbitMQ Java client versions have different executor strategies; measure and configure an appropriate `TaskExecutor`/executor rather than applying a fixed formula.

## 5. Choose the Container Before Choosing Parameters

| Requirement | Sensible starting choice | Why |
| --- | --- | --- |
| One queue, want min 2 / max 8 scaling under sustained load | **SMLC** | Provides `concurrentConsumers` and `maxConcurrentConsumers` |
| One queue, need exactly 4 steady consumers | SMLC fixed 4 **or** DMLC `consumersPerQueue=4` | Both work, differing in threading |
| Multiple queues on one endpoint, want 2 shared workers | **SMLC** | Worker threads do not multiply linearly with queue count |
| Multiple queues needing dedicated consumer counts per queue | **DMLC** or separate listeners/containers | `consumersPerQueue` scales per individual queue |
| Frequently adding/removing queues while service is running | Consider **DMLC** | Queue changes can have less impact on other consumers |
| Heavy blocking handler needing dedicated worker threads | Usually start with **SMLC** | Handoff to a dedicated `TaskExecutor` |
| Want consumer-side batching via `batchSize` | **SMLC** | Supports batching features without an identical DMLC equivalent |
| Need one active consumer with standby failover | Look at **Single Active Consumer** | Cannot be solved with min/max concurrency alone |
| Strict business ordering required | Few consumers, controlled prefetch / partition keys | High concurrency can break completion ordering |

Neither container is universally better; choose based on workload characteristics and testing, not a guess that "Direct must be fastest."

## 6. Hands-On Example: Two-Queue Topology

We create two independent job classes in one application: `jobs.fast.q` and `jobs.slow.q`. Both receive messages from `jobs.events` under **different routing keys**, so a single job is not duplicated merely because two queues exist.

```mermaid
flowchart LR
    P[JobPublisher<br/>RabbitTemplate]
    E{{DirectExchange<br/>jobs.events}}
    F[(jobs.fast.q)]
    S[(jobs.slow.q)]
    LF[Listener container]
    P -->|job.fast| E
    P -->|job.slow| E
    E -->|binding job.fast| F
    E -->|binding job.slow| S
    F --> LF
    S --> LF
```

**Java Topology — strictly for local/test environments with declaration privileges:**

```java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("local")
class LocalJobsTopology {

    @Bean
    Declarables jobsResources() {
        DirectExchange events =
                new DirectExchange("jobs.events", true, false);
        DirectExchange dlx =
                new DirectExchange("jobs.dlx", true, false);

        Queue fast = QueueBuilder.durable("jobs.fast.q")
                .deadLetterExchange("jobs.dlx")
                .deadLetterRoutingKey("job.failed")
                .build();

        Queue slow = QueueBuilder.durable("jobs.slow.q")
                .deadLetterExchange("jobs.dlx")
                .deadLetterRoutingKey("job.failed")
                .build();

        Queue failed = QueueBuilder.durable("jobs.failed.q").build();

        return new Declarables(
                events, dlx, fast, slow, failed,
                BindingBuilder.bind(fast).to(events).with("job.fast"),
                BindingBuilder.bind(slow).to(events).with("job.slow"),
                BindingBuilder.bind(failed).to(dlx).with("job.failed"));
    }
}
```

`Declarables` only describes resources. For RabbitMQ to actually hold the exchanges/queues/bindings, an appropriate `RabbitAdmin` or separate provisioning tool is required. In production, operations teams often manage topology via IaC; avoid granting broker admin permissions to runtime accounts that only run listeners.

**Producer:**

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class JobPublisher {

    private final RabbitTemplate template;

    JobPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void sendFast(String jobId) {
        template.convertAndSend("jobs.events", "job.fast", jobId);
    }

    void sendSlow(String jobId) {
        template.convertAndSend("jobs.events", "job.slow", jobId);
    }
}
```

The example body uses `String` so the default converter works in test environments. When switching to JSON, configure a compatible `MessageConverter` on both producer and consumer, aligning `contentType` and schema.

## 7. Configuring SMLC in Java

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("smlc-demo")
class SmlcJobsConfig {

    @Bean("smlcJobsFactory")
    SimpleRabbitListenerContainerFactory smlcJobsFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);

        // Documented defaults, written explicitly for learning visibility:
        factory.setConsecutiveActiveTrigger(10);
        factory.setConsecutiveIdleTrigger(10);
        factory.setStartConsumerMinInterval(10_000L);
        factory.setStopConsumerMinInterval(60_000L);

        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        return factory;
    }
}
```

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("smlc-demo")
class SmlcJobsHandler {

    @RabbitListener(
            id = "jobs-smlc",
            queues = {"jobs.fast.q", "jobs.slow.q"},
            containerFactory = "smlcJobsFactory")
    public void handle(String jobId) {
        // Call an application service with idempotency by jobId/eventId.
        System.out.println("SMLC received " + jobId);
    }
}
```

When running one instance, expect **between 2 and 6 worker consumers** depending on load and limits. With two queues, RabbitMQ consumer registrations can exceed the worker count because each worker subscribes to both queues.

**Do not enable the DMLC listener below simultaneously** on the same two queues if the lab goal is measuring one container; if both run, they become competing consumers, splitting messages and skewing comparison metrics.

## 8. Configuring DMLC in Java

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("dmlc-demo")
class DmlcJobsConfig {

    @Bean("directJobsFactory")
    DirectRabbitListenerContainerFactory directJobsFactory(
            ConnectionFactory connectionFactory) {

        DirectRabbitListenerContainerFactory factory =
                new DirectRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConsumersPerQueue(2);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // No setMaxConcurrentConsumers() on Direct factory.
        return factory;
    }
}
```

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("dmlc-demo")
class DmlcJobsHandler {

    @RabbitListener(
            id = "jobs-dmlc",
            queues = {"jobs.fast.q", "jobs.slow.q"},
            containerFactory = "directJobsFactory",
            concurrency = "2")
    public void handle(String jobId) {
        System.out.println("DMLC received " + jobId);
    }
}
```

In this example: **2 queues × 2 consumers/queue = 4 consumer registrations** on one service instance. Channel count is also roughly 4 under the DMLC model. There is no SMLC-style min2/max6 auto-scaling; if you need 3 consumers/queue, update configuration or call the setter at runtime.

### 8.1. Annotation Configuration Takes Precedence for the Endpoint

Table:

| Factory | Annotation | Result |
| --- | --- | --- |
| SMLC min2/max6 | No `concurrency` | SMLC runs 2–6 based on load |
| SMLC min2/max6 | `concurrency="4"` | Fixed 4 consumers for the endpoint |
| SMLC min2/max6 | `concurrency="1-3"` | Floor 1, ceiling 3 for the endpoint |
| DMLC `consumersPerQueue=2` | No `concurrency` | 2 consumers/queue |
| DMLC `consumersPerQueue=2` | `concurrency="3"` | 3 consumers/queue |
| DMLC `consumersPerQueue=2` | `concurrency="2-6"` | **Invalid**: DMLC does not support min–max ranges |

Establish clear ownership of concurrency: shared at the factory level, per-endpoint on the annotation, or via operational config. Setting two different places unintentionally leads to confusion during monitoring.

## 9. Configuring via Spring Boot

For a Spring Boot version with auto-configuration for **RabbitMQ AMQP 0.9.1** and `spring.rabbitmq.listener.*`, typical configuration is:

### 9.1. Choosing SMLC

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 10
        acknowledge-mode: auto
        auto-startup: true
```

- `simple.concurrency` → `concurrentConsumers` (floor).
- `simple.max-concurrency` → `maxConcurrentConsumers` (ceiling).
- `simple.prefetch` limits outstanding deliveries per consumer.
- `acknowledge-mode: auto` means the Spring container ACKs after successful processing, **not** AMQP `autoAck=true`.

### 9.2. Choosing DMLC

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: direct
      direct:
        consumers-per-queue: 3
        prefetch: 10
        acknowledge-mode: auto
        auto-startup: true
```

- `direct.consumers-per-queue` → `consumersPerQueue`.
- There is no `direct.max-concurrency` equivalent to SMLC's algorithm.
- If one endpoint listens to two queues, that yields **3 × 2 = 6** consumer registrations for that endpoint **per instance**.

**Important note on versions:** Spring Boot ships different AMQP/RabbitMQ starters depending on release. Confirm that your starter wires `RabbitTemplate` and `@RabbitListener` from `spring-rabbit`. The YAML above is a template for Spring Boot **with the matching RabbitMQ listener properties**; it does not apply blindly to generic AMQP 1.0.

### 9.3. Java Factory, YAML, and Annotation: Pick One Source of Truth

An application might declare a manual `rabbitListenerContainerFactory` bean while also setting YAML properties. In that case, **YAML properties are not guaranteed to apply to the manually created factory** unless you invoke the appropriate Boot configurer or customizer.

Easy-to-manage conventions:

1. For simplicity: use the **Boot auto-configured factory and YAML**, leaving `@RabbitListener` free of ad-hoc overrides.
2. For a specialized listener: define a **custom factory** and explicitly set `containerFactory` on the annotation.
3. When an endpoint needs a different count from default: use `@RabbitListener(concurrency=...)` deliberately and document why.
4. When debugging, inspect the **actual runtime container produced**, not just a YAML line in the repository.

## 10. Calculating Total Consumers/Channels Across Multiple Instances

When scaling a service on Kubernetes or multiple JVMs, **each replica creates its own listener containers**.

### 10.1. One Queue, SMLC

```text
instances: 4
SMLC concurrentConsumers: 2
SMLC maxConcurrentConsumers: 6

System-wide minimum worker consumers: 4 × 2 = 8
System-wide maximum worker consumers: 4 × 6 = 24
```

This is the configured total, assuming all instances are healthy and unconstrained by exclusive mode or failures. The broker will not always show 24 consumers; actual count depends on autoscaling and application state.

### 10.2. Three Queues, DMLC

```text
instances: 4
queues per container: 3
DMLC consumersPerQueue: 2

Maximum configured consumer registrations:
4 instances × 3 queues × 2 consumers/queue = 24
```

In DMLC, changing `consumersPerQueue=2` to 5 across 4 instances and 3 queues raises the total to **60 registrations/channels**. When RabbitMQ and downstream systems are already heavily loaded, a small edit to one property can multiply resource usage by 2.5x.

### 10.3. Three Queues, SMLC

```text
instances: 4
queues per SMLC container: 3
concurrentConsumers: 2
maxConcurrentConsumers: 6

Worker threads/consumer objects per instance: 2..6
System-wide worker threads: 8..24

Possible basic.consume registrations on broker:
4 instances × 3 queues × (2..6) = 24..72
```

**Do not confuse 72 consumer tags with 72 handler threads.** One SMLC consumer worker can subscribe to multiple queues through a single channel. Broker statistics and code-level concurrency must be interpreted according to the container type.

### 10.4. Consumer Count Does Not Equal Processing Capacity

Suppose each job takes an average of 0.2 seconds of CPU/I/O wait and each worker executes sequentially:

```text
1 worker: ~ 1 / 0.2 = 5 jobs/s
6 workers:  ~ 30 jobs/s (idealized estimate)
```

If the database supports at most 15 transactions/s or a payment gateway caps at 10 requests/s, scaling beyond 6 consumers will not reach 30 jobs/s and can trigger a retry storm. Concurrency must be chosen by **measuring throughput, p95 latency, and downstream limits**, not queue depth alone.

## 11. Prefetch and ACK: Concurrency Is Only Half the Problem

`prefetchCount` limits how many **unacknowledged** deliveries the broker can dispatch ahead to a consumer.

Example:

```text
4 consumer workers
prefetch = 20

Approximate upper bound: 4 × 20 = 80 outstanding deliveries
```

If each message is 1 MiB, the outstanding byte volume of delivered messages can be substantial, not counting objects and buffers. Raising consumer count also raises total outstanding deliveries. Never increase concurrency and prefetch simultaneously without knowing which variable caused which effect.

### 11.1. Acknowledgement Modes

| Spring AMQP Mode | When is ACK sent? | Consequence when increasing concurrency |
| --- | --- | --- |
| `AUTO` | Container ACKs after listener finishes normally; on error, handles reject/nack per policy | More consumers can boost throughput, while increasing concurrent deliveries awaiting ACK |
| `MANUAL` | Handler manually calls `basicAck`/`basicNack` with the right delivery tag | Easy to forget ACKs or double-ACK; avoid sharing channels carelessly |
| `NONE` | Broker treats delivery as acknowledged upon sending | Loses reliable redelivery on handler crash; not recommended for critical jobs |

**Spring `AUTO` is not RabbitMQ auto-ack.** It is the container coordinating protocol-level manual acknowledgements.

### 11.2. Prefetch and Ordering

- With multiple consumers, messages can be processed **in parallel** and **finish out of publish order**.
- With large prefetch, one consumer can buffer many messages before another consumer becomes free, causing uneven distribution.
- Retries/requeues can push an older message back after a newer message has already completed.
- `concurrency=1` and `prefetch=1` only reduce parallelism; they **do not guarantee business ordering across multiple replicas or during redeliveries**.
- If ordering by `orderId` is required, consider key partitioning, Single Active Consumer, version/sequence checks, and idempotency.

### 11.3. Consumer Priority Is Not Concurrency

RabbitMQ supports `x-priority` on consumer registration, allowing higher-priority consumers to receive deliveries preferentially when active. That differs from **increasing consumer count**: priority picks *which consumer*, while concurrency decides *how many consumers*. If you want only one active consumer at a time, study **Single Active Consumer**, rather than relying on high priority values.

## 12. Changing Configuration While the Container Is Running

Spring AMQP allows adjusting consumer counts on running containers. However, for endpoints created via `@RabbitListener`, container instances are stored in `RabbitListenerEndpointRegistry`, **not as autowirable beans named after the annotation ID**.

### 12.1. SMLC: Adjusting Min/Max

Example adjusting an endpoint with ID `jobs-smlc`:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.stereotype.Component;

@Component
class SmlcConcurrencyController {

    private final RabbitListenerEndpointRegistry registry;

    SmlcConcurrencyController(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    void changeBounds(int minimum, int maximum) {
        if (minimum < 1 || maximum < minimum) {
            throw new IllegalArgumentException("Invalid bounds");
        }

        var container = registry.getListenerContainer("jobs-smlc");

        if (container instanceof SimpleMessageListenerContainer simple) {
            // This example assumes minimum <= current max.
            simple.setMaxConcurrentConsumers(maximum);
            simple.setConcurrentConsumers(minimum);
        } else {
            throw new IllegalStateException("jobs-smlc is not an SMLC");
        }
    }
}
```

**Ordering caveat at runtime:** if the new `maximum` is **smaller than the old minimum**, calling `setMaxConcurrentConsumers(maximum)` first can fail because ceiling cannot drop below the current floor. A complete operational tool must inspect the **prior state** and update in safe order (lower min before lowering max; raise max before raising min). The snippet above only illustrates the API path, not a full production autoscaler. **Never expose a public concurrency-mutation endpoint** without authentication, authorization, and auditing.

### 12.2. DMLC: Changing Consumers per Queue

```java
import org.springframework.amqp.rabbit.listener.DirectMessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
class DmlcConcurrencyController {

    private final RabbitListenerEndpointRegistry registry;

    DmlcConcurrencyController(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    void setWorkersPerQueue(int count) {
        if (count < 1) {
            throw new IllegalArgumentException("count must be positive");
        }

        var container = registry.getListenerContainer("jobs-dmlc");

        if (container instanceof DirectMessageListenerContainer direct) {
            direct.setConsumersPerQueue(count);
        } else {
            throw new IllegalStateException("jobs-dmlc is not a DMLC");
        }
    }
}
```

`setConsumersPerQueue` can scale registrations up or down while DMLC is running. Yet the change **does not affect only a single queue** if the container monitors multiple queues: raising 2 to 4 across 3 queues scales from 6 to 12 consumers in one instance.

### 12.3. Should You Use In-JVM Autoscaling or Add Replicas?

| Scaling method | Pros | Cons |
| --- | --- | --- |
| Raise `concurrentConsumers`/`maxConcurrentConsumers` inside one JVM | No new pod startup needed; SMLC has min–max scaling | Bounded by single-JVM CPU/RAM and thread/DB pools |
| Raise `consumersPerQueue` in DMLC | Quickly scales per-queue registrations | No automatic min–max scaling; easy to over-multiply consumers |
| Add replicas | Distributes CPU/RAM, host-level resilience | Every replica multiplies full consumer config; startup and scaling policies must be budgeted |
| Split queues/workloads | Isolates SLAs, retry/DLQ, and concurrency per group | Adds topology and operational overhead |

If you combine HPA/KEDA (replica autoscaling) with a wide SMLC min–max range, total consumers can multiply across **two layers**. Enforce a **service-wide concurrency budget**, otherwise traffic spikes will overwhelm DB connections or HTTP endpoints.

## 13. Failures, Retry, Dead-Lettering, and the Impact of Concurrency

The topology example includes `jobs.dlx` and `jobs.failed.q`. If a handler fails:

- Transient errors: bounded retry, backoff, or delayed retry queues.
- Permanent errors: reject without requeue and dead-letter if DLX/bindings are valid.
- Poison messages: avoid continuous `basicNack(requeue=true)` loops at high consumer counts.
- Business work completed but ACK lost: broker can redeliver; consumers need **idempotency**.

### 13.1. High Concurrency Amplifies Retry Risk

Suppose each consumer retries 3 times immediately when the DB is degraded, and the service has 30 consumers. A brief outage can unleash a flood of DB calls in milliseconds, delaying recovery.

Mitigations:

1. Bounded retries with backoff/jitter.
2. Cap concurrent downstream calls (semaphore/bulkhead).
3. Temporarily lower concurrency when needed to protect the DB.
4. Separate unrecoverable data errors from transient infrastructure errors.
5. Use a DLQ and controlled replay runbooks instead of discarding or infinite requeue loops.

### 13.2. Transactional Outbox and Consumer Idempotency

An event triggered by a database change may fail to publish if the JVM crashes between the DB commit and `RabbitTemplate.convertAndSend`. Use a **transactional outbox** when business requirements forbid losing events.

On the consumer side, even when publishers use confirms, deliveries can still duplicate (producer retries or broker redeliveries). Assign a durable `eventId` and enforce **unique constraints / atomic inserts** in the DB when applying side effects; do not rely on a separate `existsById` followed by `save` across concurrent consumers.

**Enabling 10 consumers does not make a system exactly-once.** It increases concurrent execution and thus makes idempotency, transactions, ordering, and conflict handling even more critical.

### 13.3. Consumer ACK Is Not Publisher Confirm

- **Publisher confirm**: RabbitMQ confirms to the producer that the broker handled the publication under the configured criteria.
- **Consumer ACK**: listener/container tells RabbitMQ it accepted the delivery.
- **Business complete**: DB/workflow commits the business outcome.

Higher concurrency can increase in-flight messages, but does not make publisher confirms prove business completion. Measure all three layers independently.

## 14. Monitoring: Knowing How Many Consumers Are Actually Running

RabbitMQ Management UI and Spring logs provide many signals, but they must be interpreted properly:

| Signal | Where to view | Meaning |
| --- | --- | --- |
| `consumers` per queue | RabbitMQ Management UI/Prometheus | Number of consumer registrations on the queue |
| `channels` per connection/node | RabbitMQ | Channel cost; multi-queue SMLC may use fewer channels than consumer tags |
| `messages_ready` | Broker | Messages waiting to be delivered |
| `messages_unacknowledged` | Broker | Deliveries sent but not yet ACKed |
| Deliver/ACK rate | Broker | How fast deliveries are received and completed |
| Processing latency p50/p95/p99 | Application metrics | Whether handlers are slow |
| Retry/redelivery/DLQ count | Broker + app | Errors, poison messages |
| CPU, memory, thread utilization | JVM/pod/node | Resource limits |
| DB pool usage, HTTP downstream p95 | APM/downstream | Whether concurrency exceeds downstream capacity |
| Container start/stop/recovery events | Spring logs/events | SMLC scaling or consumer reconnects |

### 14.1. Diagnosing by Metric Combinations

| Symptom | Likely cause | Next check |
| --- | --- | --- |
| `ready` climbs, `unacked` low, consumer count 0 | Listener not subscribed / wrong queue / connection error | Registry, container logs, vhost/permissions |
| `ready` climbs, consumers stuck at min | SMLC hasn't met active triggers, max=min, or executor stalled | `consecutiveActiveTrigger`, duration, thread pool |
| `ready` climbs, `unacked` high, ACK rate low | Slow handler/DB or prefetch too large | Thread dumps, DB pool, p95 latency |
| DMLC shows many consumer tags yet CPU is low | Client executor undersized or external API blocking | TaskExecutor, network calls, downstream |
| SMLC scales up then scales down slowly | 10 idle triggers + 60 s stop interval | Idle cycles, `batchSize`, `receiveTimeout` |
| DB connection pool exhausted after scale-out | Total consumers multiplied by replica count | Recalculate max consumers × replicas |
| Redeliveries spike when adding consumers | Processing/ACK failures, conflicts, retry storm | Transactions, idempotency, DLQ |
| Messages go to two listeners unexpectedly | Both read **the same queue** | Both listeners are competing consumers, not fan-out |

### 14.2. Counting Consumers by Formula Before Deployment

A capacity plan should include at least:

```text
Service: jobs-worker
Container: DMLC
Queues per container: 3
Replicas: 4
Consumers per queue: 2
Total RabbitMQ consumer registrations: 3 * 4 * 2 = 24
Prefetch per consumer: 10
Potential outstanding deliveries: ~24 * 10 = 240
DB connection pool per replica: 16
Max external API rate: 100 requests/s
```

For SMLC, change the formula to `replicas × min/max worker consumers` for handler execution threads, and count broker registrations separately when listening to multiple queues. Use measured data to set max bounds so downstream resources are never exceeded.

## 15. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "`concurrentConsumers=3` means 3 TCP connections" | Usually 3 consumer workers/channels; multiple channels can share one connection |
| "`maxConcurrentConsumers=8` creates 8 consumers at startup" | SMLC starts at min; scales up via active triggers |
| "`concurrentConsumers` is set so `maxConcurrentConsumers` isn't needed" | Without a higher ceiling, SMLC never auto-scales above min |
| "`consumersPerQueue=3` means 3 consumers for the whole container" | In DMLC it is 3 **per queue** |
| "Setting `concurrency="2-6"` on DMLC auto-scales it" | False; DMLC only accepts a single integer for `consumersPerQueue` |
| "Increasing concurrency always increases throughput" | DB/CPU/HTTP downstream may be the real bottleneck |
| "Queue depth 10,000 makes SMLC jump to max immediately" | Scaling relies on active/idle cycles and timing intervals |
| "Every RabbitMQ consumer tag equals one SMLC thread" | SMLC listening to multiple queues can register multiple tags on one worker/channel |
| "Setting prefetch=1000 uses 1000 workers" | Prefetch is outstanding deliveries per consumer, not worker count |
| "Multiple consumers preserve FIFO completion order" | Parallel processing, retries, and ACKs can reorder completion |
| "Two different services listening to one queue both get every event" | Competing consumers: messages are split; use two queues/bindings for fan-out |
| "AUTO ACK means broker auto-ack on delivery" | Spring AUTO means the container ACKs after handler success |
| "Publisher confirm guarantees the listener finished processing" | Publisher confirm is not consumer ACK |
| "SMLC and DMLC use thread pools the same way" | SMLC uses worker handoff; DMLC runs callbacks on client dispatch threads |
| "DMLC cannot change concurrency at runtime" | `setConsumersPerQueue` adjusts consumer registrations while running |
| "Adding consumers fixes poison messages" | Requires bounded retries, DLQ, validation, and idempotency |

## 16. Hands-On Labs with Measurable Results

**Setup:** Local/test RabbitMQ, Spring Boot with `spring-rabbit`, and exchange/queues as in section 6. Enable **one of the two profiles** `smlc-demo` or `dmlc-demo` per measurement run; enable `local` to declare resources. Drain old messages or use fresh queues before each comparison.

### Lab A — Identifying the Meaning of the Three Parameters

1. Use SMLC with `concurrentConsumers=2`, `maxConcurrentConsumers=6`, and one queue.
2. Observe consumer count at startup.
3. Send a short burst and record whether it hits 6; explain via timing triggers.
4. Send sustained load long enough, measure when consumers scale up, then pause publishing to observe scale-down.
5. Set max = min = 3 and verify it no longer scales with load.
6. Switch to DMLC `consumersPerQueue=3`; confirm there is no SMLC min/max scaling.

**Criterion:** clearly describe min, max, and per-queue without interpreting max as consumers created immediately.

### Lab B — Multiple Queues in One Container

1. Provision `jobs.fast.q`, `jobs.slow.q`, and their bindings.
2. Run fixed SMLC `concurrentConsumers=2` and observe threads/channels/consumer tags.
3. Run DMLC `consumersPerQueue=2` on both queues and observe consumer tags and channels.
4. Add a third queue to the config in a disposable environment.
5. Predict and verify the difference: DMLC adds two more consumers/channels; SMLC does not double worker threads.
6. Note how RabbitMQ Management UI can display a consumer tag count different from worker count.

**Criterion:** accurately calculate total workers, consumer registrations, and channels for Q queues.

### Lab C — Prefetch and Downstream Bottleneck

1. Send 500 jobs with simulated 200 ms processing time.
2. Set SMLC to 1 consumer, prefetch 1; measure throughput and latency.
3. Raise to 4 consumers, keeping prefetch at 1; re-measure.
4. Raise prefetch to 20; observe outstanding/unacked and memory.
5. Simulate a downstream service limited to 10 requests/s; observe retries/timeouts when raising concurrency further.
6. Choose an appropriate concurrency from data rather than treating max 6 as a target.

**Criterion:** explain why queue depth is not the sole reason to add consumers.

### Lab D — Annotation Override and Misconfiguration

1. Set SMLC factory to `2–6` and annotation `concurrency="4"`.
2. Verify the endpoint runs fixed at 4.
3. Change annotation to `"1-3"`; observe the updated min/max range.
4. On DMLC, use `concurrency="2"`; verify 2 consumers/queue.
5. Try `"2-6"` on DMLC **in tests only**, observe the configuration error, and restore an integer.
6. Check whether a manually created Java factory applies Spring Boot's YAML settings.

**Criterion:** know precedence and how annotation meaning depends on container type.

### Lab E — Retry, DLQ, and Idempotency When Scaling Consumers

1. Use the lab queue with DLX/DLQ from section 6.
2. Send valid jobs and one intentionally failing business job.
3. Configure bounded retry and reject without requeue; observe the failed job arriving in `jobs.failed.q`.
4. Increase concurrency, simulate DB timeouts, and observe a retry storm.
5. Kill a consumer after business commit but before ACK in a test environment; verify idempotency when the broker redelivers.
6. Record that publisher confirms, consumer ACKs, and business completion are independent milestones.

**Criterion:** never rely on adding consumers to mask data errors or claim exactly-once.

### Lab F — Multi-Replica Sizing

1. Assume a system with 3 replicas, 4 queues, and DMLC `consumersPerQueue=3`.
2. Calculate total consumer registrations: `3 × 4 × 3 = 36`.
3. With prefetch 20, calculate the simple upper bound of outstanding deliveries: `36 × 20 = 720`.
4. Compare with SMLC min2/max5 across 3 replicas: roughly 6–15 worker threads, with registrations depending on queue count.
5. Assume a DB pool of 10 connections/replica and an API rate limit of 50 req/s; evaluate whether to lower concurrency or split queues.
6. Write a capacity plan table and alerts for when ready/unacked exceeds SLA.

**Criterion:** know to multiply consumers by **queues × replicas** for DMLC and **min/max workers × replicas** for SMLC.

## 17. Production Checklist

Before tuning concurrency:

- **Container:** Are you running SMLC or DMLC? Do you know if `@RabbitListener(concurrency=...)` overrides the factory?
- **Scale:** How many queues does one endpoint listen to? How many replicas and endpoints per instance?
- **Bounds:** Have you calculated min/max worker threads, consumer registrations, and channels?
- **Autoscaling:** For SMLC, do the four active/idle triggers and start/stop intervals fit your traffic pattern?
- **Thread pools:** Does SMLC's `TaskExecutor` or DMLC's RabbitMQ client dispatch executor have enough capacity?
- **Prefetch/ACK:** How many deliveries can be outstanding? Have you verified timeouts, shutdown, redelivery, and manual ACK if used?
- **Downstream:** Can the DB pool, external APIs, CPU, and broker memory/channel limits sustain the projected consumer count?
- **Reliability:** Are bounded retries/backoff, valid DLX/DLQ, idempotency, and transactional outbox in place where needed?
- **Ordering:** Is ordering required per business key? If so, how will scaling concurrency affect it?
- **Observability:** Do you have dashboards for ready/unacked, consumers/channels, processing latency, redeliveries, retries, DLQ, and business completion?
- **Rollout:** Can you dial down consumers on error without losing messages? Have you tested on staging and prepared a rollback runbook?

## 18. Self-Check Questions

1. Does `concurrentConsumers` apply to SMLC or DMLC? Is it a floor or a ceiling?
2. When setting `concurrentConsumers=2` and `maxConcurrentConsumers=6`, are 6 consumers guaranteed at startup?
3. Name all four parameters governing SMLC auto-scaling and their common defaults.
4. Why might SMLC not add consumers even when a queue has a backlog?
5. How many consumer registrations does `consumersPerQueue=3` on DMLC with two queues create?
6. Two queues, SMLC `concurrentConsumers=2`: how many worker threads and how many subscription tags on the broker?
7. Why cannot `@RabbitListener(concurrency="2-6")` be used with DMLC?
8. With 5 replicas, 4 queues, and DMLC `consumersPerQueue=2`, what is the projected total consumer count?
9. Is increasing `prefetch` the same as increasing concurrency? How do they differ?
10. Why is consumer ACK not proof that an external asynchronous side effect has completed?
11. If a listener writes to the DB and the JVM crashes before ACK, what happens and what protection is required?
12. What is the risk of combining pod autoscaling with a high SMLC max?
13. When ordering by `orderId` is required, why might setting concurrency to 1 on one instance still be insufficient?
14. Should you increase `maxConcurrentConsumers` to solve a poison message retrying forever? Why or why not?
15. Does one queue listened to by two services mean each service receives a copy of every message?

## 19. Key Takeaways

**`concurrentConsumers` and `maxConcurrentConsumers` belong to SMLC**: they define a **min-to-max range of worker consumers** and allow the container to adjust slowly over active/idle cycles, gated by start/stop intervals.

**`consumersPerQueue` belongs to DMLC**: it specifies the **number of consumers per queue**, not for the whole container; with multiple queues and multiple replicas, registrations/channels scale multiplicatively. DMLC lacks SMLC's min–max auto-scaling algorithm, though `consumersPerQueue` can be updated at runtime.

Read these settings alongside **prefetch, acknowledgement mode, instance count, thread pools, downstream DB/API capacity, ordering requirements, retries, DLQ, and idempotency**. The goal is not maximizing consumer count, but hitting target throughput and latency **while keeping errors and resources under control**.

### Official References

- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `concurrentConsumers`, `maxConcurrentConsumers`, autoscale triggers, and `consumersPerQueue`.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC/DMLC architecture and trade-offs.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): concurrency, prefetch, batching, and lifecycle attributes.
- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener(concurrency)` and container factory.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): registry, start/stop, and runtime management.
- [Spring AMQP — Threading](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): worker/client executors and performance.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.listener.simple.concurrency`, `max-concurrency`, and `direct.consumers-per-queue`.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): `basic.consume`, prefetch, consumer lifecycle, and priority.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK, publisher confirm, and delivery semantics.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): handling rejected/expired messages via DLX/DLQ.
