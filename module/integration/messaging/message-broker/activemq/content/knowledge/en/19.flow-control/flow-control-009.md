# Tuning Timeouts, Consumer Count, and Prefetch Using Real Measurements

> **Chapter:** Flow Control  
> **Scope:** ActiveMQ Classic and ActiveMQ Artemis, focusing on **measurement-driven tuning** for JMS queues with multiple consumers. This lesson applies to module `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` covering Java producers/consumers, ACKs, transactions, redelivery, DLQs, and reliable broker operations.  
> **Objective:** Identify which timeout is causing trouble, calculate consumer count from arrival rate and service time, distinguish Classic prefetch from Artemis consumer windows, design A/B experiments with before/after metrics, and choose settings based on latency/throughput/fairness rather than guesswork.

## 1. Real-World Problem: Queue Grows, Yet More Workers May Not Be What You Need

The Invoice service receives jobs on queue `lab.tuning.jobs`. During peak hours, incoming messages jump from 50 to 120 messages/second. Four workers are running, yet p95 queue age climbs from 2 seconds to 40 seconds while one worker sits nearly idle.

There are **at least four distinct possible causes**:

1. **Insufficient actual processing capacity:** total ACKs/second remain below enqueues/second over an extended period.
2. **Uneven distribution:** a slow worker holds many pre-dispatched messages in its prefetch/consumer buffer while a fast worker cannot pull the held items.
3. **Shared resource bottleneck:** DB pool, downstream API, disk journal, or broker paging has hit its limit. Adding consumers can make throughput **drop**.
4. **Misconfigured timeouts:** workers treat `receive(100)` returning `null` as a broken connection, tiny send timeouts trigger duplicate retries, or infinite HTTP waits hold JMS transactions unACKed.

```mermaid
flowchart TD
    A["Queue age / backlog growing"] --> B{"ACK/s < enqueue/s sustained?"}
    B -->|"Yes"| C{"DB/API/broker already saturated?"}
    C -->|"No"| D["Measure service time, try adding consumers"]
    C -->|"Yes"| E["Fix bottleneck, do not just add workers"]
    B -->|"No"| F{"High in-flight, skewed worker distribution?"}
    F -->|"Yes"| G["Try smaller prefetch/window"]
    F -->|"No"| H["Inspect bursts, retries, DLQ, TTL, and measurement"]
    D --> I["A/B test: throughput, p95 queue age, errors"]
    G --> I
    E --> I
```

**There is no universal optimal preset like "prefetch=1, 10 workers, timeout=30s".** Every change needs a hypothesis, reproducible workload, baseline metrics, single-variable isolation, acceptance criteria, and a rollback plan.

## 2. Minimum Measurements Before Touching Configuration

### 2.1. Measure Four Distinct Durations Accurately

A job passes through these milestones:

```text
Producer creates job
  |---- queue waiting ----> Broker dispatches
  |---- client buffered --> Consumer receive/onMessage
  |---- processing ------> Business logic completes
  |---- ACK/commit ------> Broker confirms completion
```

| Quantity | Where Measured | Decision Supported |
| --- | --- | --- |
| **Queue age / end-to-end lag** | Time from event enqueue/creation to processing/ACK; broker management or job timestamp | Are SLAs met or is backlog accumulating? |
| **Receive wait** | Start of `receive(timeout)` until message or `null` returns | Is the worker truly starved or waiting on buffers/selectors/connections? |
| **Processing time** | Start of business logic until logic finishes (excluding ACK) | Per-worker capacity and downstream bottlenecks |
| **JMS commit/ACK latency** | Just before `context.commit()` until return or exception | Broker storage, network, flow control, and uncertain failure outcomes |

Measure **p50, p95, and p99** for each quantity. **Throughput (ACK/s)** and **queue age** matter more than raw queue message count alone; averages often hide long tail job latencies.

**Timestamp warning:** If producers and consumers run on different hosts with unsynchronized clocks, `System.currentTimeMillis()` deltas can be inaccurate. Prefer broker queue residency metrics or clock synchronization (NTP); for durations within the **same JVM**, use `System.nanoTime()`. `JMSTimestamp` marks when the provider stamped the message, not necessarily original business creation time.

### 2.2. Measure Rates by Delta, Not Cumulative Counters

Example from the broker:

```text
Time t0: messagesAdded=200,000; messagesAcknowledged=180,000
Time t1 after 60 seconds:
         messagesAdded=207,200; messagesAcknowledged=184,800

λ_in  = (207,200 - 200,000) / 60 = 120 msg/s
λ_ack = (184,800 - 180,000) / 60 =  80 msg/s
Backlog grows by roughly (120 - 80) × 60 = 2,400 messages
```

This calculation holds **within the measurement window**, ignoring expiry, moves, DLQs, auto-delete, and other exits. In production, reconcile those counters too. Especially note that `QueueSize` and `DeliveringCount`/`InFlightCount` are not necessarily disjoint sets to sum mechanically.

### 2.3. Corresponding Metrics on Classic vs. Artemis

| Question | ActiveMQ Classic — Web Console / JMX | Artemis — Console / JMX / Micrometer |
| --- | --- | --- |
| How many consumers connected? | `ConsumerCount` | `consumerCount` / `consumer.count` |
| Messages added vs. ACKed? | `EnqueueCount`, `DequeueCount` | `messagesAdded`, `messagesAcknowledged` / `messages.added`, `messages.acknowledged` |
| How many dispatched, unACKed? | `InFlightCount` | `deliveringCount` / `delivering.message.count` |
| Current backlog? | `QueueSize` | `messageCount` / `message.count` |
| Messages waiting for retry? | Version-dependent scheduled/redelivery metrics | `scheduledCount` |
| Poison failures? | DLQ metrics, `ExpiredCount` | `messagesKilled`, DLQ, expiry metrics |
| Resource bottleneck? | `MemoryPercentUsage`, `StorePercentUsage`, `TempPercentUsage` | Address size/pages, disk, journal, paging, and address-full policy |
| How is work split across workers? | Consumer subscriptions, dispatch/in-flight, worker logs | `listConsumers`: `messagesDelivered`, `messagesAcknowledged`, `messagesInTransit` |

