# Impact of Message Size, Persistence, TLS, and Transactions

> **Chapter:** Performance  
> **Scope:** Measuring and explaining Java/JMS performance when using **Apache ActiveMQ Classic 6.x** or **Apache Artemis 2.57.x** with asynchronous queues. This lesson focuses strictly on four variables: **message size**, **persistent/non-persistent**, **TLS vs plain TCP**, and **transactions/batch commits**. Examples use JDK 17 and `jakarta.jms`; results must be measured on real brokers, storage, and networks—do not treat illustrative figures as executed benchmarks.

## 1. A Quick Measurement Can Answer the Wrong Question

A producer might report `send()` reaching 50,000 messages/second while the broker has only buffered data in memory, messages have not been flushed to storage, and tens of thousands of messages are piling up for the consumer. Another test achieves 2,000 messages/second but waits for durable write confirmation on every send. Comparing those two numbers and concluding one broker is 25x faster is **comparing under mismatched measurement conditions**.

Before benchmarking, clearly answer:

1. **Unit of work:** how many payload bytes and header bytes does a message contain, and is it encoded as a JMS `BytesMessage`/`TextMessage`/`ObjectMessage`?
2. **Completion point:** is a send counted as successful when `send()` returns, when the broker acknowledges, when transaction `commit()` returns, or when the consumer finishes business processing?
3. **Data guarantee:** `DeliveryMode.PERSISTENT` or `NON_PERSISTENT`, does the broker use journal/KahaDB/JDBC, with sync enabled and durable volumes?
4. **Experimental equivalence:** does TLS change encryption/handshakes, do transactions change round-trip and fsync counts, and does storage switch to paging/large-message paths?

```text
JMS producer             Network                Broker/store              Consumer
   │                       │                        │                        │
   ├─ encode payload       │                        │                        │
   ├─ send() ─────────────▶│ TLS/TCP bytes ────────▶│ append/store           │
   │                       │                        ├─ sync / commit?       │
   │◀─ confirmation? ──────┴────────────────────────┤                        │
   │                                                ├─ dispatch ───────────▶│
   │                                                │        process + ACK  │
   │                                                │◀──────────────────────┤
```

**Distinguish four metrics:**

| Metric | Useful Definition | What It Does Not Measure |
|---|---|---|
| `publishRate` (msg/s) | Completed send calls in measurement window / second | Does not prove processing or durable write if send is asynchronous |
| `payloadRate` (MiB/s) | Total **payload** bytes / time; `1 MiB = 1,048,576 B` | Not total wire/disk bytes due to headers, framing, and TLS |
| `send p99` (ms) | 99th percentile of `send()` duration under the same confirmation mode | With transactions, excludes `commit()` latency |
| `commit p99` (ms) | 99th percentile of commit duration per batch | Not per-message latency from production to consumption |
| `end-to-end p99` (ms) | From event creation to successful **business side effect** | Cannot be inferred from producer throughput alone |

Key takeaway: **higher throughput may trade off latency, durability, memory, or a larger retry workload**. Reports must list both costs and data-guarantee conditions together.

## 2. Message Size: The Curve Is Not Necessarily Linear

With the same broker/network/producer, a `256 B` payload and a `256 KiB` payload do not differ only in bytes transferred. Every message has nearly fixed overhead: object allocation, JMS headers/properties, serialization/encoding, buffering, locks, dispatch, and tracking/ACK. With larger payloads, byte copying, TLS encryption, network, and disk throughput gradually dominate.

| Payload Range to Test | Likely Bottleneck | Metrics to Watch |
|---|---|---|
| 256 B – 1 KiB | Per-message overhead, API calls, ACK/commit, scheduling | msg/s, CPU/message, `send` p99 |
| 4 – 64 KiB | Copy/encode, buffers, network, write batching | MiB/s, GC allocation, socket throughput |
| 128 KiB – 1 MiB | Large-message path, disk/temp volume, paging, segmentation | p99, memory/RSS, disk throughput, page/large-message files |
| Multiple MiB | Fragmentation, streaming, TLS records, buffer pressure | Time-to-first-byte, copy count, heap, network throughput |

These ranges are **suggested test cases**, not guaranteed thresholds for every broker.

### 2.1. Artemis Core Has a Separate Large-Message Path

The Artemis Core client uses the `minLargeMessageSize` parameter; the default in the 2.57.0 documentation is **100 KiB (102,400 B)**. Messages exceeding this threshold are handled via the **large message** mechanism, which may fragment and store the body in `large-messages-directory` rather than as an ordinary small record.

```text
Payload 64 KiB  -> typically takes the regular message path
Payload 256 KiB -> may take the large message/fragment path
```

Thus benchmarks at `64 KiB` and `256 KiB` may cross a **mechanism boundary**, so throughput cannot be extrapolated proportionally by size. The threshold applies to the **encoded size**, not just the byte length of a String before converting to JMS. With `TextMessage`, encoding also affects size; use `BytesMessage` for exact control of body bytes.

Example **Artemis Core client** keeping the threshold fixed across runs:

```text
tcp://broker.lab.example:61616?minLargeMessageSize=102400&compressLargeMessage=false
```

