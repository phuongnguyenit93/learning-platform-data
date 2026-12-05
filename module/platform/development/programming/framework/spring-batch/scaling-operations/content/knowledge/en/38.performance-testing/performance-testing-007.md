# Testing Middleware Latency in Spring Batch: Properly Measuring Request, Queue, and Reply Paths

## 1. Context: Workers Run Fast, Yet the Job Is Still Slow

A Spring Batch job uses **remote chunking** to cleanse 10 million orders. The manager reads records, packs every 200 items into a `ChunkRequest`, sends it over JMS, workers receive requests, run `ItemProcessor`/`ItemWriter`, and send `ChunkResponse` messages back to the manager.

In worker logs, each chunk processes in an average of 120 ms. Yet from the moment the manager sends a request until it receives a reply takes 2–5 seconds. The project team wants to scale workers from 4 to 16, assuming worker CPU is overloaded. If the true culprit is broker queue wait, client prefetch, payload serialization, or reply channel congestion, scaling workers blindly can exhaust database connections and make the job even slower.

To choose the right configuration, you need **middleware latency testing**: measuring latency introduced by **transport, queueing, and coordination layers**, isolated from business processing and total job completion time.

This lesson belongs to the **Performance testing** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module covers scaling Spring Batch on large-data workloads via **multi-threaded steps, parallel steps, partitioning, and distributed models**, while diagnosing bottlenecks, ensuring thread safety, handling retries/restarts, and choosing architectures based on real resources. Middleware testing is essential before finalizing **JMS/Kafka brokers, consumer concurrency, chunk size, grid size, connection pools, network topology, and backpressure**.

### After This Lesson, You Will Be Able To

1. Identify milestones across publish, broker enqueue, queue wait, dispatch, listener entry, worker processing, reply, and manager accounting.
2. Distinguish **send latency**, **one-way age**, **broker queue residence**, **request–reply round-trip**, **worker service time**, and **JobExecution wall-clock**.
3. Build **transport-only baseline** tests, serialization tests, no-op worker tests, and end-to-end Spring Batch tests.
4. Use Java/Jakarta JMS, Spring JMS, Micrometer, and correlation IDs to build semantically accurate request–reply probes.
5. Select scenarios covering payload size, request rate, consumers, prefetch, persistence, transactions, TLS, network, and failover.
6. Interpret p50/p95/p99, throughput, saturation, queue age, redelivery, timeouts, and business commits to pinpoint bottlenecks.
7. Design tests with **reproducibility and correctness verification**, never producing "fast" numbers by dropping requests or ACKing prematurely.

> **Reference stack:** Spring Batch **5.2.x**, Spring Framework 6.x, Spring Boot 3.x, Java 17+, Spring Integration, Jakarta Messaging/JMS 3.1, and Micrometer. Code snippets are examples meant to be assembled into a project with a real broker configuration, not pre-run benchmarks. For RabbitMQ/AMQP, Kafka, or other brokers, adapt metric names and acknowledgement semantics accordingly; never copy JMS assumptions directly onto other protocols.

## 2. Where Does Middleware Sit in Spring Batch Architectures?

### 2.1. Remote Chunking

```mermaid
sequenceDiagram
    participant M as Batch Manager
    participant Q as Request Broker Queue
    participant W as Worker
    participant DB as Business Database
    participant R as Reply Broker/Channel
    M->>M: Read + group items into chunk
    M->>Q: Publish ChunkRequest
    Note over Q: Ready/queued; may prefetch
    Q->>W: Deliver request
    W->>W: Deserialize + process
    W->>DB: Write/commit with local TX
    W->>R: Publish ChunkResponse
    R->>M: Deliver reply
    M->>M: Correlate response + update progress
```

Remote chunking typically places the **reader on the manager** and **processing/writing on workers**. Middleware operates in both directions: requests travel through a broker to workers, and replies return the other way. Manager reply wait time can encompass:

- Serializing `ChunkRequest` and publishing.
- Broker persistence, network transit, and queue wait.
- Prefetch/client-buffering and listener scheduling.
- Deserialization, worker processing, and DB transaction.
- Publishing the reply, reply broker wait, and manager result aggregation.

**Never blame the entire manager request→reply latency on the broker.** If worker DB commits take 4 seconds, request–reply looks slow even when the broker is completely healthy.

### 2.2. Remote Partitioning

```mermaid
sequenceDiagram
    participant M as Partition Manager
    participant Q as Dispatch Transport
    participant W as Worker JVM
    participant JR as JobRepository
    M->>M: Create partition plan / StepExecutions
    M->>Q: Dispatch StepExecution/partition context
    Q->>W: Deliver work
    W->>JR: Start/update StepExecution
    W->>W: Read/process/write own partition
    W->>JR: Commit checkpoint and status
    W-->>M: Result/notification (when configured)
```

Remote partitioning assigns **one worker `StepExecution`** per logical partition; each worker independently reads and processes its own data range. A partition can run for minutes or hours. If the manager measures `dispatch→partition completed`, most of that duration is **worker processing**, not middleware transit.

A dedicated transport probe should measure `dispatch publish→worker entry` and **replies/notifications separately when the topology uses them**. Never assume all remote-partitioning deployments share identical request/reply channels or ACK boundaries.

### 2.3. Comparison with Local Partitioning

In local partitioning, `TaskExecutorPartitionHandler` submits tasks to an executor inside **the same JVM**, requiring no message broker. Time from `execute(...)` until a worker task begins is **executor submit-to-start delay**, distinct from JMS broker queue time.

An architectural test should include a **local baseline** whenever the same business logic can run in-process. The gap between local and remote end-to-end timings spans **serialization + middleware + network + multi-process worker differences**—never attribute the entire gap solely to the broker.

## 3. Defining Exact Timing Milestones

Define milestones within a request–reply attempt:

| Milestone | Name | Boundary |
| --- | --- | --- |
| `t0` | `producerSubmitStart` | Just before manager invokes send/publish |
| `t1` | `producerSendReturn` | When send API returns per provider semantics |
| `t2` | `brokerEnqueued` | Broker has accepted/committed and message is ready |
| `t3` | `brokerDispatched` | Broker hands message off to consumer/client |
| `t4` | `listenerEntered` | Worker listener actually enters handler |
| `t5` | `workerProcessingStarted` | Worker begins deserialization/business processing as measured |
| `t6` | `businessCommitConfirmed` | DB transaction commit confirms outcome |
| `t7` | `replyPublished` | Worker sends reply via send API |
| `t8` | `replyListenerEntered` | Manager receives reply in inbound handler |
| `t9` | `managerAccounted` | Manager correlates/persists progress |

### 3.1. Distinct Measurements

\[
T_{\mathrm{sendApi}} = t_1-t_0
\]

\[
T_{\mathrm{brokerReadyWait}} = t_3-t_2
\]

\[
T_{\mathrm{clientPrefetchWait}} \approx t_4-t_3
\]

\[
T_{\mathrm{workerService}} = t_6-t_5
\]

\[
T_{\mathrm{requestReply}} = t_8-t_0
\]

Some milestones are available only if the broker/client exposes them directly. `t_2` and `t_3` **are not standard JMS message fields**; they are typically broker-specific metrics.

`T_requestReply` includes worker processing and reply transit, so it **does not equal the sum of similarly named timers** if boundaries misalign, commits aren't confirmed, or timers sample different attempts.

### 3.2. Send Return Does Not Guarantee Durable Broker Persistence

JMS producers may use transacted sessions, async sends, persistent delivery, or provider batching. When `send()` returns, actual guarantees depend on protocol/provider and transaction settings; **send return does not automatically prove the send transaction committed, the broker finished fsync, or consumers see the message immediately**.

Benchmarks should explicitly record:

```text
JMS DeliveryMode: PERSISTENT / NON_PERSISTENT
Session: transacted / non-transacted
Producer confirms / broker durability semantics: provider-specific
Delivery delay/TTL: on/off and values
Acknowledgement mode: AUTO_ACKNOWLEDGE / CLIENT_ACKNOWLEDGE / transacted
```

Comparing durable vs. non-durable setups without annotation leads to bad recommendations. **High speed obtained by disabling persistence or ACKs does not represent a safe distributed pipeline for restartable batches.**

### 3.3. One Request Can Have Multiple Attempts

Example:

```text
requestId = chunk-501-0034
Attempt 1: worker commits DB, crashes before ACK/reply
Attempt 2: broker redelivers, writer sees operation IDs already committed → no-op
          replies back to manager
```

A request may be delivered multiple times. Distinguish:

- **Logical request latency:** from initial manager dispatch until logical work is confirmed complete.
- **Attempt transport latency:** latency of a single delivery attempt.
- **Redelivery age:** message age from first send to redelivery receipt (potentially spanning multiple waits).
- **Business completion:** unique logical operations accurately committed in the DB.

Never count every attempt as another unique chunk completed. Nor should you use JMS message ID as the sole **business idempotency key**: message IDs can change on resend, so operation IDs must be durably defined by the application.

## 4. Clocks: Single-JVM vs. Cross-Host Measurement

### 4.1. Monotonic Duration Inside One Process

Within a single Java process, use:

```java
long startedAtNanos = System.nanoTime();
try {
    // publish request or execute worker operation
} finally {
    long elapsedNanos = System.nanoTime() - startedAtNanos;
    // Record elapsed with Micrometer Timer in NANOSECONDS.
}
```

`System.nanoTime()` is suited for **elapsed time inside one JVM**; it does not represent wall-clock epoch time and must never be subtracted across two JVMs or two hosts.

### 4.2. Wall-Clock Across Manager and Worker

To measure from producer timestamp to listener arrival, you can attach `producerSentAtEpochMillis` in a header/metadata and compute:

\[
T_{\mathrm{producerToListenerObserved}}
= t_{\mathrm{listenerClock}}-t_{\mathrm{producerClock}}
\]

However, this requires **NTP/PTP synchronization**, offset measurement, and error budgets. If manager and worker clocks drift by 100 ms while transit takes 10 ms, observed latency can be off by an order of magnitude.

Conventions:

- Intra-process durations: monotonic `nanoTime()`.
- Cross-process timestamps: UTC epoch + clock sync + documented offset/error budget.
- If the broker exposes enqueue/dispatch durations measured by **one broker clock**, prefer that metric for broker residence.
- Keep trace/span IDs; never subtract `nanoTime()` across two machines.
- When measured age is negative or metadata timestamps are missing, **increment an invalid/skew counter**—never clamp to 0 to make charts look pretty.

### 4.3. `JMSTimestamp` Is Not Actual Broker Enqueue Time

Per Jakarta Messaging, `JMSTimestamp` is normally stamped when the message is **handed to the provider for sending**; it is not guaranteed to be the exact moment the broker persists or dequeues it. Therefore:

```java
long timestampMs = message.getJMSTimestamp();
long listenerAgeMs = clock.millis() - timestampMs;
```

This yields **producer-to-listener age** (including clock skew, network, broker, and prefetch), **not broker-only queue residence**. `JMSTimestamp` can even be 0 if timestamps are disabled. `JMSRedelivered` flags repeated deliveries without telling you whether a worker already committed to the DB.

