# Designing Measurements for Throughput, p95/p99 Latency, and Error Rate

> **Chapter:** Performance  
> **Scope:** Apache ActiveMQ Classic and Artemis; JMS producer/consumer, persistent delivery, transactions, broker storage, queue backlog, and protocol/network.  
> **Objective:** Design repeatable and explainable benchmarks that measure **throughput**, **p95/p99 latency percentiles**, and **error rate** separately; distinguish sent, broker-committed, consumer-received, and ACKed messages; and avoid "messages/second" measurements that do not reflect real-world SLAs.

## 1. A Single messages/second Number Is Not Enough to Conclude a Broker Is Fast

Suppose a benchmark reports:

```text
Run A: 80,000 messages/s
Run B: 62,000 messages/s
```

Run A might send NON_PERSISTENT messages without transactions and with the consumer turned off; Run B might send PERSISTENT messages, commit in batches, and have the consumer ACK after processing. Comparing these two numbers is meaningless for evaluating the performance of the same workload.

A valuable report must answer:

- **Throughput:** how many messages or bytes are completed in one second?
- **Latency:** how long does a message take from which point to which point; what are p95/p99?
- **Error rate:** how many messages/operations fail, time out, roll back, duplicate, or fail to complete within SLA?
- **Measured guarantees:** persistent or non-persistent; ACK/transaction; single or multiple producers/consumers; same broker or across a network bridge?
- **Load conditions:** payload size, batch, concurrency, protocol, storage, TLS, prefetch, queue depth, and run duration?

A benchmark does not just measure maximum speed. It must show **what throughput the broker achieves while keeping latency and error rates within limits**.

## 2. Define the Three Metric Groups Before Running

### 2.1. Throughput: Distinguish Offered, Accepted, and Completed

There are at least three different rates:

| Metric | Numerator | Meaning |
| --- | --- | --- |
| **Offered throughput** | Messages the load generator intends to emit | Load the application asks the system to accept |
| **Producer committed throughput** | Messages belonging to successfully committed producer transactions | Producer data confirmed by the broker under the measured configuration |
| **Consumer completed throughput** | Messages successfully processed and ACKed/committed by consumers | Work that actually completes the entire pipeline |

Formulas:

\[
T_{\text{producer}} =
\frac{N_{\text{producer committed}}}{t_{\text{end}}-t_{\text{start}}}
\]

\[
T_{\text{completed}} =
\frac{N_{\text{consumer ACK committed}}}{t_{\text{end}}-t_{\text{start}}}
\]

The unit is usually messages/second. For varying payload sizes, add payload throughput:

\[
B_{\text{payload}} =
\frac{\sum \text{completed payload bytes}}{\Delta t}
\]

This can be expressed in MB/s (1 MB = 1,000,000 bytes) or MiB/s (1 MiB = 1,048,576 bytes); the report must state the unit clearly.

**Do not count a `send()` call as a committed message.** With a transacted JMS session, `send()` only enlists the message in the current transaction; the confirmation boundary is when `session.commit()` returns successfully. Likewise, consumer receive does not mean the work has been ACKed.

### 2.2. Latency: p95/p99 Depend on Start and End Points

There is no single "broker latency." Name each measurement explicitly:

| Measurement Name | Start | End | Includes |
| --- | --- | --- | --- |
| Producer send latency | Before `send()` | `send()` returns | Client serialization, network/provider, and send response; depends on sync mode |
| Producer commit latency | Before `commit()` | `commit()` returns | Transaction commit, persistence/round trip depending on provider |
| Queue delivery latency | Broker receives/commits message | Consumer receives | Queue wait, dispatch, prefetch, network |
| **End-to-end delivery latency** | Producer creates/sends event | Consumer receives event | Producer send/commit + queue wait + dispatch/network |
| Consumer processing latency | Consumer starts processing | Business operation finishes | Deserialization, validation, DB/API |
| **End-to-end completion latency** | Producer emits event | Consumer business + ACK commit finish | Entire pipeline up to processing confirmation |

A p99 measurement without clearly stated timestamps cannot be compared. For example, "p99 = 20 ms" might be `send()` p99 while the consumer waits 5 seconds in the queue.

### 2.3. Error Rate: Choose the Right Denominator

Separate three types of rates:

**Operation error rate**

\[
E_{\text{operation}} =
\frac{\text{Failed operations}}{\text{Total attempted operations}}
\]

Operations include send, commit, receive, ACK/commit, and reconnect. One message retried three times can produce multiple operation failures.

**Message terminal failure rate**

\[
E_{\text{message}} =
\frac{\text{Unique eventIds ending in failed state}}{\text{Unique eventIds offered}}
\]

Count as failed only once a final outcome is reached per deadline/policy. Messages still pending must be reported separately, not silently dropped from the denominator.

**Deadline miss rate**

\[
E_{\text{deadline}} =
\frac{\text{Unique eventIds not completed within SLA}}{\text{Unique eventIds offered}}
\]

Additionally, report **duplicate delivery rate**, **redelivery rate**, **rollback rate**, and **unknown commit outcome**. These are important signals and should not be lumped indiscriminately into a single error rate.

## 3. Percentiles Matter More Than Averages When Evaluating Tail Latency

Suppose there are 100,000 latency samples sorted in ascending order:

- **p50:** 50% of messages have latency no greater than this value; close to median.
- **p95:** 95% of messages complete at or below this value; 5% are slower.
- **p99:** 99% of messages complete at or below this value; 1% are slower.
- **p99.9:** deeper tail; requires a sufficiently large sample count and stable measurement.

Example:

```text
Run X: p50 = 4 ms, p95 = 12 ms, p99 = 25 ms
Run Y: p50 = 3 ms, p95 = 18 ms, p99 = 240 ms
```