`compressLargeMessage=false` prevents a highly compressible payload from accidentally turning into a different network/disk test. If evaluating compression itself, create **a separate matrix** with compressible and incompressible payloads, plus CPU usage and compression level.

**Do not apply Artemis `minLargeMessageSize` to ActiveMQ Classic**: Classic has different KahaDB/cursor/pending-message mechanisms and transport limits. Similar parameter names across products do not imply identical code paths.

### 2.2. Payload Structure and Compressibility Are Independent Variables

For two `64 KiB` messages:

- A payload of all `'A'` characters compresses extremely well.
- A pseudo-random byte payload compresses poorly.
- An `ObjectMessage` incurs Java serialization overhead and classpath coupling; it is not equivalent to a JSON `TextMessage` with the same fields.

When measuring **size**, hold message type (`BytesMessage`), metadata, data pattern, and compression state constant. When comparing JSON against binary/Protobuf, run a dedicated test keeping the **same business content**—do not compare a 5 KB JSON against a 200 B binary message and attribute the difference solely to the codec.

## 3. Persistence: Reducing Disk I/O Does Not Mean Free Performance

In JMS, `DeliveryMode.PERSISTENT` instructs the provider to handle the message durably under the JMS contract, though crash safety also depends on store configuration, sync settings, HA topology, confirmation timing, and storage hardware. `NON_PERSISTENT` allows the broker to skip durable persistence and can make sends faster, but messages risk being lost on broker restart/failure.

| Aspect | `PERSISTENT` | `NON_PERSISTENT` |
|---|---|---|
| Goal | Messages must survive failures per provider/store contract | Data loss acceptable on failure |
| Typical cost | Journal/KahaDB write, flush/commit, disk quota, compaction | Less durable-write cost; still uses network/memory/dispatch |
| Non-transacted `send()` | Usually waits for broker confirmation if client uses sync send mode | Can often be sent asynchronously, making `send()` measurements look faster |
| Broker crash/restart | Recoverable if written and confirmed per sync policy | Not meant to guarantee recovery |
| Suitable for | Orders, payments, uncompensated events | Droppable telemetry, reconstructible cache events |

**To compare persistence fairly**, use **the same producer confirmation wait policy**. If persistent sends synchronously while non-persistent sends fire-and-forget, the test simultaneously changes **two variables**: durability **and** network wait behavior. Document or configure both modes to wait for broker receipt.

### 3.1. ActiveMQ Classic: KahaDB and Send Synchronization

Per Classic documentation, non-transacted persistent sends wait for broker confirmation by default; non-persistent sends often go async. Classic exposes properties on `ActiveMQConnectionFactory`:

```java
factory.setUseAsyncSend(false);
factory.setAlwaysSyncSend(true);
```

`setAlwaysSyncSend(true)` forces both delivery modes to use synchronous sends, suitable when isolating persistence impact. **It does not make non-persistent messages persistent.** For production scenarios that keep default behavior, run an additional realistic benchmark with `alwaysSyncSend=false` and clearly report the different confirmation policies.

If the benchmark hits KahaDB compaction, journal cleanup, or filesystem cache effects, latency may spike; monitor disk utilization, `StorePercentUsage`, and broker logs. Do not disable broker-wide persistence and claim "PERSISTENT is N times faster": setting `persistent=false` on the broker alters the durability model.

### 3.2. Artemis: Journal Sync and Send Guarantees

For the Artemis file journal, reference configuration inside the **existing `broker.xml`**:

```xml
<!-- Place these elements directly inside <core>; do not create a second <core>. -->
<persistence-enabled>true</persistence-enabled>
<journal-sync-transactional>true</journal-sync-transactional>
<journal-sync-non-transactional>true</journal-sync-non-transactional>
<journal-datasync>true</journal-datasync>
```

The Artemis Core client has two flags:

```text
blockOnDurableSend=true
blockOnNonDurableSend=true
```

On a **non-transacted JMSContext**, they require `send` to wait for broker confirmation for durable/non-durable messages; Artemis 2.57.0 defaults to `true` for durable and `false` for non-durable. To measure persistence under the same wait policy, set **both to true** on the client URI:

```text
tcp://broker.lab.example:61616?blockOnDurableSend=true&blockOnNonDurableSend=true
```

`journal-sync-transactional` controls flushing records at commit boundaries; `journal-sync-non-transactional` controls non-transacted send/ACK. **Do not disable these two flags merely to get a prettier throughput column** without documenting the durability change. Even with sync enabled, reliable volumes, proper HA topology, and recovery testing are still required.

### 3.3. When Is `send()` Returning Proof?

| Case | What `send()`/`commit()` Confirmed | What Is Not Proven |
|---|---|---|
| Classic PERSISTENT, non-tx, synchronous | Broker confirmed receipt/storage per store config | Consumer processed it |
| Artemis PERSISTENT, non-tx, `blockOnDurableSend=true`, sync enabled | Broker responded per durable send policy | Storage device can never fail |
| NON_PERSISTENT, synchronous `send` | Broker received/processed in non-durable mode | Message survives broker restart |
| Transacted send, before `commit` | Message is inside an uncommitted transaction | Message is visible or durable to consumer |
| Transacted send, `commit` returns OK and sync true | Local JMS transaction confirmed by broker per store | Independent database side effect committed |
| Timeout during `send`/`commit` | Outcome is **unknown**; broker may have processed it but response was lost | Definitely not sent; do not retry with a new event ID |

