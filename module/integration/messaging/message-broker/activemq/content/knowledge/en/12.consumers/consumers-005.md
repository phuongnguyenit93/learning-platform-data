# Competing Consumers and Work Distribution Across Processes

> **Chapter:** Consumer  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis for asynchronous processing with queues/topics, Java/JMS, acknowledgment, transactions, redelivery, and reliable broker operations.  
> **Focus:** Multiple **independent JVM processes** consuming **one queue** to share work; how the broker dispatches, effects of buffering/prefetch, handling slow or crashed workers, message ordering, scaling capacity, and Java verification on Artemis.

## 1. Why Do We Need Competing Consumers?

Suppose an e-commerce application generates 600 invoice-generation jobs per minute. Each job requires an average of 0.5 seconds of CPU/I/O from a worker. A single sequential worker only achieves about 2 jobs/sec, slower than the arrival rate of 10 jobs/sec; the backlog steadily grows.

We run multiple **instances of the same worker** in different JVMs/containers, each creating a consumer on the **same queue** `invoice.jobs`:

```mermaid
flowchart LR
    P["Invoice API"] -->|"enqueue each job once"| Q["Queue: invoice.jobs"]
    Q -->|"each delivery goes to one consumer"| A["Worker A — JVM 1"]
    Q --> B["Worker B — JVM 2"]
    Q --> C["Worker C — JVM 3"]
    A --> DB[("Database")]
    B --> DB
    C --> DB
```

With a **queue** and competing consumers, each time the broker delivers a message, **one consumer** is chosen to handle that delivery. A job is not automatically broadcast concurrently to all three workers like topic pub/sub. **However**, a message **can be redelivered** after an error or rollback; "only one consumer processes at a time" does not mean "business logic is guaranteed to run strictly once".

What you can expect:

- Multiple workers can increase throughput if jobs are independent and downstream systems (DB, API, disk) still have headroom.
- If one worker stops, the broker can dispatch or **redeliver unACKed messages** to other workers per its error-handling mechanism.
- Distribution **is not necessarily 50/50 or strict round-robin**. Prefetch, consumer credits, processing speed, connection timing, and in-flight state determine actual work split.
- Completion order across workers **is not guaranteed** even if messages were sent into the same queue in order.

This is a **broker-level worker pool model**, not a Kafka-style "consumer group" with offsets/partitions. JMS `Session`, queue dispatch, and ACK are the concepts to understand.

## 2. Broker Dispatch Mechanism: Ready → In-Flight → ACK or Redelivery

To visualize a `job-42` message:

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant Q as Broker / invoice.jobs
    participant A as Worker A
    participant B as Worker B
    P->>Q: send job-42 (persistent)
    Q->>A: dispatch job-42
    Note over Q,A: job-42 is delivering/in-flight
    A->>A: business processing
    alt Success
        A->>Q: JMS commit / ACK
        Note over Q: job-42 completed on queue
    else Rollback, disconnect, or crash
        A--xQ: no valid ACK
        Q->>Q: redelivery delay / retry policy
        Q->>B: may redeliver job-42
        B->>B: process with idempotency
        B->>Q: JMS commit / ACK
    end