Run Y has a lower median but a very poor tail. If an API must respond within 100 ms, p99 = 240 ms may be unacceptable even if the average looks great.

### 3.1. Why Not Report Only the Average?

Suppose 99 messages take 5 ms and one message takes 2,000 ms:

\[
\text{average} = \frac{99 \times 5 + 2000}{100}
= 24.95\text{ ms}
\]

An average of 24.95 ms hides one message delayed by 2 seconds. p99 exposes this tail more clearly (depending on percentile method and sample count).

### 3.2. Sample Count Affects p99 Reliability

- 100 samples: p99 essentially reflects a single extreme point and is very noisy.
- 1,000 samples: only about 10 samples in the 1% tail.
- 100,000 samples: about 1,000 samples in the 1% tail, more useful for observing the distribution.
- 1,000,000 samples: even more tail data, though independent runs and steady conditions are still needed.

**Do not publish p99 from a few dozen messages.** For short benchmarks, report p50/p95 along with the sample count and mark p99 as insufficient for high confidence.

### 3.3. Histograms Must Preserve Tail Resolution

Storing every latency in a list and sorting it can consume large amounts of RAM. Use a histogram with configurable precision, such as HDR Histogram, to record the distribution in logarithmic buckets.

Report:
- Sample count.
- p50, p95, p99, and p99.9 if sample count is sufficient.
- min/max and mean (for supplementary context only).
- Unit, precision, and histogram range.
- Count of overflow/unrecorded samples, if any.

**Never report only p99 from a histogram that was reset mid-run or suffered unrecorded overflows.**

## 4. Preventing Coordinated Omission: Load Generators Can Also Hide Latency

### 4.1. Closed-Loop Test

A producer sends one message, waits for the result/ACK, and then sends the next message. When the broker slows down, the producer automatically slows down. No new requests are issued while the broker is stalled, so the histogram misses the periods when the system should have served additional requests.

This is **coordinated omission**: the load generator coordinates to reduce load according to system latency, making tail latency look better than reality.

Closed-loop tests remain useful for measuring **saturation throughput** and performance under producer backpressure, but they do not represent traffic whose arrival rate is independent of response time.

### 4.2. Open-Loop/Rate-Controlled Test

A generator emits messages on a fixed schedule, e.g., 5,000 messages/s, regardless of whether previous messages have completed:

```text
Expected arrival:
t=0ms    M1
t=0.2ms  M2
t=0.4ms  M3
...
t=200ms  M1001

Actual broker slow:
M1 completes 3ms
M2 completes 4ms
M3 completes 250ms
...
```

Open-loop answers: "If the application continues offering 5,000 messages/s, what happens to p99 and backlog?" Record all of:
- **Scheduled/expected arrival time**.
- Actual send start/completion.
- Deadline misses and queue backlog.
- Number of times the generator fell behind schedule.

You can use HdrHistogram `recordValueWithExpectedInterval(...)` to correct coordinated omission in closed-loop harnesses, but a better approach for SLAs is to record both **scheduled arrival** and **actual completion** to analyze the true delay. Do not use histogram correction as a substitute for a properly designed load generator.

## 5. Lock Down the Workload Contract Before Tuning

A benchmark is meaningful only when runs hold the same conditions. Record at least:

| Category | Parameters to Fix/Record |
| --- | --- |
| Broker | Classic/Artemis, version, JVM, heap, GC, persistence adapter/journal, broker config |
| Client | Client version, JMS namespace, protocol (OpenWire/Core/AMQP), connection count |
| Delivery | Persistent/non-persistent, priority, TTL, transaction, ACK mode |
| Payload | Bytes/message, size distribution, entropy/compressibility, body type |
| Concurrency | Producer count, consumer count, session/thread count, prefetch/window |
| Queue | Queue/topic, routing type, selectors, durable subscriptions, start/end queue depth |
| Transaction | Batch size, commit frequency, XA/local transaction |
| Storage | Disk/volume, filesystem, IOPS, fsync latency, journal settings, paging |
| Network | RTT, bandwidth, packet loss, TLS, container/VM topology |
| Consumer | Handler CPU, DB/API calls, processing delay, idempotency |
| Load | Offered rate, duration, warm-up, measurement window, run count |
| Outcome | Throughput, p50/p95/p99, operation/message error, duplicate, redelivery |

**Comparing Classic and Artemis requires identical semantics**, not just identical payloads. If Classic uses persistent+transaction+ACK while Artemis uses non-persistent+auto-ack, the results cannot be used to conclude which broker is faster for a production workload.

## 6. Design a Benchmark Matrix Instead of Running Only One Scenario

### 6.1. Sequential Baseline

Start with:
- One producer.
- One consumer.
- One queue.
- One payload size.
- One broker.
- One transaction batch.
- No selector, no priority, no network bridge.

The goal is to validate the harness and establish a baseline. Do not treat a single-threaded baseline as the broker's maximum capacity.

### 6.2. Change One Variable at a Time

| Axis | Suggested Test Levels | Question |
| --- | --- | --- |
| Payload | 256 B, 1 KiB, 10 KiB, 100 KiB | Is per-message overhead or bytes/network the limit? |
| Producer | 1, 2, 4, 8, 16 | How far does broker ingress scale? |
| Consumer | 1, 2, 4, 8, 16 | Does dispatch/ACK scale with workers? |
| Batch commit | 1, 10, 50, 100, 500 | How much does throughput rise and how much does tail latency grow? |
| Delivery mode | NON_PERSISTENT vs PERSISTENT | What is the durability cost? |
| ACK | AUTO_ACK vs transacted commit | How does ACK/transaction overhead affect performance? |
| Protocol | Classic OpenWire, Artemis Core, AMQP 1.0 | How do adapter/network stacks affect results? |
| Storage | Local SSD, real volume, network storage | Is fsync/IOPS the bottleneck? |
| TLS | Off/on matching production | What is encryption/handshake/CPU cost? |
| Network | Localhost, same AZ, cross-zone/WAN | How do RTT and link throughput impact performance? |

