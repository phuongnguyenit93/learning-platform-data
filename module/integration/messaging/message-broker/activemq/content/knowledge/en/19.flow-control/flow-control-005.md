# Artemis Core Client `consumerWindowSize`, `producerWindowSize`, and Credit Mechanics

> **Chapter:** Flow Control  
> **Scope:** Apache ActiveMQ **Artemis 2.57.x**, **Core** protocol with Java/JMS (`jakarta.jms`). This lesson focuses on windows/credits between the Artemis broker and Core client, without diving deep again into acknowledgments, transactions, paging, or DLQs. ActiveMQ Classic/OpenWire and AMQP have different flow control mechanisms; do not directly apply these credit rules to infer their behavior.

## 1. Two Data Transfer Directions, Two Different Credit Budgets

In an asynchronous queue flow, backlogs can accumulate on the broker, or sit inside client buffers. If a slow consumer has pre-received hundreds of messages into its buffer, a faster consumer **cannot immediately grab** those messages even though the broker still has capacity. In the reverse direction, a producer may send faster than the broker can store/process; without a throttling mechanism, network and server buffers grow without bound.

Artemis Core handles both scenarios using **byte-based credits**:

```text
                 CONSUMER FLOW (broker -> client)
      broker queue  ──── messages (consume credit) ────▶ [client buffer] -> receive()
                    ◀── replenish consumer credit ────
                       consumerWindowSize

                 PRODUCER FLOW (client -> broker)
      producer      ──── messages (consume credit) ────▶ broker address/queue
                    ◀── grant more producer credit ────
                       producerWindowSize
```

| Property | Regulated Direction | Scope | Question Answered |
|---|---|---|---|
| `consumerWindowSize` | **Broker → consumer** | Buffer/credit per Core consumer | How many **bytes** may the broker pre-push to a consumer? |
| `producerWindowSize` | **Producer → broker** | Core producer credit per address | How many **bytes** may the producer send before requesting more credit? |
| `max-size-bytes` + `address-full-policy` | Broker controls **address** resources | All queues/bindings on the address | When the address is full, how does the broker **PAGE/BLOCK/FAIL/DROP**? |

**Do not confuse units:** windows are in **bytes**, not message counts, delivery counts, or milliseconds. A 2 KiB payload does not necessarily consume exactly 2,048 bytes of credit because of headers/encoding and implementation accounting. Nor is a window a hard cap on total client heap or total broker memory.

## 2. Consumer Credit: Why Can the Broker Deliver Before Java Calls `receive`?

### 2.1. Credit Lifecycle

A Core consumer holds a credit budget. When the consumer is eligible to receive, the broker dispatches messages up to its remaining credit; the client places them into a **buffer** for `receive()` or a `MessageListener` to consume when ready. As the client consumes/processes data and frees buffer space, it replenishes credit so the broker can continue pushing messages.

```text
Time               Hypothetical Credit   Action
-----------------------------------------------------------------------
t0                 64 KiB                client registers consumer
t1                 48 KiB                broker delivers ~16 KiB of data
t2                 16 KiB                broker delivers ~32 KiB more
t3                 nearly empty          client temporarily receives no more
t4                 rises again           Java reads data, client grants credit
t5                 dispatch allowed      broker resumes sending
```

This is a **conceptual diagram**, not an exact per-packet formula. Artemis can batch credit requests, handle large messages, and apply optimization thresholds to avoid a network round trip for every message. Key distinction: **credit controls dispatching into the client buffer**, while **commit/ACK controls when the broker considers a message processed**. These two concepts are not identical.

### 2.2. Three Modes of `consumerWindowSize`

| Value | Behavior | When to Use |
|---|---|---|
| `-1` | Unbounded prefetch buffer via window | Consider only for very fast consumers with controlled messages/traffic; risks heap exhaustion |
| `0` | No prefetching into consumer buffer; fetches messages on demand | Slow consumers, multiple competing consumers, minimizing client-held messages |
| `> 0` | Grants a byte window with bounded prefetch | Usually balances throughput, heap, and fairness |