```

Technical milestones:

1. **Ready/pending:** The message is enqueued, not yet delivered to a consumer. With persistent messages and properly configured broker storage, the broker uses appropriate durable storage.
2. **Dispatch/delivering:** The broker picks an eligible consumer and grants the message to it. The message may already be pushed into a **client-side buffer**, even before code calls `receive()`. Thus, "queue size decreased" does not necessarily mean "the job has been processed".
3. **Processing:** The worker executes the task and only acknowledges JMS once it reaches the designed success boundary.
4. **ACK/commit:** The broker records valid acknowledgment and no longer needs to deliver that message in the queue.
5. **Rollback/recover/disconnect:** Unacknowledged messages can enter a redelivery cycle, depending on retry configuration and session/connection validity.
6. **Poison message:** If the same message fails repeatedly, the broker can route it to a **DLQ** per policy; another worker cannot magically fix a broken payload.

**Note:** The broker can mark a message as *delivering* while it sits only in the client's buffer. Therefore, having all workers connected when one worker is very slow can still skew distribution even while other workers sit idle.

## 3. Same Queue vs. Different Queues: Wrong Topology Causes Fan-Out

| Layout | Producer sends one job | Worker A | Worker B | Result |
| --- | --- | --- | --- | --- |
| **One queue**, two consumers | `invoice.jobs` | Consumes `invoice.jobs` | Consumes `invoice.jobs` | Compete to process one copy of the job |
| Two independent fanned-out queues | Both `invoice.jobs.a` and `invoice.jobs.b` | Consumes A | Consumes B | Each queue gets its own copy; may run twice if executing the same side effect |
| Topic, two independent subscriptions | `invoice.events` | Subscription A | Subscription B | Each eligible subscription receives a copy |
| Topic with **shared subscription** | Topic + supported shared subscription | Same subscription | Same subscription | Compete within the shared subscription; unlike two independent subscriptions |

**Artemis:** The common task-queue model is one **ANYCAST address** bound to **one queue**, with all workers consuming that queue. If an address binds multiple anycast queues, routing from address to queue is also a broker decision; choose one explicit queue for the pool unless there is a partitioning reason.

**ActiveMQ Classic:** All workers subscribe to a `Queue` with the same name; the message broker dispatches within that queue. **Do not** create a separate queue per replica if the goal is sharing a single job stream.

In JMS, workers do not declare a consumer-group ID like Kafka. A `ConnectionFactory` reaching the broker, a `MessageConsumer` pointing to the right queue, and the proper ACK mode are enough to join the competing group.

## 4. Why Do Workers Receive Unequal Message Counts?

### 4.1. Prefetch and Client-Side Buffering

Brokers typically try to boost throughput by **pushing messages ahead of time** to consumers instead of waiting for each `receive()` call:

```text
Broker invoice.jobs:  M1 M2 M3 M4 M5 M6

Worker A: buffer [M1 M2 M3 M4]  | processes M1 slowly
Worker B: buffer [M5 M6]        | processes M5 very fast
```

If A holds M2–M4 in its client buffer, B may sit waiting even though "unprocessed work" remains in the system. Exact ordering and counts depend on **broker, client version, window/prefetch limits, and ACK**; this diagram is conceptual.

Do not treat prefetch as the number of jobs **being processed concurrently in code**. A sequential Session can still be **pre-allocated** multiple messages.

### 4.2. ActiveMQ Classic and Artemis Parameters Differ

| Broker/client | Typical control mechanism | Illustrative configuration | Trade-off |
| --- | --- | --- | --- |
| **Classic** with OpenWire client | `consumer.prefetchSize` / `ActiveMQPrefetchPolicy` | `queue://invoice.jobs?consumer.prefetchSize=1` in destination syntax supporting options; or `new ActiveMQQueue("invoice.jobs?consumer.prefetchSize=1")` | Small prefetch prevents one consumer from hoarding messages, but increases round-trips and reduces batching |
| **Artemis** with Artemis Core client | `consumerWindowSize` via **byte credits/window** | `tcp://127.0.0.1:61616?consumerWindowSize=0` in client broker URL | `0` disables early client buffering, useful for testing fairness when workers process sequentially; can reduce throughput |

**The two parameters do not share units:** Classic `prefetchSize` is **message count**, whereas Artemis `consumerWindowSize` measures **bytes** in positive window mode; `0` is a special setting to disable pre-buffering. Do not set "`consumerWindowSize=1`" expecting it to equal Classic prefetch of one message.

Artemis also has `consumerWindowSize=-1` allowing unbounded client buffering under this policy; that easily lets one consumer hoard many messages and RAM, making it unsuitable when distributing slow tasks. With large messages or many consumers, balance throughput, RAM, and redispatch capability.

**No even-split guarantee:** `consumerWindowSize=0` or `prefetchSize=1` reduces pre-holding of messages; it **does not force the broker to alternate A, B, A, B**. Fast workers can receive more work, which is usually desirable to utilize capacity well.

### 4.3. Slow Consumer, Fast Consumer, Startup Timing

When worker A takes 2 seconds/job and B takes 0.1 seconds/job, A will process fewer jobs than B. If one worker connects earlier and the broker prefetches many messages to it, distribution skews further. Therefore:

- When measuring distribution, start workers **before the producer**, or record explicit producer/worker start times.
- Use a unique `eventId/jobId` to identify which messages belong to the test run.
- Measure **processed+ACK** per worker, not just dispatched message count.
- Inspect prefetch/window configuration before concluding the broker "fails to balance".

## 5. Job Ordering and What Is Lost When Scaling Horizontally?

Suppose a producer sends:

```text
Job 1: order-42 CREATED
Job 2: order-42 PAID
Job 3: order-42 SHIPPED
```

With three competing consumers, jobs can be dispatched quickly in order yet finish at different times:

```text
Worker A: CREATED (takes 2 seconds)
Worker B: PAID    (takes 0.1 seconds) -> finishes before CREATED
Worker C: SHIPPED (takes 0.2 seconds) -> finishes next
```

A queue with **multiple consumers** does not guarantee **global business completion order**. Even when the broker delivers FIFO under basic conditions, message priority, redelivery, transactions, prefetch, and multiple producers can all alter observed ordering.

### 5.1. When Order Must Be Preserved per Entity

Some problems require sequential processing **within each `orderId`**, while still scaling in parallel across different orders. ActiveMQ Classic and Artemis support **message groups** via `JMSXGroupID` to pin messages of the same group to one consumer under certain conditions.

```java
TextMessage message = session.createTextMessage(json);
message.setStringProperty("JMSXGroupID", orderId);
producer.send(message);
```

Key points:

- **Same `orderId`:** can maintain consumer affinity for the message group, preventing workers A and B from concurrently processing jobs for the same order.
- **Different `orderId`:** groups can be distributed across different workers, preserving horizontal scale.
- **Does not solve DB races automatically:** across multiple queues, non-broker consumers, redeliveries/failovers, or async post-ACK work, business ordering must still be verified independently.
- **Oversized groups / hot keys:** all jobs for one order (or a high-volume customer) can concentrate on a single worker, creating a bottleneck.

If **strict global ordering** across all jobs is required, multi-process competing consumers are usually the wrong model; consider a single sequential consumer or controlled key-based queue partitioning.

## 6. Runnable Example: Multiple JVMs Competing on One Artemis Queue

This example uses **Java 17 + Jakarta Messaging + Apache ActiveMQ Artemis**. A `seed 30` command enqueues 30 jobs; opening two separate terminals running `worker A 1200` and `worker B 150` lets you observe workers of different speeds competing for messages. Each `mvn exec:java` invocation in a **separate terminal** runs in its own JVM, sharing no memory or Session.

### 6.1. Artemis Broker: Declaring Queues and Retry Policy

The broker runs in a **separate process**, with example default Artemis Core port `tcp://127.0.0.1:61616`. In `<ARTEMIS_INSTANCE>/etc/broker.xml`, add **two addresses** inside the existing `<addresses>` section:

```xml
<addresses>
    <address name="invoice.jobs">
        <anycast>
            <queue name="invoice.jobs">
                <durable>true</durable>
            </queue>
        </anycast>
    </address>
    <address name="invoice.DLQ">
        <anycast>
            <queue name="invoice.DLQ">
                <durable>true</durable>
            </queue>
        </anycast>
    </address>
</addresses>
```

Also add to the existing `<address-settings>` section (or create this section if absent):

```xml
<address-settings>
    <address-setting match="invoice.jobs">
        <auto-create-addresses>false</auto-create-addresses>
        <auto-create-queues>false</auto-create-queues>
        <redelivery-delay>1500</redelivery-delay>
        <max-delivery-attempts>5</max-delivery-attempts>
        <dead-letter-address>invoice.DLQ</dead-letter-address>
    </address-setting>
</address-settings>
```

**These are fragments**, do not paste a duplicate `<addresses>` or `<address-settings>` section in the same file. If the instance already defines that queue/address or matching rule, update the existing configuration after checking to avoid duplicates. Start/reload configuration per your broker version's procedure and verify in Console/management that exactly one `invoice.jobs` queue exists under the ANYCAST address of the same name.

For this demo:

- All workers use **`invoice.jobs`**; do not create `invoice.jobs.A`/`invoice.jobs.B`.
- `durable=true` retains the queue definition; producers need `DeliveryMode.PERSISTENT` and the broker needs persistence enabled to survive restarts with appropriate guarantees.
- A rolled-back worker message can be redelivered after **`redelivery-delay=1500` ms**; after exceeding max failures, it moves to `invoice.DLQ` per policy.
- The broker needs an account with SEND permission on the producer queue and CONSUME on the worker queue. Load credentials from environment variables; never embed passwords in code.

### 6.2. Maven Dependencies

Create a Java 17 Maven project with the following `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>competing-consumers-demo</artifactId>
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

`2.38.0` is a **pinned example version**, not an implication of the latest release. Keep `jakarta.jms` API versions aligned between code and the Artemis library. Test broker/client compatibility against your actual versions.

### 6.3. Java Program with `seed` and `worker` Modes

Create `src/main/java/example/messaging/CompetingConsumersDemo.java`:

```java
package example.messaging;