Changing multiple variables at once makes it impossible to isolate causality. Once baseline and bottlenecks are identified, run a factorial/load matrix to check interactions between concurrency, payload, and storage.

### 6.3. Warm-up, Measurement Window, and Repetition

A basic procedure:

1. Start the broker and wait for recovery/storage/acceptors to stabilize.
2. Provision a dedicated queue and verify it is empty.
3. Run a **warm-up** for 30–120 seconds (or a fixed message count), excluded from the main report.
4. Wait for the queue to drain and the system to return to steady state.
5. Run the measurement for 60–300 seconds at the target load.
6. Repeat at least 3–5 times with identical configuration and workload seed.
7. Report median/range across runs, rather than picking only the best run.
8. Collect broker/JVM/disk/network metrics during the same measurement window.
9. Check final queue backlog; if not drained, producer throughput cannot be called completed workload throughput.
10. Capture configs/versions and logs so others can reproduce the run.

Warm-up matters because JIT, class loading, connection creation, disk cache, and broker recovery can make the first few seconds differ from steady state. Do not include broker startup time in message throughput if measuring steady state; if measuring cold-start, treat that as a separate benchmark.

## 7. Measure p95/p99 with the Right Clock and Boundaries

### 7.1. Same JVM: Use `System.nanoTime()`

`System.nanoTime()` is suitable for measuring durations because it is monotonic and unaffected by system clock jumps from NTP/time adjustments. A producer can write a timestamp into a property and the consumer can read it **if producer and consumer run in the same JVM**:

```java
long sentNanos = System.nanoTime();
message.setLongProperty("sentNanos", sentNanos);
producer.send(message);

// Consumer thread in the SAME JVM:
long latencyNanos =
        System.nanoTime() - message.getLongProperty("sentNanos");
```

This measurement covers the interval from before the producer calls send until the consumer receives the message. If the producer transaction commits in batches, it also includes batch commit wait time—which must be documented in the report.

### 7.2. Different JVMs/Machines: Do Not Subtract Two `nanoTime()` Values

`System.nanoTime()` values are only comparable within the same process/JVM; do not pass one from machine A to machine B and subtract it as a global timestamp.

Options:
- Measure **producer latency** at the producer and **consumer processing latency** at the consumer as two separate histograms.
- Synchronize wall clocks with NTP/PTP, measure clock offset, and compute end-to-end latency with known error bounds.
- Record scheduled arrival on the load generator and correlate events by `eventId`; collect hop timestamps.
- Use tracing with clock correction when analyzing distributed spans.

**Do not report cross-machine end-to-end p99 with uncontrolled clock skew.**

### 7.3. Timestamp Before Send or After Send?

- Recorded before `send()` → includes serialization/send/commit time and queue wait.
- Recorded after `send()` returns → excludes the send invocation time; if the producer is transacted, the message may not be committed yet.
- Recorded after producer `commit()` → measures from broker-confirmed producer transaction to consumer receive, though the timestamp must be propagated/correlated accurately.
- Recorded after consumer ACK commit → measures completion latency rather than receive latency.

The report must state clearly which boundary is chosen. Never change boundaries between two runs and compare their p99.

## 8. Configure the Broker So Benchmarks Do Not Mismeasure

### 8.1. Artemis: ANYCAST Queue and Core Acceptor

Example fragment in Artemis `broker.xml`:

```xml
<acceptors>
    <acceptor name="core">tcp://0.0.0.0:61616?protocols=CORE</acceptor>
</acceptors>

<addresses>
    <address name="bench.orders">
        <anycast>
            <queue name="bench.orders" durable="true"/>
        </anycast>
    </address>
</addresses>
```

- `ANYCAST` is appropriate for queue work distribution.
- Pre-provision the queue to avoid including auto-create/binding overhead in the first measurement.
- Use the same journal/persistence configuration for all durable comparison runs.
- Document `address-full-policy`/`max-size-bytes` and paging state. If one run starts paging while another does not, latency/throughput are not under the same conditions.
- If using TLS/AMQP, configure the acceptor/client for the exact protocol and either measure handshakes separately or reuse connections consistently.

### 8.2. Classic: OpenWire and KahaDB

Example fragment in ActiveMQ Classic `activemq.xml`:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="bench-classic"
        persistent="true">
    <persistenceAdapter>
        <kahaDB directory="${activemq.data}/bench-kahadb"/>
    </persistenceAdapter>
    <transportConnectors>
        <transportConnector name="openwire"
                            uri="tcp://0.0.0.0:61616"/>
    </transportConnectors>
</broker>
```

Use a separate store per run if isolation is needed; never delete KahaDB files while the broker is running. When measuring persistent throughput, keep the same delivery mode, transaction batch, and disk policy.

### 8.3. Do Not Let Leftover Queue Backlog Skew Results

Before each run:
- The queue must be empty or have a documented baseline backlog.
- No non-benchmark consumers are competing.
- No other durable subscriptions/topics are retaining messages.
- No bridge/network connector is inadvertently forwarding messages to another broker.
- No scheduled/expired/DLQ messages are mixed into the test queue.
- After the run, account for enqueued, dequeued, pending, and in-flight counts.

If 2 million messages remain in the queue at the end of a run, the producer may simply be outpacing the consumer; **high producer throughput does not mean the system can complete the workload**.

## 9. Maven and Java/Jakarta JMS Benchmark Baseline

Example using the Artemis 2.50.0 Jakarta client and HdrHistogram. Choose a compatible Artemis/client version and pin it via your project BOM or dependency management:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>2.50.0</version>
    </dependency>
    <dependency>
        <groupId>org.hdrhistogram</groupId>
        <artifactId>HdrHistogram</artifactId>
        <version>2.2.2</version>
    </dependency>
</dependencies>
```

