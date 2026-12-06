# Measuring Throughput and Latency Before and After Configuration Tuning

> **Chapter:** Hands-on Exercises  
> **Scope:** Measuring JMS producer/consumer performance on ActiveMQ Classic and Artemis. This exercise creates a repeatable workload, captures a baseline, adjusts one configuration parameter at a time, re-measures, and makes decisions based on throughput, latency, backlog, and durability requirements. The Java example uses the ActiveMQ Classic OpenWire client to run against both Classic and Artemis's OpenWire acceptor; Artemis-native behavior is separated when comparing protocols.

## 1. Objectives and Principles

After this exercise, you will be able to:

- Generate a fixed JMS workload by message count, payload size, delivery mode, and run duration.
- Measure **producer send rate**, **consumer completion throughput**, and p50/p95/p99 latency.
- Distinguish send time, broker retention time, and consumer receive/ACK time.
- Test the impact of prefetch, consumer count, transaction batching, payload size, and paging.
- Compare Classic and Artemis under the same workload and document client/protocol differences.
- Prove that a new configuration improves target metrics without weakening durability or creating unintended backlog/DLQ growth.

No single parameter "boosts performance" universally. High prefetch can raise throughput while keeping more messages in-flight; large transaction batches cut commit count while raising latency and the number of messages retried on rollback; paging lets the broker absorb large backlogs at the cost of disk I/O. Every change must be evaluated against business SLOs.

## 2. Defining Metrics to Measure

### 2.1. Three Throughput Numbers That Must Not Be Equated

| Metric | Formula | Question Answered |
|---|---|---|
| **Producer send rate** | Completed `send()` calls / producer send duration | How fast can the client push messages into the broker? |
| **Consumer completion throughput** | Confirmed messages / time from send start to final ACK | How many messages/second complete the end-to-end send → receive/ACK path? |
| **Business throughput** | Successfully committed business operations / measurement window | How many orders/transactions does the system actually finish per second? |

With `AUTO_ACKNOWLEDGE` and synchronous `receive()`, the JMS session acknowledges a message once receive returns successfully. The harness below counts messages after receiving them. It measures **client receive/ACK completion**, not DB transactions or application side effects.

If listeners perform DB work, add a separate business-commit metric. Never take broker `DequeueCount` as absolute proof that the DB committed.

### 2.2. Defining Latency

Each message carries a `System.nanoTime()` timestamp recorded right before sending. The consumer measures elapsed time from that timestamp to receipt:

\[
L_i = t_{\mathrm{receive},i} - t_{\mathrm{send},i}
\]

Report at least:

- **p50:** typical latency for half of the messages.
- **p95:** 95% of messages have latency at or below this value.
- **p99:** tail latency; sensitive to GC, disk flushes, queue backlogs, and scheduling.
- **max:** useful for spotting outliers, though easily skewed by a single pause.

Never report mean latency alone. Two configurations with identical means but very different p99 values can deliver vastly different business behavior.

**Clock limitation:** `System.nanoTime()` is only meaningful for comparisons inside the same JVM. The harness runs both producer and consumer in one JVM so monotonic timestamps compare safely across threads. If producer and consumer run on separate hosts/JVMs, do not pass `nanoTime` between them; use synchronized clocks with documented drift bounds or distributed tracing with disciplined timestamps/clocks.

### 2.3. Separating Receive Latency from Business Processing Latency

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Database
    P->>B: send(eventId, sentAt)
    B-->>C: dispatch message
    C-->>B: ACK (AUTO_ACK after receive)
    C->>DB: business processing
    DB-->>C: commit
