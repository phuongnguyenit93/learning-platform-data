# Backpressure and the Relationship Between Send Rate, Processing Rate, and Backlog

> **Chapter:** Flow Control  
> **Scope:** ActiveMQ Classic and ActiveMQ Artemis in Java/JMS systems. The focus is on **actual rates, message backlog, producer throttling, and broker resource limits**. ACK, transaction, and DLQ mechanisms are mentioned only as needed to explain the flow.

## 1. Backpressure Occurs When Ingress Rate Exceeds Processing Capacity

Suppose the `order-api` service sends `GenerateInvoice` commands to a queue. During the day, the producer sends an average of **150 messages/second**, while the invoice worker group can only process and acknowledge **100 messages/second**. The broker can keep accepting messages for a while, but **50 messages/second** begin to accumulate.

```mermaid
flowchart LR
    P["Order API / Producer<br/>150 msg/s"] -->|"Actual send rate λ"| B["Broker queue<br/>Backlog grows +50 msg/s"]
    B -->|"Completion rate μ"| C["Invoice consumers<br/>100 msg/s"]
    B -.->|"Flow control if threshold reached"| P
```

This is the starting point of **backpressure**: instead of letting the backlog and resource consumption grow without bound, the system **propagates overload back to the source** by waiting, reducing credit, rejecting, rate limiting, or applying an intentional policy.

**Do not equate backpressure with message loss.** A producer blocked because the broker is full does not mean messages have disappeared. Conversely, a broker that still accepts messages to disk does not guarantee the system is stable: the backlog can keep growing until storage runs out.

### 1.1. Variables That Must Be Measured Accurately

| Symbol | Meaning | Recommended metric source |
|---|---|---|
| `λ_requested` | Rate the application **wants** to send (messages/s) | Incoming API requests, producer send attempts |
| `λ_admitted` | Rate of messages **accepted/committed by the broker** (messages/s) | Successful producer commits and broker enqueue rate |
| `μ_completed` | Rate of messages successfully processed and **ACKed/committed** by consumers (messages/s) | Dequeue/ACK rate and business success metric |
| `B` | Backlog / outstanding messages of the workflow | Queue metrics, distinguishing ready from in-flight |
| `C` | Number of workers or actual processing concurrency | Consumer count, concurrency limit |
| `S` | Processing time per message | Handler latency + DB/network dependencies |

When the broker is experiencing backpressure, `λ_requested` may keep rising while `λ_admitted` drops because producers are waiting. If you only look at the enqueue rate, you might mistakenly think load has decreased when in fact **callers are queuing up or timing out**.

## 2. The Backlog Equation: Numbers to Calculate Before Tuning

Over a sufficiently short measurement interval on the same queue, assuming no messages expire, are dropped, or are moved to a DLQ, we have:

\[
\Delta B \approx (\lambda_{\mathrm{admitted}}-\mu_{\mathrm{completed}})\Delta t
\]

or:

\[
\frac{dB}{dt}\approx \lambda_{\mathrm{admitted}}-\mu_{\mathrm{completed}}
\]

when the backlog is positive; `B` cannot be negative. When calculating precisely at the broker, adjust for flows leaving the queue that are **not business ACKs** (expiration, DLQ, administrator deletion), and do not double-count dispatched messages if the metric already includes them.

### 2.1. A 30-Minute Overload Problem

For example, the producer is admitted at **150 msg/s** and consumers successfully process **100 msg/s** continuously for 30 minutes.

\[
\Delta B=(150-100)\times30\times60=90\,000\ \text{messages}
\]

If each message has a payload of about **2 KiB**, the payload data alone is approximately:

\[
90\,000\times2\,048\ \text{bytes}\approx175.8\ \text{MiB}
\]

This is **not yet** the actual number of bytes consumed by the broker: metadata, indexes, journal/WAL, page files, replication, transactions, and queue/subscription references make the footprint significantly different.

### 2.2. When Traffic Drops, How Long Does It Take to Drain the Backlog?

After the peak, the producer drops to **60 msg/s**, while consumers still process **100 msg/s**. The ideal backlog drain rate is:

