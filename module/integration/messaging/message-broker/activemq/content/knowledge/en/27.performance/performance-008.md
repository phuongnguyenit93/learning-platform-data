# Evaluating Steady Load, Bursts, and Sustained Overload

> **Chapter:** Performance  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring Apache ActiveMQ Classic and Artemis for asynchronous communication with queues, topics, routing, and JMS; hands-on Java producer/consumer, acknowledgments, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Focus:** Designing **load tests with explicit load shapes**: steady state, short bursts, and sustained overload. Measuring offered/accepted/committed rates, backlog, latency, broker resource pressure, and drain time; configuring backpressure/paging for Classic and Artemis; deciding whether the system has sufficient capacity and headroom.

## 1. Why Peak Throughput Numbers Alone Do Not Prove Load Resilience

A broker processing 20,000 messages in 10 seconds during one benchmark **is not enough** to conclude it can sustain 2,000 messages/second in production. That single figure leaves unanswered:

- After a 10-second burst, how long does the backlog take to drain?
- If producers outpace consumers for 20 minutes, how large will disk/journal grow?
- Does the broker apply backpressure to producers or let queues swell until resources run out?
- When producers block, do applications time out/retry properly or trigger a retry storm?
- Were persistent messages and transactions preserved during measurement, or did the benchmark accidentally disable durability?
- Does p95 latency stay fine while a few messages remain stuck for minutes?
- Once load returns to normal, does the system clear backlog without hurting new traffic?

A useful test suite must generate **three distinct load shapes** and observe producer, broker, and consumer sides together.

```mermaid
flowchart LR
    P["Producer load profile"] --> B[("ActiveMQ broker<br/>queue/address")]
    B --> C["Consumer workers"]
    B --> R["Resource limits<br/>memory / store / disk"]
    C --> O["Committed business work"]
    P -. "offered rate / send latency" .-> M["Metrics & traces"]
    B -. "backlog / flow control / paging" .-> M
    C -. "completion rate / processing age" .-> M
    R -. "pressure / saturation" .-> M
```

**Evaluation principle:** measure **sustainable completed work rate** and **latency under load**, not just successful `send()` calls or socket speed.

## 2. Three Load Shapes and Mathematical Models

Notation:

- `λ`: rate at which producers **offer messages to the system**, in messages/second.
- `μ`: **committed processing capacity** of consumers, in messages/second.
- `N`: active worker count; if each worker has service rate `μ_i`, ideal capacity is `μ_total = Σ μ_i`.
- `B(t)`: uncompleted backlog at time `t`.
- `S`: average message size in wire/store bytes, not just JSON body.
- `T`: duration of a load phase.

In a simplified model ignoring redelivery, expiry, and worker count changes:

```text
dB/dt ≈ λ - μ

If λ < μ:
  backlog tends to shrink or remain steady

If λ = μ:
  system has no headroom to drain existing backlog

If λ > μ:
  backlog grows roughly linearly until backpressure,
  paging, rejection, dropping, or resource exhaustion occurs
```

### 2.1. Steady State

Producers emit at a nearly constant rate **below measured processing capacity**:

```text
λ = 20 msg/s
μ = 40 msg/s
ρ = λ / μ = 0.5

On average consumers have headroom for jitter,
retries, and unusually slow messages.
```

In steady state, queue depth typically fluctuates within a controllable band. The queue does not have to stay strictly at 0: batch commits, schedulers, prefetch, transactions, and processing variance create natural fluctuations.

Never size production at `ρ=1` just because a single benchmark matched that throughput. When `λ` barely equals `μ`, the system has **zero spare capacity** to drain backlog, absorb bursts, or recover from consumer downtime. Choose headroom based on real workload variance, SLOs, and acceptable risk.

### 2.2. Burst

For a short window, `λ_burst > μ`; afterward producers drop back to normal or stop:

```text
Backlog added during burst:
  ΔB ≈ max(0, λ_burst - μ) × T_burst

Drain time if producers stop:
  T_drain ≈ B / μ

Drain time if producers return to λ_normal < μ:
  T_drain ≈ B / (μ - λ_normal)
```

Example:

- A consumer sustains ~40 msg/s in practice.
- Normal producer rate is 20 msg/s.
- A burst sends 100 msg/s for 15 seconds.
- Backlog grows by roughly `(100 - 40) × 15 = 900` messages.
- If producers stop completely, draining takes ~`900/40 = 22.5` seconds ideally.
- If producers return to 20 msg/s, spare drain capacity is only 20 msg/s, so draining takes ~`900/(40 - 20) = 45` seconds.

**A burst is not automatically an incident.** A system handles bursts gracefully if buffers/disk suffice, oldest-message age stays within deadlines, and backlog drains within committed timelines.

### 2.3. Sustained Overload

If `λ > μ` for a prolonged period, backlog keeps climbing:

```text
λ = 100 msg/s
μ = 40 msg/s
T = 60 s

Theoretical backlog growth:
  (100 - 40) × 60 = 3,600 messages
```

In practice, brokers do not necessarily accept 100 msg/s forever. Broker policies may:

- **BLOCK:** producers experience backpressure, throttling send rates.
- **PAGE:** messages continue being accepted while spilling data to disk.
- **FAIL:** producers receive exceptions when the address/destination fills.
- **DROP:** excess messages are discarded; with `DROP`, producers may not realize messages were lost if the policy raises no error.

Sustained overload tests **protection mechanisms and graceful degradation**. A healthy system does not necessarily sustain the initial producer rate at all costs; it protects the broker, preserves semantics, and gives clear signals so upstream can adapt.

### 2.4. Little's Law: Relating Backlog and Wait Time

In a stable system, we can apply:

```text
L = λ × W

L: average number of messages in the system
λ: average throughput (messages/second)
W: average time in the system (seconds)
```

If a steady queue averages 200 messages while consumers complete 40 msg/s, modeled average sojourn time is `W = 200/40 = 5` seconds.

**Never apply Little's Law blindly during unstable bursts or overload.** While backlog is climbing, the system is not in steady state. Also clarify whether `L` includes pending, in-flight, or app-side buffers; never mix queue depth with end-to-end latency from incompatible observation scopes.

## 3. Define the Workload Before Benchmarking

Saying "10,000 messages" does not specify a load test. Before running, document:

| Attribute | Question to Answer |
|---|---|
| Offered rate | How many msg/s do producers intend to emit? Fixed or ramped? |
| Payload size | What are average, p95/p99 body sizes and header/property overhead? |
| Delivery mode | Persistent or non-persistent? |
| Destination | Competing-consumer queue, topic subscribers, or multiple addresses? |
| Producer concurrency | One producer or multiple producers/connections/sessions? |
| Consumer concurrency | How many processes, sessions, consumers, and threads? |
| Processing time | Service-time distribution: constant, random, heavy-tail, or DB/API calls? |
| Transaction | Commit every message or batch N messages? |
| Ack mode | AUTO, CLIENT, or transacted? |
| Prefetch/window | How many messages/bytes buffered per consumer? |
| TTL/delay | Do messages use expiration or scheduled delivery? |
| Failure behavior | Does the broker block, page, fail, redeliver, or DLQ under overload? |
| Warm-up | Are JVM, JIT, connection pools, and broker journal warmed up? |
| Duration | How long to measure steady state, burst, overload, and drain? |