```

The harness measures from `sendAt` to `receive()`; to measure business latency, record additional timestamps at handler entry and after DB commit, joining via `eventId`. Depending on transaction design, the DB commit may occur before or after ACK.

## 3. Standardizing the Workload Before Running

A meaningful comparison must hold constant everything that is not the test variable.

| Factor | Starting Lab Value | Notes |
|---|---:|---|
| Destination | Dedicated queue `bench.measure` | Pre-provision queue or enable auto-create in staging |
| Producer | 1 thread | Increase producers separately in later runs |
| Consumer | 1 thread | Do not increase simultaneously with prefetch |
| Message count | 100,000 | Large enough to amortize startup effects |
| Payload | 1 KiB UTF-8 | Also test 256 B, 4 KiB, 64 KiB |
| Delivery mode | Persistent | Keep constant when comparing durability |
| Acknowledgement | AUTO_ACKNOWLEDGE | Test transacted batches in separate runs |
| Warm-up | 1 unmeasured run | Opens connections and warms JIT/caches |
| Measured runs | 5 runs, same message count | Compare medians and p95/p99 across runs |
| Timeout | 180 seconds | Fail explicitly if consumer misses messages |

For a fair comparison:

1. Use the same broker version, JVM, heap, storage class, and client library across each A/B pair.
2. Run brokers one at a time or ensure they do not contend for CPU/disk/network.
3. Avoid running backups, compaction, antivirus scans, or storage batch jobs on one side of a measurement.
4. Keep message size, persistence, producer/consumer counts, and destination policies identical.
5. Wait for backlog to return to 0 and the broker to settle before each run.
6. Run warm-up, then at least 5 measured runs; record every run, not just the best one.
7. Change one parameter at a time. Changing multiple parameters makes it impossible to attribute gains.

**Separate two benchmark types:** steady-state throughput with small backlogs and paging/backlog stress tests. Never let one broker run un-paged while the other is paging and conclude which broker is faster under the same conditions.

## 4. Preparing Client and Broker

### 4.1. Shared OpenWire Client to Compare Classic and Artemis

To minimize variables in an initial comparison, use the same ActiveMQ Classic OpenWire client for both brokers. Artemis must have an OpenWire acceptor enabled. This compares both brokers over the same client/protocol path; it does **not** represent Artemis Core/Jakarta client performance.

Example Maven dependency:

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

This is an example pinned version for the lab; in practice, use the supported client version for your environment and record it in your results. Spring Boot 3/Jakarta applications may need a different client/API; never mix `javax.jms` and `jakarta.jms` in the same dependency graph.

Create a factory pointing to one broker at a time:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

String brokerUrl =
    "tcp://classic-lab.internal:61616"
    + "?jms.prefetchPolicy.queuePrefetch=100";

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory(brokerUrl);

String user = System.getenv("BROKER_USER");
String password = System.getenv("BROKER_PASSWORD");
if (user != null && password != null) {
    factory.setUserName(user);
    factory.setPassword(password);
}
```

Switch the URL to the Artemis OpenWire endpoint during Artemis runs. Never pass passwords directly on the command line or commit them to source. If TLS is enabled, apply matching trust/hostname policies to both environments.

### 4.2. Verifying Broker Readiness

Before benchmarking:

- Create the test queue or verify the auto-create policy.
- Verify producer and consumer permissions on the destination.
- Verify the persistent store and disk have sufficient free capacity.
- Ensure no stale consumers/producers remain attached to the queue.
- Check broker metrics/JMX to monitor enqueue/dequeue/in-flight counts.
- Ensure DLQ and expiry destinations are configured if stress tests can trigger retries/expiry.

Do not benchmark while querying a heavy management console or over an unstable remote network. When measuring over a real network, record baseline network latency and keep client placement identical across runs.

## 5. Java Benchmark Harness: One Producer, One Consumer

The harness below uses the JMS 1.1 API (`javax.jms`) for compatibility with the Classic OpenWire client in the example. It targets a caller-specified queue, sends persistent messages, receives with `AUTO_ACKNOWLEDGE`, records per-message latency, and reports throughput and percentiles.