\[
100-60=40\ \text{messages/s}
\]

With `B_0=90\,000`:

\[
T_{\mathrm{drain}}\approx \frac{90\,000}{100-60}=2\,250\ \text{s}=37.5\ \text{minutes}
\]

This formula is **meaningful only if `μ > λ_admitted`** during the drain phase, rates are relatively stable, and there is no special workload such as a retry storm.

If `μ \le \lambda`, the backlog **cannot be drained by waiting**. Increasing disk space can prolong the time before failure, but it does not fix a rate imbalance.

### 2.3. Processing Rate Is Not Just the Number of Workers

A rough estimate for a uniform workload:

\[
\mu_{\mathrm{ideal}}\approx \frac{C}{E[S]}
\]

where `E[S]` is in seconds/message. For example, with four workers each taking an average of 40 ms, the ideal capacity is about 100 msg/s. However, if the downstream PostgreSQL database can handle only 70 updates/second, **actual capacity cannot exceed that bottleneck**.

```text
4 workers × (1 / 0.04 s) = 100 msg/s ideal
Database limit            =  70 commits/s
Actual throughput         ≤  70 msg/s
```

Increasing the consumer count from 4 to 12 in this case can increase DB lock contention and retries, making throughput **worse**.

### 2.4. Do Not Blindly Apply Little's Law to a Continuously Growing System

When the system is **stable** over a long period, you can refer to:

\[
L=\lambda W
\]

where `L` is the average number of messages within the measurement boundary, `λ` is the average throughput, and `W` is the average time spent within that boundary. To estimate **queue waiting time**, use the number of **waiting** messages—do not arbitrarily include in-flight/processing messages to derive queue latency.

If `λ > μ` persists, the backlog is growing and the system is **not in steady state**: do not apply this formula as if a fixed average waiting time existed.

## 3. Which Layers Does Backpressure Pass Through?

A system usually has multiple "buffers" in series. If you limit only one layer, the queue can simply shift to another layer.

```mermaid
flowchart LR
    U["HTTP requests<br/>upstream queue"] --> A["Producer threads<br/>bounded pool"]
    A --> N["JMS client / socket<br/>in-flight sends"]
    N --> B["Broker memory<br/>pending messages"]
    B --> D["Disk / paging / journal<br/>stored backlog"]
    D --> R["Consumer prefetch<br/>in-flight"]
    R --> W["Worker processing<br/>DB / HTTP"]
    W -->|"ACK / commit"| B
```

### 3.1. Producer-Side Backpressure

When the broker blocks or returns a send error due to hitting a limit, the duration of `send()` or `Session.commit()` may increase, or the call may fail, depending on the JMS client/transport and configuration.

**Do not assume every `send()` always blocks directly:** the client may buffer or send asynchronously, while synchronous operations or transaction commits are where the limit surfaces. Therefore, you must measure **both send latency and commit latency**.

### 3.2. Broker Memory Limits Differ from Disk Limits

The broker can control:

- Memory holding messages waiting for dispatch.
- Persistent storage or journal.
- Temporary storage / paging areas.
- Number of connections, sessions, producers/consumers, and credits/windows.

Allowing spill-to-disk or paging usually only **shifts pressure from RAM to disk** without eliminating the `λ-μ` gap. When disk space or I/O is exhausted, send/ACK times spike and the broker risks failing to serve normally.

### 3.3. Prefetch and Consumer Credit Are Not Producer Rate Controls

ActiveMQ Classic has prefetch; Artemis has per-client and per-protocol consumer windows/credits. They limit the number of messages **delivered to a consumer but not yet completed**, which is useful when consumers are slow.

Reducing prefetch from 1000 to 10 can reduce client-held messages and improve load balancing, but if the producer still sends 150 msg/s while consumers ACK only 100 msg/s, the backlog **still grows by 50 msg/s** on the broker. Prefetch does not create additional processing capacity.

### 3.4. End-to-End Flow Control Requires Propagating Feedback Upstream

If HTTP threads hold requests while `JMS send` is blocked, yet the server allows unlimited threads/requests to be created, the queue simply moves from the broker to the app server.

