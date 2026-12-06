# Building a Worker Group with Prefetch and Manual Acknowledgement in RabbitMQ

## Objectives and Practice Deliverables

In an asynchronous messaging system, a Java/Spring AMQP publisher sends jobs to an exchange, the exchange routes them via bindings and routing keys into a queue, multiple workers compete for messages, and each sends a **consumer acknowledgement** upon successful processing. Misconfiguring a single option such as `autoAck=true` or `prefetch=0` can cause a worker to pull too many messages, build up an `unacknowledged` backlog, lose work when a worker dies, or trigger uncontrolled processing loops.

This lesson belongs to the **Comprehensive Hands-On Practice** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. You will build a real **worker group** using the RabbitMQ Java Client: workers consume from **one queue**, each worker maintains its own channel and prefetch limit, manually ACKs after processing, performs a bounded requeue for transient failures, and routes unrecoverable failures to a **dead-letter queue (DLQ)**.

**After completing this lesson, you will be able to:**

1. Stand up a lab RabbitMQ broker on Docker and declare a durable direct exchange, quorum work queue, DLX/DLQ, and bindings.
2. Write a Java publisher with **persistent messages** and **publisher confirms**, generating jobs with distinct IDs and processing durations.
3. Run **2–3 consumer workers on the same queue**, each using `basicQos(n, false)` and `basicConsume(queue, false, callback)`.
4. Demonstrate that in-flight messages are bounded by prefetch and consumer count, and distinguish `messages_ready` from `messages_unacknowledged`.
5. Practice `basicAck` upon completion, `basicNack` for controlled requeues, and `basicReject(requeue=false)` for poison messages.
6. Simulate a worker crash between processing and ACK, observe redelivery, and explain the need for **idempotency**.
7. Measure throughput, fairness, retry/DLQ, and timeouts, and extend the model to **Spring AMQP `@RabbitListener`**.
8. Distinguish availability and reliability guarantees of quorum queues from the limits of a single-node lab.

> **Safety:** Run examples strictly on a **lab container/vhost**. Commands create or publish messages; the `crash` scenario only terminates the **lab Java worker process**, not RabbitMQ itself. Never use production users, passwords, or queues. The Java code is provided for learners to create their own project; the documentation authoring process does not run Java/Maven or modify files outside the assigned lesson.

## 1. Understanding the Architecture: One Queue, Multiple Workers

```mermaid
flowchart LR
    P["Java Publisher"] -->|"jobs.created"| X["hp003.jobs.x<br/>direct exchange"]
    X -->|"binding: jobs.created"| Q["hp003.jobs.q<br/>quorum queue"]
    Q --> W1["Worker-1<br/>channel 1<br/>prefetch n"]
    Q --> W2["Worker-2<br/>channel 2<br/>prefetch n"]
    Q --> W3["Worker-3<br/>channel 3<br/>prefetch n"]
    W1 -.->|"ACK / NACK"| Q
    W2 -.->|"ACK / NACK"| Q
    W3 -.->|"ACK / NACK"| Q
    Q -.->|"reject requeue=false"| DX["hp003.jobs.dlx"]
    DX --> DLQ["hp003.jobs.dlq"]
```

**Core point:** **Three workers on one queue** implements the *competing consumers* pattern. When the queue delivers a message to worker A, it **does not simultaneously deliver that same message to B and C**. If A loses its connection before ACKing, the unacknowledged message can be redelivered to another worker.

Contrast this with **fanout to three queues**: fanout produces one copy **in each queue**, suited for pub/sub; here, a single job normally needs **only one worker to complete it**.

| Component | Responsibility | What NOT to do |
| --- | --- | --- |
| Publisher | Sends jobs with stable IDs, enables confirms | Treat `basicPublish` returning as proof the job was processed |
| Direct exchange | Routes routing key `jobs.created` | Hold backlog like a queue |
| Quorum work queue | Stores jobs, tracks ready/unacked, distributes deliveries | Assume DB transaction succeeded on its own |
| Worker group | Executes tasks, ACKs exact delivery tag after processing | Share a single Java `Channel` across multiple worker threads |
| Prefetch | Caps unACKed deliveries **per consumer** | Limit total jobs in the queue |
| DLX/DLQ | Holds failed or rejected messages | Automatically fix poison-message logic |

### 1.1. Two Types of ACK, Two Responsibilities

```text
Publisher                      RabbitMQ                      Worker
    | basic.publish              |                             |
    |--------------------------->|                             |
    |<-- publisher confirm ACK --|                             |
    |                            |-------- basic.deliver ------>|
    |                            |                         process DB
    |                            |                         COMMIT DB
    |                            |<------- basic.ack -----------|
    |                            |                             |
```

**Publisher confirm ACK** confirms RabbitMQ accepted responsibility for the publication per broker/queue semantics; **consumer `basicAck`** confirms a delivery was processed at the consumer side. They **do not substitute for each other**. When business guarantees matter, DB commit/idempotency must occur **before the consumer ACK**.

## 2. What Is Prefetch, and Where Does It Apply?

A slow consumer can receive additional deliveries before earlier ones are ACKed. `basic.qos` with `prefetch_count` controls how many **unacknowledged** messages the broker may dispatch to a consumer.

RabbitMQ extends AMQP 0-9-1 with **per-consumer prefetch**:

```java
// Call before basicConsume:
channel.basicQos(5, false); // up to ~5 in-flight per consumer
channel.basicConsume("hp003.jobs.q", false, deliverCallback, cancelCallback);
```

- `prefetch=1`: a consumer typically holds at most one unACKed delivery at a time; a busy worker receives no more until it ACKs/NACKs.
- `prefetch=5`: the broker can send up to five unACKed deliveries to **each consumer**; I/O-bound work may benefit, at the cost of extra buffering and uneven distribution.
- `prefetch=0`: **unlimited via basic.qos** in AMQP terms; **avoid as a default** for long-running workers.
- `basicQos(n, false)`: `global=false`, meaning per-consumer in RabbitMQ.
- **Do not use `global=true`** in this exercise. Global/channel-level prefetch has been **deprecated and disabled by default since RabbitMQ 4.3**.

For quorum queues, RabbitMQ also enforces broker-side protective bounds (such as capping very large prefetch values), so `prefetch=0` should not be assumed truly infinite across all queue types. Choose an intentional positive value and measure it.

### 2.1. In-Flight Limit and Concurrency Are Not the Same Thing

With **W consumers** and prefetch **P**, when each consumer uses its own channel, the estimated maximum number of deliveries awaiting ACK is:

\[
U_{\max} \approx W \times P
\]

For instance, `3 workers × prefetch 4 ≈ 12 unacked` is a **theoretical broker delivery ceiling** in steady state, not a guarantee that 12 messages are always in-flight. If the queue is empty or workers are fast, unacked will be lower.

| Workers (W) | Prefetch (P) | Expected max unacked | Actually executing work |
| ---: | ---: | ---: | --- |
| 1 | 1 | 1 | One job at a time |
| 2 | 1 | 2 | Two jobs concurrently |
| 3 | 5 | 15 | If each worker callback runs sequentially: at most **3 jobs executing**, the rest waiting |
| 8 | 20 | 160 | Potentially only 8 executing if one callback per worker |