```java
import java.util.ArrayList;
import java.util.BitSet;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class JmsBenchmark {

    private static final int RECEIVE_TIMEOUT_MS = 1000;

    private JmsBenchmark() {
    }

    public static Result run(
            ConnectionFactory factory,
            String queueName,
            int messageCount,
            int payloadChars,
            long timeoutSeconds) throws Exception {

        if (messageCount <= 0 || payloadChars <= 0) {
            throw new IllegalArgumentException(
                "messageCount and payloadChars must be positive");
        }

        String payload = "x".repeat(payloadChars);
        CountDownLatch consumerReady = new CountDownLatch(1);
        CountDownLatch remaining = new CountDownLatch(messageCount);
        ConcurrentLinkedQueue<Long> latencySamples =
            new ConcurrentLinkedQueue<>();
        AtomicReference<Throwable> consumerFailure =
            new AtomicReference<>();

        ExecutorService executor = Executors.newSingleThreadExecutor();
        Connection producerConnection = null;

        try {
            producerConnection = factory.createConnection();
            Session producerSession = producerConnection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
            Queue producerQueue = producerSession.createQueue(queueName);
            MessageProducer producer =
                producerSession.createProducer(producerQueue);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            executor.submit(() -> {
                Connection consumerConnection = null;
                try {
                    consumerConnection = factory.createConnection();
                    Session consumerSession =
                        consumerConnection.createSession(
                            false, Session.AUTO_ACKNOWLEDGE);
                    Queue consumerQueue =
                        consumerSession.createQueue(queueName);
                    MessageConsumer consumer =
                        consumerSession.createConsumer(consumerQueue);

                    consumerConnection.start();
                    consumerReady.countDown();
                    BitSet seenSequence = new BitSet(messageCount);

                    while (remaining.getCount() > 0) {
                        Message message =
                            consumer.receive(RECEIVE_TIMEOUT_MS);

                        if (message == null) {
                            continue;
                        }

                        int sequence =
                            message.getIntProperty("benchSequence");
                        if (sequence < 0 || sequence >= messageCount
                                || seenSequence.get(sequence)) {
                            throw new IllegalStateException(
                                "Duplicate or invalid sequence: " + sequence);
                        }
                        seenSequence.set(sequence);

                        long sentNanos =
                            message.getLongProperty("benchSentNanos");
                        latencySamples.add(
                            System.nanoTime() - sentNanos);
                        remaining.countDown();
                    }

                    consumer.close();
                    consumerSession.close();
                } catch (Throwable failure) {
                    consumerFailure.compareAndSet(null, failure);
                    consumerReady.countDown();
                } finally {
                    if (consumerConnection != null) {
                        try {
                            consumerConnection.close();
                        } catch (Exception ignored) {
                            // Preserve the original benchmark failure.
                        }
                    }
                }
            });

            if (!consumerReady.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Consumer did not become ready within 30 seconds");
            }

            if (consumerFailure.get() != null) {
                throw new IllegalStateException(
                    "Consumer failed during startup",
                    consumerFailure.get());
            }

            long startNanos = System.nanoTime();

            for (int i = 0; i < messageCount; i++) {
                TextMessage message =
                    producerSession.createTextMessage(payload);
                message.setIntProperty("benchSequence", i);
                message.setLongProperty(
                    "benchSentNanos", System.nanoTime());
                producer.send(message);
            }

            long sendFinishedNanos = System.nanoTime();
            long deadlineNanos = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(timeoutSeconds);
            while (remaining.getCount() > 0
                    && consumerFailure.get() == null
                    && System.nanoTime() < deadlineNanos) {
                remaining.await(200, TimeUnit.MILLISECONDS);
            }
            boolean completed = remaining.getCount() == 0;
            long finishedNanos = System.nanoTime();

            if (consumerFailure.get() != null) {
                throw new IllegalStateException(
                    "Consumer failed during measurement",
                    consumerFailure.get());
            }

            if (!completed) {
                throw new IllegalStateException(
                    "Timed out: received "
                    + (messageCount - remaining.getCount())
                    + " of " + messageCount + " messages");
            }

            producer.close();
            producerSession.close();

            if (latencySamples.size() != messageCount) {
                throw new IllegalStateException(
                    "Latency sample count does not match received count");
            }

            return Result.from(
                messageCount,
                startNanos,
                sendFinishedNanos,
                finishedNanos,
                latencySamples);

        } finally {
            if (producerConnection != null) {
                producerConnection.close();
            }
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    public static final class Result {
        public final int messages;
        public final double producerSendRate;
        public final double completionThroughput;
        public final double p50Millis;
        public final double p95Millis;
        public final double p99Millis;
        public final double maxMillis;

        private Result(
                int messages,
                double producerSendRate,
                double completionThroughput,
                double p50Millis,
                double p95Millis,
                double p99Millis,
                double maxMillis) {
            this.messages = messages;
            this.producerSendRate = producerSendRate;
            this.completionThroughput = completionThroughput;
            this.p50Millis = p50Millis;
            this.p95Millis = p95Millis;
            this.p99Millis = p99Millis;
            this.maxMillis = maxMillis;
        }

        static Result from(
                int messages,
                long start,
                long sendFinished,
                long finished,
                ConcurrentLinkedQueue<Long> samples) {

            double sendSeconds = (sendFinished - start) / 1_000_000_000.0;
            double totalSeconds = (finished - start) / 1_000_000_000.0;

            List<Long> sorted = new ArrayList<>(samples);
            Collections.sort(sorted);

            return new Result(
                messages,
                messages / sendSeconds,
                messages / totalSeconds,
                percentileMillis(sorted, 0.50),
                percentileMillis(sorted, 0.95),
                percentileMillis(sorted, 0.99),
                sorted.get(sorted.size() - 1) / 1_000_000.0);
        }

        private static double percentileMillis(
                List<Long> sorted, double percentile) {
            int index = (int) Math.ceil(percentile * sorted.size()) - 1;
            index = Math.max(0, Math.min(index, sorted.size() - 1));
            return sorted.get(index) / 1_000_000.0;
        }

        public void print() {
            System.out.printf(
                Locale.ROOT,
                "messages=%d producer_send_msg_s=%.1f "
                + "completion_msg_s=%.1f p50_ms=%.3f "
                + "p95_ms=%.3f p99_ms=%.3f max_ms=%.3f%n",
                messages,
                producerSendRate,
                completionThroughput,
                p50Millis,
                p95Millis,
                p99Millis,
                maxMillis);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            throw new IllegalArgumentException(
                "Usage: JmsBenchmark <brokerUrl> <queueName> "
                + "<messageCount> <payloadChars>");
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(args[0]);

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (user != null && password != null) {
            factory.setUserName(user);
            factory.setPassword(password);
        }

        Result result = run(
            factory,
            args[1],
            Integer.parseInt(args[2]),
            Integer.parseInt(args[3]),
            180);

        result.print();
    }
}
```

