# Comparing Classic and Artemis Under Identical Guarantee Semantics and Measurement Conditions

## 1. Broker Benchmarks Must Compare the Same Processing Contract

A claim like "Classic handles 80,000 messages/s while Artemis handles 120,000 messages/s" means little if both sides use **different delivery semantics**. For example, one side sends persistent messages and waits for transaction commits to the journal while the other sends non-persistent messages or enables asynchronous sends; higher numbers may simply reflect weaker guarantees.

Comparing **ActiveMQ Classic** and **ActiveMQ Artemis** requires workloads with equivalent conditions:

- Identical **delivery mode**, queue durability, transaction boundaries, and ACK semantics.
- Identical producer/consumer counts, payloads, batch sizes, concurrency, and run duration.
- Identical requirements for **message ordering, redelivery, and persistence** in each scenario.
- Identical hardware, filesystem, storage, JVM, network, and broker state.
- Separate measurement of **producer commit throughput**, **consumer commit throughput**, **end-to-end latency**, resource usage, and stability.

No single benchmark number represents every system. A small queue with 100-byte messages and 10 producers vs. a queue with 64 KiB payloads, batch-500 transactions, and many consumers are completely different workloads. Conclusions must stay tied to **specific scenarios, configurations, versions, and measurement conditions**.

~~~mermaid
flowchart TD
    SPEC["Define semantics and SLA"] --> ENV["Fix environment, broker, and storage"]
    ENV --> LOAD["Identical workload: producers, consumers, payload, batch"]
    LOAD --> RUN["Warm-up + multiple independent runs"]
    RUN --> METRIC["Throughput, latency, backlog, CPU, disk, GC"]
    METRIC --> VALID["Verify message count, sequence, redelivery, persistence"]
    VALID --> COMPARE["Compare per scenario and percentile"]
    COMPARE --> REPORT["Report results with configs and limitations"]
~~~

In module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ**, both Classic and Artemis are studied across queues/topics, routing, JMS, transactions, acknowledgments, redelivery, security, and operations. This lesson focuses on **fair benchmarking conditions**: never extrapolate from one throughput figure to declare one broker universally faster.

## 2. Lock Down Guarantee Semantics Before Measuring

A sound baseline for persistent queue comparisons:

| Attribute | Baseline Value | What to Keep Equivalent |
| --- | --- | --- |
| Destination | Queue ANYCAST/queue | One message processed by one consumer in queue model |
| Queue durability | Durable queue | Queue survives broker restarts per configuration |
| Message delivery | **PERSISTENT** | Broker persists messages per persistence policy |
| Producer transaction | **JMS transacted session** | Commit using identical batch sizes |
| Producer completion | Wait for **`Session.commit()`** completion | Never count unconfirmed async sends as committed |
| Consumer transaction | **JMS transacted session** | Commit after receiving and validating full batch |
| ACK | Transaction commit | Never mix `AUTO_ACKNOWLEDGE` on one side and transacted on the other |
| Redelivery | Separate scenario | Identical rollback count/backoff/max attempts when testing retries |
| Message order | Single producer/consumer in baseline | Concurrency scaling is a separate scenario |
| Expiration | TTL=0 / no expiration during test | Do not let broker silently expire messages |
| Selector | Identical selector or none | Never filter on one side while reading the whole queue on the other |
| Security | Identical TLS/auth or identical isolated lab | Never compare TLS on one side against plaintext on the other |

**Persistent** is a per-message delivery property; **durable queue** is a destination property. Testing persistence across restarts requires **both**, plus a matching storage policy. A persistent message sent to a temporary or auto-deleted queue is not equivalent to a persistent message in a durable queue.

### 2.1. Transaction Boundaries Define Throughput Meaning

Suppose each batch holds **100 messages**:

~~~text
Producer:
    send M1 ... M100 in JMS transacted session
    commit()
    Batch counts as confirmed only after commit completes

Consumer:
    receive M1 ... M100
    validate/handle
    commit()
    Batch counts as ACKed only after commit
~~~

Measuring producers by **`send()`** calls without waiting for **`commit()`** may only measure client message buffering. Measuring consumers by **`receive()`** calls without committing the transacted session may only measure dispatch speed. Report separately:

- **Send-call throughput**: rate of send API calls; secondary metric only.
- **Producer commit throughput**: messages in committed producer transactions per second.
- **Consumer receive throughput**: messages received per second; does not equal ACK.
- **Consumer commit throughput**: messages ACKed via transaction commits per second.
- **End-to-end latency**: from producer send start to consumer receive/commit as explicitly defined.

In the baseline below, both producer and consumer use **persistent + transacted batch commits** so measurements reflect persistence and transaction costs under the same contract.

### 2.2. At-Least-Once and Exactly-Once Cannot Be Inferred from Broker Throughput

JMS transactions group sends or receives/ACKs within one session. They do not automatically make external DB/HTTP side effects atomic with the broker commit. If a client disconnects right at commit, the outcome can be **UNKNOWN**; messages may be redelivered or producers may retry.

Benchmarks must verify **full sequence counts with no missing messages**, yet evaluating real applications also requires **`eventId`/idempotency**. Never claim "exactly-once" just because one test run showed no duplicates.

## 3. Separate Scenarios Must Be Tested Individually

Never lump every measurement into one speed test. Include at least these workloads:

| Scenario | Workload | Purpose | Primary Output |
| --- | --- | --- | --- |
| **S1 — Persistent transactional throughput** | Persistent, durable queue, transacted producer/consumer, fixed batch | Guarantee baseline | Producer/consumer commit msg/s, latency |
| **S2 — Small batch latency** | Batch 1 or small, single producer/consumer | Commit/dispatch latency | p50/p95/p99 latency, commit time |
| **S3 — Large payload throughput** | Payloads 4 KiB, 16 KiB, 64 KiB | Byte throughput, disk/network | MiB/s, CPU, journal/network |
| **S4 — Concurrency scaling** | Scale producers/consumers 1 → 2/4/8 | Scaling behavior | Throughput, p99, fairness |
| **S5 — Slow consumer/backpressure** | Rate-limited consumer, faster producer | Backlog, paging, flow control | Oldest age, disk, in-flight |
| **S6 — Redelivery** | Deliberate rollbacks, matching max attempts/backoff | Retry and DLQ cost | Redelivery rate, retry latency |
| **S7 — Restart durability** | Persistent send + commit, broker restart, post-restart consume | Verify message survival | Missing/duplicate sequences, recovery time |
| **S8 — HA/failover** | Primary/backup or HA broker topology | Outage duration and outcomes | Reconnect time, RPO, duplicates/loss |
| **S9 — TLS/mTLS** | Matching security protocols and cert validation | Encryption/handshake cost | Throughput/latency and TLS CPU |

**Never compare Artemis S1 against Classic S6** and draw conclusions. One broker may excel at batched throughput while trailing on single-message commit p99; that is a meaningful trade-off, not a contradiction.

### Illustrative Baseline Workload

- **1 producer**, **1 consumer**, durable ANYCAST queue.
- **100,000 messages**, each **1 KiB** payload.
- **100-message commit batch** for both producer and consumer.
- Producer starts after consumer is registered.
- Consumer verifies **`runId`** and **sequence**, committing every 100 messages.
- No TTL, no priority, selector used solely to isolate `runId`.
- No TLS in local lab baseline; TLS measured separately in S9.
- Identical filesystem/storage class and broker sync policy suitable for durable commits.

This is only an illustrative workload. In real systems, use payload distributions and producer/consumer counts resembling production traffic; add extra scenarios for large messages, topic fan-out, or DB transactions.

## 4. Controlling Measurement Environment and Broker Config

### 4.1. Lock Down Hardware and Runtime

| Item | Must Record |
| --- | --- |
| CPU | Model, physical/logical cores, governor/power mode, container quotas |
| Memory | RAM, JVM Xms/Xmx, container memory limit, swap |
| OS/kernel | Version, filesystem, mount options, file descriptor limits |
| Storage | SSD/NVMe/HDD, volume type, IOPS/throughput, fsync latency |
| Network | Loopback/LAN/WAN, NIC speed, RTT, packet loss |
| JVM | Vendor/version, GC, heap, GC flags, container awareness |
| Broker | Exact Classic/Artemis version, config checksum, plugins |
| Client | JMS API namespace, client version, JVM options |
| Topology | Local/remote broker, Docker/native, node count, HA state |

Never run Classic on host NVMe and Artemis inside an IOPS-throttled container and compare throughput. Nor should both run simultaneously competing for the same disk/CPU; run **sequentially in identically reset environments**, or use identical hosts and swap roles to detect hardware bias.

### 4.2. Persistence Must Use Equivalent Semantics

Classic typically uses **KahaDB**; Artemis uses its own **journal**. File layouts and batching differ, yet benchmarks must enforce the same goal: persistent messages and transaction commits confirmed under durable storage policies.

Classic KahaDB example in `activemq.xml`:

~~~xml
<persistenceAdapter>
    <kahaDB
        directory="/var/lib/activemq/kahadb"
        journalDiskSyncStrategy="always"/>
</persistenceAdapter>
~~~

This enforces a strict sync strategy for KahaDB; verify options against your exact Classic version. Never switch to `periodic` or `never` for speed while comparing against Artemis syncing its journal on commit.

Artemis example in `broker.xml`, inside the existing core configuration:

~~~xml
<journal-type>NIO</journal-type>
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>
~~~

These are core journal properties; verify schema and effective settings for your Artemis release. **`journal-sync-transactional=true`** is essential for the transacted JMS baseline. Maintain durable policies; never disable syncs for prettier numbers.

These two configs **do not give KahaDB and the Artemis journal identical implementations or physical write counts**. They align the application-level goal: persistent messages and transaction commits confirmed per the chosen storage policy. Also test restart/crash scenarios and storage hardware; controller/volume write caches affect true durability too.

**Note:** NIO vs. AIO is an implementation/OS choice; you do not have to force both brokers onto identical internal file I/O mechanisms. Compare on **the same storage device and durability requirement**, and optionally add a vendor-tuned run for each broker separately.

### 4.3. Destinations Must Be Equivalent

Artemis durable ANYCAST queue:

~~~xml
<address name="benchmark.persistent">
    <anycast>
        <queue name="benchmark.persistent" durable="true"/>
    </anycast>
</address>
~~~

Classic requires an appropriately managed/durable queue; queues created via JMS may auto-create per broker policy. Before each run, verify the destination exists, holds no stale backlog, and is not subject to auto-deletion. Never compare a multicast topic on one side against a point-to-point queue on the other.

### 4.4. Client Buffering/Prefetch Units Differ

Classic controls prefetch in **message count** (e.g., `queuePrefetch=1`); Artemis **`consumerWindowSize`** uses **bytes**. You cannot set both to 100 and treat them as equal.

A single-consumer baseline can bound in-flight near one message via:

- Classic: **`queuePrefetch=1`**.
- Artemis: **`consumerWindowSize=0`**.

This baseline limits client buffering without guaranteeing identical internal dispatch overhead. After establishing the baseline, run separate tuned profiles documenting actual prefetch/window, delivering counts, and throughput. Never compare one side buffering thousands of messages against the other holding one in-flight message without accounting for it.

## 5. Create Two Separate Client Environments

ActiveMQ Classic 5.x and modern Artemis can use **two different JMS namespaces**:

- Classic 5.x typically uses **`javax.jms`**.
- Artemis Jakarta client uses **`jakarta.jms`**.

Never put both clients/APIs in the same Maven module expecting identical `ConnectionFactory` types. The clean approach is **two separate modules** sharing the same JMS 1.1/transacted logic while swapping namespace and provider adapter.

### 5.1. Maven Dependency for Classic

Example **classic-bench** module using Java 17 and ActiveMQ Classic client:

~~~xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.3</version>
</dependency>
~~~

Factory and baseline prefetch:

~~~java
import javax.jms.ConnectionFactory;
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

ConnectionFactory connectionFactory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

ActiveMQConnectionFactory classic =
        (ActiveMQConnectionFactory) connectionFactory;
ActiveMQPrefetchPolicy prefetch = classic.getPrefetchPolicy();
prefetch.setQueuePrefetch(1);
classic.setPrefetchPolicy(prefetch);
~~~

A queue prefetch of **one message** limits pre-dispatching. For peak-throughput runs, add higher-prefetch profiles and record exact values; never treat prefetch=1 as the optimal default.

### 5.2. Maven Dependency for Artemis Jakarta Client

Module **artemis-bench**:

~~~xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.42.0</version>
</dependency>
~~~

Factory and baseline consumer window:

~~~java
import jakarta.jms.ConnectionFactory;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ConnectionFactory connectionFactory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61626");

ActiveMQConnectionFactory artemis =
        (ActiveMQConnectionFactory) connectionFactory;
artemis.setConsumerWindowSize(0);
~~~

**`consumerWindowSize=0`** limits client-side buffering per Artemis semantics. This is a low-in-flight baseline, not an optimal throughput setting. In tuned profiles, test larger windows and re-measure backlog/latency/heap.

The versions above are **illustrative version pins for the lab**. In real benchmarks, record full broker and client versions; never upgrade one side without tracking the other in the same result set.

**Wire protocols also differ in native stacks:** Classic JMS clients typically use **OpenWire**, whereas Artemis Jakarta clients use the **Artemis Core protocol**. This compares **broker + native JMS client stack** under identical application semantics rather than isolating the broker engine alone. Document the protocol in the report. If comparing the exact same wire protocol, design a separate scenario using a protocol supported by both brokers and verify equivalent JMS/ACK/transaction mapping first.

### 5.3. Isolate Broker Data and Results

~~~text
bench/
  classic/
    broker-data/
    activemq.xml
    results/
  artemis/
    broker-data/
    broker.xml
    results/
  client/
    classic-bench/
    artemis-bench/
~~~

Each broker needs its **own data/journal directory**. Never point two brokers at the same journal folder. Reset queue backlogs and benchmark data between runs per procedure; never delete a journal while the broker is running. Stop brokers cleanly before wiping lab data and archive copies of configs for reproducibility.

## 6. Java JMS Harness: Concurrent Producer and Consumer

The harness uses common JMS APIs: **Connection, transacted Session, MessageProducer, and MessageConsumer**. The algorithm is identical; the Classic module uses **`javax.jms`** and the Artemis module uses **`jakarta.jms`**. Run each module separately—never place both namespaces on one classpath.

### 6.1. Two Import/Provider Blocks

Top of **`PersistentBatchBenchmark.java`** in the Classic module:

~~~java
import javax.jms.*;
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;
~~~

Top of the file in the Artemis module:

~~~java
import jakarta.jms.*;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
~~~

The rest of the class uses shared JMS APIs. To compile the Artemis module, swap the imports and provider-specific method as shown in Section 7.

### 6.2. Source `PersistentBatchBenchmark.java`

Create **`src/main/java/PersistentBatchBenchmark.java`** in each module. The code below shows the Classic version; the Artemis version keeps identical logic, changing only the namespace and provider adapter as noted.

~~~java
import javax.jms.*;
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

import java.util.Arrays;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

