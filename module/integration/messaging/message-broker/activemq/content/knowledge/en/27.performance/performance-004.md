# Tuning Prefetch, Window, and Transaction Batch Size

> **Chapter:** Performance  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis; asynchronous communication over JMS, acknowledgments, transactions, redelivery, DLQ, and broker operations.  
> **Objective:** Tune **consumer prefetch**, **Core consumer/producer/confirmation windows**, and **transaction batch size** based on throughput, p95/p99 latency, fairness, memory, and rollback risk; never alter durability guarantees just to get a nicer benchmark result.

## 1. Three Knobs That Look Similar but Have Completely Different Scopes

A queue `shipment.jobs` serves two workers. Worker A takes 25 ms per job; worker B takes 5 ms. The producer sends persistent JMS messages with an average 2 KiB payload over a network with ~30 ms RTT. Three decisions arise:

1. **ActiveMQ Classic prefetch:** how many **messages per consumer** the broker may dispatch/buffer in advance.
2. **Artemis Core consumer window:** how many **bytes per consumer** the broker may push in advance.
3. **JMS transaction batch:** how many **sends or receives** the application performs before a single commit/ACK.

Two additional Artemis windows must also be distinguished:

- `producerWindowSize` bounds **producer credits in bytes** when sending data to the broker.
- `confirmationWindowSize` controls the **confirmation buffer for Core command/session reattachment**; it is neither consumer prefetch nor JMS transaction batch size.

~~~mermaid
flowchart LR
    P["Producer: send batch N"] --> PW["Producer credits: window bytes"]
    PW --> Q[("Broker queue")]
    Q --> CW["Consumer: Classic prefetch count / Artemis window bytes"]
    CW --> W["Worker processes messages"]
    W --> TX["commit after N deliveries"]
    TX -.->|"ACK/transaction"| Q
~~~

If worker B is faster than A, an overly large prefetch/window can pin many messages at A while B sits idle. If the window is too small, every message incurs extra round trips to fetch from the broker. If the transaction batch is too large, a crash can cause many **unACKed** messages to be redelivered even though side effects already ran.

**No single parameter set is always optimal** for throughput, fairness, latency, memory, and recovery. Choose according to business semantics and then verify.

### Learning Outcomes

After this lesson, you will be able to:

- Select the right options on **Classic 5.x** vs **Artemis Core/Jakarta JMS**.
- Explain the units: **messages** for Classic prefetch; **bytes** for Artemis consumer/producer windows.
- Know the exact role of `JMSContext.commit()` or `Session.commit()` when batching sends/receives.
- Measure throughput, **commit duration** percentiles, queue `delivering/unacknowledged` counts, fairness across two workers, and crash replay volume.
- Build benchmarks that hold payload, consumer count, persistence, journal, network, security, and ACK semantics constant.

## 2. Classic Prefetch: Per-Consumer Message-Count Buffer

### 2.1. Pre-Dispatch and Consumer Hoarding

ActiveMQ Classic uses a push model: the broker dispatches messages to the client ahead of time to avoid a network round trip per `receive()`. `prefetchSize` is the number of **messages per consumer**, not bytes.

Official Classic documentation states a default **queue prefetch = 1000**, though defaults for topics/durable topics vary by version and different Classic doc pages list different numbers. Therefore lock down exact numbers only after checking your **exact Classic broker + client version**.

~~~text
Queue backlog has 2,000 jobs.
    ├── Worker A: slow, may hold many dispatched jobs.
    └── Worker B: fast, may sit idle because messages sit at A.

High prefetch -> fewer requests, but larger in-flight/hoarding.
Low prefetch  -> better fairness, but more round trips.
~~~

**Note:** A consumer with 1000 prefetched messages does not mean Java code processes 1000 messages concurrently. A session/worker may still process sequentially; the remaining messages simply sit in the buffer or dispatched state.

As Classic describes, once the full prefetch has been dispatched, the broker waits for the consumer to ACK a portion (docs mention around 50% of prefetch) before topping up. This cuts network overhead but lets slow consumers hold many messages away from other workers.

### 2.2. Configuring ConnectionFactory with Classic 5.x

Example ActiveMQ Classic OpenWire client; Classic **5.x** releases use `javax.jms.*`:

~~~java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

ActiveMQPrefetchPolicy prefetch = new ActiveMQPrefetchPolicy();
prefetch.setQueuePrefetch(10);
factory.setPrefetchPolicy(prefetch);

// Only create Connection/Session/MessageConsumer after this.
~~~

It can also be set on the connection URI:

~~~text
tcp://127.0.0.1:61616?jms.prefetchPolicy.queuePrefetch=10
~~~

Or via Classic's per-destination option on the specific consumer queue:

~~~java
import javax.jms.Queue;
import javax.jms.Session;

Queue q = session.createQueue(
    "shipment.jobs?consumer.prefetchSize=10");
var consumer = session.createConsumer(q);
~~~

**Do not use** Classic's URI `?jms.prefetchPolicy.queuePrefetch=10` with the Artemis Core Jakarta client expecting to tune byte windows. They are two different APIs/providers.

### 2.3. When to Use Prefetch 0, 1, 10, and 1000