## 4. TLS: Adds CPU/Encryption, Not Necessarily a Handshake per Message

TLS protects data in transit, consuming CPU for certificate verification, handshakes, encryption/decryption, record framing, and potentially extra allocations/native calls. **A handshake occurs only when establishing or re-establishing a TLS connection**, not on every message sent over **a reused connection**.

If a benchmark opens a new connection for every message, TLS results will mainly reflect the **connection churn anti-pattern**, not normal payload encryption overhead.

```text
Plain TCP             : connect -------- many SENDs on same connection -------- close
TLS over TCP          : connect + TLS handshake --- many encrypted SENDs -------- close
                                       ^                         ^
                              cost per connection        cost per byte/record
```

| Load Pattern | Where TLS Tends to Have Stronger Impact |
|---|---|
| Many new connections/second | Handshake, certificate verification, CPU, and connection latency |
| Many tiny messages on reused connections | Framing, record, and per-message CPU overhead, often small relative to sync/ACK |
| Large messages, high rate | Encryption/decryption CPU, memory copies, and bandwidth limits |
| High-RTT network | Round trips for synchronous sends/commits may exceed encryption cost differences |
| Broker CPU near 100% | TLS can noticeably drop throughput even when disk is idle |

**Do not disable TLS in production to improve benchmarks.** Run TCP/TLS comparison pairs in an **isolated and approved environment**; evaluate production choices **with TLS enabled** and keep TLS version/cipher, cert chain, and provider (JDK/OpenSSL) consistent across measurements.

### 4.1. ActiveMQ Classic: SSL Transport in the Proper Namespace

Example **fragment** placed inside the existing `<broker>` in Classic `conf/activemq.xml`. In production, do not hardcode literal passwords; use tested secrets/environment substitution mechanisms supported by your deployed version:

```xml
<!-- Inside existing <broker>, do not duplicate <broker>. -->
<sslContext>
    <sslContext keyStore="file:/secure/broker.p12"
                keyStoreType="PKCS12"
                keyStorePassword="REPLACE_IN_LAB_ONLY"/>
</sslContext>

<transportConnectors>
    <transportConnector name="ssl-benchmark"
        uri="ssl://0.0.0.0:61617?transport.needClientAuth=false"/>
</transportConnectors>
```

This configures **one-way TLS** (server presents certificate). `needClientAuth=false` **does not disable JMS account authentication**; destination access remains governed by broker security policies. For **mTLS**, add a broker truststore, provide a client certificate, and enable `needClientAuth=true`.

Clients use `org.apache.activemq.ActiveMQSslConnectionFactory` and `ssl://broker.lab.example:61617`; the truststore must contain the trusted CA/certificate and the hostname must **match Subject Alternative Name (SAN)**. Classic supports client-side hostname verification; **do not** set `verifyHostName=false` just to make a connection test pass.

### 4.2. Artemis Core: Netty TLS Acceptor

Artemis `broker.xml` can add a dedicated acceptor inside the existing `<acceptors>`:

```xml
<acceptor name="core-tls-benchmark">tcp://0.0.0.0:61617?protocols=CORE;sslEnabled=true;keyStorePath=/secure/broker.p12;keyStoreType=PKCS12;keyStorePassword=REPLACE_IN_LAB_ONLY;needClientAuth=false</acceptor>
```

In **Artemis acceptor** URIs, use `;` to separate parameters. In **Java client** URIs, use `&` as query parameters:

```text
tcp://broker.lab.example:61617?sslEnabled=true&verifyHost=true&blockOnDurableSend=true&blockOnNonDurableSend=true
```

An Artemis application can supply the truststore via JVM properties `javax.net.ssl.trustStore`, `javax.net.ssl.trustStorePassword`, and `javax.net.ssl.trustStoreType=PKCS12`; keep them as deployment secrets and never log them. The Java code in Section 7 shows configuring the truststore from environment variables in a **dedicated benchmark process** before creating the factory.

**Never commit real `keyStorePassword` values to URIs or Git.** `REPLACE_IN_LAB_ONLY` is a mandatory placeholder to replace in lab environments, **not** a recommended password. Manage certificates, rotation, file permissions, and cipher policies securely. Never enable `trustAll=true` or disable hostname verification to make numbers look good.

## 5. Transactions: Benefits of Batch Commit and Cost of Rollback

Sending persistent messages **outside a transaction** in synchronous mode can require a confirmation round trip per send. Grouping `N` sends inside a **transacted JMS Session** makes `send` operations part of the transaction; **`commit()` is the shared confirmation boundary** and where the journal must flush the transaction per configuration.

```text
Non-transacted, PERSISTENT + sync:
    send#1 -> wait broker
    send#2 -> wait broker
    send#3 -> wait broker

Transaction, batch=3:
    send#1 ─┐
    send#2 ─┼─ staged in same JMS Session
    send#3 ─┘
    commit -> wait broker / transaction durability
```