import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class CompetingConsumersDemo {
    private static final String QUEUE = "invoice.jobs";

    private CompetingConsumersDemo() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            throw new IllegalArgumentException(
                "Usage: seed <count> | worker <name> <delayMs> [fail-first]");
        }

        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL",
                "tcp://127.0.0.1:61616?consumerWindowSize=0");
        String user = requireEnv("BROKER_USER");
        String password = requireEnv("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(brokerUrl);

        switch (args[0]) {
            case "seed" -> {
                if (args.length != 2) {
                    throw new IllegalArgumentException("Usage: seed <count>");
                }
                int count = Integer.parseInt(args[1]);
                if (count < 1 || count > 10_000) {
                    throw new IllegalArgumentException(
                            "count must be between 1 and 10000");
                }
                seed(factory, user, password, count);
            }
            case "worker" -> {
                if (args.length != 3 &&
                        !(args.length == 4 && "fail-first".equals(args[3]))) {
                    throw new IllegalArgumentException(
                            "Usage: worker <name> <delayMs> [fail-first]");
                }
                String workerId = args[1];
                long delayMs = Long.parseLong(args[2]);
                if (workerId.isBlank() || delayMs < 0 || delayMs > 60000) {
                    throw new IllegalArgumentException("Invalid worker args");
                }
                boolean failFirst = args.length == 4;
                worker(factory, user, password, workerId, delayMs, failFirst);
            }
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + args[0]);
        }
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment: " + key);
        }
        return value;
    }

    private static void seed(ConnectionFactory factory, String user,
                             String password, int count) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue destination = context.createQueue(QUEUE);
            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);
            String batchId = UUID.randomUUID().toString();

            for (int i = 1; i <= count; i++) {
                String jobId = batchId + "-" + i;
                TextMessage message = context.createTextMessage(
                        "GenerateInvoice " + jobId);
                message.setStringProperty("jobId", jobId);
                producer.send(destination, message);
            }

            // One JMS transaction encompasses the entire send batch.
            context.commit();
            System.out.printf("SEED COMMIT: count=%d batch=%s%n",
                    count, batchId);
        }
    }

    private static void worker(ConnectionFactory factory, String user,
                               String password, String workerId,
                               long delayMs, boolean failFirst) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue destination = context.createQueue(QUEUE);
            JMSConsumer consumer = context.createConsumer(destination);

            System.out.printf("[%s] Ready, processing delay=%d ms%n",
                    workerId, delayMs);

            // Each process owns a separate Session/Connection.
            // Press Ctrl+C in the corresponding terminal to stop the worker.
            while (!Thread.currentThread().isInterrupted()) {
                Message message = consumer.receive(2000);
                if (message == null) {
                    continue;
                }

                try {
                    String jobId = message.getStringProperty("jobId");
                    boolean redelivered = message.getJMSRedelivered();
                    int deliveryCount =
                            message.propertyExists("JMSXDeliveryCount")
                            ? message.getIntProperty("JMSXDeliveryCount")
                            : -1;

                    // Simulate time-consuming work. In reality, do DB writes,
                    // API calls, and idempotency before committing JMS.
                    Thread.sleep(delayMs);

                    if (failFirst && !redelivered) {
                        throw new IllegalStateException(
                                "Simulated transient failure");
                    }

                    context.commit(); // ACK this worker's delivery
                    System.out.printf(
                            "[%s] COMMIT job=%s redelivered=%s attempts=%d%n",
                            workerId, jobId, redelivered, deliveryCount);
                } catch (InterruptedException interrupted) {
                    context.rollback();
                    Thread.currentThread().interrupt();
                    break;
                } catch (Exception processingError) {
                    context.rollback();
                    System.err.printf("[%s] ROLLBACK: %s%n",
                            workerId, processingError.getMessage());
                }
            }
        }
    }
}
```

**Design choices in the example:**

- `consumerWindowSize=0` on the **Artemis Core client** limits pushing messages ahead to the client, making it easier to observe fast workers pulling more work. This is a measurement setting, **not a guarantee of an even-split algorithm**.
- `worker` is a **sequential** receive loop in one JVM/Session. Two terminals running two processes create two independent consumers on the same queue.
- `JMSContext.SESSION_TRANSACTED` lets `context.commit()` confirm a message after processing; `rollback()` lets the broker redeliver per policy.
- `Thread.sleep(delayMs)` merely simulates work, **performing no real DB writes or side effects**. This makes the demo safe to repeat while learning, whereas production needs idempotent processing.
- `fail-first` forces the worker to actively roll back a message on its first delivery if `JMSRedelivered=false`. When the redelivery arrives with `JMSRedelivered=true`, the worker lets it succeed. Depending on redelivery delay, another worker may be chosen for the redelivery.
- `JMSXDeliveryCount` indicates delivery attempts per provider/JMS; the code checks property existence before reading. `-1` in logs means the provider did not supply the property, not an actual delivery count.
- The example catches `Exception` to simulate business failures and roll back. Production apps must **classify errors** (retryable vs. non-retryable), avoid infinite log loops, and route poison messages to DLQ per policy.

### 6.4. Running Three Terminals Concurrently

Provide `BROKER_USER` and `BROKER_PASSWORD` in **each terminal** or via runtime environment. Use configured broker accounts; never use example credentials in production.

**Terminal A — slow worker**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.messaging.CompetingConsumersDemo \
  -Dexec.args="worker A 1200"
```