### 3.1. Offered Load vs. Accepted Load vs. Completed Load

Never merge these three rates:

- **Offered rate:** schedule rate the load generator intends to emit.
- **Accepted/committed send rate:** messages accepted/committed by the broker per producer semantics; report both alongside offered rate when flow control slows sends/commits.
- **Completed rate:** messages processed and committed by consumers.

Under broker backpressure, offered rate may be 100 msg/s while accepted rate drops to 42 msg/s. When consumers are slow, accepted rate may stay 100 msg/s while completed rate is 40 msg/s; the delta accumulates as backlog.

```text
offered:    100 msg/s  ──────────────────────────►
accepted:    42 msg/s  ───────────► (producer BLOCK)
completed:   40 msg/s  ──────────► (consumer capacity)
backlog:      slowly growing / bounded per policy
```

A **closed-loop** generator sends the next message only after the prior send returns. When the broker slows down, the generator throttles itself and hides intended load.

An **open-loop/paced** generator schedules arrivals by wall/monotonic time independent of prior completions. It shows how the system behaves when upstream truly attempts a fixed rate. Still, when `send()` blocks on flow control, the generator cannot pretend blocked sends reached the broker; record **send latency, missed schedule slots, and committed sends**. Never dump all missed slots in a catch-up flood once the broker unblocks, as that creates an artificial burst.

### 3.2. Use Identical Workloads When Comparing Two Brokers

To compare Classic and Artemis, hold constant:

- Message payload and encoding.
- Persistent/non-persistent semantics.
- Batch size and transaction boundaries.
- Producer/consumer counts, concurrency, and service times.
- TLS/authentication, network RTT, and host resources.
- Required durability/persistence guarantees.
- Warm-up, duration, ramp-up, and metrics collection.

**Never** compare Classic persistent sync sends against Artemis non-blocking sends and claim broker A beats broker B. When changing a factor like batch size, treat it as a separate experiment.

## 4. Metrics to Collect Across All Three Phases

| Group | Metric | Meaning |
|---|---|---|
| Producer | `offered_messages_total` | Scheduled load slots |
| Producer | `send_completed_total` | Send calls returned successfully |
| Producer | `send_latency_seconds` | Send duration, especially under flow control |
| Producer | `producer_commit_latency_seconds` | Batch commit duration |
| Producer | `missed_schedule_slots_total` | Offered slots skipped due to generator or blocked sends |
| Broker | `queue_message_count` | Backlog per broker semantics |
| Broker | `delivering/inflight` | Dispatched but unACKed messages |
| Broker | `scheduled_count` | Messages not yet eligible for delivery |
| Broker | `memory/store/disk usage` | Resource pressure |
| Broker | `blocked_producer_count/time` | How long backpressure is active |
| Broker | `paged_bytes` | Data spilled to paging/store |
| Consumer | `completed_messages_total` | Processed/committed messages |
| Consumer | `handler_latency_seconds` | Business logic duration |
| Consumer | `message_age_seconds` | Age of message at processing/commit |
| Consumer | `redelivery_total` | Repeated deliveries |
| Consumer | `rollback_total` | Transaction rollbacks |
| Outcome | `oldest_outstanding_age_seconds` | Age of oldest uncompleted work |
| Outcome | `dlq_depth` / `expired_total` | Messages leaving the normal completion path |

**Do not look only at queue depth.** With high consumer prefetch, many messages sit in client buffers; pending queue depth can look low while work is still waiting. Monitor in-flight counts, consumer progress, and end-to-end age too.

### 4.1. Latency Needs Distributions, Not Just Averages

Record at minimum:

- p50: typical experience.
- p95: frequent tail latency.
- p99: critical outliers.
- max/oldest outstanding: catches a single message stuck for a long time.

Averages conceal tails. Histograms covering only completed messages also suffer from survivorship bias: stuck unfinished messages **have not contributed a sample yet**. Combine latency histograms with an oldest-outstanding gauge.

### 4.2. Separating Producer Blocking from Consumer Service Time

If `send()` takes 1.5 seconds, the broker is not necessarily slow on disk. The producer may be BLOCKed because the address is full and consumers are not draining fast enough. Conversely, fast sends paired with slow consumer commits build backlog.

When analyzing, trace the timeline:

```text
producer scheduled → send() begin → send() return → producer commit
                                         broker enqueue
broker dispatch → consumer receive → handler start → business commit → JMS commit
```

Cross-process milestones require reliable timestamps and synchronized clocks. Use `System.nanoTime()` for durations inside one process; use UTC epoch/event metadata between producers and consumers.

## 5. ActiveMQ Classic: Flow Control and Resource Limits

Classic throttles producers when destination memory or broker-wide memory/store/temp limits are exceeded. With synchronous sends—especially persistent messages—producers normally wait for broker acknowledgment; when space is exhausted, `send()` can **block**. This is often mistaken for a hung producer.

### 5.1. Per-Destination and Broker-Wide Limits

Illustrative fragment in existing `conf/activemq.xml`:

```xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue="lab.load.>"
                   producerFlowControl="true"
                   memoryLimit="2 mb"/>
    </policyEntries>
  </policyMap>
</destinationPolicy>

<systemUsage>
  <systemUsage sendFailIfNoSpaceAfterTimeout="3000">
    <memoryUsage>
      <memoryUsage limit="64 mb"/>
    </memoryUsage>
    <storeUsage>
      <storeUsage limit="20 gb"/>
    </storeUsage>
    <tempUsage>
      <tempUsage limit="5 gb"/>
    </tempUsage>
  </systemUsage>
</systemUsage>
```

- `memoryLimit` on `policyEntry` caps the destination's cursor memory; it **depends on** global `systemUsage/memoryUsage`.
- `memoryUsage` protects broker heap from excessive message memory.
- `storeUsage` caps persistent store usage per policy.
- `tempUsage` caps temporary storage.
- `producerFlowControl=true` enables broker throttling when resources fill.
- `sendFailIfNoSpaceAfterTimeout=3000` causes sends to wait up to ~3 seconds before throwing a space-exhausted exception; clients must handle `ResourceAllocationException`/`JMSException` with bounded retry/backoff.

**These are intentionally small lab limits to observe flow control.** Never copy 2 MB / 64 MB / 20 GB verbatim to production; size against actual heap, persistent store, temp disk, and partition capacity. When editing broker config, merge fragments into existing elements rather than creating competing `destinationPolicy` or `systemUsage` blocks.