**Execution requirements:**

- The class requires the `activemq-client` dependency from section 4.1; the `ActiveMQConnectionFactory` import is already included in the code.
- The queue must be pre-created or the broker must allow auto-create; each run should use its own queue name, e.g., `bench.run01`.
- Run in one JVM so monotonic timestamps are comparable. Producer and consumer use separate connections/sessions.
- The harness uses `String.repeat`, so JDK 11 or later is required.
- The harness stores one latency sample per message, suitable for ~100,000 messages in a lab. For millions of messages, replace `ConcurrentLinkedQueue` with an HDR Histogram or bounded-memory histogram.
- Each `benchSequence` must be received exactly once; the harness halts with an error if a duplicate or out-of-range sequence occurs.
- `AUTO_ACKNOWLEDGE` acknowledges delivery after synchronous receive returns. The harness measures neither DB commits nor XA.
- `send()` completion is when the client send call returns per client/protocol settings. It is not independent proof that data was fsynced to storage media.

Example programmatic invocation:

```java
JmsBenchmark.Result result = JmsBenchmark.run(
    factory,
    "bench.run01",
    100_000,
    1024,
    180);
result.print();
```

Run at least one warm-up pass against a dedicated queue and discard those numbers. Then run 5 measured passes against clean or separate queues, recording each pass individually.

## 6. Validating Measurements

### 6.1. Do Not Mix Startup and Warm-Up into Measurements

An initial run can include class loading, JIT compilation, DNS lookups, TCP/TLS handshakes, broker destination creation, and page/journal initialization. Those costs do not reflect steady-state throughput.

Procedure:

1. Create connections, sessions, and consumers.
2. Wait for consumers to be ready.
3. Send and consume warm-up messages completely.
4. Wait for queue depth and in-flight counts to hit 0.
5. Create a new queue or reset the test destination.
6. Run the measured workload.
7. Repeat at least 5 times.

If the goal is measuring cold start or failover, treat that as a separate benchmark with clearly defined start/ready timestamps; do not blend it into steady-state runs.

### 6.2. Verify Message Counts Before Trusting Results

After a measured run, verify:

- The producer invoked send exactly N times.
- The consumer received all N messages.
- No leftover messages came from an earlier run.
- Post-run queue backlog matches the expected 0 state.
- In-flight count is not still climbing.
- DLQ/expiry did not grow unexpectedly.
- No unexpected exceptions, reconnects, or redeliveries occurred.

If the consumer times out, never calculate throughput as N / elapsed; mark the run **FAILED/INCOMPLETE** and investigate the missing messages.

### 6.3. Impact of Client Placement

Running producer and consumer on the same host as the broker hides network costs. If production runs clients across subnets or regions, repeat benchmarks from production-like locations. Keep routes, TLS, DNS, and network policies identical across A/B pairs.

Do not compare a localhost run against a run over VPN and attribute the difference to broker configuration.

## 7. Establishing a Baseline Before Tuning

### 7.1. Recording Full Baseline Context

Create a record for every run:

```yaml
runId: classic-baseline-01
broker:
  product: ActiveMQ Classic
  version: "5.18.x"
  persistence: KahaDB
  jvm: "17"
  heap: "4g"
client:
  library: "activemq-client 5.18.x"
  protocol: OpenWire
  prefetch: 100
workload:
  producers: 1
  consumers: 1
  messages: 100000
  payloadBytes: 1024
  deliveryMode: PERSISTENT
  acknowledgement: AUTO_ACKNOWLEDGE
  warmupRuns: 1
  measuredRuns: 5
results:
  producerSendMsgPerSec: null
  completionMsgPerSec: null
  p50Millis: null
  p95Millis: null
  p99Millis: null
  maxMillis: null
  missingMessages: null
  dlqMessages: null
```

Fill null fields with real measurements; never use placeholder or fabricated numbers in reports. Also record OS, CPU, disk type/IOPS, memory, broker config checksum, client URL options, run timestamp, and harness commit SHA.

### 7.2. Computing Throughput and Percentage Gains