Artemis 2.50.0 uses Maven groupId `org.apache.artemis` and the Jakarta client artifact. The code below uses `jakarta.jms`. If benchmarking ActiveMQ Classic 5.18.x, the client typically uses `javax.jms`; use the corresponding adapter/source and matching client version. **Do not mix `javax.jms` and `jakarta.jms` on the same compile classpath and treat them as the same API.**

### 9.1. Baseline Harness: One Producer, One Consumer, Persistent, Transacted

Objectives:
- One pre-provisioned queue.
- One producer sending `BytesMessage` with a fixed payload size.
- Producer commits every batch.
- Consumer reads and validates the payload, committing ACKs in batches.
- Latency histogram records from **before send** to **consumer receive** in the same JVM.
- Completed throughput is measured from before the first message until after the final consumer commit.

```java
import jakarta.jms.BytesMessage;
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.HdrHistogram.Histogram;

import java.util.Arrays;
import java.util.Random;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

public final class BrokerPerformanceProbe {

    private static void require(boolean ok, String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    private static void consume(
            ActiveMQConnectionFactory factory,
            String queueName,
            String runId,
            int count,
            int payloadBytes,
            int batchSize,
            byte[] expectedPayload,
            Histogram latency,
            CountDownLatch ready,
            CountDownLatch done,
            AtomicBoolean producerDone,
            AtomicBoolean abort,
            AtomicReference<Exception> consumerFailure,
            AtomicLong consumerEndNanos) throws Exception {

        try (Connection connection = factory.createConnection()) {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            MessageConsumer consumer = null;

            try {
                Queue queue = session.createQueue(queueName);
                consumer = session.createConsumer(queue);
                connection.start();
                ready.countDown();

                boolean[] seen = new boolean[count];
                int received = 0;
                int emptyPollsAfterProducerDone = 0;

                while (received < count && !abort.get()) {
                    Message raw = consumer.receive(1000);

                    if (raw == null) {
                        if (abort.get()) break;

                        if (producerDone.get()) {
                            emptyPollsAfterProducerDone++;
                            if (emptyPollsAfterProducerDone >= 30) {
                                throw new IllegalStateException(
                                    "Missing messages after producer completed");
                            }
                        }
                        continue;
                    }

                    emptyPollsAfterProducerDone = 0;
                    require(raw instanceof BytesMessage,
                            "Expected BytesMessage");

                    BytesMessage message = (BytesMessage) raw;
                    require(runId.equals(
                            message.getStringProperty("runId")),
                            "runId mismatch");

                    int sequence = message.getIntProperty("sequence");
                    require(sequence >= 0 && sequence < count,
                            "sequence out of range: " + sequence);
                    require(!seen[sequence],
                            "duplicate sequence: " + sequence);
                    seen[sequence] = true;

                    long bodyLength = message.getBodyLength();
                    require(bodyLength == payloadBytes,
                            "payload length mismatch: " + bodyLength);

                    byte[] actual = new byte[payloadBytes];
                    int read = message.readBytes(actual);
                    require(read == payloadBytes,
                            "BytesMessage truncated");
                    require(Arrays.equals(actual, expectedPayload),
                            "payload content mismatch");

                    long sentNanos =
                            message.getLongProperty("sentNanos");
                    long elapsedNanos =
                            System.nanoTime() - sentNanos;
                    require(elapsedNanos > 0,
                            "Invalid same-JVM latency sample");
                    latency.recordValue(elapsedNanos);

                    received++;
                    if (received % batchSize == 0
                            || received == count) {
                        session.commit();
                    }
                }

                if (received == count) {
                    consumerEndNanos.set(System.nanoTime());
                } else {
                    session.rollback();
                }

            } catch (Exception failure) {
                try {
                    session.rollback();
                } catch (Exception rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                if (consumer != null) consumer.close();
                session.close();
            }
        } finally {
            ready.countDown();
        }
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 6,
                "Usage: <brokerUrl> <queue> <runId> "
                + "<count> <payloadBytes> <batchSize>");

        String brokerUrl = args[0];
        String queueName = args[1];
        String runId = args[2];
        int count = Integer.parseInt(args[3]);
        int payloadBytes = Integer.parseInt(args[4]);
        int batchSize = Integer.parseInt(args[5]);

        require(runId.matches("[A-Za-z0-9_-]{1,32}"),
                "runId must be safe ASCII");
        require(count > 0 && count <= 1_000_000,
                "count out of range");
        require(payloadBytes > 0 && payloadBytes <= 1_048_576,
                "payloadBytes out of range");
        require(batchSize > 0 && batchSize <= count,
                "batchSize out of range");

        byte[] payload = new byte[payloadBytes];
        new Random(42).nextBytes(payload);

        Histogram latency =
                new Histogram(TimeUnit.HOURS.toNanos(1), 3);

        CountDownLatch ready = new CountDownLatch(1);
        CountDownLatch done = new CountDownLatch(1);
        AtomicBoolean producerDone = new AtomicBoolean(false);
        AtomicBoolean abort = new AtomicBoolean(false);
        AtomicReference<Exception> consumerFailure =
                new AtomicReference<>();
        AtomicLong consumerEndNanos = new AtomicLong();

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        Thread consumerThread = new Thread(() -> {
            try {
                consume(factory, queueName, runId, count,
                        payloadBytes, batchSize, payload,
                        latency, ready, done, producerDone, abort,
                        consumerFailure, consumerEndNanos);
            } catch (Exception failure) {
                consumerFailure.set(failure);
                abort.set(true);
            } finally {
                done.countDown();
            }
        }, "benchmark-consumer");

        consumerThread.start();

        Exception producerFailure = null;

        try (Connection producerConnection =
                     factory.createConnection()) {

            Session producerSession = producerConnection.createSession(
                    true, Session.SESSION_TRANSACTED);
            MessageProducer producer = null;

            try {
                Queue queue = producerSession.createQueue(queueName);
                producer = producerSession.createProducer(queue);
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                require(ready.await(10, TimeUnit.SECONDS),
                        "Consumer did not become ready");

                require(!abort.get(),
                        "Consumer failed before measurement");

                // Connection/session/consumer setup is outside the measurement window.
                long startNanos = System.nanoTime();

                try {
                    for (int i = 0; i < count; i++) {
                        require(!abort.get(),
                                "Consumer requested benchmark abort");

                        BytesMessage message =
                                producerSession.createBytesMessage();
                        message.writeBytes(payload);
                        message.setStringProperty("runId", runId);
                        message.setIntProperty("sequence", i);

                        // Only compare nanoTime within the same JVM.
                        message.setLongProperty(
                                "sentNanos", System.nanoTime());

                        producer.send(message);

                        if ((i + 1) % batchSize == 0
                                || i + 1 == count) {
                            producerSession.commit();
                        }
                    }
                } catch (Exception failure) {
                    try {
                        producerSession.rollback();
                    } catch (Exception rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                    throw failure;
                } finally {
                    producerDone.set(true);
                }

                require(done.await(2, TimeUnit.MINUTES),
                        "Consumer did not finish within deadline");

                if (consumerFailure.get() != null) {
                    throw new IllegalStateException(
                            "Consumer failed", consumerFailure.get());
                }

                long endNanos = consumerEndNanos.get();
                long elapsedNanos = endNanos - startNanos;
                require(elapsedNanos > 0,
                        "Invalid measurement duration");

                double seconds = elapsedNanos / 1_000_000_000.0;
                double messagesPerSecond = count / seconds;
                double mibPerSecond =
                        (count * (double) payloadBytes)
                        / (1024.0 * 1024.0) / seconds;

                System.out.printf(
                    "completed=%d duration=%.3fs "
                    + "throughput=%.1f msg/s payload=%.2f MiB/s%n",
                    count, seconds, messagesPerSecond, mibPerSecond);

                System.out.printf(
                    "latency p50=%.3fms p95=%.3fms "
                    + "p99=%.3fms max=%.3fms samples=%d%n",
                    latency.getValueAtPercentile(50.0) / 1_000_000.0,
                    latency.getValueAtPercentile(95.0) / 1_000_000.0,
                    latency.getValueAtPercentile(99.0) / 1_000_000.0,
                    latency.getMaxValue() / 1_000_000.0,
                    latency.getTotalCount());

            } catch (Exception failure) {
                producerFailure = failure;
                abort.set(true);
                producerDone.set(true);
            } finally {
                if (producer != null) producer.close();
                producerSession.close();
            }

        } finally {
            producerDone.set(true);
        }

        if (!done.await(30, TimeUnit.SECONDS)) {
            abort.set(true);
            consumerThread.interrupt();
            throw new IllegalStateException("Consumer thread did not stop");
        }
        if (consumerFailure.get() != null) {
            throw new IllegalStateException(
                    "Consumer failed", consumerFailure.get());
        }
        if (producerFailure != null) {
            throw producerFailure;
        }
    }
}
```

