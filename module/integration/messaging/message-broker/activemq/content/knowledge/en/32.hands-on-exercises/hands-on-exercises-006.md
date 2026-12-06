# Practicing Flow Control When Consumers Are Slow and Backlogs Grow

> **Chapter:** Hands-on Exercises  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous communication with queues, topics, routing, and JMS; hands-on Java producers/consumers, acknowledgments, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Objective:** Set up a test queue, generate load faster than processing capacity, measure backlog, throttle the consumer with a token bucket, and then enable broker back-pressure so the producer is throttled when the address nears capacity. The lab uses Artemis 2.40.0, Java 17, and Jakarta JMS; the end of the exercise compares ActiveMQ Classic.

## 1. Problem Statement and Desired Outcomes

A service receives 40 messages/second, while the downstream database can only sustain 5 messages/second. Allowing the consumer to run at full speed risks overloading the database; capping the consumer at 5 messages/second causes the backlog to grow while the producer continues sending 40 messages/second.

This exercise verifies three behaviors:

1. **Consumer rate limiting:** the application only receives/processes up to a configured number of messages per second to protect downstream systems.
2. **Bounding buffered messages:** a small prefetch/client window prevents messages from accumulating invisibly in client memory.
3. **Back-pressure on the producer:** when an address reaches its capacity threshold, the broker blocks sends so the producer slows down naturally; messages are not silently dropped.

Expected outcomes:

- The consumer maintains a target rate of 5 messages/second while the producer sends faster.
- Queue depth and oldest-message age reflect the growing or draining backlog.
- Upon hitting **max-size-bytes**, Artemis **BLOCK** makes producer sends wait until capacity is freed.
- Consumer processing failures roll back; the broker redelivers and moves poison messages to the DLQ per policy.
- Distinguish **throttling, prefetch, broker flow control, paging, and slow-consumer notification**.

Do not set a goal that queues must always be 0. A queue may hold a controlled backlog; what matters is that the backlog stays within capacity, age stays within SLA, and producers/consumers react appropriately as load changes.

## 2. Calculating Backlog Before Tuning Configuration

Notation:

- \(\lambda\): message arrival rate, in messages/second.
- \(\mu\): consumer completion rate (service rate), in messages/second.
- \(B(t)\): number of unprocessed messages at time \(t\).

When producer and consumer run steadily:

\[
\frac{dB}{dt} \approx \lambda - \mu
\]

If \(\lambda > \mu\), the backlog grows. If \(\lambda < \mu\), the backlog drains. If the two rates are equal, the system has no headroom to absorb bursts.

For example, if the producer sends 40 messages/second and the consumer processes 5 messages/second:

\[
\Delta B = 40 - 5 = 35 \text{ messages/second}
\]

After 10 minutes, with no other limits:

\[
B \approx 35 \times 600 = 21{,}000 \text{ messages}
\]

Once the producer stops, a 5 messages/second consumer requires:

\[
T_{\text{drain}} = \frac{21{,}000}{5} = 4{,}200 \text{ seconds} = 70 \text{ minutes}
\]

If the producer keeps sending 40 messages/second, a 5 messages/second consumer **can never drain the backlog**. Increasing consumer rate, reducing producer rate, adding downstream capacity, or accepting load shedding are deliberate architectural decisions.

### 2.1. Distinguishing Backlog Count from Backlog Age

Two queues both holding 10,000 messages can carry very different risk:

- Queue A receives a steady 100 messages/second and processes 100 messages/second: backlog may remain nearly flat.
- Queue B holds 10,000 messages sitting for 30 minutes with the consumer barely advancing: this signals congestion.

Monitor at minimum:

| Metric | Question Answered |
|---|---|
| Queue message count | How many messages are waiting? |
| Oldest message age | How long has the oldest message been waiting? |
| Messages added/sec | How many messages/second is the producer adding? |
| Messages acknowledged/sec | How many messages/second is the consumer completing? |
| Delivering count | How many messages are dispatched but not yet ACKed? |
| Consumer count | How many consumers are active? |
| DLQ count | How many messages have exceeded the retry policy? |

A drop in queue depth does not necessarily mean business work completed if messages are sitting in delivering/in-flight state. Cross-check ACK rate and business commit rate.

## 3. Choosing the Right Throttling Mechanism

The following mechanisms address different points in the pipeline; they do not replace one another.