A better design:

1. Limit the number of in-progress requests and in-flight sends.
2. Set explicit timeouts for send/commit and for HTTP callers.
3. When out of capacity, return `429 Too Many Requests` or `503 Service Unavailable` per the API contract (do not retry indefinitely).
4. If retries are needed, use exponential backoff + jitter + a cap on total attempts/age.
5. Measure rejected requests, send latency, and queue depth—not just the number of messages accepted by the broker.

**Do not return an HTTP success ACK ("order received") when you are not sure the JMS message was accepted by the broker**, unless there is a durable outbox or a purpose-built staging mechanism.

## 4. ActiveMQ Classic: `producerFlowControl` and `systemUsage`

ActiveMQ Classic has a **producer flow control** mechanism to slow down or block producers when a destination/store reaches resource thresholds. For example, in `activemq.xml`, place the configuration inside the **existing broker**—do not create a second broker:

```xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry
          queue="flow.test"
          producerFlowControl="true"
          memoryLimit="1mb"/>
    </policyEntries>
  </policyMap>
</destinationPolicy>

<systemUsage>
  <systemUsage>
    <memoryUsage>
      <memoryUsage limit="32 mb"/>
    </memoryUsage>
    <storeUsage>
      <storeUsage limit="16 gb"/>
    </storeUsage>
    <tempUsage>
      <tempUsage limit="1 gb"/>
    </tempUsage>
  </systemUsage>
</systemUsage>
```

This is an **illustrative configuration snippet** and must be merged into the existing `destinationPolicy`/`systemUsage` sections. In particular, the `storeUsage` limit must match the capacity of the store **currently in use**, and never copy these small values verbatim into a production broker.

### 4.1. Limits Have Different Effects

| Classic Component | Primary Function | Common Mistake |
|---|---|---|
| `producerFlowControl=true` | Allows the broker to throttle producers when a destination reaches the relevant limit | Thinking that enabling it always caps producers at a fixed rate |
| `policyEntry memoryLimit` | Memory usage threshold for a destination | Thinking "the queue can hold at most 1 MiB of physical messages" |
| `systemUsage.memoryUsage` | Broker memory usage budget | Not synonymous with maximum JVM heap |
| `systemUsage.storeUsage` | Limit for the persistence store accounted by the broker | Not identical to payload size or actual free disk |
| `systemUsage.tempUsage` | Limit for temporary storage when needed by the broker | Not the size limit of a single message |

For persistent queues, the broker can use the **persistent store** instead of keeping the entire backlog in RAM; how limits trigger flow control depends on memory cursors, store usage, and version. Therefore, to test producer blocking, you must **observe the actual usage threshold being reached**, rather than setting `memoryLimit` and assuming `send()` will definitely block.

### 4.2. What Happens If a Producer Is Blocked?

One possible flow:

```text
Producer sends fast -> Destination/store usage rises
                    -> Reaches resource limit
                    -> Broker stops granting capacity or throttles send
                    -> send()/commit() slows down, may timeout/fail
                    -> Consumer ACK frees resources
                    -> Producer resumes
```

When a send becomes unblocked can depend on store cleanup, cursors, transactions, and the state of other queues. **Do not** use a blocked `send()` call as a reliable semaphore across application threads. The application still needs its own concurrency limits and timeouts.

### 4.3. Blocking, Error, and Timeout Options

Classic provides options for handling resource exhaustion and producer flow control, such as configuring `sendFailIfNoSpace` or appropriate timeout policies depending on the version. **Waiting** and **returning an error** behave differently in terms of the application contract:

- **Waiting:** holds the producer/thread and increases latency; requires clear upstream deadlines.
- **Returning an error:** the producer knows the request was not normally accepted; requires a safe retry strategy.
- **Ambiguous outcome due to connection loss:** the producer may not know whether the broker received the message; requires a stable `eventId`/idempotency.

Before changing advanced attributes, check the schema/config documentation for the **Classic version in operation**. Do not apply Artemis field names or defaults to Classic.