### 9.2. How to Run and Mandatory Preconditions

Example `main` arguments:

```text
tcp://localhost:61616 bench.orders run-001 100000 1024 100
```

Meaning:
- 100,000 messages.
- 1,024-byte payload.
- Producer and consumer commit every 100 messages.
- PERSISTENT delivery mode.
- Producer transaction commit and consumer transaction ACK.
- One producer thread, one consumer thread.
- Producer/consumer timestamps in the same JVM.
- Throughput ends after the consumer commits the final batch.

**The queue must be pre-provisioned and empty before the run.** If auto-create is disabled on the broker, `session.createQueue()` only creates a client-side destination object and may not create a durable queue as expected. Declare the queue on the broker and verify routing/durability.

### 9.3. Reading the Harness Output Correctly

`throughput` is **consumer-completed throughput** within the measurement window, because the clock stops after the final consumer commit. It is not the maximum producer send rate.

`payload MiB/s` counts only body bytes. It is not network wire throughput: it excludes protocol headers, TLS framing, TCP/IP, retransmissions, or broker journal writes.

`latency p50/p95/p99` measures from the timestamp right before `producer.send()` until the consumer receives the body. It **does not include consumer business processing or final ACK commit time**. Throughput does include the final consumer commit; therefore the two metrics have different boundaries and must be documented clearly.

`batchSize` affects both throughput and latency:
- Larger batches reduce commit count, usually increasing throughput.
- The first message in a batch waits longer before the producer transaction commits, increasing latency.
- Consumer batch ACKs also increase the time messages remain in the delivering state before commit.
- Do not pick the largest batch just for high throughput; compare p95/p99 and error rate.

**Code limitation:** this is a single-producer/single-consumer, closed-loop/saturation-style baseline, not an open-loop fixed-rate generator. It does not measure operation error rate in a failed run; on failure it fails fast to avoid reporting a partial run as valid throughput. Section 12 presents how to record error metrics for realistic load harnesses.

## 10. Scaling to Multiple Producers/Consumers Without Breaking Benchmark Correctness

### 10.1. Do Not Share a JMS Session Across Threads

A JMS `Session` and the producers/consumers created from it are not meant for arbitrary concurrent use across threads. Each worker should have:
- Its own Connection/Session or a properly configured connection pool.
- Its own producer/consumer.
- Its own transaction/ACK boundary.
- Its own worker ID and sequence, and unique event IDs.
- A local histogram merged after the run.