| Classic Queue Prefetch | Effect | Good Candidate Cases |
|---:|---|---|
| **0** | Pull one message at a time on demand | Very slow consumers, minimizing buffering; incurs request cost |
| **1** | Minimal pre-dispatch | Long jobs, multiple replicas with uneven speeds |
| **10** | Small buffer, fewer round trips | Handlers taking a few ms, prioritizing fairness |
| **100–1000** | Large buffer to raise throughput | Fast consumers, significant network RTT |
| **Very large** | Client holds many messages | Only after benchmarking heap, fairness, and failover |

**Prefetch=1 is not a distributed lock** and does not guarantee business FIFO across crashes/redeliveries. If one consumer has received but not ACKed a message, another consumer can still receive/commit other messages depending on dispatch, rollbacks, priority, and worker count.

### 2.4. Optimized ACK and Prefetch Do Not Replace Transactions

Classic provides `optimizeAcknowledge` for `AUTO_ACKNOWLEDGE`. Depending on client/version, it may batch ACKs rather than sending one per message; Classic documentation varies on exact thresholds. This is **not** `Session.SESSION_TRANSACTED`.

Distinguish clearly:

- `AUTO_ACKNOWLEDGE`: session/provider ACKs automatically per JMS semantics.
- `DUPS_OK_ACKNOWLEDGE`: permits lazier ACKs, potentially increasing duplicates.
- `CLIENT_ACKNOWLEDGE`: `Message.acknowledge()` typically confirms **cumulatively** all messages received so far in the same session.
- `SESSION_TRANSACTED`: **only `commit()` or `rollback()`** ends the transaction; prefetch does not alter this.

To benchmark a **transaction batch**, you must create a transacted session and actually call `commit()`; do not count `receive()` calls and claim all messages were ACKed.

### 2.5. Pooled Consumers and Load Balancing

In applications using consumer caches/pools, a consumer that already received prefetched messages may continue holding its buffer even when business code pauses. Closing a pooled consumer wrapper does not necessarily release prefetched messages immediately. With Spring JMS DMLC, consumer count, cache level, thread pool, and prefetch all jointly affect distribution.

When comparing two prefetch levels, **keep the actual number of consumer connections and worker threads constant**, not just the pod count.

## 3. Artemis `consumerWindowSize`: Byte-Based Flow Control

### 3.1. Meaning and Values

The ActiveMQ Artemis Core/JMS client receives messages via a consumer-side buffer. `consumerWindowSize` is measured in **message bytes**:

| Value | Meaning | Trade-off |
|---:|---|---|
| `-1` | Unbounded client-side consumer buffer window | May boost throughput, but risks OOM/hoarding with slow consumers |
| `0` | No pre-buffering; client pulls on demand | Better fairness for slow consumers, but more round trips |
| `65536` | ~64 KiB window | Small test point |
| `262144` | ~256 KiB window | Medium test point |
| `1048576` | 1 MiB window | Common Core default unless overridden by client/broker |

With 2 KiB message bodies and ignoring metadata, a 1 MiB window roughly equals **512 messages** in the buffer. With 64 KiB messages, roughly **16 messages**. **Do not treat this as an exact count limit**: Core accounts for size/credits using internal representation, overhead, buffer state, and batching.

### 3.2. Configuring Artemis Jakarta `ConnectionFactory`

~~~java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

factory.setConsumerWindowSize(64 * 1024);  // 64 KiB, BYTES
factory.setProducerWindowSize(256 * 1024); // 256 KiB, BYTES

// Create JMSContext/consumers after configuring the factory.
~~~

The Artemis connection URI can also be used:

~~~text
tcp://127.0.0.1:61616?consumerWindowSize=65536
~~~

**Do not confuse `consumerWindowSize=10` with Classic `queuePrefetch=10`.** 10 bytes is nothing like 10 messages; for larger messages, byte windows hit thresholds and sizing behavior differently.

### 3.3. Broker-Side Default in `address-setting`

In `ARTEMIS_INSTANCE/etc/broker.xml`, inside the **existing `<address-settings>` section**:

~~~xml
<address-setting match="perf.orders">
    <default-consumer-window-size>65536</default-consumer-window-size>
</address-setting>
~~~

- This only sets the default Core consumer window for matching addresses, not a broker memory limit.
- Client-side `setConsumerWindowSize(...)` or an explicit URL parameter can **override** the broker default.
- Avoid creating duplicate matching `address-setting` blocks that conflict; keep DLQ/expiry/paging policies consistent during experiments.
- For AMQP/STOMP or other protocols, check their own options; do not assume identical parameter names or units.

### 3.4. Why Smaller Windows Improve Fairness

Two consumers compete on a queue; worker A takes 25 ms/job, B takes 5 ms/job:

- Large window: A can hold many dispatched messages. B finishes its own buffer quickly yet cannot immediately reclaim messages sitting in-flight at A.
- Small/0 window: fewer messages are pushed ahead to A, leaving more ready jobs on the broker for B; usually improves fairness and lowers client memory.
- In return, network request/response traffic typically increases as clients request messages on demand.

**Window 0 does not create an exclusive consumer.** Nor does it control application-spawned threads; if a callback hands messages off to a parallel executor, business commits can still reorder.

## 4. Artemis `producerWindowSize` and `confirmationWindowSize`: Not the Same Window

### 4.1. Producer Window: Send Credits