Sample metrics **every 5–15 seconds** over a sufficiently long window, recording broker/client versions and load conditions. If the broker resets counters or restarts, never take deltas across the reset boundary.

## 3. Timeouts: Similar Names Controlling Entirely Different Things

Timeout tuning works only when you know **what is being waited on**. The following timeouts do not substitute for one another.

| Timeout / Mechanism | Applied At | When Expired | Does NOT Mean |
| --- | --- | --- | --- |
| **`receive(2000)`** | Synchronous JMS consumer | Returns `null` if no message arrives within the wait | Broker disconnected; job failed; must roll back |
| **Send/blocked-call timeout** | Client waiting for broker send/commit response | May throw exception or report uncertain outcome | Broker definitely never received/committed message |
| **Connection TTL/heartbeat** | Detecting dead peer/network | Cleans up session, notifies listener, or triggers reconnect/failover per client | Maximum allowed processing time per job |
| **Business HTTP/DB timeout** | External calls inside consumer | Business task may error or become uncertain | JMS automatically ACKs/rolls back for the app |
| **Redelivery delay** | Broker retry after rollback | Delays next delivery attempt | Timeout waiting on `receive()` |
| **Message TTL** | Producer sends message with expiration | Message may expire before processing | Timeout of the `send()` call itself |

### 3.1. `receive(timeout)`: Wait Time for Messages, Not Processing SLA

```java
Message message = consumer.receive(2000);
if (message == null) {
    // No delivery during this poll window.
    // Can run housekeeping, check shutdown flag, or keep waiting.
    return;
}
process(message);
session.commit();
```

If the queue is empty, returning `null` after 2 seconds is normal behavior. Lowering `receive` from 2,000 ms to 10 ms **does not make the broker push messages faster**, yet can wake/log/poll the worker excessively and burn CPU. Set `receive(timeout)` to balance periodic shutdown/health checks against avoiding busy-wait spinning.

- `receiveNoWait()` returns immediately if no message is ready; unsuitable for spin loops without sleep/backoff.
- Timeout-free `receive()` can suit listeners/long-lived workers with proper shutdown handling; in loops polling a stop flag, a finite timeout gives cleaner exits.
- If `receive(timeout)` keeps returning `null` despite a queue backlog, check selectors, `connection.start()`, ACLs, scheduled messages, routing, and **messages sitting in another worker's prefetch** before raising the timeout.

### 3.2. Send Timeouts in Classic

ActiveMQ Classic's OpenWire client exposes:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

// Milliseconds: caps wait time for eligible send responses.
factory.setSendTimeout(10000);