| Mechanism | What It Limits | Where Configured | Effect |
|---|---|---|---|
| Application token bucket | Consumer processing rate | Consumer application | Protects DB/API or downstream |
| Producer rate limiter | Message send rate | Producer application/gateway | Smooths ingress before broker intake |
| Consumer prefetch/window | Messages/bytes broker pushes ahead to client | JMS client | Bounds in-flight and client-side buffering |
| Artemis address BLOCK | Address capacity before producer is blocked | Broker address-settings | Back-pressure from broker to producer |
| Artemis PAGE | In-memory capacity before paging to disk | Broker | Continues accepting load using disk |
| Slow-consumer detection | Detects consumers below a threshold | Broker monitoring | Notification/policy; does not enforce a target rate |
| Autoscaling | Number of consumer instances | Platform/orchestrator | Increases capacity if downstream permits |

### 3.1. Token Bucket

A token bucket refills tokens at rate \(r\) tokens/second up to a maximum capacity \(C\). Each message requires one token. When no token is available, the consumer waits until a new token accrues.

With \(r=5\) messages/second and \(C=1\), the consumer processes one message immediately and then waits roughly 200 ms on average between subsequent receives. Capacity 1 suppresses bursts; a larger capacity allows short bursts while still preserving the long-term average rate.

### 3.2. Prefetch Is Not Rate Limiting

Prefetch/window controls how many messages the broker can deliver ahead to a client. It does not ensure the consumer processes at exactly 5 messages/second.

If a client receives hundreds of messages ahead and holds them in memory, broker-side queue depth understates the true unprocessed work. For slow consumers, lowering prefetch/window reduces in-flight messages, curbs client buffering, and makes queue metrics reflect the backlog accurately.

Conversely, too small a window can increase round trips and cap peak throughput. In this lab, use window 0 for clear observation; production should benchmark a small value suited to payload size, latency, and consumer count.

### 3.3. Broker Back-Pressure

Artemis **address-full-policy=BLOCK** blocks producers when an address reaches **max-size-bytes**. Once consumers ACK and the broker frees capacity, producers can resume sending.

**PAGE** has different semantics: the broker writes messages to the page store to keep accepting traffic. It protects memory, but **does not limit ingress rate**; the backlog can still grow on disk. **DROP** discards messages and **FAIL** rejects sends when full; only use those when permitted by the business contract.

### 3.4. Slow-Consumer Detection Is Not Throttling

Artemis can monitor consumer rates and emit notifications or act on consumers deemed slow. **NOTIFY** aids observability; it does not throttle a consumer to 5 messages/second. An application-side token bucket is what enforces the target rate in this lab.

## 4. Lab Architecture

~~~mermaid
flowchart LR
    P["Producer<br/>burst or 20 msg/s"] --> A["Artemis address lab.slow<br/>ANYCAST queue"]
    A --> Q["Queue backlog"]
    Q --> C["Consumer<br/>token bucket 5 msg/s"]
    C --> DB["Simulated downstream<br/>50 ms/message"]
    A -. "max-size-bytes + BLOCK" .-> P
    A -. "slow consumer NOTIFY" .-> M["Management / metrics"]
    C -. "rollback on failure" .-> DLQ["DLQ after max delivery attempts"]
~~~

Components:

- Artemis 2.40.0 broker, queue **lab.slow**.
- Producer with two modes: burst send and continuous stream.
- One transacted consumer, 5 messages/second token bucket, 50 ms/message simulated processing.
- Address policy configured with size limit, BLOCK, slow-consumer notification, and DLQ.
- Metrics collected from Artemis management/console or an active JMX/Prometheus integration.

Run the lab on a dedicated broker. Do not intentionally fill a production address or deliberately slow down consumers serving real traffic.

## 5. Provisioning the Queue and Policy on Artemis

In **broker.xml**, merge the following fragments into the existing **core** section. If queues/addresses are already provisioned via management API or automation, avoid duplicate definitions.

### 5.1. ANYCAST Address and Queue

~~~xml
<addresses>
    <address name="lab.slow">
        <anycast>
            <queue name="lab.slow"/>
        </anycast>
    </address>

    <address name="DLQ.lab">
        <anycast>
            <queue name="DLQ.lab"/>
        </anycast>
    </address>
</addresses>
~~~

ANYCAST fits a worker-pool queue: consumers compete on the same backlog, and each message is delivered to one consumer at a time.

### 5.2. Address Limits and Producer Back-Pressure