Core producers obtain credits to send messages to the broker. `producerWindowSize` is the byte budget that can be sent in a window before needing more credits; it prevents producers from flooding the connection or broker when a destination slows down.

~~~java
factory.setProducerWindowSize(256 * 1024);
~~~

If the window is too small, `send()` stalls waiting for credits more often. If too large or `-1` (disabling this window limit), high in-flight/buffered volume can create severe memory pressure, especially when the broker is paging or configured with `address-full-policy=BLOCK`.

**Common misconception:** `producerWindowSize=256 KiB` does not cap a queue to hold at most 256 KiB. Address memory quotas are governed by `max-size-bytes`/`max-size-messages` on the broker, and disk limits are separate.

### 4.2. Confirmation Window: Replaying Core Commands After Disconnect

Artemis Core `confirmationWindowSize` controls the buffer of commands not yet confirmed by the remote peer for **session reattachment**. It is neither a consumer window nor a JMS transaction batch size:

~~~java
// Configure only after reviewing reconnection/reattachment requirements.
factory.setConfirmationWindowSize(256 * 1024);
~~~

Per the Artemis manual, the default `-1` disables retaining buffers for reattachment; clients must reconnect instead of transparently reattaching in those scenarios. Increasing the confirmation window does not reduce `commit()` calls.

| Setting | Unit | Layer | What It Actually Controls |
|---|---|---|---|
| Classic `queuePrefetch` | Message count | Classic consumer | Prefetched messages per consumer |
| Artemis `consumerWindowSize` | Bytes | Core consumer | Pre-receive message buffering |
| Artemis `producerWindowSize` | Bytes | Core producer | In-flight credits while sending |
| Artemis `confirmationWindowSize` | Bytes | Core connection | Command confirmation/reattachment |
| `JMSContext.commit()` every N | Message count/time | JMS application | Transaction boundary, ACK/rollback |

**Do not copy Core bridge `confirmation-window-size`** to substitute for consumer windows: bridges have their own forwarding and confirmation flow control.

### 4.3. Do Not Equate Core, OpenWire, AMQP, and STOMP

AMQP 1.0 uses link credits with delivery-based semantics, whereas the Artemis Core consumer window counts bytes. Artemis STOMP uses a `consumer-window-size` header in bytes; legacy `activemq.prefetchSize` may be accepted by Artemis for STOMP yet **interpreted in bytes**. Always state **broker, client, protocol, version, and unit** alongside benchmark numbers.

## 5. Transaction Batch: Sends/Receives Before One Commit

### 5.1. Producer: Batching Persistent Sends

In JMS `SESSION_TRANSACTED`:

~~~java
var producer = context.createProducer()
    .setDeliveryMode(DeliveryMode.PERSISTENT);

for (int seq = 1; seq <= 100; seq++) {
    producer.send(queue, context.createTextMessage("job-" + seq));
}
context.commit(); // 100 sends inside one transaction.
~~~

If `commit()` succeeds, the broker confirms the send transaction per durability policy. If the sender crashes before commit, none of the batch may be counted as published. If the sender loses the response **right at commit**, the outcome may be **indeterminate from the client's perspective**: the broker may have committed while the client assumes failure.

**Benefit:** reduces per-message round trips and journal sync overhead.  
**Cost:** the first message in the batch waits until commit, transactions hold data longer, and a late-batch error affects the entire batch.

### 5.2. Consumer: Batching Acknowledgments in One Transaction

~~~java
// context was created with SESSION_TRANSACTED.
for (int i = 0; i < 20; i++) {
    Message message = consumer.receive(1000);
    if (message == null) break;
    processIdempotently(message);
}
context.commit(); // ACKs deliveries received in the transaction.
~~~

When a consumer crashes or rolls back before commit, the broker can redeliver **all unACKed messages** in the transaction. If code already wrote 19/20 messages to a DB, side effects can repeat after restart; always enforce business idempotency keys.

**Never call `Message.acknowledge()` instead of `commit()` in a transacted session and think the batch is complete.** That is a classic benchmark mistake: you may report "received" thousands of messages while the queue remains unACKed, eventually hitting paging/depage stalls or rolling back on session close.

### 5.3. Batch Size Should Have Three Bounds

Close a batch by **message count**, **estimated bytes**, and **wall-clock time**:

~~~java
// Pseudocode, running on the exact thread that owns the JMS session.
if (pendingCount >= 50
        || pendingBytes >= 512 * 1024
        || System.nanoTime() - batchStartedAt >= 200_000_000L) {
    session.commit();
    resetBatchCounters();
}
~~~

Use a `receive(...)` timeout so idle periods still trigger commits; **never** spawn a timer thread that concurrently calls `Session.commit()` on a session actively receiving on another thread.

Illustrative trade-offs:

| Load | Batch 1 | Batch 20 | Batch 200 |
|---|---|---|---|
| 1 KiB message, 0 ms work | High commit overhead | Often balanced | Can raise throughput; measure latency |
| 64 KiB message, 5 ms work | Minimal memory held | ~1.25 MiB payload / 100 ms work | ~12.5 MiB payload / 1 s work |
| 1 KiB message, 50 ms work | ~50 ms + commit | ~1 s + commit | ~10 s + commit, large replay scope |

Multiplications above are **payload/processing estimates**, not exact transaction times, and exclude broker/network latency.

### 5.4. Beware Combining Tiny Windows with Large Batches