## 5. ActiveMQ Artemis: What Does `address-full-policy` Decide?

Artemis controls address memory and handles what happens when an address reaches the `max-size-bytes` threshold. In `etc/broker.xml`, for example on address `flow.test`:

```xml
<address-settings>
  <address-setting match="flow.test">
    <max-size-bytes>8388608</max-size-bytes>
    <address-full-policy>BLOCK</address-full-policy>
  </address-setting>
</address-settings>
```

Place this inside the existing `<address-settings>` section without creating unintended duplicates. In this example, the threshold is **8 MiB of address memory as accounted by Artemis**, **not** a guarantee of maximum journal size on disk.

### 5.1. Four Policies When an Address Is Full

| Policy | Primary Behavior | Operational Consequence |
|---|---|---|
| `BLOCK` | Throttles/blocks producers when the address exceeds the threshold | **True backpressure** toward the source, but can slow down or time out senders |
| `PAGE` | Moves messages to page files on disk | Absorbs bursts and expands backlog on disk; **does not** limit `λ_requested` on its own |
| `FAIL` | Rejects new messages when the address is full | Application must handle errors and retry policy |
| `DROP` | Drops new messages according to policy | **Unsuitable** when the business cannot tolerate message loss |

Artemis is commonly deployed with **paging** for many workloads. `PAGE` is not infinite: disk usage, page limits (if configured), I/O, and other safeguards still have limits.

**Check the protocol:** how blocking/feedback reaches `JMS send` or an AMQP producer can differ among Artemis Core, OpenWire, and AMQP 1.0; client-side buffers/credits can delay when "blocking" becomes visible. Do not claim that `BLOCK` alone makes every `send()` call block synchronously immediately.

### 5.2. When Using Multicast

A MULTICAST address can have multiple queues/subscriptions. Each subscription has its own backlog, but address and disk resources can still be shared. A durable subscription offline for hours can retain many messages, putting pressure on address memory/paging/store even if other consumers ACK quickly.

With fan-out, do not monitor only total producer messages: you must inspect each subscription queue, pending count, delivering count, backlog age, and related resource limits.

### 5.3. Distinguishing Address Configuration from Consumer Window

- `max-size-bytes` with `address-full-policy`: controls **when the broker starts reacting to address memory usage**.
- Consumer window/credit: controls **how many deliveries the broker grants to a consumer**.
- Application worker limit: controls **how much business work runs concurrently**.

Tuning one parameter does not automatically replace the other two.

## 6. Java JMS Example: Measuring Send Rate, Commit Time, and Processing Rate

The goal of this lab is to measure the **path of pressure** when the producer is faster than the consumer, and then adjust broker limits to observe throttling.

The example uses the **ActiveMQ Classic OpenWire JMS client** and `javax.jms`, running against Classic or Artemis with an **OpenWire acceptor**. The `flow.test` configurations for the two brokers in the previous sections are **two separate alternatives**, not configurations for the same broker.

### 6.1. Maven Dependency

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

The version is illustrative only. The actual client/broker, JDK, and policy must be tested for compatibility.

### 6.2. Measurement Program: `FlowControlProbe.java`

Run **two processes** on the same queue `flow.test`:

- Producer `produce 150 120`: attempts to send about 150 msg/s for 120 seconds; each message is about 2 KiB, committing every 20 messages.
- Consumer `consume 20 120`: simulates a minimum processing time of 20 ms/message, committing each message; ideal capacity is under 50 msg/s due to JMS/broker overhead.