**The Artemis Core 2.57.0 default is 1,048,576 bytes (1 MiB)** unless overridden by `default-consumer-window-size` on the address or configured explicitly on the client. There is no single universally optimal window: a few-hundred-byte message, a 64 KiB payload, and a consumer making 200 ms HTTP calls have very different profiles.

`consumerWindowSize=0` **does not mean there can never be an in-flight message**. It prevents *pre-buffering batches of messages in the client buffer*; a message can still be dispatched and actively handled by `receive()`/listener. If a transaction has not committed or the client drops its connection, the broker must still handle redelivery per policy.

### 2.3. Example of Two Competing Consumers: One Fast, One Slow

Suppose queue `lab.flow.share` has two consumers:

- **Fast** processes each message very quickly.
- **Slow** takes 120 ms per message due to simulated work.

With a 1 MiB window, the broker can prefetch a sizable batch into Slow's buffer before it can finish them. Fast may sit idle while Slow holds a **dispatched** backlog. With `consumerWindowSize=0`, Slow does not hoard messages ahead of time; undelivered messages stay on the broker so Fast can pick them up.

| Metric | Large Window | Window 0 |
|---|---|---|
| Throughput with **one fast consumer** | Usually higher due to fewer round trips | Can be lower due to on-demand fetching |
| Competing consumers at different speeds | Skewed distribution possible; slow client hoards backlog | Usually fairer relative to processing capacity |
| Client memory | Scales with consumer count, window size, and metadata | Eliminates prefetch buffer; does not remove other memory |
| Messages delivering but unACKed | Can be high due to prefetch/transactions | Usually lower |

**Distribution is not guaranteed to be 50/50.** With consumers running at different speeds, the goal is usually **to avoid leaving fast consumers idle while messages sit pre-dispatched to slow ones**, not to force identical counts per consumer. Benchmark on real workloads from there.

## 3. Producer Credit: When Are Sends Throttled?

A Core producer consumes **byte credits** when sending messages to an address. When running low, the client requests more; the broker allocates credit based on address settings and available resources. When insufficient credit is granted, the `send` call may **wait** until more credit arrives.

```text
Producer                  Broker (address lab.flow.block)
   | -- request credits --> |
   | <-- grant credits ---- |
   | -- SEND bytes -------> |  address uses more memory
   | -- SEND bytes -------> |  address nears max-size-bytes
   | -- request credits --> |
   |    (no more granted when address is full + BLOCK)
   | [producer waits]       |  consumers have not freed space
   |                        |
   |           consumer ACK -> address gains headroom
   | <-- grant credits ---- |
   | -- resume SEND ------> |
```

### 3.1. Default and Valid Values

Artemis 2.57.0 sets `ActiveMQClient.DEFAULT_PRODUCER_WINDOW_SIZE = 65536` (**64 KiB**). This can be set via URI `producerWindowSize` or `ServerLocator.setProducerWindowSize(...)`:

| Value | Meaning |
|---|---|
| `-1` | Disables window-based producer flow control; risks clients pushing too fast, never use to "fix" broker congestion |
| `> 0` | Credit byte size requested for the producer; regulates data in transit/waiting on the connection |
| `0` | **Invalid value** for `setProducerWindowSize`; do not extrapolate from `consumerWindowSize=0` |

A smaller window causes more frequent credit requests, raising coordination overhead and potentially lowering throughput. A larger window cuts some round trips but increases how much data **may already be authorized for sending** before the broker stops granting credits. Do not use it as an absolute cap on messages stored on disk.

### 3.2. `address-full-policy=BLOCK` Is Required to Observe True Blocking

In the **lab Artemis broker's** `broker.xml`, configure a policy for one specific address:

```xml
<!-- Fragment inside existing <address-settings>. -->
<address-setting match="lab.flow.block">
    <max-size-bytes>65536</max-size-bytes>
    <address-full-policy>BLOCK</address-full-policy>
</address-setting>
```