### 5.2. Async Producers and `ProducerWindowSize`

Classic non-persistent sends are often asynchronous. Producers may not wait for broker acknowledgments on each message, so applications may not immediately observe resource limits on send.

When using async sends while still requiring byte-window producer flow control, configure `ProducerWindowSize` or `alwaysSyncSend` as appropriate. Client-side example:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory(
                "tcp://127.0.0.1:61616");

factory.setProducerWindowSize(1024 * 1024);
// 1 MiB in-flight window before client waits for producer ACK.
```

`ProducerWindowSize` is an **in-flight byte window**, not queue message count or broker memory limit. When clear reliability is needed in benchmarks, use persistent synchronous sends or explicit transactions rather than enabling `useAsyncSend` and ignoring send confirmation.

### 5.3. Why You Should Not Disable Producer Flow Control Blindly

Setting `producerFlowControl=false` lets the broker keep writing messages to store rather than blocking producers at destination memory thresholds. This **does not create extra disk capacity**. Once store/temp partitions fill, producers can still block or receive errors.

For business-critical workloads, disabling flow control in throughput benchmarks often measures only how fast backlog hits disk rather than sustainable end-to-end processing. Test it only in isolated labs with strict store/disk caps and cleanup.

### 5.4. Classic Persistence and Throughput

Persistent messages, store syncs, cursors, disk latency, and transaction batching strongly influence results. If production uses persistent messages, keep persistence enabled on the same storage class. Never switch to non-persistent to inflate throughput and present it as capacity for a durable workflow.

Classic performance tuning documentation also highlights trade-offs around sync/async publishing, prefetch, and optimized acknowledge. Each can raise throughput while altering latency, memory footprint, and delivery guarantees; benchmark each change independently.

## 6. Artemis: `PAGE`, `BLOCK`, `FAIL`, and `DROP` Are Four Distinct Behaviors

Artemis sets `max-size-bytes` per **address**. When an address fills, `address-full-policy` dictates how subsequent producers are handled.

| Policy | When Address Hits Limit | Producer Behavior | When to Use |
|---|---|---|---|
| `PAGE` | Writes incoming messages to page files on disk | Typically keeps sending; disk usage grows | Need to absorb bounded backlogs with disk headroom |
| `BLOCK` | Stops granting producer credits when full | Producer blocks until space frees | Want upstream backpressure to protect the broker |
| `FAIL` | Rejects messages when address is full | Client receives an exception | Want explicit errors for upstream retry/reject logic |
| `DROP` | Discards messages past threshold | Producer may receive no exception | Only for best-effort telemetry where loss is accepted |

**`PAGE` does not mean the broker processed the backlog.** It moves data from memory to disk. If consumers stay slow, page files grow until disk/page limits hit. With `BLOCK`, producers slow down while backlog remains queued; backpressure only caps incoming speed.

### 6.1. Configuring Artemis `BLOCK` for a Lab Queue

Fragment inside existing `etc/broker.xml`:

```xml
<address-settings>
  <address-setting match="lab.load.#">
    <max-size-bytes>2097152</max-size-bytes>
    <address-full-policy>BLOCK</address-full-policy>
  </address-setting>
</address-settings>
```

- `max-size-bytes=2097152`: ~2 MiB per **matching address**.
- `address-full-policy=BLOCK`: producers block when the address fills and unblock once consumption frees space.
- An address can hold multiple queues; the limit applies per **address**, not automatically to total broker memory.
- For broker-wide limits, configure global max-size settings and resource/disk limits accordingly.
- Multiple producers may hold outstanding credits concurrently; total allocation can overshoot the threshold by roughly `producer count × producerWindowSize`. Leave headroom when sizing.

To compare `PAGE`, change only that variable:

```xml
<address-setting match="lab.load.#">
  <max-size-bytes>2097152</max-size-bytes>
  <page-size-bytes>1048576</page-size-bytes>
  <address-full-policy>PAGE</address-full-policy>
  <page-limit-bytes>10G</page-limit-bytes>
  <page-full-policy>FAIL</page-full-policy>
</address-setting>
```

`page-limit-bytes` and `page-full-policy` bound paging data so one address cannot fill the disk. `page-full-policy=FAIL` throws exceptions to producers when paging hits its cap. Ensure `page-limit-bytes` is at least `page-size-bytes`, otherwise paging can block immediately.

**Never use `DROP` for commands/events requiring preservation.** With `DROP`, a benchmark can look blazingly fast because the broker discards messages; reconcile `messagesAdded`, `messagesAcknowledged`, `messagesKilled/expired`, and business IDs to detect silent loss.

### 6.2. Artemis Producer and Consumer Windows

Artemis Core clients use **byte-credit** flow control:

- `producerWindowSize`: in-flight bytes a producer can send before requesting more credits.
- `consumerWindowSize`: byte cap buffered per consumer.
- `consumerWindowSize=0`: no client buffering; useful with slow consumers so messages stay on the broker for faster consumers.
- `consumerWindowSize=-1`: unbounded buffer; safe only when memory is controlled and consumers are genuinely fast.
- Positive value: bounded buffer, e.g., 1 MiB.

Example URI for native Artemis client:

```text
tcp://127.0.0.1:61616?producerWindowSize=1048576&consumerWindowSize=1048576
```

This is **native Artemis Core/JMS client configuration**. If an application connects to Artemis using the ActiveMQ Classic OpenWire client, use Classic client options/semantics—never assume Classic `ActiveMQConnectionFactory` understands Artemis native URI parameters.

### 6.3. Paging and `BLOCK` Solve Different Goals

- `PAGE`: absorbs heavy temporary load onto disk; useful when the broker must buffer bursts and has disk reserves.
- `BLOCK`: matches ingress to drain capacity; useful when upstream must throttle to real capacity.
- Both need disk/memory monitoring. `PAGE` requires watching page files; `BLOCK` requires watching producer wait/credits and upstream latency.
- Using `PAGE` without page/disk limits turns queue backlog into a disk-full outage.
- Using `BLOCK` when upstream has thousands of synchronous threads calling `send()` can stall those threads; enforce bounded concurrency, timeouts, and app-level queues/outboxes.

## 7. Java Lab: Generating Steady, Burst, and Sustained Overload

This lab uses **Java 17, Maven 3.9+, and the ActiveMQ Classic 5.19.12 client (`javax.jms`)** over OpenWire. It can run against a Classic broker or an Artemis broker with an OpenWire acceptor enabled, using broker-appropriate metrics on the server side.

The lab creates a dedicated queue `lab.load.<runId>` per run. The producer sends persistent `TextMessage`s on a paced schedule; the consumer processes sequentially and commits per message. The producer supports batch commits to vary transaction overhead.

### 7.1. Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.activemq</groupId>
  <artifactId>load-shape-lab</artifactId>
  <version>1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.19.12</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

### 7.2. Java `LoadShapeLab.java`

Create `src/main/java/demo/LoadShapeLab.java`:

```java
package demo;