```java
import java.util.concurrent.locks.LockSupport;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class FlowControlProbe {
    private static final String QUEUE = "flow.test";
    private static final int BATCH = 20;

    public static void main(String[] args) throws Exception {
        if (args.length != 3
                || (!"produce".equals(args[0])
                    && !"consume".equals(args[0]))) {
            System.err.println(
                "Usage: FlowControlProbe produce <ratePerSec> <seconds>");
            System.err.println(
                "   or: FlowControlProbe consume <workMs> <seconds>");
            return;
        }
        int parameter = Integer.parseInt(args[1]);
        int seconds = Integer.parseInt(args[2]);
        if (parameter <= 0 || seconds <= 0) {
            throw new IllegalArgumentException(
                    "Rate/workMs and seconds must be positive");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        Connection connection =
                (user == null || user.isEmpty())
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            // Each process has its own Session, not shared across threads.
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                if ("produce".equals(args[0])) {
                    produce(session, queue, parameter, seconds);
                } else {
                    connection.start();
                    consume(session, queue, parameter, seconds);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void produce(
            Session session, Queue queue, int ratePerSecond, int seconds)
            throws Exception {
        MessageProducer producer = session.createProducer(queue);
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);

        String payload = "x".repeat(2048); // Java 11+
        long begin = System.nanoTime();
        long deadline = begin + seconds * 1_000_000_000L;
        long interval = Math.max(
                1L, 1_000_000_000L / ratePerSecond);
        long next = begin;
        long sent = 0L;
        long sendNanos = 0L;
        long commitNanos = 0L;
        long maxSendNanos = 0L;
        long maxCommitNanos = 0L;

        try {
            while (System.nanoTime() < deadline) {
                long wait = next - System.nanoTime();
                if (wait > 0) {
                    LockSupport.parkNanos(wait);
                }

                TextMessage m = session.createTextMessage(payload);
                m.setLongProperty("sequence", sent + 1);

                long beforeSend = System.nanoTime();
                producer.send(m);
                long sendCost = System.nanoTime() - beforeSend;
                sendNanos += sendCost;
                maxSendNanos = Math.max(maxSendNanos, sendCost);
                sent++;

                if (sent % BATCH == 0) {
                    long beforeCommit = System.nanoTime();
                    session.commit();
                    long commitCost = System.nanoTime() - beforeCommit;
                    commitNanos += commitCost;
                    maxCommitNanos =
                            Math.max(maxCommitNanos, commitCost);
                }

                // Do not try to "catch up" send backlog with a burst right after being blocked.
                next = Math.max(next + interval, System.nanoTime());
            }

            if (sent % BATCH != 0) {
                long beforeCommit = System.nanoTime();
                session.commit();
                long commitCost = System.nanoTime() - beforeCommit;
                commitNanos += commitCost;
                maxCommitNanos = Math.max(maxCommitNanos, commitCost);
            }
        } catch (Exception e) {
            try {
                session.rollback(); // Rolls back only the uncommitted batch.
            } catch (Exception rollback) {
                e.addSuppressed(rollback);
            }
            throw e;
        } finally {
            producer.close();
        }

        double actualSeconds =
                (System.nanoTime() - begin) / 1_000_000_000.0;
        System.out.printf(
                "sent=%d, admittedRateApprox=%.1f msg/s%n",
                sent, sent / actualSeconds);
        System.out.printf(
                "sendTotalMs=%.1f, maxSendMs=%.1f%n",
                sendNanos / 1_000_000.0,
                maxSendNanos / 1_000_000.0);
        System.out.printf(
                "commitTotalMs=%.1f, maxCommitMs=%.1f%n",
                commitNanos / 1_000_000.0,
                maxCommitNanos / 1_000_000.0);
    }

    private static void consume(
            Session session, Queue queue, int workMs, int seconds)
            throws Exception {
        MessageConsumer consumer = session.createConsumer(queue);
        long begin = System.nanoTime();
        long deadline = begin + seconds * 1_000_000_000L;
        long processed = 0L;

        try {
            while (System.nanoTime() < deadline) {
                Message m = consumer.receive(500L);
                if (m == null) {
                    continue;
                }

                try {
                    // Simulates business processing time; do not sleep in production.
                    Thread.sleep(workMs);
                    session.commit(); // ACK after successful processing.
                    processed++;
                } catch (Exception e) {
                    try {
                        session.rollback();
                    } catch (Exception rollback) {
                        e.addSuppressed(rollback);
                    }
                    throw e;
                }
            }
        } finally {
            consumer.close();
        }

        double actualSeconds =
                (System.nanoTime() - begin) / 1_000_000_000.0;
        System.out.printf(
                "processed=%d, ackRateApprox=%.1f msg/s%n",
                processed, processed / actualSeconds);
    }
}
```