~~~xml
<address-settings>
    <address-setting match="lab.slow">
        <max-size-bytes>1048576</max-size-bytes>
        <address-full-policy>BLOCK</address-full-policy>

        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>1000</redelivery-delay>
        <dead-letter-address>DLQ.lab</dead-letter-address>

        <slow-consumer-check-period>5</slow-consumer-check-period>
        <slow-consumer-threshold>8</slow-consumer-threshold>
        <slow-consumer-policy>NOTIFY</slow-consumer-policy>
    </address-setting>
</address-settings>
~~~

Explanation:

- **max-size-bytes=1048576:** address size threshold of roughly 1 MiB for the lab. This is not an exact quota on payload bytes alone; the broker also accounts for message/reference overhead.
- **address-full-policy=BLOCK:** producers experience back-pressure when the address is full. Producer sends may block until space is freed.
- **max-delivery-attempts=5:** after the policy's maximum delivery attempts, failing messages move to the dead-letter address.
- **redelivery-delay=1000:** wait roughly 1 second before redelivery.
- **slow-consumer-check-period=5:** slow-consumer check interval, in seconds.
- **slow-consumer-threshold=8:** consumer rate threshold, in messages/second.
- **slow-consumer-policy=NOTIFY:** emits a notification for operators to observe slow consumers; does not throttle the consumer.

With a consumer capped at 5 messages/second, a threshold of 8 may cause the broker to flag it as slow depending on policy/version. If you prefer no notifications during rate measurements, raise the threshold or temporarily omit the slow-consumer settings. Do not confuse notifications with processing errors.

### 5.3. Verifying Routing and Policy

After restarting/reloading per broker procedure:

1. Confirm **lab.slow** is an ANYCAST queue.
2. Confirm the queue is bound to address **lab.slow**.
3. Confirm the address settings match **lab.slow**.
4. Confirm the lab user has send/consume permissions and access to management metrics.
5. Confirm the DLQ exists and can be browsed.

Do not enable broad auto-creation merely to make the lab run; explicit destination provisioning prevents typos and unintended queue creation.

## 6. Creating the Java/Jakarta JMS Project

Use Java 17, Jakarta JMS 3.1, and Artemis Jakarta client 2.40.0.

Structure:

~~~text
slow-consumer-lab/
├── pom.xml
└── src/main/java/lab/SlowConsumerLab.java
~~~

**pom.xml:**

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab</groupId>
    <artifactId>slow-consumer-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.40.0</version>
        </dependency>
        <dependency>
            <groupId>jakarta.jms</groupId>
            <artifactId>jakarta.jms-api</artifactId>
            <version>3.1.0</version>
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
~~~

## 7. Writing the Producer and Rate-Limited Consumer

Create **src/main/java/lab/SlowConsumerLab.java**:

~~~java
package lab;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class SlowConsumerLab {
    private static final String QUEUE = "lab.slow";

    private SlowConsumerLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                    "burst [count] [bodyBytes] | stream [count] [bodyBytes] [intervalMs]"
                    + " | consume [messagesPerSecond]");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL",
                "tcp://127.0.0.1:61616?consumerWindowSize=0");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        try {
            switch (args[0]) {
                case "burst" -> send(
                        factory, user, password,
                        intArg(args, 1, 200),
                        intArg(args, 2, 2048),
                        0);
                case "stream" -> send(
                        factory, user, password,
                        intArg(args, 1, 600),
                        intArg(args, 2, 1024),
                        intArg(args, 3, 50));
                case "consume" -> consume(
                        factory, user, password,
                        doubleArg(args, 1, 5.0));
                default -> throw new IllegalArgumentException(
                        "Unknown mode: " + args[0]);
            }
        } finally {
            factory.close();
        }
    }

    private static void send(
            ConnectionFactory factory,
            String user,
            String password,
            int count,
            int bodyBytes,
            int intervalMs) throws Exception {

        if (count <= 0 || bodyBytes <= 0 || intervalMs < 0) {
            throw new IllegalArgumentException("Invalid producer arguments");
        }

        String runId = UUID.randomUUID().toString();
        String body = "x".repeat(bodyBytes);
        long started = System.nanoTime();

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue queue = context.createQueue(QUEUE);
            var producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);

            for (int i = 1; i <= count; i++) {
                TextMessage message = context.createTextMessage(body);
                message.setStringProperty("eventId", runId + "-" + i);
                message.setIntProperty("sequence", i);
                message.setLongProperty(
                        "publishedAt", System.currentTimeMillis());

                // Avoid one giant JMS transaction for the whole stream:
                // sent messages can be processed by the consumer immediately.
                producer.send(queue, message);

                if (intervalMs > 0) {
                    Thread.sleep(intervalMs);
                }
            }
        }

        double elapsedSeconds =
                (System.nanoTime() - started) / 1_000_000_000.0;
        System.out.printf(
                "PRODUCER_DONE runId=%s count=%d elapsed=%.2fs rate=%.2f msg/s%n",
                runId, count, elapsedSeconds, count / elapsedSeconds);
    }

    private static void consume(
            ConnectionFactory factory,
            String user,
            String password,
            double messagesPerSecond) throws Exception {

        if (messagesPerSecond <= 0) {
            throw new IllegalArgumentException(
                    "messagesPerSecond must be positive");
        }

        TokenBucket limiter = new TokenBucket(messagesPerSecond, 1.0);

        try (JMSContext context = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED);
             JMSConsumer consumer = context.createConsumer(
                    context.createQueue(QUEUE))) {

            System.out.printf(
                    "CONSUMER_READY queue=%s limit=%.2f msg/s%n",
                    QUEUE, messagesPerSecond);

            while (!Thread.currentThread().isInterrupted()) {
                // Acquire permit before receive so we do not hold extra
                // in-flight messages while waiting for a token.
                limiter.acquire();

                Message message = consumer.receive(1000);
                if (message == null) {
                    continue;
                }

                String eventId = message.getStringProperty("eventId");
                int sequence = message.getIntProperty("sequence");

                try {
                    process(message);
                    context.commit();

                    System.out.printf(
                            "ACK eventId=%s sequence=%d deliveryCount=%d%n",
                            eventId, sequence, deliveryCount(message));
                } catch (Exception processingFailure) {
                    context.rollback();
                    System.err.printf(
                            "ROLLBACK eventId=%s reason=%s%n",
                            eventId, processingFailure.getMessage());
                    Thread.sleep(500);
                }
            }
        }
    }

    private static void process(Message message) throws Exception {
        // Simulate 50 ms DB/API work. A 5 msg/s rate limiter is slower than
        // this simulated capacity and acts as the governing limit.
        Thread.sleep(50);

        if (message.propertyExists("forceFailure")
                && message.getBooleanProperty("forceFailure")) {
            throw new IllegalStateException("Injected processing failure");
        }
    }

    private static int deliveryCount(Message message) throws Exception {
        return message.propertyExists("JMSXDeliveryCount")
                ? message.getIntProperty("JMSXDeliveryCount")
                : 1;
    }

    private static int intArg(
            String[] args, int index, int defaultValue) {
        return args.length > index
                ? Integer.parseInt(args[index])
                : defaultValue;
    }

    private static double doubleArg(
            String[] args, int index, double defaultValue) {
        return args.length > index
                ? Double.parseDouble(args[index])
                : defaultValue;
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return value;
    }

    private static final class TokenBucket {
        private final double ratePerSecond;
        private final double capacity;
        private final Object lock = new Object();

        private double tokens;
        private long lastRefillNanos = System.nanoTime();

        private TokenBucket(double ratePerSecond, double capacity) {
            if (ratePerSecond <= 0 || capacity < 1) {
                throw new IllegalArgumentException(
                        "Rate must be positive and capacity >= 1");
            }
            this.ratePerSecond = ratePerSecond;
            this.capacity = capacity;
            this.tokens = capacity;
        }

        private void acquire() throws InterruptedException {
            while (true) {
                long waitNanos;

                synchronized (lock) {
                    long now = System.nanoTime();
                    double elapsedSeconds =
                            (now - lastRefillNanos) / 1_000_000_000.0;

                    tokens = Math.min(
                            capacity,
                            tokens + elapsedSeconds * ratePerSecond);
                    lastRefillNanos = now;

                    if (tokens >= 1.0) {
                        tokens -= 1.0;
                        return;
                    }

                    waitNanos = (long) Math.ceil(
                            (1.0 - tokens) * 1_000_000_000.0
                                    / ratePerSecond);
                }

                TimeUnit.NANOSECONDS.sleep(Math.max(1L, waitNanos));
            }
        }
    }
}
~~~

### 7.1. How the Token Bucket Works