With **client prefetch**, the broker may report ready queue depth near 0 while dispatched messages sit waiting in the client buffer before the listener runs. Monitor **ready, in-flight/unacked, and consumer delay** together.

## 5. Which Latency Layer Is Your Performance Test Targeting?

Never simply say "measure JMS latency" and kick off a load test. Pick one of four explicit tiers:

| Test Tier | Includes | Intentionally Excludes | Valid Conclusion |
| --- | --- | --- | --- |
| **A. Broker transport microbaseline** | Producer→broker→consumer with fixed payload; optional echo | Business processor/DB | Transport/protocol topology overhead under load |
| **B. Serialization/deserialization** | DTO `ChunkRequest` → bytes → DTO | Broker/network (when benchmarked offline) | CPU, allocation, and message sizes |
| **C. No-op worker request–reply** | Manager send → broker → worker echo → reply → manager | DB and business rules | Full request/reply stack round-trip overhead in test setup |
| **D. Full Spring Batch distributed job** | Manager read, chunking, messaging, worker processing/commit, reply, JobRepository | Nothing excluded | End-to-end job SLOs and business correctness |

**Compare Tiers A–D to explain bottlenecks**, but never subtract p99(A) from p99(D) and call the remainder worker p99: **percentiles do not add or subtract directly** because each test has different populations, loads, serialization, and queueing.

### 5.1. A Broker-Only Test Is Not Enough to Pick an Architecture

A broker may blast 64-byte echo messages at huge speeds yet crawl on 2 MB serialized `ChunkRequest` payloads with persistent delivery, transaction commits, and replies. Conversely, an end-to-end test stalled on SQL locks does not prove the broker is weak.

To connect Tiers A–D, hold shared variables constant (broker cluster, TLS, network, producer concurrency, persistence) and **vary one factor intentionally at a time**.

### 5.2. "Middleware" Often Contains Multiple Queues

```mermaid
flowchart LR
    M["Manager IntegrationFlow"] --> O["Outbound channel"]
    O --> B[("Broker queue: ready/unacked")]
    B --> P["Consumer prefetch/client buffer"]
    P --> I["Inbound channel / adapter"]
    I --> E["Worker executor / QueueChannel"]
    E --> W["Processor + ItemWriter"]
    W --> RB[("Reply channel / broker")]
    RB --> RC["Manager reply consumer"]
    RC --> M
```

This diagram shows **potential** buffers, not a claim that Spring Batch 5.2 creates a `QueueChannel` or executor on every remote worker by default. When running tests, map your **actual** topology so you know which `DirectChannel`, `ExecutorChannel`, `QueueChannel`, JMS listener, and layers messages traverse.

`DirectChannel` normally invokes handlers synchronously on the caller thread, whereas `ExecutorChannel`/`QueueChannel` shift execution boundaries and can introduce queue wait. Thus **merely changing a Spring Integration channel type** can alter latency even with identical broker, worker code, and chunk size.

## 6. Experimental Design: Hypotheses, SLOs, and Baselines

A credible benchmark starts with a **falsifiable question**. For example:

> With persistent JMS delivery and four workers, 95% of request/reply cycles complete under 500 ms at 80 `ChunkRequest`/s, request timeouts stay below 0.1%, zero logical operations are lost, and p99 stays under 2 seconds over 30 minutes of steady state.

Numbers are **example SLOs**. A nightly batch job may prioritize throughput and recovery; a near-real-time job may demand tight tail latency.

### 6.1. Experimental Question Matrix

| Hypothesis | Metrics to Confirm or Falsify | Variable Changed |
| --- | --- | --- |
| Broker persistence is the bottleneck | Send API p95, broker enqueue/commit latency, disk I/O, throughput | Persistent vs. non-persistent **in an isolated test** |
| Serialized chunks are too large | Bytes/message, serialize CPU, heap/GC, publish p99, consumer deserialize p99 | 1 KB, 64 KB, 512 KB, 2 MB payloads |
| Worker concurrency is insufficient | Broker ready age climbs, CPU/DB still have headroom, workers 100% busy | Consumers 1, 2, 4, 8 |
| Broker prefetch hides backlog | Broker ready drops while producer→listener age climbs | Prefetch/credit 1, 10, 100 |
| Reply channel is congested | Workers finish fast while manager receives replies slowly | Reply consumers, channel limits, broker routing |
| Network/TLS adds latency | RTT, retransmits, TLS CPU, request–reply p99 | Same-host/same-zone/cross-zone; TLS on/off if allowed |
| DB is slow, not middleware | Worker DB wait dominates RTT while broker ready age is tiny | No-op echo vs. real worker |
| Manager admission exceeds service rate | Offered rate > completion rate; queue age and timeouts rise together | Open-loop rate / in-flight cap |

Never change persistence, payload size, consumer count, and network routing in one A/B comparison and claim "JMS handles 1,000 chunks/s"—you won't know which variable mattered.

### 6.2. Lock Down a Measurement Contract

```yaml
experimentId: middleware-latency-v1
stack: spring-batch-5.2 / spring-integration / jakarta-jms
scenario: request-reply-noop
measurement: producer-call-start-to-reply-receive
clock: System.nanoTime within manager JVM
population: all accepted logical requests, including timeouts
payloadBytes: measured after serialization
persistence: persistent
transactionMode: explicit in experiment manifest
consumerConcurrency: 4
inflightLimit: 64
targetOfferedRatePerSecond: 80
warmupSeconds: 120
steadyStateSeconds: 900
drainSeconds: 120
reported:
  - p50/p95/p99/max latency of completed requests
  - total/offered/accepted/completed/timed-out/rejected
  - throughput of unique business completions
  - broker ready/unacked/oldest age
  - worker CPU/heap/DB connections
```

This is an **illustrative experiment description**, not a config auto-parsed by Spring Boot. Whenever broker implementations or versions change, record provider name, protocol, cluster topology, durability mode, disk/storage class, network RTT, and provider-imposed quotas.

### 6.3. Baselines Must Cover Both Low and High Load

Run phases in order:

1. **Idle/no contention:** one producer, one consumer, small payload; establishes floor latency.
2. **Warm steady state:** initialized connections, warmed caches, steady publish rate; establishes normal latency.
3. **Ramp-up:** step offered rate up toward capacity.
4. **Saturation:** hold offered rate above service rate for a **controlled** interval.
5. **Drain:** stop sending new requests and measure backlog drain duration.
6. **Recovery/failover:** kill a worker or induce broker/network failure, then verify replay and idempotency.

Never use the very first message send as production p99; cold starts include class loading, TLS handshakes, connection setup, JVM JIT, broker metadata caches, and queue initialization.

### 6.4. Open-Loop vs. Closed-Loop Drivers

**Closed-loop:** `N` clients each send a request and wait for a reply before sending the next. When responses slow down, submission rate drops automatically. That provides **natural backpressure**, yet can **mask capacity collapse** because offered load shrinks right when latency spikes.

**Open-loop:** producer emits requests at a **target rate independent of reply time**. This exposes saturation, but requires bounded admission/in-flight caps and policies when target pace cannot be met. If the generator falls behind, log **scheduled vs. actual submit timestamps** and offered/sent/rejected counts—never silently drop requests to clean up charts.

For Batch workloads, run **both**:

- Closed-loop to model bounded in-flight manager requests.
- Rate-controlled open-loop to pinpoint where queues begin growing unstably.

**Coordinated omission:** if a generator only measures requests sent after prior requests finish, a long stall **omits samples for work that should have been sent**. Report scheduled arrival rate, queued/rejected/timed-out counts, and full-population duration rather than completed-only histograms.

## 7. Building a Comparable Test Environment

### 7.1. Isolate Components

Minimal environment:

```text
Load generator(s) ──> broker request destination
                             |
                   no-op worker / real worker
                             |
                    broker reply destination
                             |
                      response collector

Metrics sidecar:
  broker metrics + consumer metrics + JVM metrics
  DB metrics (real-worker scenarios only)
  clocks/NTP monitoring
```

Never run the load generator on the same constrained CPU as the broker, accidentally **stealing CPU** and creating artificial latency. If forced onto one machine for a microbaseline, label it "same-host diagnostic" and never extrapolate it to multi-node production.

### 7.2. Document Equivalences and Differences

| Dimension | Baseline Must Record |
| --- | --- |
| Manager/worker versions | Java/JDK, Spring Batch/Integration, JMS driver |
| Broker | Product, version, node count, replication/quorum, storage class |
| Topology | Queue names, routing, partitions/groups, consumer count |
| Security | TLS, authentication, certificates, encryption overhead |
| Producer | Persistent mode, transactions, confirms, pooling, concurrency |
| Consumer | Sessions, concurrency, prefetch, ACK semantics, retry/DLQ |
| Serialization | JSON/Avro/Java serialization, compression, schema version |
| Data | Item size distribution, items/chunk, object nesting |
| Network | Bandwidth, RTT, MTU, cross-AZ/region, packet loss |
| DB | DB type/version, pool, indexes, lock profile, isolation |
| Resources | vCPU, memory, JVM heap/GC, cgroup CPU throttling |
| Observation | Clock sync, exporter scrape intervals, metric tags |

A laptop benchmark using an in-memory broker and 100-byte messages answers only a **laptop microbenchmark**. It reveals nothing about a replicated persistent broker handling 2 MB payloads in Kubernetes.

### 7.3. Test Data Must Match Production Shape

In remote chunking, each request carries multiple **items**, contribution metadata, and headers. Prepare:

- **Small / medium / large / p99** payloads matching production distribution.
- Null fields, Unicode, nested DTOs, optional fields, and versioned schemas.
- High-item-count small-byte chunks and low-item-count large-byte chunks.
- Highly compressible data vs. high-entropy data.
- Representative failure/timeout/retry ratios.

A benchmark testing `chunkSize=500` without measuring serialized bytes cannot compare workloads: 500 simple DTOs might be 50 KB, while 500 rich JSON records might be 5 MB.

### 7.4. Never Send Sensitive Production Data to Test Brokers

Use properly **anonymized or synthetic data**, keeping PII/secrets out of payloads, logs/traces, and DLQs. When matching production profiles, recreate size histograms and field shapes rather than copying raw customer records.

## 8. Java Practice: Measuring JMS Request–Reply with a No-Op Worker

To establish a **transport request–reply baseline**, set up a dedicated test destination like `bench.echo.requests`. The worker replies with a tiny payload without touching any DB. This experiment measures **the JMS request→reply path**, not real Spring Batch remote chunking throughput.

### 8.1. Required Dependencies and Components

A Spring Boot 3.x app typically uses:

- `spring-boot-starter-activemq` or a Jakarta Messaging-compatible broker JMS starter, chosen per broker.
- `spring-boot-starter-actuator` and `micrometer-registry-prometheus` to expose metrics.
- `spring-jms` (usually pulled in transitively by the JMS starter).
- JUnit 5 and an integration broker/container for tests.

No starter creates a **production-like broker cluster** by itself; configure `ConnectionFactory` against your test environment. `@EnableJms` or Boot auto-configuration plus a valid listener factory is required for `@JmsListener` to actually consume messages.

### 8.2. Configuring `JmsTemplate` for the Probe

