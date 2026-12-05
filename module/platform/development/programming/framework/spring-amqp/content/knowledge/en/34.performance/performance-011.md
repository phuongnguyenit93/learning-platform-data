# Testing Sustained Load, Burst Load, and Overload Behavior in Spring AMQP

## 1. The Problem to Solve: Fast at Low Load Is Not Enough

In **SPRING_AMQP**, `RabbitTemplate` sends messages to an exchange; queues, bindings, and routing keys govern routing; and `@RabbitListener` receives and processes them, typically combined with publisher confirms, acknowledgements, retries, dead-lettering (DLX/DLQ), and transactions. A system may run smoothly at 20 messages/second yet choke when a marketing campaign generates 2,000 messages/second or when the database suddenly slows down.

Performance testing for messaging systems is not just measuring "how many messages/second can we publish?". It must answer four questions simultaneously:

1. **Sustained / steady load:** does the system sustain steady throughput for tens of minutes or hours without unbounded growth in backlog, memory, or latency?
2. **Burst / spike:** when input rate jumps severalfold briefly, are messages preserved safely and how long does recovery to normal state take?
3. **Overload:** when ingress exceeds processing capacity or RabbitMQ triggers memory/disk alarms, how do producers and consumers respond? Do they bound in-flight work, fail fast, retry with control, and observe unknown publish outcomes?
4. **Reliability:** are any messages lost, do duplicates cause side effects, do tight retry loops form, do DLQs grow, or do completion deadlines breach?

**Lesson goal:** design load profiles, run RabbitMQ PerfTest and Spring AMQP workloads, measure throughput/latency/queue depth/publisher confirms, test flow control and resource alarms, find capacity ceilings, and establish acceptance rules.

> **Principle:** A system that hits high speed by disabling publisher confirms, using auto-ack, or skipping DB transactions **does not satisfy the reliability goals** of the original architecture. Test comparisons must keep critical delivery guarantees intact.

## 2. Three Load Types That Cannot Replace One Another

| Test Type | Load Profile | What It Reveals | Metrics to Watch |
| --- | --- | --- | --- |
| **Sustained / steady** | Steady ingress for 30–120 minutes or longer. | Sustainable capacity, silent backlog creep, long-term bottlenecks. | Confirm rate, ACK rate, p95/p99 latency, ready/unacked, CPU, memory, disk. |
| **Soak / endurance** | Near-production load continuously for many hours. | Connection/channel leaks, heap creep, disk/metric cardinality growth, gradual degradation. | Hourly resource trends, GC, consumer restarts, alarms, queue growth. |
| **Burst / spike** | Rate spikes rapidly then returns to baseline. | Peak absorption, peak ready/unacked, drain time, and tail latency. | Peak depth, confirm latency, end-to-end p99, recovery time. |
| **Overload / stress** | Push load past capacity or intentionally slow downstream. | Backpressure, load shedding, resource alarms, retry storms, behavior under saturation. | Publish failures/timeouts, blocked/flow connections, DLQ, dropped/unknown outcomes. |
| **Recovery after overload** | Drop load or restore broker/DB after congestion. | Does the system self-heal, drain backlog, and avoid duplicate side effects? | Backlog slope, drain time, redeliveries, idempotency, error rate. |

### Load Shapes

```mermaid
flowchart LR
    A["Warm-up"] --> B["Steady 500/s"]
    B --> C["Burst 2,000/s"]
    C --> D["Return to 500/s"]
    D --> E["Measure drain & recovery"]
```

The curve above illustrates the sequence. Real reports must record **achieved rates**: configuring a target rate does not mean the broker actually received that rate if publishers were blocked or errored.

## 3. Capacity and Backlog Model

Let:

- `λ` (lambda): messages actually **entering the queue per second**.
- `μ` (mu): messages **completed/ACKed by consumers per second**.
- `B`: queue depth, i.e., `messages_ready + messages_unacknowledged` for classic/quorum queues.
- `W`: time from queue entry to completion, including waiting and processing.

Under simplified load assuming **zero requeues, TTL expirations, DLX, purges, drops, or no-ack**, backlog changes roughly as:

\[
\frac{\Delta B}{\Delta t}\approx \lambda-\mu.
\]

This is a model for interpreting results, not a complete law for systems with redeliveries and multi-stage retry queues.

### 3.1. Burst-Then-Drain Example

Suppose baseline:

```text
Ingress  = 300 messages/second
Ack      = 500 messages/second (capacity when messages are available)

During a 180-second burst:
Ingress  = 900 messages/second
Ack      = 500 messages/second

Accumulated backlog approximately:
(900 - 500) x 180 = 72,000 messages
```

After the burst, ingress returns to `300/s` while ACK capacity stays `500/s`; net drain rate is roughly `200/s`, so it takes about `72,000 / 200 = 360 seconds` (~**6 minutes**) to return to pre-burst state. If the DB slows and lowers `μ`, recovery takes even longer.

**Two distinct measurements:** "the burst lasted 3 minutes" and "the system returned to normal latency after 6 minutes" both affect user experience. A dashboard showing only publish rate misses the entire second half.

### 3.2. Little's Law and Avoiding Misuse

In **steady state**, using effective throughput and averages over a sufficiently long window:

\[
L = \lambda W
\]

Where `L` is average messages inside a defined system/pipeline segment, `λ` is effective throughput across that segment, and `W` is average residence time inside **that exact same boundary**. The formula **does not** let you take a single `ready` snapshot during a burst and claim `L/λ` equals p99 latency. When queues grow continuously, steady-state balance no longer holds.

### 3.3. Requested Rate vs. Actual Rate