And an explicit ANYCAST queue inside `<addresses>`:

```xml
<address name="lab.flow.block">
    <anycast>
        <queue name="lab.flow.block"/>
    </anycast>
</address>
```

In this example, when the broker sees the address hit its 64 KiB limit and can no longer grant credits, the producer can be **blocked**. Once consumers process/ACK messages, the address frees resources and the broker grants credits so the producer can resume.

**Address-full policies are a separate mechanism:** `PAGE` lets the broker push messages to the paging store rather than actively blocking at the memory threshold; `FAIL` returns errors; `DROP` discards messages. Older documentation may describe different defaults. For tests, **set `BLOCK` explicitly** rather than guessing defaults; check the effective configuration of your deployed version.

#### Credit Is Not a Hard Fence Guaranteeing `AddressSize ≤ max-size-bytes`

Because credits are granted **per producer**, concurrent producers may already hold granted credits and send simultaneously just as the address hits its threshold. Artemis documentation notes an approximate overshoot depending on:

```text
number of producers on address × producerWindowSize
```

For example, four producers with 16 KiB windows can allow authorized data to exceed the threshold by tens of KiB at certain moments. This is a **situational estimate**, not an always-exact formula or value guarantee; message sizes, credit grant timing, and resource accounting also matter.

When a hard limit is required, use dedicated policies and safeguards; never treat window credits as a security quota. The broker also assumes Core clients honor credits; a non-compliant client can impose unexpected load.

## 4. Configuring the Core Client: URI, JNDI, and API

Both properties are configured **on the client side**, never inside `<acceptor>` in `broker.xml`. Configure the factory **before** creating connections/sessions/consumers so new consumers and producers inherit the intended settings.

### 4.1. Java/JMS — Direct URI Configuration

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

String brokerUri = "tcp://127.0.0.1:61616"
        + "?consumerWindowSize=0"
        + "&producerWindowSize=16384";

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory(brokerUri);
try {
    // Create JMSContext/JMSProducer/JMSConsumer from factory here.
} finally {
    factory.close();
}
```

Use only the **Artemis Core** factory. ActiveMQ Classic OpenWire clients and AMQP JMS providers have different flow control mechanisms. `consumerWindowSize`/`producerWindowSize` are not options attached to individual `Queue` objects.

### 4.2. JNDI Configuration in a Java SE Application

```properties
java.naming.factory.initial=org.apache.activemq.artemis.jndi.ActiveMQInitialContextFactory
connectionFactory.FlowCF=tcp://127.0.0.1:61616?consumerWindowSize=0&producerWindowSize=16384
queue.flowShare=lab.flow.share
queue.flowBlock=lab.flow.block
```

The application looks up `context.lookup("FlowCF")` to get the factory, then `context.lookup("flowShare")` or `flowBlock`. In Java `.properties`, `&` on the same line is **part of the URI value**; if writing the URI inside an XML attribute, encode it as `&amp;`.

### 4.3. Pure Core API

With an already created `org.apache.activemq.artemis.api.core.client.ServerLocator`:

```java
// Set before createSessionFactory/createSession.
locator.setConsumerWindowSize(0);
locator.setProducerWindowSize(16 * 1024);
```

`ServerLocator` configures Core session factories; it does not create a `jakarta.jms.JMSContext` from these setters alone. In JMS applications, prefer URI/`ActiveMQConnectionFactory` to avoid mixing Core and JMS APIs unnecessarily.

### 4.4. Broker-Side Default Override for Core Consumers

Artemis supports a per-**address** default if a Core consumer **does not** declare a window:

```xml
<!-- Fragment inside <address-settings>. -->
<address-setting match="lab.flow.share">
    <default-consumer-window-size>65536</default-consumer-window-size>