```java
// MiddlewareProbeConfig.java
package example.batch.perftest;

import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.core.JmsTemplate;

@Configuration
@EnableJms
public class MiddlewareProbeConfig {

    @Bean("probeJmsTemplate")
    public JmsTemplate probeJmsTemplate(ConnectionFactory connectionFactory) {
        JmsTemplate template = new JmsTemplate(connectionFactory);
        template.setReceiveTimeout(5_000L);
        template.setExplicitQosEnabled(true);
        template.setDeliveryPersistent(true);
        return template;
    }
}
```

These settings **describe the probe only**. `setExplicitQosEnabled(true)` ensures `JmsTemplate`'s quality-of-service settings apply on send; producer `setDeliveryPersistent(true)` does not configure consumer ACKs, transacted sessions, or broker replication—configure those per provider. Spring Boot and connection factories also differ in pooling/caching, so record them during benchmarks.

### 8.3. Echo Worker

```java
// JmsEchoProbeWorker.java
package example.batch.perftest;

import jakarta.jms.Destination;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Component;

@Component
public final class JmsEchoProbeWorker {

    private final JmsTemplate template;

    public JmsEchoProbeWorker(
            @Qualifier("probeJmsTemplate") JmsTemplate template) {
        this.template = template;
    }

    @JmsListener(destination = "bench.echo.requests",
                 concurrency = "1-4")
    public void echo(Message request) throws JMSException {
        if (!(request instanceof TextMessage text)) {
            throw new JMSException("Probe expects TextMessage");
        }

        Destination replyTo = request.getJMSReplyTo();
        if (replyTo == null) {
            throw new JMSException("Missing JMSReplyTo");
        }

        String correlationId = request.getJMSCorrelationID();
        String input = text.getText();
        if (correlationId == null || correlationId.isBlank()) {
            throw new JMSException("Missing correlation ID");
        }

        template.send(replyTo, session -> {
            TextMessage reply = session.createTextMessage(
                    "ACK:" + input);
            reply.setJMSCorrelationID(correlationId);
            return reply;
        });
    }
}
```

This worker only echoes messages. It **does not simulate business DB rollbacks**, prove reply send and request ACK share a transaction, or simulate Spring Batch ordering/partition scopes. For benchmarks with specific durability requirements, configure listener sessions, redelivery, and reply persistence per broker—never infer distributed transactions from echo code.

### 8.4. Producer Measuring Round-Trip with a Monotonic Clock

```java
// JmsRoundTripProbe.java
package example.batch.perftest;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Component;

@Component
public final class JmsRoundTripProbe {
    private final JmsTemplate template;
    private final Timer success;
    private final Counter timeout;
    private final Counter errors;

    public JmsRoundTripProbe(
            @Qualifier("probeJmsTemplate") JmsTemplate template,
            MeterRegistry registry) {
        this.template = template;
        this.success = Timer.builder("batch.middleware.rtt")
                .tag("scenario", "echo")
                .tag("outcome", "success")
                .publishPercentileHistogram()
                .register(registry);
        this.timeout = Counter.builder("batch.middleware.timeout")
                .tag("scenario", "echo")
                .register(registry);
        this.errors = Counter.builder("batch.middleware.error")
                .tag("scenario", "echo")
                .register(registry);
    }

    public void sample() {
        String requestId = UUID.randomUUID().toString();
        long startedAt = System.nanoTime();

        try {
            Message response = template.sendAndReceive(
                    "bench.echo.requests", session -> {
                TextMessage request =
                        session.createTextMessage("ping");
                request.setJMSCorrelationID(requestId);
                request.setStringProperty(
                        "probeVersion", "echo-v1");
                return request;
            });

            if (response == null) {
                timeout.increment();
                return;
            }
            if (!(response instanceof TextMessage body)
                    || !requestId.equals(response.getJMSCorrelationID())
                    || !"ACK:ping".equals(body.getText())) {
                errors.increment();
                return;
            }

            success.record(
                    System.nanoTime() - startedAt,
                    TimeUnit.NANOSECONDS);
        } catch (Exception ex) {
            errors.increment();
            throw new IllegalStateException(
                    "JMS probe request failed", ex);
        }
    }
}
```

**Major limitation to document in reports:** `JmsTemplate.sendAndReceive(...)` uses a **temporary reply destination** under Spring JMS's request–reply helper. This is a **diagnostic probe** that may incur per-request temporary queue/consumer overhead and differs from production topologies where Spring Batch managers normally use a **long-lived reply destination/channel** with a dedicated correlation mechanism.

**Never take the probe's RTT and claim it is production middleware latency.** When moving to production-topology benchmarks, run **your actual outbound/inbound Spring Integration flows, converters, durable reply channels, correlation, and consumer sessions**. The goal of this snippet is an easily reasoned-about baseline with explicit error and timeout counters.

### 8.5. Never Measure Success Samples Alone

The Java sample above records `success` Timer **only for valid replies**. Timeouts and errors are counted separately. Reports must include:

```text
submittedRequests / targetScheduledRequests
successfulResponses
timedOutRequests
invalidResponses
sendFailures
rejectedAttempts
remainingInFlight
```

If 10% of requests time out, the latency histogram of the 90% successes **must not be reported as p99 of all requests**. You can track an elapsed-to-timeout histogram and deadline-violation counter under separate rules; never replace timeouts with 0 to drag the mean down.

### 8.6. Avoid Turning the Probe Itself into the Bottleneck

Each `sendAndReceive` call above is synchronous, blocking one thread per reply. To test high load, use a bounded pool of sender threads/in-flight slots or an async correlation collector. **Never spawn a new thread per request** or allocate millions of `Future`s and OOM before the broker ever saturates.

## 9. Load Generators: Bounded Concurrency, Arrival Rate, and Accurate Measurement

A good load generator offers **independent rate control, bounded resources, full outcome accounting**, and never masks latency behind its own client limits.

### 9.1. Java Closed-Loop Example with Explicit Backpressure

This test sends a bounded number of requests to the probe from Section 8. It is a **closed-loop harness** because once permits run out, the producer pauses until a prior request finishes.

```java
// BoundedJmsProbeHarness.java
package example.batch.perftest;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedJmsProbeHarness {
    private final JmsRoundTripProbe probe;

    public BoundedJmsProbeHarness(JmsRoundTripProbe probe) {
        this.probe = probe;
    }

    public Result run(int requestCount, int concurrency)
            throws InterruptedException {
        if (requestCount <= 0 || concurrency <= 0) {
            throw new IllegalArgumentException(
                    "requestCount and concurrency must be positive");
        }

        ExecutorService senders =
                Executors.newFixedThreadPool(concurrency);
        Semaphore slots = new Semaphore(concurrency);
        CountDownLatch done = new CountDownLatch(requestCount);
        AtomicInteger errors = new AtomicInteger();
        long started = System.nanoTime();

        try {
            for (int i = 0; i < requestCount; i++) {
                // Closed-loop backpressure: admission wait
                // sits outside probe.sample() RTT.
                slots.acquire();
                try {
                    senders.execute(() -> {
                        try {
                            probe.sample();
                        } catch (RuntimeException ex) {
                            errors.incrementAndGet();
                        } finally {
                            slots.release();
                            done.countDown();
                        }
                    });
                } catch (RuntimeException rejection) {
                    slots.release();
                    done.countDown();
                    errors.incrementAndGet();
                    throw rejection;
                }
            }

            if (!done.await(2, TimeUnit.MINUTES)) {
                throw new IllegalStateException(
                        "Load generator did not drain in time");
            }

            return new Result(
                    requestCount,
                    errors.get(),
                    Duration.ofNanos(
                            System.nanoTime() - started));
        } finally {
            senders.shutdownNow();
        }
    }

    public record Result(
            int submitted, int harnessErrors, Duration elapsed) {}
}
```

This harness demonstrates **bounded in-flight control** only. It **does not generate an independent arrival rate**, lacks warmup, does not support multi-node generators, and cannot accurately measure p99 under saturation. `JmsRoundTripProbe.sample()` currently throws only on transport exceptions; timeouts and invalid replies are counted **inside the probe** and return normally, so `harnessErrors` is not total business errors. Reports must also pull `timeout`/`error` counters from Micrometer.

If `senders.execute(...)` throws after some tasks were scheduled, `finally` calling `shutdownNow()` can drop queued tasks without firing `done.countDown()`. In this illustrative harness `newFixedThreadPool` queues internally; **never rely on it for durable handoff**. A production-grade load harness must manage draining, cancellation, and submitted vs. accepted accounting explicitly.

### 9.2. Achieving Open-Loop Rates with a Dedicated Clock Scheduler

Open-loop testing tracks:

```text
scheduledAtNano          : scheduled timestamp to emit request
actualSubmitAtNano       : actual timestamp producer called send
producerSchedulingDelay  : actualSubmit - scheduledAt
requestReplyRTT          : replyReceive - actualSubmit
```

If the generator falls behind, `actualSubmitAtNano` can lag seconds behind schedule. Do not measure RTT only for requests that made it out; report **offered/scheduled**, **accepted**, **rejected/dropped**, and **generator scheduling lag**.

A token-bucket rate limiter paces requests, but if send calls block and the generator falls behind, actual emitted rate drops. You can use a load tool supporting **constant arrival rates** and histograms, provided it supports instrumentation/correlation for your middleware and payload logic.

### 9.3. In-Flight Limits and Deadlines Are Two Separate Parameters

Suppose a producer allows at most 100 pending replies with a 10-second deadline:

- `inflightLimit=100`: cap on sent-but-unfinished requests at the client.
- `replyTimeout=10s`: per-request reply wait deadline.
- `offeredRate=50req/s`: intended submission pace per second.

These are not equivalent. When RTT climbs to 10 seconds with 100 in-flight slots, a closed-loop producer drops to roughly 10 req/s despite a 50 req/s target; that is **an effect of backpressure**, not proof the broker caps out at 10 req/s.

A fair test reports all three alongside why the target rate couldn't be sustained.

## 10. Measuring Serialization and Message Size Separately

In remote chunking, request size scales roughly as **chunk size × serialized item size** plus headers/metadata:

\[
S_{\mathrm{request}}\approx
C \times S_{\mathrm{serializedItem}}
+ S_{\mathrm{chunkMetadata}}
+ S_{\mathrm{headers}}
\]

`C` is the input item count in one request per commit interval/coordination; output item counts can differ when processors filter. Compression, null fields, nested objects, and protocol framing make serialized bytes nonlinear.

### 10.1. Offline Measurement with Jackson

If production uses JSON and Jackson:

```java
// SerializationProbe.java
package example.batch.perftest;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class SerializationProbe {
    private final ObjectMapper mapper;
    private final Timer serialize;
    private final Timer deserialize;

    public SerializationProbe(
            ObjectMapper mapper, MeterRegistry registry) {
        this.mapper = mapper;
        this.serialize = Timer.builder(
                    "batch.middleware.serialize.duration")
                .tag("codec", "json")
                .register(registry);
        this.deserialize = Timer.builder(
                    "batch.middleware.deserialize.duration")
                .tag("codec", "json")
                .register(registry);
    }

    public byte[] roundTrip(Object original, Class<?> type)
            throws JsonProcessingException {
        long t0 = System.nanoTime();
        byte[] bytes;
        try {
            bytes = mapper.writeValueAsBytes(original);
        } finally {
            serialize.record(
                    System.nanoTime() - t0,
                    TimeUnit.NANOSECONDS);
        }

        long t1 = System.nanoTime();
        Object restored;
        try {
            restored = mapper.readValue(bytes, type);
        } finally {
            deserialize.record(
                    System.nanoTime() - t1,
                    TimeUnit.NANOSECONDS);
        }

        if (restored == null) {
            throw new IllegalStateException(
                    "Deserialization produced null");
        }
        return bytes; // Use bytes.length when recording results.
    }
}
```