Consumer window 0 or Classic prefetch 1 restricts dispatched messages. In some client/protocol/policy combinations, pulling 100 messages **without ACKing/committing** can stall waiting for credits, hit timeouts, or rely on prefetch extension. Never assume the broker will always allow an uncommitted transaction larger than the window.

**Lab rule:** When Artemis `consumerWindowSize=0`, use **consumer batch=1**. For batches of 20–100, use a positive window and benchmark ACK/credit interaction. Always commit the trailing partial batch on idle/end-of-stream; never close a session with uncommitted deliveries.

## 6. Estimating Buffers, Throughput, and Rollback Exposure

### 6.1. Using Throughput × RTT to Pick a Test Range

Suppose a consumer targets 1,000 msg/s over a 150 ms RTT link with 2 KiB average body:

~~~text
In-flight messages (network-only estimate):
  1000 msg/s × 0.150 s = 150 messages

In-flight payload:
  150 × 2 KiB = 300 KiB
~~~

This is only a **rough lower-bound approximation** for network buffering, not an absolute formula for window sizing. Sizing also depends on metadata, encoding, ACK cadence, store latency, consumer processing, and session count. Benchmarking 64 KiB, 256 KiB, and 1 MiB is far more reliable than picking 64 MiB at random.

### 6.2. Do Not Ignore Client Memory

Classic: 12 consumers × 1000 prefetched messages × 4 KiB payload ≈ 46.9 MiB **payload alone**, excluding Java objects, protocol buffers, deserialization, tracing, and threads. Artemis: 12 Core consumers × 1 MiB window can hold ~12 MiB of message buffers at nominal window capacity, though not an exact heap cap.

Under tight container memory limits, raising queue prefetch can trigger consumer JVM GC/OOM before the broker hits address limits.

### 6.3. Rollback Exposure Grows with Batch Size

200 messages × 50 ms sequential processing ≈ **10 seconds holding a transaction** before commit. A crash at second 9 can force hundreds of unACKed messages to be reprocessed even though many DB side effects already committed.

For payment commands, batch 1–5 may be safer than batch 200 despite lower throughput; the deciding criteria are **SLOs and business idempotency**. Never optimize for throughput alone.

## 7. Java 17 / Jakarta JMS Lab: Measuring Real Windows, Commits, and Throughput

### 7.1. Artemis Broker and Test App

Setup: Artemis instance at `tcp://127.0.0.1:61616`, Core acceptor enabled, appropriate persistence, and a dedicated anycast test queue. In `ARTEMIS_INSTANCE/etc/broker.xml`, inside the **existing `<addresses>` section**:

~~~xml
<address name="perf.orders">
    <anycast>
        <queue name="perf.orders">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

Do not create a second `<addresses>` section; do not test on queues holding real data. Producer/consumer need an account with send/consume permissions; supply `ARTEMIS_USER` and `ARTEMIS_PASSWORD` via environment variables, never hardcoded.

Example POM for Java 17, Jakarta JMS, and a broker-compatible Artemis Jakarta client:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.57.0</artemis.version>
</properties>
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

Choose the client version matching your actual broker/JDK. Window/batch values are configured **before creating `JMSContext`**. The Java code below uses `SESSION_TRANSACTED` with genuine `commit()` calls on **both producer and consumer**, avoiding misleading benchmarks that only count `receive()`.

### 7.2. Usage Syntax

~~~text
PerfWindowBatchLab send <runId> <count> <batch> <payloadChars> <producerWindowBytes>
PerfWindowBatchLab recv <runId> <maxCount> <batch> <consumerWindowBytes> <workMs>

Example:
PerfWindowBatchLab send P01 2000 10 1024 262144
PerfWindowBatchLab recv P01 2000 10 65536 0
~~~

- `runId` allows letters/digits, hyphens, or underscores up to 40 chars; use a fresh runId per benchmark run.
- `count` up to 5000 in the demo; `batch` 1..500; `payloadChars` 256..16384. ASCII `x` makes each character 1 UTF-8 payload byte; **wire size includes overhead**.
- `producerWindowBytes >= 1` so producer flow control is not disabled in the test.
- `consumerWindowBytes` can be `-1`, `0`, or positive bytes; `workMs` 0..100. When consumer window=0, batch must be 1 so the test does not depend on unissued ACK credits.
- `maxCount` in `recv` is **the cap for one process**, not a guarantee the broker holds that many messages. With two consumers, messages split according to actual dispatch.

### 7.3. Complete Single-Class Source

