# Queues and the Competing Consumers Pattern

> **Chapter:** Queues and Topics  
> **Scope:** **Queue** and **competing consumers** mechanics in Apache ActiveMQ Classic/Artemis: one queue, multiple independent workers, work distribution, acknowledgment, redelivery, ordering, load coordination, and hands-on Java JMS.  
> **Focus:** Understand precisely what happens when multiple consumers read from **one queue**, rather than revisiting general broker architecture or implementing the topic model.

## 1. Learning Objectives

- Explain the rule that **one queue message is delivered to one consumer at a time** and distinguish **delivered** from **successfully processed/ACKed**.
- Create **two or more independent JMS consumers** subscribed to the same queue on ActiveMQ Artemis, then observe messages being distributed across workers.
- Explain why load distribution **does not guarantee round-robin**, and how processing time, in-flight messages, prefetch/consumer window, and ACK speed affect it.
- Choose between **AUTO_ACKNOWLEDGE** and a **transacted session** when processing work; handle rollbacks, consumer crashes, and **redelivery**.
- Build an **idempotent** consumer, understand ordering limits with multiple workers, and know when **message groups** are needed.
- Estimate worker capacity using arrival/processing rates, monitor backlogs, and design an error-message handling path that does not stall the entire system.

## 2. Queues and Competing Consumers: Core Semantics

Suppose a system receives requests to generate documents. Each request is a job with its own `taskId`; a worker group runs multiple replicas of the same application. The producer sends `job-001` through `job-006` sequentially to the queue `lab.worker.jobs`.

```mermaid
flowchart LR
    P["Producer<br/>sends 6 jobs"] --> Q[("Queue<br/>lab.worker.jobs")]
    Q -->|"dispatch"| A["Consumer A"]
    Q -->|"dispatch"| B["Consumer B"]
    Q -->|"dispatch"| C["Consumer C"]
    A --> DB[("Business system")]
    B --> DB
    C --> DB
```

The three consumers **compete to receive messages from the same queue** (*competing consumers*). When a message is dispatched to A, the broker does not simultaneously broadcast copies of that message to B and C as in a broadcast model. After A processes and successfully acknowledges it according to the active JMS mode, the message is considered complete and the broker can remove it from the queue.

However, **do not interpret this rule as “business logic is guaranteed to execute exactly once”**. If A crashes, rolls back, or loses connection before the broker records the ACK/commit, the message may be redelivered to A or another consumer. If A has already written to the database but the ACK fails, redelivery will cause duplicate processing if idempotency is missing.

### 2.1 Three States to Distinguish

| Logical state | Where is the message? | Practical meaning |
|---|---|---|
| **Ready / pending** | Sitting in the queue, not yet delivered to a consumer. | An eligible consumer can pick up the job. |
| **Dispatched / in-flight** | Sent to a consumer or sitting in the client-side buffer, awaiting processing/acknowledgment. | Should not be counted as finished; may be redelivered if the consumer fails. |
| **Acknowledged / committed** | The broker has recorded completion of the receive operation per the JMS mode. | The message is released from the queue; external database state outside JMS still requires its own guarantees. |

Metric names in the web console can differ between Classic and Artemis. For example, Artemis typically displays **message count**, **delivering count**, and **consumer count** to reflect the number of messages in the queue, the number currently being delivered, and the number of consumers, respectively, though exact meanings and counting rules should be checked against the broker version when monitoring.

### 2.2 An Illustrative Dispatch Timeline

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker/Queue
    participant A as Consumer A
    participant C as Consumer B
    P->>B: Send job-001, job-002, job-003
    B->>A: Dispatch job-001
    B->>C: Dispatch job-002
    A->>A: Process job-001 (slow)
    C->>C: Process job-002 (fast)
    C->>B: ACK/commit job-002
    B->>C: Dispatch job-003
    C->>B: ACK/commit job-003
    A->>B: ACK/commit job-001