public final class PersistentBatchBenchmark {
    public static void main(String[] args) throws Exception {
        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        String user = env("BROKER_USER", "bench_user");
        String password = env("BROKER_PASSWORD", "bench_password");
        String queueName = env("QUEUE_NAME", "benchmark.persistent");
        int total = Integer.parseInt(env("TOTAL_MESSAGES", "100000"));
        int batch = Integer.parseInt(env("BATCH_SIZE", "100"));
        int payloadBytes = Integer.parseInt(env("PAYLOAD_BYTES", "1024"));

        if (total <= 0 || batch <= 0 || payloadBytes < 0) {
            throw new IllegalArgumentException("Invalid benchmark parameters");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        configureProvider(factory);

        String runId = UUID.randomUUID().toString();
        String selector = "runId = '" + runId + "'";
        String payload = "x".repeat(payloadBytes);

        CountDownLatch consumerReady = new CountDownLatch(1);
        CountDownLatch startGate = new CountDownLatch(1);
        AtomicReference<Throwable> consumerFailure =
                new AtomicReference<>();
        AtomicLong consumerElapsedNanos = new AtomicLong();
        long[] latencyNanos = new long[total];
        boolean[] seen = new boolean[total];

        Thread consumerThread = new Thread(() -> {
            Connection connection = null;
            Session session = null;
            MessageConsumer consumer = null;
            try {
                connection = factory.createConnection(user, password);
                session = connection.createSession(
                        true, Session.SESSION_TRANSACTED);
                Queue queue = session.createQueue(queueName);
                consumer = session.createConsumer(queue, selector);
                connection.start();

                consumerReady.countDown();
                startGate.await();

                long started = System.nanoTime();
                long deadline = started + TimeUnit.MINUTES.toNanos(10);
                int received = 0;

                while (received < total) {
                    if (Thread.currentThread().isInterrupted()) {
                        throw new InterruptedException("Consumer interrupted");
                    }
                    if (System.nanoTime() > deadline) {
                        throw new JMSException(
                                "Timed out waiting for benchmark messages");
                    }

                    Message message = consumer.receive(1000L);
                    if (message == null) {
                        continue;
                    }

                    if (!runId.equals(message.getStringProperty("runId"))) {
                        throw new JMSException("Unexpected runId");
                    }

                    long sequence = message.getLongProperty("sequence");
                    if (sequence < 0 || sequence >= total
                            || seen[(int) sequence]) {
                        throw new JMSException(
                                "Invalid or duplicate sequence: " + sequence);
                    }

                    long sentAt = message.getLongProperty("sentNanos");
                    latencyNanos[(int) sequence] =
                            System.nanoTime() - sentAt;
                    seen[(int) sequence] = true;
                    received++;

                    if (received % batch == 0) {
                        session.commit();
                    }
                }

                if (received % batch != 0) {
                    session.commit();
                }
                consumerElapsedNanos.set(System.nanoTime() - started);
            } catch (Throwable failure) {
                consumerFailure.set(failure);
                consumerReady.countDown();
            } finally {
                closeQuietly(consumer);
                closeQuietly(session);
                closeQuietly(connection);
            }
        }, "benchmark-consumer");

        consumerThread.start();

        if (!consumerReady.await(30, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Consumer did not become ready");
        }
        if (consumerFailure.get() != null) {
            throw new IllegalStateException(
                    "Consumer startup failed", consumerFailure.get());
        }

        Connection producerConnection = null;
        Session producerSession = null;
        MessageProducer producer = null;
        long producerElapsedNanos;

        try {
            producerConnection = factory.createConnection(user, password);
            producerSession = producerConnection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = producerSession.createQueue(queueName);
            producer = producerSession.createProducer(queue);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            producer.setTimeToLive(0L);

            startGate.countDown();
            long started = System.nanoTime();

            for (int i = 0; i < total; i++) {
                TextMessage message =
                        producerSession.createTextMessage(payload);
                message.setStringProperty("runId", runId);
                message.setLongProperty("sequence", i);
                // Same JVM: nanoTime is monotonic across these threads.
                message.setLongProperty("sentNanos", System.nanoTime());

                producer.send(message);

                if ((i + 1) % batch == 0) {
                    producerSession.commit();
                }
            }

            if (total % batch != 0) {
                producerSession.commit();
            }
            producerElapsedNanos = System.nanoTime() - started;
        } catch (Exception failure) {
            consumerThread.interrupt();
            throw failure;
        } catch (Error failure) {
            consumerThread.interrupt();
            throw failure;
        } finally {
            startGate.countDown();
            closeQuietly(producer);
            closeQuietly(producerSession);
            closeQuietly(producerConnection);
        }

        consumerThread.join(TimeUnit.MINUTES.toMillis(11));
        if (consumerThread.isAlive()) {
            consumerThread.interrupt();
            throw new IllegalStateException("Consumer thread did not finish");
        }
        if (consumerFailure.get() != null) {
            throw new IllegalStateException(
                    "Consumer benchmark failed", consumerFailure.get());
        }

        for (int i = 0; i < total; i++) {
            if (!seen[i]) {
                throw new IllegalStateException("Missing sequence " + i);
            }
        }

        long[] sortedLatency = latencyNanos.clone();
        Arrays.sort(sortedLatency);

        printResult("producer_commit", total, producerElapsedNanos,
                payloadBytes);
        printResult("consumer_commit", total, consumerElapsedNanos.get(),
                payloadBytes);

        System.out.printf(
                "runId=%s messages=%d batch=%d payloadBytes=%d "
                + "latency_receive_p50_ms=%.3f "
                + "latency_receive_p95_ms=%.3f "
                + "latency_receive_p99_ms=%.3f%n",
                runId, total, batch, payloadBytes,
                percentileMs(sortedLatency, 0.50),
                percentileMs(sortedLatency, 0.95),
                percentileMs(sortedLatency, 0.99));
    }

    private static void configureProvider(
            ActiveMQConnectionFactory factory) {
        // Classic baseline: queue prefetch of one message.
        ActiveMQPrefetchPolicy policy = factory.getPrefetchPolicy();
        policy.setQueuePrefetch(1);
        factory.setPrefetchPolicy(policy);
    }

    private static void printResult(
            String name, int messages, long elapsedNanos, int payloadBytes) {
        double seconds = elapsedNanos / 1_000_000_000.0;
        double messagesPerSecond = messages / seconds;
        double mebibytesPerSecond =
                (messages * (double) payloadBytes / (1024.0 * 1024.0))
                / seconds;

        System.out.printf(
                "%s elapsed_ms=%.3f messages_per_second=%.2f "
                + "payload_MiB_per_second=%.2f%n",
                name, elapsedNanos / 1_000_000.0,
                messagesPerSecond, mebibytesPerSecond);
    }

    private static double percentileMs(long[] sorted, double percentile) {
        int index = Math.max(0,
                (int) Math.ceil(percentile * sorted.length) - 1);
        return sorted[index] / 1_000_000.0;
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void closeQuietly(MessageConsumer value) {
        if (value != null) try { value.close(); } catch (Exception ignored) { }
    }

    private static void closeQuietly(MessageProducer value) {
        if (value != null) try { value.close(); } catch (Exception ignored) { }
    }

    private static void closeQuietly(Session value) {
        if (value != null) try { value.close(); } catch (Exception ignored) { }
    }

    private static void closeQuietly(Connection value) {
        if (value != null) try { value.close(); } catch (Exception ignored) { }
    }
}
~~~


## 7. Provider-Specific Adapter: Same Workload, Different Namespace and Client Setting

In the shared source from Section 6, the **Classic module** keeps these three imports:

~~~java
import javax.jms.*;
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;
~~~

and keeps **`configureProvider`** unchanged:

~~~java
private static void configureProvider(
        ActiveMQConnectionFactory factory) {
    ActiveMQPrefetchPolicy policy = factory.getPrefetchPolicy();
    policy.setQueuePrefetch(1);
    factory.setPrefetchPolicy(policy);
}
~~~

For the **Artemis module**, replace the imports with:

~~~java
import jakarta.jms.*;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
~~~

and replace only the provider adapter implementation:

~~~java
private static void configureProvider(
        ActiveMQConnectionFactory factory) {
    factory.setConsumerWindowSize(0);
}
~~~

The remainder uses identical JMS 1.1 APIs: creating Connections, transacted Sessions, queues, producers/consumers; sending persistent messages; committing by batch. **Never compile both import blocks together.** Each module holds only one namespace and one client provider.

### 7.1. Broker Config and Client URL Must Match

| Component | Classic Lab | Artemis Lab |
| --- | --- | --- |
| Core/JMS port | 61616 | 61626 |
| Queue | benchmark.persistent | benchmark.persistent |
| Queue semantics | Point-to-point | ANYCAST |
| Store | KahaDB | Artemis journal |
| Client namespace | javax.jms | jakarta.jms |
| Client buffering baseline | queuePrefetch=1 message | consumerWindowSize=0 bytes |
| Message delivery | PERSISTENT | PERSISTENT |
| Transaction | Session transacted | Session transacted |

Both brokers must have the queue provisioned with no idle-queue auto-deletion policy active between runs. Under Docker, client URLs must resolve to hostnames/ports reachable from the client container; host port mappings do not necessarily equal internal ports.

### 7.2. Harness Limitations

The harness runs **one producer and one consumer in the same JVM**, executing concurrently to measure the basic pipeline. It uses a `runId` selector to avoid reading leftover messages from earlier runs, verifies every sequence, and computes latency from the same JVM's monotonic clock.

Outputs:

- **`producer_commit`**: messages sent and transaction-committed by the producer per second.
- **`consumer_commit`**: messages received and ACK-committed by the consumer per second.
- **`latency_receive_p50/p95/p99`**: from the timestamp right before send until consumer receipt; includes batch commit wait and dispatch, **excluding consumer commit duration**.
- **`payload_MiB_per_second`**: counts only declared body bytes; excludes JMS headers/properties, protocol framing, journal overhead, and network overhead.

Because producer and consumer share one JVM, **`System.nanoTime()`** can be compared across the two threads. If splitting clients across separate JVMs/hosts, never compare `nanoTime` across machines; use synchronized clocks with UTC timestamps, or tracing/histograms with clock discipline.

The harness does not exercise multiple producers/consumers, DB side effects, retry policies, DLQs, TLS, or HA. Those belong in separate scenarios; never use this small harness to claim a complete system benchmark.


## 8. Running Controlled Benchmarks

Before running the harness, both brokers must have a durable **`benchmark.persistent`** queue and a user with send/consume permissions. Run each broker **one at a time**, using identical workload and JVM settings.

### 8.1. Classic

In PowerShell inside the Classic Maven module:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "bench_user"
$env:BROKER_PASSWORD = "<lab-password>"
$env:QUEUE_NAME = "benchmark.persistent"
$env:TOTAL_MESSAGES = "100000"
$env:BATCH_SIZE = "100"
$env:PAYLOAD_BYTES = "1024"

mvn -q compile exec:java "-Dexec.mainClass=PersistentBatchBenchmark"
~~~

### 8.2. Artemis

In the Artemis Maven module, keep workload parameters identical and change the URL:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61626"
$env:BROKER_USER = "bench_user"
$env:BROKER_PASSWORD = "<lab-password>"
$env:QUEUE_NAME = "benchmark.persistent"
$env:TOTAL_MESSAGES = "100000"
$env:BATCH_SIZE = "100"
$env:PAYLOAD_BYTES = "1024"

mvn -q compile exec:java "-Dexec.mainClass=PersistentBatchBenchmark"
~~~

The POM needs this plugin when using **`exec:java`**:

~~~xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>exec-maven-plugin</artifactId>
    <version>3.3.0</version>
</plugin>
~~~

Alternatively, launch the class via IDE or `java` with the built module classpath. Never place real passwords in command history, CI logs, or result files. Under Docker, replace host ports with service DNS and internal ports if the client runs inside a container.

### 8.3. Warm-Up and Measurement Runs

A repeatable procedure:

1. Start the broker, wait for journal/recovery stabilization, and verify the queue is empty.
2. Run **2–3 warm-up runs** excluded from main numbers so JIT, class loading, and caches stabilize.
3. Run **at least 5 independent measurement runs**, or 7–10 if time permits.
4. Interleave broker order, e.g., **Classic → Artemis → Artemis → Classic**, to mitigate thermal, cache, or background-load bias.
5. Record every individual run, not just final averages.
6. Stop the broker cleanly, reset lab data per the same procedure, and verify configs before the next run.

Never run both brokers concurrently on one NVMe drive and declare one faster. If two hosts are unavoidable, swap broker/host assignments across measurement rounds to detect hardware differences.

### 8.4. Change One Variable per Run

| Run | Varied Parameter | Example |
| --- | --- | --- |
| Baseline | None | 1 producer, 1 consumer, 1 KiB, batch 100 |
| Batch | Batch size only | 1, 10, 100, 500 |
| Payload | Body size only | 128 B, 1 KiB, 16 KiB, 64 KiB |
| Producer concurrency | Producer count only | 1, 2, 4, 8 |
| Consumer concurrency | Consumer count only | 1, 2, 4, 8 |
| Prefetch/window | Client buffer only | Classic 1/100/1000; Artemis 0/64 KiB/1 MiB |
| TLS | Enable same TLS policy | Same TLS version/certs/auth on both brokers |
| Persistence profile | Intentional sync policy change | Durable baseline vs. separate tuned profile |

**Never change batch, prefetch, JVM heap, and storage policy simultaneously** and lose track of causality. After finding each broker's optimal point, report two separate results: **same-semantics baseline** and **provider-tuned result**.

## 9. Collecting Metrics Beyond Harness Output

Java output shows client harness throughput/latency. To explain root causes, collect broker and OS metrics over the same window.

### 9.1. Client and Broker

| Metric | Where to Measure | Question Answered |
| --- | --- | --- |
| Producer commit msg/s | Harness | Messages confirmed by broker per second in batches |
| Consumer commit msg/s | Harness | Messages ACKed via commit per second |
| Receive latency p50/p95/p99 | Harness | How quickly most messages are delivered |
| Commit latency p95/p99 | Histogram around `Session.commit` | Do transaction batches have high tail latency? |
| Queue pending/message count | Artemis management or Classic JMX | Is backlog growing during the run? |
| Delivering/in-flight | Broker management/JMX | How many messages are dispatched but unACKed? |
| Enqueue/dequeue/ack counts | Broker management | Do client counters match broker counters? |
| Redelivery/DLQ | Broker management | Are unintended retries or poison messages occurring? |
| Journal/store write latency | OS/broker metrics | Is persistence the bottleneck? |
| Connection/consumer count | Broker management | Did clients create the expected consumers? |

JMX object names, management attributes, and metric exporters differ between Classic and Artemis. Record **actual names and units** for each broker; never copy an Artemis metric name to Classic or vice versa assuming identical semantics.

To measure commit latency in the harness, bracket each commit with a monotonic clock and store separate samples for producer and consumer:

~~~java
long commitStarted = System.nanoTime();
session.commit();
long commitLatencyNanos = System.nanoTime() - commitStarted;
// Record commitLatencyNanos in a harness histogram or sample array.
~~~

Here, **`commitLatencySamples`** is a histogram or sample array added to the harness; do not add commit duration into receive latency before clearly defining the metric. Compute p50/p95/p99 separately for producer commits and consumer ACK commits.

### 9.2. Host Metrics

Sample every 1–5 seconds throughout warm-up and measurement:

- Broker/client process CPU and host-wide CPU.
- RSS, used/committed heap, GC pause counts/times, allocation rate.
- Disk read/write bytes/s, IOPS, queue depth, fsync latency, utilization.
- Network bytes/s, packet retransmits, RTT, socket counts.
- Thread counts, context switches, file descriptors, connection counts.
- Container CPU throttling, memory pressure, and I/O limits under Docker/Kubernetes.

If a broker pegs one CPU core at 100% while disk sits idle, the bottleneck may be serialization, locks, or routing. If CPU is low while fsync latency is high, adding consumers usually will not solve a journal bottleneck.

### 9.3. Reconciling Message Counts to Catch Invalid Benchmarks

For S1, the following invariants must hold:

~~~text
producer_committed = TOTAL_MESSAGES
consumer_committed = TOTAL_MESSAGES
unique_sequence_count = TOTAL_MESSAGES
missing_sequence_count = 0
duplicate_sequence_count = 0
unexpected_run_id_count = 0
unexpected_expired_count = 0
unexpected_DLQ_count = 0
~~~

The harness checks sequences and duplicates inside the consumer; operators must still verify **broker queue counts**, DLQs, and expirations post-run. If broker counters differ due to differing enqueue/dequeue timing semantics, explain the counter semantics rather than manually adjusting figures to match.

## 10. Calculating and Interpreting Results

### 10.1. Throughput

For N confirmed messages over T seconds:

\[
\text{throughput}=\frac{N}{T}\quad \text{messages/s}
\]

Payload throughput:

\[
\text{MiB/s}=
\frac{N\times \text{payloadBytes}}{T\times 1024^2}
\]

**Payload MiB/s** in the harness excludes headers, properties, protocol frames, journal records, replication traffic, and TLS overhead. Do not call it network throughput.

Producer and consumer measure separate durations. Consumer throughput includes receive and commit. End-to-end receive latency measures from **`sentNanos`** to consumer receipt, **excluding consumer commit**; if end-to-end ACK latency is needed, record consumer batch commit timestamps and correlate messages to their batch commit.

### 10.2. Percentiles Matter More Than Averages Alone

- **p50** reflects the typical message.
- **p95** shows the significant slow tail.
- **p99/p99.9** reveal tail spikes, especially during fsync, GC, or paging.
- **max** is easily skewed by a single outlier; always pair with sample count and percentiles.

Never average p99 across multiple runs and treat that as an aggregate p99. Instead, save **raw latency samples or identical-bucket histograms**, merge them statistically properly, and report median throughput alongside the min–max range across runs.

### 10.3. Example of Reading Results

Suppose a measurement suite yields illustrative numbers:

| Broker | Producer Commit | Consumer Commit | Receive p50 | Receive p99 | Broker CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Classic | 42,000 msg/s | 39,000 msg/s | 2.1 ms | 18 ms | 72% |
| Artemis | 48,000 msg/s | 46,000 msg/s | 1.8 ms | 24 ms | 78% |

You cannot declare Artemis "better across the board": producer/consumer throughput is higher, yet **receive p99 latency is higher**. Check disk fsyncs, batch timing, GC, queue backlog, and sample counts. These numbers are illustrative for reading practice, **not real benchmark results or product performance claims**.

### 10.4. Relative Comparison Ratios

\[
\text{speedup}=
\frac{\text{throughput}_{Artemis}}
     {\text{throughput}_{Classic}}
\]

\[
\text{latency ratio}=
\frac{p99_{Artemis}}{p99_{Classic}}
\]

A speedup > 1 shows Artemis throughput is higher in **the tested scenario**. A latency ratio > 1 shows Artemis p99 is higher. Always report raw baseline numbers and test conditions alongside ratios—never publish percentages alone.

## 11. Post-Baseline Tuning Without Breaking Semantics

Once a fair baseline is established, tune each broker per its own best practices. Tuned results form **a separate comparison**, never labeled as the same baseline config.

| Category | Classic | Artemis | What to Verify |
| --- | --- | --- | --- |
| Prefetch/buffer | Message-based queue prefetch | Byte-based consumer window | In-flight, fairness, memory |
| Persistence | KahaDB journal/sync | Artemis journal/NIO/AIO/sync | Commit latency and durability |
| Producer batching | JMS transaction batch | JMS transaction batch | Same batch size and commit completion |
| Consumer concurrency | Consumer/session count | Consumer/session count | Threads/CPU/ordering |
| Paging/backpressure | Store/system usage and producer flow control | Address-full policy/paging/block | Backlog, disk, and producer latency |
| Large messages | Classic message/store config | Artemis large-message settings | Payload throughput and disk |
| Network/TLS | SSL transport, socket settings | Netty TLS/connector settings | RTT, CPU, and handshakes |
| JVM | Heap/GC/threading | Heap/GC/threading | Same JVM baseline, then tune independently |

**Never disable durability, transactions, or TLS to boost throughput within the same baseline.** To test non-persistent/async sends, name a distinct scenario like **S1-fast-nondurable** and state the weaker guarantees explicitly.

### 11.1. Batching Is a Trade-Off

Batch 1 minimizes how long a message waits for a batch to fill, yet triggers more commits, potentially increasing fsyncs/round trips. Batch 500 cuts per-message commits, yet grows uncommitted state and tail latency. Choose batch size from latency SLAs and transaction size caps, not just msg/s.

### 11.2. Prefetch/Window Is a Trade-Off

Larger buffers can raise throughput by cutting round trips, yet increase in-flight messages and memory and can hurt fairness across competing consumers. Smaller buffers tighten backpressure at the expense of more broker/client round trips. Compare first at **equivalent observed in-flight bounds**, then tune per provider.

### 11.3. Persistence and fsync

If numbers look unusually fast, inspect journal/store sync policies. **Persistent + transacted** comparisons are valid only when both brokers enforce documented durability syncs. Never use **never sync** on one side while the other syncs every commit.


## 12. Persistence, Redelivery, and Restarts Must Be Measured in Separate Scenarios

High throughput does not prove data survives crashes or messages redeliver per policy. These checks often lower throughput while validating the **guarantee semantics** claimed by the baseline.

### 12.1. Restart Durability

A basic verification scenario:

1. Create a durable queue and send **N persistent messages** in a transacted session.
2. Wait for **producer `Session.commit()`** completion; record `runId` and all sent sequences.
3. Verify the queue holds backlog, then stop the broker using a defined shutdown method.
4. Restart the same broker with **the same data directory/journal** and destination policies.
5. Consume and commit all messages.
6. Reconcile **unique sequences**, missing, duplicates, expired, and DLQ.

**Graceful restart** verifies clean shutdown; it does not simulate power loss. **`kill -9`/process crash** tests process failure, yet the OS may still flush page cache. Testing genuine power-loss durability requires appropriate fault-injection environments (VM/hardware/storage tests), not extrapolating from a clean restart.

Always state the failure model in reports: graceful stop, process kill, VM reset, or power-loss simulation. An RPO figure without an accompanying failure model is incomplete.

### 12.2. Redelivery and DLQ

Use a separate scenario from throughput baselines:

- Consumer receives messages in a transacted session and deliberately **rolls back**.
- Count deliveries, inspect **`JMSRedelivered`** and **`JMSXDeliveryCount`** if exposed by the provider.
- Align target **maximum deliveries**, delay/backoff, and DLQ semantics across both brokers.
- Verify messages eventually complete or move to the proper DLQ.
- Measure **redelivery latency**, delivery counts, and drain time—not just msg/s.

**Classic and Artemis configure retries at different layers** (client redelivery policies, broker policies, dead-letter strategies). Never just put "5" in both configs and assume identical semantics; run tests verifying actual delivery counts before comparing retry throughput.

### 12.3. HA/Failover Is a Separate Comparison

Classic and Artemis offer different HA architectures. Classic shared-store master/slave, network of brokers, and Artemis primary/backup replication **do not share the same failure model**. Never equate Classic network-of-brokers with Artemis HA replication.

When comparing HA, align requirements first:

| Condition | Must Specify |
| --- | --- |
| Failure domain | Process, host, rack, availability zone, or site |
| RPO | Which messages count as committed and what loss bound applies |
| RTO | Time for clients to reconnect and resume processing |
| Split-brain | Locking/quorum/fencing mechanism |
| Client failover | URI/topology, retry intervals, timeouts, duplicate handling |
| Transaction outcome | Commits may be UNKNOWN; `eventId` reconciliation strategy |
| Storage | Shared store vs. replicated journal; latency/bandwidth |
| Tests | Primary kill, network partition, storage loss, backup activation, failback |

Compare HA by **observable SLOs**: whether committed persistent messages survive failures, how fast consumers resume, whether duplicates/loss occur, and whether stale writers are fenced. Never infer equivalent guarantees from feature names alone.

## 13. Common Mistakes That Invalidate Benchmarks

| Mistake | Why Results Skew | Fix |
| --- | --- | --- |
| One side persistent, one side non-persistent | Compares different durability guarantees | Match delivery mode and persistence policy |
| One side commits every message, other every 100 | Different fsync/transaction costs | Match transaction batch size |
| Measuring uncommitted `send()` | Measures client buffering, not transaction confirmation | Measure through commit completion |
| `AUTO_ACK` consumer on one side, transacted on other | Different ACK semantics | Use transacted `Session` and commit on both |
| Durable queue on one side, temporary/auto-delete on other | Different restart/durability behavior | Durable destinations with matching retention |
| TLS on one side, plaintext on other | Different CPU and network cost | Separate TLS scenario or match security policy |
| One side on NVMe, other on HDD | Storage latency dominates results | Identical storage class and host conditions |
| Skipping JVM warm-up | JIT/class loading skews initial runs | Separate warm-up, exclude from results |
| Single run only | Noise and background load dominate | Multiple runs, interleaved order |
| Reporting averages only | Hides tail latency | Report p50/p95/p99 and raw/histograms |
| Not validating sequences | Can appear fast by dropping/duplicating messages | Verify `runId`, sequences, counts |
| Benchmarking with stale backlog in queue | Consumers may read leftover messages | Dedicated queue, `runId` selector, clean reset |
| Raising concurrency without raising real workers | Config does not reflect actual load | Count real connections/sessions/consumers |
| Tuning prefetch on one side only | Unequal in-flight and buffering | Controlled baseline first, tuned profile separately |
| Disabling journal sync | Boosts throughput by sacrificing durability | Preserve sync policy for durable baselines |
| Running both brokers simultaneously on same host | CPU/disk contention | Run sequentially or swap hosts |
| Calling payload MiB/s network throughput | Ignores headers, protocol, and journal | Measure network interfaces separately |
| Comparing Classic network of brokers to Artemis HA | Different topology/failure models | Lock RPO/RTO and test semantics first |

### Warning on Selectors and the Harness

The harness uses a **`runId`** selector to avoid reading leftover messages. Selectors incur evaluation overhead and can behave differently from direct queue consumption. To measure raw queue throughput, use a **fresh queue per run** and omit selectors on both brokers, cleaning up queues per procedure. Never drop the selector on one broker while keeping it on the other.

The harness currently runs **one producer and one consumer**. To test multiple workers, give each worker its **own Connection/Session/Consumer**; never share one JMS Session across threads. Use a **shared `runId`**, global sequences, and total expected count—never launch independent harness runs with separate `runId`s and sum them up if your goal is measuring one combined queue workload.

## 14. Benchmark Report Template and Conclusion Criteria

### 14.1. Metadata to Save for Every Run

~~~text
Scenario:
Broker:
Broker version:
Client artifact/version:
JMS namespace:
JDK/vendor:
OS/kernel:
CPU/RAM/container limits:
Storage/filesystem:
Network/RTT:
Queue/routing type:
Queue durable:
Delivery mode:
Producer transaction:
Consumer transaction/ACK:
Batch size:
Producer count:
Consumer count:
Payload bytes:
Prefetch/window:
TLS/auth:
Journal/store sync policy:
Warm-up count:
Measured run:
Messages committed:
Missing/duplicate:
Producer commit msg/s:
Consumer commit msg/s:
Receive p50/p95/p99:
Commit p50/p95/p99:
CPU/heap/GC:
Disk/fsync:
Network:
Queue backlog/oldest age:
Redelivery/DLQ:
Failure model:
Notes/config checksum:
~~~

### 14.2. How to State Conclusions Properly

A sound conclusion looks like:

> Under S1 (1 producer, 1 consumer, persistent queue, transacted batch 100, 1 KiB payload, identical host/storage/JDK), Artemis achieved higher producer commit throughput across measured runs, while Classic showed lower receive p99 latency. Both completed all sequences with zero missing/duplicates under the documented sync persistence policies. Results apply only to this workload and configuration; S4 concurrency and S7 restart durability require separate conclusions.

Avoid statements like **"Artemis is 30% faster than Classic"** without citing scenario, transactions, payload, storage, versions, and percentiles. One broker may suit high-throughput batch workloads while the other better fits latency requirements or an existing ecosystem.

### 14.3. Acceptance Criteria

| Question | PASS Condition |
| --- | --- |
| Send semantics identical? | Persistent, durable queue, transacted send, identical batch |
| ACK semantics identical? | Transacted consumer commit, never mixed with `AUTO_ACK` |
| Destinations identical? | Equivalent queue semantics, no mixing with topics/temporary queues |
| Measurement environment controlled? | Identical CPU, RAM, disk, JVM, network, and broker state |
| Workload reproducible? | Payload, N, concurrency, batch, warm-up, and run order recorded |
| Throughput measured right? | Producer/consumer counted after commit completion |
| Latency measured right? | Receive vs. ACK latency clearly defined, percentiles backed by sufficient samples |
| Data integrity verified? | Complete sequence counts; duplicates/missing/expired/DLQ checked |
| Storage policies equivalent? | Sync not disabled and persistence not weakened on one side |
| Tuning transparent? | Baseline and tuned results reported separately |
| Statistical rigor present? | Multiple runs, raw results, medians/percentiles, and conditions |
| HA/restart uses proper failure model? | RPO/RTO, failover, fencing, and crash modes described |

**Conclusion:** Comparing ActiveMQ Classic and Artemis is meaningful only when both brokers fulfill **the same guarantee contract** under **identical measurement conditions**. Persistent delivery, durable queues, transaction commits, and ACK semantics must stay equivalent; throughput must be counted after commit, latency reported in percentiles, and restarts/redelivery/HA isolated into dedicated scenarios. A fair baseline reveals which broker fits the measured workload; separate tuning afterward shows what each broker can achieve while still honoring system durability and SLA requirements.