</address-setting>
```

This is a **default applied by the broker when the client does not specify one explicitly**; it does not override an explicit `consumerWindowSize=0` in the URI. Do not confuse `default-consumer-window-size` with a broker-side `producerWindowSize`: producer windows in this lesson are configured on the Core client.

## 5. Four Mechanisms Often Confused with Window Credits

| Mechanism | Unit | Effect | Do Not Infer |
|---|---|---|---|
| `consumerWindowSize` | Bytes | Limits prefetch into Core consumer buffer | Does not control ACK/commit |
| `producerWindowSize` | Bytes | Limits credit requests/in-flight before requesting more | Does not replace broker `max-size` |
| `consumerMaxRate` / `producerMaxRate` | Messages/sec | Client-side rate limiting | Does not directly bound buffer bytes; defaults to `-1` (disabled) |
| `confirmationWindowSize` | Bytes | Command buffer for Core client replay/confirmation on reconnect/failover | Not the producer credit window |
| `blockOnDurableSend` | Boolean | Whether to wait for broker confirmation on durable sends | Does not replace credit-granting policy |
| `callTimeout` | Milliseconds | Timeout for blocking Core calls per API contract | Does not guarantee breaking a credit-waiting producer in every scenario |
| `max-size-bytes` + `address-full-policy` | Bytes + policy | Chooses action when address is full | Does not determine consumer prefetch volume |

**Operational note:** if a producer thread is waiting for credits, increasing `callTimeout` may not help; if sends wait on durable ACKs, increasing `producerWindowSize` may not cut journal latency. Always identify whether the slowdown is **credit, broker memory/paging, network, or durability** before tuning.

**AMQP difference:** AMQP link credits are counted in **number of messages** (alongside broker limits), whereas Core producer credits here are counted in **bytes**. Do not pass `producerWindowSize` to Qpid JMS expecting the same semantics.

## 6. Lab A: Fast and Slow Consumers Competing on One Queue

Goal: compare `consumerWindowSize=1048576` and `consumerWindowSize=0` while keeping producer, payload, broker, and processing speed constant. Do not set `address-full-policy=BLOCK` on this queue, so producer throttling does not obscure consumer distribution.

**Lab broker:** declare a dedicated `lab.flow.share` queue:

```xml
<!-- Inside existing <addresses>. -->
<address name="lab.flow.share">
    <anycast>
        <queue name="lab.flow.share"/>
    </anycast>
</address>
```

You can use a separate `address-full-policy=PAGE` with a sufficiently large `max-size-bytes`, yet **do not** use the `lab.flow.block` namespace/queue for the consumer comparison. Ensure the app has send/consume permissions and no other competing consumers exist.

### 6.1. Dependency and Java Code

JDK 17, using the Artemis Jakarta client:

```xml
<!-- Fragment inside <dependencies> of pom.xml. -->
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

**`ConsumerWindowLab.java`** — one queue, two independent workers, each with its own **`JMSContext`/Session**:

```java
import jakarta.jms.BytesMessage;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConsumerWindowLab {
    private static final String QUEUE = "lab.flow.share";
    private static final int TOTAL = 240;

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }

    private static int work(ConnectionFactory cf, String user, String pass,
                            String runId, int workMs, String label,
                            CountDownLatch ready, AtomicInteger finished)
                            throws Exception {
        // Never share a JMSContext across two threads.
        try (JMSContext ctx = cf.createContext(
                user, pass, JMSContext.SESSION_TRANSACTED)) {
            String selector = "labRunId = '" + runId + "'";
            JMSConsumer consumer = ctx.createConsumer(ctx.createQueue(QUEUE), selector);
            ctx.start();
            ready.countDown();

            int local = 0;
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(40);
            while (System.nanoTime() < deadline && finished.get() < TOTAL) {
                Message msg = consumer.receive(300);
                if (msg == null) {
                    continue;
                }
                if (workMs > 0) {
                    Thread.sleep(workMs);
                }
                ctx.commit(); // count as processed only after successful commit
                finished.incrementAndGet();
                local++;
            }
            System.out.println(label + " committed=" + local);
            return local;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: ConsumerWindowLab <consumerWindowSize>");
        }
        int window = Integer.parseInt(args[0]);
        if (window < -1) {
            throw new IllegalArgumentException("Invalid window");
        }
        String user = requireEnv("BROKER_USER");
        String pass = requireEnv("BROKER_PASSWORD");
        String runId = UUID.randomUUID().toString();

        String url = "tcp://127.0.0.1:61616?consumerWindowSize=" + window
                     + "&producerWindowSize=16384";
        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(url);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        AtomicInteger finished = new AtomicInteger();
        CountDownLatch ready = new CountDownLatch(2);
        long start = System.nanoTime();
        try {
            Future<Integer> slow = pool.submit(() ->
                work(factory, user, pass, runId, 120, "slow", ready, finished));
            Future<Integer> fast = pool.submit(() ->
                work(factory, user, pass, runId, 0, "fast", ready, finished));

            if (!ready.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Consumers not ready");
            }
            // Wait for both to register before sending to reduce startup skew.
            try (JMSContext sender = factory.createContext(user, pass)) {
                JMSProducer producer = sender.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);
                Queue destination = sender.createQueue(QUEUE);
                byte[] payload = new byte[2048];
                for (int i = 0; i < TOTAL; i++) {
                    BytesMessage m = sender.createBytesMessage();
                    m.writeBytes(payload);
                    m.setStringProperty("labRunId", runId);
                    producer.send(destination, m);
                }
            }

            int slowCount = slow.get(50, TimeUnit.SECONDS);
            int fastCount = fast.get(50, TimeUnit.SECONDS);
            long ms = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start);
            System.out.printf(
                "window=%d fast=%d slow=%d committed=%d/%d elapsedMs=%d%n",
                window, fastCount, slowCount, finished.get(), TOTAL, ms);
        } finally {
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
            factory.close();
        }
    }
}
```

**How to Test:**

1. On an empty lab queue, run `ConsumerWindowLab 1048576`; record `fast/slow`, completion time, and **delivering** count via management.
2. With a **fresh data run**, run `ConsumerWindowLab 0` on the same broker, JDK, payload, and consumer count; record the same metrics.
3. If messages remain from an interrupted previous run, **never purge business queues**; use a dedicated lab queue and clean up per approved procedures. The program tags `labRunId` to distinguish runs.

**Expected behavior, not observed output:** with window 0, Fast generally takes a larger share of work and completion latency drops when Slow is genuinely slow; with a 1 MiB window, Slow can hoard pre-dispatched messages. Outcomes depend on scheduling, dispatch timing, broker speed, and policies. Do not assert `fastCount > slowCount` as a mandatory protocol rule.

**Resource note:** the test spawns two tasks and sends 240 messages from one factory. `JMSContext` is not shared across tasks; the factory can create multiple contexts. If a timeout exits before all messages are processed, uncommitted transactions are handled by the broker when context/connection closes; inspect the queue before the next run.

## 7. Lab B: Producer Waiting for Credit When Address Is Full

Goal: with a finite `producerWindowSize` and `address-full-policy=BLOCK`, demonstrate that the producer **is throttled because the broker stops granting credits** when no consumer drains messages.

### 7.1. Broker Preparation

Apply `lab.flow.block` from Section 3.2 with `max-size-bytes=65536`, `BLOCK`, and the matching ANYCAST queue. Ensure no consumers are running. Verify effective settings via management/broker logs; `max-size-bytes` is **broker-accounted byte usage**, not stopping at exactly 16 messages of 4 KiB.

### 7.2. Illustrative Producer