```

This is **one possible scenario**, not a mandated dispatch schedule. The send order is 001 → 002 → 003, but the **completion** order can be 002 → 003 → 001. The broker does not promise to divide the number of jobs strictly equally across consumers.

### 2.3 Brief Difference from Topics

To choose the right model, just remember: **multiple consumers on the same queue** normally **split** a set of jobs; **multiple topic subscriptions** normally **receive separate copies** of the same event. Running more workers for a queue does not create additional copies of a job for every worker to process. If both Warehouse and Accounting must each process an event independently, design multiple appropriate subscriptions/queues rather than attaching both systems to the same queue and expecting both to receive it.

## 3. How Is a Queue Represented in Classic and Artemis?

At the **JMS** layer, Java declares `Queue queue = context.createQueue("lab.worker.jobs")`. Both ActiveMQ Classic and Artemis support this concept. The difference lies in broker-side configuration:

| ActiveMQ Classic | ActiveMQ Artemis |
|---|---|
| A JMS queue corresponds to a Queue-type destination, e.g. `lab.worker.jobs`. | A JMS queue is typically mapped to an **address** with **ANYCAST** routing and a **queue** bound to that address. |
| Multiple consumers listen on the same queue destination to share messages. | Multiple consumers listen on **the same queue** on an ANYCAST address to share messages. |
| Has a consumer-side **prefetch** mechanism that can affect work distribution. | Has **consumer credit/window** and message delivery/in-flight tracking that can affect work distribution. |
| Redelivery/DLQ policies typically involve `RedeliveryPolicy` and `deadLetterStrategy`. | The broker supports `address-settings` for redelivery, max-delivery-attempts, and dead-letter-address. |

Example partial **`broker.xml` configuration for Artemis** for a pre-created job queue:

```xml
<addresses>
    <address name="lab.worker.jobs">
        <anycast>
            <queue name="lab.worker.jobs" durable="true"/>
        </anycast>
    </address>
</addresses>
```

This is a **snippet** placed inside the appropriate `<addresses>` section of an existing broker configuration, not a complete `broker.xml` file. If the queue is already auto-created, do not declare a duplicate without checking the configuration. `durable="true"` refers to the queue; whether messages survive a restart also depends on **persistent delivery**, the storage mechanism, and broker policies.

In this example, one address has one queue, so consumers reading `lab.worker.jobs` are competing consumers. Artemis also allows richer address/queue models; **multiple queues under one address** does not mean multiple consumers under **the same queue**. When troubleshooting, verify the exact **address**, **queue** name, and **routing type**.

## 4. Work Distribution Mechanism and Factors That Change Results

### 4.1 No Guarantee of Even Distribution

Suppose A processes each job in 100 ms, while B takes 1 second. When the queue has many jobs, A can complete more jobs than B. The number received also depends on:

1. **When consumers connect.** A consumer that arrives first may be pre-dispatched multiple messages by the broker.
2. **Prefetch/consumer window.** Messages already allocated to a consumer may be waiting in the client buffer even though the worker has not processed them yet.
3. **Acknowledgment speed.** A worker that commits quickly usually becomes eligible to receive more work sooner.
4. **Message selectors, priority, and grouping.** Filtering, priority, and grouping rules can restrict which consumer receives a message.
5. **Redelivery, network errors, or consumer disconnects.** In-flight work may return to be processed by another worker.

An example of observed results might be:

| Worker | Completed tasks | Task count |
|---|---|---:|
| A | 001, 003, 005, 006 | 4 |
| B | 002, 004 | 2 |

This is only **one illustrative result**, not deterministic distribution. Running again can yield a different ratio, even with the same number of workers.

### 4.2 Prefetch and Consumer Window

In **ActiveMQ Classic**, prefetch can allow the broker to dispatch multiple messages to a consumer before the consumer ACKs each message. In **Artemis**, receive credit allocation via **consumer window** controls the amount of in-flight data, usually measured by data size rather than simply message count.

If consumer A buffers many messages ahead but processes very slowly, B may sit idle while some jobs remain in A's buffer. Lowering prefetch/window can make distribution fairer and respond faster to load changes, at the cost of more network round-trips and lower throughput in some scenarios. Setting it too high can improve throughput for small messages, but the impact of a slow or crashed worker becomes larger.

**There is no universal optimal value.** Load-test with realistic message sizes, RTT, processing times, and worker counts; monitor queue depth, in-flight counts, and processing latency before tuning. Avoid copying Classic's `queuePrefetch` settings verbatim into Artemis because the two mechanisms and client APIs differ.

### 4.3 Adding Consumers Does Not Always Increase Throughput

If 1 worker can process 60 jobs/minute and incoming traffic arrives at 240 jobs/minute, three workers only reach about 180 jobs/minute under ideal conditions: the backlog still grows by about 60 jobs/minute. Four workers can mathematically match the arrival rate, but have **no spare capacity to drain the existing backlog**. Five workers have an ideal capacity of 300 jobs/minute, creating 60 jobs/minute of headroom to drain the pending backlog, provided the downstream database/API can keep up.

An initial estimate:

\[
\mu_{\text{system}} \approx \min(N\times\mu_{\text{worker}},\ \mu_{\text{dependency}})
\]

Where \(N\) is the number of workers, \(\mu_{\text{worker}}\) is the average processing rate of one worker, and \(\mu_{\text{dependency}}\) is the limit imposed by downstream database/API/CPU/IO. If the arrival rate \(\lambda\) exceeds the actual exit rate, the backlog will grow; adding workers beyond the dependency limit will only overload the system further.

## 5. Hands-On Java JMS: Two Workers Consuming One Queue

The goal of this lab is to **observe competing consumers**, so the producer sends 12 independent messages, two consumer processes listen on `lab.worker.jobs`, and each consumer commits a message after finishing processing.

**Example prerequisites:** JDK 17, Gradle 8.x, and **Apache ActiveMQ Artemis** accepting JMS TCP connections at `tcp://localhost:61616`. The example defaults to lab credentials user `labuser` and password `labpass123`; replace with your actual lab configuration if different. The broker must allow auto-creation of queues or have `lab.worker.jobs` declared as in Section 3.