### 5.1. Per-Message Latency Analysis

A qualitative model for a batch of `N` messages:

\[
\text{time/batch} \approx N \cdot C_{\text{encode+transfer}} + C_{\text{commit round-trip+sync}}
\]

Hence the amortized commit cost per message is approximately:

\[
\text{commit overhead/message} \approx \frac{C_{\text{commit}}}{N}
\]

This is **not an exact performance model**: network pipelining, locks, journal batching, payload size, and storage contention make costs non-linear. However, it explains why `batch=10` or `100` can substantially increase throughput for small payloads.

| Batch Size | Pros | Trade-offs |
|---|---|---|
| `1` | Small commit/rollback boundary, easy to tell which message succeeded | Many commits, high sync latency |
| `10` | Fewer commits, often higher msg/s | Entire batch lost on rollback; messages wait longer to commit |
| `100` | Amortizes commit cost well when storage/network is bottleneck | Many uncommitted messages, higher tail latency and larger retries |
| `1000` | Can increase throughput for suitable workloads | Hurts memory, failover/replay, fairness, and SLA limits |

**For consumers**, transactions can also batch ACKs, but **external side effects** must be considered: if a batch JMS commit fails, the entire batch may be redelivered; DB/HTTP callbacks must be idempotent. Do not commit every 100 messages if the SLA requires individual per-message processing and confirmation.

### 5.2. Do Not Conflate "Transaction" and "Batch"

In the Section 7 lab code, `batch=0` means **no JMS transaction**. `batch=1` means **one transaction per message**. Comparing `0` vs `1` changes **transaction semantics**, not just messages per batch. To isolate **batch size**, compare `1`, `10`, and `100` while holding all other conditions invariant.

## 6. Designing the Four-Variable Benchmark Matrix

### 6.1. Fixed Configuration Before Measuring

On a **lab broker**, create a dedicated **`lab.performance.factors`** queue with no business data. Keep the same Java/JVM, RAM/CPU quotas, NIC, broker version, journal/volume, memory/paging policy, producer count, consumer count, `BytesMessage` format, and incompressible payload. Run the consumer concurrently so the test does not gradually turn into a **backlog/paging benchmark**.

On Artemis, provision the queue:

```xml
<!-- Fragment inside existing <addresses>. -->
<address name="lab.performance.factors">
    <anycast>
        <queue name="lab.performance.factors"/>
    </anycast>
</address>
```

On Classic, the corresponding queue:

```xml
<!-- Fragment inside existing <destinations>. -->
<queue physicalName="lab.performance.factors"/>
```

**Every measurement run starts on a clean queue or independent lab queue**. Never purge any queue containing messages from outside that run; record `runId` in a JMS property and run only lab consumers. On Artemis, do not change `address-full-policy` or `max-size-bytes` between runs; on Classic, keep `systemUsage` and destination policies unchanged. If paging/flow control triggers, report it as a **different workload** or reduce count/backlog rather than arbitrarily raising RAM and comparing against earlier runs.

### 6.2. One-Variable-at-a-Time Experiments

| Experiment | Body Size | Mode | TLS | Producer Tx Batch | Purpose |
|---|---:|---|---|---:|---|
| A0 — baseline | 4 KiB | Persistent | Off in lab | 0 (non-tx) | Throughput baseline with synchronous send |
| A1 – A4 | 256 B / 1 KiB / 64 KiB / 256 KiB | Persistent | Off | 0 | Size impact, including Artemis large-message boundary |
| B1 | 4 KiB | Non-persistent | Off | 0 | Persistence cost **with identical sync-send confirmation** |
| C1 | 4 KiB | Persistent | On | 0 | TLS delta under connection reuse |
| D1 – D3 | 4 KiB | Persistent | Off | 1 / 10 / 100 | JMS transaction batch size impact |

Do not compare Classic A0 against Artemis C1 to evaluate TLS alone. To compare products, build **a complete matrix on each broker** and document compatibility, journal type, storage, and configuration objectively.

**A controlled measurement run:**

1. Warm up JVM/JIT, TLS session, and file journal using a **separate lab runId/queue**; exclude warm-up from main results.
2. Verify the broker has no stale backlog, sufficient disk space, ready consumer, and no unscheduled compaction jobs.
3. Run at least 3–5 iterations per configuration, interleave test order to reduce thermal/GC/cache bias, and take median throughput and p95/p99.
4. Record **both producer and consumer**, broker queue depth, disk IOPS/latency, CPU/GC, network throughput, and TLS handshake failures.
5. Keep acknowledgment mechanisms and **confirmation semantics** unchanged when comparing modes; mark differing-guarantee runs separately.
6. After each run, verify the sent/ACKed message count for `runId`, ensuring no duplicates/losses from the test harness.

**Large-load note:** `100,000 × 256 KiB ≈ 24.4 GiB payload`, excluding journal/metadata. Do not pick message counts by guesswork and fill storage; cap total payload or run shorter tests where consumers keep up, monitor capacity, and stop at safe thresholds.

## 7. Java 17/Jakarta JMS: Benchmarking the Four Factors with One Harness

