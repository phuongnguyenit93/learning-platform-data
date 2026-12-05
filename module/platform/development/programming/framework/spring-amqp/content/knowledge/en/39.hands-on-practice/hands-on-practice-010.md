# Measuring the Impact of Prefetch, Concurrency, and Batching

## 1. Practice Scenario: Workers Connected to RabbitMQ Yet Processing Slowly

In the **Hands-On Practice** chapter of **SPRING_AMQP**, we deploy a group of workers processing `OrderExportRequested` events. A producer uses `RabbitTemplate` to publish messages to an exchange, a binding routes them into **one work queue**, and multiple `@RabbitListener` consumers compete for work. Workers ACK only after finishing; on failures, the system must retry and dead-letter safely.

Suppose the queue shows `Ready=80,000`, `Unacked=250`, yet throughput is only 100 messages/second. Three tuning knobs are commonly suggested:

- Increase **prefetch** so the broker pushes more messages before receiving ACKs.
- Increase **concurrency** to run more consumers in parallel.
- Enable **batching** to group ACKs or pass a list of messages into a single listener call.

Each knob alters **a different part** of the pipeline. Holding more messages in the JVM does not mean processing more messages; batching 20 messages into one Java call does not automatically make 20 database transactions faster; and adding consumers can saturate the connection pool.

```mermaid
flowchart LR
    P["RabbitTemplate publisher"] --> E["Direct exchange"]
    E -->|"binding"| Q["lab.jobs.q"]
    Q -->|"prefetch: unacked deliveries"| C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer N"]
    C1 --> H["Handler / batch listener"]
    C2 --> H
    C3 --> H
    H --> DB[("DB / external dependency")]
    H -. "ACK after processing" .-> Q
    Q -. "reject, if DLX configured" .-> DLQ["Dead-letter queue"]
```

**Lab goal:** reproducibly measure each parameter's effect, recognize when throughput improves vs. when p95 latency or Unacked climbs without helping results, and never sacrifice reliability for prettier benchmark numbers.

After this lesson, you can:

1. Distinguish `prefetchCount`, concurrent consumer count, `batchSize` ACK grouping, **consumer-side batching**, and **producer-side batching**.
2. Spin up an isolated RabbitMQ setup and run experiments via a **one-variable-at-a-time matrix**.
3. Write single-message listeners and `List<String>` batch listeners with `SimpleRabbitListenerContainerFactory`.
4. Measure **messages/s, job completion latency, callback batch size, Ready/Unacked, ack rate, CPU, memory, and downstream pools**.
5. Analyze throughput–fairness–latency–duplicate-delivery trade-offs.
6. Choose configurations grounded in real workloads and define rollback plans when workers or brokers fail.

## 2. Five Concepts to Separate Before Measuring

| Parameter / Mechanism | What It Controls | What It Does **Not** Directly Control |
|---|---|---|
| `prefetchCount` | Credit: max unacked deliveries per consumer under standard RabbitMQ QoS | Number of Java threads executing concurrently |
| `concurrentConsumers` | Number of consumers started on **one SMLC listener container** | Replica count; underlying DB/CPU capacity |
| `batchSize` on SMLC, `AUTO` | Number of messages processed before a batched ACK/commit | Does not necessarily pass `List<?>` to the listener |
| `consumerBatchEnabled=true` + `batchListener=true` | Container gathers **separate messages** to invoke listener with `List<?>` | Does not bulk-insert DB automatically or turn 20 API calls into one request |
| `BatchingRabbitTemplate` | Producer packs multiple logical messages into **one physical AMQP message** | Does not mean the consumer batches independent deliveries |

In RabbitMQ, `basic.qos(prefetch)` in typical usage applies a **per-consumer** limit; `prefetch=0` means **unlimited**, not "receive zero messages". With Simple-style consumer containers, a huge `prefetch` buffers many deliveries in the client and raises Unacked even when only one handler runs.

### 2.1. ACKs in Spring AMQP

With `AcknowledgeMode.AUTO`, the Spring container ACKs **after the listener succeeds**; this differs from RabbitMQ **auto-ack** (which corresponds to `AcknowledgeMode.NONE` in Spring). The lab uses `AUTO` to avoid trading away data safety just for throughput.

When `batchSize > prefetchCount`, Spring AMQP **may automatically raise effective prefetch** to at least `batchSize`. Thus an experiment comparing `prefetch=1,batchSize=50` against `prefetch=1,batchSize=1` **does not hold prefetch constant**. In this lab, we enforce `prefetch >= batchSize` and record the broker's actual prefetch (see *Message Listener Container Configuration* in References).

### 2.2. Choosing SMLC Over DMLC for This Lab

Spring AMQP offers:

- **SimpleMessageListenerContainer (SMLC):** supports `batchSize`, `consumerBatchEnabled`, `concurrentConsumers`, and consumer auto-scaling; fits this lab.
- **DirectMessageListenerContainer (DMLC):** controls concurrency via `consumersPerQueue`, has `messagesPerAck` and `ackTimeout`, yet **does not support consumer-side batching** like SMLC.

Keep **SMLC** across all measurement runs so you do not change the threading model mid-experiment. If you later compare SMLC vs. DMLC, treat it as a **separate experiment**, never mixed into prefetch/concurrency runs.

## 3. Benchmark Design: What to Measure and What to Hold Constant?

Pick two workload groups, because conclusions for short CPU work do not hold for slow I/O jobs:

| Workload | Simulated Behavior | Purpose |
|---|---|---|
| **W1: light processing** | Each message does 1–5 ms of light work or minor computation | Reveal ACK overhead, delivery pipeline, and batching effects |
| **W2: slow I/O** | Each message waits 20–50 ms, or calls a DB/test service with fixed delay | Reveal effects of concurrency, in-flight depth, and downstream capacity |
| **W3: bulk operation** | One real bulk DB write for `List<Job>` instead of N DB calls | Use only after W1/W2 to measure **real bulk APIs**, distinct from consumer batching |