- **ratePerSecond=5:** refills 5 tokens/second.
- **capacity=1:** bucket holds at most one token, preventing bursts.
- **acquire()** obtains one token before calling receive.
- If no token is available yet, the consumer sleeps for the exact duration needed and retries.
- On processing success, the consumer commits the JMS transaction.
- On processing failure, the consumer rolls back so the broker redelivers per policy.

The limiter in this example is **per process**. Running 4 consumer instances at 5 messages/second each yields a combined rate near 20 messages/second. To enforce a system-wide limit of 5 messages/second, divide the quota across replicas or use a distributed rate limiter/quota service. Autoscaling also alters total rate unless quotas are recalculated.

### 7.2. Why Is the Permit Acquired Before Receive?

If a consumer receives a message first and waits for a token afterward, it holds the delivery in a transaction/in-flight while waiting. Multiple consumers can hold many messages like this, starving other workers and inflating delivering count.

Acquiring the permit before receive ensures the application only requests a message when it has processing capacity. Combine this with Artemis **consumerWindowSize=0** in the lab to minimize client-side buffering. Production may use a small non-zero window after benchmarking round trips and throughput.

### 7.3. Transaction Boundaries

**context.commit()** commits the session's JMS transaction. It does not automatically commit DB transactions or HTTP side effects. If the DB has committed while the JMS commit has not yet succeeded, the message may redeliver. Production consumers require an inbox/idempotency check by **eventId**, or an appropriate transaction integration model; do not rely on a token bucket to prevent duplicates.

## 8. Running the Lab and Observing Backlog

### 8.1. Environment Configuration

PowerShell:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616?consumerWindowSize=0"
$env:BROKER_USER = "lab"
$env:BROKER_PASSWORD = "LAB_ONLY_PASSWORD"

mvn -q -DskipTests package
~~~

Ensure queue **lab.slow** and the Artemis policies from section 5 are loaded.

### 8.2. Test A — Send a Burst and Process at 5 Messages/Second

Terminal 1, send 200 messages, each with a ~2 KiB body:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.SlowConsumerLab" "-Dexec.args=burst 200 2048"
~~~

Terminal 2, start the consumer limited to 5 messages/second:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.SlowConsumerLab" "-Dexec.args=consume 5"
~~~

Observe:

- The producer completes much faster than the consumer.
- Queue message count initially climbs near 200 and then declines steadily.
- Consumer ACK rate stays near 5 messages/second, lower than the 20 messages/second simulated capacity from the 50 ms sleep.
- With no new producer traffic, the backlog drains in roughly 40 seconds (200 / 5), plus startup/commit overhead.
- Oldest-message age rises while queued and drops to 0 as the queue drains.

Do not use timings from a single run as a benchmark. JVM warm-up, disk, broker load, and scheduling all affect results.

### 8.3. Test B — Continuous Ingress Higher Than Consumer Rate

Stop or leave the consumer running, then open Terminal 3:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.SlowConsumerLab" "-Dexec.args=stream 600 1024 50"
~~~

The producer sends roughly 20 messages/second for 30 seconds. The consumer processes 5 messages/second.

Estimated backlog growth:

\[
(20 - 5) \times 30 = 450 \text{ messages}
\]

Once the producer finishes, the consumer needs roughly 90 seconds to drain the 450 messages. If it keeps sending at 20 messages/second, the backlog continues growing at roughly 15 messages/second.

Record queue depth every 5 seconds. Compute the slope:

\[
\text{backlog slope} =
\frac{B(t_2)-B(t_1)}{t_2-t_1}
\]

A sustained positive slope indicates ingress exceeds service rate. A negative slope indicates the consumer is draining the backlog.

### 8.4. Test C — Observing Broker BLOCK on Producer

This test simulates an address nearing capacity. On the lab broker, temporarily lower:

~~~xml
<max-size-bytes>262144</max-size-bytes>
<address-full-policy>BLOCK</address-full-policy>
~~~

Stop the consumer, then run a producer burst with a larger payload:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.SlowConsumerLab" "-Dexec.args=burst 200 4096"
~~~

The producer may stall on send when the address becomes full. This is back-pressure in action; because the producer does not wrap everything in one giant JMS transaction, messages already accepted by the broker can still be read by the consumer.

Now start the consumer:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.SlowConsumerLab" "-Dexec.args=consume 5"
~~~

As the consumer ACKs and the broker frees space, the producer can resume sending. Observe that the producer takes longer to finish and queue depth does not grow unboundedly.