**Measurement Limitations You Must Understand:**

- `sent` increments after `send()`, but **not all batches are guaranteed to have committed** if the program fails mid-run. The `admittedRateApprox` figure is only the successful send rate **in a normally completed run**, after committing the remainder; the **broker enqueue rate** remains the source of truth for cross-checking.
- Measure both `sendTotalMs` and `commitTotalMs` because flow control/DB journal effects may show up primarily at the commit step.
- `workMs=20` sets a theoretical ceiling below 50 messages/second for a single consumer; JMS commit overhead makes the actual rate lower.
- `Thread.sleep` simulates service time—it is **not** a mechanism for throttling production consumers.
- Under overload, a `send` or `commit` call may wait longer than `seconds`. This is an observation to record, not a bug in the probe.
- Run this test only on a test queue. Do not blast tens of thousands of messages into a broker serving live customers.

### 6.3. How to Run and Compare

Run the two processes with the classpath built according to your project's configuration:

```bash
# Terminal 1: one slow consumer
java -cp "target/classes:target/dependency/*" \
  FlowControlProbe consume 20 180

# Terminal 2: producer attempting 150 msg/s
java -cp "target/classes:target/dependency/*" \
  FlowControlProbe produce 150 120
```

On Unix, classpath entries are separated by `:`; on Windows, use `;`. The example assumes dependency JARs are in `target/dependency`; this guide does not execute an actual build/test.

**Run A:** The broker has resource limits large enough not to block yet. Compare the producer and consumer rates; the queue backlog grows.

**Run B:** On a **test broker**, lower the resource thresholds appropriately and apply the `BLOCK` policy (Artemis) or enable flow control/appropriate usage limits (Classic). Observe send/commit latency rising, admitted rate dropping, or the producer reporting errors/timeouts per policy.

**Run C:** Add a second consumer process; measure whether `μ_completed` increases proportionally. If the downstream DB is the bottleneck, adding consumers will not necessarily increase throughput.

Each run must use a clean queue or record the **initial backlog** to avoid drawing wrong conclusions from leftover messages from a previous run.

## 7. Which Metrics Show That the System Is Being Throttled?

You should inspect three groups of metrics within the same time window, for example 10 seconds/60 seconds:

### 7.1. Broker Rates: Enqueue, Dequeue/ACK, Backlog

| Metric | ActiveMQ Classic | ActiveMQ Artemis | Interpretation |
|---|---|---|---|
| Messages accepted by broker | Destination `EnqueueCount/Enqueue rate` | `MessagesAdded` or derived rate | `λ_admitted`, not all attempted requests |
| Messages completed/ACKed | `DequeueCount`/rate; mind destination type metrics | `MessagesAcknowledged` or derived rate | Proxy for `μ_completed`, compare against business success |
| Backlogged messages | `QueueSize` and MBean pending metrics | `MessageCount` and queue statistics | Must know whether the metric includes delivering messages |
| Delivered, unACKed | `InFlightCount` | `DeliveringCount` | Work sitting in consumer/client buffers |
| Memory/store pressure | `MemoryPercentUsage`, `StorePercentUsage`, `TempPercentUsage` | Address size, paging, journal/disk usage | Identifies which resource threshold is being hit |
| Throttled producer | Client send/commit latency, timeouts/errors | Send/commit latency, blocked/rate/timeouts | Slow broker acceptance may be intentional flow control |

**Note on metric names:** API/JMX versions can differ. `QueueSize`/`MessageCount` do not necessarily mean "ready" strictly; some counters may already include in-flight, scheduled, or paged messages. **Do not mechanically add QueueSize + InFlightCount** without knowing the metric definition.

### 7.2. Early Warning Indicators