// To observe blocked producers clearly in lab, force sync sends.
factory.setAlwaysSyncSend(true);
```

Client-side `setSendTimeout(10000)` **differs** from `sendFailIfNoSpaceAfterTimeout` in Classic broker `<systemUsage>`. The broker can block producers when destination memory/store/temp usage hits thresholds; the client timeout can throw an error if waiting too long. Never tweak timeouts to "fix" a full disk; inspect ACK throughput, producer flow control, and quotas.

Classic `failover:(...)` transport has its own `timeout` option capping how long sends wait while disconnected during failover. It does not replace JDBC/HTTP timeouts or guarantee "the send definitely failed." Configure it only when you understand your reconnect and transaction strategies.

### 3.3. Timeouts on the Artemis Core Client

Example connection URI for the **Artemis Jakarta JMS client using Core protocol**:

```text
tcp://127.0.0.1:61616?consumerWindowSize=0&callTimeout=30000&connectionTTL=60000&clientFailureCheckPeriod=30000
```

Meanings:

- `callTimeout=30000`: caps wait time for certain synchronous broker calls requiring a response. On failure, transaction outcome may be **uncertain**; never assume the server did not commit.
- `connectionTTL=60000`: how long the broker keeps a connection alive without valid data/heartbeats; **not** the max time a worker may spend processing a message.
- `clientFailureCheckPeriod=30000`: client heartbeat/failure-check interval; never arbitrarily set it higher than TTL.
- `consumerWindowSize=0`: client pre-receive buffer size; **not** a timeout.

These values are **examples distinguishing parameter categories**, not general production defaults/tuning recommendations. Verify compatibility with your 2.x client, transport, SSL, and actual broker version.

### 3.4. Choosing Timeouts from Latency Distributions

Suppose p95 JMS commit = 40 ms, p99 = 180 ms, yet 1% of requests stall for 5 seconds during disk flushes. A `callTimeout=100ms` will time out **many legitimate transactions**, while `callTimeout=5 minutes` hides outages and holds threads too long.

Proper workflow:

1. Collect **p99/p99.9**, reasonable maximums, and timeout rates under both normal and peak load.
2. Define **end-to-end budgets**: an inbound API request limited to 5 seconds does not mean an async job is capped at 5 seconds; queue age SLA might be 60 seconds.
3. Pick a timeout **above normal jitter yet short enough to detect faults**, aligned with retries, circuit breakers, and error budgets.
4. Test network delays/failovers: record **uncertain outcomes** on send/commit; retry with a stable `eventId` and idempotent consumers.
5. When external HTTP/DB calls outlast expected processing, **tune timeouts at that layer**, not merely JMS `receive(timeout)`.

## 4. Consumer Count: Sizing from Processing Rate and Verifying Against Real Throughput

Let:

- `λ` be the queue arrival rate (messages/second) in the measurement window.
- `S` be the **mean service time per message in one worker**, including business work and measured JMS ACK/commit overhead.
- `μ = 1/S` be one sequential worker's theoretical capacity (messages/second).
- `N` be the number of independent consumers, each with its own `Session`/`JMSContext`.
- `ρ_target` be the target utilization, e.g., **0.7**, leaving margin for variance.

Initial estimate:

\[
N_{\mathrm{start}} = \left\lceil \frac{\lambda\, S}{\rho_{\mathrm{target}}}\right\rceil.
\]

**Example:** `λ = 120 msg/s`; mean job time 40 ms = 0.04 s; target `ρ=0.7`:

\[
N_{\mathrm{start}}=\left\lceil\frac{120\times0.04}{0.7}\right\rceil=7.
\]

Seven consumers is only an **initial hypothesis**, not proof SLAs will be met. The formula assumes each consumer processes sequentially and relatively independently; if all seven contend on a small DB pool or hot lock, throughput will not scale linearly. Never plug **p95 service time** in place of the mean and treat the result as exact capacity; p95 belongs to tail-latency/SLA checks.

### 4.1. When Does Adding Consumers Help vs. Hurt?

| Observation | Evidence-Based Action |
| --- | --- |
| `ACK/s < enqueue/s`, DB/API/CPU have headroom, workers near high utilization | Step up `N` incrementally (1 → 2 → 4 → 6) and re-measure |
| ACK/s rises with `N` and p95 queue age drops | Continue until SLA/cost target is met |
| Raising `N` leaves ACK/s flat while DB pool hits 100% | Stop scaling workers; fix DB/pool/SQL bottleneck |
| High in-flight while fast workers sit idle | Try reducing prefetch/window before raising `N` |
| Redelivery, DB deadlocks, API timeouts rise with `N` | Lower `N` or reduce downstream concurrency |
| Messages grouped by `JMSXGroupID`, one group is hot | Adding workers cannot split a hot group; revisit partitioning/keys |

**One JMS `Session` cannot be used concurrently across multiple threads.** `N` independent consumers require `N` separate `Session`/`JMSContext` instances (or a properly managed listener container). Never share one `JMSContext` across Java threads thinking you increased consumer concurrency.

### 4.2. Little's Law: Use Only Under Valid Conditions

When the system is in **steady state**, Little's Law approximates:

\[
L=\lambda_{\mathrm{throughput}}\times W
\]

where `L` is the average work items in a consistent scope (queued + in-processing if measuring end-to-end), `W` is average time within the **exact same scope**, and `λ` is actual completed throughput. Never treat the formula as a guarantee during unbounded backlog growth or mix queue depth with processing time alone.

To project sustained overload, use `dQ/dt ≈ enqueue/s - ACK/s` directly (accounting for expiry/DLQ where applicable).

## 5. Prefetch Levels: Classic Counts Messages, Artemis Counts Bytes

### 5.1. Classic OpenWire `consumer.prefetchSize`

ActiveMQ Classic typically defaults to a large queue prefetch (5.x docs cite `1000` messages) to minimize round trips. With fast workers and tiny messages, large prefetch boosts throughput; with slow workers or heterogeneous speeds, it causes **message hoarding**.

```text
Queue holds 300 jobs
  |- Consumer A connects first, prefetch=300 -> buffer holds 300
  |- Consumer B arrives later -> no ready jobs left for B
  |- A handles 1 job/s, B handles 20 jobs/s -> whole system waits on A
```

An option for slow workers:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
factory.getPrefetchPolicy().setQueuePrefetch(1);

// Consumers from Connections on this factory use queue prefetch=1.
```

Or scoped to a single destination:

```java
Queue queue = session.createQueue(
        "lab.tuning.jobs?consumer.prefetchSize=1");
MessageConsumer consumer = session.createConsumer(queue);
```

Starting reference values to **test** (not universal presets):

- `prefetch=1`: slow workers, long jobs, better fairness; more broker/client chatter.
- `prefetch=10` or `50`: compromise buffering a small batch; measure throughput.
- `prefetch=1000`: fits very fast consumers, but risks hoarding and skewed splits.
- `prefetch=0`: **pull** mode on Classic, eliminating push buffering; has distinct dispatch/receive semantics and overhead, so test thoroughly before production use.

**`prefetch=1` does not guarantee a 50/50 split.** Faster workers still process more messages because they ACK and become eligible for work sooner.

### 5.2. Artemis Core `consumerWindowSize`

Artemis Core clients use **byte credits/windows**, not message counts:

```text
tcp://127.0.0.1:61616?consumerWindowSize=0
tcp://127.0.0.1:61616?consumerWindowSize=65536
tcp://127.0.0.1:61616?consumerWindowSize=1048576
```

- `0`: no client-side pre-receive buffer; queued messages can go to other consumers while this one is busy.
- `65536`: ~64 KiB window; how many messages fit depends on wire/broker message sizes.
- `1048576`: ~1 MiB, the default documented in modern Artemis for Core consumers when not overridden.
- `-1`: unbounded client-side buffering; **not recommended** as a default for slow jobs or widely varying message sizes.

Unit comparison:

| Setting | Unit | With 4 KiB Messages (Rough Estimate) | Meaning |
| --- | --- | --- | --- |
| Classic `prefetchSize=1` | messages | At most ~1 pre-granted delivery | Low-latency fairness, extra round trips |
| Classic `prefetchSize=100` | messages | Up to ~100 pre-granted deliveries | Better throughput potential; higher hoarding |
| Artemis `consumerWindowSize=65536` | bytes | Roughly dozens of messages depending on overhead | Byte-bounded credit window |
| Artemis `consumerWindowSize=0` | special mode | No prebuffering | Good baseline for slow-worker fairness |

Equivalent message counts in the table are **not guaranteed values**: message size includes headers/protocol framing, and exact credit consumption, dispatch, and ACKs depend on the provider.

### 5.3. When Is Changing Prefetch/Window Appropriate?

- **High in-flight and heavily skewed distribution** with slow workers: try lowering window/prefetch.
- **Noticeable broker round trips with ultra-fast processing and low worker CPU**: stepping up window/prefetch can raise throughput.
- **Message groups, exclusive consumers, or complex selectors**: unfair splits may stem from topology/routing rather than buffering.
- **Client RSS/heap climbing during large backlogs**: shrinking buffers can help, while also checking for consumer memory leaks.
- **Large ACK batches and transaction sizes**: evaluate together, because infrequent commits retain unACKed deliveries and mask window effects.

**Never alter prefetch, consumer count, and timeouts in the same experiment**, or you lose the ability to attribute effects to any single variable.

## 6. Designing a Repeatable Tuning Loop

### 6.1. Document Goals and Workload Conditions Explicitly

Example Invoice service requirements:

```text
SLA:                   p95 end-to-end processing lag < 10 seconds
Input burst:           120 jobs/s for 5 minutes
P95 business work:     80 ms
Success rate:          >= 99.9% before exhausting retries
Held constant:         payload schema, broker version, DB indexes, TLS
Resource limits:       8 vCPU worker node, DB pool of 32 connections
```

Across every test run, keep constant: message size distribution, producer rate pattern, ACK mode, event count, JVM count/CPU/memory limits, DB load, retry policy, and broker storage. Clear the **test queue** backlog or assign distinct `runId`/destinations so old messages never contaminate measurements.

### 6.2. A/B Matrix and Stopping Criteria

The table below shows **hypothetical numbers illustrating analysis methodology, not actual benchmark outputs**:

| Test | Consumers | Classic Prefetch / Artemis Window | Measured ACK/s | Queue Age p95 | Peak Delivering | DB Pool Usage | Notes |
| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |
| A | 1 | 1000 / 1 MiB | 31 | 18.2 s | 220 | 15% | Too few workers |
| B | 4 | 1000 / 1 MiB | 115 | 5.8 s | 550 | 58% | Fast, but heavy pre-buffering |
| C | 4 | 1 / 0 bytes | 110 | 3.2 s | 5 | 55% | Better fairness/queue age, slight throughput dip |
| D | 8 | 1 / 0 bytes | 119 | 3.0 s | 9 | 97% | Near DB ceiling; extra workers add little |
| E | 4 | 10 / 64 KiB | 118 | 3.4 s | 60 | 60% | Likely balanced sweet spot |

**How to read it:** C vs. B trades a few percent ACK/s to slash client-held messages; D barely improves queue age while spiking DB contention; E may meet the SLA with lower CPU cost. **Do not compare Classic prefetch 10 directly with Artemis 64 KiB window as an equivalence**—they are simply candidate settings in different units.

Pick configurations based on **p95/p99 SLAs, steady throughput, errors, resource cost, and failover safety**, never peak throughput alone. If using autoscaling, add cooldowns and hysteresis thresholds to avoid flapping on brief bursts.

### 6.3. Seven-Step Tuning Process

1. **Baseline:** collect at least several peak windows covering enqueue/s, ACK/s, p95 lag, p99 processing, queue depth, in-flight, DLQ, CPU, and DB connection wait.
2. **Identify bottleneck:** if CPU/DB is saturated, fix the bottleneck first; if ACK/s is low while workers have spare capacity, examine consumer count and dispatch.
3. **Change one variable:** e.g., keep `N=4` and timeouts fixed while changing only `consumerWindowSize=1MiB → 0`.
4. **Warm up:** let JVM/JIT, connection pools, and broker buffers stabilize; re-measure under identical load.
5. **Compare distributions:** check not just aggregate throughput, but per-worker ACK/s, p95 job age, and delivering counts.
6. **Controlled failure test:** kill a worker mid-processing and observe redelivery, queue age, and commit errors. Keep `eventId` stable to avoid duplicate side effects.
7. **Decide:** pick the setting meeting SLAs with margin and reasonable cost, record version/config, roll out via canary, and retain a rollback plan.

## 7. Hands-On Artemis Benchmarking with Java 17 / Jakarta JMS

The lab uses the **ANYCAST** queue `lab.tuning.jobs` on Artemis. The producer emits at a configurable rate; each worker runs in **a separate JVM/terminal**, processing sequentially inside a transacted `JMSContext` and printing p50/p95/p99 latencies after the run window. Keep the code identical while varying worker count or `consumerWindowSize`; **never alter ACK logic** mid-comparison.

### 7.1. Artemis Broker

Place inside **existing** `<addresses>` under `<core>` in `broker.xml`:

```xml
<addresses>
    <address name="lab.tuning.jobs">
        <anycast>
            <queue name="lab.tuning.jobs">
                <durable>true</durable>
            </queue>
        </anycast>
    </address>
    <address name="lab.tuning.DLQ">
        <anycast>
            <queue name="lab.tuning.DLQ"/>
        </anycast>
    </address>
</addresses>
```

Add the rule to existing `<address-settings>`:

```xml
<address-settings>
    <address-setting match="lab.tuning.jobs">
        <redelivery-delay>1000</redelivery-delay>
        <max-delivery-attempts>5</max-delivery-attempts>
        <dead-letter-address>lab.tuning.DLQ</dead-letter-address>
    </address-setting>
</address-settings>
```