Setting `targetRate=1000/s` in a load generator is just a request. To measure true ingress/throughput, separate:

| Rate | Measurement Source | Meaning |
| --- | --- | --- |
| Offered rate | Load generator | Scheduled publish requests generated. |
| Attempted publish rate | Application | Actual `RabbitTemplate` calls made. |
| Confirmed publish rate | Publisher confirms (ACK/NACK/unknown) | How the broker confirmed publishes. |
| Queue ingress rate | RabbitMQ per-queue stats | Messages actually routed into this queue. |
| Delivered rate | RabbitMQ consumer stats | Deliveries dispatched (may include redeliveries). |
| Acknowledged rate | Broker consumer ACK stats | Deliveries acknowledged. |
| Business completed rate | Application/DB | Events successfully applied in business logic, **deduplicated**. |

A single publish can route to **multiple queues** or **zero queues**. A publisher confirm also does not mean consumers finished; enable publisher returns with `mandatory=true` to spot unroutable messages when needed.

## 4. Lock Down Test Conditions Before Running

RabbitMQ load capacity depends heavily on topology and durability:

| Parameter | Must Record |
| --- | --- |
| Broker | RabbitMQ version, node count, CPU/RAM/disk, container/VM/host, cluster layout. |
| Queue | Classic vs. quorum, queue count, leader placement, replication, durable, DLX, TTL, max-length. |
| Message | p50/p95 size, JSON/Avro/binary, persistent delivery mode, header count. |
| Publisher | Connections/channels, publisher confirms, max in-flight, mandatory/returns, retry/outbox. |
| Consumer | Instance count, `concurrency`, `prefetch`, ACK mode, batch size, DB/HTTP processing time. |
| Workload | Arrival rate, burst duration, event key distribution, hot keys, poison ratio, duplicate ratio. |
| Environment | TLS, network RTT, CPU quota, cgroup memory, volume IOPS, disk watermarks, monitoring scrape. |

**Never compare two tests with different persistence and replication as if only concurrency differed.** Replicated quorum queues with persistent messages carry different costs than classic queues; enabling confirms can change throughput markedly compared to fire-and-forget.

### 4.1. Production-Like Data Without Real Sensitive Data

Generate synthetic events with:

- Unique `eventId`, and `orderId` following realistic hot/cold key skew.
- Representative payload sizes (e.g., 1 KiB, 10 KiB, and a realistic share of larger sizes if production has them).
- Load-generator timestamps for latency; synchronize clocks across hosts.
- A controlled slice of failing events to observe retry/DLQ **in dedicated tests**, without mixing them into clean baselines until baselines are established.

Never use real customer data, tokens, credentials, or PII messages in tests whose results are shared broadly.

### 4.2. Isolate the Environment

Use **staging with representative topology and resources**, keeping vhosts, credentials, queue names, and test databases separate from production. Never intentionally trigger memory/disk alarms or stop brokers on a cluster serving live users. If running locally on Docker, use results only to compare **configs on that same laptop**, never as production capacity certification.

## 5. Running a Baseline with RabbitMQ PerfTest