The program below preserves the **JMS API** for both brokers while selecting the appropriate provider factory by argument. Both dependencies can coexist in a **dedicated lab project**; the code references classes by fully qualified name to avoid `ActiveMQConnectionFactory` collisions:

```xml
<!-- Maven: inside <dependencies> of the Java 17 benchmark project. -->
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>6.4.0</version>
</dependency>
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

In production applications, **prefer a single provider controlled by a BOM**; both clients coexist here only for lab comparisons. If transitive dependencies conflict, split into two lab modules with **shared JMS code**, each with a single provider. For Classic 5.x, select the compatible `javax.jms`/`jakarta.jms` variant.

### 7.1. `JmsFactorBench.java`

```java
import jakarta.jms.BytesMessage;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;

import java.util.Arrays;
import java.util.Random;
import java.util.concurrent.TimeUnit;

public final class JmsFactorBench {
    private JmsFactorBench() {}

    private static String env(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment: " + name);
        }
        return value;
    }

    // Synchronous confirmation on both delivery modes during lab runs.
    private static ConnectionFactory factory(String kind, String uri)
            throws Exception {
        if ("classic".equals(kind)) {
            org.apache.activemq.ActiveMQConnectionFactory cf;
            if (uri.startsWith("ssl://")) {
                org.apache.activemq.ActiveMQSslConnectionFactory ssl =
                    new org.apache.activemq.ActiveMQSslConnectionFactory(uri);
                ssl.setTrustStore(env("JMS_TLS_TRUSTSTORE"));
                ssl.setTrustStorePassword(env("JMS_TLS_TRUSTSTORE_PASSWORD"));
                cf = ssl;
            } else {
                cf = new org.apache.activemq.ActiveMQConnectionFactory(uri);
            }
            cf.setUseAsyncSend(false);
            cf.setAlwaysSyncSend(true);
            return cf;
        }
        if ("artemis".equals(kind)) {
            if (uri.contains("sslEnabled=true")) {
                // Only apply in an isolated benchmark JVM; these are
                // process-wide JSSE system properties.
                System.setProperty("javax.net.ssl.trustStore",
                    env("JMS_TLS_TRUSTSTORE"));
                System.setProperty("javax.net.ssl.trustStorePassword",
                    env("JMS_TLS_TRUSTSTORE_PASSWORD"));
                System.setProperty("javax.net.ssl.trustStoreType", "PKCS12");
            }
            return new org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory(uri);
        }
        throw new IllegalArgumentException("Use classic or artemis");
    }

    private static double p99Millis(long[] values, int used) {
        if (used == 0) return Double.NaN;
        Arrays.sort(values, 0, used);
        int index = Math.max(0, (int) Math.ceil(used * 0.99) - 1);
        return values[index] / 1_000_000.0;
    }

    private static void send(ConnectionFactory cf, String user, String pass,
                             String queueName, String runId, int count,
                             int bodyBytes, boolean persistent, int batch) {
        int sessionMode = batch > 0
            ? JMSContext.SESSION_TRANSACTED
            : JMSContext.AUTO_ACKNOWLEDGE;
        byte[] body = new byte[bodyBytes];
        new Random(42).nextBytes(body); // Fixed content, harder to compress than 0x00.

        long[] sendCosts = new long[count];
        long[] commitCosts = new long[batch > 0
            ? (count + batch - 1) / batch : 0];
        int commits = 0;

        long setupAt = System.nanoTime();
        try (JMSContext ctx = cf.createContext(user, pass, sessionMode)) {
            Queue queue = ctx.createQueue(queueName);
            JMSProducer producer = ctx.createProducer().setDeliveryMode(
                persistent ? DeliveryMode.PERSISTENT
                           : DeliveryMode.NON_PERSISTENT);
            long setupNs = System.nanoTime() - setupAt;
            long started = System.nanoTime();

            for (int i = 0; i < count; i++) {
                BytesMessage message = ctx.createBytesMessage();
                message.writeBytes(body);
                message.setStringProperty("runId", runId);
                message.setIntProperty("seq", i + 1);
                long at = System.nanoTime();
                producer.send(queue, message);
                sendCosts[i] = System.nanoTime() - at;

                if (batch > 0 &&
                        ((i + 1) % batch == 0 || i + 1 == count)) {
                    long commitAt = System.nanoTime();
                    ctx.commit();
                    commitCosts[commits++] =
                        System.nanoTime() - commitAt;
                }
            }
            double seconds = (System.nanoTime() - started) / 1e9;
            System.out.printf(
                "SEND_RETURNED count=%d bytes=%d persistent=%s "
              + "batch=%d setupMs=%.1f msgPerSec=%.1f payloadMiBps=%.1f "
              + "sendP99ms=%.2f commitP99ms=%.2f%n",
                count, bodyBytes, persistent, batch,
                setupNs / 1e6, count / seconds,
                (count * (double) bodyBytes / 1_048_576.0) / seconds,
                p99Millis(sendCosts, count),
                p99Millis(commitCosts, commits));
        }
    }

    private static void drain(ConnectionFactory cf, String user, String pass,
                              String queueName, String runId, int count,
                              int bodyBytes, int batch) throws Exception {
        int sessionMode = batch > 0
            ? JMSContext.SESSION_TRANSACTED
            : JMSContext.AUTO_ACKNOWLEDGE;
        try (JMSContext ctx = cf.createContext(user, pass, sessionMode)) {
            Queue queue = ctx.createQueue(queueName);
            JMSConsumer consumer = ctx.createConsumer(queue);
            ctx.start();
            long firstReceiveAt = -1;
            for (int i = 0; i < count; i++) {
                Message message = consumer.receive(15_000L);
                if (!(message instanceof BytesMessage binary)) {
                    throw new IllegalStateException(
                        "Expected BytesMessage: index=" + i);
                }
                if (firstReceiveAt < 0) {
                    firstReceiveAt = System.nanoTime();
                }
                if (!runId.equals(message.getStringProperty("runId"))
                        || message.getIntProperty("seq") != i + 1
                        || binary.getBodyLength() != bodyBytes) {
                    throw new IllegalStateException(
                        "Wrong run/order/bytes at index=" + i);
                }
                if (batch > 0 &&
                        ((i + 1) % batch == 0 || i + 1 == count)) {
                    ctx.commit();
                }
            }
            double seconds =
                (System.nanoTime() - firstReceiveAt) / 1e9;
            System.out.printf("DRAIN_ACKED count=%d elapsedSec=%.3f%n",
                count, seconds);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 8) {
            throw new IllegalArgumentException(
                "Usage: <classic|artemis> <send|drain> <queue> "
              + "<runId> <count> <bodyBytes> <P|NP> <batch>");
        }
        String kind = args[0], operation = args[1],
               queue = args[2], runId = args[3];
        if (!runId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid runId");
        }
        int count = Integer.parseInt(args[4]);
        int bodyBytes = Integer.parseInt(args[5]);
        int batch = Integer.parseInt(args[7]);
        if (count < 1 || count > 100_000 ||
                bodyBytes < 1 || bodyBytes > 1_048_576 ||
                batch < 0 || batch > count) {
            throw new IllegalArgumentException("Out-of-range lab inputs");
        }
        if (!args[6].equals("P") && !args[6].equals("NP")) {
            throw new IllegalArgumentException("Use P or NP");
        }
        ConnectionFactory cf = factory(kind, env("JMS_BROKER_URL"));
        try {
            if ("send".equals(operation)) {
                send(cf, env("JMS_USER"), env("JMS_PASSWORD"),
                    queue, runId, count, bodyBytes, "P".equals(args[6]), batch);
            } else if ("drain".equals(operation)) {
                drain(cf, env("JMS_USER"), env("JMS_PASSWORD"),
                    queue, runId, count, bodyBytes, batch);
            } else {
                throw new IllegalArgumentException("Use send or drain");
            }
        } finally {
            if (cf instanceof org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory artemisFactory) {
                artemisFactory.close();
            }
        }
    }
}
```

### 7.2. Running Safely in the Lab

**Artemis TCP without TLS**, with the queue and JMS permissions already created on the broker:

```text
JMS_BROKER_URL=tcp://broker.lab.example:61616?blockOnDurableSend=true&blockOnNonDurableSend=true&minLargeMessageSize=102400&compressLargeMessage=false
JMS_USER=<lab-user>
JMS_PASSWORD=<runtime-secret>