- `λ_admitted > μ_completed` continuously across multiple windows: the backlog will grow.
- Growing backlog accompanied by rising **oldest message age**: the application is falling behind demand.
- `λ_admitted` drops while `λ_requested` does not drop, and send latency/timeouts rise: flow control has propagated to the producer.
- Paging/storage grows continuously: the broker is "borrowing disk" to buffer bursts, not running a stable workload.
- Consumer count rises while ACK rate stays flat: downstream bottleneck or contention.
- Low ready queue but high delivering/unsettled count: prefetch/credit or handlers are holding too many messages on the client.

Queue depth alone is not enough to assess an SLO. A queue with 50,000 messages can be normal when capacity and processing time are accounted for; conversely, a 500-message queue with one slow consumer and a tight deadline may already be breaching its SLA.

### 7.3. Distinguishing Queue Delay from End-to-End Latency

Record three business timestamps whenever possible:

```text
createdAt (producer creates event)
brokerAcceptedAt (observed at broker if a reliable source exists)
businessCommittedAt (consumer completes side effect)
```

Do not blindly rely on clocks across two machines to compute microsecond latency if clocks are not synchronized. Combine histograms of `send/commit latency`, `queue waiting age`, and `handler latency`. Message TTL, scheduled delivery, or redelivery mean a single `JMSTimestamp` value cannot explain the entire timeline.

## 8. Designing Flow Control Around SLO Targets, Not Guesswork

Suppose a service commits to completing 95% of invoices within **2 minutes**. You should not simply set `max-size-bytes` very large to avoid blocking; a long backlog may keep messages safe on disk while **violating the SLO**.

### 8.1. Calculating a Backlog Budget

If steady processing capacity is **100 msg/s** and the maximum queue wait is **120 seconds**, a rough estimate of acceptable backlog is:

\[
B_{\mathrm{budget}}\approx100\times120=12\,000\ \text{messages}
\]

This is a budget for **queue waiting time under sustained processing capacity**, not a guarantee of 95th percentile delay; you must also subtract processing time, retries, downstream jitter, and a safety margin. For bursty `λ_requested`, use latency distributions rather than averages alone.

### 8.2. Two Different Strategies

**Strategy A — prioritize preserving messages, accepting temporary latency increases:**

- Use persistent delivery and monitored storage/paging.
- Enforce backlog/age limits and alert before disk exhaustion.
- Have the ability to scale up consumer throughput or throttle upstream rates.
- Be explicit with callers that a request may be in `ACCEPTED` state rather than `COMPLETED`.

**Strategy B — prioritize deadlines/capacity:**

- Set in-flight and backlog thresholds aligned with the SLO.
- When out of capacity, return retryable errors (`429/503`) or circuit-break early.
- Do not use `DROP` for financial/order messages unless the business contract permits it.
- Enforce timeouts and idempotency keys, avoiding a retry storm when the service recovers.

### 8.3. Do Not Use DLQ or Retries as a Rate Limiter

A DLQ is for messages that cannot be processed according to policy—not a way to "offload" valid workload when consumers are slow. Retrying without backoff can **increase processing load** right when the system is weakest. If the downstream can process 100/s and you send 150/s, moving 50/s into a retry queue does not make the workload disappear—it only changes the timing and location of the backlog.

## 9. Backpressure Test Matrix

| Test Case | Setup | Expected Behavior to Verify |
|---|---|---|
| **λ below μ** | Producer 50/s, consumer 100/s | Backlog does not grow continuously |
| **λ above μ** | Producer 150/s, consumer 100/s | Backlog grows ~50/s before flow control kicks in |
| **Changing λ** | After 30 minutes change 150/s → 60/s | Backlog shrinks if consumers sustain 100/s |
| **Classic flow control** | Usage reaches threshold with `producerFlowControl=true` | Producer latency/timeouts change; verify usage actually hit threshold |
| **Artemis BLOCK** | `address-full-policy=BLOCK`, address pressure increases | Accepted rate is throttled; check sender/commit behavior |
| **Artemis PAGE** | `address-full-policy=PAGE` | Backlog moves to disk; measure page count/disk and send latency |
| **Artemis FAIL** | Address full with FAIL | Application receives errors, no hot-loop retries |
| **Artemis DROP** | Only in a test environment without real data | Observe message-loss risk and monitoring signals |
| **Adding consumers** | 1 → 2 → 4 consumers | ACK rate rises up to the bottleneck; do not assume linear scaling |
| **DB slowdown** | Double handler latency | `μ` drops, backlog grows; circuit breaker/alerts fire |
| **Low/high prefetch** | Change dispatch limit | Changes in-flight and fairness; does not alter λ−μ law |
| **Producer timeout** | Broker slow/blocked beyond deadline | Upstream fails fast, does not spawn unbounded threads/requests |
| **Recovery after overload** | Lower λ or raise μ | Measure drain time and message age until lag clears |