Do not spawn 16 threads sharing one `Session`; client-side races and lock contention can cause the benchmark to measure API misuse rather than broker capacity.

### 10.2. Event Identity Pattern for Multiple Producers

```text
runId = run-42
producerId = p-03
sequence = 000001234
eventId = run-42:p-03:000001234
```

If every producer simply uses sequences starting at 0, the consumer cannot distinguish messages with the same sequence number. Use a unique `eventId` and track counts per producer.

### 10.3. Merging Histograms

With a single consumer thread, `Histogram` has a single writer and needs no concurrent writes. With multiple consumers:
- Use a separate histogram per consumer and merge them after workers stop; or
- Use HdrHistogram's `Recorder`/`ConcurrentHistogram` API properly for concurrent recording.
- Never average per-worker p99 values to produce a system-wide p99. You must **merge the distributions/sample buckets** and compute percentiles on the merged histogram.

For example, worker A has p99 = 10 ms and worker B has p99 = 100 ms; the average of the two p99s (55 ms) **is not the p99 of all messages**.

## 11. Open-Loop Measurement at a Fixed Offer Rate

When an SLA specifies "5,000 events/s with p99 < 100 ms," the generator must maintain the offer rate even when the broker slows down. Each event has:
- `scheduledAtNanos`: when the generator intended to emit it.
- `actualSendAtNanos`: when the send actually started.
- Unique `eventId`.
- `deadlineNanos` or relative deadline.

Pseudocode:

```java
long intervalNanos = 1_000_000_000L / targetRate;
long nextScheduled = System.nanoTime();

for (long sequence = 0; sequence < total; sequence++) {
    long scheduled = nextScheduled;
    waitUntil(scheduled); // controlled park/scheduler, no busy-spin
    long actual = System.nanoTime();

    if (actual - scheduled > allowedScheduleLatenessNanos) {
        scheduleLateCounter.increment();
    }

    sendWithProperties(sequence, scheduled, actual);
    nextScheduled += intervalNanos;
}
```

This is **pseudocode**; implement `waitUntil` with an appropriate scheduler/park and measure the generator's own lateness. If synchronous producer sends block for long periods, the generator may fall behind schedule; report **offered rate**, **actual rate**, **schedule lateness**, and backlog. Do not report "target 5,000/s" as if 5,000/s were actually emitted.

To measure end-to-end latency in the same JVM:

\[
L_{\text{scheduled}} = t_{\text{consumer receive}} - t_{\text{scheduled arrival}}
\]

This is the latency from when the workload should have been offered. Compare with:

\[
L_{\text{actual}} = t_{\text{consumer receive}} - t_{\text{actual send}}
\]

`L_scheduled` reflects generator delay caused by a busy system; `L_actual` omits that portion and can look artificially good.

## 12. Designing Error Counters and Classifying Outcomes

### 12.1. Minimum Counters

| Counter | Increment When | Do Not Confuse With |
| --- | --- | --- |
| `sendAttempts` | A send attempt starts | Unique messages |
| `sendFailures` | `send()` throws an error | Transaction commit failure |
| `producerCommitFailures` | Producer transaction commit fails/times out | Certainty that message was not written |
| `receiveTimeouts` | Receive reaches deadline with no message | Message terminal failure |
| `validationFailures` | Body/type/sequence/schema/checksum mismatch | Broker transport failure |
| `consumerCommitFailures` | ACK/transaction commit fails | Certainty that message will immediately redeliver |
| `redeliveries` | Delivery flag/count indicates redelivery | Business duplicate |
| `duplicateEventIds` | Same eventId observed multiple times | Multiple operation retries |
| `reconnects` | Client reconnects | Single broker crash |
| `deadlineMisses` | Event not completed within SLA | Terminal failure if still pending |

When `commit()` times out or the connection resets, the outcome may be **unknown**: the broker may have committed while the client missed the response. Do not automatically mark it "message definitely failed"; keep a separate status and reconcile by `eventId`.

### 12.2. Computing Error Rates Properly

Example:
- 1,000,000 unique event IDs offered.
- 999,500 consumer-ACK-committed within deadline.
- 300 unique IDs terminally failed.
- 200 IDs still pending at deadline.
- 500 operation retries failed transiently but eventually succeeded.

Report:

\[
E_{\text{terminal}} = 300/1{,}000{,}000 = 0.03\%
\]

\[
E_{\text{deadline}} = (300+200)/1{,}000{,}000 = 0.05\%
\]

The operation retry failures are **500 operation errors**, not 500 failed unique messages. Duplicate deliveries are reported separately.

### 12.3. Do Not Exclude Timeouts/Exceptions from Histograms to Claim a Good p99

If you record latency only for fast-completing messages and discard timed-out messages:
- p99 can appear artificially low.
- The deadline miss rate disappears from the report.
- A run with severe broker failures can look "fast" because only a few surviving messages were measured.

Report **latency of completed messages + deadline miss/timeout count + pending backlog**. If a single SLA metric is desired, explicitly define timed-out events as censored latency/deadline misses rather than assigning latency = 0.

## 13. Collect Broker and JVM Metrics Alongside Load Metrics

### 13.1. Broker Metrics

**ActiveMQ Classic:**
- Queue `QueueSize`, `EnqueueCount`, `DequeueCount`, `InFlightCount`.
- Consumer count, producer count, dispatch rate.
- Store usage, temp usage, memory usage, KahaDB disk usage.
- NetworkConnector state, bridge reconnects, advisory demand if using network of brokers.
- JMX Broker/Queue/NetworkConnector MBeans.

**ActiveMQ Artemis:**
- Address/queue message count, delivering count, consumer count.
- Address memory usage and paging state/page store size.
- Journal/storage throughput, large-message store, disk usage.
- Acceptor/connection count, protocol/client metrics.
- Management API/JMX/console per exact version.