**Prefetch does not automatically make one worker execute 20 jobs in parallel.** It only allows the broker to send messages ahead and keep them in unacked state. With synchronous worker callbacks, concurrency is governed primarily by the **number of workers**.

### 2.2. Why Not Set an Extremely Large Prefetch?

- A slow worker can **hoard many deliveries** that fast workers cannot pick up, causing uneven load distribution.
- Unacked messages do not count toward `ready`; seeing low ready counts can mislead you into thinking the queue is drained.
- When a connection drops, many unacked deliveries must be requeued, triggering a **redelivery burst**.
- Large unacked payloads increase memory usage on clients and brokers and prolong recovery time.
- With flawed retry logic, high prefetch can cause an entire batch to requeue or hit delivery-limit together when workers crash repeatedly.
- Raising P excessively rarely helps if the bottleneck is DB/API throughput.

### 2.3. When Should You Try Raising Prefetch?

If network latency is high, callbacks are async/non-blocking, or processing is very short, `prefetch=1` can throttle throughput. Measure:

- Successful consumer ACK/s and job processing p50/p95/p99.
- Whether `messages_ready` grows or shrinks over time.
- `messages_unacknowledged` and consumer heap/memory.
- DB connections, latency, and downstream rate limits.
- Redeliveries, duplicates, retries, and DLQ counts when workers disconnect.

**Start with P=1 to observe fairness**, then test P=5 and 20 under the same workload. Do not change P and worker count simultaneously if your goal is to isolate which variable made the difference.

## 3. Manual Acknowledgement: ACK, NACK, Reject

| Way to settle a delivery | Java Client call | What RabbitMQ understands | When to use |
| --- | --- | --- | --- |
| **ACK** | `basicAck(tag, false)` | Consumer processed delivery; clear unacked state | Business transaction committed successfully |
| **NACK + requeue** | `basicNack(tag, false, true)` | Not processed yet; return to queue per requeue semantics | **Bounded** transient error |
| **NACK without requeue** | `basicNack(tag, false, false)` | Do not reprocess at source; dead-letter or discard | Errors routed to DLQ per policy |
| **Reject without requeue** | `basicReject(tag, false)` | Reject delivery; dead-letter or discard | Invalid/poison message |
| **No ACK due to crash** | Connection/channel closes with unacked | Broker may automatically requeue and redeliver | Worker crashes, timeout/connection loss |
| **Auto ACK** | `basicConsume(queue, true, callback)` | Broker treats delivery as settled immediately upon dispatch | Only workloads tolerating message loss; **do not use in this lab** |

In both `basicAck` and `basicNack`, the second argument `multiple=false` means settle **only this delivery tag**. Using `multiple=true` carelessly can ACK/NACK an entire range of in-flight deliveries, including uncommitted ones.

### 3.1. Delivery Tags Are Scoped to a Channel

A `deliveryTag` is a number meaningful **only on the channel that delivered the message**. Never ACK a delivery from channel A on channel B. Reusing a tag twice, passing an invalid tag, or ACKing on a different channel can cause the broker to close the channel with `PRECONDITION_FAILED`.

Workers in the example below each have **their own channel**; callbacks only ACK/NACK on their own channel. In Spring AMQP, the listener container manages channels, yet the underlying rule remains identical.

### 3.2. Requeue Does Not Mean Backoff Retry

`basicNack(tag, false, true)` can cause a message to be **redelivered immediately**, creating a rapid `NACK → deliver → NACK` spin while the failure persists. In production:

1. Distinguish **transient** errors (DB/network timeouts) from **non-retryable** errors (invalid schema).
2. Enforce **max attempts** durably per business ID, or route messages through retry queues/delayed mechanisms.
3. Apply bounded backoff and monitor poison-message counts.
4. Use DLX/DLQ for investigation rather than silent dropping.
5. In RabbitMQ **4.3+** quorum queues, `basic.nack(requeue=true)` **no longer increments the delivery-count** used for delivery-limit; do not rely on delivery-limit to break a NACK-requeue loop.
6. `basic.reject`, consumer crashes, and other delivery failures have distinct delivery-count semantics; consult the documentation for your exact broker version before designing retry policies.

This demo only **requeues once within the same Java process** using an in-memory ID set. That is solely for experimentation, **not durable retry tracking** for production: restarting the process wipes the counter.

## 4. Setting Up an Isolated RabbitMQ Lab

### 4.1. Requirements

- Docker Desktop or Docker Engine.
- JDK 17+ and Maven 3.9+.
- Bash, PowerShell, or an IDE terminal; Management UI in a browser.
- Free host ports `5672` (AMQP) and `15672` (Management).
- Enough RAM/disk for a RabbitMQ 4.x container; this single-node setup is for learning only and **does not simulate an HA cluster**.

### 4.2. Starting the Broker

```bash
docker run --rm -d --name rmq-worker-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=worker_lab rabbitmq:4-management
```

The container uses no volume mount, binds ports to loopback, and uses credentials strictly for the local lab. **Never carry `lab_only_123`, plaintext Management HTTP, or this Docker configuration into production.**

Verify readiness:

```bash
docker ps --filter name=rmq-worker-lab

docker exec rmq-worker-lab rabbitmq-diagnostics -q ping
docker exec rmq-worker-lab rabbitmqctl list_vhosts

# If the broker is not ready yet, check logs and ping again later.
docker logs rmq-worker-lab
```

Open UI `http://localhost:15672`, log in with `lab_user / lab_only_123`, and switch to vhost `worker_lab`.

**Quorum queue note:** the container runs **one RabbitMQ node**. A quorum queue can be declared to study ACKs and quorum queue semantics, yet it lacks **an independent majority across three nodes**; losing the single node makes the entire lab unavailable. Proving single-node fault tolerance requires a three-node RabbitMQ cluster, which is outside this lesson's scope.

### 4.3. If Host Ports Are Occupied

Use `-p 127.0.0.1:5673:5672` and `-p 127.0.0.1:15673:15672`, then set `RABBITMQ_PORT=5673` and open UI `http://localhost:15673`. Do not run two `docker run` commands with the same `--name`; if a lab container already exists, inspect it instead of unexpectedly recreating it.

## 5. Practice Topology: Work Queue, Dead-Letter Exchange, and DLQ

```mermaid
flowchart LR
    P["Publisher"] -->|"jobs.created"| X["hp003.jobs.x<br/>direct durable"]
    X -->|"binding jobs.created"| Q["hp003.jobs.q<br/>quorum durable"]
    Q -->|"competing deliveries"| W["Worker group"]
    W -->|"basicAck"| OK["Processed"]
    W -->|"basicReject false"| Q
    Q -->|"DLX: jobs.dead"| D["hp003.jobs.dlx<br/>direct durable"]
    D --> DLQ["hp003.jobs.dlq<br/>classic durable"]
```