`Class<?>` typed deserialization suffices for illustration, but generic `ChunkRequest<T>` payloads suffer type erasure and require `JavaType`/`TypeReference` or **production-identical message converters**. Never measure offline Jackson and assume JMS `ObjectMessage`, Avro, or Kafka serializers share identical latency.

### 10.2. Measuring True "Bytes on the Wire"

`bytes.length` from Jackson is **application payload bytes**, not necessarily **wire bytes**. JMS adds message headers/properties, broker framing, TLS records, optional compression, and binary encoding. Always:

- Measure both pre-compression and post-compression sizes if compression is enabled.
- Use broker/network metrics to estimate wire bytes; never confuse Java string character length with UTF-8 byte length.
- Measure client allocation/GC and worker deserialization time.
- Report p50/p95/p99 **payload byte distributions**, not averages alone.
- Verify broker max message size policies and DLQ handling for oversized payloads.

Example assuming ~1 KiB per serialized item:

| Chunk Size | Approx. Raw Payload | Possible Impact |
| ---: | ---: | --- |
| 20 | 20 KiB | Many messages; high header/overhead ratio |
| 100 | 100 KiB | Often a balanced starting point |
| 500 | 500 KiB | Fewer requests, higher serialization/GC |
| 2,000 | 2 MiB | Must check message size caps, network, retry/replay |

These are **illustrative estimates**, not exact `ChunkRequest` sizes: object graphs, headers, encoding, and filtering govern actual sizes.

### 10.3. Never Confuse Serialization Bottlenecks with Business CPU

A no-op worker carrying production DTOs with high p99—while a 64-byte echo stays fast—points to **payload/codec/broker framing**. Still, capture CPU profiles on manager and workers to see whether time goes to Jackson, GC, copying, compression, or network rather than assuming codec slowness from message size alone.

## 11. Instrumenting Real Managers and Workers

For end-to-end tests, attach spans/metrics at **existing architectural boundaries** without altering business logic:

```mermaid
flowchart TB
    A["Manager: chunk formed"] --> B["Outbound integration flow / serializer"]
    B --> C[("Request broker")]
    C --> D["Worker inbound adapter/listener"]
    D --> E["Worker ChunkProcessor"]
    E --> F["Worker ItemWriter + DB commit"]
    F --> G["Worker outbound reply flow"]
    G --> H[("Reply broker")]
    H --> I["Manager reply handler/aggregation"]
    I --> J["JobRepository checkpoint/status"]
```

### 11.1. Suggested Metric Names and Boundaries

| Application Metric | Start → End | Meaning |
| --- | --- | --- |
| `batch.middleware.producer.send` | Before → after outbound send API | Producer API call duration; may include blocking/pool wait |
| `batch.middleware.request.age` | Producer-stamped timestamp → worker listener entry | Cross-process age; sensitive to clock skew |
| `batch.middleware.broker.queue.residence` | Broker enqueue → dispatch | Use only when broker provides trustworthy semantics |
| `batch.middleware.worker.deserialize` | Start → end of payload decoding | Codec/allocation overhead |
| `batch.middleware.worker.service` | Worker request handling → business DB commit | Processing time, not pure middleware |
| `batch.middleware.reply.publish` | Before → after sending reply | Outbound reply latency |
| `batch.middleware.request.reply.rtt` | Manager dispatch → manager reply handler | Full round-trip including worker |
| `batch.middleware.reply.accounting` | Manager receives reply → progress/checkpoint update | Manager callback/metadata |
| `batch.middleware.request.timeout` | Counter on deadline expiry | Outcome, **not a successful duration sample** |
| `batch.middleware.request.redelivered` | Counter on duplicate delivery | Tracks durability/restart impact and noise |
| `batch.middleware.broker.pending.age` | Oldest unprocessed message on broker | Catches requests stuck before listeners |

These are **suggested metric names**—Spring Batch 5.2 does not export all of these out-of-the-box. Spring Batch provides `spring.batch.job`, `spring.batch.step`, `spring.batch.chunk.write`, etc., which do not isolate transport/broker latency on their own.

### 11.2. Attaching an Observation Handler in Spring Integration

For messages carrying `probeSentAtEpochMs`, an interceptor/handler can measure age at worker **ingress**:

```java
// WorkerIngressAgeProbe.java
package example.batch.perftest;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Clock;
import java.util.concurrent.TimeUnit;
import org.springframework.messaging.Message;

public final class WorkerIngressAgeProbe {
    private final Clock clock;
    private final Timer age;
    private final Counter invalid;

    public WorkerIngressAgeProbe(
            Clock clock, MeterRegistry registry) {
        this.clock = clock;
        this.age = Timer.builder(
                    "batch.middleware.request.age")
                .tag("boundary", "producer-to-worker-ingress")
                .publishPercentileHistogram()
                .register(registry);
        this.invalid = Counter.builder(
                    "batch.middleware.timestamp.invalid")
                .register(registry);
    }

    public void observe(Message<?> message) {
        Object raw = message.getHeaders()
                .get("probeSentAtEpochMs");
        if (!(raw instanceof Number sentAt)) {
            invalid.increment();
            return;
        }

        long milliseconds = clock.millis() - sentAt.longValue();
        if (sentAt.longValue() <= 0 || milliseconds < 0) {
            invalid.increment();
            return;
        }
        age.record(milliseconds, TimeUnit.MILLISECONDS);
    }
}
```

**This is a probe fragment** intended for invocation at the **start of the actual inbound `IntegrationFlow`** (before handing off to an executor). Ensure the message converter/broker adapter preserves the header; Spring Messaging headers do not automatically map 1:1 to JMS properties.

This measurement **does not represent broker-only queue residence**; it includes producer send, network, broker, prefetch, and clock offset. If broker-native queue time is available, keep **both metrics separate** rather than subtracting them into negative values or mislabeling them.

### 11.3. Correlation and Trace IDs Are Not Business Operation IDs

A `ChunkRequest` must carry enough metadata for the manager to correlate its matching `ChunkResponse` under Spring Batch Integration. Distinguish:

| ID | Used For | Never Infer |
| --- | --- | --- |
| `jobExecutionId` | Job execution run | Unique business operation |
| `stepExecutionId` | Partition step attempt | Default remote chunking reply ordering |
| `requestSequence` / chunk sequence | Matching request/reply within job context | Global event sequence |
| `JMSCorrelationID` | Transport request/reply correlation | DB-side business idempotency |
| `traceId/spanId` | Path observability | Exactly-once guarantees |
| `businessOperationId` | Preventing double effects / reconciliation | Broker receipt or worker ownership |

Trace IDs can change across redeliveries and retries; to identify **one logical request across attempts**, attach a stable application request identity. Never treat `JMSMessageID` alone as the business source of truth.

### 11.4. Prevent Metrics from Slowing Middleware Down

Never invoke a remote HTTP monitoring endpoint **per message** from a listener before ACKing. Use in-process Micrometer with async scrape/export, controlled span sampling, bounded telemetry queues, and low-cardinality tags.

Good tags: `scenario`, `channel=request/reply`, `outcome`, `workerGroup`, `payloadBand`. Dangerous tags: per-message `messageId`, `traceId`, `orderId`, `JobExecutionId` in long-lived time series.

To debug a specific request, put IDs in **structured logs and traces**, never minting a fresh Prometheus time series per request.

## 12. Middleware Latency Test Matrix

A thorough test suite covers critical axes **without blindly testing every combination**. Establish a baseline, vary one axis at a time, then test suspected interactions.

### 12.1. Configuration Matrix

| Axis | Values to Test (Illustrative) | Risk to Uncover |
| --- | --- | --- |
| Payload size | 1 KiB / 64 KiB / 512 KiB / 2 MiB | Serialization, max message size, allocation, GC |
| Items/chunk | 10 / 100 / 500 / 2,000 | Messages/job, broker overhead, and replay window |
| Producer concurrency | 1 / 4 / 8 / 16 | Connection/session contention |
| Consumer concurrency | 1 / 2 / 4 / 8 / 16 | Queue drain vs. DB contention |
| In-flight requests | 16 / 64 / 256 | Bounded admission, manager memory |
| Prefetch/credit | 1 / 10 / 100 | Consumer buffers, fairness, hidden backlog |
| Broker durability | Persistent / non-persistent | Latency vs. durability trade-off |
| Producer/consumer transactions | Non-transacted / local transacted | Commit/ACK overhead, redelivery |
| Routing | Request-only / request–reply | Reply queue bottleneck |
| Network | Same-zone / cross-zone / delayed link | RTT and packet-loss sensitivity |
| TLS | On / off where test policy permits | Handshake vs. steady-state encryption cost |
| Broker topology | Single-node / replicated cluster | Quorum/storage/network cost, availability |
| Worker behavior | No-op / CPU-bound / DB-bound | Transport floor vs. real service time |
| Input distribution | Uniform / bursts / skew / poison requests | Queue starvation, tail latency |
| Failure mode | Worker kill / broker restart / network partition | Redelivery, unknown commits, recovery |

**Never collapse all 14 axes into a full Cartesian product** without a clear hypothesis; run counts explode and become hard to interpret. Screen axis by axis, then run focused interaction experiments.

### 12.2. Concrete Test Schedule Example

Example for JMS remote chunking using persistent delivery:

| Run | Payload | Workers | Offered Rate | Duration | Purpose |
| --- | --- | ---: | ---: | --- | --- |
| A | 1 KiB | 1 | 1 req/s | 5 min | Floor latency, warm/cold |
| B | 64 KiB | 4 | 40 req/s | 15 min | Normal-load baseline |
| C | 64 KiB | 4 | 80 req/s | 15 min | Locate knee point |
| D | 64 KiB | 4 | 120 req/s | 10 min | Bounded saturation |
| E | 512 KiB | 4 | 40 req/s | 15 min | Payload sensitivity |
| F | 64 KiB | 8 | 80 req/s | 15 min | Worker concurrency |
| G | 64 KiB | 8 | 80 req/s | 15 min | Lower prefetch, other vars fixed |
| H | 64 KiB | 4 | 80 req/s | 15 min | Worker/broker failover |
| I | Production-like | 4 | Per plan | Full `JobInstance` | Full Spring Batch correctness |

Run G must document the **exact new prefetch value**; merely listing it next to F is not reproducible. Run H needs a failure-injection runbook specifying kill timing, in-flight requests, and active broker durability policies.

### 12.3. Measure at Least Three Load Regimes

**Low load:** latency dominated by protocol, serialization, network, and listener scheduling.

**Near-saturation load:** queue wait and resource contention begin rising; locate the knee between throughput and p99.