import org.apache.activemq.ActiveMQConnectionFactory;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.LockSupport;

public final class LoadShapeLab {
    private static final String PREFIX = "lab.load.";

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String mode = args[0];
        if ("produce".equals(mode) && args.length != 6) {
            usage();
            return;
        }
        if ("consume".equals(mode) && args.length != 5) {
            usage();
            return;
        }
        if (!"produce".equals(mode) && !"consume".equals(mode)) {
            usage();
            return;
        }

        String runId = validateName(args[1]);
        String queueName = PREFIX + runId;

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        Connection connection;
        if (user == null || user.isBlank()) {
            connection = factory.createConnection();
        } else {
            if (password == null) {
                throw new IllegalArgumentException(
                        "BROKER_PASSWORD required with BROKER_USER");
            }
            connection = factory.createConnection(user, password);
        }

        try {
            connection.start();
            if ("produce".equals(mode)) {
                produce(
                        connection,
                        queueName,
                        parseRange(args[2], "ratePerSec", 1, 10000),
                        parseRange(args[3], "durationSec", 1, 300),
                        parseRange(args[4], "payloadBytes", 0, 65536),
                        parseRange(args[5], "batchSize", 1, 500));
            } else {
                consume(
                        connection,
                        queueName,
                        validateName(args[2]),
                        parseRange(args[3], "processMs", 0, 10000),
                        parseRange(args[4], "durationSec", 1, 600));
            }
        } finally {
            connection.close();
        }
    }

    private static void produce(Connection connection,
                                String queueName,
                                int ratePerSec,
                                int durationSec,
                                int payloadBytes,
                                int batchSize) throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        Queue queue = session.createQueue(queueName);
        MessageProducer producer = session.createProducer(queue);
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);

        String payload = "x".repeat(payloadBytes);
        long periodNs = 1_000_000_000L / ratePerSec;
        long durationNs = TimeUnit.SECONDS.toNanos(durationSec);
        long startNs = System.nanoTime();

        long slot = 0L;
        long missedSlots = 0L;
        long sent = 0L;
        long committed = 0L;
        int pendingInTransaction = 0;

        long sendTotalNs = 0L;
        long sendMaxNs = 0L;
        long commitTotalNs = 0L;
        long commitMaxNs = 0L;
        long commitCount = 0L;

        try {
            while (System.nanoTime() - startNs < durationNs) {
                long dueNs = startNs + slot * periodNs;
                long nowNs = System.nanoTime();

                // Skip missed slots instead of sending a catch-up burst.
                if (nowNs > dueNs) {
                    long lateSlots = (nowNs - dueNs) / periodNs;
                    if (lateSlots > 0L) {
                        slot += lateSlots;
                        missedSlots += lateSlots;
                        dueNs = startNs + slot * periodNs;
                    }
                }

                sleepUntil(dueNs);
                if (System.nanoTime() - startNs >= durationNs) {
                    break;
                }

                long createdAtMs = System.currentTimeMillis();
                TextMessage message =
                        session.createTextMessage(payload);
                message.setStringProperty(
                        "runId", queueName.substring(PREFIX.length()));
                message.setLongProperty("sequence", slot + 1L);
                message.setLongProperty("createdAtMs", createdAtMs);
                message.setIntProperty("payloadBytes", payloadBytes);

                long sendStartNs = System.nanoTime();
                producer.send(message,
                        DeliveryMode.PERSISTENT, 4, 0L);
                long sendElapsedNs = System.nanoTime() - sendStartNs;

                sent++;
                pendingInTransaction++;
                sendTotalNs += sendElapsedNs;
                sendMaxNs = Math.max(sendMaxNs, sendElapsedNs);

                if (pendingInTransaction >= batchSize) {
                    long commitStartNs = System.nanoTime();
                    try {
                        session.commit();
                    } catch (JMSException commitFailure) {
                        System.err.println(
                                "COMMIT_OUTCOME_UNKNOWN pending="
                                + pendingInTransaction
                                + " detail=" + commitFailure.getMessage());
                        throw commitFailure;
                    }
                    long commitElapsedNs =
                            System.nanoTime() - commitStartNs;

                    committed += pendingInTransaction;
                    pendingInTransaction = 0;
                    commitCount++;
                    commitTotalNs += commitElapsedNs;
                    commitMaxNs = Math.max(
                            commitMaxNs, commitElapsedNs);
                }

                slot++;
            }

            if (pendingInTransaction > 0) {
                long commitStartNs = System.nanoTime();
                try {
                    session.commit();
                } catch (JMSException commitFailure) {
                    System.err.println(
                            "FINAL_COMMIT_OUTCOME_UNKNOWN pending="
                            + pendingInTransaction);
                    throw commitFailure;
                }
                long commitElapsedNs = System.nanoTime() - commitStartNs;
                committed += pendingInTransaction;
                commitCount++;
                commitTotalNs += commitElapsedNs;
                commitMaxNs = Math.max(commitMaxNs, commitElapsedNs);
            }

            long expectedSlots = (long) ratePerSec * durationSec;
            if (slot < expectedSlots) {
                missedSlots += expectedSlots - slot;
            }

            double elapsedSec =
                    (System.nanoTime() - startNs) / 1_000_000_000.0;
            System.out.printf(
                    "PRODUCER_SUMMARY queue=%s offeredRate=%d/s "
                    + "elapsedSec=%.2f sent=%d committed=%d "
                    + "missedSlots=%d avgSendMs=%.3f maxSendMs=%.3f "
                    + "avgCommitMs=%.3f maxCommitMs=%.3f commits=%d%n",
                    queueName, ratePerSec, elapsedSec, sent, committed,
                    missedSlots,
                    toMsAverage(sendTotalNs, sent),
                    toMs(sendMaxNs),
                    toMsAverage(commitTotalNs, commitCount),
                    toMs(commitMaxNs), commitCount);
        } finally {
            producer.close();
            session.close();
        }
    }

    private static void consume(Connection connection,
                                String queueName,
                                String workerId,
                                int processMs,
                                int durationSec) throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        MessageConsumer consumer = session.createConsumer(
                session.createQueue(queueName));

        long deadlineNs = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(durationSec);

        long received = 0L;
        long committed = 0L;
        long redelivered = 0L;
        long invalidTimestamp = 0L;
        long totalAgeMs = 0L;
        long maxAgeMs = 0L;
        long totalHandlerNs = 0L;
        long maxHandlerNs = 0L;
        long totalCommitNs = 0L;
        long maxCommitNs = 0L;

        try {
            while (System.nanoTime() < deadlineNs) {
                Message message = consumer.receive(250L);
                if (message == null) {
                    continue;
                }
                received++;

                if (!(message instanceof TextMessage)) {
                    throw new IllegalStateException(
                            "Expected TextMessage on " + queueName);
                }
                if (!message.propertyExists("createdAtMs")) {
                    throw new IllegalStateException(
                            "Missing createdAtMs on message");
                }

                long createdAtMs =
                        message.getLongProperty("createdAtMs");
                boolean wasRedelivered = message.getJMSRedelivered();
                if (wasRedelivered) {
                    redelivered++;
                }

                long handlerStartNs = System.nanoTime();
                sleepNanos(TimeUnit.MILLISECONDS.toNanos(processMs));
                long handlerElapsedNs =
                        System.nanoTime() - handlerStartNs;

                long commitStartNs = System.nanoTime();
                try {
                    session.commit();
                } catch (JMSException commitFailure) {
                    System.err.println(
                            "CONSUMER_COMMIT_OUTCOME_UNKNOWN worker="
                            + workerId + " detail="
                            + commitFailure.getMessage());
                    throw commitFailure;
                }
                long commitElapsedNs =
                        System.nanoTime() - commitStartNs;
                long committedAtMs = System.currentTimeMillis();

                committed++;
                totalHandlerNs += handlerElapsedNs;
                maxHandlerNs = Math.max(maxHandlerNs, handlerElapsedNs);
                totalCommitNs += commitElapsedNs;
                maxCommitNs = Math.max(maxCommitNs, commitElapsedNs);

                long ageMs = committedAtMs - createdAtMs;
                if (createdAtMs <= 0L || ageMs < 0L) {
                    invalidTimestamp++;
                } else {
                    totalAgeMs += ageMs;
                    maxAgeMs = Math.max(maxAgeMs, ageMs);
                }
            }

            long validAgeSamples = committed - invalidTimestamp;
            double avgAgeMs = validAgeSamples == 0L
                    ? 0.0 : (double) totalAgeMs / validAgeSamples;

            System.out.printf(
                    "CONSUMER_SUMMARY queue=%s worker=%s "
                    + "received=%d committed=%d redelivered=%d "
                    + "invalidTimestamp=%d avgAgeMs=%.1f maxAgeMs=%d "
                    + "avgHandlerMs=%.3f maxHandlerMs=%.3f "
                    + "avgCommitMs=%.3f maxCommitMs=%.3f%n",
                    queueName, workerId, received, committed,
                    redelivered, invalidTimestamp, avgAgeMs, maxAgeMs,
                    toMsAverage(totalHandlerNs, committed),
                    toMs(maxHandlerNs),
                    toMsAverage(totalCommitNs, committed),
                    toMs(maxCommitNs));
        } catch (Exception failure) {
            try {
                session.rollback();
            } catch (JMSException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        } finally {
            consumer.close();
            session.close();
        }
    }

    private static double toMsAverage(long totalNs, long count) {
        return count == 0L
                ? 0.0
                : totalNs / 1_000_000.0 / count;
    }

    private static double toMs(long nanos) {
        return nanos / 1_000_000.0;
    }

    private static int parseRange(String text, String name,
                                  int min, int max) {
        int value = Integer.parseInt(text);
        if (value < min || value > max) {
            throw new IllegalArgumentException(
                    name + " must be " + min + ".." + max);
        }
        return value;
    }

    private static String validateName(String value) {
        if (!value.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException(
                    "Use 1..40 letters/digits/_/- only");
        }
        return value;
    }

    private static void sleepUntil(long deadlineNs)
            throws InterruptedException {
        while (true) {
            long remaining = deadlineNs - System.nanoTime();
            if (remaining <= 0L) {
                return;
            }
            LockSupport.parkNanos(remaining);
            if (Thread.interrupted()) {
                throw new InterruptedException();
            }
        }
    }

    private static void sleepNanos(long nanos)
            throws InterruptedException {
        long deadlineNs = System.nanoTime() + nanos;
        while (true) {
            long remaining = deadlineNs - System.nanoTime();
            if (remaining <= 0L) {
                return;
            }
            LockSupport.parkNanos(remaining);
            if (Thread.interrupted()) {
                throw new InterruptedException();
            }
        }
    }

    private static void usage() {
        System.out.println(
                "produce <runId> <ratePerSec:1..10000>"
                + " <durationSec:1..300> <payloadBytes:0..65536>"
                + " <batchSize:1..500>");
        System.out.println(
                "consume <runId> <workerId> <processMs:0..10000>"
                + " <durationSec:1..600>");
    }
}
```

### 7.3. Key Points to Understand in the Code

- The producer uses a **paced schedule driven by `System.nanoTime()`**. When `send()` blocks, missed slots are tallied in `missedSlots`; the program does not emit catch-up bursts after unblocking.
- `createdAtMs` is stamped **right before the send attempt**. Consumer age thus includes blocked send time, broker wait, dispatch, and processing.
- The producer sends `PERSISTENT` and commits per `batchSize`. `committed` increments only after `session.commit()` returns successfully.
- If `commit` throws an exception, the code logs `COMMIT_OUTCOME_UNKNOWN` and halts. **Do not automatically retry the batch with new IDs**, as commit outcome may be indeterminate.
- The consumer commits each message for clear service-rate visibility. Switching to batch ACK is a separate experiment because transaction overhead and redelivery windows change.
- `avgAgeMs` is the mean age of committed messages with valid timestamps; `maxAgeMs` is the maximum observed among messages handled by that consumer. It is **not** the queue-wide oldest pending/in-flight age.
- `processMs` simulates sequential work without real DB calls. For production-like benchmarks, replace with representative work while keeping side effects idempotent.
- The lab uses one consumer process per worker; to increase workers, launch multiple terminals with the same `runId` and distinct `workerId`s. Consumers compete on the same queue.
- Cross-process timestamps use epoch milliseconds, so host clocks must be synchronized. Intra-process durations use monotonic `nanoTime`.

### 7.4. Running Producer and Consumer

Bash:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'

mvn -q compile exec:java \
  '-Dexec.mainClass=demo.LoadShapeLab' \
  '-Dexec.args=consume steadyA worker1 25 120'
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.LoadShapeLab' '-Dexec.args=consume steadyA worker1 25 120'
```