File `PerfWindowBatchLab.java`:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class PerfWindowBatchLab {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String QUEUE = "perf.orders";

    public static void main(String[] args) throws Exception {
        if (args.length != 6 ||
                !("send".equals(args[0]) || "recv".equals(args[0])) ||
                !args[1].matches("[A-Za-z0-9_-]{1,40}")) {
            usage();
            return;
        }

        String mode = args[0];
        String runId = args[1];
        int count = Integer.parseInt(args[2]);
        int batch = Integer.parseInt(args[3]);
        int param = Integer.parseInt(args[4]);
        int extra = Integer.parseInt(args[5]);

        if (count < 1 || count > 5000 ||
                batch < 1 || batch > 500) {
            throw new IllegalArgumentException(
                "count must be 1..5000, batch must be 1..500");
        }

        boolean sending = "send".equals(mode);

        if (sending && (param < 256 || param > 16_384 ||
                extra < 1)) {
            throw new IllegalArgumentException(
                "send: payloadChars=256..16384, producerWindowBytes>=1");
        }
        if (!sending && (param < -1 || extra < 0 ||
                extra > 100 || (param == 0 && batch != 1))) {
            throw new IllegalArgumentException(
                "recv: consumerWindowBytes=-1/0/positive, "
                + "workMs=0..100, batch=1 when window=0");
        }

        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        if (sending) {
            factory.setProducerWindowSize(extra);
        } else {
            factory.setConsumerWindowSize(param);
        }

        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            if (sending) {
                send(ctx, runId, count, batch, param);
            } else {
                receive(ctx, runId, count, batch, extra);
            }
        }
    }

    private static void send(
            JMSContext ctx, String runId, int count, int batch,
            int payloadChars) throws Exception {

        Queue queue = ctx.createQueue(QUEUE);
        var producer = ctx.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT);

        String body = "x".repeat(payloadChars);
        List<Long> commitDurations = new ArrayList<>();
        int pending = 0;
        int committed = 0;
        long started = System.nanoTime();

        try {
            for (int seq = 1; seq <= count; seq++) {
                String eventId = runId + ":" + seq;
                TextMessage message = ctx.createTextMessage(body);
                message.setStringProperty("runId", runId);
                message.setStringProperty("eventId", eventId);
                message.setIntProperty("seq", seq);

                producer.send(queue, message);
                pending++;

                if (pending >= batch) {
                    commitDurations.add(commitTimed(ctx));
                    committed += pending;
                    pending = 0;
                }
            }

            // Crucial: commit the final partial batch < N.
            if (pending > 0) {
                commitDurations.add(commitTimed(ctx));
                committed += pending;
                pending = 0;
            }
        } catch (Exception failure) {
            try {
                ctx.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            // Commit timeout may leave an indeterminate outcome.
            throw failure;
        }

        report("send", committed, started, commitDurations);
    }

    private static void receive(
            JMSContext ctx, String runId, int limit, int batch,
            int workMs) throws Exception {

        Queue queue = ctx.createQueue(QUEUE);
        // runId is validated, contains no quotes.
        JMSConsumer consumer = ctx.createConsumer(
            queue, "runId = '" + runId + "'");

        List<Long> commitDurations = new ArrayList<>();
        int pending = 0;
        int committed = 0;
        long started = System.nanoTime();

        try {
            while (committed + pending < limit) {
                Message message = consumer.receive(500);

                if (message == null) {
                    // Do not wait forever to fill a batch if producer stops.
                    break;
                }

                if (!(message instanceof TextMessage text)) {
                    throw new IllegalArgumentException(
                        "Lab accepts TextMessage only");
                }

                String eventId =
                    text.getStringProperty("eventId");
                int seq = text.getIntProperty("seq");

                // Simulate sequential side effect; production needs
                // DB transaction + idempotency by eventId.
                if (workMs > 0) {
                    Thread.sleep(workMs);
                }

                pending++;

                if (pending >= batch) {
                    commitDurations.add(commitTimed(ctx));
                    committed += pending;
                    pending = 0;
                }

                if (seq % 100 == 0) {
                    System.out.printf(
                        "pid=%d eventId=%s localCount=%d%n",
                        ProcessHandle.current().pid(),
                        eventId, committed + pending);
                }
            }

            // Never close session with uncommitted deliveries.
            if (pending > 0) {
                commitDurations.add(commitTimed(ctx));
                committed += pending;
            }
        } catch (Exception failure) {
            try {
                ctx.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        } finally {
            consumer.close();
        }

        report("recv", committed, started, commitDurations);
    }

    private static long commitTimed(JMSContext ctx) {
        long before = System.nanoTime();
        ctx.commit();
        return System.nanoTime() - before;
    }

    private static void report(
            String mode, int count, long started,
            List<Long> commitNs) {

        double seconds =
            (System.nanoTime() - started) / 1_000_000_000.0;
        double rate = seconds > 0 ? count / seconds : 0.0;

        Collections.sort(commitNs);
        System.out.printf(
            "RESULT mode=%s committed=%d elapsed=%.3fs "
            + "rate=%.1f msg/s commits=%d "
            + "p50CommitMs=%.3f p95CommitMs=%.3f "
            + "p99CommitMs=%.3f%n",
            mode, count, seconds, rate, commitNs.size(),
            percentileMs(commitNs, 0.50),
            percentileMs(commitNs, 0.95),
            percentileMs(commitNs, 0.99)
        );
    }

    private static double percentileMs(
            List<Long> sortedNs, double quantile) {
        if (sortedNs.isEmpty()) return Double.NaN;

        int index = Math.max(0,
            (int) Math.ceil(quantile * sortedNs.size()) - 1);
        return sortedNs.get(index) / 1_000_000.0;
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env " + key);
        }
        return value;
    }

    private static void usage() {
        System.out.println(
            "PerfWindowBatchLab send runId count batch "
            + "payloadChars producerWindowBytes");
        System.out.println(
            "PerfWindowBatchLab recv runId maxCount batch "
            + "consumerWindowBytes workMs");
    }
}
~~~

### 7.4. Interpreting the Printed Metrics