Do not compare metrics with different names directly if semantics differ; document the metric mapping in the benchmark report.

### 13.2. JVM/Host Metrics

- User/system CPU, run queue, context switches.
- Heap used/committed, allocation rate, GC pause/time.
- Direct/native memory and thread count.
- Disk IOPS, throughput, fsync/write latency, queue depth.
- Network bytes/s, RTT, packet loss/retransmits.
- Container CPU/memory throttling and cgroup limits.

If CPU is 25% while disk fsync p99 rises, persistent throughput can still be disk-bound. If broker CPU is low while client CPU is high, the load generator or serialization may be the bottleneck.

### 13.3. Do Not Slow Down the Benchmark Through Metrics Collection

- Overly frequent JMX scraping or continuous thread/heap dumps can introduce overhead.
- Debug/TRACE protocol logging can alter latency significantly.
- Payload logging increases CPU, allocations, and I/O.
- Keep metrics exporter configuration identical across runs.
- If tracing is enabled, record the sampling rate and export path; a "tracing on" benchmark is a different workload from "tracing off."

## 14. Identifying Bottlenecks from Throughput/Latency Shapes

| Symptom | Likely Cause | Next Experiment |
| --- | --- | --- |
| Throughput scales with producers then plateaus, high broker CPU | CPU/dispatch/serialization bottleneck | Profile, scale consumer/producer separately, measure CPU per message |
| Throughput plateaus, high disk latency/fsync | Persistent journal/storage bottleneck | Compare local SSD vs production volume, check sync/IOPS |
| Fast producer, continuously growing queue depth | Consumer throughput lower than ingress | Scale consumers, measure handler, DB, and ACK |
| Stable p50 but sharp p99 spike | Queue buildup, GC pause, disk tail, network jitter, large batch | Correlate latency histogram with GC/disk/queue metrics |
| p95/p99 increase with batch size | Waiting for batch commit or batch ACK | Reduce batch size, measure throughput trade-off |
| Throughput drops when adding consumers | Lock contention, downstream DB, prefetch, shared resource | Scale one component at a time and profile |
| High client CPU, low broker CPU | Generator/serialization/hashing/TLS/client threads | Isolate load generator, reduce instrumentation, add generators |
| Network bytes near link limit | Payload/headers/TLS/protocol overhead | Measure bytes/message, compression, and network path |
| Paging starts and tail latency rises | Address memory threshold exceeded, disk page reads/writes | Measure page store, queue backlog, and disk I/O |
| Error rate rises at high load | Timeouts, resource limits, connection churn, broker overload | Reduce offered rate, find saturation point and error class |

**Bottlenecks require correlated evidence.** High p99 alone does not prove disk is the cause; high CPU alone does not prove increasing heap will fix it.

## 15. Fair Comparison Between ActiveMQ Classic and Artemis

### 15.1. Lock Down Semantics Before Comparing

| Factor | Classic Run | Artemis Run |
| --- | --- | --- |
| Message body | Same bytes/payload | Same bytes/payload |
| Delivery mode | PERSISTENT | PERSISTENT |
| Producer | Same worker count and transaction batch | Same worker count and transaction batch |
| Consumer | Same concurrency/handler | Same concurrency/handler |
| ACK | Same local transaction or ACK mode | Same local transaction or ACK mode |
| Storage | KahaDB and disk documented | Artemis journal/paging and disk documented |
| Protocol | OpenWire/client version documented | Core or AMQP/client version documented |
| TLS/network | Same topology and policy | Same topology and policy |
| Workload | Same offered rate/payload distribution | Same offered rate/payload distribution |

Classic and Artemis differ in store architecture, clients, protocol adapters, and metrics. Never conclude "Artemis is X% faster" if:
- One side is persistent and the other is non-persistent.
- One side fsyncs every commit and the other uses a different policy.
- One side runs clients on the broker host and the other runs over the network.
- One side has real consumers and the other only measures sends.
- One side is paging and the other is not.
- Client/JMS namespace/version or batch size is not equivalent.

### 15.2. Report Two Benchmark Categories Separately

**Broker transport/persistence benchmark:** producer → broker → consumer, measuring protocol, journal, ACK, and storage.

**Application integration benchmark:** Spring/JMS, JSON serialization, validation, DB side effects, tracing, retries, and network dependencies.

Do not use a single end-to-end application metric to claim the broker engine itself is faster/slower; conversely, do not use a broker microbenchmark to forecast business workflow SLAs.

## 16. Benchmark Reports Should Follow a Fixed Structure

Report template:

```text
Run ID:
Date/time:
Broker product/version:
Client library/version:
JMS namespace / wire protocol:
Host/VM/container and JVM:
Persistence/store and disk:
Queue/address and routing type:

Workload:
  producers:
  consumers:
  payload bytes distribution:
  delivery mode:
  transaction batch:
  consumer ACK mode:
  offered rate:
  duration / warm-up:
  TLS / network RTT:

Results:
  offered messages:
  producer committed:
  consumer ACK committed:
  throughput completed (msg/s):
  payload throughput (MiB/s):
  latency p50 / p95 / p99 / max:
  operation error rate:
  terminal message failure rate:
  deadline miss rate:
  duplicate / redelivery:
  pending / in-flight at end:

Resource:
  broker CPU / heap / GC:
  client CPU:
  disk IOPS / fsync latency:
  network throughput / retransmit:
  queue depth / paging / store usage:

Conclusion:
  saturation point:
  p99 target met?:
  error budget met?:
  bottleneck evidence:
  known limitations:
```

Also record **run count, median/range across runs, histogram sample count, and raw result artifacts**. A report without workload/config cannot be reproduced.

## 17. Acceptance Test Matrix