```java
import jakarta.jms.BytesMessage;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.concurrent.TimeUnit;

public final class ProducerWindowLab {
    public static void main(String[] args) {
        String user = System.getenv("BROKER_USER");
        String pass = System.getenv("BROKER_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalArgumentException("Missing broker credentials");
        }
        int producerWindow = args.length == 0 ? 16384
            : Integer.parseInt(args[0]);
        if (producerWindow == 0 || producerWindow < -1) {
            throw new IllegalArgumentException("Use -1 or a positive window");
        }

        String uri = "tcp://127.0.0.1:61616?producerWindowSize="
                     + producerWindow;
        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(uri);
        try {
            try (JMSContext ctx = factory.createContext(user, pass)) {
                JMSProducer producer = ctx.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);
                Queue destination = ctx.createQueue("lab.flow.block");
                byte[] body = new byte[4096];
                for (int i = 1; i <= 1000; i++) {
                    BytesMessage message = ctx.createBytesMessage();
                    message.writeBytes(body);
                    long before = System.nanoTime();
                    producer.send(destination, message);
                    long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - before);
                    System.out.printf("sent=%d sendMs=%d%n", i, elapsedMs);
                }
            }
        } finally {
            factory.close();
        }
    }
}
```

Run in an **isolated lab** using a **process/terminal timeout** (such as `timeout` on Linux), because with `BLOCK` and no consumers, a `send()` **can wait indefinitely**. If the external timeout triggers, treat it as **evidence to combine with metrics**, rather than claiming the last message was lost or never received by the broker. Do not rely on thread interruption or `Future.get(timeout)` as a safe send-cancellation mechanism.

Repeat with **`producerWindowSize=8192`** and **`65536`**, on a lab queue returned to empty with the same policy. Observe send rate, where the producer starts blocking, `addressSize`, `messageCount`, paging state, and I/O metrics. A larger window can let more bytes be sent before waiting; there is **no guarantee** a specific Nth message will be the one that blocks. Then start a consumer to ACK messages and observe the producer resume as the broker grants more credits. If you do not know what else is in the queue, **never** purge arbitrarily.

## 8. Measuring and Diagnosing: Out of Credits or Broker Bottleneck?

| Symptom | Signal to Inspect | Action |
|---|---|---|
| Fast consumer, yet `receive()` often waits on network | Window too small/0, high RTT, no client prefetch | Try 64 KiB → 1 MiB; measure throughput and heap |
| Multiple consumers, one slow worker holds backlog | High queue `deliveringCount`, large client buffer, slow worker | Try window 0 or small; evaluate fairness |
| Consumer heap grows when producer sends fast | Unbounded `-1` client prefetch or too many consumers | Reduce window and bound concurrency/payloads |
| Producer `send()` stalls on a full address | `addressSize` near `max-size-bytes`, `BLOCK` policy, no consumer ACKs | Add consumers, drain backlog, review policy/storage |
| Fast producer, heavy broker paging | `PAGE` address policy, low consume rate | Optimize consumer throughput and storage; do not just enlarge windows |
| Slow sends even when address is not full | Journal fsync, network RTT, `blockOnDurableSend`, tiny credits | Measure latency per layer; tune windows without sacrificing durability |
| Changing window produces no change | Old connections still active, wrong provider/protocol, config not loaded | Recreate factory/connections, verify Core URI, inspect broker metrics |
| Raising `producerWindowSize` pushes address past memory limit | Multiple producers holding outstanding credits | Lower window/concurrency; never treat window as a hard quota |

**Metrics to collect over the same time window:** `AddressControl.addressSize`, queue `messageCount` and `deliveringCount`, `consumerCount`, producer/connection count, messages sent/received per second, p95/p99 `send` latency, p95 `receive` latency, client heap/GC, and paging/disk I/O. Note that `messageCount` can **include messages currently delivering**; never use `messageCount - deliveringCount` as a universal backlog formula across every version/topology without checking semantics.

### Controlled Benchmark Plan

| Parameter | Run A | Run B | Run C |
|---|---:|---:|---:|
| `consumerWindowSize` | 0 | 65536 | 1048576 |
| `producerWindowSize` | 16384 | 16384 | 16384 |
| Consumers | 2 (one fast, one slow) | 2 | 2 |
| Payload / total messages | 2 KiB / 240 | Unchanged | Unchanged |
| Broker address policy | No `BLOCK` | Unchanged | Unchanged |