### 5.1 Create a Small Project Structure

```text
queue-competing/
├── settings.gradle
├── build.gradle
└── src/
    └── main/
        └── java/
            └── lab/
                └── CompetingConsumersLab.java
```

**`settings.gradle`:**

```groovy
rootProject.name = 'queue-competing'
```

**`build.gradle`:**

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'jakarta.jms:jakarta.jms-api:3.1.0'
    implementation 'org.apache.activemq:artemis-jakarta-client:2.37.0'
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.16'
}

application {
    mainClass = 'lab.CompetingConsumersLab'
}
```

The example uses **Jakarta Messaging** (importing `jakarta.jms.*`) and the matching Artemis client; library versions are pinned to give learners concrete inputs and do not represent the latest releases. **ActiveMQ Classic 5.x** typically uses `activemq-client` with `javax.jms.*`; switching brokers/clients requires checking APIs, dependencies, and configuration, not just changing the URL.

### 5.2 Producer and Consumer Code

Create **`src/main/java/lab/CompetingConsumersLab.java`**:

```java
package lab;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class CompetingConsumersLab {
    private static final String QUEUE_NAME = "lab.worker.jobs";

    private CompetingConsumersLab() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 2 ||
                (!"send".equals(args[0]) && !"work".equals(args[0]))) {
            System.err.println("Usage: send <count> | work <workerName>");
            return;
        }

        String brokerUrl = env("BROKER_URL", "tcp://localhost:61616");
        String user = env("BROKER_USER", "labuser");
        String password = env("BROKER_PASSWORD", "labpass123");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        // Each process has its OWN JMSContext/transaction.
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(QUEUE_NAME);
            if ("send".equals(args[0])) {
                int count = Integer.parseInt(args[1]);
                if (count < 1 || count > 1000) {
                    throw new IllegalArgumentException(
                            "count must be between 1 and 1000");
                }
                sendJobs(context, queue, count);
            } else {
                consumeJobs(context, queue, args[1]);
            }
        }
    }

    private static void sendJobs(
            JMSContext context, Queue queue, int count) throws JMSException {
        JMSProducer producer = context.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT);

        for (int i = 1; i <= count; i++) {
            String taskId = String.format("job-%03d", i);
            TextMessage message = context.createTextMessage(
                    "Render document for " + taskId);
            message.setStringProperty("taskId", taskId);
            producer.send(queue, message);
        }
        // Commit the entire batch of messages in the producer's transaction.
        context.commit();
        System.out.println("SENT " + count + " jobs to " + QUEUE_NAME);
    }

    private static void consumeJobs(
            JMSContext context, Queue queue, String workerName)
            throws InterruptedException {
        JMSConsumer consumer = context.createConsumer(queue);
        long processingMs = Long.parseLong(env("LAB_WORK_MS", "500"));
        if (processingMs < 0) {
            throw new IllegalArgumentException("LAB_WORK_MS must be >= 0");
        }

        System.out.println("Worker " + workerName
                + " listening on " + QUEUE_NAME
                + " (stop with Ctrl+C)");
        while (true) {
            Message message = consumer.receive(5_000);
            if (message == null) {
                // Queue temporarily empty; worker keeps waiting.
                continue;
            }

            String taskId = null;
            try {
                taskId = message.getStringProperty("taskId");
                System.out.println(workerName + " PROCESSING " + taskId
                        + ", redelivered=" + message.getJMSRedelivered());

                // Replace with idempotent business logic in a real application.
                Thread.sleep(processingMs);

                // Commit JMS session to acknowledge message receipt.
                context.commit();
                System.out.println(workerName + " COMMITTED " + taskId);
            } catch (InterruptedException interrupted) {
                context.rollback();
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (Exception error) {
                // Roll back so the broker can redeliver per policy.
                context.rollback();
                System.err.println(workerName + " FAILED " + taskId
                        + ": " + error.getMessage());
            }
        }
    }

    private static String env(String name, String defaultValue) {
        String value = System.getenv(name);
        return value == null || value.isBlank()
                ? defaultValue : value;
    }
}
```

**Key decisions in the code:**

1. Both consumers create a destination with the same name **`lab.worker.jobs`**; each process connects separately, so they compete to receive from **the same queue**.
2. Each consumer has a `JMSContext` in **`SESSION_TRANSACTED`** mode, committing **after each job**. A `JMSContext`/session must not be used concurrently from multiple threads; if running multiple consumers in the same JVM, give each worker its own session/context.
3. The producer uses `PERSISTENT` and commits after sending the entire batch. The consumer does not use `AUTO_ACKNOWLEDGE` to avoid ACKing before the simulated processing step.
4. `taskId` is a **stable business identifier** for reconciliation/idempotency; `JMSMessageID` is a provider-assigned ID and should not be treated as the business key across producer retries.
5. `Thread.sleep` only simulates processing time and **does not represent a database transaction**. If real business logic writes data outside the broker, it must have its own commit/idempotency strategy.

### 5.3 Run Two Workers and Observe Load Sharing

From the directory containing `build.gradle`, if the project does not yet have a wrapper, you can generate it with `gradle wrapper --gradle-version 8.10.2` after installing a compatible Gradle version. Build the application distribution once:

```bash
./gradlew installDist
```

On Windows PowerShell, use `.\gradlew.bat installDist`. The `installDist` command generates scripts and runtime dependencies so terminals can run **independent Java processes**; this makes competing consumption clearer to observe than running multiple Gradle builds in parallel.

**Linux/macOS — open three terminals:**

```bash
# Terminal A (worker A):
./build/install/queue-competing/bin/queue-competing work A