To avoid attribute conflicts across queue types with colliding names, this lab uses **dedicated names prefixed with `hp003`**:

| Resource | Type | Function |
| --- | --- | --- |
| `hp003.jobs.x` | Durable direct exchange | Receives jobs from publisher |
| `hp003.jobs.q` | Durable quorum queue | Holds jobs for **multiple competing workers** |
| `hp003.jobs.dlx` | Durable direct exchange | Receives rejected / exhausted-attempt messages |
| `hp003.jobs.dlq` | Durable classic queue | Stores poison jobs for lab investigation |
| Binding `jobs.created` | `jobs.x → jobs.q` | Routes jobs to the work queue |
| Binding `jobs.dead` | `jobs.dlx → jobs.dlq` | Routes dead-lettered jobs into the DLQ |

**Why does the DLQ use classic?** To illustrate that a source work queue and its DLQ can use different queue types. This is not a default production choice; DLQ durability/replication requirements must be designed explicitly. With a quorum source queue, the default dead-letter strategy can be **at-most-once transfer**; when guaranteed safety on DLQ transfer is mandatory, study `dead-letter-strategy=at-least-once` and its configuration prerequisites.

### 5.1. Intentional Message Format

Each job carries a body formatted as:

```text
job-<runId>-<i>|<workMs>|<mode>
```

Examples:

```text
job-a8f1-001|250|OK
job-a8f1-003|850|CRASH
job-a8f1-007|250|RETRY
job-a8f1-011|250|FAIL
```

- `OK`: simulates work via `Thread.sleep(workMs)` then ACKs.
- `CRASH`: behaves like `OK` by default. When running the worker in `crash` mode, the worker halts the JVM **immediately after simulated processing and before ACK**.
- `RETRY`: NACK-requeues **once** per ID in process memory, then ACKs on the next attempt.
- `FAIL`: rejects with `basicReject(requeue=false)`, sending the message to the DLQ if topology is intact.

Job IDs remain unchanged when the broker redelivers. Never use `deliveryTag` as a business ID because tags are per-channel and can change across redeliveries.

## 6. Creating the Maven Project and Running Modes

File structure learners create in **a dedicated lab project**:

```text
rabbitmq-worker-lab/
├── pom.xml
└── src/main/java/vn/example/WorkerGroupLab.java
```

### 6.1. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>rabbitmq-worker-lab</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.37.0</version>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-simple</artifactId>
            <version>2.0.17</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

RabbitMQ Java Client `5.37.0` is a published Maven Central release used for this lab; for production, select a version approved by your project's BOM and security review. Spring Boot is not needed to run this Java Client program.

### 6.2. Lab Environment Variables

Bash:

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_PASSWORD=lab_only_123
```

Windows PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_PASSWORD = "lab_only_123"
```

When using multiple terminals to run the publisher and workers concurrently, **each terminal needs these environment variables**. Never put production passwords in project files or version control.

### 6.3. Program Modes

| Command | Behavior |
| --- | --- |
| `setup` | Declares exchange, work queue, DLX/DLQ, and bindings |
| `publish 16` | Sends 16 jobs to the work queue, including CRASH/RETRY/FAIL test jobs |
| `work 2 1 normal` | Starts 2 workers, prefetch 1 each, running until the process stops |
| `work 2 5 normal` | Starts 2 workers, prefetch 5 each |
| `work 1 1 crash` | Single worker halts its JVM upon receiving a `CRASH` job, before consumer ACK |

**Ordering:** run `setup`, start workers or publish per the experiment plan, then cross-check queue metrics. The code does not purge queues, so repeated runs may retain earlier unprocessed/dead-lettered messages.

## 7. Complete Java Code: Publisher and Worker Group

Create `src/main/java/vn/example/WorkerGroupLab.java`:

```java
package vn.example;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;

public final class WorkerGroupLab {
    private static final String EXCHANGE = "hp003.jobs.x";
    private static final String QUEUE = "hp003.jobs.q";
    private static final String ROUTING_KEY = "jobs.created";
    private static final String DLX = "hp003.jobs.dlx";
    private static final String DLQ = "hp003.jobs.dlq";
    private static final String DEAD_KEY = "jobs.dead";

    // LAB ONLY: tracks retries in memory of a single process.
    // Restarting the worker loses this set; NOT a durable retry policy.
    private static final Set<String> retriedOnce =
        ConcurrentHashMap.newKeySet();

    private WorkerGroupLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            printUsage();
            return;
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setUsername("lab_user");
        factory.setVirtualHost("worker_lab");

        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("hp003-" + args[0])) {
            provision(connection);

            switch (args[0]) {
                case "setup" ->
                    System.out.println("Topology provisioned.");
                case "publish" -> {
                    int count = args.length > 1
                        ? Integer.parseInt(args[1]) : 16;
                    if (count < 1 || count > 1000) {
                        throw new IllegalArgumentException(
                            "Lab publish count must be in [1, 1000]");
                    }
                    publishJobs(connection, count);
                }
                case "work" -> {
                    int workers = args.length > 1
                        ? Integer.parseInt(args[1]) : 2;
                    int prefetch = args.length > 2
                        ? Integer.parseInt(args[2]) : 1;
                    boolean crash = args.length > 3
                        && "crash".equals(args[3]);

                    if (workers < 1 || workers > 16
                            || prefetch < 1 || prefetch > 100) {
                        throw new IllegalArgumentException(
                            "Lab workers in [1,16], prefetch in [1,100]");
                    }
                    startWorkers(connection, workers, prefetch, crash);
                }
                default -> printUsage();
            }
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void printUsage() {
        System.out.println(
            "Usage: setup | publish [count] | work [workers] [prefetch] [normal|crash]");
    }

    private static void provision(Connection connection)
            throws Exception {
        // Use a separate admin channel; never declare on the per-job hot path.
        try (Channel admin = connection.createChannel()) {
            admin.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            admin.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);

            // Declare DLQ before the work queue.
            admin.queueDeclare(
                DLQ, true, false, false,
                Map.of("x-queue-type", "classic"));
            admin.queueBind(DLQ, DLX, DEAD_KEY);

            // Lab uses fixed x-arguments so it is self-contained;
            // production should use policies for DLX to avoid config drift.
            admin.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", DEAD_KEY
                ));
            admin.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
        }
    }

    private static void publishJobs(
            Connection connection, int count) throws Exception {
        try (Channel publisher = connection.createChannel()) {
            // Publisher confirm is DISTINCT from consumer basicAck.
            publisher.confirmSelect();

            publisher.addReturnListener(
                (replyCode, replyText, exchange,
                 routingKey, props, body) ->
                    System.err.printf(
                        "UNROUTABLE code=%d exchange=%s key=%s%n",
                        replyCode, exchange, routingKey));

            String runId = UUID.randomUUID()
                .toString().substring(0, 8);

            for (int i = 1; i <= count; i++) {
                String mode = i == 3 ? "CRASH"
                    : i == 7 ? "RETRY"
                    : i == 11 ? "FAIL" : "OK";
                int workMs = i % 4 == 0 ? 900 : 250;

                String id = String.format(
                    "job-%s-%03d", runId, i);
                String body = id + "|" + workMs + "|" + mode;

                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .deliveryMode(2) // persistent
                        .contentType("text/plain")
                        .messageId(id)
                        .build();

                publisher.basicPublish(
                    EXCHANGE, ROUTING_KEY, true,
                    props, body.getBytes(StandardCharsets.UTF_8));

                System.out.printf(
                    "PUBLISH id=%s mode=%s workMs=%d%n",
                    id, mode, workMs);
            }

            // Wait for broker confirms for the published batch.
            // On timeout/nack: outcome may be UNKNOWN, requiring an outbox.
            publisher.waitForConfirmsOrDie(10_000);
            System.out.println("Batch publisher confirms received.");
            System.out.println(
                "Check returns, queue ready, and DLQ in UI/CLI.");
        }
    }

    private static void startWorkers(
            Connection connection, int workerCount,
            int prefetch, boolean crashMode) throws Exception {

        for (int i = 1; i <= workerCount; i++) {
            final int workerId = i;
            final int speedFactor = i == 1 ? 3 : 1;

            // One channel per worker/consumer.
            // Workers do not publish/ACK concurrently on a shared Channel.
            final Channel channel = connection.createChannel();
            channel.basicQos(prefetch, false); // per-consumer QoS

            channel.basicConsume(
                QUEUE, false, // autoAck=false => MANUAL ACK
                (consumerTag, delivery) -> {
                    // Java Client serializes callbacks on a single channel.
                    onDelivery(
                        workerId, speedFactor, channel,
                        delivery, crashMode);
                },
                consumerTag -> System.out.println(
                    "CANCEL worker-" + workerId
                    + " tag=" + consumerTag));

            System.out.printf(
                "START worker-%d prefetch=%d speedFactor=%d%n",
                workerId, prefetch, speedFactor);
        }

        System.out.println(
            "WORKERS RUNNING. Monitor UI; Ctrl+C to stop process.");
        // Keep process alive for lab only. In real services, use
        // framework lifecycle/health checks and shutdown control.
        new CountDownLatch(1).await();
    }

    private static void onDelivery(
            int workerId, int speedFactor,
            Channel channel, Delivery delivery, boolean crashMode)
            throws java.io.IOException {

        long tag = delivery.getEnvelope().getDeliveryTag();
        boolean redelivered =
            delivery.getEnvelope().isRedeliver();

        String body = new String(
            delivery.getBody(), StandardCharsets.UTF_8);

        // Experiment uses a simple ID|duration|mode payload format only.
        // Production must validate schema, content-type, tenant, and auth.
        try {
            String[] parts = body.split("\\|", 3);
            if (parts.length != 3) {
                throw new IllegalArgumentException("Malformed job");
            }

            String id = parts[0];
            int durationMs = Integer.parseInt(parts[1]);
            String mode = parts[2];

            if (durationMs < 0 || durationMs > 10000) {
                throw new IllegalArgumentException(
                    "Job duration out of lab range");
            }

            System.out.printf(
                "RECEIVE worker-%d id=%s tag=%d redelivered=%s mode=%s%n",
                workerId, id, tag, redelivered, mode);

            if ("FAIL".equals(mode)) {
                // Poison message: route to DLX/DLQ, DO NOT requeue loop.
                System.err.println("REJECT poison id=" + id);
                channel.basicReject(tag, false);
                return;
            }

            if ("RETRY".equals(mode) && retriedOnce.add(id)) {
                // NACK-requeue only once in the lab process.
                // Do not treat this as a durable retry strategy.
                System.out.println("REQUEUE_ONCE id=" + id);
                channel.basicNack(tag, false, true);
                return;
            }

            // Simulate business work; worker-1 is intentionally 3x slower.
            Thread.sleep((long) durationMs * speedFactor);

            System.out.printf(
                "PROCESS_COMMIT worker-%d id=%s%n",
                workerId, id);

            if ("CRASH".equals(mode) && crashMode) {
                System.err.println(
                    "LAB CRASH before ACK, id=" + id);
                System.err.flush();
                // LAB ONLY: immediately terminate worker JVM.
                // Never use in production applications.
                Runtime.getRuntime().halt(33);
            }

            // ACK ONLY AFTER successful processing/commit.
            channel.basicAck(tag, false);
            System.out.printf(
                "ACK worker-%d id=%s tag=%d%n",
                workerId, id, tag);

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            // Incomplete processing: return to queue for another worker.
            channel.basicNack(tag, false, true);

        } catch (RuntimeException invalid) {
            // In the lab, all payload errors are treated as poison.
            // Production needs transient/invalid classification and retry policy.
            System.err.println(
                "REJECT invalid job: " + invalid.getMessage());
            channel.basicReject(tag, false);
        }
    }
}
```

### 7.1. Reading the Code by Lifecycle

**Provisioning:** `provision(connection)` opens an admin channel at startup in each process and closes it; equivalent declarations are idempotent. Never declare exchanges/queues/bindings **per job**.

**Publisher:** creates one channel, enables `confirmSelect()`, publishes a batch with persistent messages and IDs, and awaits confirms. `mandatory=true` detects unroutable messages via `basic.return`; production also needs per-publish correlation, an outbox, and reliable return tracking.

**Workers:** creates `workerCount` separate channels, registering **one consumer** per channel with `basicQos(prefetch,false)` before `basicConsume`. The Java Client dispatches callbacks per channel; each callback ACKs/NACKs on its matching channel and delivery tag.

**Processing:** the `PROCESS_COMMIT` log is a **simulated commit**. Real systems require a DB transaction and a persisted `processed_event_id`. Never treat a log line as durable state or exactly-once execution.

**RETRY:** uses `ConcurrentHashMap.newKeySet()` because callbacks across **multiple channels** can run concurrently. In-memory retry state is lost on process restart, so this exercise does not provide a production retry strategy.

**CRASH:** `halt(33)` triggers only under `work ... crash` and job mode `CRASH`, creating the "processed but not yet ACKed" scenario. This is an intentional fault injection to verify redelivery.

### 7.2. Limitations of the Demo Code

- The worker process runs until stopped; it does not implement graceful shutdown, liveness/readiness probes, TLS, or full multi-broker failover.
- No distributed retry state, no DB, and no transactional outbox.
- Batch publisher confirm does not tie individual message outcomes to a DB outbox; do not use it as a production publisher template.
- A single-node quorum queue does not simulate Raft majority/replica failover.
- DLX arguments are set in the queue declaration so the lab is self-contained. **In production**, RabbitMQ recommends using **policies** for keys like DLX so they can be updated without redeclaring queues.
- The lab's single `NACK-requeue` retry is for demonstration only; production needs backoff, maximum attempts, and circuit breakers to prevent hot requeues.

## 8. Experiment A — Two Workers, Prefetch = 1

Open **Terminal A** with the declared environment variables:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="setup"
```

Open **Terminal B** to start two workers:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="work 2 1 normal"
```