java JmsFactorBench artemis drain lab.performance.factors runA0 5000 4096 P 50
java JmsFactorBench artemis send  lab.performance.factors runA0 5000 4096 P 0
```

The two `java` lines above must run in **two separate terminals/processes**, **drain first** then send. The environment lines illustrate **values to supply**, not a script to paste verbatim into every shell; avoid leaving passwords in shell history. Replace `broker.lab.example` with your real host and use an empty lab queue.

**Classic TCP without TLS**, define the corresponding URL:

```text
JMS_BROKER_URL=tcp://classic.lab.example:61616

java JmsFactorBench classic drain lab.performance.factors runC0 5000 4096 P 50
java JmsFactorBench classic send  lab.performance.factors runC0 5000 4096 P 0
```

**TLS comparison:**

- For Classic, change URL to `ssl://classic.lab.example:61617` and supply `JMS_TLS_TRUSTSTORE`/`JMS_TLS_TRUSTSTORE_PASSWORD` for `ActiveMQSslConnectionFactory`.
- For Artemis, change URL to `tcp://broker.lab.example:61617?sslEnabled=true&verifyHost=true&blockOnDurableSend=true&blockOnNonDurableSend=true&minLargeMessageSize=102400&compressLargeMessage=false` and provide the PKCS12 truststore as shown in code.
- The certificate must have a SAN matching the host, the broker acceptor/connector must have TLS enabled properly, and the client must **not** enable trust-all mode. Measure the same run size/mode/batch after the connection is ready.

**To measure transaction batching:** change the last `send` argument from `0` to `1`, `10`, and `100`; **keep P, payload, and TLS unchanged**, and use a new `runId`/clean queue for each run. Keep the consumer at the same `batch=50` so only the producer changes; if studying **consumer transaction batching**, run an independent matrix varying the `drain` parameter.