**Terminal B — fast worker**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.messaging.CompetingConsumersDemo \
  -Dexec.args="worker B 150"
```

**Terminal C — producer**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.messaging.CompetingConsumersDemo \
  -Dexec.args="seed 30"
```

These are multi-line commands for POSIX shells (Linux/macOS). On Windows PowerShell, write **each command on a single line** (or use PowerShell's backtick for line continuation). Each Maven `exec:java` command launches Java main inside **that Maven session's own JVM**, so the two worker terminals are two distinct JVMs.

Observe the logs, e.g.:

```text
[A] Ready, processing delay=1200 ms
[B] Ready, processing delay=150 ms
SEED COMMIT: count=30 batch=...
[B] COMMIT job=...-1 redelivered=false attempts=1
[B] COMMIT job=...-3 redelivered=false attempts=1
[A] COMMIT job=...-2 redelivered=false attempts=1
...
```

**Logs are illustrative only, not a fixed order.** Count `COMMIT` lines per A/B; the total number of **unique** committed `jobId`s will be 30 once the batch finishes, barring errors, TTL, other producers, or leftover backlog. Each worker's job count will not necessarily be 15.

### 6.5. Testing Failures and Cross-Process Redelivery

Test in a learning environment with an empty queue:

1. Run `worker A 3000` and a worker B on the same queue, then `seed 5`. Stop **worker A before it prints `COMMIT`**; the unACKed message can be redelivered by the broker to B once A's connection closes/drops and redelivery policy permits.
2. Run **only one** worker with `worker A 100 fail-first`, then `seed 1`. The first delivery rolls back, and the next should show `redelivered=true`/incremented delivery count. If another consumer exists, the broker may deliver the retry to that consumer.
3. Intentionally induce a permanent error (e.g., modify demo logic to always throw before commit) in an **isolated test environment**. Track `max-delivery-attempts=5` and queue `invoice.DLQ`; a job can move to the DLQ after exhausting configured attempts.

When stopping a worker with `Ctrl+C`, Maven/JVM may run shutdown cleanup paths; **that tests disconnect/rollback, not necessarily a sudden crash**. For real crash testing, kill only the specific test worker process and observe the broker—never kill the broker or workers handling unrelated data.

### 6.6. Verifying via Broker Metrics

In Artemis Console/management, inspect **queue `invoice.jobs`**:

| Metric | What to expect | Interpretation |
| --- | --- | --- |
| **Consumer Count** | 2 when both workers connect | Both subscribe to the same queue |
| **Messages Added** | Increases by 30 when `seed 30` commits | Total enqueued in test run; subtract baseline |
| **Delivering Count** | Can be >0 during processing | Messages delivered but not yet ACKed |
| **Message Count** | Decreases as ACK/commit completes per queue state | Not simply identical to completed business tasks |
| **Messages Acknowledged** | Increases when workers commit | Reflects ACKs recorded by broker |
| **Scheduled Count** | Can rise when redelivery has delay | Messages waiting until redelivery time |
| **DLQ message count** | 0 without errors; increases after poison messages | Messages exceeding error-handling policy |

Metric names and aggregation can differ across broker versions and admin tools. **Measure deltas for each test run**: record metrics before/after and reconcile `jobId`s in logs; pre-existing queue backlog makes totals hard to interpret.

## 7. Preventing Duplicate Processing Across Workers: ACK, Transactions, and Idempotency

A billing/invoicing worker typically writes to a database. A dangerous failure mode:

```text
Worker A receives job-42
    -> DB COMMIT creates invoice successfully
    -> JVM dies BEFORE JMS commit
Broker redelivers job-42 to Worker B
    -> B creates invoice again if no deduplication exists
```

**A JMS transacted Session only covers JMS operations in that Session**; it does not automatically merge DB transactions and JMS ACKs into one atomic transaction. Raising worker count increases the real-world probability of races/retries without changing these underlying semantics.

### 7.1. Idempotent Processing Using a Business Key

PostgreSQL pattern for **once-per-jobId** processing:

```sql
CREATE TABLE processed_invoice_jobs (
    job_id       VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE invoices (
    invoice_id   VARCHAR(128) PRIMARY KEY,
    order_id     VARCHAR(128) NOT NULL UNIQUE
);
```

Consumer business code executes logic inside **one DB transaction**:

```sql
BEGIN;

-- Only one DB transaction can record a given jobId.
INSERT INTO processed_invoice_jobs (job_id)
VALUES (:job_id)
ON CONFLICT (job_id) DO NOTHING
RETURNING job_id;

-- ONLY IF the INSERT above actually returned a row:
--   INSERT invoice / UPDATE business state in the same DB transaction.
--   Enforce UNIQUE on the business key to prevent two different jobIds
--   from creating the same invoice for one order.

COMMIT;
```

Only after the DB commit succeeds (or confirms the job was already processed) does the worker call **`context.commit()` on JMS**. On DB failure, roll back the DB and `context.rollback()` JMS. If the JVM dies after DB commit, the redelivery sees `job_id` already exists and can ACK without issuing a second invoice.

**Do not rely on an in-memory `ConcurrentHashMap` for deduplication:** two JVMs do not share memory, and a JVM restart wipes state. Use a shared durable store or other business constraint. Using `JMSMessageID` as the key is also risky if producer retries create a new message with a different ID; prefer a **stable business `jobId/eventId`**.

### 7.2. What Happens When Two Workers Inadvertently Process the Same Job?

Normally the broker does not actively deliver **the same in-flight delivery** to two consumers concurrently on one queue. However, a worker can stall, the network can drop, and the broker detects the lost connection and **redelivers** the message to another worker while the old worker is still executing external side effects outside the broker.

Therefore, "competing" **is not a distributed lock on business data**. If side effects require strong mutual exclusion, use DB transactions/unique constraints, optimistic locking, idempotency keys at target APIs, or work ownership with fencing tokens; JMS ACK alone does not resolve this race.

### 7.3. Batch ACK and Transaction Scope

A transacted `JMSContext` can consume multiple messages before `commit()`. On rollback, **all uncommitted deliveries in that transaction** can be redelivered, and external side effects must be safe to re-run. When learning competing consumers, stick to **one message per transaction** like the example before experimenting with batching to measure throughput.

With `AUTO_ACKNOWLEDGE` and synchronous `receive()`, a message may already be ACKed when `receive()` returns, **before** code hits the DB. That reduces retry capability if the worker dies between receive and processing. For critical work, choose post-processing ACK (`CLIENT_ACKNOWLEDGE` within session scope, or transacted Session) and design matching idempotency.

## 8. Scaling: When Does Adding Workers Actually Help?

A simple estimate:

```text
Arrival rate (λ) = 10 jobs/s
Average worker processing time = 0.5 s/job
Theoretical capacity per worker ≈ 1 / 0.5 = 2 jobs/s
N independent workers ≈ N × 2 jobs/s (ignoring overhead)
```

So the backlog **stops growing**, sustained processing throughput must exceed arrival rate for long enough, plus headroom for bursts and errors. This formula is only an **estimate assuming independent worker resources**, ignoring DB locks, network, consumer windows, transaction commits, and producer flow control.

### 8.1. Bottlenecks Not Solved by Adding Consumers

- **External DB/API:** If all workers write to one hot-locked table or hit a rate-limited service, adding workers can worsen latency and errors.
- **Broker/storage:** Full/slow disk journals, huge backlogs, or flow control prevent producers/consumers from scaling arbitrarily.
- **Large message groups:** `JMSXGroupID` funnels high-volume jobs onto one consumer; extra workers cannot help that group.
- **Ordered workloads:** If all jobs must be serialized, high throughput and strict global order conflict.
- **Excessive prefetch/window:** Jobs get pre-allocated to slow workers; shrinking buffers rebalances work at the cost of more round-trips.
- **Startup/handshake overhead:** Continuously spawning and exiting short-lived workers wastes connections and churns queues; run long-lived workers with clean shutdown.

### 8.2. Scale by Queue Depth or Age?

Scaling purely on **queue depth** can react late to slow jobs or get misled by delivering messages. A practical signal set:

- **Oldest message age / time in queue:** The delay users actually experience.
- **Queue pending + delivering + scheduled:** Avoids misjudging backlog sitting in client buffers.
- **Input enqueue rate vs. ACK throughput:** If input is 500/s while ACKs are 300/s, backlog grows.
- **Worker CPU, memory, DB pool utilization, and errors:** Ensures extra workers won't exhaust shared resources.
- **Redelivery/DLQ rate:** If the queue grows from poison messages, scaling workers won't fix the root cause.

When using autoscaling on Kubernetes, scaling out/in workers must use **graceful shutdown**: stop accepting new messages, allow in-progress work to complete/commit within a grace window, then close consumer/connection. If killed mid-work, the broker will redeliver and the app must tolerate duplicates.

### 8.3. A Worker Pool Is Not Automatically a Leader-Elected Distributed System

Independent workers listen on the same queue. You don't need leader election per job when the broker distributes messages, yet the broker **does not manage transactions of systems outside JMS**. If an operation must execute once across external systems, use unique constraints/idempotency or dedicated coordination. Never cite "only one consumer receives at a time" as proof against races.

## 9. Classic vs. Artemis When Tuning Competing Consumers

| Topic | ActiveMQ Classic | ActiveMQ Artemis |
| --- | --- | --- |
| Declaring a worker group | Multiple consumers on the same `Queue` | Multiple consumers on the same queue (typically under an ANYCAST address) |
| Primary pre-allocation | Message-count **Prefetch policy** | Byte-credit **Consumer flow control/window** |
| Example config for slow work | `consumer.prefetchSize=1` (via OpenWire destination) | `consumerWindowSize=0` (Artemis Core client URL) |
| In-flight state | Queue dispatch/prefetch and ACK | Queue delivering/consumer credits and ACK |
| Retry/DLQ | Client-side `RedeliveryPolicy` and broker DLQ policy, per configuration | `redelivery-delay`, `max-delivery-attempts`, `dead-letter-address` in address settings |
| Message grouping | `JMSXGroupID` supports group affinity | `JMSXGroupID` and message grouping mechanism |
| Observability | JMX/Web Console: QueueSize, Enqueue/Dequeue, InFlight... | Artemis Console/management: ConsumerCount, MessagesAdded/Acknowledged, Delivering, Scheduled... |

**Do not copy parameters verbatim between the two brokers.** Artemis `consumerWindowSize` is not equivalent in name or unit to Classic `consumer.prefetchSize`. Both aim to limit client-side buffering under specific workloads; verify against your exact client/version/protocol.

## 10. Common Pitfalls and How to Verify

| Symptom | Common cause | Check and fix |
| --- | --- | --- |
| Two workers both receive every event | Different queues/subscriptions or independent topics | Check the exact destination each process consumes; use one shared queue to compete |
| Worker A gets almost all jobs, B stays idle | A connected early with large prefetch/buffer; B has few credits or joined late | Inspect window/prefetch, in-flight, and start times; try smaller window |
| Fast worker B exists, yet backlog won't shrink | A holds many unACKed messages; DB bottleneck or heavy redeliveries | Check delivering, ACK rate, DB latency, retry policy |
| Pending queue is 0, yet some jobs aren't done | Messages sit in client buffers/in-flight | Check delivering/in-flight, not only pending |
| Job processed twice after worker restart | DB committed before JMS ACK; or producer retried after ambiguous send | Use business `jobId`, DB unique constraint/inbox table |
| Adding workers lowers throughput | Contention on DB/API, hot locks, disk I/O | Measure sustained throughput and external resources |
| Later job finishes before earlier job | Multiple consumers, differing worker speeds, redeliveries | Use key-based grouping/partitioning if order is needed, or accept eventual processing |
| Worker repeatedly rolls back one message | Poison payload, permanent business error | Classify errors, cap retries, route to DLQ |
| Messages never reach worker after retry | Redelivery delay, queue selector, ACL, or moved to DLQ | Inspect scheduled/delivering/DLQ and broker logs |
| Each worker shares one `JMSContext` across threads | Session is not safe for concurrent calls | One Session per worker/thread, or framework-managed listener container |

**Logical investigation order:** Check queue topology → consumer count → in-flight/delivering → ACK throughput → prefetch/credits → DB/side-effect errors → redelivery/DLQ. Changing worker count before understanding these metrics can mask bugs.

## 11. Verification Exercises

### Exercise 1 — Do Multiple Processes Split 30 Jobs Evenly?

Run `worker A 1000` and `worker B 100` in two terminals, then `seed 30`. Record the `jobId`s printed with `COMMIT` by each worker.

**Requirement:** What is the total unique `jobId` count once the queue finishes? Why can A and B differ widely? Change `consumerWindowSize=0` to a positive window and compare distribution, delivering count, and total completion time.

**Solution guide:** The total should equal 30 unique jobs in an error-free run; A/B have no equal-split contract. Window/buffering, processing speed, and connection timing determine how jobs are allocated and ACKed.

### Exercise 2 — Killing a Worker Mid-Processing

Run A with a 5-second delay and B with a 0.2-second delay; send 10 jobs. Stop A **before it commits** a job; trace that job's `jobId` and `JMSRedelivered` upon redelivery.

**Requirement:** Does the message vanish? Must B necessarily be the one to receive it? What if A's DB already committed before A died?

**Solution guide:** Uncommitted/unACKed messages must undergo broker redelivery/recovery per policy; the next recipient may be B or A after reconnecting. DB side effects must be idempotent because JMS ACK and DB commit are separate boundaries.

### Exercise 3 — Avoiding Duplicate Invoices

Two JVMs process jobs for `orderId=ORD-1001`. A producer may resend the same event on timeout.

**Requirement:** Design DB deduplication keys using `jobId` and `orderId`; explain why an in-memory set in A cannot protect B; explain the DB commit → JMS commit boundary.

**Solution guide:** Use unique `jobId` in an inbox/processed table and unique `orderId` in the invoices table inside one DB transaction for checking and side effects. ACK JMS after DB commit; retries seeing the job already done ACK without issuing another invoice.

### Exercise 4 — Do Multiple Business Groups Compete?

Both Billing and Analytics must receive **every** `OrderCreated` event, while each group runs 3 worker replicas to scale.

**Requirement:** Sketch the queue/topic topology so both groups receive independently while the three workers inside each group **compete** with one another.

**Solution guide:** Use a topic/multicast address with **two separate subscription queues** (one for Billing, one for Analytics); each group opens three consumers on **its own group queue**. Do not have all six workers listen on one shared queue if both Billing and Analytics must process every event.

### Exercise 5 — When Ordering Matters

An order goes `Created → Paid → Shipped`. Multiple workers process events asynchronously.

**Requirement:** Explain why completion order can be wrong; try setting `JMSXGroupID=orderId` and examine its benefits/limits; give an example where a hot-key group degrades scale.

**Solution guide:** Parallel workers lack global completion order. Message grouping can maintain group affinity within one queue, though worker failover, redeliveries, external side effects, and hot keys still require dedicated design.

## 12. Official References

1. Apache ActiveMQ Classic — [What is the Prefetch Limit For?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): pre-dispatched message counts, slow-consumer impact, and choosing small prefetch.
2. Apache ActiveMQ Classic — [Message Groups](https://activemq.apache.org/components/classic/documentation/message-groups): `JMSXGroupID` and group-based dispatch.
3. Apache ActiveMQ Artemis — [Consumer Flow Control](https://activemq.apache.org/components/artemis/documentation/latest/flow-control.html): consumer window/credits, client-side buffering, and `consumerWindowSize`.
4. Apache ActiveMQ Artemis — [Address Model](https://activemq.apache.org/components/artemis/documentation/latest/address-model.html): ANYCAST/MULTICAST and queues.
5. Apache ActiveMQ Artemis — [Message Grouping](https://activemq.apache.org/components/artemis/documentation/latest/message-grouping.html): affinity, multi-consumer limits, and grouping handlers.
6. Apache ActiveMQ Artemis — [Message Redelivery and Undelivered Messages](https://activemq.apache.org/components/artemis/documentation/latest/undelivered-messages.html): retries, `redelivery-delay`, `max-delivery-attempts`, and DLQ.
7. Jakarta Messaging — [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/): queues, Session transactions, ACK, and redelivery.

> **Remember:** Multiple competing consumers on the **same queue** distribute work across JVMs and scale throughput, yet brokers can **pre-buffer** messages, skew distribution, and redeliver after failures. Only ACK/commit JMS after tasks succeed, use durable `jobId` keys to prevent duplicate execution, monitor delivering/ACK/DLQ metrics instead of queue depth alone, and protect ordering by business key when needed.