Measure **total processing time, commit-count skew between fast/slow, client heap, and delivering count**. Then hold consumer window constant and vary only `producerWindowSize` in Experiment B. **Never change both windows simultaneously** when trying to isolate cause and effect.

## 9. False Conclusions to Avoid

1. **"With `consumerWindowSize=0`, the consumer receives no messages."** False: it still receives on demand, just without pre-buffering multiple messages.
2. **"A 1 MiB window means the broker delivers at most 1 MiB system-wide."** False: that size applies **per consumer** (subject to conditions and overhead).
3. **"`producerWindowSize` is queue size or disk quota."** False: it is a producer credit budget for sending, not an address policy or persistence setting.
4. **"Setting `producerWindowSize=0` works like `consumerWindowSize=0`."** False: `0` is invalid for this producer window API.
5. **"Every blocked send means the network broke."** False: the broker may intentionally withhold credits due to `BLOCK` or another bottleneck.
6. **"Raising the window fixes message loss."** False: reliability comes from send confirmations, persistence, transactions, and error handling; flow control governs capacity and pace.
7. **"1 ACK = returning 1 credit."** False: credit is measured in **bytes**, and client-buffer replenishment vs. ACK/commit are separate axes.
8. **"AMQP credits are also counted in bytes like Core."** False: AMQP link credits are typically counted in **messages**; consult separate AMQP docs/gateway guides.
9. **"A large enough window eliminates backpressure."** False: it only allows more in-flight data before address/protocol limits slow the producer down.

## 10. Pre-Production Checklist

- [ ] Verified client uses **Artemis Core**, not Classic OpenWire or AMQP.
- [ ] `consumerWindowSize` sized for throughput and processing speed; avoided `-1` without bounded data and heap.
- [ ] For competing consumers with differing speeds, tested `consumerWindowSize=0` and measured fairness, throughput, and `deliveringCount`.
- [ ] `producerWindowSize` is a positive byte count; understood `-1` disables producer windows and `0` is invalid.
- [ ] If backpressure on address full is needed, explicitly configured `max-size-bytes` + `address-full-policy=BLOCK` and verified real behavior.
- [ ] Did not substitute windows for memory quotas, durability, confirmation timeouts, rate limits, or JMS transactions.
- [ ] Measured p95/p99 latency, throughput, heap, address size, and paging on the real topology/container/storage.
- [ ] Each worker uses its own session/context; shutdowns/exceptions do not lose uncommitted messages.

**Conclusion:** `consumerWindowSize` governs **prefetching** from the broker into a Core consumer, impacting throughput and cross-consumer balance. `producerWindowSize` governs the **byte credits** a Core producer uses when sending, affecting in-flight volume and backpressure when the broker stops granting credits. Understanding the direction and unit of each window, pairing them with `address-full-policy`, and validating on real workloads lets you regulate traffic without sacrificing reliability.

## Official Documentation

1. [Apache Artemis 2.57.0 — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): consumer prefetch, producer byte credits, `BLOCK`, rate limiting, and differences from AMQP.
2. [Apache Artemis 2.57.0 — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): `default-consumer-window-size`, `max-size-bytes`, `address-full-policy`, and address matching rules.
3. [Apache Artemis 2.57.0 Javadoc — ActiveMQClient](https://artemis.apache.org/components/artemis/documentation/javadocs/javadoc-latest/org/apache/activemq/artemis/api/core/client/ActiveMQClient.html): constants `DEFAULT_CONSUMER_WINDOW_SIZE` and `DEFAULT_PRODUCER_WINDOW_SIZE`.
4. [Apache Artemis 2.57.0 Javadoc — ServerLocator](https://artemis.apache.org/components/artemis/documentation/javadocs/javadoc-latest/org/apache/activemq/artemis/api/core/client/ServerLocator.html): valid values and setters `setConsumerWindowSize`/`setProducerWindowSize`.
5. [Apache Artemis — The Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath.html): `artemis-jakarta-client` dependency for `jakarta.jms`.