Suppose the baseline measures `T0` messages/s and the new configuration measures `T1` messages/s:

\[
\text{Throughput gain} =
\frac{T_1-T_0}{T_0}\times100\%
\]

Given baseline p95 latency `L0` and post-tuning `L1`:

\[
\text{Latency reduction} =
\frac{L_0-L_1}{L_0}\times100\%
\]

A positive throughput gain is not automatically a success. If p99 spikes sharply, DLQ grows, or persistent delivery was switched to non-persistent, the new configuration may fail SLAs.

### 7.3. Comparison Table

| Metric | Baseline | After Tuning | Target/SLO | Pass? |
|---|---:|---:|---:|---|
| Producer send rate (msg/s) | Fill measured | Fill measured | Per workload | |
| Completion throughput (msg/s) | Fill measured | Fill measured | Per workload | |
| Latency p50 (ms) | Fill measured | Fill measured | Per SLO | |
| Latency p95 (ms) | Fill measured | Fill measured | Per SLO | |
| Latency p99 (ms) | Fill measured | Fill measured | Per SLO | |
| Max latency (ms) | Fill measured | Fill measured | Check outliers | |
| End-of-run queue depth | Fill measured | Fill measured | 0 or defined limit | |
| DLQ arrival | Fill measured | Fill measured | No unexpected growth | |
| CPU / disk / GC | Fill measured | Fill measured | Within capacity budget | |

Report both the 5-run median and spread. If one run is anomalous, do not silently discard it; document the cause and rerun per procedure.

## 8. Experiment 1: Tuning ActiveMQ Classic Prefetch

Prefetch controls how many messages the broker can pre-dispatch to a consumer. Too low a prefetch makes the consumer wait frequently on round trips; too high a prefetch holds many messages in-flight, increases memory usage, and hurts fairness across consumers.

### 8.1. Changing Prefetch in the Client URL

Baseline:

```java
ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory(
        "tcp://classic-lab.internal:61616"
        + "?jms.prefetchPolicy.queuePrefetch=100");
```

Try a higher level:

```java
ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory(
        "tcp://classic-lab.internal:61616"
        + "?jms.prefetchPolicy.queuePrefetch=1000");
```

Keep the broker, message count, payload, delivery mode, producer/consumer counts, and all other parameters unchanged. Run 5 iterations at each level.

### 8.2. Interpreting Results

| Observation | Possible Explanation | Action |
|---|---|---|
| Throughput rises, p95 stable | Consumer spends less time waiting for dispatch | Keep new level if memory/in-flight is safe |
| Throughput rises, p99 rises | Consumer buffers large batches, causing tail waits or uneven processing | Test an intermediate value and monitor queue age |
| In-flight rises sharply | Many messages dispatched but incomplete | Evaluate memory and fairness |
| One fast consumer grabs full prefetch then slows | Messages sit trapped at one consumer while peers starve | Lower prefetch or scale consumers carefully |
| No improvement | Bottleneck may be disk, network, producer, or DB | Stop raising prefetch blindly |

`jms.prefetchPolicy.queuePrefetch` is a Classic OpenWire client option. When using the Artemis Core client, tune consumer window via Artemis's client API/parameters; do not treat the two parameters as the same quantity simply because both affect buffering.

## 9. Experiment 2: Varying Consumer and Producer Counts

Adding consumers can improve throughput when the queue has enough messages and handlers can run concurrently. It will not help if the bottleneck is disk, database connection pools, lock contention, or broker CPU.

Use a step-by-step matrix:

| Run | Producers | Consumers | Payload | Prefetch |
|---|---:|---:|---:|---:|
| C1 | 1 | 1 | 1 KiB | 100 |
| C2 | 1 | 2 | 1 KiB | 100 |
| C3 | 1 | 4 | 1 KiB | 100 |
| C4 | 2 | 4 | 1 KiB | 100 |
| C5 | 4 | 4 | 1 KiB | 100 |
| C6 | 4 | 8 | 1 KiB | 100 |

With multiple producers/consumers, **each thread must own its own Connection/Session/Producer or Consumer** per thread-safe JMS usage. Never share a single `Session` across threads; JMS Sessions are not designed for concurrent access.

As you scale consumers, monitor:

- Consumer count, in-flight count, dequeue/ACK rate.
- CPU, GC, disk I/O, and network.
- Database pool active/idle counts, lock waits, and business latency if handlers write to a DB.
- Queue depth and oldest message age.
- Duplicate/redelivery rate and DLQ.

If throughput stalls while CPU or DB wait rises, adding consumers only adds contention. Stop where throughput plateaus or SLOs begin degrading.

## 10. Experiment 3: Transaction Batching