These two XML blocks are **snippets to merge**. Never create duplicate `<addresses>`/`<address-settings>` sections if they already exist, and never add them to a production broker carrying live data. The broker must allow Core client connections at `tcp://127.0.0.1:61616`; the lab account needs SEND/CONSUME permissions, and broker persistence should be enabled for persistent tests. Do not artificially throttle disk space during prefetch/concurrency benchmark runs.

### 7.2. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>artemis-tuning-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.38.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The version is a **concrete milestone for the example**, not a claim it is the latest release. Artemis Jakarta client uses `jakarta.jms`; Classic 5.x in Section 8 uses `javax.jms`—never mix imports or dependencies when compiling.

### 7.3. Java: Producer, Worker, and Percentile Statistics

Create `src/main/java/example/messaging/TuningLab.java`:

```java
package example.messaging;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class TuningLab {
    private static final String QUEUE = "lab.tuning.jobs";
    private static final int SEND_BATCH = 50;

    private TuningLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                    "Usage: seed <count> <payloadBytes> <pauseMs> | "
                    + "worker <id> <processMs> <durationSec> <receiveMs>");
        }

        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL",
                "tcp://127.0.0.1:61616?consumerWindowSize=0");
        String user = required("BROKER_USER");
        String pass = required("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(brokerUrl);

        switch (args[0]) {
            case "seed" -> {
                if (args.length != 4) {
                    throw new IllegalArgumentException(
                            "seed <count> <payloadBytes> <pauseMs>");
                }
                int count = Integer.parseInt(args[1]);
                int payloadBytes = Integer.parseInt(args[2]);
                long pauseMs = Long.parseLong(args[3]);
                if (count < 1 || count > 100_000
                        || payloadBytes < 1 || payloadBytes > 65_536
                        || pauseMs < 0 || pauseMs > 10_000) {
                    throw new IllegalArgumentException("Invalid seed args");
                }
                seed(factory, user, pass, count, payloadBytes, pauseMs);
            }
            case "worker" -> {
                if (args.length != 5) {
                    throw new IllegalArgumentException(
                            "worker <id> <processMs> <durationSec> <receiveMs>");
                }
                String id = args[1];
                long processMs = Long.parseLong(args[2]);
                long durationSec = Long.parseLong(args[3]);
                long receiveMs = Long.parseLong(args[4]);
                if (id.isBlank() || processMs < 0 || processMs > 60_000
                        || durationSec < 1 || durationSec > 3600
                        || receiveMs < 1 || receiveMs > 30_000) {
                    throw new IllegalArgumentException("Invalid worker args");
                }
                worker(factory, user, pass, id, processMs,
                       durationSec, receiveMs);
            }
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + args[0]);
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }

    private static void seed(ConnectionFactory factory, String user,
                             String pass, int count, int bytes, long pauseMs)
            throws Exception {
        try (JMSContext ctx = factory.createContext(
                user, pass, JMSContext.SESSION_TRANSACTED)) {
            Queue destination = ctx.createQueue(QUEUE);
            JMSProducer producer = ctx.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);
            byte[] payload = new byte[bytes];
            Arrays.fill(payload, (byte) 'x');
            String runId = UUID.randomUUID().toString();

            Samples sendTime = new Samples();
            Samples commitTime = new Samples();

            try {
                for (int i = 1; i <= count; i++) {
                    jakarta.jms.BytesMessage msg = ctx.createBytesMessage();
                    msg.writeBytes(payload);
                    msg.setStringProperty("runId", runId);
                    msg.setIntProperty("sequence", i);
                    msg.setLongProperty("sentAtEpochMs",
                                        System.currentTimeMillis());

                    long t0 = System.nanoTime();
                    producer.send(destination, msg);
                    sendTime.add(System.nanoTime() - t0);

                    if (i % SEND_BATCH == 0) {
                        long c0 = System.nanoTime();
                        ctx.commit();
                        commitTime.add(System.nanoTime() - c0);
                    }
                    if (pauseMs > 0) {
                        Thread.sleep(pauseMs);
                    }
                }
                if (count % SEND_BATCH != 0) {
                    long c0 = System.nanoTime();
                    ctx.commit();
                    commitTime.add(System.nanoTime() - c0);
                }
                System.out.printf(
                    "SEED DONE runId=%s count=%d bytes=%d pauseMs=%d%n",
                    runId, count, bytes, pauseMs);
                sendTime.print("producer.send latency");
                commitTime.print("producer.commit latency");
            } catch (Exception failure) {
                ctx.rollback(); // previously committed batches remain
                throw failure;
            }
        }
    }

    private static void worker(ConnectionFactory factory, String user,
                               String pass, String id, long processMs,
                               long durationSec, long receiveMs)
            throws Exception {
        try (JMSContext ctx = factory.createContext(
                user, pass, JMSContext.SESSION_TRANSACTED)) {
            JMSConsumer consumer = ctx.createConsumer(ctx.createQueue(QUEUE));

            Samples receiveWait = new Samples();
            Samples service = new Samples();
            Samples commit = new Samples();
            Samples age = new Samples();
            long processed = 0;
            long emptyPolls = 0;
            long start = System.nanoTime();
            long deadline = start + durationSec * 1_000_000_000L;

            System.out.printf("[%s] READY processMs=%d receiveMs=%d%n",
                              id, processMs, receiveMs);

            while (System.nanoTime() < deadline) {
                long r0 = System.nanoTime();
                Message msg = consumer.receive(receiveMs);
                receiveWait.add(System.nanoTime() - r0);

                if (msg == null) {
                    emptyPolls++;
                    continue; // receive timeout is not a JMS error
                }

                try {
                    String runId = msg.getStringProperty("runId");
                    int sequence = msg.getIntProperty("sequence");
                    long sent = msg.getLongProperty("sentAtEpochMs");

                    // Message age is meaningful only when clocks are synchronized.
                    long ageMs = Math.max(0, System.currentTimeMillis() - sent);
                    age.add(ageMs * 1_000_000L);

                    long s0 = System.nanoTime();
                    Thread.sleep(processMs);  // simulate business work
                    service.add(System.nanoTime() - s0);

                    long c0 = System.nanoTime();
                    ctx.commit(); // one JMS transaction/ACK per message
                    commit.add(System.nanoTime() - c0);

                    processed++;
                    if (processed % 100 == 0) {
                        System.out.printf(
                            "[%s] committed=%d lastRun=%s seq=%d%n",
                            id, processed, runId, sequence);
                    }
                } catch (InterruptedException stop) {
                    ctx.rollback();
                    Thread.currentThread().interrupt();
                    break;
                } catch (Exception processingError) {
                    ctx.rollback();
                    System.err.printf("[%s] ROLLBACK: %s%n",
                            id, processingError.toString());
                }
            }

            double elapsedSec =
                    Math.max(0.001, (System.nanoTime() - start) / 1e9);
            System.out.printf(
                "[%s] RESULT acked=%d ackRate=%.2f/s emptyPolls=%d%n",
                id, processed, processed / elapsedSec, emptyPolls);
            receiveWait.print("receive wait");
            service.print("business service");
            commit.print("JMS commit");
            age.print("message age at receive (approx)");
        }
    }

    private static final class Samples {
        private final List<Long> nanos = new ArrayList<>();

        void add(long sampleNanos) {
            nanos.add(sampleNanos);
        }

        void print(String label) {
            if (nanos.isEmpty()) {
                System.out.println(label + ": n=0");
                return;
            }
            List<Long> sorted = new ArrayList<>(nanos);
            Collections.sort(sorted);
            System.out.printf(
                "%s: n=%d p50=%.3fms p95=%.3fms p99=%.3fms%n",
                label, sorted.size(), percentile(sorted, 50),
                percentile(sorted, 95), percentile(sorted, 99));
        }

        private static double percentile(List<Long> sorted, int pct) {
            int pos = (int) Math.ceil(sorted.size() * pct / 100.0) - 1;
            pos = Math.max(0, Math.min(pos, sorted.size() - 1));
            return sorted.get(pos) / 1_000_000.0;
        }
    }
}
```