- `rate` is **committed messages in this process divided by elapsed time**, not whole-broker maximum throughput.
- `p50/p95/p99CommitMs` are **percentiles of `commit()` call duration**, not per-message end-to-end p99 latency. A 100-message transaction contributes **one commit sample**, not 100 latency samples.
- `commits` is the number of committed batches; if `batch=500` and `count=500`, there is only **one latency sample**, so p99 is statistically meaningless.
- `receive(500)==null` only means no matching message arrived within 500 ms, not that the queue is empty. Serious runs need a barrier, warm-up, and expected count.
- Two competing receivers are not guaranteed an even split; each logs its own `committed`. Sum across all receivers after completion.
- `JMSContext.close()` does not substitute for commit: forgetting to commit the remainder can cause rollback/redelivery and invalid benchmark numbers.
- The lab uses ASCII `TextMessage` for simplicity; production decisions should generate payloads matching production size distributions.

## 8. Experiment A: Batch Size and Commit Cost

Keep windows identical; use a fresh runId and clean queue per run:

| Run | Producer Batch | Consumer Batch | Consumer Window | Payload | Work |
|---|---:|---:|---:|---:|---:|
| A1 | 1 | 1 | 1 MiB | 1 KiB | 0 ms |
| A2 | 10 | 10 | 1 MiB | 1 KiB | 0 ms |
| A3 | 50 | 50 | 1 MiB | 1 KiB | 0 ms |
| A4 | 200 | 200 | 1 MiB | 1 KiB | 0 ms |

Example A2 run:

~~~text
PerfWindowBatchLab send A2 2000 10 1024 262144
PerfWindowBatchLab recv A2 2000 10 1048576 0
~~~

**Hypotheses to verify, not pre-measured results:**

- Batch 1 creates many round trips/sync points and typically has high overhead for small persistent messages.
- Batch 10–50 can cut commit overhead and raise throughput.
- Batch 200 may yield little extra gain if journal/DB/network or process memory is already saturated; early messages in the batch wait longer and rollback scope expands.
- If consumers take 20–100 ms/message, a large batch holds transactions open for seconds; business completion p99 can worsen even if commit throughput rises.

**Do not change** `journal-sync-transactional`, `persistence-enabled`, security, delivery mode, or connection count across A1–A4; changing durability makes throughput comparisons unfair.

## 9. Experiment B: Window Size and Two-Worker Fairness

### 9.1. Comparing Consumer Windows at Constant Batch

| Run | Artemis `consumerWindowSize` | Consumer Batch | Purpose |
|---|---:|---:|---|
| B1 | 0 | 1 | No buffering, prioritize fairness |
| B2 | 65536 | 1 | Small buffer comparison at same batch |
| B3 | 262144 | 1 | Medium buffer |
| B4 | 1048576 | 1 | 1 MiB window |
| B5 | -1 | 1 | **Disposable lab only**: memory/fairness when unbounded |

Test B1–B5 at `batch=1` to **change only one variable**. You can then repeat B2–B4 at `batch=10` to inspect batch/window interaction; never compare B1 batch=1 with B4 batch=10 and attribute the difference purely to the window.

### 9.2. Using Slow and Fast Processes

1. Start slow worker: `PerfWindowBatchLab recv FAIR01 200 1 1048576 20`.
2. Start fast worker: `PerfWindowBatchLab recv FAIR01 200 1 1048576 0`.
3. Once both consumers are registered, send: `PerfWindowBatchLab send FAIR01 200 10 1024 262144`.
4. Record committed count per PID, queue delivering count, oldest age, and completion time.
5. Repeat with a new runId `FAIR02`, lowering both windows to 65536 or 0; keep batch=1, worker count, size, and workload unchanged.

**Hypothesis:** a smaller window limits how many messages the slow worker hoards in its buffer, letting the fast worker receive more work. However, do not expect an exact **50/50** split: fair distribution will lean toward the fast worker depending on broker dispatch, connect timing, and service time.

**Demo limitation:** The `receive` worker has a 500 ms timeout and may exit before the producer starts if launched too early. In serious benchmarks, use a start barrier/signal and sufficient timeout; never treat the demo's timeout exit as proof of no backlog.

### 9.3. Why You Should Not Use Consumer Window `-1` in Production

If consumers take 25 ms/message, growing the buffer from 1 MiB to unbounded **does not make the warehouse API faster**. It only lets clients hoard more messages, increases RAM/GC pressure, and starves other workers. With large messages or stop-the-world GC, OOM risk and p99 spikes rise sharply. B5 is strictly a memory-monitored, message-bounded experiment.

## 10. Experiment C: Producer Credits and Backpressure

Hold consumer window at 256 KiB, send batch 10, payload 1 KiB, and vary:

| Run | `producerWindowBytes` | Rationale |
|---|---:|---|
| C1 | 65536 (64 KiB) | Less in-flight data, potentially more credit requests |
| C2 | 262144 (256 KiB) | Midpoint |
| C3 | 1048576 (1 MiB) | Wider window, potentially fewer credit waits |

On local networks with ample broker headroom, differences may be small. When the target address is paging, `BLOCK` policy triggers, or RTT is high, credit effects become visible. Measure `send()`/`commit()` latency, producer blocked time, queue age, broker address-full state, and memory separately.