**Over-capacity load:** offered rate exceeds service capacity persistently; queues grow, timeouts/rejections appear, and latency of successful requests suffers **survivor bias**.

Never call a configuration "production-ready" if it was only fast at low load, or if the test paused the producer when the broker slowed down while reporting steady "per-completed-request" throughput.

## 13. Reading Latency Distributions and Throughput Properly

### 13.1. Mean, p50, p95, p99, and Maximum

Suppose 100,000 valid request–reply successes occur:

| Metric | Meaning |
| --- | --- |
| Mean 80 ms | Average across measured population |
| p50 50 ms | Half of samples ≤ 50 ms |
| p95 170 ms | ~95% of samples ≤ 170 ms |
| p99 450 ms | ~99% of samples ≤ 450 ms |
| Max 3.2 s | A few extreme outliers occurred |
| Timeout 200 / 100,200 offered | Requests without a valid reply before deadline |

**These numbers are hypothetical**, and p95/p99 cover **only Timer-recorded successes**. With timeouts tracked separately, claiming "p99 of all requests is 450 ms" is inaccurate because timed-out requests lack completed latency observations.

### 13.2. Why Sample Counts and Multiple Runs Matter

With only 100 samples, p99 reflects one of the last couple of observations and fluctuates wildly. To evaluate tail latency properly, collect:

- Adequate samples per combination (e.g., **10,000–100,000+** depending on SLO, load, and desired precision).
- Multiple repetitions to observe inter-run variance.
- Clear separation of warmup/cold-start from steady state.
- Confidence/uncertainty intervals when using statistics for decisions.
- Error/timeout counts alongside histogram sample counts.

Never claim an "exact p99 = 20 ms" from a 30-request run. A run with 100,000 responses and 20 errors must still report both rather than silently dropping errors.

### 13.3. Use Little's Law Only in Steady State

For a queue in equilibrium:

\[
L_q \approx \lambda_{\mathrm{throughput}} W_q
\]

If consumers start processing roughly **100 requests/s** and the broker ready queue averages **200 messages**, average queue wait approximates **2 seconds** under consistent boundaries and populations.

However:

- It yields an **average**, never p99.
- Ready queue length may exclude prefetched/unacked messages.
- When broker backlog grows steadily, the system is not in equilibrium.
- Retries/redeliveries make delivery-attempt `λ` differ from unique logical requests.

During overload, examine **arrival vs. completion rates, queue depth slope, oldest pending age, DLQ, and timeouts**. Never apply Little's Law across counters from mismatched populations.

### 13.4. Bounded Backlog and Time to Fill

Suppose offered rate `λ = 180 req/s` and service rate `μ = 120 req/s` for 20 seconds:

\[
\Delta Q \approx (\lambda-\mu)\times 20 = 1200\ \text{requests}
\]

With a queue/admission capacity of 600 starting empty, it reaches capacity after roughly:

\[
t_{\mathrm{full}} \approx \frac{600}{180-120}=10\ \text{s}
\]

This is an **approximation**, not a deterministic forecast. Brokers have layered queues, backpressure, and in-flight buffers. The test's goal is observing **what happens when full**: producer blocking, send timeouts, rejections, disk spill, broker memory pressure, or crashes.

### 13.5. Message Throughput Differs from Business Throughput

`requests/s` can rise when requests are redelivered repeatedly. `reply/s` can likewise include duplicate responses or worker-failed requests.

For full Batch tests, the key metric is:

\[
R_{\mathrm{useful}} =
\frac{\text{unique business operations committed}}
{\text{elapsed seconds}}
\]

Unique logical operation IDs live in the **source manifest** and **target DB ledger**. Never sum `WRITE_COUNT` across all `StepExecution` attempts or `JMS deliveries` as unique completed work.

### 13.6. End-to-End Latency Budget

Example request with a **2-second** p99 target:

```text
Manager serialization/send       budget  100 ms
Broker + prefetch wait           budget  350 ms
Worker deserialize + process/DB  budget 1200 ms
Reply path                       budget  200 ms
Manager accounting               budget  150 ms
Total illustrative budget               2000 ms
```

**This is a design budget**, not a probability identity. `p99(A) + p99(B)` does not equal `p99(A + B)` due to differing distributions and correlations. Measure **end-to-end p99 per logical request**, then inspect child spans in slow traces to find where time actually goes.

## 14. Prometheus/Grafana: Metrics That Belong Side by Side

| Panel | Metric | Meaning |
| --- | --- | --- |
| Producer | `sent/s`, `send errors/s`, send latency p95/p99 | Is the manager blocking while publishing? |
| Broker ready | Queue depth, oldest ready age, enqueue/dequeue rate | Is the broker holding unprocessed messages? |
| Broker in-flight | Unacked/delivered/prefetched, redeliveries, DLQ | Is `ready=0` hiding client backlog? |
| Request ingress | Producer→listener age p50/p95/p99 | Delay until listener starts |
| Worker | Process+DB commit p95/p99, CPU/GC, active workers | Service time and consumption capacity |
| JDBC | Hikari active/pending, acquire latency, lock wait | Are workers slowed by the DB rather than the broker? |
| Reply | Reply queue age, manager inbound latency, pending correlations | Is the manager keeping up with replies? |
| End-to-end | Request–reply p50/p95/p99, timeout ratio | Full request experience |
| Job | Job wall-clock, partitions/chunks completed, unique commits/s | Business SLOs |
| Reliability | Rejected, expired, requeued, DLQ, missing/duplicate logical IDs | Is correctness being traded for speed? |

### 14.1. Illustrative PromQL for RTT p95

Assuming Micrometer Timer `batch.middleware.rtt` from Section 8 exports to Prometheus with histogram buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(batch_middleware_rtt_seconds_bucket{
      scenario="echo", outcome="success"
    }[5m])
  )
)
```

And for the Counter:

```promql
sum(
  rate(batch_middleware_timeout_total{
    scenario="echo"
  }[5m])
)
```

Actual exported metric names and suffixes vary by registry and naming convention. **Check `/actuator/prometheus` directly** rather than assuming `_bucket` exists if histograms aren't enabled or supported. An echo histogram is only a **baseline**, not a production Spring Batch metric unless real flows are instrumented.

### 14.2. Tag Design

Low-cardinality tags:

```text
scenario = echo | serialization | real-worker
channel  = request | reply
outcome  = success | timeout | error
payload  = tiny | small | medium | large
workerGroup = orders-v2
brokerCluster = perf-az1
```

Never attach per-run `requestId`, `JMSMessageID`, `traceId`, `accountId`, or `jobExecutionId` to every Timer/Gauge; that triggers **cardinality explosion**. Put request-level IDs in traces/logs with appropriate retention and access controls.

### 14.3. Never Let Grafana Show Fake Low Latency While All Requests Wait

Histograms record only requests that **received a reply**. When queues stall, queued requests produce no RTT samples in the current window. Always display alongside:

- `inflightRequests` and oldest pending request age.
- Broker ready/unacked and consumer backlog.
- Timeout/error/rejection ratios.
- Successful sample count.
- Unique logical operation completion rate.

When a histogram has no new samples, render **no data**—never drop p99 to 0 ms or hold stale values without a freshness indicator.

## 15. End-to-End Spring Batch Testing Without Losing Correctness

After establishing broker baselines and no-op worker RTT, measure a **real `JobInstance`** with manager/workers running `ChunkRequest`, `ChunkResponse`, `JobRepository`, and DB transactions.

### 15.1. Data Manifest

Example test run:

```text
experimentId = remote-chunking-2026-11-26-A
jobName = normalizeOrders
inputSnapshot = orders-perf-v5 (immutable)
uniqueSourceOperations = 200,000
chunkSize = 200
plannedRequestsIdeal = 1,000
workers = 4
consumerConcurrency = 4
broker = JMS persistent request+reply
businessDB = PostgreSQL staging
idempotency = (tenantId, orderEventId) unique ledger
```

`plannedRequestsIdeal=1,000` is an **ideal count assuming zero filters, zero errors, and 200 items per chunk**. Real Spring Batch runs may have a smaller trailing chunk, retries/redeliveries, or control messages depending on integration wiring. Never treat ideal request count as ground truth for broker traffic.

To compare chunk sizes, lock **input snapshot**, business-effect definition, reader/processor/writer versions, SQL indexes, transaction manager, and skip policies. Each benchmark run should target an isolated dataset/tenant or undergo controlled DB reset; if the second run hits writer deduplication on every row, throughput comparisons become invalid.

### 15.2. Separating Four Milestones in the Manager

For remote chunking:

```text
Manager:
  T0 create chunk and ChunkRequest
  T1 integration outbound send called
  T2 outbound send returns
  T3 correlated ChunkResponse received
  T4 manager has accounted for response/checkpoint
```

Measure `T2 - T1` for outbound send API duration, `T3 - T1` for manager request/reply round-trip, and `T4 - T3` for result accounting. When awaiting multiple concurrent replies, never time a `ChunkResponse` using `System.nanoTime` from a different request; use a **correlation context per logical request** and evict pending entries on timeout/cancellation.

**Never retain huge raw `ChunkRequest<T>` objects inside a timer map** while awaiting replies: retaining them creates memory pressure. Store only a tiny metadata record: logical request ID, start `nanoTime` (valid within that manager JVM only), payload byte band, and attempt number.

### 15.3. Separating Three Milestones in the Worker

```text
Worker:
  W0 listener enters / message received
  W1 deserialization completes; ChunkProcessor starts
  W2 ItemWriter / business transaction commits
  W3 reply publication attempted / confirmed by API
```

If workers hand off asynchronously after `listener entry`, measure **internal executor queue wait** as well rather than attributing all of `W1 - W0` to serialization. For the DB, separate **connection acquire wait, SQL/lock wait, and commit latency**.

**A successful reply reaching the manager does not guarantee all business items committed cleanly** if writers skip/filter, trigger partial external effects, or use a separate DB transaction from the broker. Always reconcile operation IDs.

### 15.4. SQL Reconciliation of Logical Operations

Suppose you have source and ledger tables:

```sql
CREATE TABLE perf_source_operation (
    experiment_id VARCHAR(120) NOT NULL,
    tenant_id BIGINT NOT NULL,
    operation_id VARCHAR(120) NOT NULL,
    PRIMARY KEY (experiment_id, tenant_id, operation_id)
);

CREATE TABLE perf_applied_operation (
    experiment_id VARCHAR(120) NOT NULL,
    tenant_id BIGINT NOT NULL,
    operation_id VARCHAR(120) NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (experiment_id, tenant_id, operation_id)
);
```

In the **experiment**, the writer should insert `perf_applied_operation` **inside the same DB transaction as the business effect** or use an equivalent confirmation source. Never insert the marker before business commit in a separate transaction, or crashes will falsely report completion.

SQL to find uncommitted operations:

```sql
SELECT s.experiment_id, s.tenant_id, s.operation_id
FROM perf_source_operation s
LEFT JOIN perf_applied_operation a
  ON a.experiment_id = s.experiment_id
 AND a.tenant_id = s.tenant_id
 AND a.operation_id = s.operation_id
WHERE s.experiment_id = :experimentId
  AND a.operation_id IS NULL;