**Measurement Limitations of the Demo:**

- Each `worker` command runs one transacted `JMSContext` **in a separate JVM** with exactly one consumer; multiple terminals create competing consumers on the same queue.
- `System.nanoTime()` measures *intra-process elapsed time*. `sentAtEpochMs` uses producer/consumer system clocks, which only approximates queue age when host clocks are synchronized; client buffering also contributes.
- `receiveWait` includes `null` timeouts; **never** add this percentile to service time as a per-job end-to-end figure. Service distribution is recorded only when a message arrives.
- `processMs` is simulated sleep and **does not** capture DB lock contention. Validate findings against real workloads before production tuning.
- Producer commits every 50 messages. `send()` and `commit()` have distinct latencies; changing session mode or batch size changes the experiment, so keep them fixed during A/B runs.
- If `commit()` fails due to a network error, never assume the message went unprocessed: this demo has no business side effects, whereas real apps need a stable `eventId` and idempotency.
- The `Samples` list keeps every sample in memory solely for learning simplicity; long load tests must use bounded histograms like HdrHistogram/Micrometer rather than storing unbounded samples.

### 7.4. Running the Experiments

Set `BROKER_USER`/`BROKER_PASSWORD` in each terminal. On Windows PowerShell, keep Maven commands on **one line**; the examples below are cross-platform one-liners.

**Test N=1, window 0:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.TuningLab -Dexec.args="worker A 40 45 2000"
mvn -q compile exec:java -Dexec.mainClass=example.messaging.TuningLab -Dexec.args="seed 3000 2048 5"
```

Run these two commands in **two separate terminals**: start the worker first, then seed from the other terminal to generate roughly 200 messages/second **assuming the producer is not constrained by send/commit**. Because the worker spends ~40 ms/job, theoretical capacity for one worker is ~25 jobs/second and a substantial backlog builds up during seeding.

**Test N=4:** After clearing/recording the N=1 backlog, open four worker terminals A/B/C/D with `worker X 40 45 2000`, then seed a fresh run. Collect per-worker `ackRate`, broker aggregate ACK/s, p95 age, and `deliveringCount` over time.

**Test window:** Keeping N=4, set each terminal's URL to:

```text
BROKER_URL=tcp://127.0.0.1:61616?consumerWindowSize=1048576
```

Re-run the same workload, then switch back to:

```text
BROKER_URL=tcp://127.0.0.1:61616?consumerWindowSize=0
```

**If A and B differ**, do not rush to declare one window universally faster. Compare per-worker distribution, ACK throughput, queue age, and memory. With nearly uniform `processMs=40`, skew from differing worker speeds may stay subtle; deliberately make A slow (`processMs=200`) and B/C/D fast (`processMs=20`) to see buffering effects clearly.

**Test receive timeout:** Keep N, window, and producer fixed, and change `receiveMs=2000` to `100`. Record `emptyPolls`, worker CPU when idle, and shutdown responsiveness; **do not expect** throughput to jump just from shorter polling. On a full queue with few `null` polls, the difference may be tiny.

**Note for fair experiments:** Use a dedicated lab queue or drain leftover messages after confirming no active consumers remain; never purge production queues. If 2,000 messages remain from an earlier run, the next measurement will be polluted by stale backlog; track runs via `runId` and broker counters.

## 8. Applying the Same Principles to Classic

You cannot reuse the Jakarta JMS/Artemis code above verbatim on Classic 5.x clients because APIs and imports differ. However, the **measurement methodology and A/B workflow** remain identical.

### 8.1. Java `javax.jms` and Classic Prefetch

```java
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;