Transaction batches reduce commits per message while altering latency and rollback blast radius. Measure two modes separately:

- **Auto-ack:** each message is acknowledged per session semantics.
- **Transacted batch:** the consumer commits every B messages; the producer may also commit in its own batches.

Example transacted producer session:

```java
Session producerSession =
    connection.createSession(true, Session.SESSION_TRANSACTED);

MessageProducer producer =
    producerSession.createProducer(queue);
producer.setDeliveryMode(DeliveryMode.PERSISTENT);

int batchSize = 100;
for (int i = 0; i < messageCount; i++) {
    TextMessage message =
        producerSession.createTextMessage(payload);
    message.setIntProperty("benchSequence", i);
    producer.send(message);

    if ((i + 1) % batchSize == 0) {
        producerSession.commit();
    }
}

if (messageCount % batchSize != 0) {
    producerSession.commit();
}
```

The consumer must also use a transacted session and commit every batch:

```java
Session consumerSession =
    connection.createSession(true, Session.SESSION_TRANSACTED);

MessageConsumer consumer =
    consumerSession.createConsumer(queue);

int receivedInBatch = 0;
while (received < expectedMessages) {
    Message message = consumer.receive(1000L);

    if (message == null) {
        continue;
    }

    processOrMeasure(message);
    receivedInBatch++;

    if (receivedInBatch == batchSize) {
        consumerSession.commit();
        receivedInBatch = 0;
    }
}

if (receivedInBatch > 0) {
    consumerSession.commit();
}
```

This snippet illustrates the consumer loop; full code must handle timeouts, exceptions, rollbacks, and partial batches. In benchmarks, count messages as completed **after the batch commit succeeds**, not upon receive.

Test `B = 1, 10, 50, 100, 500`. Record post-commit throughput, p95/p99 from send to commit, potential redeliveries on rollback, and transaction duration. Overly large batches can boost throughput while degrading p99, increasing memory pressure, and triggering redelivery bursts on error.

## 11. Experiment 4: Message Size and Delivery Mode

### 11.1. Payload Sizes

| Profile | Payload | Purpose |
|---|---:|---|
| S | 256 B | Protocol/dispatch overhead dominates |
| M | 1 KiB | Common small workload |
| L | 4 KiB | Medium application payload load |
| XL | 64 KiB | Network, memory, and serialization pressure |
| Large | 1 MiB+ | Evaluate large-message/paging behavior separately |

`TextMessage` holds character strings; character count does not always equal UTF-8 byte count. If exact byte sizing is required, use `BytesMessage` with fixed byte arrays and record the byte length in the manifest. Keep payload entropy identical across brokers because repeated-character payloads may compress/process differently from random payloads depending on settings.

### 11.2. Persistent vs. Non-Persistent

Run two separate profiles:

- `PERSISTENT`: messages must be stored per the broker's durability contract.
- `NON_PERSISTENT`: messages do not require equivalent persistence.

Never report "tuning increased throughput 3x" if the baseline was persistent and the tuned run was non-persistent. That is a change in semantics, not an optimization of the same workload.

For persistent delivery, document the persistence adapter, sync policy, storage, and journal settings. Client `send()` return time is not independent proof that every byte was physically flushed to storage; semantics still depend on broker store and acknowledgment settings.

## 12. Experiment 5: Broker Configuration and Paging

### 12.1. ActiveMQ Classic Destination Memory Limit

Example per-queue policy for benchmark queues:

```xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue="bench.>"
                   producerFlowControl="true"
                   memoryLimit="16mb"/>
    </policyEntries>
  </policyMap>
</destinationPolicy>
```

This is a fragment for `activemq.xml`; if a `destinationPolicy/policyMap` already exists, merge the entry instead of creating a duplicate block. `memoryLimit` caps memory for the destination policy, not the broker's total store limit.

When varying the memory limit:

- Watch broker memory usage and producer flow control.
- Keep heap/JVM identical.
- Never raise limits past heap capacity merely to allow larger queue depths.
- Check store usage, temp usage, and disk capacity.
- Run a dedicated backlog stress test to observe behavior when the memory threshold is hit.

### 12.2. Artemis Address Max Size and Paging

Example address settings for lab destinations:

```xml
<address-settings>
  <address-setting match="bench.#">
    <max-size-bytes>104857600</max-size-bytes>
    <page-size-bytes>10485760</page-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
  </address-setting>
</address-settings>
```

This is a `broker.xml` fragment under core configuration. `max-size-bytes` and `page-size-bytes` are staging examples, not production recommendations. Verify that the queue actually matches `bench.#` and watch paging metrics/logs.

Design two separate runs:

1. **No-paging steady state:** total buffered data stays below the address threshold, comparing latency/throughput without paging.
2. **Paging stress:** producer outpaces consumer to cross the threshold, observing disk I/O, page/depage rates, message age, and recovery.

Never compare a paging broker against a non-paging broker without explicitly labeling it a capacity stress test.

## 13. Reading Results and Identifying Bottlenecks

### 13.1. Common Patterns

| Result | Possible Cause | Next Measurement |
|---|---|---|
| High producer send rate, low completion throughput | Consumer falling behind, backlog growing | Queue depth, dequeue rate, consumer CPU |
| Low throughput, very high p99 | Disk flush, GC pauses, network jitter, or locks | Disk latency, GC logs/JFR, network |
| Higher prefetch lifts throughput, but in-flight is huge | Many messages buffered client-side | Memory, queue age, fairness |
| More consumers leave throughput flat | Broker/disk/DB or producer bottleneck | CPU, disk, DB pool, producer send time |
| Persistent much slower than non-persistent | Journal/store sync overhead | Disk latency, journal metrics, sync policy |
| p99 spikes once paging begins | Disk paging/depaging bottleneck | Page rate, disk queue depth, IOPS |
| Good p50, bad p99 | Tail latency from GC, transaction batching, or contention | GC pauses, transaction duration, per-thread latency |
| Queue depth drops after tuning, but DLQ rises | Retries/failures routed to DLQ | Redelivery count, exceptions, DLQ arrival |

### 13.2. Reading Broker Metrics Alongside Harness Metrics

ActiveMQ Classic exposes queue `EnqueueCount`, `DequeueCount`, `QueueSize`, `InFlightCount`, `ConsumerCount`, and store/memory usage via JMX. Artemis provides corresponding management/metrics for message count, delivering, consumers, messages added/acknowledged, address size, and paging.

Exact metric names depend on broker version/exporter/plugin. Verify actual endpoints/JMX before building dashboards; do not assume identical metric names between Classic and Artemis.

Use the signals to diagnose:

- Producer send rate increases while broker enqueue rate stays flat: inspect client send blocking, connections, and network.
- Broker enqueue grows while dequeue lags: inspect consumer capacity or downstream.
- Sustained high in-flight count: inspect prefetch/window, slow handlers, or held ACKs/transactions.
- Store/paging growth: inspect backlog bytes, disk capacity, and address policies.
- Rising DLQ arrivals: tuning may be exposing handler/retry bugs rather than improving real performance.

### 13.3. Do Not Confuse Averages with Percentiles

If each message has latency `L_i`, p95 is the element at the 95th percentile of the sorted sequence. Never average per-thread p95 values to compute system-wide p95. With multiple producers/consumers, aggregate samples in a distribution-preserving way or use HDR Histograms/metrics histograms with proper merging.

## 14. Before-and-After Tuning A/B Procedure

Follow in order:

1. **Freeze baseline:** record broker/client/JVM/config checksums, workload, and 5-run results.
2. **Pick one hypothesis:** e.g., prefetch 100 is too low, leaving consumers idle waiting for dispatch.
3. **Change one parameter:** edit only prefetch; do not change consumer count, heap, and transaction batch simultaneously.
4. **Restart/reload properly:** confirm the new config is active, not merely edited on disk.
5. **Warm-up:** run one pass and discard its numbers.
6. **Measure:** run 5 passes with the same queue/payload/count/delivery mode.
7. **Validate correctness:** all messages delivered, no unexpected backlog, no DLQ spike, no missing/duplicate event IDs.
8. **Compare:** throughput, p50/p95/p99, resource consumption, and variance.
9. **Accept/reject:** keep the change only if it improves target metrics without violating durability or SLOs.
10. **Record rollback:** save the previous configuration and revert steps.

To reduce time-dependent load bias, alternate A/B/A/B rather than running all baseline runs first and all tuned runs afterward. Do not run two brokers writing to the same disk if that creates asymmetric contention.

### 14.1. Acceptance Criteria

A change may be accepted if:

- Completion throughput improves or maintains sufficient headroom per capacity targets.
- p95/p99 stays within SLO; any trade-offs are approved by the owner.
- Zero message loss and no unexpected duplicate rate beyond contract.
- No abnormal rise in DLQ/expiry/redelivery.
- Broker memory, store, disk, and CPU retain headroom.
- Results repeat across runs rather than relying on a single best run.

Do not set a universal fixed percentage improvement threshold across all systems. Targets depend on baseline, SLA, and resource costs.

## 15. Practice Results Report Template

Fill the table with actual measurements:

| Field | Baseline | Tuned |
|---|---|---|
| Broker/version | | |
| Client/version/protocol | | |
| Persistence adapter/store | | |
| JVM/heap/CPU/disk | | |
| Producer/consumer count | | |
| Message count/payload bytes | | |
| Delivery mode/ack mode | | |
| Prefetch/window | | |
| Transaction batch | | |
| Producer send rate (msg/s) | | |
| Completion throughput (msg/s) | | |
| Latency p50/p95/p99 (ms) | | |
| End-of-run queue depth/in-flight | | |
| DLQ/expired/redelivery | | |
| CPU/GC/disk/paging | | |
| Missing/duplicate event IDs | | |

Conclusions must answer:

1. Which parameter changed and what was the initial hypothesis?
2. By what percentage did throughput change?
3. How did p95/p99 change?
4. Where did the bottleneck shift from and to?
5. Did durability, ordering, redelivery, and DLQ preserve their contracts?
6. Does the new configuration leave enough headroom for peak load?
7. Is a rollback needed, or are further capacity/paging/failover tests required?

## 16. Mistakes to Avoid

| Mistake | Why Results Are Wrong | Fix |
|---|---|---|
| Measuring the very first run | Startup/JIT/TLS/destination creation skew numbers | Separate warm-up and measured runs |
| Measuring only `send()` | Producer looks fast while queue builds a backlog | Measure consumer completion and queue depth |
| Reporting only mean latency | Hides tail latency | Report p50/p95/p99 |
| Comparing `nanoTime` across two hosts | Monotonic clocks do not share an epoch | Use one JVM or disciplined clock/tracing |
| Sharing one Session across threads | JMS Session is not thread-safe | One Session per thread |
| Changing multiple parameters at once | Cannot tell which change caused the effect | One variable at a time |
| Comparing persistent vs. non-persistent | Workloads have different durability | Keep delivery mode identical |
| Not verifying a clean queue | Leftover messages skew counts/latency | Dedicated destinations and count reconciliation |
| Ignoring in-flight/DLQ | Throughput looks fine while messages sit unfinished or failed | Inspect broker metrics and business outcomes |
| Running on differently loaded machines | CPU/disk/network contention corrupts A/B | Isolate or record background load |
| Picking the best of 5 runs | Selection bias | Report median, range, and all runs |
| Raising prefetch indefinitely | Degrades in-flight/memory/fairness | Step incrementally and monitor resources |
| Disabling persistence/sync for prettier numbers | Changes the durability contract | Separate profiles and state semantics explicitly |

## 17. Applied Exercises

1. Producer send rate reaches 20,000 msg/s while completion throughput is only 8,000 msg/s. Which metrics do you inspect to find the cause?
2. Raising prefetch from 100 to 1,000 lifts throughput by 15%, yet doubles p99 latency and sharply raises in-flight counts. Should the new configuration be accepted? State the conditions.
3. Why is `System.nanoTime()` suitable inside a single-JVM harness, yet unusable directly between producer and consumer on two separate hosts?
4. A persistent run gets faster after enabling async sends. Which semantics must be checked before concluding durability is uncompromised?
5. A 100-message batch transaction boosts throughput, yet a rollback redelivers 100 messages. How do you choose batch size considering latency and recovery cost?
6. Artemis slows down only when an address starts paging. Which disk/page/depaging indicators will you measure?
7. How do you distinguish a broker bottleneck from a database bottleneck when consumer handlers write to a DB?
8. Design an A/B test comparing Classic and Artemis over the same OpenWire client; list variables held constant and the limits of your conclusions.
9. Why is an end-of-run queue depth of 0 insufficient proof that no messages were lost or duplicated?
10. Write a before/after tuning report covering throughput, p95/p99, resources, DLQ, and event ID reconciliation, and propose a rollback gate.

## 18. References

- [ActiveMQ Classic — Performance](https://activemq.apache.org/components/classic/documentation/performance): factors affecting throughput and latency.
- [ActiveMQ Classic — Consumer Prefetch](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): prefetch limits and dispatch impact.
- [ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): memory limits and producer behavior when the broker is full.
- [ActiveMQ Artemis — Performance Tuning](https://artemis.apache.org/components/artemis/documentation/latest/perf-tuning.html): tuning broker/client, journal, and network.
- [ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): max size, paging, redelivery, and address policies.
- [ActiveMQ Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): producer/consumer flow control and windows.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): delivery modes, acknowledgments, and transaction semantics.
- [Java System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()): measuring elapsed time with a monotonic clock.

**Key Takeaway:** Benchmarks are meaningful only when workload, durability, client, environment, and metric definitions remain consistent. Measure both producer send rate and consumer completion throughput, report p50/p95/p99, monitor queue/in-flight/DLQ counts, and vary one parameter at a time. A good configuration must improve throughput or headroom while preserving message semantics and business SLOs.