# Terminal B (worker B):
./build/install/queue-competing/bin/queue-competing work B

# Terminal C (producer, run after A and B are ready):
./build/install/queue-competing/bin/queue-competing send 12
```

**Windows PowerShell — three similar terminals:**

```powershell
# Terminal A:
.\build\install\queue-competing\bin\queue-competing.bat work A

# Terminal B:
.\build\install\queue-competing\bin\queue-competing.bat work B

# Terminal C:
.\build\install\queue-competing\bin\queue-competing.bat send 12
```

If the broker requires different credentials/URL, set `BROKER_URL`, `BROKER_USER`, and `BROKER_PASSWORD` in **each terminal** before running. Hardcoded default username/password values are only for local lab use, never for production code.

Illustrative output (order varies with load):

```text
# Terminal C
SENT 12 jobs to lab.worker.jobs

# Terminal A
Worker A listening on lab.worker.jobs (stop with Ctrl+C)
A PROCESSING job-001, redelivered=false
A COMMITTED job-001
A PROCESSING job-003, redelivered=false
A COMMITTED job-003
...

# Terminal B
Worker B listening on lab.worker.jobs (stop with Ctrl+C)
B PROCESSING job-002, redelivered=false
B COMMITTED job-002
B PROCESSING job-004, redelivered=false
B COMMITTED job-004
...
```

Do not expect an exact "A gets odd numbers, B gets even numbers" split. After both workers have received and committed all 12 jobs, **each `taskId` should appear exactly once in the `COMMITTED` log set of a normal, failure-free run**. If a worker is interrupted during processing or the producer resends the same `taskId`, duplicate `PROCESSING` entries may appear; logs help observation and do not prove **exactly-once** at the business layer.

**Uneven distribution experiment:** in terminal A, before starting the worker, set `LAB_WORK_MS=3000`, while leaving B at the default 500 ms. In PowerShell:

```powershell
$env:LAB_WORK_MS = "3000"
```

In Bash/Zsh:

```bash
export LAB_WORK_MS=3000
```

Run both workers again on an empty queue and send 12 jobs. Worker A processes slower, but actual distribution is still affected by prefetch/consumer window, dispatch scheduling, and ACKs. Do not use the result of a single run to conclude the broker's distribution algorithm.

## 6. ACK, Transactions, and Failures While a Worker Holds a Message

### 6.1 When Exactly Does the Broker Consider a Job Complete?

For a consumer using `SESSION_TRANSACTED`, the broker considers messages received in the JMS transaction acknowledged when `context.commit()` succeeds. On `rollback()`, the receive transaction is not completed and the message can be redelivered by the broker according to the redelivery policy.

```mermaid
flowchart TD
    Q[("Queue: lab.worker.jobs")] --> W["Worker receives job"]
    W --> X["Execute business logic"]
    X --> O{"Success?"}
    O -->|"Yes"| C["Commit JMS transaction"]
    C --> D["Broker marks message complete"]
    O -->|"No"| R["Rollback / session disconnected"]
    R --> P{"Redelivery attempts left?"}
    P -->|"Yes"| Q
    P -->|"Exhausted and DLQ policy exists"| L[("Dead Letter Queue")]