import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory cf =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
cf.getPrefetchPolicy().setQueuePrefetch(1);
cf.setSendTimeout(10000);

try (Connection connection = cf.createConnection(user, password)) {
    Session session = connection.createSession(
            true, Session.SESSION_TRANSACTED);
    try {
        Queue queue = session.createQueue("lab.tuning.jobs");
        MessageConsumer consumer = session.createConsumer(queue);
        connection.start();
        try {
            Message msg = consumer.receive(2000);
            if (msg != null) {
                process(msg);  // application business method
                session.commit();
            }
        } finally {
            consumer.close();
        }
    } finally {
        session.close();
    }
}
```

The snippet above is an **integration excerpt**; `process(Message)` must be supplied by the application. To run standalone, substitute `Thread.sleep(...)` and handle exceptions/rollbacks in a matching `catch` block. In production, never omit the rollback path when business code throws an exception.

### 8.2. Broker Resource Limits Can Cause Producer Timeouts

XBean XML snippet **inside existing `<broker>`** of Classic:

```xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue="lab.tuning.>"
                   producerFlowControl="true"
                   memoryLimit="4mb"/>
    </policyEntries>
  </policyMap>
</destinationPolicy>

<systemUsage>
  <systemUsage sendFailIfNoSpaceAfterTimeout="10000">
    <memoryUsage><memoryUsage limit="64 mb"/></memoryUsage>
    <storeUsage><storeUsage limit="256 mb"/></storeUsage>
    <tempUsage><tempUsage limit="128 mb"/></tempUsage>
  </systemUsage>
</systemUsage>
```

This is an **excerpt**; never insert duplicate `<destinationPolicy>`/`<systemUsage>` blocks if the file already has them. `sendFailIfNoSpaceAfterTimeout` is how the broker handles resource exhaustion; it is **not synonymous** with client-side `cf.setSendTimeout(...)`. If producers block because store is full or consumers ACK too slowly, raising timeouts only delays error visibility; solve the actual resource/bottleneck.

## 9. Controlled Tuning in Production

### 9.1. Changes Must Have Rollback Criteria

Example canary configuration:

```text
Change:             Artemis consumerWindowSize 1MiB -> 64KiB
Target:             10% of invoice-worker instances
Observation load:   at least one peak window matching baseline
Preserved SLO:      queue-age p95 < 10s
Rollback triggers:  ACK/s drops > 10% for over 10 minutes,
                    p99 processing rises > 20%,
                    abnormal redelivery/DLQ spike