`Thread.sleep` in W2 **simulates I/O wait**; it exerts neither CPU load nor database contention. W2 results only demonstrate worker-thread wait benefits/limits; test against a real DB before choosing production settings.

### 3.1. Two Benchmark Modes Never to Conflate

**A. Drain benchmark:** pre-load N messages into the queue while listeners are stopped, verify broker confirms, then start consumers and start the timer. This measures **backlog drain speed**, not publisher throughput or queue waiting time from HTTP arrival.

**B. Steady-state benchmark:** consumers run first while the producer sends at a controlled rate (e.g., 100 msg/s) for several minutes. Measures **end-to-end latency**, Ready/Unacked, message age, ack rate, and stability near capacity.

The lab provides runnable code illustrating Mode A for fair comparisons. Mode B includes extension guidance and a separate recording template because end-to-end latency needs stricter clock sync, rate pacing, and warm-ups.

### 3.2. Variables to Hold Constant

Keep constant across runs: RabbitMQ version, queue type, durability, routing, message size, total N, simulated latency, JVM heap/CPU, replica count, network, publisher confirm policy, ACK mode, retry policy, DB quota, and runtime/CI host.

Never run scenarios concurrently against the **same queue**. For each run, use a **fresh broker/container** or isolated queue/exchange/vhost, stop old listeners, and clean up data. Never purge/delete shared queues in production.

## 4. Preparing the Lab Environment

Recommended setup:

- Java **17+**, Maven, compatible Spring Boot/Spring AMQP (e.g., Spring Boot 3.5 + Spring AMQP 3.2; if using Boot 4.x, check matching APIs/packaging).
- `spring-boot-starter-amqp` for `RabbitTemplate`, `@RabbitListener`, and `SimpleRabbitListenerContainerFactory`.
- Spring Boot Actuator/Micrometer for metrics; RabbitMQ Management UI/Prometheus for Ready/Unacked/ack rates.
- Docker or Testcontainers to run an **isolated** broker. No other modules or production configs are required.

### 4.1. Running a Dedicated Lab RabbitMQ

In a dedicated lab terminal:

```bash
docker run --rm --detach \
  --name amqp-prefetch-lab \
  --publish 5672:5672 \
  --publish 15672:15672 \
  --env RABBITMQ_DEFAULT_USER=lab \
  --env RABBITMQ_DEFAULT_PASS=lab-local-only \
  rabbitmq:4.1-management

# UI: http://localhost:15672
# Local lab credentials only; NEVER use this password outside a test machine.
```

After each run needing a pristine broker, stop and recreate the container (or let Testcontainers create a fresh container):

```bash
docker stop amqp-prefetch-lab
```

The image tag above is an **example**; pin an approved patch/digest for long-term benchmark comparisons. If ports 5672/15672 are busy, remap ports and update Spring Boot accordingly. These sample commands **have not been executed** here.

### 4.2. Minimum Dependencies

In a Maven project using Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

The Java snippets below correspond to **separate class files** in the test app, not a single monolithic file. Place them in your app package with appropriate imports. The lab does not require web endpoints or Spring Data.

### 4.3. `application-lab.yml`

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab-local-only
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

lab:
  total: 2000
  prefetch: 1
  consumers: 1
  batch-size: 1
  consumer-batch: false
  receive-timeout-ms: 200
  batch-receive-timeout-ms: 200
  work-ms: 20
  timeout-seconds: 180
```

Run with profile `lab` **plus** exactly one of `lab-single` or `lab-batch`. `lab.*` properties are custom lab properties, **not** built-in Spring Boot keys; `LabListenerConfig` below reads them.

## 5. Declaring Fixed Topology for Each Measurement Run

We use one direct exchange, one durable queue, and a fixed routing key. Because each run uses a **fresh broker**, queues do not carry leftover messages from prior runs.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LabTopology {
    public static final String EXCHANGE = "lab.jobs.exchange";
    public static final String QUEUE = "lab.jobs.q";
    public static final String ROUTING_KEY = "lab.jobs.run";

    @Bean
    DirectExchange labExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue labQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding labBinding(@Qualifier("labQueue") Queue labQueue,
            @Qualifier("labExchange") DirectExchange labExchange) {
        return BindingBuilder.bind(labQueue)
                .to(labExchange).with(ROUTING_KEY);
    }
}
```

In the initial lab runs, omit producer-created batches and DLX to eliminate confounding variables. In the reliability phase later, we **add DLX/retry** in a fresh topology and test failure handling. Never disable DLQs on production queues just to benchmark.

`RabbitAdmin` auto-declares topology upon connecting when permissions allow; below we explicitly call `RabbitAdmin.initialize()` so exchange/queue/binding exist **before publishing**.

## 6. Container Factory: Controlling Exactly Three Variables