### 7.3. What This Harness Measures and Does Not Measure

- `sendP99ms` reflects the `send()` API call duration; in a transaction it **excludes** `commit()`, so `commitP99ms` and overall throughput must be read together.
- The code measures elapsed time **after creating JMSContext/producer** through the final send/commit. `setupMs` approximates context/object creation; depending on the provider, part of the handshake/lazy initialization may happen on the first send. Warm up and measure TLS handshake/connect separately if that is your goal.
- `drain` only validates metadata, sequence, and ACK, **not** simulated database/HTTP side effects; this is broker/JMS path throughput, not business end-to-end latency.
- `drain` checks ascending `seq` to detect cross-test interference in a single-producer/single-consumer **simple lab queue**. With competing consumers, redelivery, or selectors, this ordering assumption no longer holds.
- Consumer `AUTO_ACKNOWLEDGE` at `batch=0` is handled per the JMS contract. `batch>0` batches ACKs inside a transaction. Do not treat them as equivalent under crashes.
- The code sets `alwaysSyncSend=true` on Classic and requires `blockOnDurableSend=true`/`blockOnNonDurableSend=true` on Artemis to compare persistence in **confirmed mode**, rather than measuring default fire-and-forget non-persistent speed.
- The program **does not start the broker**, provision queues, configure TLS, or export OS metrics. Collect broker/disk/CPU/network telemetry using your lab monitoring stack.

**A measurement warning:** if the producer receives an exception on `commit()` due to connection loss, that batch may be **IN_DOUBT**. Do not automatically replay the entire batch as if it never existed; reconcile by `runId`/`seq` and decide replay carefully.

## 8. Interpreting Results: Why One Factor Can Change the Meaning of Another

There is no single "right" throughput number for Classic or Artemis independent of workload. The table below shows **possible trends**, not measured data:

| Change | Possible Trend | When Conclusions Need Caution |
|---|---|---|
| Increase size 1 KiB → 64 KiB | msg/s drops; MiB/s may rise then plateau | Payload encoding, GC, TCP buffers, and disk compete |
| Cross Artemis large-message threshold | p99 rises or shifts abruptly | This is a **code path change**, not just more bytes |
| PERSISTENT → NON_PERSISTENT | Less disk sync overhead; throughput may rise | If send turns async, **confirmation semantics also changed** |
| TCP → TLS | CPU rises; connection setup slower; MiB/s may drop | If reconnecting repeatedly, measuring handshake not steady state |
| Transaction batch 1 → 10 | Fewer commit round trips; msg/s often improves | More in-flight/uncommitted messages and batch rollback scope |
| Transaction batch 10 → 1000 | Throughput may rise then saturate | Tail latency, memory, retry batch, and SLAs may worsen |
| Add consumers | Broker drains faster if processing was bottleneck | If storage/DB/NIC is already saturated, adding consumers hurts latency |

### 8.1. Illustrative Results Table (NOT a Benchmark)

| Configuration | msg/s | payload MiB/s | send p99 | commit p99 | Notes |
|---|---:|---:|---:|---:|---|
| 4 KiB, P, TCP, non-tx synchronous | 4,000 | 15.6 | 3.5 ms | — | Example baseline |
| 4 KiB, NP, TCP, non-tx synchronous | 11,000 | 43.0 | 1.4 ms | — | Not equivalent durability |
| 4 KiB, P, TLS, non-tx synchronous | 3,500 | 13.7 | 4.0 ms | — | TLS adds CPU |
| 4 KiB, P, TCP, transaction batch=10 | 13,000 | 50.8 | 0.7 ms | 5.2 ms | send p99 **excludes** commit |

These numbers are **fabricated to practice reading results**; never use them to evaluate products or sizing. With batch=10, a commit p99 of 5.2 ms can still leave early messages waiting long before commit; measure **event-to-commit p99** if SLOs require it.

### 8.2. Bottlenecks Can Shift Layers Between Measurements

Suppose a persistent baseline is limited by fsync latency. Switching to batch=100 cuts fsyncs/round trips, so TLS encryption CPU or NIC bandwidth may become the new bottleneck. Enabling TLS then drops throughput noticeably—which **does not mean TLS was a major bottleneck in the batch=1 baseline**.

Therefore measure both **main effects** (changing one factor at a time) and selected **interaction cases**, such as:

- 1 KiB and 256 KiB, over both TCP and TLS;
- persistent and non-persistent, with both non-tx sync and transacted batch=10;
- batch=1 and batch=100, on both fast SSD and real production network/CSI storage.

Do not assume percentage gains/losses of the four factors **add** linearly to predict production. They frequently interact and hit saturation points.

## 9. Common Diagnostic Issues