## 10. Common Misconceptions

**"The queue is still accepting messages, so the system is healthy."** Not necessarily. If `λ > μ`, the backlog is consuming memory/disk and new messages are waiting longer and longer.

**"Increasing prefetch will process more messages."** Not necessarily. It can increase in-flight deliveries, but it does not increase database or CPU processing power.

**"PAGE is backpressure."** PAGE primarily stores the backlog on disk. You need an explicit throttling or rejection mechanism if you want the source to know the system is over capacity.

**"BLOCK guarantees no message loss under any failure."** No. The broker can suffer disk failure, the producer can lose its connection during an ambiguous commit, or client retries can cause duplicates. You need proper delivery modes, HA, and idempotency.

**"Adding 10 consumers increases throughput 10x."** Only if the bottleneck is in the workers and downstream has sufficient capacity. If a database/API is the bottleneck, more consumers can increase lock contention and timeouts.

**"Backlog = queue size + in-flight."** Only true when the broker's metric definitions guarantee the two counts are disjoint. Verify the API/JMX definition before adding them.

**"DLQ solves overload."** A DLQ is a failure isolation mechanism; it does not reduce the number of valid business events that must be processed.

## 11. Practice Questions

1. A producer is accepted by the broker at 240 messages/s, while consumers ACK 180 messages/s continuously for 15 minutes. How much does the backlog grow? If the average message is 4 KiB, how many MiB is the raw payload?
2. Initial backlog is 60,000 messages; producer drops to 80/s, consumer processes 200/s. Estimate the time to drain completely if rates stay steady.
3. Why must **λ_requested** and **λ_admitted** be measured separately, especially when Classic has `producerFlowControl` enabled?
4. Artemis uses `PAGE` and the disk still has free space. Can we conclude the system needs no upstream backpressure? Why or why not?
5. Classic has `prefetch=1000` and the consumer ACKs only 10/s. Explain why the ready queue can drop while business completion remains slow.
6. An API uses thread-per-request; when `send()` blocks, the thread count grows without bound. How would you redesign concurrency limits, timeouts, `429/503` responses, and idempotency?
7. There are 8 consumers, each ideally capable of 25/s, but the database handles only 120 commits/s. If the producer sends 170/s, at least how many messages/s will the backlog grow by?
8. A queue has a backlog of 8,000 messages, workers ACK 100/s, and the queue waiting SLO is 90 seconds. Which metrics would you inspect to decide whether to throttle the source immediately?

## 12. References

- [ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): Classic resource limits and producer throttling.
- [ActiveMQ Classic — Prefetch Policy](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): pre-dispatching and client-side in-flight limits.
- [ActiveMQ Classic — Performance Tuning](https://activemq.apache.org/components/classic/documentation/performance-tuning): configuration options affecting throughput/latency.
- [ActiveMQ Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): address-full-policy, producer and consumer flow control.
- [ActiveMQ Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): PAGE behavior and storage limits.
- [ActiveMQ Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): queue/address metrics and operations.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): definitions of `Session`, `MessageProducer`, `commit`, and ACK semantics.

**Conclusion:** Backpressure does not make messages disappear; it **pushes the signal of insufficient processing capacity back to the producer/upstream** instead of letting the backlog grow unboundedly. Measure `λ_requested`, `λ_admitted`, and `μ_completed` separately; use the rate difference to predict backlog growth and drain time; then choose Classic/Artemis policies based on **SLOs, actual capacity, and client failure behavior**, rather than merely increasing memory or consumer count.