| ID | Scenario | PASS Criteria |
| --- | --- | --- |
| P1 | 1 producer/1 consumer, 1KiB payload | Send commit count = receive/ACK commit count; no duplicates/missing |
| P2 | Warm-up followed by independent measurement | Warm-up excluded from main histogram/report |
| P3 | Payloads 256B/1KiB/10KiB/100KiB | Both message/s and MiB/s throughput recorded together |
| P4 | Batch 1/10/100/500 | Both p95/p99 and throughput compared, not just max throughput |
| P5 | Increasing producer concurrency | Offered and achieved rates distinguished |
| P6 | Increasing consumer concurrency | Queue depth/in-flight/ACK throughput recorded |
| P7 | Persistent vs non-persistent | Two separate results, not compared as identical guarantees |
| P8 | Transacted producer/consumer | Commit/ACK boundary clearly defined |
| P9 | Increased broker storage latency | p95/p99 and throughput correlated with disk metrics |
| P10 | Broker paging/backlog growth | Paging state, disk growth, and tail latency recorded |
| P11 | Open-loop fixed rate | Scheduled rate, actual rate, lateness, and deadline misses recorded |
| P12 | Error injection (broker restart/network reset) | Operation errors, unknown commits, redeliveries, and duplicates classified |
| P13 | 3–5 repeated runs | Median/range reported, not cherry-picking best run |
| P14 | Classic vs Artemis | Equivalent delivery/ACK/persistence/protocol semantics |
| P15 | End-of-run queue state | Pending/in-flight reported, not assuming all completed |
| P16 | p99 sample count | Sufficient samples or percentile explicitly marked low-confidence |

## 18. Checklist Before Publishing "Broker Achieved X msg/s"

- [ ] Defined offered, producer committed, and consumer completed throughput.
- [ ] Locked down start/end boundaries for every latency metric.
- [ ] Reported p50/p95/p99 and sample count; not just average.
- [ ] Addressed coordinated omission and load generator type.
- [ ] Handled same-JVM `nanoTime` or clock synchronization properly.
- [ ] Fixed payload, body type, size distribution, and delivery mode.
- [ ] Measured producer transaction/commit and consumer ACK boundaries.
- [ ] Pre-provisioned and cleaned queue before run; recorded final queue depth.
- [ ] Eliminated unintended consumers, bridges, or background traffic.
- [ ] Separated warm-up, used stable measurement window, ran multiple repetitions.
- [ ] Collected broker/JVM/disk/network metrics concurrently.
- [ ] Separated operation errors, terminal failures, deadline misses, duplicates, and redeliveries.
- [ ] Kept unknown commit timeouts separate rather than counting them as success/failure.
- [ ] Used equivalent client, protocol, and persistence semantics for Classic/Artemis comparisons.
- [ ] Included version/config/run ID in report for reproducibility.

## 19. Self-Check Questions

1. Why does `send()` returning not necessarily mean the producer transaction has committed?
2. How does producer committed throughput differ from consumer completed throughput?
3. Does p99 = 30 ms mean every message took under 30 ms?
4. Why is p99 from 100 messages less reliable than p99 from 100,000 messages?
5. In which direction does coordinated omission bias a closed-loop latency histogram?
6. Why must you never subtract `System.nanoTime()` values from two different JVMs?
7. If 1 million messages remain in the queue at the end of a run, can the producer rate be called completed throughput?
8. Why do operation error rate and message terminal failure rate have different denominators?
9. Does a producer commit timeout guarantee the message did not enter the broker?
10. Why must you keep identical persistence, transaction, and ACK semantics when comparing Classic and Artemis?
11. What trade-off does a large batch typically create between throughput and p99?
12. Which metrics should you check when a run has a good p50 but a sudden spike in p99?
13. Is payload MiB/s the same as network wire throughput?
14. Why can you not average per-worker p99 histograms to get the overall p99?

**Hints:** (1) transaction commit is a separate boundary; (2) producer acceptance vs consumer ACK completion; (3) 99% are no greater, 1% can be slower; (4) too few tail samples; (5) typically underestimates the tail when the generator stops offering during slowdowns; (6) monotonic clock only compares durations within the same process; (7) no; (8) one message can have multiple operation retries; (9) no, outcome may be unknown; (10) to avoid comparing different workloads; (11) reduces commit overhead but increases batch wait/tail; (12) GC, disk fsync, queue backlog, network, paging, timeouts; (13) no; (14) percentiles are not linear, histograms must be merged.

## 20. References

- [Apache ActiveMQ Classic — Performance](https://activemq.apache.org/components/classic/documentation/performance): factors affecting throughput/latency, persistence, batching, and client tuning.
- [Apache ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): backpressure, memory/store limits, and producer behavior.
- [Apache ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): broker/destination/queue metrics for correlation.
- [Apache ActiveMQ Artemis — Performance Tuning](https://artemis.apache.org/components/artemis/documentation/latest/perf-tuning.html): journal, disk, batching, threads, and broker tuning.
- [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): journal and durability settings.
- [Apache ActiveMQ Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): address memory limits, page store, and backlog impact.
- [HdrHistogram](https://github.com/HdrHistogram/HdrHistogram): latency histograms, percentiles, and coordinated omission correction.
- [OpenJDK — `System.nanoTime()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()): measuring elapsed time with a monotonic clock.
- [JMS/Jakarta Messaging specification](https://jakarta.ee/specifications/messaging/): send, transaction, acknowledgment, and API semantics.

> **Remember:** A trustworthy benchmark must measure **the right workload and the right boundaries**. Throughput must distinguish offered messages, producer commits, and consumer ACKs; latency must report p95/p99 with valid timestamps/clocks; error rates must separate operation failures, message failures, deadline misses, and duplicates. Only when payload, persistence, transactions, concurrency, protocol, storage, and the measurement window are fixed are results sound enough to compare ActiveMQ Classic and Artemis and support capacity/SLA decisions.