Control group:      90% of workers remain on prior config
```

Canaries sharing the **same queue** may not be completely statistically independent because instances compete for messages; for rigorous comparisons, use two test queues with matching workloads or a reproducible load generator. Avoid drawing conclusions from a single peak with a different message-size profile.

### 9.2. Graceful Shutdown and Scaling

During scale-down or rolling deployments:

1. Stop accepting new work upon receiving a shutdown signal.
2. Wait for in-flight messages to finish processing, then JMS commit/ACK on success.
3. If the grace period expires, roll back/close so the broker can redeliver per policy.
4. Never ACK before committing the DB; if a crash happens between DB commit and JMS ACK, another consumer may reprocess the message, requiring idempotency.
5. Size `terminationGracePeriodSeconds` (or equivalent) to **p99 processing + commit**, not solely `receive(timeout)`; never make grace periods infinite.

Adding consumers does not guarantee lower latency if messages are grouped by `JMSXGroupID` or downstream caps concurrency. Monitor **active group count**, idle consumers, and per-worker ACK skew.

### 9.3. Do Not Optimize by Compromising Safety

- Never switch `SESSION_TRANSACTED` to `AUTO_ACKNOWLEDGE` just to boost throughput without assessing the message-loss window after synchronous `receive`.
- Never set `consumerWindowSize=-1` for slow workloads or unbounded message sizes just because a short benchmark looks fast.
- Never set tiny send/call timeouts to "retry quickly" when the broker is overloaded: that triggers retry storms and duplicates.
- Never disable producer flow control or set disk limits above actual storage capacity.
- Never change consumer counts while ignoring DB max connections, external API rate limits, DLQs, and non-idempotent side effects.

## 10. Verification Exercises with Reference Answers

### Exercise 1 — Which Timeout Needs Fixing?

A worker uses `receive(100)`. The queue is empty for 15 minutes, logging "Connection lost" every 100 ms with high CPU, while the broker is healthy.

**Task:** Identify the logic bug and how to fix `receiveMs`/the loop. Are network timeouts or `redelivery-delay` involved?

*Reference answer:* `receive(100)` returning `null` when empty is normal; never log it as a connection error. Raise `receive` timeout (e.g., 2 seconds), and check stop flags/backoff when idle. Heartbeats and redelivery delays do not need changes.

### Exercise 2 — Calculate Initial Consumer Count `N`

Input `λ=120 msg/s`, mean service+commit `S=40ms`, target utilization `ρ=70%`.

**Task:** Compute initial consumer count and list three real-world reasons that number may prove insufficient.

*Reference answer:* `ceil(120×0.04/0.7)=7`. Does not account for DB bottlenecks, p99 tail latency, message grouping, prefetch hoarding, or failures/retries.

### Exercise 3 — Fast Worker Idle While Queue Still Has Messages

Classic has worker A with `prefetch=1000` processing 1 job/s; worker B starts later at 30 jobs/s yet gets no work. The queue reports many in-flight messages.

**Task:** Which setting should be tested first, which metrics compared, and should `receive(timeout)` on B be increased?

*Reference answer:* Lower Classic queue prefetch to 1 or 10 for slow workers, and start both workers before the producer in the test; measure in-flight, per-worker ACK/s, and queue age. Raising `receive` timeout will not free messages already prefetched to A.

### Exercise 4 — Artemis Window Measured in Bytes

An Artemis worker handles 4 KiB payloads with `consumerWindowSize=65536`. Does the window correspond to exactly 16 messages?

*Reference answer:* No; the window counts byte credits, and headers/metadata/protocol framing plus implementation details affect consumption. 16 is only a rough raw-payload estimate. Measure actual buffered and delivering counts.

### Exercise 5 — When Raising `N` Is Wrong

Scaling from `N=4` to `N=8` boosts ACK/s by only 2%, drives DB pool usage to 100%, increases deadlocks/timeouts, and leaves p95 queue age nearly unchanged.

**Task:** Keep eight workers or roll back? Which bottleneck should be investigated?

*Reference answer:* Roll back or stop scaling `N`, and investigate DB locks, pool size, SQL, and downstream limits. Extra workers worsen contention and redeliveries.

### Exercise 6 — Network Error During JMS Commit

A producer sends transacted JMS; `commit()` times out. The application immediately generates a new event ID and resends.

**Task:** Why is this a design bug? Would a larger timeout guarantee zero duplicates?

*Reference answer:* The commit outcome may be uncertain; assigning a new event ID makes consumers treat the retry as a brand-new event. Preserve a stable `eventId` from an outbox with idempotent consumers; size timeouts from p99/failover behavior rather than assuming timeouts equal rollbacks.

### Exercise 7 — Designing a Verifiable A/B Matrix

Run the Section 7 lab with `N=1/2/4`, `consumerWindowSize=0/65536/1048576`, and fixed `receiveMs=2000`. The producer sends `3000` messages of 2 KiB with 5 ms pause, and worker delay is 40 ms.

**Task:** Design a table tracking ACK/s, p95 queue age, per-worker count, empty polls, broker delivering count, and CPU. Pick a configuration by SLO rather than peak throughput.

*Reference answer:* Vary one variable at a time from a clean baseline, repeat runs, watch clock sync and actual producer rate; select the point meeting latency, throughput, and resource budgets, and verify behavior when a worker is killed before ACK.

## 11. Final Decision Checklist

Before promoting tuning changes to production, answer every question:

1. **Where and for how long** were enqueue rate, ACK rate, and p95/p99 queue age measured?
2. Are workers genuinely saturated or merely **starved by prefetch/window buffering**?
3. Should the timeout change target **receive**, **send/call**, **connection TTL**, or **external API**?
4. Does the `N` estimate using **mean service time** already include commit latency?
5. Does the new `N` degrade DB/API pools, disk journals, or DLQs?
6. Are Classic prefetch in **messages** and Artemis window in **bytes** kept strictly distinct?
7. Were identical code/ACK modes, payloads, and producer rates held constant across A/B runs?
8. Were **worker crashes, ambiguous commits, and redeliveries** tested with a stable business ID?
9. Do you have a canary, rollback thresholds, and lossless shutdown procedures?
10. After deployment, are metrics monitored across multiple peak periods?

## 12. Official References

1. Apache ActiveMQ Classic — [What is the Prefetch Limit For?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): message-based prefetch, Classic defaults, and slow consumer handling.
2. Apache ActiveMQ Classic — [I do not receive messages in my second consumer](https://activemq.apache.org/components/classic/documentation/i-do-not-receive-messages-in-my-second-consumer): large prefetch leaving late-joining consumers with no pending messages to dispatch.
3. Apache ActiveMQ Classic — [Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): memory/store/temp quotas, blocking producers, and resource exceptions.
4. Apache ActiveMQ Classic — [ActiveMQConnectionFactory Javadoc](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/ActiveMQConnectionFactory.html): `setSendTimeout`, `getPrefetchPolicy`, and sync/async sending.
5. Apache ActiveMQ Classic — [Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): `timeout` during failover sends and retries.
6. Apache ActiveMQ Artemis — [Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): `consumerWindowSize`, byte credits, zero-buffering mode `0`, and producer credits.
7. Apache ActiveMQ Artemis — [Detecting Dead Connections](https://artemis.apache.org/components/artemis/documentation/latest/connection-ttl.html): `connectionTTL`, `clientFailureCheckPeriod`, and liveness.
8. Apache ActiveMQ Artemis — [Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): queue/consumer attributes `messagesAdded`, `messagesAcknowledged`, `deliveringCount`.
9. Apache ActiveMQ Artemis — [Metrics](https://artemis.apache.org/components/artemis/documentation/latest/metrics.html): `message.count`, `delivering.message.count`, `messages.acknowledged`.
10. Jakarta Messaging — [Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/): `receive(timeout)`, Session transactions, acknowledgments, and message expiration.

> **Key Takeaway:** Flow-control tuning is a **measurement-driven experimental process**, not picking "nice" numbers. Timeouts make sense only at the exact layer being waited on; consumer count depends on **actual service capacity and real bottlenecks**; Classic prefetch and Artemis consumer windows control **message counts vs. byte credits differently**. The best configuration is the one meeting **p95/p99 queue age, ACK throughput, fairness, resource budgets, and redelivery safety** at an acceptable cost.