```

`AUTO_ACKNOWLEDGE` suits simple applications, but when using synchronous receive APIs it usually cannot precisely tie the timing of the ACK to database writes. A transacted session establishes a clear ACK boundary on the JMS side, yet **a JMS transaction does not automatically encompass external database/JPA/REST transactions**.

### 6.2 Four Scenarios to Analyze

| Scenario | What can the broker do? | Condition for business correctness |
|---|---|---|
| Worker has not received the job and stops | Job remains pending in the queue if stored properly. | Another worker picks it up when ready. |
| Worker receives the job but dies **before commit** | The job may be redelivered by the broker after determining the receive session is no longer valid. | Do not assume the job never ran; the consumer must be idempotent. |
| Worker writes to DB successfully but dies **before JMS commit** | The job may be redelivered even though the DB has already changed. | Record processed `taskId` and deduplicate inside the database transaction. |
| Worker commits JMS successfully, then application errors | Under JMS semantics, the job is ACKed so the broker normally will not redeliver it automatically. | Commit only after business effects have been safely persisted. |

Broker detection of a lost connection can have latency; during a network partition, the old worker and a new worker may have **overlapping processing windows**. Therefore, invariants like not charging twice or not generating two documents must be enforced at the **business data layer**, not solely by queue mechanics.

### 6.3 Intentional Redelivery Experiment

To observe this (only in a lab environment), you can set `LAB_WORK_MS=20000` for worker A, run worker B normally, and send a batch of jobs. When A prints `PROCESSING job-...` before printing `COMMITTED`, forcibly terminate **only worker A's process** to simulate a crash, then monitor B/the queue in the console. The broker can redeliver the uncommitted job once it detects the lost connection, and at that point `JMSRedelivered` will typically be `true`.

This test does not guarantee the outcome happens on a fixed timer: messages may be prefetched, the broker needs time to detect disconnect, and the number of redelivery attempts depends on configuration. Never run this experiment on a production queue or use commands that wipe broker data.

## 7. Idempotency: Protecting Business Logic on Duplicate Delivery

Suppose a worker creates an invoice from `job-007`. One execution successfully saves the invoice to the database, but the JMS connection drops before commit. The broker redelivers `job-007` to another worker. If every delivery unconditionally runs a new `INSERT invoice` without checking keys, the customer could receive two invoices.

One way to build an idempotent consumer is to place a **unique constraint** on the processed job identifier and record completion **in the same database transaction as the business change**. Example with PostgreSQL:

```sql
CREATE TABLE processed_jobs (
    task_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Processing flow for a job:

1. Start a database transaction.
2. Attempt to insert `taskId` into `processed_jobs`. If it already exists, treat the job as already processed and do not reapply business effects.
3. If this is a new job, perform the business changes (e.g. writing the document) **in the same database transaction**.
4. Commit the database.
5. **After the database commit succeeds**, commit the JMS session to ACK the message.

PostgreSQL transaction illustration for a new `taskId`:

```sql
BEGIN;

INSERT INTO processed_jobs (task_id)
VALUES (:task_id)
ON CONFLICT (task_id) DO NOTHING
RETURNING task_id;

-- Only create/modify business data if INSERT returns a row.
-- Subsequent business operations stay inside THIS SAME transaction.

COMMIT;
-- The Java application calls context.commit() for JMS AFTER the step above.
```

The SQL shows the mechanism; in Java, check the actual inserted row count and use a unified database connection/transaction. If the DB transaction fails, roll back the DB and roll back JMS. If the DB committed but the JMS commit failed, a redelivery is recognized via `processed_jobs` and can be ACKed without running the business logic a second time.

**Identifier note:** if the producer retries sending **the same job**, `taskId` must remain the same. Generating a new ID on every retry prevents the deduplication table from detecting the business duplicate. If a legitimate task is meant to run repeatedly on a schedule, define the key per **scheduled execution**, so valid runs are not blocked.

## 8. Ordering, Concurrency, and Message Grouping

### 8.1 FIFO Queue Does Not Mean FIFO Completion

With one producer and one sequential consumer, normal messages can be received in enqueue order provided priorities, selectors, or redeliveries do not alter it. With multiple consumers:

- `job-001` might be processed by A in 10 seconds;
- `job-002` might be processed by B in 100 ms;
- `job-002` finishes before `job-001`.

Priorities, prefetch, rollbacks, and multiple producers can also affect observed order. If business logic requires `OrderUpdated(version=2)` to run strictly **after** version 1, do not rely solely on "same queue" and "sent in order".

### 8.2 Solution: Group by Business Key

ActiveMQ Classic and Artemis support **message groups** to keep messages sharing a group pinned to a given consumer over a period of time, depending on implementation/configuration. On the producer, set the standard commonly used property `JMSXGroupID` to the business key:

```java
TextMessage message = context.createTextMessage("Update order");
message.setStringProperty("taskId", "ORD-101-v2");
message.setStringProperty("JMSXGroupID", "ORD-101");
producer.send(queue, message);
```

Updates for `ORD-101` use the same `JMSXGroupID`; other orders have different groups and can still be processed in parallel. This mechanism preserves **dispatch affinity**, does not create multi-message transactions, does not deduplicate, and does not guarantee external systems observe strict order if a worker runs multiple tasks concurrently within one group.

**Trade-off:** a "hot" group can overload one worker while other workers remain idle. For stronger consistency requirements, consider adding **version checks**, optimistic locking, deduplication, or reorganizing the grouping key.

### 8.3 Consumer Selectors and Splitting Work by Type

In JMS, a `MessageSelector` allows a consumer to receive only messages matching a property filter, for example:

```java
JMSConsumer northConsumer =
        context.createConsumer(queue, "region = 'north'");
```

If consumers only accept `region='north'` while the queue accumulates `region='south'` jobs, those `south` jobs can remain in the backlog if no matching consumer exists. This is **filtering on the same queue**, not creating independent topic-style subscriptions. When you need separate ownership, priorities, or SLOs, it is often better to create **separate queues** rather than overusing selectors on one large queue.

## 9. Redelivery, Retry, and DLQ with Multiple Consumers

A message with an invalid payload can cause **every worker to fail**. Rolling back and redelivering indefinitely wastes CPU/logs and can slow down healthy jobs. Distinguish:

- **Transient errors:** database timeouts, external dependency unavailable → bounded retries with backoff.
- **Permanent errors:** message missing required fields, invalid codes → move to DLQ early for investigation.
- **Concurrency errors:** two workers contending over the same aggregate or resource → use locking/versioning, limit concurrency, and apply controlled retries.

Illustrative **Artemis `broker.xml`** configuration snippet for the demo queue:

```xml
<address-settings>
    <address-setting match="lab.worker.jobs">
        <dead-letter-address>DLQ</dead-letter-address>
        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>2000</redelivery-delay>
    </address-setting>
</address-settings>
```

This is only a **configuration snippet** to insert into the existing `address-settings` section; do not create duplicate elements with the same name if already present. For messages to be routed to the DLQ after exceeding the threshold, **the DLQ address/queue must exist or be configured for auto-creation appropriately**. An example declaration:

```xml
<addresses>
    <address name="DLQ">
        <anycast>
            <queue name="DLQ" durable="true"/>
        </anycast>
    </address>
</addresses>
```

In a real configuration, the `<addresses>` section also contains `lab.worker.jobs` and other addresses; the two snippets here are not two separate broker files. Check compatibility with your running Artemis version, restart/reload per broker documentation, and test only in a lab environment.

In **ActiveMQ Classic**, redelivery and DLQ policies use different mechanisms (e.g., client `RedeliveryPolicy`, broker `deadLetterStrategy`); do not copy Artemis XML directly into Classic's `activemq.xml`. Once a message enters the DLQ, operations procedures should record the cause, triage, fix data/code, and then replay **in bounded batches with deduplication**. Never replay the entire DLQ unconditionally.

## 10. Designing Workers for Production

### 10.1 Concurrency and Resources

A worker process can run multiple consumers in the same JVM, but each JMS session/context must follow JMS concurrency rules; the simplest approach to manage is **one dedicated session/context per worker thread**. Instead of increasing consumers until CPU saturates, measure database latency, connection counts, I/O, and end-to-end system throughput.

For example, running 8 consumers on one host where each opens up to 5 separate database connections can exhaust the pool faster than 4 consumers with proper backpressure. Do not size capacity solely by broker messages/sec; track **business task completion time**.

### 10.2 Graceful Worker Shutdown and Error Handling

A well-behaved worker should:

1. Stop accepting new messages upon receiving a shutdown signal, finish or roll back in-progress jobs, and only then close connections.
2. Classify errors to prevent infinite rollback loops; configure redelivery/DLQ and alerts.
3. Log `taskId`, worker ID, processing duration, correlation ID, and redelivery metadata; avoid logging sensitive data.
4. Enforce timeouts on dependencies and cap concurrent requests to keep workers from hanging indefinitely.
5. Be ready to reprocess the same `taskId` after failover, reconnect, and crashes.

The `while (true)` loop in the lab is only for observing competing dispatch and requires manual termination. In production, run workers under a service/container orchestrator with proper shutdown signals, health checks, and lifecycle management.

### 10.3 Metrics to Check Before Scaling

| Metric | When elevated or abnormal, consider |
|---|---|
| Ready messages / queue backlog | Arrival rate exceeds processing rate; too few consumers or a bottleneck. |
| In-flight / delivering messages | Many messages dispatched but not ACKed, possibly due to slow workers or high prefetch. |
| Consumer count / disconnect rate | Missing workers, crash loops, or unstable networking. |
| Enqueue and acknowledged/dequeue rate | Input/output imbalance; measure trends over time. |
| Processing latency and oldest message age | Users experience delay; a job may be stuck even when backlog is small. |
| Rollback/redelivery rate | Repeated errors, data contention, flaky downstream dependencies. |
| DLQ depth and DLQ growth rate | Poison messages, bad schemas, consumer bugs, or misconfigured retry policies. |
| DB connections, CPU, memory, I/O | Identify actual bottlenecks before adding more workers. |

With Artemis, inspect queues/addresses via the web console or management API; with Classic, use the console/JMX and appropriate metric exporters. Exact metric names depend on version and monitoring tools. Alert on **message age**, **error rates**, and **completion latency**, not just queue depth.

## 11. Common Misconceptions That Cause Bugs

| Misconception | What to remember instead |
|---|---|
| “With two consumers, every message goes to both.” | On **one queue**, consumers compete to receive; a message is not broadcast like a topic with multiple subscriptions. |
| “Two workers split load strictly 50–50.” | Distribution is affected by processing speed, prefetch/consumer credit, connection timing, and dispatch scheduling; even split is not guaranteed. |
| “Queues guarantee exactly-once.” | Redelivery can cause re-execution; business-layer idempotency is mandatory whenever side effects must not repeat. |
| “ACK means the database definitely committed.” | JMS ACK/commit applies only to messaging semantics unless distributed transactions are explicitly configured. |
| “A FIFO queue means completion is always FIFO.” | Multiple workers can finish out of order; redelivery and priority complicate ordering further. |
| “Adding consumers is always faster.” | CPU/IO/DB limits exist; too many consumers increase contention and latency. |
| “Higher prefetch is always better.” | Large prefetch/window can cause uneven load sharing or leave more in-flight messages stranded on slow workers. |
| “Retrying errors forever will eventually succeed.” | Poison messages must be detected and routed to a DLQ with a separate handling workflow. |

## 12. Verification Exercises and Self-Assessment Questions

### Hands-On Observation

1. Start **two independent workers** with `LAB_WORK_MS=500`, send 12 messages, record the per-worker distribution, and verify the committed `taskId` values.
2. Change worker A to `LAB_WORK_MS=3000`; repeat on an empty queue and compare completed job counts per worker. Explain why results cannot be inferred from worker count alone.
3. Start **three workers**, send 30 messages; compare throughput/latency against two workers. Observe backlog and in-flight counts in the broker console.
4. On a lab queue with non-critical data, intentionally kill one worker before `COMMITTED`. Observe redelivery and explain why the same `taskId` can appear multiple times in processing logs.
5. Modify the producer to send two messages with `JMSXGroupID="ORD-101"` and two with `JMSXGroupID="ORD-102"`; check which worker receives messages in each group and explain the limits on completion ordering.

### Analysis Questions

1. If the broker reports **100 ready** and **20 delivering**, can you conclude that 20 messages have been successfully processed? Why or why not?
2. A job wrote to the database, then the worker crashed before JMS commit. Why can the broker redeliver it? How does the `processed_jobs` design handle this?
3. When worker A is slow while B is idle, what factors besides CPU could keep A holding many messages?
4. When business rules require updates to the same order to execute in order, why doesn't simply adding consumers solve it? Under what conditions would you pick grouping vs. version checks?
5. When a backlog grows by 60 messages/minute, why might adding another worker do nothing if the database is already saturated?

### Pre-Production Checklist

- [ ] Producers send to the right **queue** for load sharing, not confused with a topic/subscription.
- [ ] Each worker has an independent JMS connection/session and an identifier for tracing.
- [ ] Consumers ACK/commit only after business state reaches a safe point.
- [ ] A stable idempotency key across retries and a data-layer deduplication constraint are in place.
- [ ] Redelivery/backoff/DLQ policies are tested for both transient and permanent errors.
- [ ] Backlog, in-flight count, processing latency, and resource limits are measured before scaling.
- [ ] If per-key ordering is required, grouping/versioning is implemented instead of relying on FIFO completion.
- [ ] Configuration differences between Classic and Artemis are verified if both must be supported.

**Conclusion:** The **competing consumers** pattern enables multiple workers to share work from **one queue** and scale processing by adding consumer capacity. Its reliability comes from properly combining dispatch, ACK/commit, redelivery, idempotency, ordering control, and load throttling. **Delivering a message to one consumer in a single delivery attempt does not mean a business operation runs only once**; that is the most important boundary when integrating ActiveMQ into stateful workflows with real data.