Start the consumer first, then run the producer in another terminal:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LoadShapeLab' '-Dexec.args=produce steadyA 20 30 512 10'
```

If the lab broker allows anonymous access, omit `BROKER_USER` and `BROKER_PASSWORD`. Never store production credentials in source or command history.

## 8. Scenario A — Steady Load

### 8.1. Objective

Establish a baseline where offered rate is **below measured service capacity**, confirming backlog and latency do not climb over time.

Use a fresh queue `steadyA` and one worker with `processMs=25`. Ideal service capacity from sleep alone is 40 msg/s; actual capacity is lower due to receive/commit/JMS overhead.

Consumer terminal:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LoadShapeLab' '-Dexec.args=consume steadyA worker1 25 120'
```

Producer terminal:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LoadShapeLab' '-Dexec.args=produce steadyA 20 30 512 10'
```

Expectations:

- Producer sends ~600 messages over 30 seconds unless blocked significantly by broker/host.
- Consumer ideal capacity exceeds 20 msg/s, so the queue does not grow steadily.
- `missedSlots` near 0; `sendLatency`/`commitLatency` remain steady.
- `avgAgeMs` reflects transaction batching, queue wait, and consumer processing; do not expect it to equal 25 ms.

### 8.2. Repeating with Multiple Producers/Consumers

Repeat the same workload across:

1. One producer, one consumer.
2. Two producers, one consumer.
3. One producer, two consumers.
4. Two producers, two consumers.

Record `committed/s`, oldest age, CPU, memory, store/disk, and send latency. If adding consumers does not raise completed rate, the bottleneck may be the producer, journal, disk, network, DB, or serialization. If adding producers raises send latency while completed rate stays flat, downstream has hit capacity.

**Do not assume two consumers process exactly twice as fast.** Shared disk, transaction commits, prefetch, CPU, broker dispatch, and external services cause non-linear scaling.

## 9. Scenario B — Short Burst and Drain Time

### 9.1. Establish Steady Baseline Then Burst

Start a consumer for sufficient duration:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LoadShapeLab' '-Dexec.args=consume burstB worker1 25 120'
```