Open **Terminal C** to publish 16 jobs:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="publish 16"
```

With `prefetch=1` and **one consumer per channel**:

- Worker-1 is slower (factor 3), Worker-2 is faster (factor 1).
- The broker does not send another job to a worker already holding an unACKed delivery.
- Worker-2 can process **more jobs than** Worker-1 because it ACKs faster and receives new work sooner.
- When both are busy, `messages_unacknowledged` is typically around **2**; the exact figure varies with snapshot timing.
- When the `RETRY` job is NACK-requeued once, logs show `REQUEUE_ONCE` followed by another delivery with `redelivered=true` (when marked by the broker).
- The `FAIL` job is rejected without requeue and routed to `hp003.jobs.dlq`.
- The `CRASH` job is processed normally under `normal` mode.

**Illustrative** log example; exact ordering is non-deterministic:

```text
START worker-1 prefetch=1 speedFactor=3
START worker-2 prefetch=1 speedFactor=1
RECEIVE worker-1 id=job-abc123-001 tag=1 redelivered=false mode=OK
RECEIVE worker-2 id=job-abc123-002 tag=1 redelivered=false mode=OK
PROCESS_COMMIT worker-2 id=job-abc123-002
ACK worker-2 id=job-abc123-002 tag=1
RECEIVE worker-2 id=job-abc123-003 tag=2 redelivered=false mode=CRASH
...
REQUEUE_ONCE id=job-abc123-007
RECEIVE worker-2 id=job-abc123-007 tag=8 redelivered=true mode=RETRY
...
REJECT poison id=job-abc123-011
```

**Do not predict which specific worker gets which job.** RabbitMQ dispatch depends on subscription timing, ACK speed, queue state, and network behavior. The exercise validates the **overall pattern**, not a fixed log sequence.

### 8.1. Observing Ready / Unacked / Consumers

While workers are running:

```bash
docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_queues \
  name type messages_ready messages_unacknowledged consumers

docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_consumers

docker exec rmq-worker-lab rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged prefetch_count

docker exec rmq-worker-lab rabbitmq-diagnostics alarms
```

CLI output changes over time; a 16-job run may finish too fast to capture mid-flight. To observe more easily, try `publish 100` (within the code limit), or reduce workers and increase work duration in code.

### 8.2. Do Not Confuse READY with UNACKED

```text
total jobs in queue = ready + unacknowledged
                 (in a consistent queue snapshot)

READY:
  Held by the broker, not yet delivered to a consumer.

UNACKED:
  Delivered to a consumer under manual ACK,
  awaiting ACK/NACK or channel/connection recovery.
```

When a queue shows `ready=0`, `unacked=2`, **two jobs are still unconfirmed as processed by the broker**. Never declare "backlog finished" based solely on ready count. If a worker crashes, unacked messages on its connection/channel can return to ready and be redelivered.

## 9. Experiment B — Increasing Prefetch to 5

Stop **only the lab Java worker process** in Terminal B, keeping the broker and queues running. Start new workers:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="work 2 5 normal"
```

In Terminal C, publish a **fresh** batch:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="publish 100"
```

Observe while the backlog is large:

| Metric | Prefetch 1 | Prefetch 5 |
| --- | --- | --- |
| Active consumers | 2 | 2 |
| Expected max unacked | Around **2** | Around **10** |
| Actually executing jobs | Typically at most 2 | Still typically at most 2 with synchronous callbacks |
| Deliveries buffered at client | Minimal | Potentially more |
| Slow worker hoarding jobs? | Limited | Possible, causing uneven distribution |
| Throughput | Measure empirically | Could be higher, similar, or lower |
| On worker crash | Fewer messages requeued | Potentially more unacked redeliveries |

**Question:** If you see `messages_unacknowledged = 10`, does that mean 10 jobs are executing in parallel?

> **No.** With 2 sequential consumer callbacks, only around 2 jobs are actively executing; the other 8 deliveries may have been pre-dispatched by the broker and are sitting in the client's dispatch/buffer.

### 9.1. Why Measure with the Same Workload?

Never compare a 16-job run directly against a 100-job run. For a meaningful benchmark:

1. Use the **same batch size** and an **empty lab queue** before each run.
2. Keep the worker count fixed and vary only prefetch.
3. Measure total elapsed time from publish start until work queue `ready=0` and `unacked=0` with DLQ settled.
4. Run multiple iterations and compare median/p95; record CPU/heap and DB latency if present.
5. Compare successful ACK/s, throughput, and tail latency, not merely publisher messages/s.

In the lab, Worker-1 is slower than Worker-2, so higher prefetch can let the slow worker **hold more jobs**. This is a common observation, not a guarantee that every run yields the exact same distribution.

## 10. Experiment C — Crash After Processing but Before ACK

This is the most critical experiment for understanding **at-least-once delivery** and why code must be idempotent.

### 10.1. Prepare a Clean State

Run this experiment on a **fresh lab container/vhost or a verified empty queue**, not a queue holding pending jobs. Use separate terminals for worker and publisher.

Start one worker with prefetch 1 in crash mode:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="work 1 1 crash"
```

Then publish exactly three jobs:

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="publish 3"
```

In this batch, the third job has mode `CRASH`. The worker will:

1. Receive `job-...-003` on its channel with a delivery tag.
2. Run the simulated `Thread.sleep(...)`.
3. Print `PROCESS_COMMIT`.
4. Call `Runtime.getRuntime().halt(33)` **before `basicAck`**.

Result: the worker JVM terminates abruptly, RabbitMQ detects the closed connection, and the unACKed delivery is returned to the queue per broker semantics. In this single-node lab, **no** other worker exists until you start a worker again.

### 10.2. Start a New Worker

```bash
mvn -q compile exec:java -Dexec.mainClass=vn.example.WorkerGroupLab -Dexec.args="work 1 1 normal"
```

Expect `...-003` to reappear, typically with `redelivered=true`, and get ACKed on the new attempt. The **event ID stays the same**, though the delivery tag may differ because it belongs to a new channel.

```text
Worker A:
  RECEIVE job-...-003, redelivered=false
  PROCESS_COMMIT job-...-003
  CRASH before ACK

RabbitMQ:
  Connection A down
  Requeue unacked job-...-003

Worker B:
  RECEIVE job-...-003, redelivered=true
  PROCESS_COMMIT job-...-003
  ACK job-...-003