**Do not confuse:** `producerWindowSize=64 KiB` does not cap the queue at 64 KiB, nor does it replace broker `max-size-bytes`. Never disable producer flow control just to "hit benchmark targets."

## 11. Failure Injection: Batches and Windows Must Be Verified Under Faults

### 11.1. Consumer Crash After Processing 49/50 Messages

A consumer with `batch=50` writes 49 messages to the DB but crashes before calling JMS commit:

1. The broker still considers those deliveries **unACKed** and can redeliver them.
2. Committed DB side effects do not automatically roll back with JMS.
3. Without unique business keys/idempotency, side effects can repeat.
4. Maximum replayed messages per uncommitted transaction can become very large if batches are huge.
5. Enforce idempotency on `(consumerGroup, eventId)`, version checks, and appropriate DLQ/redelivery policies.

### 11.2. Indeterminate Producer Commit Outcome

A sender publishes 100 messages in a transaction; the broker receives and commits, but the reply is lost. The client throws an exception; retrying with new eventIds creates duplicate business messages. Therefore:

- Preserve the **same `eventId`** across retries for the same command.
- Use a transactional outbox or appropriate duplicate detection to reduce producer duplicates.
- Make consumers idempotent because broker dedup does not provide DB exactly-once.
- Track which batches are **client-confirmed** and which are indeterminate.

### 11.3. Small Window + Large Batch Causing Credit Stalls or Timeouts

If a consumer waits for 100 deliveries before committing while the window prevents dispatching that many without ACKs, it can stall at receive timeout. Classic supports prefetch extension depending on policy; with Artemis window 0, avoid large batches in the lab. Never rely on unverified assumptions about exceeding prefetch/window.

For production batching, enforce **count + bytes + time caps**, commit remainders on idle, and keep all operations on the thread owning the session.

### 11.4. Prefetch Does Not Guarantee Business FIFO

Consumer A prefetches messages 11–20 and crashes; B may already commit later messages while 11–20 are redelivered. Use sequence numbers/grouping and idempotency to protect business ordering. Prefetch=1 or window=0 only limits in-flight counts; **it does not provide exactly-once or strict FIFO** across multiple consumers and failover.

## 12. Diagnostics: Do Not Confuse Queue Bottlenecks with Window Bottlenecks

| Symptom | Suspect | How to Measure | Change to Test |
|---|---|---|---|
| Fast worker idle while slow worker holds backlog | High prefetch/consumer window | Per-consumer delivering count, client buffers | Lower Classic prefetch / Artemis window |
| Low rate under high RTT with idle CPU | Window too small, too many round trips | RTT, receive wait p95/p99 | Increase window incrementally |
| Client JVM heap/GC rising | Overly large window/prefetch, message objects | Heap/GC profiling, in-flight | Lower window/prefetch |
| Commit p99 spikes | Journal/DB sync or batch size | Commit histogram, disk latency, batch bytes | Smaller batch, check store bottleneck |
| Producer send blocks | Out of credits or broker `BLOCK` | Address-full state, credit waits, paging | Distinguish producer window vs address quota |
| Final consumer batch not ACKed | Forgot to commit remainder | Ready/delivering counts, transaction logs | Final flush, idle/timeout commit |
| Rate looks high yet queue never shrinks | Measured receive without commit | Broker acknowledged count, redeliveries | Fix transacted benchmark |
| Crash triggers massive redeliveries | Consumer transaction too large | Delivery count, commit frequency | Reduce batch, add idempotency |
| Classic setting has no effect | Wrong provider, consumer already created/pooled | Factory config, client protocol | Recreate consumer, use right option |
| Artemis default window has no effect | Explicit client override, conflicting wildcard | Effective client factory, broker config | Align default/override |
| Throughput flat despite larger batch | DB/API/CPU is the true bottleneck | Downstream p99, CPU, queue age | Optimize downstream/capacity |
| Bad business latency despite high msg/s | Batch holds messages too long | End-to-end event age, batch duration | Lower time cap, batch size |

### 12.1. Minimum Metrics

**Producer:** send/commit rate, p50/p95/p99 commit duration, message size distribution, batch count/bytes, blocked time, retries/unknown outcomes.

**Broker:** ready/delivering queue counts, ACK/redelivery, address memory, paging, journal/DB flush latency, disk usage, consumer count, oldest message age.

**Consumer:** messages committed/s, processing duration, pending/unacked, commit frequency, client heap/GC, redelivery/DLQ, duplicate count.

**End-to-end:** `eventId`, producer commit timestamp, DB business commit timestamp, and elapsed time. Use a monotonic clock for single-process durations; across hosts, synchronize clocks.

### 12.2. Reliable Benchmark Procedure

1. Set explicit SLOs: e.g., throughput ≥ 2,000 msg/s, business p99 ≤ 300 ms, heap ≤ 512 MiB, rollback exposure ≤ 20 messages.
2. Document broker/client/JDK/protocol, payload distribution, persistence, transactions/ACK, journal/DB backend, TLS, queue count, concurrency, and RTT.
3. Warm up before each run; keep lab queues clean, never purge user data. Use distinct runIds.
4. Change one variable **at a time**: window/prefetch, then batch, then producer window. Only then test interactions.
5. Run enough transactions for meaningful p99; repeat runs and report variance instead of cherry-picking the fastest outlier.
6. Compare **messages actually committed and ACKed**, not mere send/receive calls.
7. Run failure injection in a disposable environment for top candidates; verify recovery/duplicates.
8. Select the configuration meeting SLOs with headroom and a revert runbook, not maximum throughput at all costs.