Send steady 20 msg/s for 30 seconds:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LoadShapeLab' '-Dexec.args=produce burstB 20 30 512 10'
```

Then send a burst of 100 msg/s for 15 seconds:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LoadShapeLab' '-Dexec.args=produce burstB 100 15 512 10'
```

With ideal μ = 40 msg/s, the burst creates a theoretical backlog of ~900 messages. The consumer keeps running after the producer finishes and drains the backlog. Observe:

- Queue depth climbs during the burst and then drops.
- `maxAgeMs` rises as backlog builds.
- Once the producer stops, completed rate exceeds ingress and backlog drops.
- `oldest outstanding age` returns inside SLO after the drain window.

### 9.2. Measuring Drain Time Properly

Capture a snapshot right when the burst ends:

```text
B0 = backlog at burst end
lambda_normal = normal ingress during drain phase
mu = measured completed rate while queue has backlog

T_drain ≈ B0 / (mu - lambda_normal)
```

If producers still send 20 msg/s while consumers complete 40 msg/s, net drain capacity is only 20 msg/s. If producers stop completely, drain capacity is 40 msg/s.

**Actual drain time** can be longer due to service-time tails, transaction batching, retry delays, paging I/O, and cold-starting consumers. Measure from burst end until backlog/oldest age returns to threshold, rather than relying solely on the formula.

### 9.3. Checking Buffer Sufficiency

If a burst creates 900 messages averaging 1.5 KiB after overhead, backlog data order of magnitude is:

```text
900 × 1.5 KiB ≈ 1.32 MiB
```

This is a rough payload/storage estimate; broker journal/page files, indexes, headers, and replication add their own overhead. Use actual disk metrics and p95/p99 message sizes for sizing—never use raw body length as an exact storage cap.

## 10. Scenario C — Sustained Overload and Backpressure

### 10.1. Creating Bounded Overload in the Lab

Start one consumer worker processing at 25 ms/message for 140 seconds:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LoadShapeLab' '-Dexec.args=consume overloadC worker1 25 140'
```

Send 100 msg/s for 60 seconds with 1 KiB payload:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.LoadShapeLab' '-Dexec.args=produce overloadC 100 60 1024 10'
```

With consumers near 40 msg/s, theoretical backlog climbs toward 3,600 messages (ignoring producer backpressure). With the `BLOCK` policy configured on Classic or Artemis, observe:

- Producer `send()` or transaction commits begin slowing down.
- `missedSlots` rises as the paced generator drops slots it can no longer emit on schedule.
- Accepted/committed producer rate drops below offered rate.
- Consumers continue progressing near service capacity.
- Backlog remains bounded around broker/policy thresholds instead of growing unboundedly.

With `PAGE`, producers can keep sending while the broker spills to disk; instead of blocked sends, page/disk usage rises. Once page/disk limits trigger, secondary policies govern whether producers block, fail, or drop.

### 10.2. Comparing `BLOCK` vs. `PAGE`

Repeat the exact run on a fresh queue changing only the policy:

| Observation | `BLOCK` | `PAGE` |
|---|---|---|
| Producer send latency | Rises when address fills | Can stay lower until disk/I/O bottlenecks |
| Offered vs. accepted rate | Diverge; producer throttled | Stay closer for longer |
| Memory/address usage | Bounded near threshold (may overshoot by credits) | Memory stays bounded, messages spill to disk |
| Disk/page usage | Grows with persistent backlog, not necessarily full paging | Rises noticeably due to page files |
| Prolonged slow consumer | Producer waits for space | Broker retains backlog on storage |
| Ultimate risk | Upstream threads/requests block if no timeouts | Disk full, page limit, I/O saturation |

There is no universally "best" policy for every queue. `BLOCK` fits when upstream can tolerate backpressure. `PAGE` fits when bursts must be absorbed and clear disk limits exist. `FAIL` fits when callers handle exceptions and admission control. `DROP` fits only when message loss is explicitly accepted by contract.

### 10.3. Do Not Mistake Controlled Overload for High Capacity

Under broker `BLOCK`, producer committed rate drops toward consumer capacity. A steady queue depth **does not mean the system can handle the offered rate**; it means the broker pushed pressure back onto the producer.

An accurate report must state all of:

```text
offered_rate       = 100 msg/s
producer_accepted  = 42 msg/s
consumer_committed = 40 msg/s
producer_blocked   = 58% schedule slots / send wait elevated
queue_depth        = bounded
```

Reporting only "queue depth did not grow" misleads readers into thinking the system sustains 100 msg/s, when in reality producers were throttled and request latencies spiked.

## 11. Calculating Capacity and Headroom

### 11.1. Measure Service Rate Rather Than Treating Sleep Time as Capacity

With `N` workers:

```text
mu_total_measured =
  (messages successfully committed in measurement window)
  / (window duration in seconds)
```

Never treat `1 / processMs` as production service capacity. Handler time is only one part alongside receive/dispatch, serialization, DB/API calls, commits, GC, and contention.

### 11.2. Headroom for Normal Load and Bursts

Example:

- Peak steady ingress: 500 msg/s.
- Measured sustainable completion: 800 msg/s.
- Utilization `ρ = 500/800 = 0.625`.
- Theoretical headroom: 300 msg/s, or 37.5% of capacity.