At the end of the test, restore **max-size-bytes** to an appropriate value, such as 1 MiB. Do not leave a 256 KiB threshold in place merely because it is easy to trigger in a lab; production sizing must reflect peak traffic and outage windows.

### 8.5. Test D — Comparing PAGE and BLOCK

In the lab environment, alternate the policy:

~~~xml
<address-full-policy>PAGE</address-full-policy>
~~~

and:

~~~xml
<address-full-policy>BLOCK</address-full-policy>
~~~

With PAGE, the broker pages messages to disk so it can keep accepting producer traffic. Producers are blocked less, yet disk usage and backlog can still grow. With BLOCK, producers are blocked when the address is full and resume only when consumers free capacity.

Do not compare the two policies by producer send latency alone. Also record disk/page usage, queue depth, oldest age, producer blocked time, and drain time.

## 9. Measuring and Interpreting Metrics

Use the Artemis management console, JMX, or your metrics integration to collect queue/address numbers. Exact metric names may vary by exporter/version; map them to the following concepts:

| Metric | Where Measured | Interpretation |
|---|---|---|
| messageCount | Queue | Messages waiting |
| deliveringCount | Queue | Messages dispatched but not yet ACKed |
| consumerCount | Queue | Number of registered consumers |
| messagesAdded | Queue | Total messages added |
| messagesAcknowledged | Queue | Total messages ACKed |
| Address size/usage | Address | Address capacity usage and when thresholds are hit |
| Page bytes / disk free | Broker/storage | How much disk space the backlog occupies |
| Producer blocked time | Client/app metric | How long the producer was stalled by flow control |
| Oldest message age | App/management metric | How long the oldest message has been waiting |
| Processing latency | Consumer | Business processing duration |

Rates over a measurement window:

\[
\lambda \approx
\frac{\Delta messagesAdded}{\Delta t}
\]

\[
\mu \approx
\frac{\Delta messagesAcknowledged}{\Delta t}
\]

If \(\lambda > \mu\), the backlog grows unless messages expire, move to DLQ, get purged, or are otherwise removed. Therefore, when queue depth drops, verify whether messages were ACKed or moved to DLQ/expired.

### 9.1. Distinguishing Queue Backlog from In-Flight

If messageCount drops while deliveringCount rises, the broker has dispatched messages to consumers/clients that have not yet ACKed them. This is not business completion.

With a large consumer window, many messages may sit in client buffers. To investigate:

- Temporarily lower window/prefetch.
- Compare messageCount + deliveringCount.
- Track ACK rate and business commit rate.
- Check whether consumer threads are blocked on DB/API calls.

### 9.2. Alerting on Slope and Age

Useful alert rules typically combine:

- Queue depth exceeding a threshold for a sustained duration.
- Sustained positive backlog slope.
- Oldest-message age breaching SLA.
- ACK rate lagging behind ingress rate.
- High delivering count alongside low ACK rate.
- Disk/page usage approaching watermark.
- Rising, prolonged producer blocked time.

Do not alert merely because queue depth crosses a fixed number. A queue processing 50,000 messages/second may normally have a depth of 10,000; a queue processing 2 messages/second with a depth of 1,000 may already be breaching SLA.

## 10. Tuning by Symptom

| Symptom | Cause to Check | Action |
|---|---|---|
| Queue grows steadily, consumer ACK rate stays steadily low | \(\lambda > \mu\) | Reduce producer rate, scale downstream capacity, or adjust SLA |
| Low queue depth but high delivering count | Large prefetch/window or handlers holding messages | Lower consumer window, inspect transaction duration |
| Producer sends blocked | Address full, consumer not draining | Check BLOCK, consumer health, disk/flow control |
| PAGE bytes rising continuously | Ingress exceeds egress | Throttle producers, scale consumers safely, set disk watermarks |
| Consumer rate below token limit | Slow DB/API or long processing time | Profile downstream, optimize queries/batching, do not blindly raise tokens |
| Frequent redeliveries/DLQ | Failing handlers, rollbacks, or poison messages | Classify errors, tune retry/backoff, fix payload/consumer |
| More consumers do not raise throughput | Downstream bottleneck, hot key, or lock contention | Check DB pool, partitions/groups, and concurrency |
| Producers blocked too long | No consumers left, full queue, or misconfigured address policy | Alert, pause ingress safely, restore consumers |

### 10.1. Choosing a Target Rate

Do not pick a rate based only on broker capacity. Measure downstream limits:

- Sustainable database transactions/second.
- API quotas/rate limits.
- Thread pools and connection pools.
- p95/p99 latency as concurrency increases.
- Error/timeout rates under increasing load.

If downstream is stable at 30 transactions/second and there are 3 consumer instances, starting with a quota of 10 messages/second per instance is reasonable. Benchmark afterward and adjust using p95/p99 and backlog age.

### 10.2. Rate Limiting by Tenant or Workload Type

A queue-wide token bucket can allow a heavy tenant to consume all capacity. If fairness is required, split queues by tenant/class or use a dedicated scheduler/quota. Selectors only filter messages; they do not guarantee each tenant a share of capacity.

### 10.3. Autoscaling Must Not Exceed Downstream Quotas

When backlogs grow, an autoscaler may add consumer replicas. If each replica runs its own token bucket, total rate scales with replica count. Set:

\[
r_{\text{instance}} =
\frac{r_{\text{global}}}{N_{\text{replicas}}}
\]

or use a distributed limiter to maintain the global quota. When scaling down, ensure consumers close sessions and roll back in-progress deliveries cleanly.

## 11. Comparing with ActiveMQ Classic

The Java lab uses the Artemis Jakarta client. With Classic, the application-level token bucket concept still applies, though client/broker controls have different names and semantics.

### 11.1. Classic Prefetch Policy

Classic clients configure prefetch by message count. For example, setting a low queue prefetch in the broker URL:

~~~text
tcp://classic-broker:61616?jms.prefetchPolicy.queuePrefetch=1
~~~

A value of 1 keeps very few unprocessed messages on the client, fitting slow processing or fair work distribution. This is a prefetch count, not a messages/second limit. Increasing prefetch can improve throughput under high network latency, but increases in-flight counts and can reduce fairness.

### 11.2. Classic Producer Flow Control

Illustrative policy snippet in activemq.xml:

~~~xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue=">"
                         producerFlowControl="true"
                         memoryLimit="1mb"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
~~~

producerFlowControl and memoryLimit throttle producers when destination usage hits the limit. Exact behavior depends on broker usage limits, store/temp usage, and client send behavior. Verify systemUsage, destination policies, and producer logs on your exact Classic release.

Classic queue prefetch and Artemis consumer window do not share the same unit: Classic typically counts **messages**, whereas Artemis consumerWindowSize counts **bytes**. Never copy a numeric setting directly from one to the other.

## 12. Extended Exercises

### Exercise 1 — Finding the Equilibrium Point

Keep the producer at 20 messages/second. Run the consumer at 2, 5, 10, and 25 messages/second. For each run, record queue depth, oldest age, ACK rate, and drain time.

**Question:** which rates cause backlog growth, which drain it, and which cause the simulated downstream to fall behind?

### Exercise 2 — Burst Capacity

Keep the rate at 5 messages/second while changing token bucket capacity from 1 to 10 and then 50.

**Question:** does the average rate change? How do the initial burst and queue latency p99 change?

### Exercise 3 — Prefetch/Window

Run with consumer windows of 0, 10 KiB, 100 KiB, and 1 MiB without changing the token bucket.

**Question:** how do delivering count and queue message count change? If the consumer stops abruptly, does the number of messages requiring redelivery differ?

### Exercise 4 — Multiple Consumer Instances

Run 3 processes, each capped at 5 messages/second.

**Question:** roughly how high can the total ACK rate get? If downstream only allows 8 messages/second, how should the quota be distributed?

### Exercise 5 — Poison Message

Modify the producer so one message carries property forceFailure=true; have the consumer roll back that message.

**Question:** how does JMSXDeliveryCount increment? Once max-delivery-attempts is exceeded, where does the message go? Should DLQs be separated by tenant/event type?

### Exercise 6 — Producer BLOCK

Lower max-size-bytes to 256 KiB, stop the consumer, and send large payloads. Once the producer blocks, start the consumer.

**Question:** when does the producer resume sending? How does BLOCK differ from PAGE in disk usage and producer latency?

## 13. Acceptance Matrix