`SimpleRabbitListenerContainerFactory` sets fixed concurrency, prefetch, ACK mode, and batch settings. The lab config intentionally **disables auto-startup** so the queue can be pre-filled first.

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LabListenerConfig {

    @Bean("labListenerFactory")
    SimpleRabbitListenerContainerFactory labListenerFactory(
            ConnectionFactory connectionFactory,
            @Value("${lab.prefetch:1}") int prefetch,
            @Value("${lab.consumers:1}") int consumers,
            @Value("${lab.batch-size:1}") int batchSize,
            @Value("${lab.consumer-batch:false}") boolean consumerBatch,
            @Value("${lab.receive-timeout-ms:200}") long receiveMs,
            @Value("${lab.batch-receive-timeout-ms:200}") long batchReceiveMs) {

        if (prefetch < 1 || consumers < 1 || batchSize < 1
                || prefetch < batchSize) {
            throw new IllegalArgumentException(
                    "Require consumers>=1, prefetch>=batchSize>=1");
        }

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setAutoStartup(false);
        factory.setConcurrentConsumers(consumers);
        factory.setMaxConcurrentConsumers(consumers); // Fixed, not auto-scale.
        factory.setPrefetchCount(prefetch);
        factory.setBatchSize(batchSize);
        factory.setReceiveTimeout(receiveMs);
        factory.setBatchReceiveTimeout(batchReceiveMs);
        factory.setConsumerBatchEnabled(consumerBatch);
        factory.setBatchListener(consumerBatch);
        return factory;
    }
}
```

**Important configuration choices:**

- `setMaxConcurrentConsumers(consumers)` locks the consumer count; dynamic scaling would mix consumer changes between `prefetch=1` and `prefetch=20` runs.
- `batchSize=1,consumerBatch=false` is the baseline: one callback, normal ACK.
- `batchSize=10,consumerBatch=false` tests **SMLC ACK batching**: listener still receives one `String` at a time while ACKs can be grouped.
- `batchSize=10,consumerBatch=true` enables **consumer-side batching**: listener receives `List<String>`. Requires prefetch ≥ 10, and batch delivery does not imply DB batching.
- `setBatchReceiveTimeout` reduces waiting for full batches under light traffic; measure the latency cost of partial batches.
- All runs use `AUTO` ACK. Never use `AcknowledgeMode.NONE` to "boost throughput": that compromises reliability rather than purely tuning performance.

Version note: `batchReceiveTimeout` exists in recent Spring AMQP releases; if an older version lacks it, omit it or check Javadoc for the equivalent mechanism—**never arbitrarily change `receiveTimeout` assuming they are identical**.

## 7. Counting Results per Logical Message

The lab must measure **N unique jobs completed**, not just `N listener invocations`. With consumer-side batching, one callback holds 10 messages; counting callbacks as jobs skews results.

### 7.1. Single-Run Meter with Duplicate Protection

```java
import java.time.Duration;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class LabMeter {
    private final String runId = UUID.randomUUID().toString();
    private final int total;
    private final CountDownLatch completed;
    private final Set<Integer> seen = ConcurrentHashMap.newKeySet();
    private final AtomicInteger duplicates = new AtomicInteger();
    private final AtomicInteger callbacks = new AtomicInteger();
    private final AtomicInteger maxCallbackSize = new AtomicInteger();

    public LabMeter(@Value("${lab.total:2000}") int total) {
        if (total < 1) throw new IllegalArgumentException("lab.total must be > 0");
        this.total = total;
        this.completed = new CountDownLatch(total);
    }

    public String runId() { return runId; }
    public int total() { return total; }
    public int uniqueCompleted() { return seen.size(); }
    public int duplicateCount() { return duplicates.get(); }
    public int callbacks() { return callbacks.get(); }
    public int maxCallbackSize() { return maxCallbackSize.get(); }

    public void callback(int size) {
        callbacks.incrementAndGet();
        maxCallbackSize.accumulateAndGet(size, Math::max);
    }

    public void jobCompleted(String raw) {
        String[] fields = raw.split("\\|", -1);
        if (fields.length != 2 || !runId.equals(fields[0])) {
            throw new IllegalArgumentException("Unexpected run ID");
        }
        int index = Integer.parseInt(fields[1]);
        if (index < 0 || index >= total) {
            throw new IllegalArgumentException("Out-of-range index");
        }
        if (seen.add(index)) {
            completed.countDown();
        } else {
            duplicates.incrementAndGet();
        }
    }

    public boolean await(Duration timeout) throws InterruptedException {
        return completed.await(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

This is an **in-memory meter for a single JVM**, not a production idempotency store. On restart, the meter loses state. In real systems, record duplicates for observability while guarding actual side effects with DB unique constraints/inboxes or idempotency keys.

### 7.2. Simulating Equal Work per Logical Message

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class LabWork {
    private final LabMeter meter;
    private final long workMs;

    public LabWork(LabMeter meter,
                   @Value("${lab.work-ms:20}") long workMs) {
        this.meter = meter;
        this.workMs = workMs;
    }

    public void processOne(String raw) throws InterruptedException {
        // W2 lab: simulates slow I/O, not real CPU load.
        if (workMs > 0) {
            Thread.sleep(workMs);
        }
        meter.jobCompleted(raw);
    }
}
```

With `workMs=20`, a single sequential consumer has an ideal ceiling around `50 jobs/s` before Spring/RabbitMQ overhead. With `workMs=0`, measurements become sensitive to ACKs, scheduling, client buffers, JVM warmup, and framework overhead; increase N and repeat runs to reduce noise.

## 8. Two Mutually Exclusive Listeners via Profiles

**Enable only one of these two profiles** per run. Both use the **same queue and listener ID** as interchangeable alternatives—never activate both in the same context.

### 8.1. Single-Message Listener

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("lab-single")
public class LabSingleListener {
    private final LabWork work;
    private final LabMeter meter;

    public LabSingleListener(LabWork work, LabMeter meter) {
        this.work = work;
        this.meter = meter;
    }

    @RabbitListener(
            id = "labConsumer",
            queues = LabTopology.QUEUE,
            containerFactory = "labListenerFactory")
    public void onMessage(String body) throws InterruptedException {
        meter.callback(1);
        work.processOne(body);
    }
}
```

### 8.2. List Listener via Consumer-Side Batching

```java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("lab-batch")
public class LabBatchListener {
    private final LabWork work;
    private final LabMeter meter;

    public LabBatchListener(LabWork work, LabMeter meter) {
        this.work = work;
        this.meter = meter;
    }

    @RabbitListener(
            id = "labConsumer",
            queues = LabTopology.QUEUE,
            containerFactory = "labListenerFactory")
    public void onMessages(List<String> bodies)
            throws InterruptedException {
        meter.callback(bodies.size());
        for (String raw : bodies) {
            work.processOne(raw);
        }
    }
}
```

In this lab, the batch listener **still processes each logical message sequentially**, sleeping `workMs` per item. Do not expect consumer batching to turn 10 × 20 ms into 20 ms. To measure **bulk JDBC insert** gains, replace the loop with a real bulk operation and verify transaction/idempotency behavior.

With `consumerBatchEnabled=true` and `batchListener=true`, the container groups separate messages up to `batchSize`. If the producer already created physical batches, the total **logical messages** delivered to the listener can **exceed `batchSize`** after de-batching; therefore keep **producer batching off** in baseline runs.

## 9. Runner: Pre-Fill Queue, Confirm Publishes, Then Time the Drain

The runner uses `RabbitAdmin` to declare topology, `RabbitTemplate` to enqueue N messages, and `CorrelationData` to await publisher confirms; only afterward does it start the listener via `RabbitListenerEndpointRegistry`.

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("lab")
public class LabRunner implements ApplicationRunner {
    private final RabbitAdmin admin;
    private final RabbitTemplate publisher;
    private final RabbitListenerEndpointRegistry registry;
    private final LabMeter meter;
    private final long deadlineSeconds;

    public LabRunner(RabbitAdmin admin, RabbitTemplate publisher,
            RabbitListenerEndpointRegistry registry,
            LabMeter meter,
            @Value("${lab.timeout-seconds:180}") long deadlineSeconds) {
        this.admin = admin;
        this.publisher = publisher;
        this.registry = registry;
        this.meter = meter;
        this.deadlineSeconds = deadlineSeconds;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        admin.initialize(); // Ensure queue/binding are declared.
        MessageListenerContainer listener =
                registry.getListenerContainer("labConsumer");
        if (listener == null || listener.isRunning()) {
            throw new IllegalStateException(
                    "Enable exactly one lab-single/lab-batch profile");
        }

        List<CorrelationData> pending = new ArrayList<>();
        for (int i = 0; i < meter.total(); i++) {
            String messageId = meter.runId() + "-" + i;
            CorrelationData cd = new CorrelationData(messageId);
            pending.add(cd);
            publisher.convertAndSend(
                    LabTopology.EXCHANGE, LabTopology.ROUTING_KEY,
                    meter.runId() + "|" + i, cd);
        }

        // Exclude publisher duration from consumer measurements.
        for (CorrelationData cd : pending) {
            var confirm = cd.getFuture().get(30, TimeUnit.SECONDS);
            if (!confirm.isAck() || cd.getReturned() != null) {
                throw new IllegalStateException("Publish not confirmed");
            }
        }

        long started = System.nanoTime();
        boolean finished;
        try {
            listener.start();
            finished = meter.await(Duration.ofSeconds(deadlineSeconds));
        } finally {
            listener.stop(); // Stop the lab-owned container cleanly.
        }
        double seconds = (System.nanoTime() - started) / 1_000_000_000.0;
        System.out.printf(Locale.ROOT,
            "LAB_RESULT runId=%s total=%d completed=%d duplicates=%d " +
            "callbacks=%d maxCallbackSize=%d seconds=%.3f throughput=%.2f%n",
            meter.runId(), meter.total(), meter.uniqueCompleted(),
            meter.duplicateCount(), meter.callbacks(),
            meter.maxCallbackSize(), seconds,
            meter.uniqueCompleted() / Math.max(seconds, 0.000001));

        if (!finished || meter.uniqueCompleted() != meter.total()) {
            throw new IllegalStateException("Test deadline/data mismatch");
        }
    }
}
```

**Interpreting results:** `LAB_RESULT.throughput` measures from `start()` until **the handler completes N logical messages**; it includes initial consumer startup overhead on the first run. It is **not** "ACK throughput" and excludes queue wait before `start()`. In batch mode, `LabMeter.jobCompleted` counts items before `onMessages` returns, so the final batch ACK happens slightly after the timer stops. To verify all deliveries settled, check **broker Unacked returning to 0 / ack rate and durable DB effects** before concluding.

For stricter comparisons, separate a warm-up phase, wait until consumers are `active`, and then time a steady-state window. This runner is a **learning harness** for drain tests, not a replacement for production load testing.

### 9.1. Running Each Trial

Example command with the Maven Spring Boot plugin; adjust project/binary paths for your environment:

```bash
# Baseline: 1 consumer, prefetch 1, no batching, 20 ms/job.
./mvnw spring-boot:run \
  -Dspring-boot.run.arguments="--spring.profiles.active=lab,lab-single --lab.prefetch=1 --lab.consumers=1 --lab.batch-size=1 --lab.consumer-batch=false --lab.work-ms=20"
```

On Windows, use `mvnw.cmd` and shell-appropriate quoting. After recording results, **stop the app, reset a clean broker, and start the next trial**. When using Spring TestContext, beware context caching: factories/consumers might not reinitialize just because test properties changed.

### 9.2. Inspecting the Queue via the Management HTTP API

Using the lab credentials created earlier:

```bash
curl --user lab:lab-local-only \
  http://localhost:15672/api/queues/%2F/lab.jobs.q
```

In the JSON response, inspect `messages_ready`, `messages_unacknowledged`, `consumers`, and `message_stats.ack_details.rate` (when available). Never put real credentials into shell history, CI logs, or URLs; this uses temporary local lab credentials only.

**Pre-start check:** before starting the listener, the queue holds ~N Ready messages, `Unacked=0`, and 0 consumers; once started, consumer count equals `lab.consumers` and `Unacked` climbs toward the prefetch limit under load.

## 10. Experiment Matrix: Change One Variable per Run

Keep `total=2000`, workload `20 ms/job`, and fixed broker/CPU; run each combination on a clean broker/queue at least **three times** (preferably five) after a warm-up.

| Run | Prefetch | Consumers | `batchSize` | `consumerBatch` | Profile | Hypothesis |
|---|---:|---:|---:|---|---|---|
| B0 baseline | 1 | 1 | 1 | false | lab-single | ~50 jobs/s with 20ms sleep and low overhead |
| P1 | 10 | 1 | 1 | false | lab-single | May cut round-trip idle time without adding processing threads |
| P2 | 50 | 1 | 1 | false | lab-single | Unacked climbs; throughput does not necessarily increase |
| P3 | 250 | 1 | 1 | false | lab-single | Can buffer large payloads in JVM memory |
| C1 | 1 | 2 | 1 | false | lab-single | Ideally near 2× when I/O waits are independent |
| C2 | 1 | 4 | 1 | false | lab-single | Climbs if downstream still has capacity |
| C3 | 1 | 8 | 1 | false | lab-single | May plateau or drop due to contention |
| A1 | 10 | 1 | 10 | false | lab-single | Grouped ACKs; listener still gets 1 message/call |
| A2 | 50 | 1 | 50 | false | lab-single | Fewer ACKs; larger redelivery wave on crash |
| L1 | 10 | 1 | 10 | true | lab-batch | One callback receives multiple logical messages |
| L2 | 50 | 1 | 50 | true | lab-batch | Fewer callbacks, yet longer wait before batch ACK |
| L3 | 10 | 4 | 10 | true | lab-batch | Combines batching and parallel consumers; check p95 |

The **~50 jobs/s** figure for B0 is a **theoretical estimate** (`1 / 0.02s`), not an observed benchmark. All other runs have **no preset numbers**; learners must measure them.

For fair comparisons:

- When comparing **prefetch** P1–P3, keep `concurrency=1, batchSize=1`.
- When comparing **concurrency** C1–C3, keep `prefetch=1, batchSize=1`.
- When comparing **ACK batching**, hold `prefetch=10` for both a baseline B' and A1, changing **only** `batchSize=1 → 10`; B0 in the table has `prefetch=1`, so do **not** use B0 directly as A1's control.
- When comparing **consumer-side batching**, compare A1 vs. L1: same prefetch, consumers, and `batchSize`, changing only `consumerBatch=false → true` and the listener profile (required by the API).
- When comparing **combined changes**, compare L3 against proper controls rather than claiming "batching gave 4×" when concurrency also increased 4×.

## 11. Experiment A: What Does Prefetch Change?

### 11.1. Execution Steps

1. Run B0, then P1, P2, P3 on a clean broker.
2. While running, sample `Ready`, `Unacked`, consumer count, and ack rate every 1–5 seconds.
3. Record `LAB_RESULT` after N jobs finish, and check whether Unacked drains to zero.
4. Capture CPU/RSS heap, GC pauses, and listener latency.

### 11.2. How to Reason About It

With one consumer, `prefetch=1` creates a **deliver–ACK–deliver** cadence; raising to 10 hides network round-trip gaps. Yet when `Thread.sleep(20ms)` dominates total time, the gain may be small.

```text
P=1    → typically Unacked ≤ 1
P=10   → typically Unacked ≤ 10
P=250  → Unacked can reach 250 while still only one handler runs
```

These numbers are **typical upper bounds**, not guarantees that the broker always fills the full credit. With large payloads, backlogs, or multiple queues/channels, effective buffering differs.

**Key takeaway:** if Unacked climbs from 1 to 250 while throughput stays flat, raising prefetch **did not fix the processing bottleneck**. Buffering huge payloads in heap can even degrade performance via GC pressure.

### 11.3. Dispatch Fairness

With multiple consumers running at different speeds, a high prefetch lets a slow consumer "hoard" buffered messages while fast consumers sit idle. Extension experiment: worker A simulates `sleep(200ms)` and worker B `sleep(5ms)` on the same queue; count jobs completed per worker at `prefetch=1` vs. `prefetch=100`.

RabbitMQ **does not guarantee a 50/50 split**, so focus on **throughput, wait time, and skew**, rather than asserting each consumer gets exactly N/2.

## 12. Experiment B: How Far Does Concurrency Help?

SMLC `concurrency` spawns additional consumers listening on the same queue. For a 20 ms wait workload with no external bottleneck, ideal throughput scales nearly linearly until CPU, scheduler, broker, or JVM limits hit:

```text
1 consumer  × ~50 jobs/s ideal = ~50 jobs/s
2 consumers × ~50 jobs/s ideal = ~100 jobs/s
4 consumers × ~50 jobs/s ideal = ~200 jobs/s
8 consumers × ~50 jobs/s ideal = ~400 jobs/s
```

These are **ideal estimates for simulated wait**, not measured lab data. Against a real 4-connection DB pool or CPU-bound work, 8 consumers may yield zero gain.

### 12.1. Result Recording Table

| Consumers | Measured Throughput (jobs/s) | Speedup vs. C1 | CPU (%) | DB Pool Pending | Ack Rate | Notes |
|---:|---:|---:|---:|---:|---:|---|
| 1 | _fill after measuring_ | 1.00× | — | — | — | |
| 2 | — | — | — | — | — | |
| 4 | — | — | — | — | — | |
| 8 | — | — | — | — | — | |

A setting offering 5% higher throughput while spiking CPU/DB pool saturation is usually **not worth choosing** for production. Budget resources, p95 latency, and retries instead of chasing peak msg/s at all costs.

### 12.2. Horizontal Scaling vs. Consumers per Pod

For example, `3 replicas × concurrency=4 = 12 consumers`. Compared to `1 replica × concurrency=12`, total consumers match yet pod counts, CPU limits, connections/channels, locality, and failover blast radius differ. Benchmarks must **record both replica count and consumers per replica**. Never leave SMLC auto-scaling silently active across runs.

## 13. Experiment C: Three Types of Batching and Fair Comparisons

### 13.1. ACK Batching: Listener Signature Unchanged

With SMLC, `batchSize=10,consumerBatchEnabled=false` still invokes:

```java
@RabbitListener(queues = LabTopology.QUEUE,
        containerFactory = "labListenerFactory")
public void onMessage(String body) {
    // One logical message per invocation.
}
```

The container tries to process up to 10 messages before sending a grouped ACK (or fewer on timeout); it **does not** pass `List<String>` to the listener. Experiments A1/A2 measure reduced ACK traffic to the broker, not bulk business processing.

**Trade-off:** if a consumer dies holding processed-yet-unacked messages, the broker redelivers **more messages** on reconnect. `eventId` and idempotent business effects are mandatory.

### 13.2. Consumer-Side Batching: Callback Receives `List`

With `consumerBatchEnabled=true` on the factory:

```java
@RabbitListener(queues = LabTopology.QUEUE,
        containerFactory = "labListenerFactory")
public void onMessages(List<String> items) {
    // List may be a partial batch.
}
```

The container collects messages up to `batchSize` or until timeout. Under low traffic, a batch of 10 may fire with only 2–3 items, adding **batch-collection wait time**. Measure:

- `callbacks` and `maxCallbackSize`;
- **batch size distribution** (add a histogram, not just max);
- time from enqueue until handler starts;
- time from handler start until all logical messages in the batch finish.

**Failure risk:** if the listener processes 9 messages and throws on the 10th, the first 9 may already have side effects while the whole delivery/batch remains unacked. This **cannot be treated as independent per-message processing**. Use idempotent handling, suitable transactions, or explicit batch splitting and error policies.

### 13.3. Producer-Side Batching: One Physical Message Holds Multiple Logical Messages

Spring AMQP offers `BatchingRabbitTemplate` and `SimpleBatchingStrategy`. The producer buffers payloads and flushes only when batch size, buffer limit, or timeout hits:

```java
// Conceptual pattern; configure matching scheduler and connection factory:
var strategy = new SimpleBatchingStrategy(
        100,         // batchSize: max 100 logical messages
        1024 * 1024, // bufferLimit: 1 MiB
        1000L);      // timeout: 1 second
// new BatchingRabbitTemplate(connectionFactory, strategy, taskScheduler);
```

This batch travels as **one physical AMQP message** carrying header `springBatchFormat=lengthHeader4`; Spring AMQP listener containers de-batch it automatically. It is completely distinct from consumer-side batching (which groups N physical deliveries).

**Important consequences:**

1. Messages sitting in the producer buffer **have not reached the broker** and can be lost on a process crash. Publisher confirms apply only once the physical batch publishes.
2. `prefetch=1` now buffers **one physical batch containing many logical messages**; do not compare directly with single-message `prefetch=1`.
3. One invalid item inside a producer-created batch can cause **the entire physical batch to be rejected/redelivered**, increasing duplicate work.
4. When consumer-side batching is also enabled, the logical count in `List<?>` **can exceed `batchSize`**; count physical and logical messages separately.

Therefore **leave producer batching off in the baseline**. Add a P-batch round only after collecting P/C/L results and defining criteria for data loss, publish latency, and message size.

### 13.4. Comparison Table to Avoid Misreading Results

| Mechanism | Physical AMQP Messages | Listener Invocations | Primary Risk |
|---|---|---|---|
| No batching | N | ~N with single-message listener | N callbacks/ACKs depending on config |
| ACK batching `batchSize=10` | N | ~N | Delayed ACK; larger redeliveries |
| Consumer-side batching `batchSize=10` | N | ~N/10 when batches fill | Collection wait; partial-batch failure |
| Producer-side batch 10 | ~N/10 | Depends on listener de-batching and mode | Producer buffer loss; whole physical batch rejected |

Counts in this table are **approximate**, ignoring partial batches, timeouts, recovery, retries, and multi-item physical batches.

## 14. Proper Statistics: Throughput, Latency, and Resources

### 14.1. Throughput Formula

For a drain benchmark:

\[
\text{throughput} = \frac{\text{unique logical jobs completed}}{\text{elapsedSeconds}}
\]

As a **hypothetical example**, completing 2,000 jobs in 20 seconds gives 100 jobs/s. Do not mistake this example for a measured lab result.

### 14.2. Speedup and Efficiency

\[
\text{speedup}(N) = \frac{T_1}{T_N}
\]

\[
\text{efficiency}(N) = \frac{\text{speedup}(N)}{N}
\]

Where `N` is consumer count, `T_1` is baseline time with 1 consumer, and `T_N` is time with N consumers on **the same workload**. If 4 consumers run only 2× faster, efficiency is 50%; investigate saturation or overhead.

### 14.3. Latency Cannot Be Inferred from Throughput

Separate at least three latency metrics:

- **Queue wait:** from when the broker receives a message until the listener begins processing.
- **Handler duration:** from when the handler starts until business work finishes.
- **End-to-end completion latency:** from when the request/job is accepted until durable `COMPLETED` state is reached.

In a drain benchmark, the last message incurs huge queue wait because the entire backlog was preloaded; p95 completion latency reflects that test design. In a steady-state benchmark, publish at a fixed arrival rate to evaluate latency under normal load.

When comparing timestamps across **multiple JVMs**, synchronize clocks or use a shared time source. `System.nanoTime()` measures **durations inside one JVM only**, never directly across producer and consumer JVMs.

### 14.4. Percentiles: Capture the Full Distribution

Never report averages alone. Record:

| Metric | Why It Matters |
|---|---|
| `completed/s` | True completion capacity, not merely delivery rate |
| `p50/p95/p99 handler duration` | Catches tail latency and slow jobs |
| `p95/p99 end-to-end latency` | Directly impacts SLOs |
| `messages_ready/unacked` | Shows backlog and outstanding credit |
| `ack rate` and `redelivery rate` | Verifies ACK efficiency and reliability |
| `active consumers`, effective `prefetch` | Confirms tuning parameters actually took effect |
| `CPU/RSS/GC/threads` | Balances throughput against resource cost |
| `DB pool active/pending` | Spots bottlenecks shifting to the DB |
| `batch callback size histogram` | Separates full batches from partial batches |
| `DLQ depth/retry count` | Ensures throughput wasn't boosted by dropping errors |

Micrometer `Timer` can record handler duration by queue alias and mode (single/batch), but **never use `runId`, `messageId`, or payloads as metric tags** due to cardinality explosion and data leakage.

### 14.5. Never Extrapolate from One Sample

Run a **warm-up**, take at least three trials per configuration, and report median, p95, and spread. Randomize run order to prevent machine/GC/network drift from biasing results. Keep byte size, total N, durability/persistence, and publish-confirm rules identical across workloads.

## 15. Post-Measurement Troubleshooting Patterns

### 15.1. Prefetch Rises, Unacked Rises, Throughput Stays Flat

The handler or DB is likely the bottleneck. Prefetch only enlarges the in-flight buffer. Keep prefetch just high enough to avoid delivery starvation; inspect heap, GC, and fast/slow worker fairness.

### 15.2. Concurrency Rises Yet Throughput Starts Dropping

Check DB pool pending waits, lock contention, CPU throttling, connection/channel counts, and GC. If 8 consumers fight over 4 DB connections, wait times pile up across prefetched deliveries and p95 climbs; lower concurrency or scale downstream capacity carefully.

### 15.3. Consumer Batching Cuts Callbacks Yet Latency Worsens

Under low traffic, the container waits for full batches or timeout. Larger batches cut per-call overhead while delaying the first message; try a smaller `batchSize` and shorter `batchReceiveTimeout`, or enable batching only during peak traffic.

### 15.4. ACK Batching Lowers Ack Rate with Little Throughput Gain

Lower ack rate is **expected** when ACKs are grouped; do not mistake fewer ACK/s for a stalled consumer. Track `logical completed/s` alongside Unacked/ready trends. Meanwhile, crashes may redeliver more already-processed jobs.

### 15.5. `Batch=50` Runs Fast on Dummy Data Yet Fails on Real DB

The JDBC driver/DB may not optimize bulk operations, a statement batch may roll back atomically on one bad row, or transactions may hold locks too long. Distinguish **calling a listener with a `List`** from **true bulk I/O**, then measure transaction commit times and partial-failure impact.

## 16. Failure Testing: Performance Must Never Cost Reliability

After picking a few high-throughput candidates, run fault injection on an **isolated test broker**:

| Scenario | Action | What to Verify |
|---|---|---|
| Consumer dies before ACK | Kill JVM / drop connection while `Unacked > 0` | Broker redelivers; handler is idempotent |
| Handler throws mid-batch | Throw on item 7 of 10 | Every job ends in accurate state; no duplicate side effects |
| Publisher confirm timeout | Drop connection after publish | Retries never mint new job IDs |
| Broker restart | Restart lab broker holding durable queues/messages | Recovery, topology, and data consistency |
| DB pool overload | Size pool smaller than consumer count | No hot retry loops; bounded latency/SLO degradation |
| DLQ unavailable | Configure DLX in test then block destination | Never assume every rejected message is safely preserved |
| Rolling shutdown | Stop a replica holding prefetched deliveries | Unacked redeliveries apply once at the business layer |

### 16.1. Adding DLX for the Reliability Round

In a fresh test setup, declare:

```java
Queue reliableQueue = QueueBuilder.durable("lab.reliable.q")
        .deadLetterExchange("lab.reliable.dlx")
        .deadLetterRoutingKey("failed")
        .build();
```

You must **also declare `lab.reliable.dlx`, the DLQ, and the `failed` binding**; queue arguments alone do not deliver messages to a DLQ. To test retries, configure Spring Retry with bounded `maxAttempts` and an appropriate recoverer. If a recoverer merely logs and swallows exceptions, the container ACKs failed messages instead of dead-lettering them. With quorum queues, `delivery-limit` is broker-enforced and **distinct** from Spring Retry invocations.

**Especially with batching:** ACKs for multiple logical messages can share one physical message/batch; one failure can replay multiple logical jobs. `eventId`, transactions, and idempotency become even more critical.

### 16.2. Complete "Pass" Criteria

Do not stop at `LAB_RESULT completed=N`. A reliability pass also verifies:

1. N unique jobs completed in a **durable DB or sink** (not solely an in-memory counter).
2. All messages settled with no unexpected stuck Unacked/Ready backlog.
3. Zero duplicate business side effects across restarts/retries, even if total listener invocations exceed N.
4. Permanent-failure messages are classified and routed to the DLQ per contract.
5. Publisher confirms/returns and outbox states reconcile cleanly.

## 17. Lab Results Report Template

Record environment metadata and **actually measured** numbers—never fabricate numbers in a report:

```text
SPRING AMQP CONSUMER PERFORMANCE LAB
RabbitMQ image/version  : ______________________
Spring Boot/AMQP        : ______________________
JDK/CPU/RAM/limits      : ______________________
Queue type              : ______________________
Payload size / encoding : ______________________
Workload W1/W2/W3       : ______________________
Test mode               : drain / steady-state
N logical jobs          : ______________________
Producer confirms       : enabled / disabled
Warm-up and repetitions : ______________________
ACK mode / retry policy : ______________________

Trial    Prefetch  Consumers  BatchSize  ConsumerBatch  Median msg/s  p95 ms
B0       1         1          1         false          ______        ______
P1       10        1          1         false          ______        ______
P2       50        1          1         false          ______        ______
C1       1         2          1         false          ______        ______
A1       10        1          10        false          ______        ______
L1       10        1          10        true           ______        ______

Chosen configuration:
  prefetch = _____
  consumers per replica = _____
  replicas = _____
  batchSize = _____
  consumerBatchEnabled = _____

Reasoning:
  Throughput advantage : ______________________
  p95/p99 latency      : ______________________
  CPU/DB/RSS            : ______________________
  Ready/Unacked trend   : ______________________
  Failure/retry outcome : ______________________
  Rollback threshold    : ______________________
```

### 17.1. Finalizing Configuration

Pick a "best" configuration only when it simultaneously satisfies:

- Throughput meets peak load with headroom.
- p95/p99 end-to-end latency and queue age meet SLOs.
- CPU, heap, connection pools, and broker resources stay within safe bounds.
- Fault injection shows no surge in retries, DLQ depth, or duplicate side effects.
- A rollback path exists for `prefetch`, `concurrency`, and `batchSize` without deleting queues or losing messages.

There is no magic `prefetch=100,concurrency=8,batch=50` preset that fits every service. What transfers everywhere is **the measurement methodology and decision criteria**.

## 18. Common Mistakes During the Lab

| Mistake | Wrong Conclusion / Impact | Fix |
|---|---|---|
| Comparing P=1/batch=1 vs. P=1/batch=50 | SMLC may silently raise effective prefetch to 50 | Always enforce `prefetch >= batchSize`; inspect broker prefetch |
| Leaving consumer auto-scale on during prefetch tests | Concurrency shifts unexpectedly | Lock `min == max` consumers |
| Counting method calls instead of logical messages | Batch of 10 counted as 1 job | `LabMeter` counts unique message IDs |
| Reusing a queue with leftover messages | Old data skews throughput/counts | Fresh broker/queue per run |
| Timing publisher + consumer together as consumer throughput | Includes publish time in latency | Separate drain and steady-state tests |
| Using `Thread.sleep` only and assuming DB scales identically | Simulation lacks real lock/pool contention | Add real DB workloads and monitor pool wait |
| Assuming `batchSize` always equals `List` size | ACK batching differs from consumer batching | Check `consumerBatchEnabled` and listener profile |
| Sending producer batches and counting physical instead of logical | Misstates true job throughput | Track both layers and verify de-batching |
| Setting `prefetch=0` to "disable prefetch" | Grants unlimited credit and risks OOM | Use `1` to limit to one delivery |
| Switching to `NONE` for higher benchmarks | Trades away message durability | Keep ACK mode consistent |
| Measuring a single run only | GC/JIT/network jitter skews conclusions | Warm up, repeat runs, use median and p95 |
| Not checking broker ACKs after meter hits N | Meter finishes before final ACK arrives | Verify Unacked/ack rate and durable sink |
| Assuming one bad item in a batch retries only that item | Can requeue the whole batch/physical delivery | Design idempotency and test partial failures |
| Switching to DMLC mid-experiment | Changes both threading and batching capabilities | Stick to SMLC; compare DMLC separately |
| Raising concurrency past DB pool size | Throughput plateaus and timeouts climb | Tune downstream pools together with budget |

## 19. Extension Questions and Exercises

1. Explain in words why `prefetch=50` with `concurrency=1` does not mean 50 Java handlers run concurrently.
2. With `concurrency=4,prefetch=10`, roughly how high can Unacked climb when backlog exists and no ACKs have returned yet?
3. Why does comparing `prefetch=1,batchSize=1` against `prefetch=1,batchSize=20` fail to isolate batching's effect?
4. How do `batchSize=20` with `consumerBatchEnabled=false` vs. `true` differ in `@RabbitListener` method signatures?
5. If a batch listener receives 4 messages when `batchSize=10`, what causes partial batches?
6. Under W2 with 20 ms sleep, roughly how many jobs/sec can 4 consumers complete ideally? What causes measured throughput to fall short?
7. Design a steady-state test at arrival rates of 50, 100, and 200 msg/s; which timestamps define p95 end-to-end latency?
8. Why is `messages_unacknowledged=250` at `prefetch=250` not automatically an incident?
9. How does a producer-created batch make `prefetch=1` correspond to many logical messages?
10. One item inside a physical batch is rejected: what is the risk to sibling items in that batch?
11. If raising concurrency from 4 to 8 lowers ack rate and spikes DB pool pending waits, which parameter would you adjust first?
12. When should you implement true bulk inserts instead of merely enabling consumer-side batching?
13. Why does `LabMeter.completed=N` not prove RabbitMQ received every ACK?
14. Outline a Testcontainers scenario killing a worker holding 20 Unacked deliveries and verifying idempotent redelivery.
15. Propose a "best" configuration backed by **your own measurements** and explain trade-offs across throughput, p95, memory, DB saturation, and retries.

## 20. Official References

- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, `batchSize`, `consumerBatchEnabled`, `batchReceiveTimeout`, ACKs, and transactions.
- [Spring AMQP — @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html): `setBatchListener`, `List<?>`, partial batches, and `consumerBatchEnabled`.
- [Spring AMQP — Batched Messages / De-batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/de-batching.html): producer-created batches, `springBatchFormat`, and whole-batch error handling.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC vs. DMLC, concurrency, and batching support.
- [Spring AMQP — Sending Messages / Batching](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, buffers, and timeouts.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms-returns.html): meaning of confirms/returns and limits of "published".
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos`, per-consumer prefetch, and effect of value 0.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): sliding Unacked window and ack/redelivery.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue metrics, delivery/ack rates, ready/unacked.
- [Spring Boot — RabbitMQ & AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starters, connection factories, and listener configuration.

**Key Takeaway:** Prefetch controls **outstanding deliveries held per consumer**, concurrency controls **parallel consumer threads**, and batching either **groups ACKs**, **packs deliveries into one callback**, or **packs logical messages into one physical publish**. To tune Spring AMQP effectively, isolate one variable at a time on a clean queue/broker, count **completed logical jobs**, inspect latency and Unacked depth, and verify retry/idempotency under failure. **The best configuration meets SLOs with headroom without eroding reliability—not the one with the largest prefetch or `batchSize`.**