This is a **starting point**. Test service-time tails, consumer restarts, broker failovers, daily peaks, and external dependency slowdowns. Never enforce one rigid utilization threshold across every system.

### 11.3. Sizing Burst Buffers

Given burst rate `λ_burst`, service rate `μ`, duration `T`, and average message storage size `S`:

```text
B_required ≈ max(0, λ_burst - μ) × T

Bytes_required ≈ B_required × S × safety_factor
```

`safety_factor` must account for headers/indexes, journal/page overhead, replication, message-size distributions, and pre-burst backlog. Use p95/p99 sizes and measure on a real broker—never set safety factor to 1.0.

### 11.4. Capacity Must Also Account for Consumer Recovery

If consumers suffer `D` seconds of downtime while producers emit `λ` msg/s:

```text
B_downtime ≈ λ × D

After consumer recovery:
T_drain ≈ B_downtime / (μ - λ_normal)
```

If `μ <= λ_normal`, the backlog **will never drain** under that background load even after consumers come back online. You must raise capacity, shed ingress, partition workloads, or revise SLOs/admission policies.

## 12. Tune in Order While Preserving Semantics

A tuning cycle should adjust one group at a time:

1. **Workload:** payload size, producer rate, service time, and worker count.
2. **Transactions:** send/ack batch size and commit frequency.
3. **Consumer buffering:** Classic prefetch or Artemis `consumerWindowSize`.
4. **Producer flow control:** Classic producer window/sync behavior or Artemis `producerWindowSize`.
5. **Broker storage:** Classic cursors/systemUsage; Artemis journal/paging/address policies.
6. **Persistence:** journal/store sync, storage class, and delivery mode.
7. **Transport:** TLS, RTT, TCP buffers, connection/session reuse.

After every change, re-run **steady, burst, sustained overload, and drain**. Running only steady throughput can miss unbounded memory growth or unrecoverable backlogs.

### 12.1. Transaction Batch Size

Batch commits cut round trips with clear trade-offs:

- Larger batches can increase throughput.
- Producers/consumers must wait for the full batch or timeout.
- Uncommitted messages in a transaction lack the guarantees of committed batches.
- Failures cause larger batch rollbacks/redeliveries.
- Tail latency of the first message in a batch grows while waiting for the last.

Test `batchSize=1`, `10`, `50`, `100` in the lab and record throughput + p95/p99 age. Never pick a batch size solely for peak throughput.

### 12.2. Consumer Prefetch/Window

Classic queue prefetch and Artemis `consumerWindowSize` determine how many messages the broker pre-pushes/buffers client-side. Larger buffers can boost throughput by reducing round trips, yet slow consumers can hoard messages while faster workers sit idle.

Keep prefetch/window constant across benchmark comparisons. Evaluating fairness or slow consumers is an independent variable. On native Artemis, `consumerWindowSize=0` disables client buffering; on Classic, tune `ActiveMQPrefetchPolicy` for the specific client.

### 12.3. Persistence and Storage

Persistent messages, store syncs, cursors, disk latency, and transaction batching strongly affect results. Artemis recommends placing message journals on appropriate I/O volumes, isolating paging/large-message volumes when needed, and choosing journal types/timeouts per OS and durability needs.

Never disable `journal-datasync`, `journal-sync-transactional`, or persistence for prettier benchmarks if production requires power-loss durability. If durability changes, label it explicitly as **a different reliability profile** and do not compare directly against the durable baseline.

## 13. Reading Results and Pinpointing Bottlenecks

| Symptom | Possible Bottleneck | Next Check |
|---|---|---|
| High producer send latency, queue depth near cap | Broker flow control / address full | Memory, store, paging, producer credits |
| Fast producer, steadily growing queue depth | Consumer capacity < ingress | Completion rate, service time, worker count |
| Low queue depth, high in-flight, low completion | Consumer prefetch/handler/transaction stalled | Per-consumer in-flight, handler progress, commits |
| High broker CPU, idle disk | Dispatch, serialization, filters, network, management overhead | CPU profiles, message size, selectors |
| Low CPU, high disk latency | Journal/paging/storage bottleneck | Disk IOPS/latency, volume contention |
| Throughput flat when adding workers | Shared downstream bottleneck or broker cap | DB pool, API rate, lock contention, journal |
| Good p50 yet climbing p99/oldest age | Heavy tail, poison messages, groups, retries | Per-event latency, redeliveries, oldest outstanding |
| `PAGE` starts fast then steadily degrades | Paging / disk I/O saturation | Page files, disk throughput, page limits |
| `BLOCK` caps queue yet upstream APIs time out | Backpressure not propagated cleanly in app | Thread pools, bounded queues, request timeouts |
| Producer retries spike after `FAIL` | Retry storm | Exponential backoff, jitter, admission control |
| Disk/temp grows despite active consumers | Consumers draining too slowly, retention, or large payloads | Persistent backlog, expiry, paging, cursors |
| Source queue shrinks while DLQ grows | Messages dead-lettered, not completed | DLQ age/depth and business reconciliation |

### 13.1. Signs of an Invalid Benchmark

- Running producer/consumer on the same laptop while the load generator's CPU/JVM saturates.
- Measuring only `send()` calls without consumer commits.
- Comparing two brokers with differing payloads/durability/transactions.
- Skipping JVM warm-up and failing to record GC pauses.
- Ignoring message expiry or DLQs, making backlog appear drained.
- Closed-loop producer slowing down under broker lag while still claiming the initial offered rate.
- Using `DROP` and counting only messages sent by producers.
- Running once without repetitions or variance reporting.
- Ignoring disk usage when using `PAGE` or persistent messages.
- Skipping the drain phase after bursts.

## 14. Runbook Under Sustained Overload

1. **Measure ingress and completion:** compare offered, accepted/committed producer rates against consumer completion rate.
2. **Locate where backlog sits:** pending queues, in-flight/prefetch, scheduled, paging, upstream outboxes, or DLQs.
3. **Check resources:** broker heap, store/temp, journal/page disks, CPU, network, file descriptors, and downstream DB/API.
4. **Preserve backpressure:** verify `BLOCK`/producer flow control is active; avoid disabling flow control just to "keep the queue moving."
5. **Throttle upstream ingress:** apply rate limiting/admission control/bounded concurrency; never park thousands of synchronous threads waiting on send.
6. **Scale consumer capacity carefully:** add workers only if the bottleneck is not DB/API/journal and side effects are idempotent.
7. **Prioritize deadline-sensitive backlogs:** distinguish deadline-bound commands from best-effort telemetry; never alter priorities arbitrarily if contracts forbid it.
8. **Track drain:** verify oldest outstanding age and completed rate return inside SLO after load subsides.
9. **Reconcile lost/expired/DLQ messages:** never equate dequeuing/purging with business completion.
10. **Update capacity baselines:** after resolving the incident, replay steady/burst/overload in staging to refresh real limits.