| ID | Scenario | PASS Criteria |
|---|---|---|
| RATE-01 | Consumer token bucket 5 msg/s | ACK rate stabilizes near target after warm-up |
| RATE-02 | Capacity 1 vs. capacity 20 | Burst behavior matches bucket configuration |
| RATE-03 | Multiple consumer instances | Total rate reflects aggregate quota; per-process is not mistaken for global |
| BACKLOG-01 | Producer 20/s, consumer 5/s | Backlog slope is roughly +15 msg/s in steady window |
| BACKLOG-02 | Stop producer | Backlog declines and drain time is near B/μ |
| PREFETCH-01 | Artemis window 0 | Delivering/client buffer is bounded; throughput trade-off documented |
| PREFETCH-02 | Classic queue prefetch 1 | Consumer holds minimal in-flight messages client-side |
| FLOW-01 | Artemis address BLOCK | Producer send encounters back-pressure when address is full and resumes when space frees |
| FLOW-02 | Artemis PAGE | Producer keeps sending while page/disk usage increases |
| FLOW-03 | Classic producerFlowControl | Producer experiences flow control per destination/system usage policy |
| SLOW-01 | Consumer below slow-consumer threshold | Broker emits configured notification; not treated as a throttle |
| DLQ-01 | Consumer rolls back poison message | Redeliveries increment and message moves to DLQ per policy |
| OBS-01 | Queue metrics | Includes messageCount, deliveringCount, consumerCount, added/acknowledged rates |
| OBS-02 | Backlog age | Alert detects old messages breaching SLA |
| SAFE-01 | Consumer crash/restart | Uncommitted messages redeliver; business effects remain idempotent |

PASS must be backed by measurements and event IDs, not merely the absence of exceptions.

## 14. Common Mistakes in the Lab

- **Placing the token bucket after receive:** the consumer holds messages while waiting for tokens; delivering count rises while business work stalls.
- **Excessively large prefetch:** clients buffer many messages outside queue depth, masking backlog and hurting fairness.
- **Enabling PAGE and assuming backlog is bounded:** PAGE merely moves load to disk; disk can still fill up.
- **Using BLOCK without alerts:** producers can stall indefinitely and exhaust request threads.
- **Scaling consumer replicas without recalculating global quota:** aggregate rate overwhelms DB/API.
- **Committing JMS before the business DB:** messages vanish from the queue even though the business update was never persisted.
- **Rolling back all errors infinitely:** poison messages trigger redelivery storms; enforce max attempts, backoff, and DLQ.
- **Looking only at queue depth:** ignoring delivering count, ACK rate, oldest age, and expiry/DLQ.
- **Using consumer rate limits to handle unbounded producer bursts:** backlog still grows; producer shaping or broker back-pressure is needed.
- **Enabling slow-consumer KILL as a substitute for a token bucket:** consumers get disconnected instead of being paced to a business rate.

## 15. Post-Exercise Operations Checklist

- [ ] Measured ingress rate and ACK/business completion rate separately.
- [ ] Calculated backlog growth and drain time under realistic load.
- [ ] Token bucket has rate and burst capacity aligned with downstream limits.
- [ ] Clarified whether the limiter is per-process or global.
- [ ] Consumer window/prefetch is small enough to bound in-flight messages.
- [ ] Transactions commit only after successful processing; DB side effects have idempotency.
- [ ] Artemis max-size-bytes and address-full-policy include clear headroom.
- [ ] Distinguished BLOCK, PAGE, DROP, and FAIL.
- [ ] Slow-consumer notifications are used for monitoring, not mistaken for rate limiting.
- [ ] Configured DLQ, max delivery attempts, and redelivery delay.
- [ ] Dashboards track queue depth, delivering, consumer count, ingress/ACK rate, oldest age, disk/page, and producer blocked time.
- [ ] Alerts exist for backlog slope, message age, and storage watermarks.
- [ ] Procedure exists to throttle ingress or pause producers if downstream does not recover.
- [ ] Tested burst, continuous load, consumer restart, and producer back-pressure in the lab environment.

## 16. Conclusion

When consumers are slow, queue backlogs grow according to the gap between ingress rate and service rate. A **token bucket** caps application processing speed; **prefetch/window** bounds messages held ahead on the client; **Artemis BLOCK** propagates back-pressure to producers when an address fills up. **PAGE** protects memory using disk without making backlogs disappear, while slow-consumer NOTIFY is an observability signal rather than a throttle.

This lab proves both the consumer and producer sides: the consumer processes at the chosen rate, queue age/depth reflect waiting load, the producer blocks when the broker runs out of capacity, and it resumes as the consumer frees space. In production, combine downstream-aligned rate limits, bounded in-flight counts, broker storage watermarks, DLQ/idempotency, and backlog-slope metrics so systems absorb bursts without overloading dependent services.