[RabbitMQ PerfTest](https://perftest.rabbitmq.com/) measures throughput and latency for **AMQP 0-9-1**. It separates broker bottlenecks from Spring's JSON deserialization, transactions, and business logic. For the Streams protocol, use the appropriate Stream PerfTest tool.

Check version and flags before running:

```bash
java -jar perf-test.jar --help
```

Commands below use standard PerfTest CLI flags:

- `-x`: publisher count; `-y`: consumer count.
- `-u`: queue name created/used by PerfTest; never point at real business queues.
- `-s`: message size in bytes.
- `-f persistent`: send persistent messages.
- `-q`: consumer prefetch.
- `-c`: max outstanding unconfirmed publishes.
- `--rate`: publish rate cap; `--variable-rate`: vary rate over time.
- `-z`: test duration in seconds.

### 5.1. 10-Minute Baseline with Publisher Confirms

```bash
java -jar perf-test.jar \
  --uri amqp://load-user:load-pass@rabbitmq-staging:5672/%2Fload \
  -x 1 -y 2 -u perf.steady.q \
  -f persistent -s 1024 -q 100 -c 200 \
  --rate 500 -z 600 --id steady-500
```

The URI with username/password is **illustrative only**: never put secrets into shell history or CI logs in real environments; use organization-approved secret/URI injection. Vhost `/load` URL-encodes as `%2Fload`. If the vhost/user or configure permissions do not exist yet, PerfTest cannot declare the queue; provision or grant permissions in the test environment beforehand.

This run uses `1` publisher, `2` consumers, `1024-byte` messages, persistent mode, publisher confirms with up to `200` outstanding, prefetch `100`, and an offered rate around `500/s` for `600 seconds`. Save CLI output, dashboards, and tool versions for reproducibility.

**Important:** PerfTest consumers and a real Spring business app are very different workloads. If PerfTest runs far faster than your real app, the bottleneck likely sits in JSON conversion, DB, external APIs, thread pools, or transactions rather than RabbitMQ.

### 5.2. Probing Near Broker Limits Carefully

Do not launch unlimited publishers just to print the highest publish/s peak. Step through `250 → 500 → 750 → 1000/s` with identical configs, giving each step warm-up, steady window, and cooldown. At every step, watch **ACK rate, backlog, p99, memory/disk, and confirm latency**. Sustainable capacity is the highest load that still meets SLOs, not the loudest printed spike.

## 6. Sustained and Soak Load Testing

### 6.1. Five-Phase Procedure

1. **Warm-up**: stabilize JVM JIT, connection/channel caches, DB connection pools, and metrics; exclude warm-up from main results.
2. **Baseline check**: low load verifying metric collection works with no unexpected routing/ACK errors.
3. **Steady run**: sustain target load continuously for the chosen window (e.g., 30–120 minutes).
4. **Soak run**: run for many additional hours near realistic production load to expose leaks and drift.
5. **Cooldown/drain**: lower/stop producers and keep measuring until backlog returns to normal; verify zero abnormal DLQ growth or duplicate side effects.

Longer steady PerfTest template (illustrative 60-minute duration):

```bash
java -jar perf-test.jar \
  --uri amqp://rabbitmq-staging:5672 \
  -x 1 -y 2 -u perf.soak.q \
  -f persistent -s 1024 -q 100 -c 200 \
  --rate 500 -z 3600 --id soak-1h
```

Do not equate a `3600-second` run with a complete production soak test. Many leaks or disk growth patterns only surface after **6–24 hours**, depending on workload; pick duration based on cost and risk.

### 6.2. Reading Sustained Results

A passing test at `500/s` generally needs to prove **all at once**:

- Confirmed ingress / queue ingress matches offered load, with no hidden unknown publish outcomes.
- Post-warm-up ACK / business completed rate **matches ingress** (once queues balance).
- Ready/unacked **do not climb unboundedly**; they may oscillate within prefetch and batch windows.
- p95/p99 end-to-end latency does not drift upward continuously.
- CPU, GC, RSS/heap, channel/connection counts, and disk usage/IOPS show no leak trend.
- Retries/requeues, NACKs, DLQ, and duplicates **stay within defined bounds**; never use DLQs to artificially "shrink backlogs".

A system with `publisher ack/s ≈ 500` and `consumer ack/s ≈ 300` **is unstable at that load**, even if the producer throws zero errors.

### 6.3. Soak Tests and Resource Trends

Watch for symptoms easily missed in 2-minute runs:

| Hourly Trend | Investigation Hypothesis |
| --- | --- |
| Channel count climbs steadily | Channels not returned/closed properly, or consumers recreated repeatedly. |
| App memory grows, longer GC pauses | Payload buffers, unbounded queues, high-cardinality metrics, or leaked retry tasks. |
| Broker disk grows despite ready at 0 | Retention/logs, compaction, quorum storage, audit/tracing, or snapshots. |
| Frequent connection reconnects | Heartbeats, network, load balancers, TCP/resource exhaustion. |
| p99 climbs while average stays flat | Tail latency from DB locks, GC, disk flushes, or single-partition/queue saturation. |
| DLQ grows slowly from 0 | Small share of poison messages or failures after exhausting retries. |

**Compare growth rates**, not just final snapshots. Systems with intentional data retention legitimately grow disk to a plateau; distinguish intentional retention from leaks.

## 7. Burst/Spike Testing and Drain Time

PerfTest supports `--variable-rate RATE:DURATION`, where rate is messages/s and duration is in seconds. Example:

```bash
java -jar perf-test.jar \
  --uri amqp://rabbitmq-staging:5672 \
  -x 1 -y 2 -u perf.burst.q \
  -f persistent -s 1024 -q 100 -c 200 \
  --variable-rate 200:120 \
  --variable-rate 1800:30 \
  --variable-rate 200:240 \
  -z 390 --id burst-1800
```

Interpretation:

1. `120 seconds` baseline load at `200/s`.
2. `30 seconds` spike at `1800/s`.
3. `240 seconds` back at `200/s` to see whether the queue drains on its own.

Do not assume the load generator **actually achieved `1800/s`**: check attempted/confirmed rates, blocked/flow states, and generator capacity. With `-z 390`, a backlog may still remain at test end; to measure **full drain**, keep a consumer-only phase or monitor until backlog clears after producers stop.

### 7.1. What to Capture During Burst Phases

| Metric | What to Record |
| --- | --- |
| Peak offered and confirmed publish/s | Did the burst actually reach target or get capped at the producer? |
| Peak ready, unacked, total depth | How many waiting messages did the broker buffer? |
| p50/p95/p99 publish confirm latency | Did the producer choke ahead of the broker? |
| p50/p95/p99 end-to-end message latency | How much queue wait + processing did messages endure? |
| Time to drain | After rate returns to normal, how long until backlog returns to baseline? |
| NACKs, redeliveries, DLQ, duplicates | Did the burst trigger business errors or retry storms? |
| Memory/disk/flow control | Did broker resource boundaries get hit? |

### 7.2. Burst Backlog Does Not Mean Lost Messages

A system may **accept short-term backlog growth** to shield the database and still satisfy SLOs if it drains in time. Conversely, near-zero `ready` achieved because consumers **AUTO/no-ack before DB commits** is a dangerous bug, not success.

Therefore, write acceptance criteria as:

> "At a burst of X/s for Y seconds, the system loses zero messages, creates zero duplicate side effects, keeps end-to-end p99 below the agreed threshold, and drains backlog back to baseline within Z minutes."

Never write only "TPS > X" while omitting drain time, publish outcomes, and transactions.

## 8. Overload Testing: Raising Ingress or Slowing Consumers

Two ways to induce overload:

- **Raise producer rate** above processing capacity.
- **Slow consumers down** with a representative workload—for example, simulated DB latency/pool saturation or a consumer rate cap.

PerfTest can cap consumer speed (**applied per consumer**):

```bash
java -jar perf-test.jar \
  --uri amqp://rabbitmq-staging:5672 \
  -x 1 -y 2 -u perf.overload.q \
  -f persistent -s 1024 -q 100 -c 200 \
  --rate 1200 --consumer-rate 200 \
  -z 180 --id overload-backlog
```

Two consumers × `200/s` yields roughly a `400/s` client-side delivery cap under ideal conditions; `1200/s` offered deliberately builds a backlog. This is a **test-model rate cap**, not proof that real consumers handle exactly 400/s.

### 8.1. Separating Application Overload from Broker Overload

| Observed Symptom | Likely Bottlenecked Layer |
| --- | --- |
| Ready climbs, unacked near `concurrency × prefetch`, high DB CPU | Consumer/downstream choked; broker still ingests cleanly. |
| Publisher confirm latency climbs, connection `flow` | Broker applying transient flow control because queue/storage/replication lags. |
| Connection `blocked`, broker reports memory/disk alarm | Node resource limit forcing broker to block publishers. |
| App memory grows, unbounded in-flight futures | Producer lacks bounded concurrency/backpressure. |
| NACKs/requeues surge, ACK/business success near 0 | Retry storm / poison messages, not healthy traffic. |

**Never trigger memory/disk alarms by flooding production with unbounded load.** Test only in staging with controlled quotas/disk caps, stop-load mechanisms, and active resource monitoring.

## 9. RabbitMQ Flow Control and Resource Alarms

Distinguish at least two broker protection mechanisms:

### 9.1. Transient Flow Control

When a publisher sends faster than queues, replication, or disk can keep up, the broker throttles the publishing connection automatically. RabbitMQ Management/CLI may show the connection in state `flow`. This is **transient and always enabled without a manual toggle**.

From the producer's view, publishing slows down as if bandwidth were throttled. Do not treat `flow` as immediate data corruption; it signals proximity to a bottleneck. Investigate root causes: hot queue leaders, disk/replication, too few consumers, or topology funneling all load into one queue.

### 9.2. Memory and Disk Alarms

When node memory passes its watermark or free disk drops below its threshold, RabbitMQ raises a **resource alarm** and can **block publishing connections** to prevent OOM or disk exhaustion. In a cluster, impact can extend to publishers connected to other nodes.

Consequences:

- Publish calls may block for long periods, time out, or fail.
- Consumers can usually keep draining backlogs, though sharing one connection/channel for both publishing and consuming complicates observation and recovery; consider splitting producer and consumer connections where architecture permits.
- Publisher confirms may arrive late; a timeout **does not prove the broker never received the message**.
- Applications must track **unknown publish outcomes** and have idempotent/outbox retry strategies.

**Never "fix" overload by raising watermarks until the broker OOMs.** When an alarm fires, diagnose the root cause (queue backlog, memory breakdown, disk free, IOPS, payload size, connection count), then shed load or expand resources cleanly.

### 9.3. Broker Metrics to Inspect

```bash
# Run in a staging environment with rabbitmqctl permissions:
rabbitmqctl status
rabbitmqctl list_queues -p /load \
  name messages messages_ready messages_unacknowledged consumers
rabbitmqctl list_connections name state channels
```

These commands illustrate taking snapshots; adjust vhost and queue names to match your scenario. In larger systems, use the Prometheus plugin and Management API for time series instead of polling CLI commands constantly across thousands of queues.

Monitor together:

- Queue depth/ready/unacked, ingress/deliver/ACK/redelivery rates, queue leader/node placement.
- Memory used, alarm states, free disk, disk I/O, file descriptors, connections/channels.
- Publisher confirmed/NACKed/returned/timed-out, connection states `flow`/`blocked`, client error rates.
- Consumer latency, DB pool waits, HTTP timeouts, thread pool saturation, and DLQs.

## 10. Backpressure in Spring AMQP Producers

If an API handles requests by calling `RabbitTemplate.convertAndSend(...)` without bounds while the broker slows down, the app can pile hundreds of thousands of payloads/futures in RAM. An overload shifts from RabbitMQ into an **`OutOfMemoryError` inside the Spring service**.

A foundational safeguard is **capping unconfirmed in-flight publishes** and internal queue lengths, paired with ingress rate limits, batching, and durable outboxes per SLA.

### 10.1. Spring Boot Config with Confirms and Returns

```yaml
spring:
  rabbitmq:
    host: rabbitmq-staging
    port: 5672
    virtual-host: /load
    username: load-app
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    connection-timeout: 5s
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 8
        prefetch: 50
        default-requeue-rejected: false
```

This is an **experimental starting point**, not a "universal optimum". Prefetch, max concurrency, confirm mode, and retries must be measured on real workloads. With quorum queues, ordering and redeliveries carry distinct constraints; with large payloads or slow handlers, high prefetch increases consumer memory.

### 10.2. Publisher with Bounded In-Flight Count

Example `Semaphore` capping concurrent undecided publishes at `256`, using `CorrelationData` futures for publisher confirms (Java 17+):

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.LongAdder;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BoundedEventPublisher {
    private final RabbitTemplate template;
    private final Semaphore pending = new Semaphore(256);
    private final LongAdder confirmed = new LongAdder();
    private final LongAdder negative = new LongAdder();
    private final LongAdder rejectedLocally = new LongAdder();
    private final LongAdder unknown = new LongAdder();

    public BoundedEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public boolean publish(String eventId, String payload)
            throws InterruptedException {

        // When capacity is exhausted: never create unbounded pending futures.
        if (!pending.tryAcquire(250, TimeUnit.MILLISECONDS)) {
            rejectedLocally.increment();
            return false;
        }

        CorrelationData correlation = new CorrelationData(eventId);
        AtomicBoolean released = new AtomicBoolean();
        Runnable releaseOnce = () -> {
            if (released.compareAndSet(false, true)) {
                pending.release();
            }
        };

        correlation.getFuture().whenComplete((confirm, error) -> {
            try {
                if (error != null || confirm == null) {
                    unknown.increment();
                } else if (!confirm.isAck()
                        || correlation.getReturned() != null) {
                    negative.increment();
                } else {
                    confirmed.increment();
                }
            } finally {
                releaseOnce.run();
            }
        });

        try {
            template.convertAndSend(
                    "perf.events", "task.created", payload, correlation);
            return true; // Only means submitted; NOT yet confirmed.
        } catch (RuntimeException exception) {
            unknown.increment();
            releaseOnce.run();
            // Do not retry blindly: broker may have received it before the network error.
            throw exception;
        }
    }
}
```

Conditions of use:

- The Spring connection factory must enable **correlated confirms** and **publisher returns**; the template enables `mandatory` to observe unroutable messages.
- `getFuture().whenComplete(...)` has no built-in **timeout deadline**. If the broker drops for long periods or callbacks never fire, permits stay held; production needs a **supervisor watching overdue publishes**, handling `unknown outcome`, reclaiming in-flight slots safely, and backing retries with a durable outbox.
- The `confirmed/negative/unknown` counters above are illustrative only, not complete production instrumentation. In particular, you may need to **deduplicate statistical outcomes** when a send exception and callback occur at different times; never use these counters as a delivery ledger.
- Returning `true` means **accepted for attempt**, not persisted/processed. Never return HTTP 200 "order processed" based solely on this boolean.
- Keep callbacks short—never run slow DB queries on callback threads. Use metrics, logs, and a separate durable state machine.

**For APIs accepting critical events**, a safer pattern writes publish intent into a **Transactional Outbox** for a publisher worker to dispatch with confirms; admission control bounds both pending outbox records and disk/DB usage. Under overload, return HTTP 429/503 per policy or admit bounded work once **durably persisted**. Never report success while holding events solely in an unbounded RAM queue.

### 10.3. Why Bounded Outstanding Beats Infinite Retries

When RabbitMQ is blocked:

```text
Without limits:
  request -> publish future -> timeout -> retry -> futures grow -> OOM

With limits + durable retry:
  request -> check capacity -> outbox / deliberate fail-fast
                            -> bounded wait for confirm
                            -> backoff retry with idempotency key
```

Retries require a **budget**, jitter/backoff, and circuit breakers/rate limiters when downstream stops responding. Never spin in a `while(true)` callback retry loop while broker resources are exhausted: that amplifies the outage.

## 11. Consumer Concurrency, Prefetch, and Downstream Saturation

### 11.1. Relationship to Throughput

A synchronous listener averaging `100 ms/message` without external contention reaches an ideal ceiling of roughly `10 messages/s` for `1 consumer`. With `8 consumers`, it can approach `80/s`, **only if** DB, HTTP, CPU, and broker have capacity.

An **ideal upper-bound** estimate:

\[
\text{consumer throughput} \lesssim
\frac{\text{concurrency}}{\text{mean service time}}
\]

This is not an exact performance prediction: wide service-time distributions, locks, hot keys, network overhead, and queue contention push throughput lower; raising concurrency can raise p99 through resource contention.

### 11.2. Illustrative Spring Container

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PerformanceListenerConfig {
    @Bean("performanceListenerFactory")
    SimpleRabbitListenerContainerFactory factory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(8);
        factory.setPrefetchCount(50);
        factory.setDefaultRequeueRejected(false);
        factory.setObservationEnabled(true);
        return factory;
    }
}
```

`SimpleMessageListenerContainer` can scale concurrency within its bounds as load shifts, though it does not guarantee jumping immediately to 8 consumers on a spike. `DirectMessageListenerContainer` uses a different `consumersPerQueue` model and must be tested separately.

Business listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TaskListener {
    private final TaskService taskService;

    public TaskListener(TaskService taskService) {
        this.taskService = taskService;
    }

    @RabbitListener(
        queues = "perf.work",
        containerFactory = "performanceListenerFactory")
    public void onMessage(String payload) {
        // In production: process synchronously and @Transactional when using a DB.
        taskService.applyIdempotently(payload);
        // Only after this call succeeds does the container ACK in AUTO mode.
    }
}
```

`TaskService` here is an application-provided business service. When measuring performance, use real DBs and dependencies or fakes with explicitly modeled latency; never substitute `Thread.sleep` for all I/O types and extrapolate to production capacity.

### 11.3. Change One Parameter at a Time

Test `concurrency = 2, 4, 8` and `prefetch = 10, 50, 200` using a **controlled matrix** holding offered rate, payload, and DB performance constant. With large messages, `prefetch=200` can bloat heap. Where **strict ordering** is required, raising concurrency or prefetch can make ordering unpredictable; never trade away business guarantees for throughput.

| Change | Can Increase | Risk |
| --- | --- | --- |
| Raise concurrency | Parallel handlers. | DB saturation, lock contention, out-of-order completion. |
| Raise prefetch | Less round-trip idle time, better pipeline utilization. | More in-flight memory, uneven distribution, larger crash redeliveries. |
| Enable batching / multi-ACK | Lower protocol overhead on suitable workloads. | Complex ACK boundaries and batch-wide failure blast radius. |
| Grow channel cache | Lower channel creation overhead. | Cannot fix DB bottlenecks or broker alarms. |
| Add queues/shards | Spread hot queues/leaders, add parallelism. | Routing keys, ordering, topology, and operational complexity. |

## 12. Measuring End-to-End Latency Properly

RabbitMQ PerfTest measures latency from its client view; a Spring application must measure **from publish acceptance until the business transaction completes** if that defines the system SLO.

```text
T0: API accepts / writes outbox
T1: publish submitted
T2: broker publisher confirm
T3: consumer starts handler
T4: DB commit succeeds
T5: consumer ACKs broker
```

Distinct latencies:

- `T2-T1`: publisher confirm latency, excluding outbox wait time.
- `T3-T2` (approx.): queue/consumer wait time; can appear negative or misleading if clocks or measurement boundaries differ.
- `T4-T3`: handler + transaction latency.
- `T4-T0`: application-side end-to-end business processing latency.
- `T5-T0`: through broker ACK, requiring broker/client instrumentation for precision.

**Never subtract timestamps across unsynchronized machines** and report microsecond precision. Within one process, use a monotonic clock for durations; across producer and consumer, use NTP/PTP-synchronized wall clocks or distributed tracing while documenting clock skew.

### 12.1. Latency Distribution Matters More Than the Average

If p50 = 80 ms yet p99 = 12 s, a slice of requests suffers severe delay. During bursts, p99 can spike even while the average looks low due to queueing. Report at least **p50, p95, p99, max, and sample count** per test phase, separating **successful**, **failed**, and **retried** events.

With Micrometer Observation (Spring AMQP 3.x+), enabling `observationEnabled` on `RabbitTemplate` and listener containers records `spring.rabbit.template` and `spring.rabbit.listener` alongside DB metrics and business timers. Listener observations **do not automatically measure how long messages waited in the queue**.

## 13. Mandatory Metrics Suite for Every Profile

| Layer | What to Track | Purpose |
| --- | --- | --- |
| Load generator | Offered/s, actual attempts/s, CPU/network, errors, latency. | Ensure the generator is not the bottleneck. |
| Publisher app | Confirm ACK/NACK, returned, unknown, in-flight, semaphore saturation, retry/outbox lag. | Distinguish app throttling from broker blocks. |
| Broker queue | Ready, unacked, total depth; enqueue/deliver/ACK/redeliver rates; consumer count. | Measure real backlogs and progress. |
| Broker node | Memory/disk alarms, `flow`/`blocked`, CPU, I/O latency, queue leaders, network, connections/channels. | Locate resource and replication limits. |
| Consumer app | Concurrent listeners, handler p95/p99, exception rate, DB waits, GC/heap/thread pools. | Locate handler and downstream bottlenecks. |
| Reliability | DLQ depth, retry count, duplicate detections, outbox oldest age, message-loss reconciliation. | Never trade correctness for throughput. |

Prometheus plugin:

```bash
# Only in authorized observability environments:
rabbitmq-plugins enable rabbitmq_prometheus
curl -sS http://rabbitmq-staging:15692/metrics
```

For per-queue visibility, use `/metrics/detailed` with targeted metric families, verifying exact labels on your running RabbitMQ version. RabbitMQ Management UI/HTTP API helps inspect connection states, queue throughput, and alarms during incidents. Never poll CLI commands every few seconds across thousands of queues as a permanent monitoring solution.

### 13.1. Curves to Plot Together

1. **Offered / confirmed publish / queue ingress / ACK / business completed** (messages/s).
2. **Ready, unacked, depth, outbox backlog, DLQ** over time.
3. **p95/p99 confirm latency**, **p95/p99 handler**, **p95/p99 end-to-end**.
4. **Memory, free disk, CPU, disk IOPS/latency**, queue leader placements.
5. **Flow/blocked states**, reconnect/retry/redelivery counts.

Especially during bursts, annotate **spike start, spike end, drain start, and drain end** to measure recovery time accurately.

## 14. Overload Scenarios Combined with Operational Faults

Testing load only when "everything is healthy" is incomplete. Run isolated fault scenarios to verify recovery and controlled load shedding.

### 14.1. Sudden Downstream Slowdown

1. Run steady baseline load.
2. Inject latency or pool exhaustion on the **test database** (never hit production DB).
3. Measure ACK rate drop, ready/unacked changes, and whether publishers hit flow control as backlogs grow.
4. Watch listener exceptions/retries/DLQ; prevent transient errors from turning into tight requeue loops.
5. Restore DB; verify backlog drains, business completions recover, and idempotency holds.

### 14.2. Temporary Broker Disconnect

1. Ensure publisher confirms, outbox, and stable event IDs are active in the test workload.
2. Stop a broker/node or sever networking cleanly in staging.
3. Observe publish timeouts and **unknown outcomes** (broker may have persisted without returning confirms).
4. Restore the broker; verify Spring listener container recovery, redeliveries, and outbox retries.
5. Reconcile persisted event IDs against successful business transactions; duplicate deliveries must produce zero duplicate side effects.

### 14.3. Controlled Memory/Disk Watermark Testing

1. On a **dedicated staging node**, configure bounded test resource budgets and a clear reset plan.
2. Build backlog or vary load to observe alarms and `connection.blocked` per broker policy.
3. Verify the producer **does not grow in-flight unboundedly** or OOM.
4. Lower ingress and let consumers drain backlog; verify alarms clear, publishing resumes, and the outbox loses zero events.
5. Restore staging thresholds/resources; archive logs and configs for reproducibility.

Never run automated scripts blindly filling disks or driving brokers into OOM; such tests are hazardous and provide little value without tight bounds and rollback plans.

### 14.4. Poison Messages During a Burst

1. Inject a small percentage of schema-invalid payloads.
2. Verify consumers classify errors, apply bounded backoff retries, and dead-letter cleanly.
3. Measure redelivery rate, DLQ depth, and queue recovery time.
4. Confirm throughput of valid messages is not destroyed by tight retry loops.
5. After the run, verify zero infinite retry chains remain.

## 15. Acceptance Criteria and Sample Result Table

No universal "standard TPS" applies to every RabbitMQ deployment. Define **SLOs from your workload and business impact**. Example for a hypothetical test:

| Criterion | Illustrative Target | Verification Method |
| --- | --- | --- |
| Sustained load | `500 messages/s` for 30 minutes. | Mean offered, confirmed, queue ingress, and business completed rates. |
| Steady backlog | No sustained upward trend after warm-up. | Ready/unacked/depth over time. |
| p99 end-to-end | Under 2 seconds during steady load. | Event timestamps / correlation IDs, end-to-end histogram. |
| Burst | `1800 messages/s` for 30 seconds. | Actual offered and confirmed rates during spike phase. |
| Recovery | Backlog returns to baseline within 5 minutes post-burst. | Mark spike end and track depth curve. |
| Reliability | Zero lost events durably accepted by the app. | Reconcile outbox/event IDs, DB transactions, DLQ/retry outcomes. |
| Overload | Producer fails fast or buffers durably with bounds; zero OOM. | In-flight/outbox metrics, blocked/flow, heap, memory alarms. |

**These thresholds only illustrate how to write acceptance criteria**, not production config recommendations. When one message must be processed by multiple consumer groups, reconciliation must explicitly cover every participating consumer/broker/queue.

### 15.1. Template for Recording Real Results

| Run ID | Target Rate | Confirmed Rate | Business Success Rate | p99 E2E | Peak Ready | Peak Unacked | Drain Time | Outcome |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| steady-500 | 500/s | [measured] | [measured] | [measured] | [measured] | [measured] | [measured] | PASS/FAIL |
| burst-1800 | 1800/s for 30 s | [measured] | [measured] | [measured] | [measured] | [measured] | [measured] | PASS/FAIL |
| overload-backlog | 1200/s | [measured] | [measured] | [measured] | [measured] | [measured] | [measured] | PASS/FAIL |
| soak-1h | 500/s | [measured] | [measured] | [measured] | [measured] | [measured] | [measured] | PASS/FAIL |

Fill in real measurements—**never extrapolate** from targets. Include broker version, queue type, message size, confirms/persistence, prefetch, concurrency, CPU/RAM/disk, and code commit hash for reproducibility.

## 16. Step-by-Step Result Analysis and Optimization Workflow

### Step 1: Distinguish Producer Bottlenecks from Consumer Bottlenecks

- High offered yet low confirmed, full in-flight window, connection `flow`/`blocked`: inspect publisher or broker/replication/storage.
- Confirmed ≈ offered yet `ready` climbs and `ack` lags: inspect consumers/DB/HTTP.
- High ACK rate yet low business completion: possible premature ACKs, duplicates, or missing instrumentation.
- Rising delivers/redelivers yet flat business success: inspect retries/requeues and poison messages.

### Step 2: Locate the First Bottleneck

Check CPU and I/O across **load generator, app, DB, and RabbitMQ**, not only the broker. If the DB connection pool is full, raising consumers from 8 to 32 only worsens contention. If a single queue leader becomes a hotspot, adding app consumers cannot fix a single-node/single-queue limit.

### Step 3: Change One Group of Parameters and Re-Measure

Example sequence:

1. Keep workload and topology fixed; optimize DB/HTTP handling in consumers.
2. Tune `prefetch`, checking memory and fairness.
3. Tune concurrency, checking pool contention and ordering.
4. Adjust publisher in-flight limits and batching while keeping confirms active.
5. Revisit queue/shard counts, placement, storage, replication, and DLX/retry design if the broker is the bottleneck.

**Never change batching, confirms, prefetch, concurrency, and queue type simultaneously** and claim "3x faster": you won't know which factor helped, and you may have accidentally dropped a durability guarantee.

### Step 4: Check for Regressions

Save baselines and re-run after upgrading RabbitMQ, Spring AMQP, JVM, DB drivers, kernel, disks, or topology. In non-representative CI environments, use lightweight performance smoke tests to catch major regressions; run extended load tests in dedicated staging environments.

## 17. Common Pitfalls

| Symptom | Common Mistake | Correct Action |
| --- | --- | --- |
| "Publish hit 100k/s, so business handles 100k/s." | Ignoring routing, consumer ACKs, and DB. | Measure confirmed, ingress, ACK, and business completed separately. |
| Ready climbs, yet test marked PASS. | Looking only at publisher TPS. | Check backlog slope, p99, and drain time. |
| High unacked mistaken for lost messages. | Misunderstanding prefetch/manual ACK. | Check ACK rate, channel state, and handler latency. |
| Flow control treated as total broker failure. | Confusing `flow` with resource alarms. | Check memory/disk, queue storage/replication, and confirmed rate. |
| Publisher blocked, service OOMs. | Unbounded in-flight/outbox/retries. | Semaphore/backpressure, admission control, durable outbox. |
| Perf testing non-persistent with confirms off. | Workload ignores production guarantees. | Match production durability, confirms, queue type, and replication. |
| Spike ends, declare recovery complete. | Not waiting for queues to drain. | Measure recovery until load returns to baseline. |
| Scaling consumers endlessly with flat throughput. | Bottleneck in DB, single queue leader, or storage. | Measure downstream/leader CPU, locks, IOPS. |
| Retries inflate messages/s while success stays low. | Tight requeue loops with poison messages. | Backoff, retry budgets, DLQ/parking, idempotency. |
| Sizing production from laptop benchmarks. | Unrepresentative hardware/network/disk. | Restrict conclusions; benchmark on production-like staging. |
| Re-runs produce wildly different numbers. | Changing workloads, warm-up, or environment. | Pin versions, seeds, payloads, topology, quotas, and timing. |
| Resource alarm tests corrupt real data. | Running fault injection in production. | Use isolated staging only with clean reset procedures. |

## 18. Hands-On Exercises

Prepare staging RabbitMQ, a Spring Boot producer/consumer with confirms, persistent messages, post-processing ACKs, and a dashboard. Never use real production data.

### Exercise A — Steady-Load Capacity

1. Run PerfTest baselines at `100/s`, `250/s`, `500/s`, holding each at least several minutes after warm-up.
2. Measure confirmed rate, ACK rate, p95/p99, ready/unacked, and DB utilization.
3. Find where `ack ≈ ingress` with stable backlog; keep stepping up until instability appears.
4. Report sustainable capacity alongside topology/durability, not a bare TPS number.

### Exercise B — Burst

1. Run `200/s` for 2 minutes, `1800/s` for 30 seconds, then back to `200/s`.
2. Record peak ready, p99, confirm timeouts, and time to drain back to baseline.
3. Change `concurrency=2` to `4` in a separate run holding everything else fixed.
4. Compare drain time and DB contention before concluding higher concurrency helped.

### Exercise C — Consumer-Side Overload

1. Hold offered load at `1200/s` while throttling consumers below that business rate.
2. Observe ready climbing, unacked pinned at prefetch, and DLQ if errors occur.
3. Lower offered rate and measure recovery time.
4. Verify zero lost events and zero unbounded pending tasks on the producer.

### Exercise D — Broker Backpressure and Recovery

1. In isolated staging, simulate a slow broker or controlled memory/disk alarm.
2. Watch connection `flow`/`blocked`, publisher pending counts, and confirms/timeouts.
3. Restore the broker; reconcile outbox state and deduplicate via event IDs.
4. Document acceptable failure conditions and recovery time bounds.

### Exercise E — Soak

Run sustained background load and track connection/channel counts, heap/GC, memory/disk trends, p99, and DLQ counts. Draw conclusions from trend lines rather than final snapshots alone.

## 19. Self-Check Questions

1. Why doesn't `RabbitTemplate.convertAndSend` speed prove business throughput?
2. Why must publisher confirms and persistent delivery stay enabled if production uses them, even though test numbers will look lower?
3. During a `900/s` burst for 3 minutes with consumer ACKs at `500/s`, roughly how much does backlog grow without other message drops?
4. If ingress returns to `300/s` post-burst while ACKs stay `500/s`, how long does a 72,000-message backlog take to drain under the simple model?
5. How does connection state `flow` differ from a memory/disk alarm leaving publishers `blocked`?
6. Why can raising prefetch increase unacked counts without improving business throughput?
7. Why do producers need to bound both outstanding confirms and outbox backlogs?
8. On a confirm timeout, can you be sure the broker never received the message?
9. Why do multi-hour soak tests catch issues missed by 5-minute runs?
10. Why can't you derive p99 latency from `L = λW` using a single `ready` snapshot during a burst?
11. When scaling consumers leaves throughput flat, which bottlenecks should you inspect?
12. What metrics prove a system truly recovered after overload rather than merely stopping new traffic?

**Suggested answers:** (1) send ≠ confirm ≠ route ≠ ACK ≠ DB success; (2) must preserve identical durability guarantees; (3) `(900-500)×180 = 72,000`; (4) `72,000/(500-300) = 360 seconds`; (5) `flow` is transient throttling when producers outpace capacity, whereas alarms protect node resources; (6) more in-flight messages do not make DB/CPU faster; (7) prevent OOM and unbounded backlogs; (8) no, outcome may be unknown; (9) exposes leaks, drift, GC, and disk growth; (10) not in steady state; (11) DB, storage, queue leader, network, locks, retries; (12) depth back to baseline, p99 recovered, business completions healthy, DLQ/duplicates/unknown outcomes reconciled.

## 20. Summary

**Sustained load testing** proves applications and brokers hold throughput, latency, and resources steady over time. **Burst testing** proves the system absorbs brief spikes and **drains backlogs** within acceptable bounds. **Overload testing** proves producers, consumers, and brokers enforce backpressure, bounded retries, alerts, and recovery without compromising reliability.

To tune Spring AMQP properly, measure **offered → confirmed → queue ingress → deliver → consumer ACK → business completed**, alongside ready/unacked, p95/p99, DLQs, blocked/flow states, DB, and resource metrics. Raise `concurrency` or `prefetch` only after identifying the bottleneck and checking impacts on transactions, ordering, redeliveries, and idempotency.

A reliable asynchronous system does not have to process every burst instantaneously, yet it must **never silently drop accepted requests**, maintain explicit capacity boundaries, and recover measurably.

## References

- [RabbitMQ PerfTest — Official Documentation](https://perftest.rabbitmq.com/): `--rate`, `--variable-rate`, `--consumer-rate`, `-z`, `-f persistent`, prefetch, confirms, and workloads.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): transient flow control, `flow` connection state, and publish throttling.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource watermarks, blocked publishers, and broker protection.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue depth, ready, unacked, and publish/deliver/ACK rates.
- [RabbitMQ — Prometheus and Grafana Monitoring](https://www.rabbitmq.com/docs/prometheus): monitoring plugin, aggregated/detailed metrics, and dashboards.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `SimpleMessageListenerContainer`, `DirectMessageListenerContainer`, and concurrency scaling.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): prefetch, ordering, and consumer trade-offs.
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publish confirmations and unroutable messages.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): template/listener observations and combining metrics.