## 15. Self-Check Exercises

### Exercise 1 — Steady Load

One worker completes 50 msg/s. A producer sends 30 msg/s for 10 minutes. Can the system drain an existing backlog?

**Answer:** Yes, assuming true measured capacity is 50 msg/s with no other bottlenecks. Spare drain capacity is 20 msg/s while the producer continues. A 600-message backlog drains in ~30 seconds ideally.

### Exercise 2 — 20-Second Burst

`λ_burst=150 msg/s`, `μ=90 msg/s`, burst lasts 20 seconds. Roughly how much does backlog grow?

**Answer:** `(150 - 90) × 20 = 1,200` messages, excluding initial backlog and service-time jitter.

### Exercise 3 — Drain When Ingress Returns to Normal

After the burst, 1,200 messages remain. Producer returns to 40 msg/s while consumer completes 100 msg/s. Ideal drain time?

**Answer:** `1,200 / (100 - 40) = 20` seconds. Do not divide by 100 because the producer is still emitting.

### Exercise 4 — Sustained Overload

Producer sustains 120 msg/s while consumers complete only 80 msg/s. Can doubling `max-size-bytes` fix this?

**Answer:** No, it does not fix the root cause. It only enlarges buffer capacity or delays backpressure/disk exhaustion. You must raise consumer capacity, reduce ingress, or revise contracts/admission policies.

### Exercise 5 — `PAGE` vs. `BLOCK`

An Artemis broker uses `PAGE`; producers keep sending 100 msg/s, consumers process 40 msg/s, and disk grows. Does this show flow control working well?

**Answer:** `PAGE` is paging, not blocking producers at the address-full threshold. The broker is spilling backlog to disk. Configure page/disk limits and consider `BLOCK` if upstream handles backpressure.

### Exercise 6 — Steady Queue Depth Under `BLOCK`

Producers offer 100 msg/s, broker `BLOCK`s, producers get 42 msg/s accepted, and consumers complete 40 msg/s. Does the system have 100 msg/s capacity?

**Answer:** No. Offered rate is 100; accepted/completed capacity is ~40. Queue depth stays bounded because backpressure throttled producers. Report upstream latency/blocking alongside actual capacity.

### Exercise 7 — Doubling Consumers Does Not Raise Throughput

Scaling from two workers to four leaves completion rate at 80 msg/s while the DB connection pool stays 100% full.

**Answer:** The bottleneck is the DB or a shared downstream resource. Adding workers only adds contention without raising service capacity. Measure DB latency/pooling and cap concurrency sensibly.

### Exercise 8 — Non-Persistent Benchmark

A benchmark using non-persistent async sends reaches 100,000 msg/s; production requires persistent messages and transaction commits. Can that number serve as the SLO capacity?

**Answer:** No. The two profiles have different durability/ACK semantics. Re-run with persistence, transactions, and production-like storage.

### Exercise 9 — Large Batch

Increasing batch size from 1 to 100 doubles throughput while quadrupling oldest-message age p99. Should batch 100 be chosen?

**Answer:** Only if SLOs permit that tail latency and the failure/replay window is acceptable. Tuning must balance throughput, latency, and rollback volume on transaction failure.

### Exercise 10 — Blocked Producer Send

A Classic persistent producer blocks on `send()`, broker memory/store nears its limit, and consumer completion is low. Should you set `producerFlowControl=false`?

**Answer:** Not as a first resort. Investigate why consumers are not draining, check store/temp usage and capacity, then scale or throttle ingress. Disabling flow control may simply push the failure into disk exhaustion.

## 16. Load Test Acceptance Checklist

- [ ] I can specify steady state, burst, and sustained overload using offered rate, service rate, and duration.
- [ ] I measure offered, producer send/commit, and consumer completed rates separately.
- [ ] I know how to compute burst backlog growth and drain time while producers continue ingress.
- [ ] I apply Little's Law only in steady state with consistent metric scopes.
- [ ] I measure p50/p95/p99 alongside oldest outstanding age—never averages or queue depth alone.
- [ ] I use paced/open-loop load and track missed slots when producers block.
- [ ] I keep delivery mode, transactions, payloads, concurrency, and network constant when comparing brokers.
- [ ] I understand Classic `producerFlowControl`, `systemUsage`, `ProducerWindowSize`, and sync/async sends.
- [ ] I distinguish Artemis `PAGE`, `BLOCK`, `FAIL`, `DROP`, page limits, and producer credits.
- [ ] I know `consumerWindowSize` and Classic prefetch govern consumer buffers, not total broker capacity.
- [ ] I monitor memory, store, paging/disk, producer wait, consumer commits, and DLQ/expiry.
- [ ] I never disable persistence/security/sync durability in production-like benchmarks.
- [ ] I run a post-burst/overload drain phase and verify oldest age returns inside SLO.
- [ ] I enforce safety limits, isolated runIds/queues, and approved lab cleanup.
- [ ] I report capacity by completed throughput and headroom, not send attempts.

## 17. Technical Decision Summary

- **Steady load:** proves the system handles normal ingress with stable backlog/latency and headroom.
- **Burst:** proves buffers absorb finite ingress–service gaps and backlog drains before the deadline.
- **Sustained overload:** proves appropriate `BLOCK`/`PAGE`/`FAIL` protections, upstream receives backpressure or explicit errors, and no messages are silently dropped.
- **Classic:** watch destination `memoryLimit`, broker `systemUsage`, `producerFlowControl`, sync/async send modes, and producer window.
- **Artemis:** choose `address-full-policy` per contract, set `max-size-bytes`, page/disk limits, and producer/consumer windows purposefully.
- **Capacity:** derive from **measured completed rate**; check backlog, tail latency, resource saturation, and drain time. When producers block, a flat queue does not mean the offered rate was satisfied.

## 18. Official References

1. [ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control) — per-producer flow control, `ProducerWindowSize`, `sendFailIfNoSpace`, `systemUsage`.
2. [ActiveMQ Classic — Performance Tuning](https://activemq.apache.org/components/classic/documentation/performance-tuning) — async publishing, consumer prefetch, optimized acknowledge, and persistence.
3. [ActiveMQ Classic — Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies) — `producerFlowControl`, `memoryLimit`, cursors, and store usage.
4. [ActiveMQ Artemis 2.57 — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html) — consumer/producer windows, byte credits, and `BLOCK`.
5. [ActiveMQ Artemis 2.57 — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html) — `max-size-bytes`, `address-full-policy`, page limits, and disk.
6. [ActiveMQ Artemis 2.57 — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html) — wildcard address settings, `max-size-bytes`, policies, and slow-consumer settings.
7. [ActiveMQ Artemis 2.57 — Performance Tuning](https://artemis.apache.org/components/artemis/documentation/latest/perf-tuning.html) — journal/storage, transaction batching, JMS, and transport tuning.