```

Expect **zero rows** unless test policy permits approved skips. If skips are permitted, the manifest must define the expected-success set separately and record skip reasons; never treat missing items as success.

A primary key blocks duplicate marker rows, yet **does not automatically stop double side effects** if business writes execute before the marker insert/check or under a different transaction manager. Tests must prove business effects and markers are **atomic**.

### 15.5. Attempt Metadata

In Spring Batch 5.2, `BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` provide job/step statuses and counters:

```sql
SELECT je.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.STATUS AS job_status,
       se.STEP_NAME,
       se.STATUS AS step_status,
       se.READ_COUNT,
       se.WRITE_COUNT,
       se.FILTER_COUNT,
       se.COMMIT_COUNT,
       se.ROLLBACK_COUNT,
       se.READ_SKIP_COUNT,
       se.PROCESS_SKIP_COUNT,
       se.WRITE_SKIP_COUNT,
       se.START_TIME,
       se.END_TIME
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.JOB_EXECUTION_ID, se.STEP_NAME;
```

**Never sum `READ_COUNT`/`WRITE_COUNT` across all `StepExecution` attempts and call that unique logical operations.** On restart, chunks or requests can replay. Framework counters measure attempts, whereas the business ledger measures unique committed effects.

## 16. Fault Injection: Middleware Must Be Correct Under Faults, Not Just Fast

Middleware latency in distributed systems ties directly to **redelivery, ACKs, retries, out-of-order replies, and recovery**. Performance tests must cover representative failure windows.

### 16.1. Fault Matrix

| Simulated Fault | Injection Point | What to Measure | Correctness Invariant |
| --- | --- | --- | --- |
| Worker killed pre-DB commit | Request reached worker, chunk uncommitted | Redelivery delay, restart time, DLQ | No partial business effects outside TX |
| Worker killed post-DB commit, pre-ACK | DB committed, broker ACK missing | Duplicate delivery, response timeout | Idempotent writer, zero double commits |
| Worker reply lost | DB committed, manager missed response | Pending correlation age, retry/timeout | Reconcile before blind replay |
| Broker restarted | Ready/in-flight messages present | Recovery time, backlog drain, persistence | Durable requests intact or explicitly reported |
| Broker leader/quorum failover | During persistent publish | Send tail latency, producer timeouts | Unknown outcomes reconciled, never assumed rolled back |
| Network partition manager→broker | Partial send failures/timeouts | Reconnect, producer in-flight memory | Zero silently dropped requests |
| Network partition worker→reply broker | Business DB already committed | Reply retry, manager timeout | Business effect never applied twice |
| Consumer prefetch too high | One worker stalls/hangs | Ready vs. unacked, listener age | No unbounded starvation; bounded recovery |
| Poison message | Deserialization/validation fails | Redelivery attempts, time to DLQ | Quarantined/audited, never blocks job forever |
| Business DB deadlock | Worker writer rolls back | Retry overhead, request RTT p99 | Transaction rolls back, bounded retries |
| Hikari pool exhausted | Worker waiting for JDBC connection | DB acquire wait, broker unacked | Never ACKs early and loses work |
| Manager crashes | Requests already in broker | Restart, reply correlation, pending state | Exact `JobInstance` and checkpoints |
| Duplicate response | Reply redelivered | Duplicate reply count, aggregator behavior | Chunk completion never double-counted |
| Out-of-order response | Request #12 finishes before #11 | Reply ordering, manager correlation | Correct chunk contributions and business order |
| Clock skew | Consumer epoch clock skewed | Invalid timestamp counters | Never clamped negative to fake low latency |
| Payload exceeds limit | Broker rejects oversized message | Send errors, DLQ/message size | Requests never dropped silently |

Failures *after DB commit but before ACK/reply* are especially critical: when the broker redelivers, a worker may reprocess **the exact same logical operation**. For an order that must be charged once, the test passes only if **the DB ledger or downstream idempotency** prevents double charging.

### 16.2. Controlling Fault Injection Scope

Run only in staging/chaos environments with test data:

1. Isolate source snapshots and target DBs.
2. Use dedicated benchmark broker queues/destinations with controlled TTL and retention.
3. Have stop triggers, recovery procedures, and test artifact cleanup ready.
4. Monitor broker health, disk usage, DLQs, and connection counts.
5. Verify old workers are stopped/fenced before replaying work.

Never restart a production broker handling live traffic just for a latency number, purge queues losing real requests, or delete `BATCH_*` metadata to re-run from scratch.

### 16.3. Expected Latency During Failover

When a worker dies, an in-flight request may wait until **visibility/consumer redelivery timeout** before redelivery. That duration **must not be hidden** from end-to-end job SLOs. Still, report **steady-state latency** and **recovery latency** separately, since those two distributions serve different decisions.

An SLO might specify:

```text
Steady-state request/reply p99: <= 2s
Failure recovery:
  no missing operations
  no duplicate business effects
  job resumes within specified RTO
  DLQ stays within reviewed policy