| Symptom | What to Verify | Proper Fix |
|---|---|---|
| Non-persistent is many times faster | Is non-persistent fire-and-forget while P waits for ACK? | Enable equivalent confirmation mode for factor comparison; report default speed separately |
| 128 KiB payload p99 spikes on Artemis | `minLargeMessageSize` and large-message directory | Keep threshold fixed; measure I/O/fragmentation; do not blame everything on Java GC |
| TLS is "10x slower" per message send | Opening a new connection on every send? | Reuse ConnectionFactory/Session/Producer; measure handshakes separately |
| TLS connection fails | SAN/CA/truststore, enabled protocols, client/server acceptor | Configure certificates properly; never disable verifyHost or enable trustAll |
| Transactions raise throughput but lose data on crash | Sync flags off or ephemeral volume? | Restore sync/durability, test failover and commit semantics |
| Large batches delay consumer visibility | Messages are invisible until transaction commit | Choose batch by latency SLO, not just msg/s |
| Producer stalls because address is full | Broker flow control/paging, consumer falling behind | Check queue depth, store/memory usage, and drain capability |
| `send()` returned but queue has no messages | Wrong destination, TTL, selector, other consumer, async send, rollback | Use runId/seq, check logs/metrics, do not infer data loss solely from an empty queue |
| Throughput increases on second run | JIT, journal preallocation, page cache/TLS session warm-up | Warm up, randomize test order, take median across multiple runs |
| Low p99 while backlog grows | Publishing faster than draining; measuring producer only | Record consumer rate and backlog over time |

### Metrics to Collect Concurrently

**Client:** msg/s, payload MiB/s, p50/p95/p99 `send` and `commit`, CPU/GC/allocations, connection/session count, and timeout errors.

**Broker:** `QueueSize`/`messageCount`, enqueue/dequeue rates, in-flight/delivering, memory/store/paging, journal write latency, disk queue depth, network bytes, connections, and transaction count.

**Product/Business:** latency from event creation to successful side effect, duplicate processing, timeout retries, expired/DLQ messages, and recovery time after faults.

Do not treat `DispatchCount` as business success count: a message may be dispatched again after rollback. Do not reason from `msg/s` without `MiB/s` when comparing sizes. For HA, measure throughput **during and after failover** separately rather than mixing it into steady state.

## 10. Checklist Before Making Performance Conclusions

- [ ] Recorded broker/version, provider/JMS API, JDK, CPU/RAM quotas, network RTT, storage/volume, TLS cipher, and journal type.
- [ ] Same queue/protocol, body size measured in **actual bytes**, same headers and codec; large-message threshold documented.
- [ ] `PERSISTENT` and `NON_PERSISTENT` compared under **equivalent send confirmation policies**, or differences clearly documented.
- [ ] Did not disable production sync/persistence/security just to boost throughput; durability changes reported as separate scenarios.
- [ ] TLS tested with connection reuse; valid truststore, SAN, and hostname verification.
- [ ] Compared transaction `batch=1,10,100` in the same session mode; measured both send and commit latency.
- [ ] Consumer drain kept up with producer without unexpected paging; if paging occurred, separated as a pressure/capacity test.
- [ ] Included warm-up, ≥3 measurement runs, median, p95/p99, and variance; did not pick the single highest number.
- [ ] Verified `runId`/`seq`, ACK counts, and ledgers to rule out harness message loss; timeouts marked `IN_DOUBT`.
- [ ] Checked end-to-end p99 and recovery/durability rather than optimizing msg/s at all costs.

**Conclusion:** message size shifts the balance of CPU/bandwidth/disk and can trigger the large-message path; persistence adds synchronous overhead in exchange for recoverability; TLS adds verification/encryption CPU while handshakes are amortized across reused connections; transaction batching amortizes commit overhead across multiple messages at the cost of more uncommitted work and tail latency. **Benchmarks are meaningful only when the four factors are isolated, confirmation/durability are equivalent, and both broker and consumer are observed.**

## Official Documentation

1. [Apache Artemis 2.57.0 — Performance Tuning](https://artemis.apache.org/components/artemis/documentation/latest/perf-tuning.html): batching, persistence, JMS overhead, transport, and the anti-pattern of creating connections per send.
2. [Apache Artemis 2.57.0 — Guarantees of Sends and Commits](https://artemis.apache.org/components/artemis/documentation/latest/send-guarantees.html): `blockOnDurableSend`, `blockOnNonDurableSend`, and durability on transaction commit.
3. [Apache Artemis 2.57.0 — Large Messages](https://artemis.apache.org/components/artemis/documentation/latest/large-messages.html): `minLargeMessageSize`, fragmentation, and compression.
4. [Apache Artemis 2.57.0 — Configuring the Transport](https://artemis.apache.org/components/artemis/documentation/latest/configuring-transports.html): Netty TLS, `sslEnabled`, truststore, `verifyHost`, and cipher selection.
5. [Apache Artemis 2.57.0 — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): journal, sync flags, and persistence store.
6. [ActiveMQ Classic — Performance Tuning](https://activemq.apache.org/components/classic/documentation/performance-tuning): persistent/async send, prefetch, and acknowledgments.
7. [ActiveMQ Classic — Connection Configuration URI](https://activemq.apache.org/components/classic/documentation/connection-configuration-uri): `useAsyncSend` and `alwaysSyncSend`.
8. [ActiveMQ Classic — SSL Transport Reference](https://activemq.apache.org/components/classic/documentation/ssl-transport-reference): `ActiveMQSslConnectionFactory`, TLS connector, and hostname verification.