=> business processing can repeat even though the broker preserved delivery.
```

Because the demo only logs, two `PROCESS_COMMIT` lines cause no real side effect. In an ordering system, this could deduct inventory or issue an invoice twice without **idempotency**.

### 10.3. Designing Idempotency Properly

In your database, store `eventId` or `jobId` as a unique key in a processed-events table and commit business changes **in the same transaction**:

```sql
-- Illustrative schema, syntax depends on RDBMS
CREATE TABLE processed_jobs (
    job_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Pseudocode:

```text
BEGIN DATABASE TRANSACTION

    INSERT processed_jobs(jobId)
    if unique conflict:
        ROLLBACK or no-op per contract
        ACK duplicate (because business already completed earlier)
        RETURN

    APPLY business change

COMMIT

basicAck(deliveryTag, multiple=false)
```

If the DB commit succeeds but ACK is lost, redelivery hits the duplicate ID, **skips repeating the business change**, and ACKs the message. Conversely, if the DB transaction fails, **do not ACK**; let the broker redeliver/retry per policy.

**Note:** checking the `redelivered` flag is not a durable deduplication mechanism. That flag only hints that the broker delivered the message previously; it does not reflect whether the DB committed.

## 11. Experiment D — Single NACK and Dead-Lettering Failed Jobs

The lab encodes two failure types:

### 11.1. Job `RETRY`

```text
RECEIVE job-...-007, mode=RETRY
   |
   +--> retriedOnce.add(id) returns true the first time
         basicNack(tag, multiple=false, requeue=true)
           |
           v
     RabbitMQ returns job to queue
           |
           v
RECEIVE job-...-007 next time
   |
   +--> retriedOnce.add(id) returns false
         PROCESS_COMMIT
         basicAck(tag, false)
```

What to observe:

- The same `messageId`/job ID may be delivered to a different worker.
- The delivery tag is channel-scoped and not preserved across retries.
- `redelivered` is typically set to true, but it does not replace an attempt counter.
- Demo code **limits NACK-requeue in process memory only**. If the worker JVM restarts, it may NACK the first encounter once more.
- RabbitMQ 4.3+ does not increment `delivery-count` for `basicNack(requeue=true)`, so **do not rely on quorum `delivery-limit` to break requeue loops**.

Production systems should use TTL retry queues + DLX, delayed exchanges/worker schedulers, or retry mechanisms with backoff, maximum attempts, and error-source observability.

### 11.2. Job `FAIL`

Job `...-011` is always rejected via `basicReject(tag, false)`:

```text
Worker:
    RECEIVE job-...-011, mode=FAIL
    REJECT poison id=job-...-011

RabbitMQ:
    source queue hp003.jobs.q
         |
         | x-dead-letter-exchange: hp003.jobs.dlx
         | x-dead-letter-routing-key: jobs.dead
         v
    hp003.jobs.dlq (ready +1)
```

Inspect:

```bash
docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_queues \
  name type messages_ready messages_unacknowledged consumers

docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_bindings
```

Once the work queue finishes, `hp003.jobs.dlq` is expected to hold **one message per batch containing a FAIL job**. Because the DLQ has no consumer in this exercise, `consumers=0` on the DLQ **is not an error**. Never purge the DLQ to hide poison messages.

**Important:** `basicReject(tag,false)` can **discard** messages if the DLX does not exist, the binding does not route, permissions/policies are wrong, or the dead-letter transfer fails. Always verify the full DLX + DLQ setup; never assume reject automatically guarantees DLQ storage.

### 11.3. Why Not Call `basicAck` in Every Catch/Finally Branch?

If a DB commit fails yet the code still calls `basicAck` in `finally`, RabbitMQ deletes the delivery from the queue even though business work never completed—causing **silent work loss**. Only ACK after a committed outcome; for transient failures use bounded retries; for invalid jobs route to the DLQ/poison handler.

## 12. Deep Observation via CLI and Management UI

### 12.1. Key Metrics

| Metric | Meaning | When to worry |
| --- | --- | --- |
| `messages_ready` | Waiting for delivery, not yet sent to consumers | Continuously growing because arrivals exceed successful ACK/s |
| `messages_unacknowledged` | Delivered but not yet ACKed/NACKed | Pinned near `W×P` for long periods; hung workers, slow DB, or prefetch too high |
| `consumers` | Registered on the work queue | Unexpectedly 0 when the service should be active |
| `deliver/s` | Rate broker sends deliveries | High rate does not imply high business success |
| `ack/s` | Rate broker receives successful consumer ACKs | Lower than publish/s over long periods → growing backlog |
| `redeliver/s` | Redelivered messages | Rising continuously: crashes/requeues/timeouts |
| `reject/nack/s` | Rejected/NACKed messages | Retry loops, poison messages, or downstream outages |
| `DLQ depth` | Failed messages awaiting investigation | Growing rapidly with no owner handling triage |
| `oldest message age` | Longest-waiting job | Processing SLA at risk of breach |
| `publisher confirms` | Broker confirmed publication | Not a substitute for consumer ACK/DB commit |

### 12.2. Broker Monitoring CLI

```bash
# Queue totals
docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_queues \
  name type state messages_ready messages_unacknowledged consumers

# Consumer registrations, with channel/ack required/prefetch
docker exec rmq-worker-lab rabbitmqctl -p worker_lab list_consumers

# Active channel states and in-flight unacked
docker exec rmq-worker-lab rabbitmqctl list_channels \
  number consumer_count messages_unacknowledged prefetch_count

# For quorum work queues, inspect leader/members
docker exec rmq-worker-lab rabbitmq-queues quorum_status \
  --vhost worker_lab hp003.jobs.q

# Alarms: if a memory/disk alarm triggers, publishers may be blocked
docker exec rmq-worker-lab rabbitmq-diagnostics alarms
```

If a CLI field differs by version, run `rabbitmqctl help list_channels` or check Management UI instead of assuming missing fields equal zero.

### 12.3. Management UI

Open `http://localhost:15672` → **Queues and Streams** → vhost `worker_lab` → `hp003.jobs.q`. While workers are busy, observe:

- **Ready** draining as the broker delivers.
- **Unacked** rising up to the prefetch/consumer concurrency bound, then falling on ACKs.
- **Consumers** showing 2 or 3 matching your command.
- **Consumer details** showing prefetch and ack-required settings.
- `hp003.jobs.dlq` increasing when the FAIL job is rejected.

You can check Connections/Channels to confirm one worker process connection holds multiple channels. When the worker process stops, the connection closes and unacked deliveries may be requeued.

### 12.4. Collecting a Simple Timeline

In staging, record snapshots every 2–5 seconds:

| Point | Ready | Unacked | Consumers | Ack/s | DLQ ready | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Before publish | 0 | 0 | 2 | 0 | 0 | Baseline |
| Right after publish | 98 | 2 | 2 | Low | 0 | P=1 |
| While workers busy | 40 | 2 | 2 | Rising | 1 | One poison job rejected |
| After draining | 0 | 0 | 2 | 0 | 1 | Main queue drained |
| After worker crash | Rises briefly | Drops | 1/0 | Interrupted | Unchanged | Redelivery |

**This is a synthetic table for learning how to read metrics**, not measurements from a specific run. Capture real measurements with timestamps, workload, prefetch, and worker counts.

## 13. Capacity Math: Workers, Service Rate, and Backlog

Suppose:

- Each worker processes sequentially with average job duration `S = 0.5 seconds`.
- `W = 4` independent workers, with the backend DB handling them concurrently.
- Publisher generates `λ = 5 jobs/s`.

Maximum theoretical throughput under simplified conditions:

\[
\mu_{\text{max}} \approx \frac{W}{S}
= \frac{4}{0{,}5} = 8\ \text{jobs/s}
\]

If `λ=5` and assumptions hold, the queue drains faster than arrivals. However, if the DB can commit only 3 jobs/s total, actual throughput is DB-bound, not prefetch-bound.

### 13.1. What If There Is a 2-Minute Consumer Outage?

```text
arrival rate λ = 5 jobs/s
consumer outage = 120 seconds
initial backlog ≈ 5 × 120 = 600 jobs

after recovery:
successful worker rate μ = 8 jobs/s
continuing arrivals λ = 5 jobs/s
net drain = μ - λ = 3 jobs/s

T_clear ≈ 600 / 3 = 200 seconds (3 minutes 20 seconds)
```

**Prefetch does not change this math when CPU/DB is the true bottleneck.** To reduce `T_clear`, you must increase successful processing capacity `μ`, temporarily throttle arrivals, or size load/backlog budgets appropriately.

### 13.2. How Does Prefetch Affect Memory?

Suppose `W=10`, `P=100`, and average message body is `100 KiB`; **potential unacked payloads** alone amount to roughly:

```text
Unacked capacity = 10 × 100 = 1,000 messages
Payload ≈ 1,000 × 100 KiB ≈ 97.7 MiB

Not including headers, client buffers, heap/GC, queue metadata,
quorum WAL, and messages sitting in the ready backlog.
```

Raising prefetch from 1 to 100 without justification can inflate memory usage and significantly complicate crash recovery.

### 13.3. One Slow Worker Need Not Slow Down the Whole Group

With `P=1`, a worker busy with a long job receives no further deliveries until it ACKs. The broker can dispatch subsequent jobs to idle workers. With `P=20`, a slow worker may hold 20 **unacked** jobs while still working on the first, preventing faster workers from picking them up.

This is why `P=1` is tested when job durations vary widely. Do not assume RabbitMQ guarantees absolute fairness at every instant; routing/scheduling and prefetch determine the outcome.

## 14. Extending to Spring AMQP and Spring Boot

In Spring Boot, `CachingConnectionFactory` manages connections/channels and `@RabbitListener` creates consumer subscriptions. You do **not** write manual `basicConsume` loops inside controllers.

### 14.1. Configuring a Listener Group

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 20s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        concurrency: 3
        max-concurrency: 3
        prefetch: 5
        default-requeue-rejected: false
```

`concurrency=3` and `max-concurrency=3` fix three concurrent consumers for the example; `prefetch=5` caps unacked deliveries around 15. If you enable consumer autoscaling with a higher `max-concurrency`, guard DB capacity and side effects.

`default-requeue-rejected: false` sets default behavior for exceptions handled by the framework; if you call `basicNack`/`basicReject` manually inside a manual-ack listener, ensure the container does not also attempt to settle the same delivery. Verify error handler and container semantics for your exact Spring AMQP version.

**Production:** use AMQPS/TLS, CA/hostname verification, a secrets manager, outbox/idempotency, and cluster endpoints; port 5672 here merely illustrates listener configuration.

### 14.2. Spring Topology Beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class WorkerTopology {
    @Bean
    DirectExchange jobsExchange() {
        return new DirectExchange("orders.jobs.x", true, false);
    }

    @Bean
    Queue jobsQueue() {
        return QueueBuilder.durable("orders.jobs.q")
            .quorum()
            .build();
    }

    @Bean
    Binding jobsBinding(
            Queue jobsQueue, DirectExchange jobsExchange) {
        return BindingBuilder.bind(jobsQueue)
            .to(jobsExchange).with("jobs.created");
    }
}
```

This defines the **work topology** only, without DLX/retry queues, permissions, or monitoring. Production should manage DLX via policies (rather than hardcoding every argument in Java) and ensure RabbitAdmin does not redeclare existing queues with incompatible types/flags.

### 14.3. Manual ACK in `@RabbitListener`

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersJobListener {
    private final JobService jobService;

    public OrdersJobListener(JobService jobService) {
        this.jobService = jobService;
    }

    @RabbitListener(queues = "orders.jobs.q")
    public void consume(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Assumes processing includes DB transaction + idempotency.
            jobService.processOnce(message.getBody());
            channel.basicAck(tag, false); // ACK after COMMIT

        } catch (IllegalArgumentException malformed) {
            // Malformed job payload: route to DLQ if topology is configured.
            channel.basicReject(tag, false);

        } catch (RuntimeException transientOrUnknown) {
            // In example: send to DLQ for operator retry handling.
            // Production: classify errors, bounded delayed retries.
            channel.basicNack(tag, false, false);
        }
    }
}
```

`JobService` is a project-provided interface/service; the snippet focuses on delivery and acking. **Never** catch an `IOException` from `channel.basicAck` and try to ACK again on a new channel; ACK timeouts or connection drops can cause redelivery even after DB commit. Handlers must be idempotent.

When exactly-once business effects are required, implement unique constraints/outbox/inbox keyed by `jobId`. With manual ACK and retries, RabbitMQ provides **at-least-once delivery**, not automatic business exactly-once.

## 15. Troubleshooting: Slow Workers, Backlogs, and Incorrect ACKs

| Symptom | Possible cause | Check/Fix direction |
| --- | --- | --- |
| `messages_ready` grows long-term | Successful ACK rate below arrival rate, slow DB | Measure ACK/s, consumer count, DB p95, scale appropriately |
| `messages_unacknowledged` hits `W×P` and stalls | Hung/slow workers, oversized prefetch | Inspect worker logs, DB calls, consumer timeouts |
| One worker handles more jobs than another | Different worker speeds, P=1 relatively fair dispatch | Can be normal behavior; measure commit duration |
| Slow worker hoards many jobs | High P, prefetched deliveries | Lower P, add workers if backend can sustain load |
| Job disappears on consumer crash | `autoAck=true` or ACKed before DB commit | Use manual ACK, commit before ACK, outbox |
| Job processed twice | DB committed but ACK lost | Deduplicate by job ID with unique constraint |
| `PRECONDITION_FAILED unknown delivery tag` | Double ACK or tag from a different channel | ACK on matching channel, `multiple=false` |
| Queue has zero consumers | Worker process stopped, wrong vhost/queue | `list_consumers`, check connection health |
| `basicNack(requeue=true)` loops forever | Unbounded poison/transient retries | Retry budget + delay/DLQ; do not rely on default delivery-limit |
| DLQ stays empty after reject | Wrong DLX/binding/permissions or source config | `list_bindings`, policies, server logs, dead-letter strategy |
| Job enters DLQ after repeated worker deaths | Quorum delivery-limit or poison handling | Inspect `x-delivery-count` and version semantics |
| Publisher confirms ACK yet job missing from queue | Misrouting/mandatory returns, or consumer processed rapidly | Check bindings, returns, ready/unacked/ACK rates |
| Quorum queue fails when lab container stops | Single-node quorum group, no backup majority | Test HA on a separate 3-node cluster |
| Quorum queue stops accepting messages | Disk/memory alarm, quorum unavailable | `rabbitmq-diagnostics alarms`, `quorum_status` |
| Reconnecting worker creates duplicate consumers | Custom recovery stacked with client/framework recovery | Maintain a single lifecycle/recovery owner |

### 15.1. Five-Minute Investigation Procedure

1. **Verify the real queue and vhost**, rather than trusting app config names blindly.
2. Run `list_queues` for ready/unacked/consumers and capture **at least two snapshots**.
3. Run `list_consumers`, `list_channels`: how many workers exist? Are QoS/prefetch correct?
4. Check consumer logs by `jobId` for exceptions, `basicAck`/`basicNack`, and `redelivered`.
5. Separate broker issues (memory/disk alarms, quorum loss) from slow downstream DB/APIs.
6. Verify DLQ and retry routing before changing retry policies.
7. Never purge queues, set prefetch to unlimited, or batch-ACK to "clear backlog" when business work has not committed.

## 16. Extension Exercises and Acceptance Criteria

### Exercise 1 — Explaining the Unacked Bound

You have `4 workers`, each with consumer prefetch `6`, each processing callbacks synchronously. There are 1,000 jobs waiting.

**Question:** What is the maximum number of `unacknowledged` deliveries? How many jobs actually execute in parallel?

> **Answer:** Around `4 × 6 = 24 unacked`; yet typically only **4 jobs are actively processing** because each worker callback is synchronous. The remaining 20 deliveries may be prefetched and waiting.

### Exercise 2 — Fairness When Job Durations Vary

Make worker A four times slower than worker B. Run two separate tests: `P=1` and `P=10`, with identical batch size and worker count.

**Task:** Record ACKed jobs per worker, total completion time, p95 lag, peak unacked, and redeliveries. Predict that `P=1` generally allows the faster worker to take more jobs, then verify against actual measurements.

### Exercise 3 — Worker Crash and At-Least-Once

A worker commits an order to the DB but dies before ACKing. Another worker receives the same job again.

**Question:** Is the message lost? Can the business operation repeat?

> **Answer:** An unACKed message is normally redelivered once the broker detects channel/connection loss; **business side effects can repeat**. A unique `jobId` and a DB transaction recording a processed marker alongside the business change are required.

### Exercise 4 — Poison Messages, DLX, and Avoiding Infinite Requeues

A job has an invalid schema; retrying 100 times will never fix it. What is the right action?

> **Answer:** `basicReject(tag,false)` or `basicNack(tag,false,false)` to dead-letter into an owned queue, paired with alerts and a fix/replay process. Never requeue infinitely.

### Exercise 5 — Interpreting Queue Metrics

A snapshot shows:

```text
messages_ready = 0
messages_unacknowledged = 12
consumers = 3
prefetch = 4
```

**Question:** Has the queue finished processing? Is it safe to kill the workers?

> **Answer:** **No.** 12 deliveries remain unACKed, matching the expected `3×4` bound. Killing the workers can cause all 12 messages to requeue; wait for processed ACK/commit, or perform a controlled shutdown with idempotent recovery.

### Exercise 6 — Distinguishing Publisher Confirm from Consumer ACK

A publisher receives confirm ACK for job J-7, yet the worker's DB transaction fails.

> **Answer:** Publisher confirm is not business success. The consumer **does not ACK**, and instead retries or dead-letters per policy; the publisher's outbox and consumer's inbox/dedup own separate responsibilities.

### Exercise 7 — RabbitMQ 4.3 and Poison-Message Delivery Limit

A worker always calls `basicNack(tag,false,true)` on exceptions, expecting the quorum queue's default delivery limit to move it to the DLQ after 20 attempts since the broker runs 4.4.

> **Answer:** **Incorrect.** Under RabbitMQ 4.3+ semantics, `basic.nack(requeue=true)` alone does not increment `delivery-count`; you need an application retry budget/backoff or appropriate configuration rather than an infinite loop.

### 16.1. Lab Completion Checklist

- [ ] Dedicated lab RabbitMQ running with dedicated vhost/user/password accessible on `127.0.0.1`.
- [ ] `hp003.jobs.x`, `hp003.jobs.q` (quorum), `hp003.jobs.dlx`, and `hp003.jobs.dlq` properly declared.
- [ ] Producer publishes with IDs, persistent properties, publisher confirms, and mandatory return logging.
- [ ] At least 2 workers consuming from **one work queue**, using separate channels and `autoAck=false`.
- [ ] Prefetch set before `basicConsume`, observing `unacked ≲ workerCount×prefetch`.
- [ ] Manual ACK sent only after job completion, avoiding unnecessary `multiple=true`.
- [ ] RETRY job requeues once then ACKs; limitations of in-memory retry understood.
- [ ] FAIL job arrives in DLQ; no data purged.
- [ ] CRASH job triggers redelivery of the same job ID; idempotency need explained.
- [ ] Ready/unacked/consumers/ACK/s/redelivery metrics captured from CLI or UI.
- [ ] Two benchmark runs executed with identical worker count and batch size, varying only prefetch.
- [ ] Understood why a single-node quorum lab **does not** prove RabbitMQ HA.
- [ ] Know how to translate the logic to Spring `@RabbitListener` manual acknowledgement.

## 17. Ending the Lab and Cleaning Up Resources

When lab data is no longer needed:

```bash
# Delete only the rmq-worker-lab container AFTER VERIFYING it is an isolated environment
# with no mounted data volume and not serving anyone else.
docker rm -f rmq-worker-lab
```

This deletes the **entire lab broker container**, not just the lesson's queues. Never run against production containers/clusters or anywhere unverified data resides. To rerun while keeping the broker, create **another lab vhost** or follow an approved cleanup procedure for `hp003.*` resources—never purge the DLQ to mask application errors.

### References

- [RabbitMQ — Java Tutorial 2: Work Queues](https://www.rabbitmq.com/tutorials/tutorial-two-java): worker groups, manual ACK, and `basicQos(1)` for fair dispatch.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer prefetch, `global=false`, `prefetch=0`, and differences from the AMQP spec.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/NACK/reject, delivery tags, prefetch, requeue, and confirms.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum data safety, default delivery-limit, `basic.nack`/`basic.reject` changes in 4.3+, and DLX.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `x-dead-letter-exchange`, dead-letter routing, permissions, and policy recommendations.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durability, queue types, declaration equivalence, and queue lifecycle.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Channel thread safety, `basicConsume`, recovery, and consumer callbacks.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): Management UI and queue/consumer/channel metrics.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): concurrency and listener containers.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): manual acknowledgement, prefetch, error handling, and requeue.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): resource headroom, prefetch, network, disk, and monitoring.

**Takeaway:** A worker group operates as **competing consumers on a single queue**; **prefetch limits unACKed deliveries**, not parallel task execution. To avoid losing work, use `autoAck=false` and **ACK after business commit**; to prevent duplicate side effects on crashes, use **event/job IDs and idempotency**; to avoid retry storms, use **bounded retries with a DLQ**. Tune worker count and prefetch using real measurements rather than picking arbitrarily large values.