```

These numbers are **illustrative**. If a no-op worker meets 2 seconds while the real worker misses it, inspect service/DB; if even the no-op worker stalls during broker failover, inspect transport, quorum, reconnects, and producer retries.

## 17. JUnit and Integration Tests for Measurements

### 17.1. Unit Test: Timeouts Must Not Record as Success Latency

A common observability bug: `JmsTemplate.sendAndReceive(...)` times out returning `null`, yet code still records a "success" Timer of 5 seconds. That falsifies success rates and corrupts histogram semantics.

With JUnit 5 and Mockito from Spring Boot's test starter:

```java
// JmsRoundTripProbeTest.java
package example.batch.perftest;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.jms.core.MessageCreator;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class JmsRoundTripProbeTest {

    @Test
    void timeoutDoesNotInflateSuccessTimer() {
        JmsTemplate template = mock(JmsTemplate.class);
        when(template.sendAndReceive(
                eq("bench.echo.requests"),
                any(MessageCreator.class)))
                .thenReturn(null);

        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            JmsRoundTripProbe probe =
                    new JmsRoundTripProbe(template, registry);

            probe.sample();

            assertEquals(1.0,
                    registry.get("batch.middleware.timeout")
                            .counter().count());
            assertEquals(0L,
                    registry.get("batch.middleware.rtt")
                            .tag("outcome", "success")
                            .timer().count());
        }
    }
}
```

This test proves **outcome metric semantics in the probe**; it does not prove JMS latency, broker availability, or delivery guarantees. Also test **reply correlation mismatches**, send exceptions, and duplicate replies.

### 17.2. Integration Test with a Real Broker

A proper integration test (Testcontainers or staging broker) should:

1. Start a Jakarta JMS-compatible broker with **persistent storage**, not just a mocked `JmsTemplate`.
2. Create `bench.echo.requests` and reply destinations for the test topology without touching production queues.
3. Start one producer and at least two consumers; verify reply correlation.
4. Warm up, then send 10,000 requests under bounded concurrency.
5. Collect client Timers/counters, broker metrics, and actual message ages.
6. Verify every accepted request gets a recorded reply, timeout, or error outcome—**zero lost from accounting**.
7. Kill a consumer mid-run; verify redelivery and duplicate handling.
8. Close contexts and connections; verify zero orphan queues or temp destinations remain.

Never put latency assertions like `assert(p99 < 10ms)` into shared CI running noisy containers: results fluctuate with JIT and host contention. Unit tests verify **instrumentation logic**; integration tests verify **correctness and durability**; performance thresholds run in controlled environments against known baselines with defined margins.

### 17.3. Full Spring Batch Scenario

A demo job includes:

- `ItemReader` over an immutable 10,000-operation input.
- Manager remote chunking step, `chunkSize=100`.
- Pure worker `ItemProcessor` and idempotent DB writer.
- Production-style JMS request/reply queues.
- JDBC `JobRepository` (supporting restarts).
- A post-worker reconciliation step.

Run a passing baseline, then crash workers **before** and **after** business commits, restart the exact `JobInstance`, and verify all **10,000 logical operations** took effect exactly once, even if delivery counts exceed 100.

If data correctness fails, **never pick a middleware configuration just because it is fastest**. Performance tuning must never silently alter ACK semantics, deduplication, or restartability.

## 18. Case Studies: How to Tell Whether Middleware Is Truly the Bottleneck

The scenarios and numbers below are **hypothetical illustrations** for interpretation practice, not measurements from any real system.

### 18.1. Case A — Broker Queue Wait Climbs While Worker DB Is Idle

Metrics:

```text
Chunk size              : 100
Request arrival         : 120 requests/s
Worker completed        : 70 requests/s
Broker ready            : rising steadily
Oldest message age      : climbed from 0.2s to 15s
Worker CPU              : 35%
Business DB connections : 30% used
Reply queue             : nearly empty
```

Preliminary diagnosis:

1. Arrival exceeds completion → rising queue backlog makes sense.
2. Yet worker CPU is low and the DB has spare headroom → inspect **consumer concurrency, listener sessions, broker delivery caps, prefetch, and executor queues**.
3. Workers may be capped at just two consumers even across multiple pods.
4. Raising consumer concurrency **in a controlled step** may help, provided you verify locks, thread safety, DB pool capacity, and useful throughput afterward.

Never conclude "bump consumers to 32" from average CPU alone. Hot keys or partition ordering rules may constrain safe concurrency.

### 18.2. Case B — High JMS RTT Yet Broker Queue Age Is Near Zero

```text
Echo no-op RTT p99          : 25 ms
Production worker RTT p99  : 4.1 s
Broker ready age p99       : 8 ms
Worker DB acquire p99      : 2.5 s
Worker DB lock wait p99    : 1.1 s
```

Isolation tests reveal the **transport floor is far lower** than real worker RTT, while JDBC/DB waits dominate. Do not swap JMS brokers to treat this symptom. Focus on:

- Connection pool budgets across all worker JVMs.
- SQL lock contention, hot aggregates, and transaction duration.
- Chunk sizes making transactions oversized and holding locks too long.
- Worker concurrency relative to DB capacity.

**Never add 2.5 s p99 + 1.1 s p99 and claim 3.6 s is DB p99**; inspect real traces of slow requests to see correlations.

### 18.3. Case C — Broker Ready Is Low Yet Client Prefetch Is Too High

```text
Broker ready queue depth   : 0-10
Consumer unacked messages  : 2,000
Worker processing threads  : 8
Prefetch per consumer      : 250
Producer→listener age p99  : 11 s
```

The broker already pushed messages into client buffers, so broker ready depth hides total pending work. Unprocessed messages sit in client memory for seconds and trigger mass redelivery on failover.

Test **lowering prefetch** and observe fairness, unacked counts, age, and actual throughput. Never assume the smallest prefetch is always fastest: under high network RTT, tiny prefetch can starve consumers. This is a **trade-off** to benchmark with realistic payloads and concurrency.

### 18.4. Case D — Reply Path Is Congested While Request Path Is Healthy

```text
Worker request ingress p95 : 35 ms
Worker business commit p95 : 150 ms
Worker reply send p95      : 15 ms
Manager reply receive age  : 3 s
Manager pending correlation: rising steadily
```

Check:

- Reply broker ready/unacked counts, listener concurrency, and channel capacity.
- Whether the manager reply `IntegrationFlow` uses an undersized `QueueChannel`/executor.
- Whether the correlation aggregator waits on locks, `JobRepository` connections, or unnecessary sequential reply ordering.
- Whether duplicate/unmatched messages leave stale state in the pending map.

**Do not add workers** when the reply manager is the bottleneck: more workers pump replies even faster and worsen backlog.

### 18.5. Case E — High Persistent Broker Tail Latency Under Saturated Storage

```text
Non-persistent echo p99 : 12 ms
Persistent echo p99     : 450 ms
Broker storage fsync    : rising, deep write queue
Network RTT             : ~2 ms
Business DB             : not involved
```

This clearly warrants investigating broker journal/fsync, replication quorum, disk IOPS, and producer transaction batching. Never conclude "turn off persistence to go fast": production workloads requiring durable at-least-once delivery must keep those guarantees. Consider:

- Storage/cluster capacity and sensible partitioning/sharding.
- Publisher batching aligned with **delivery semantics**.
- Shrinking payloads or tuning compression.
- Changing topology with equivalent resilience, backed by benchmarks and durability requirements.

### 18.6. Case F — "Faster" Only Because Durability Was Dropped

Two configurations, A and B:

| Configuration | RTT p95 | Lost Messages on Broker Kill | Conclusion |
| --- | ---: | --- | --- |
| A: persistent, transacted, bounded retry | 80 ms | Zero lost in designed test | Meets durability requirements |
| B: non-persistent, early auto-ack | 20 ms | Some requests lost | **Not equivalent to business requirements** |

Because A and B uphold different **data contracts**, never claim B is "4× better" and swap it in for A. Proper test reports always pair **performance, correctness, and durability**.

## 19. Kafka, RabbitMQ, and Other Middleware: Measure by Their Own Semantics

JMS is a convenient request/reply illustration; not every distributed Spring Batch solution uses JMS. When using other adapters/connectors, keep the same milestone discipline while adapting collection mechanics.

### 19.1. Kafka

Kafka is an **append-only log** split into topic partitions, featuring producer batching, acknowledgements, consumer polls, and committed offsets. Applications can transport remote chunking over Kafka via Spring Integration or custom bridges, though Kafka **does not provide a built-in JMS-style reply queue**.

Useful measurements:

- Producer `record-send-rate`, request latency, and error/retry metrics per client version.
- Broker/topic-partition end-to-end append/replication latency if provider metrics support it.
- Offset-based consumer lag **differs** from queue wait time in seconds.
- Record timestamp→listener time, noting timestamp type rules and clock skew.
- Consumer processing latency and commit/transaction latency.
- Request→reply correlation only when an explicit reply topic/channel exists.

An offset lag of 10,000 records on a topic partition **does not automatically tell you** whether backlog is 10 seconds or 10 minutes. You need service rate, timestamps/age, and per-partition skew. Changing partition counts or producer partitioners can move keys requiring ordering across partitions—a correctness constraint when tuning.

### 19.2. RabbitMQ / AMQP

Measure per your provider/plugin capabilities:

- Ready vs. unacked messages, consumer delivery rate, and prefetch.
- Publisher confirms/returns, routing, and mandatory delivery failures.
- Quorum/durable queue persistence and replication.
- Message size, TTL, DLQs, redeliveries, and reply routing.
- Queue age only via metrics with clear semantics; never equate AMQP application `timestamp` with broker enqueue time unless guaranteed.

`Publisher confirm` confirms durability per RabbitMQ/queue contracts—not that a worker's database committed. A request can be durable in the broker, fail in a worker, and be redelivered, so business idempotency remains mandatory.

### 19.3. Managed Cloud Queues

For SQS, Azure Service Bus, or similar services, inspect:

- Visibility timeout / lock duration / receive count.
- Approximate age of oldest message and ready/in-flight definitions.
- Long polling, batch receives, and delete/ACK semantics.
- Quotas/throttling, per-request charges, and cross-region network latency.
- Retry/DLQ delays and metric clock/eventual consistency.

Never treat an "approximate" age metric as an exact per-request timestamp. Pair provider metrics with application instrumentation and logical operation ID reconciliation for reliable performance data.

### 19.4. Choosing Middleware Based on Workload and Operations

| Factor | Why It Shapes the Decision |
| --- | --- |
| Payload/chunk size | Max message size, serialization, network bandwidth |
| Durability | Persistent queues, replication, ACK/offset semantics |
| Reply pattern | Native request/reply vs. building custom correlation topics/channels |
| Ordering | Per-key/partition order, consumer concurrency, and redelivery |
| Worker scale | Competing consumers, partitions, prefetch/credits |
| Recovery | Replay, DLQs, visibility timeouts, fencing, and idempotency |
| Observability | Broker-native queue age, lag, trace/metric integration |
| Operations | Cluster cost, storage, failover, quotas, security |

A broker that wins an echo microbenchmark is not automatically best for **Spring Batch restarts, correctness, and multi-partition operations**. Benchmarks are one piece of evidence; choose against the full operational contract.

## 20. From Test Results to Tuning Decisions

### 20.1. Decision Table

| Observation | Likely Bottleneck | Tuning to Try | What Not to Do Immediately |
| --- | --- | --- | --- |
| Send API p99 rises, broker storage busy | Persistence / producer | Storage, batching, publish path | Turn off durability |
| High serialize CPU/GC on big payloads | Codec / DTO | Trim bytes, optimize codec/compression | Scale workers infinitely |
| Broker ready age climbs, consumers scarce | Dispatch / worker capacity | Step up valid consumers gradually | Raise queue limits alone |
| Ready ≈ 0, unacked high, listener age climbs | Prefetch / client buffer | Lower prefetch/credits, balance processing | Assume empty queue means healthy |
| High worker DB acquire wait | JDBC pool / DB | Lower concurrency, optimize tx/indexes | Add consumer threads |
| Reply queue grows while workers commit fast | Reply channel / manager | Scale/unblock reply handler | Ramp request producer |
| Excess retries / DLQ | Poison data / timeout / ACK config | Fix error policy, bounded backoff, idempotency | Strip errors from reports |
| p99 RTT spikes only cross-zone | Network / TLS / region | Reduce cross-zone hops, inspect RTT, co-locate | Blame the DB |
| Queue latency climbs after raising chunk size | Payload and worker service time | Benchmark chunk size, bytes, processing | Enlarge request queue alone |
| Deliveries/s rises while unique commits/s stays flat | Redeliveries / duplicates | Debug ledger/correlation/recovery | Claim throughput improved |

### 20.2. Single-Variable Tuning Sequence

1. Hold **broker topology/durability** and workload constant; measure baseline.
2. Identify whether the bottleneck sits at **send, broker wait, prefetch, worker service, DB, or reply**.
3. Pick the matching knob: payload/chunk size, consumer concurrency, prefetch, connection pool, worker CPU/DB, or reply handler.
4. Change one primary variable; log config version, warmup, offers, and outcomes.
5. Measure **RTT p95/p99 + queue age + errors + useful commits/s + recovery**.
6. If gains are tiny while resource usage or tail latency jumps, revert to the smaller knee-point configuration.
7. Run failure injection on the selected configuration—never stop at the happy path.

**Optimizing middleware does not mean keeping every queue at zero.** Bounded queues absorb bursts; the goal is controllable backlog, SLO-compliant tail latency, and safe recovery when consumers slow down.

### 20.3. Weighing Cost per Useful Operation

Suppose scaling persistent broker storage or worker count raises throughput. For production sign-off, evaluate:

\[
\mathrm{costPerUsefulOperation} =
\frac{\mathrm{totalOperationalCost}}
{\mathrm{uniqueCorrectlyCommittedOperations}}
\]

If Configuration B pushes 2× messages/s while 40% are redeliveries, **cost per useful operation** may not improve. Never call something "cheaper because CPU is lower" if dead-letter retries, lost replies, or high RTO drive up on-call and recovery costs.

## 21. Runbook for Running and Analyzing Middleware Latency Tests

### Phase A — Preparation

1. Lock a testable question, e.g., **"Is the broker causing request–reply p99 to jump from 500 ms to 3 s when offered rate exceeds 120 req/s?"**
2. Record the experiment manifest: source revision, Java/Spring versions, broker product/version, storage/replication, TLS, queues/topics, worker concurrency, prefetch, chunk size, and dataset snapshot.
3. Provision **benchmark-only destinations**; never share production queues carrying live traffic.
4. Verify clock synchronization, telemetry exports, broker metrics, and required permissions.
5. Confirm you can track **offered/accepted/started/success/timeout/rejected/in-flight**; if any are missing, avoid claiming full-population p99.
6. Build an end-to-end verification writer/ledger separate from the echo baseline.
7. Prepare rollback/cleanup plans and max backlog/disk/memory caps for overload scenarios.

### Phase B — Baseline and Ramp-Up

1. Warm up JVMs, JMS connections, broker routes, and destination caches.
2. Run no-op echo with a small payload; measure request–reply RTT, send API p99, and broker ready/unacked.
3. Run serialization benchmarks using realistic DTO sizes.
4. Run real workers under the **exact same offered load**; record worker DB/CPU waits and unique business commits.
5. Step offered rate up in **bounded increments**, holding each step long enough to see whether queues stabilize.
6. Stop at predefined saturation limits—never fill broker disk or OOM clients chasing extremes.

### Phase C — Latency Analysis

1. Does RTT p95/p99 climb alongside broker-native queue residence and ready backlog? Inspect dispatch and persistence.
2. Does RTT climb while broker age stays low? Inspect worker service time, client prefetch, internal executors, and DB.
3. Do workers finish fast while manager reply receipt lags? Inspect reply channels and correlation.
4. Is no-op echo fast while big payloads crawl? Inspect serialization, message bytes, broker limits, and GC.
5. Is p99 low while timeouts/rejections climb? Suspect **selection bias**; evaluate the entire population.
6. Do unique business commits/s scale with accepted requests/s? If not, investigate retries, duplicates, and rollbacks.

### Phase D — Fault and Recovery Testing

1. Run failure injection strictly on **test brokers/workers**, never production.
2. Crash workers pre-commit and post-commit/pre-ACK/reply, restart brokers, and drop replies.
3. Verify bounded retries, DLQ policies, idempotent writers, and `JobRepository` restarts.
4. Measure **recovery latency**, backlog drain time, and accurately committed logical operations.
5. Never treat a worker timeout as dead while the old process might still write; verify fencing/ownership state.

### Phase E — Reporting and Rollout

1. Publish numbers **separated by scenario**, warmup, steady state, overload, and recovery.
2. Separate **broker-only, producer-to-listener age, no-op RTT, real RTT, and job wall-clock**.
3. Pick the knee point using SLOs, error rates, broker/DB resource headroom, recovery, and cost per useful operation.
4. Before general production rollout, canary a workload with isolated input snapshots/targets, controlled metric cardinality, and rollback rules.
5. If metrics degrade or correctness fails, roll back to the previous configuration—never "fix" issues by purging queues or metadata.

### 21.1. Minimal Report Template

```text
Experiment ID          : middleware-latency-v1
Service/step           : normalizeOrders/remoteChunkingManagerStep
Spring Batch           : 5.2.x
Broker                 : JMS broker, vendor/version recorded
Topology               : 2 broker nodes, persistent requests+replies
Worker JVMs            : 4
Consumer concurrency   : 4
Prefetch/credit        : 10
Payload p50/p99        : 64 KiB / 800 KiB
Chunk size             : 200
Offered                : 80 logical requests/s
Accepted               : 80 logical requests/s
Succeeded              : 79.8 logical requests/s
Timeout ratio          : 0.2% (illustrative)
Echo RTT p50/p95/p99   : 20 / 40 / 90 ms
Real RTT p50/p95/p99   : 180 / 450 / 900 ms
Broker queue age p95   : 25 ms, broker-native measurement
Worker DB acquire p95  : 150 ms
Job wall-clock         : measured for fixed input snapshot
Unique operations      : all expected IDs reconciled
Failover recovery      : bounded, validated with failure injection
Decision               : investigate worker DB before broker replacement
```

This is an **illustrative hypothetical report**; numbers are not measured runs. With a 0.2% timeout rate, successful RTT p99 does not represent all offered requests. Always state **denominators and outcome accounting** in real reports.

## 22. Anti-Patterns in Middleware Latency Testing

| Anti-Pattern | Consequence | How to Avoid |
| --- | --- | --- |
| **Timing `ChunkRequest send→ChunkResponse` and calling it all broker time** | Blames middleware for DB/worker delays | Separate ingress, processing, reply, and broker residence |
| **Treating `JMSTimestamp` as exact broker enqueue time** | Wrong when provider/network/transacted sends lag | Label as producer-to-listener age; use broker-native metrics when available |
| **Subtracting `System.nanoTime()` across two JVMs** | Meaningless durations | Use intra-JVM monotonic clocks or synced epochs |
| **Clamping negative timestamps to 0 ms** | Hides clock skew and fakes clean numbers | Count invalid/skewed samples; exclude transparently |
| **Benchmarking only 1-byte echo messages** | Fails to represent large `ChunkRequests` | Measure payload bytes/codecs and production-like shapes |
| **Equating non-persistent tests with persistent tests** | Trades durability for speed | Document contracts and test failure/restart |
| **Testing low load only** | Misses broker and backpressure knee points | Include ramp-up, bounded saturation, and drain |
| **Using closed-loop drivers exclusively** | Client throttles offered rate, hiding coordinated omission | Add open-loop tests tracking scheduled vs. actual send |
| **Running unbounded open-loop tests** | OOMs client or fills broker disk prematurely | Enforce in-flight caps, rate limits, and stop triggers |
| **Reporting success-only p99 while hiding timeouts** | Misleading tail latency | Publish timeout, rejection, and censored counts |
| **Subtracting worker p99 from reply RTT p99 to get broker p99** | Percentiles do not add or subtract | Correlate spans/traces per request and analyze distributions |
| **Counting redeliveries as unique throughput** | Messages/s climbs while business progress stalls | Use unique operation ledgers/manifests |
| **Tagging metrics with every message ID** | Cardinality explosion overloading monitoring | Use low-cardinality tags; put IDs in traces/logs |
| **Treating `JmsTemplate` temporary reply queues as production benchmarks** | Reply topology differs from production | Keep probe as diagnostic baseline; benchmark actual flows |
| **Adding a competing consumer just to observe** | Probe consumer steals messages from real workers | Intercept existing listeners or use broker metrics |
| **Assuming broker `ready=0` means zero backlog** | Hides prefetched/unacked/client-buffered backlog | Watch ready + unacked + listener age together |
| **Changing chunk size and consumer count together** | Unclear which variable drove results | Controlled single-variable tests and manifest versions |
| **Scaling workers when the DB hits its ceiling** | Escalates contention, locks, and deadlocks | Measure Hikari/DB and throttle upstream |
| **Skipping warmup or ignoring cold-start** | JIT and handshakes pollute numbers | Separate cold, warm, and steady-state runs |
| **Assuming send return = durable broker commit** | Requests lost on broker crash | Verify delivery, transaction, and confirm semantics |
| **ACKing early to boost throughput and calling it safe** | Crash after ACK before DB commit drops work | Enforce sound transaction/ACK policy and reconciliation |
| **Purging queues before repeats without reconciling** | Masks orphaned or in-flight messages | Use isolated destinations, drain, and manifest accounting |
| **Running load on broker CPUs and extrapolating to production** | Resource contention inflates tail latency | Separate host resources or label same-host diagnostics |
| **Relying on mean latency for SLAs** | Severe tail outliers slip through | Track p95/p99, max, timeouts, and oldest pending |
| **Concluding p99 from tiny sample counts** | Unstable tail estimates | Run multiple repetitions, enough samples, and variance |
| **Skipping crashes post-DB commit pre-reply** | Misses duplicate replay bugs | Run failure injection + idempotency ledger checks |
| **Comparing runs across different data sources** | DB/cache/skew differences mask middleware effects | Keep snapshots, targets, and configs identical |
| **Optimizing middleware without measuring Job wall-clock** | Requests look fast while manager/DB bottlenecks job | Run full Spring Batch benchmarks with verified output |

## 23. Pre-Sign-Off Middleware Latency Checklist

- [ ] Test scope explicitly stated: transport-only, codec-only, no-op request/reply, or full Spring Batch job.
- [ ] Actual topology mapped: manager channels, request broker, prefetch, listeners, worker executors, DB, and reply channels.
- [ ] For remote partitioning, `dispatch→worker start` distinguished from `dispatch→partition completed`.
- [ ] For remote chunking, `ChunkRequest`, `ChunkResponse`, broker ACKs, business DB commits, and `JobRepository` progress distinguished.
- [ ] Testable hypotheses and SLOs defined covering throughput, p95/p99, timeouts, recovery, and correctness.
- [ ] Measurement contract specifies **start/end boundaries, clock domain, units, population, and exclusions**.
- [ ] Intra-JVM durations use `System.nanoTime()`; never subtracted across processes.
- [ ] Cross-process timestamps synchronized with an offset budget; invalid/skewed values counted, never clamped to 0.
- [ ] `JMSTimestamp` labeled accurately as producer-to-listener age, not broker residence.
- [ ] Broker queue residence sourced from broker metrics with verified semantics and version.
- [ ] Counters recorded for offered, scheduled, accepted, successful, timed-out, errored, rejected, in-flight, and redelivered.
- [ ] Success-only histograms paired transparently with timeout/censored counts and sample sizes.
- [ ] Warmup, steady-state, ramp-up, bounded overload, and drain executed with separated results.
- [ ] Open-loop driver or coordinated-omission mitigation used, recording generator scheduling lag.
- [ ] Concurrency and in-flight limits capped so load generators never OOM.
- [ ] Payloads reproduce byte/chunk/item distributions, including p99 large-message cases.
- [ ] Codecs/converters and schemas documented without confusing JSON bytes with wire bytes.
- [ ] Persistent vs. non-persistent and transacted vs. non-transacted runs **explicitly marked as distinct contracts**.
- [ ] Broker version/topology, replication/quorum, storage, network RTT, TLS, sessions, caching, and pooling logged in manifest.
- [ ] Request-only vs. request–reply compared; manager reply handler instrumented.
- [ ] Broker ready/unacked, prefetch, DLQ, oldest age, and listener scheduling captured.
- [ ] JDBC pools, DB lock waits/commits, worker CPU/GC, and transaction durations charted beside middleware metrics.
- [ ] For Kafka/AMQP, metrics, ACKs, and ordering semantics defined per protocol/provider.
- [ ] Zero message IDs or business IDs used as unbounded Prometheus tags.
- [ ] No-op echo via `JmsTemplate.sendAndReceive` noted as a temporary-reply diagnostic topology.
- [ ] Full Batch job run against an immutable input snapshot and idempotent writer/ledger.
- [ ] `JobInstance`/`JobExecution` restart tested per Spring Batch without corrupting identifying parameters.
- [ ] Worker crashes tested pre-DB commit and post-DB commit before broker ACK/reply.
- [ ] Broker failovers, reply timeouts, poison messages, redeliveries, and DLQ/backoff tested.
- [ ] Post-test reconciliation verifies **expected logical operations = unique accurately committed operations**.
- [ ] Tail analysis uses raw samples/traces rather than adding or subtracting per-layer percentiles.
- [ ] Multiple repetitions, variance, and sufficient samples collected; performance reported separately from recovery.
- [ ] Tuning choice preserves durability, correctness, and resource headroom rather than chasing raw messages/s.
- [ ] Canary rollout, rollback plan, and production post-change monitoring ready.

## 24. Summary

**Testing middleware latency** in Spring Batch is not starting a stopwatch when the manager sends a request, stopping when the worker finishes, and blaming the broker for the entire duration. You must **isolate each boundary**: producer publish, broker enqueue/queue residence, dispatch/prefetch, worker listener, deserialization, business transaction, reply, and manager accounting.

A trustworthy test suite builds **four comparison tiers**: transport microbaseline, serialization benchmark, no-op request–reply probe, and **full Spring Batch job** on a fixed input snapshot. As load climbs, measure **p95/p99 alongside accepted/rejected/timeouts, queue age, worker/DB resources, and useful business throughput**—a success-only histogram hides stalled backlogs.

Ultimately, middleware choices hinge on more than low RTT. Distributed processing must preserve **durability, idempotency, retry/restart behavior, ACK semantics, ordering, and observability** even when brokers, workers, or databases fail. Good tuning picks the configuration that hits deadlines with headroom, recovers cleanly, and **never loses or duplicates logical operations**.

### Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — multi-threaded steps, parallel steps, remote chunking, and partitioning.
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html) — remote processing, message channels, and request/reply.
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html) — Job/Step/Item Micrometer metrics.
- [Spring Batch 5.2 — Job Repository Metadata Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html) — `JobExecution`/`StepExecution` counters and restart metadata.
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html) — JMS adapters, Spring Integration flows, and transactions.
- [Spring Integration — Messaging Channels](https://docs.spring.io/spring-integration/reference/channel.html) — `DirectChannel`, `ExecutorChannel`, `QueueChannel`.
- [Spring Framework — Using Spring JMS](https://docs.spring.io/spring-framework/reference/integration/jms/using.html) — `JmsTemplate`, send/receive, and request/reply.
- [Spring Framework — `JmsTemplate` API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/jms/core/JmsTemplate.html) — `sendAndReceive`, `receiveTimeout`, and temporary reply destinations.
- [Spring Framework — `@JmsListener` API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/jms/annotation/JmsListener.html) — listener concurrency.
- [Jakarta Messaging 3.1 — Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html) — `JMSTimestamp`, `JMSReplyTo`, `JMSCorrelationID`, delivery, and acknowledgement.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — histograms, percentiles, and duration measurement.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html) — counters for errors, timeouts, and redeliveries.
- [Spring Boot 3.4 — Metrics and Observability](https://docs.spring.io/spring-boot/3.4/reference/actuator/metrics.html) — Actuator and Prometheus exporter.
- [Apache Kafka — Documentation](https://kafka.apache.org/documentation/) — producers, consumer groups, offsets, and per-partition behavior.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — DB transaction guarantees during writes and replays.