## 13. Initial Starting Points by Workload

| Workload | Classic Queue Prefetch | Artemis Consumer Window | Consumer Batch | Priority |
|---|---:|---:|---:|---|
| Slow consumers, many replicas | 1–10 | 0, 64 KiB | 1, 5 | Fairness, minimize buffer hoarding |
| Fast consumers, small messages | 100, 1000 | 256 KiB, 1 MiB | 10, 50 | Throughput / commit overhead |
| Large messages 64 KiB–1 MiB | 1–10 | 64–256 KiB | 1–10 | Memory/GC, large-message path |
| Sensitive side effects | 1, 10 | 0, 64 KiB | 1, 5 | Rollback risk, idempotency |
| High RTT, idle CPU | 10, 100 | 256 KiB, 1 MiB | 10, 50 | Round trips vs in-flight |
| Producer frequently hits `BLOCK` | Does not directly solve | Evaluate consumer independently; producer window 64–256 KiB | Per SLO | Backpressure/credits |

These are **starting points for designing tests**, not benchmark results or absolute production recommendations.

### Spring JMS Caveats

- With Classic, configure prefetch on **`ActiveMQConnectionFactory`/destination options**, not a portable `@JmsListener` attribute.
- With Artemis Core, configure `consumerWindowSize` on ConnectionFactory/URL; do not copy Classic `queuePrefetch`.
- `sessionTransacted=true` on listener containers generally manages **one transaction per listener invocation**—it does **not** automatically bundle 50 callbacks into one JMS transaction just because prefetch=50.
- True consumer batching requires a transacted consumer loop/session you manage yourself or a batch-capable framework with verified semantics; never call `commit()` on a JMS Session owned by container callbacks.
- Changing Spring listener concurrency simultaneously changes consumer count and total buffering, so treat it as a separate benchmark variable.

## 14. Self-Check Questions

1. Are Classic queue prefetch=100 and Artemis consumerWindowSize=100 equivalent? **No**: message count vs bytes.
2. When Artemis `consumerWindowSize=0`, should you test batch 1 or 100 first? **1**, avoiding complex credit/ACK dependencies.
3. Does `producerWindowSize=256 KiB` cap queue storage at 256 KiB? **No**, it caps send credits.
4. Does `confirmationWindowSize=256 KiB` force a commit every 256 KiB? **No**, it is a confirmation/reattachment buffer.
5. Why can batch 200 raise throughput while hurting business p99? Early messages wait for the entire batch before commit.
6. A consumer wrote 49/50 messages to the DB then crashed before JMS commit. Which messages can the broker redeliver? **All unACKed deliveries in the transaction**.
7. A producer loses a commit reply; should it resend the same command with a new `eventId`? **No**, outcome is indeterminate and requires dedup/outbox.
8. Fast worker B sits idle while slow A holds a large buffer: what should you try adjusting? **Lower prefetch/window and measure fairness**.
9. Does increasing prefetch in Spring `@JmsListener` automatically batch JMS transactions? **No**.
10. Why is a benchmark counting receives without commits wrong? The queue stays pending and ACKs/transactions are incomplete.
11. Does prefetch=1 guarantee strict FIFO across multiple workers/failover? **No**.
12. To compare 64 KiB and 1 MiB windows, what must be held constant? **Payload, batch, concurrency, ACK, storage, network, producer rate, and load duration**.

## 15. Official Documentation and Conclusion

- [ActiveMQ Classic — What is the Prefetch Limit For?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): prefetch as message count, prefetch 0/1, destination options, and fairness.
- [ActiveMQ Classic — Performance Tuning](https://activemq.apache.org/components/classic/documentation/performance-tuning): prefetch and optimized acknowledgment; verify defaults/thresholds against your release.
- [ActiveMQ Classic — Per-Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): `usePrefetchExtension` and transaction interactions.
- [Apache ActiveMQ Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): byte-based `consumerWindowSize`, producer credits, and rate limits.
- [Apache ActiveMQ Artemis — Performance Tuning](https://artemis.apache.org/components/artemis/documentation/latest/perf-tuning.html): batched sends/ACKs in JMS transactions, journal/performance trade-offs.
- [Apache ActiveMQ Artemis — Client Reconnection](https://artemis.apache.org/components/artemis/documentation/latest/client-reconnection.html): `confirmationWindowSize` and reattachment.
- [Apache ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): `default-consumer-window-size`.
- [Apache ActiveMQ Artemis — Message Grouping](https://artemis.apache.org/components/artemis/documentation/latest/message-grouping.html): protecting per-group ordering across multiple consumers.

**Conclusion:** **Classic prefetch** bounds **how many messages** can be pre-dispatched per consumer; **Artemis Core `consumerWindowSize`** bounds buffered **bytes**, `producerWindowSize` bounds send credits, and `confirmationWindowSize` handles command confirmations/reattachment. **Transaction batch size** is controlled by the application via sends/receives between `commit()` calls, governing round trips, latency, and rollback/redelivery risk. Tune via controlled measurements of **throughput, p99, fairness, memory, and duplicates/recovery**, never by raising parameters blindly.
