# Hands-on practice with stream replay or AMQP 1.0 client when the version is suitable

## 1. Objectives of the capstone hands-on lab

In the **SPRING_AMQP** module, we have used `RabbitTemplate` to publish messages, `@RabbitListener` to consume them, exchange/queue/binding for routing, and combined acks, retries, dead-lettering, transactions, and observability for reliable asynchronous processing. However, two advanced requirements may arise:

- **Replaying processed events:** rebuilding projections, auditing, running new analytics algorithms, or letting a new consumer read from history instead of only receiving future messages.
- **Using an AMQP 1.0 client:** communicating with RabbitMQ 4.x over the newer protocol, distinguishing publish outcomes from consumer settlements, or leveraging the interoperability of AMQP 1.0 clients.

These are **two related but distinct labs**. *Replay* is a capability of a **stream (append-only log)** and **offset** reading position; **AMQP 1.0 is a protocol**. An AMQP 1.0 client reading a regular **classic/quorum queue** does not automatically turn that queue into a replayable historical store. AMQP 1.0 can consume a **stream queue** with a specified offset on an appropriate RabbitMQ version.

In this lab:

1. Choose the right practice track based on **RabbitMQ version, client, and queue type**.
2. Create a real stream; publish messages **awaiting broker confirm**; read back from `first`, `offset(n)`, and `next`.
3. Use a named consumer + server-side offset tracking to resume; distinguish **resume** from **actively replaying everything**.
4. Verify retention, offset metadata, business correctness, and duplicate-processing prevention.
5. Optionally practice with the **AMQP 1.0 Java Client on RabbitMQ 4.x**, including publish accepted/released and consumer accept/requeue/discard.
6. Integrate with Spring AMQP via `spring-rabbit-stream` when the version is suitable; identify the limitations of `@RabbitListener` using a stream container.

**Safety scope:** all examples run on an isolated local or staging broker/container. Do not attempt to reset offsets, delete streams, or replay into a production DB without a compensation plan and proper approval.

## 2. Choosing the right technology by version

| Question | RabbitMQ Streams protocol | AMQP 1.0 native client | Spring AMQP AMQP 0-9-1 |
| --- | --- | --- | --- |
| Suitable broker | RabbitMQ **3.9+** with stream feature, `rabbitmq_stream` enabled. | RabbitMQ **4.0+** native, no AMQP 1.0 plugin required. | RabbitMQ 3.x/4.x supporting AMQP 0-9-1. |
| Default port | **5552** (stream protocol). | **5672** or TLS 5671, using AMQP 1.0 header. | **5672** or TLS 5671, AMQP 0-9-1 header. |
| Java client | `com.rabbitmq:stream-client`. | `com.rabbitmq.client:amqp-client`. | `com.rabbitmq:amqp-client`, typically via Spring. |
| Data model | Stream: append-only log, offset, retention. | Classic/quorum/stream depending on target. | Exchange, queue, routing key, and ack. |
| Replay | `first`, `offset(n)`, timestamp, `next`; named offset tracking. | With a **stream queue**, supports stream offset consumer options. | With a **stream queue**, supports AMQP 0-9-1 stream offset arguments; regular queues do not replay. |
| Spring integration | `spring-rabbit-stream`: `RabbitStreamTemplate`, `StreamListenerContainer`. | **Separate** client; `RabbitTemplate` does not automatically switch to AMQP 1.0. | `RabbitTemplate`, `@RabbitListener` + Simple/Direct container. |
| Success confirmation | Publish confirm, consumer offset tracking by design. | Publish disposition `ACCEPTED/RELEASED/REJECTED`; consumer `accept/requeue/discard`. | Publisher confirms/returns; consumer `basicAck`/`basicNack`. |

**Important for RabbitMQ 3.x:** older versions used to have the `rabbitmq_amqp1_0` plugin, but its model and feature support are not the same as **native AMQP 1.0 starting in 4.0**. The AMQP 1.0 lab below **targets RabbitMQ 4.x only**; do not assume it can run unchanged on 3.x.

**Choosing a lab:**

- Need to rebuild a projection from historical messages → do **Lab A: RabbitMQ Streams**.
- Want to learn the AMQP 1.0 client while only needing a work queue → do **Lab B: AMQP 1.0**, and do not call it replay.
- Want to replay a stream using AMQP 1.0 → do **Lab A** first to have a stream, then use the AMQP 1.0 consumer with a stream offset in the Lab B extension.

## 3. Three easily confused concepts: ack, offset, and retention

```mermaid
flowchart LR
    P["Publisher"] -->|"append"| S[("orders.audit.stream<br/>append-only log")]
    S -->|"offset 0..n"| C1["Projection consumer<br/>named offset"]
    S -->|"offset first"| C2["Replay consumer<br/>independent"]
    S -->|"offset next"| C3["Live-only consumer"]
    S -.->|"retention by age/bytes"| R["Old data may be deleted<br/>by segment"]
```

### 3.1. Regular work queue

With a classic/quorum queue, a consumer ack means the broker can remove the delivery from the queue. Once acked and the message has been removed, **you cannot ask the broker to replay the entire history** just by changing `@RabbitListener`. You need another log/outbox/archive source if you want replay.

### 3.2. Stream

A stream is a **durable append-only log**. A consumer reads from an offset position; reading **does not delete messages from the log**. Another consumer can read the same content until the messages are evicted by retention. An offset is a **technical position in the stream**, not necessarily a strictly contiguous business event sequence number; the log may contain records for internal housekeeping.

### 3.3. Resume vs. replay

- **Resume:** continue from an offset saved by a named consumer, avoiding re-reading too much old data after a restart.
- **Replay:** actively re-read from `first`, a specified offset, or a timestamp, usually for a new projection or investigation.
- **Retention:** limits how much content **remains stored** by age or bytes; it is not the per-message TTL of a work queue. An offset already evicted by retention **cannot be recovered simply by resetting the pointer**.

Note: When a named consumer has server-side offset tracking, **the stored offset may take precedence over `OffsetSpecification.first()`**. To do a full replay, use a **new consumer name**, or a consumer without tracking, and do not overwrite production checkpoints.

## 4. Preparing local RabbitMQ

### 4.1. Requirements

- Java **17+** and Maven/Maven Wrapper.
- A working Docker daemon/container runtime.
- Free host ports **5552** (stream), **5672** (AMQP 0-9-1/1.0), and **15672** (Management).
- A RabbitMQ 4.x broker for **both labs**; Streams can run on older brokers with the appropriate feature/plugin.

Example for Bash/WSL/macOS/Linux shells (PowerShell requires adjusting line-continuation syntax):

```bash
docker run -d --rm --name rabbitmq-stream-lab \
  -p 5552:5552 -p 5672:5672 -p 15672:15672 \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  rabbitmq:4.1-management

# Enable the stream protocol and Stream Management UI integration.
docker exec rabbitmq-stream-lab rabbitmq-plugins enable \
  rabbitmq_stream rabbitmq_stream_management

# Check listeners and version.
docker exec rabbitmq-stream-lab rabbitmq-diagnostics listeners
docker exec rabbitmq-stream-lab rabbitmq-diagnostics status
```

Explanation:

- The `4.1-management` image is an **example version for the lab**, not an automatic recommendation for production. You can pin a tested image digest according to your organization's standards.
- The default `guest/guest` user is typically only allowed from localhost, which is suitable for a lab with local port mapping. Production requires dedicated users/vhosts/ACLs, TLS, and secrets via a secret manager.
- The Stream Java Client uses port **5552**; AMQP 1.0 uses port **5672** on the same 4.x broker.
- `advertised_host localhost` is convenient only when a single Docker container is mapped to localhost. When running in a cluster, Kubernetes, or container-to-container, the advertised host/port must be an address the client **can actually reach**, otherwise metadata discovery may return an unreachable host.

Management UI: `http://localhost:15672`. Do not expose these default ports to the public internet.

### 4.2. Checking plugins and queue types

```bash
docker exec rabbitmq-stream-lab rabbitmq-plugins list -e

docker exec rabbitmq-stream-lab rabbitmqctl list_queues -p / \
  name type durable messages consumers
```

It is normal if `orders.audit.stream` does not exist yet; the Java program below will create it. In environments managed by dedicated admins/IaC, replace auto-creation with your approved provisioner.

## 5. Creating the Maven project for both labs

To focus on client usage, we will use a standalone Java program outside Spring Boot while remaining in the RabbitMQ ecosystem. Then section 12 brings streams into Spring AMQP.

```text
rabbit-replay-lab/
  pom.xml
  src/main/java/lab/StreamReplayLab.java
  src/main/java/lab/Amqp10Lab.java
```

File `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab</groupId>
  <artifactId>rabbit-replay-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <!-- RabbitMQ native stream protocol, example documented release. -->
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>stream-client</artifactId>
      <version>1.11.0</version>
    </dependency>
    <!-- RabbitMQ AMQP 1.0 Java client; DIFFERENT coordinates from the classic Java client. -->
    <dependency>
      <groupId>com.rabbitmq.client</groupId>
      <artifactId>amqp-client</artifactId>
      <version>1.7.0</version>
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
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

**Note:** The two `amqp-client` artifacts have completely different groupIds:

- `com.rabbitmq:amqp-client` is the **AMQP 0-9-1** Java client, typically used indirectly by Spring AMQP.
- `com.rabbitmq.client:amqp-client` is the **AMQP 1.0** Java client, with package `com.rabbitmq.client.amqp`.

They do not automatically switch protocols for each other. When integrating with Spring Boot, use the appropriate dependency management, verify transitive dependencies, and pin tested versions; **do not copy example versions into production without checking the BOM/compatibility**.

## 6. Lab A — Publishing and confirming stream appends

Create `src/main/java/lab/StreamReplayLab.java`. The program provides the following commands:

| Command | Meaning |
| --- | --- |
| `send` | Publish 5 events, waiting for confirm on each event. |
| `first` | Read the first 5 messages still retained by retention. |
| `offset-2` | Read 3 messages starting from offset 2 (in a clean run). |
| `next` | Start at the tail, wait for 5 new messages; requires running `send` in another terminal. |
| `track` | Named consumer reads 5 messages and stores the offset after processing. |

```java
package lab;

import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class StreamReplayLab {
    private static final String STREAM = "orders.audit.stream";
    private static final int BATCH = 5;

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println(
                    "Usage: send | first | offset-2 | next | track");
            System.exit(2);
        }

        // localhost:5552, guest/guest, and vhost / are defaults in the lab.
        try (Environment env = Environment.builder().build()) {
            env.streamCreator()
                    .stream(STREAM)
                    .maxLengthBytes(ByteCapacity.GB(1))
                    .create();

            switch (args[0]) {
                case "send" -> sendBatch(env);
                case "first" ->
                        read(env, OffsetSpecification.first(), BATCH);
                case "offset-2" ->
                        read(env, OffsetSpecification.offset(2), 3);
                case "next" ->
                        read(env, OffsetSpecification.next(), BATCH);
                case "track" -> readWithStoredOffset(env);
                default -> throw new IllegalArgumentException(args[0]);
            }
        }
    }

    private static void sendBatch(Environment env) throws Exception {
        CountDownLatch confirms = new CountDownLatch(BATCH);
        AtomicInteger failed = new AtomicInteger();

        try (Producer producer = env.producerBuilder()
                .stream(STREAM)
                .build()) {
            for (int i = 1; i <= BATCH; i++) {
                String event = "event-" + i;
                producer.send(producer.messageBuilder()
                                .addData(event.getBytes(StandardCharsets.UTF_8))
                                .build(),
                        context -> {
                            if (!context.isConfirmed()) {
                                failed.incrementAndGet();
                            }
                            confirms.countDown();
                        });
            }

            if (!confirms.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Timeout: not enough publish outcomes received");
            }
            if (failed.get() != 0) {
                throw new IllegalStateException(
                        "Broker did not confirm " + failed.get() + " events");
            }
            System.out.println("Confirmed " + BATCH + " events");
        }
    }

    private static void read(
            Environment env, OffsetSpecification from, int expected)
            throws Exception {
        CountDownLatch received = new CountDownLatch(expected);
        AtomicInteger seen = new AtomicInteger();

        // No consumer name set: each run can choose a new offset.
        Consumer consumer = env.consumerBuilder()
                .stream(STREAM)
                .offset(from)
                .messageHandler((context, message) -> {
                    int n = seen.incrementAndGet();
                    if (n <= expected) {
                        String body = new String(
                                message.getBodyAsBinary(),
                                StandardCharsets.UTF_8);
                        System.out.printf(
                                "offset=%d body=%s%n",
                                context.offset(), body);
                        received.countDown();
                    }
                })
                .build();
        try {
            if (!received.await(25, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Not enough messages; check offset/retention " +
                        "or run send in another terminal");
            }
        } finally {
            consumer.close();
        }
    }

    private static void readWithStoredOffset(Environment env)
            throws Exception {
        CountDownLatch processed = new CountDownLatch(BATCH);
        AtomicInteger seen = new AtomicInteger();

        Consumer consumer = env.consumerBuilder()
                .stream(STREAM)
                .name("orders-projection-lab")
                .offset(OffsetSpecification.first())
                .manualTrackingStrategy().builder()
                .messageHandler((context, message) -> {
                    // DEMO: treat as processed after logging.
                    // Production: commit DB idempotently BEFORE storeOffset.
                    String body = new String(
                            message.getBodyAsBinary(),
                            StandardCharsets.UTF_8);
                    System.out.printf("tracked offset=%d %s%n",
                            context.offset(), body);
                    context.storeOffset();
                    seen.incrementAndGet();
                    processed.countDown();
                })
                .build();
        try {
            if (!processed.await(25, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Named consumer has not read all 5 messages");
            }
        } finally {
            consumer.close();
        }
        System.out.println("Stored progress for orders-projection-lab");
    }
}
```

**Limitations of the example:** `readWithStoredOffset` stores the offset on every event for easier observation, which increases I/O. Real applications typically batch checkpoints by message count or an evaluated interval. `ctx.storeOffset()` is not a consumer ack that deletes messages; it saves processing progress. To be certain a checkpoint is durable across restarts, evaluate the client's offset confirmation/storage mechanism and test restarts/fault injection rather than relying solely on the `"Stored progress"` log.

### 6.1. Running publish

```bash
mvn -q compile exec:java -Dexec.mainClass=lab.StreamReplayLab -Dexec.args=send
```

Example output:

```text
Confirmed 5 events
```

Calling `producer.send(...)` is asynchronous. The program uses a `CountDownLatch` to await all publisher confirms and fails if any outcome is unconfirmed or times out. A timeout is an **unknown outcome**: there is no proof the broker failed to append. In production applications, retain the event ID and use outbox/idempotency.

## 7. Lab A — Replaying from first, offset, and next

### 7.1. Reading from the beginning

```bash
mvn -q compile exec:java -Dexec.mainClass=lab.StreamReplayLab -Dexec.args=first
```

In a fresh stream with only five messages:

```text
offset=0 body=event-1
offset=1 body=event-2
offset=2 body=event-3
offset=3 body=event-4
offset=4 body=event-5
```

Run the `first` command again: you receive the **same events** even though you already read them once. That is replay. If the stream previously contained data, the offsets and initial batch may not match the example; use a new lab stream name if you need exact results.

### 7.2. Reading from a specific offset

```bash
mvn -q compile exec:java -Dexec.mainClass=lab.StreamReplayLab -Dexec.args=offset-2
```

Expected output when the log is intact and the stream is clean:

```text
offset=2 body=event-3
offset=3 body=event-4
offset=4 body=event-5
```

`OffsetSpecification.offset(2)` selects a position in the log. Do not interpret `2` as "the second retry" or a business ID. An offset is a stream position, and some positions may be reserved for internal data. When the requested number has already been evicted by retention, the broker may position the consumer at the nearest available position.

### 7.3. Receiving only new messages with next

Open **terminal A**:

```bash
mvn -q compile exec:java -Dexec.mainClass=lab.StreamReplayLab -Dexec.args=next
```

The program will wait without printing previously published events. In **terminal B**, run:

```bash
mvn -q compile exec:java -Dexec.mainClass=lab.StreamReplayLab -Dexec.args=send
```

Terminal A receives five new events. Because the payload intentionally reuses `event-1 ... event-5`, they look like old messages but have **different offsets**; these are new appends, not replays of old records.

**Distinguishing `last()` and `next()`:** `last()` may start from the *last chunk* and receive multiple existing messages; `next()` waits for newly appended records. Do not substitute `last()` for `next()` if the contract is "only data produced after the consumer attaches."

## 8. Lab A — Named consumers, offset storage, and resume

### 8.1. Running a named consumer for the first time

```bash
mvn -q compile exec:java -Dexec.mainClass=lab.StreamReplayLab -Dexec.args=track
```

The program uses:

```java
.name("orders-projection-lab")
.offset(OffsetSpecification.first())
.manualTrackingStrategy().builder()
...
context.storeOffset();
```

`name` identifies the **logical consumer** for server-side offset tracking. After a message is processed, `storeOffset()` asks the client to save progress to the stream. In production code, **commit the business side effect first and then store the offset**; never checkpoint first and write to the DB afterward, because the process could crash between the two steps and skip an unprocessed event.

### 8.2. Running a second time and observing

Provided the previous checkpoint was saved, the next `track` run may **not print the five old events**. Because the consumer already has a stored offset, that state takes precedence over the initial `first()` specification, so it waits for new messages. Open a second terminal and run `send`; the consumer will receive the next batch.

If the lab reports a timeout:

- Check whether you ran `send` **after** `track` restarted.
- Check retention and whether offset tracking saved successfully.
- Check whether the previous run actually processed all 5 messages and had enough time to flush/store the offset.
- Do not delete a production stream or rename an active named consumer just to try to get back to offset 0.

### 8.3. Why using the same consumer name alone does not guarantee "a single instance"?

The consumer name identifies a checkpoint, **not mutual exclusion**. Two different clients can use the same name and overwrite each other's checkpoint progress. If you need a single active consumer for a stream or super stream, evaluate the client's **single active consumer**/consumer group feature; if using multiple partitions, each partition has its own offset. Do not simply put the same `name` in two JVMs and expect the broker to distribute work exactly once.

### 8.4. Practicing an independent replay alongside a production consumer

Suppose `orders-projection-prod` has recorded offset 10,000. To rebuild the projection:

1. Create a **new projection DB/schema/table** or an isolated target (do not overwrite production data currently serving traffic).
2. Start a replay consumer **without a name** or using a new name such as `orders-projection-rebuild-2026`.
3. Choose `OffsetSpecification.first()` or an approved offset/timestamp.
4. Read up to a **watermark/cutoff offset** recorded at start time; then switch to catching up with the live tail if needed.
5. Reconcile by `eventId`/aggregate version before promoting the new projection.
6. Keep the production consumer checkpoint intact until cutover is approved.

Replaying does not roll back time on external side effects: if an event already triggered a payment or sent an email, the replay consumer **must not re-execute** those side effects.

## 9. Offsets by timestamp, chunks, and retention

The RabbitMQ Stream Java Client supports several specifications:

| Offset specification | Usage | Limitations |
| --- | --- | --- |
| `OffsetSpecification.first()` | Start of the log **still retained**. | Cannot read segments already deleted by retention. |
| `OffsetSpecification.offset(n)` | Specified technical offset. | May be non-contiguous; clamped if out of range. |
| `OffsetSpecification.last()` | Last available chunk. | Does not fetch just "the single last message." |
| `OffsetSpecification.next()` | Start from records not yet written. | Does not see old messages; can wait forever if no producer runs. |
| `OffsetSpecification.timestamp(instant)` | Position near the broker append timestamp. | Chunks share a timestamp, so records prior to the timestamp may be read. |

### 9.1. Replaying from a timestamp

Drop-in replacement inside `read(...)`:

```java
import java.time.Instant;

OffsetSpecification from =
        OffsetSpecification.timestamp(
                Instant.parse("2026-11-26T08:00:00Z"));

// In the main example: read(env, from, expectedCount).
```

The timestamp is based on **when the message arrived at the stream on the broker**, not the `createdAt` sent by the application in the payload. Because the broker operates on **chunks**, a consumer may receive messages slightly earlier than the requested timestamp. If you need an exact hourly business dataset, filter further by `eventTime`/`eventId` in the payload after attaching and ensure clock and event schema accuracy.

### 9.2. Retention is not equivalent to work-queue TTL

```text
Append-only stream
  segment A (old) | segment B | segment C (new)
        ^
        x-max-age / x-max-length-bytes can delete an entire segment
```

In the lab code, `maxLengthBytes(ByteCapacity.GB(1))` bounds the stream to around 1 GiB using **segment retention**, rather than guaranteeing an exact byte cap before each segment eviction. RabbitMQ also supports `x-max-age`/policy `max-age`. Retention operates per segment and usually keeps at least one segment, so messages are not guaranteed to vanish at the exact moment they age out.

**Safety point:** Retention can delete messages that a slow consumer has not yet read. If a 30-day replay window is required, size retention and disk capacity based on actual throughput, and add monitoring for **oldest available offset / consumer progress / lag**; do not set max age without measuring disk usage.

### 9.3. Inspecting streams from the broker

```bash
docker exec rabbitmq-stream-lab rabbitmqctl list_queues -p / \
  name type messages consumers arguments

# Some versions provide a dedicated stream CLI tool; check help.
docker exec rabbitmq-stream-lab rabbitmq-streams help
```

The `messages` count shown in the Management UI for a stream may differ from the business record count because offset tracking records/metadata are also stored. Do **not** reconcile event counts using the UI message count as a ledger. Reconcile using `eventId` and the business DB.

## 10. Idempotency during replay: why it matters more than speed

A stream allows replaying **the same event multiple times**. For a projection-building consumer, that is a feature; for a consumer triggering direct side effects, it can be a severe bug.

Example PostgreSQL tables:

```sql
CREATE TABLE processed_events (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(80) PRIMARY KEY,
    total_amount BIGINT NOT NULL,
    event_version BIGINT NOT NULL
);
```

Example transactional service (assuming `JdbcTemplate`):

```java
@Transactional
public void apply(Event event) {
    int inserted = jdbc.update("""
        INSERT INTO processed_events(consumer_group, event_id)
        VALUES (?, ?)
        ON CONFLICT (consumer_group, event_id) DO NOTHING
        """, "orders-projection-rebuild", event.eventId());

    if (inserted == 0) {
        return; // Event has already been applied by this projection group.
    }

    jdbc.update("""
        INSERT INTO order_projection(order_id, total_amount, event_version)
        VALUES (?, ?, ?)
        ON CONFLICT (order_id) DO UPDATE
        SET total_amount = EXCLUDED.total_amount,
            event_version = EXCLUDED.event_version
        WHERE order_projection.event_version < EXCLUDED.event_version
        """, event.orderId(), event.amount(), event.version());
}
```

`Event` and `JdbcTemplate` are components the application must define/inject. The example focuses on **transaction + unique event ID + aggregate version guard**; this is only suitable when each event carries a **full snapshot** of the amount and an increasing version. If events carry a `delta`, you cannot arbitrarily `UPSERT total_amount` as a snapshot; you must design the event handler around actual semantics and ensure ordering.

### 10.1. Transaction and checkpoint boundary

```text
Stream deliver event offset N
  -> validate schema
  -> Spring @Transactional service.apply(event)
  -> DB COMMIT
  -> context.storeOffset() or external checkpoint
```

**DB commit and broker offset checkpoint do not share a single transaction.** If a crash occurs **after commit but before checkpoint**, the event will be re-read; the unique marker blocks the second side effect. If you checkpoint **before commit**, an unprocessed event can be skipped — the dangerous order.

If you need tighter synchronization between offsets and business state, store the **offset inside the same DB transaction** as the projection and use an external checkpoint store + `subscriptionListener` to resume from `lastCommittedOffset + 1`. You must still account for stream partitions and versions, and define a policy for when an offset has already been evicted by retention.

### 10.2. Do not use replay to call payment/email APIs again

Distinguish clearly:

- **Rebuild projection:** replay and write to a new table, keeping side effects confined to the projection.
- **Reprocess business workflow:** requires event IDs, downstream idempotency keys, and explicit approval.
- **Audit/analytics:** may only read/count/write to an analytics store without altering core business state.

Replay is a *tool for re-reading data*, not a mechanism to automatically undo/redo entire business transactions.

## 11. Lab B — Using the AMQP 1.0 Java client on supported RabbitMQ 4.x

**This is an optional track.** AMQP 1.0 is supported **natively by RabbitMQ starting in 4.0**, on the same port 5672 as AMQP 0-9-1; clients negotiate via the protocol header and SASL. You do not need to enable the `rabbitmq_amqp1_0` plugin on RabbitMQ 4.x.

With the Maven setup from section 5, the `com.rabbitmq.client.amqp` package belongs to the **`com.rabbitmq.client:amqp-client`** library. It is **not** AMQP 0-9-1 `com.rabbitmq.client.Channel` and does not use `basicAck`/`basicNack`; instead it uses **publisher outcomes** and **consumer dispositions**.

### 11.1. Creating the Java class and quorum queue

Create `src/main/java/lab/Amqp10Lab.java`:

```java
package lab;

import com.rabbitmq.client.amqp.Connection;
import com.rabbitmq.client.amqp.Consumer;
import com.rabbitmq.client.amqp.ConsumerBuilder;
import com.rabbitmq.client.amqp.Environment;
import com.rabbitmq.client.amqp.Publisher;
import com.rabbitmq.client.amqp.impl.AmqpEnvironmentBuilder;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class Amqp10Lab {
    private static final String QUEUE = "lab.amqp10.work";
    private static final String STREAM = "orders.audit.stream";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: send | receive | replay-stream");
            System.exit(2);
        }
        Environment env = new AmqpEnvironmentBuilder()
                .connectionSettings()
                .uri("amqp://guest:guest@localhost:5672/%2f")
                .environmentBuilder()
                .build();

        try {
            Connection connection = env.connectionBuilder().build();
            try {
                // Lab only: client-side management API declares the queue.
                connection.management()
                        .queue(QUEUE).quorum().queue().declare();

                switch (args[0]) {
                    case "send" -> send(connection);
                    case "receive" -> receive(connection);
                    case "replay-stream" -> replayStream(connection);
                    default ->
                            throw new IllegalArgumentException(args[0]);
                }
            } finally {
                connection.close();
            }
        } finally {
            env.close();
        }
    }

    private static void send(Connection connection) throws Exception {
        CountDownLatch done = new CountDownLatch(1);
        AtomicReference<Publisher.Status> outcome =
                new AtomicReference<>();

        try (Publisher publisher = connection.publisherBuilder()
                .queue(QUEUE).build()) {
            publisher.publish(
                    publisher.message(
                            "hello-amqp10".getBytes(StandardCharsets.UTF_8)),
                    context -> {
                        outcome.set(context.status());
                        done.countDown();
                    });

            if (!done.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Unknown publish outcome");
            }
            if (outcome.get() != Publisher.Status.ACCEPTED) {
                throw new IllegalStateException(
                        "Publish status: " + outcome.get());
            }
            System.out.println("AMQP 1.0 ACCEPTED");
        }
    }

    private static void receive(Connection connection) throws Exception {
        CountDownLatch done = new CountDownLatch(1);

        Consumer consumer = connection.consumerBuilder()
                .queue(QUEUE)
                .messageHandler((context, message) -> {
                    try {
                        String body = new String(
                                message.body(), StandardCharsets.UTF_8);
                        System.out.println("Received: " + body);
                        // In practice: commit business state before accept.
                        context.accept();
                        done.countDown();
                    } catch (RuntimeException error) {
                        context.requeue();
                    }
                })
                .build();

        try {
            if (!done.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Timeout waiting for AMQP 1.0 delivery");
            }
        } finally {
            consumer.close();
        }
    }

    private static void replayStream(Connection connection)
            throws Exception {
        CountDownLatch done = new CountDownLatch(5);
        Consumer consumer = connection.consumerBuilder()
                .queue(STREAM)
                .stream()
                    .offset(ConsumerBuilder.StreamOffsetSpecification.FIRST)
                .builder()
                .messageHandler((context, message) -> {
                    System.out.println("AMQP 1.0 stream read: " +
                            new String(message.body(),
                                    StandardCharsets.UTF_8));
                    // On a stream, settling a delivery does not delete the log.
                    context.accept();
                    done.countDown();
                })
                .build();
        try {
            if (!done.await(25, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Stream does not have 5 messages yet or retention evicted them");
            }
        } finally {
            consumer.close();
        }
    }
}
```

**Note:** In the lab, run `replay-stream` **after Lab A has created and sent messages to the stream**. The AMQP 1.0 consumer adds `.stream().offset(FIRST)` and will replay the log; an AMQP 1.0 consumer on a **regular quorum queue** using `.queue(QUEUE)` has no replay offset, and `accept()` removes the delivery just like a standard work queue.

### 11.2. Sending and receiving with AMQP 1.0

```bash
mvn -q compile exec:java -Dexec.mainClass=lab.Amqp10Lab -Dexec.args=send
mvn -q compile exec:java -Dexec.mainClass=lab.Amqp10Lab -Dexec.args=receive
```

Sample output:

```text
AMQP 1.0 ACCEPTED
Received: hello-amqp10
```

`Publisher.Status.ACCEPTED` is a successful publish outcome; it does not mean the consumer DB has committed. Other statuses:

| Publisher outcome | Interpretation |
| --- | --- |
| `ACCEPTED` | Broker accepted the publish per the protocol. |
| `RELEASED` | Publish did not route to any matching queue, e.g., wrong binding. |
| `REJECTED` | Broker/target rejected the message; inspect the reason. |
| No disposition before timeout | **Unknown**, the broker may have received it but the response did not arrive in time. |

In AMQP 1.0, `Consumer.Context` provides:

- `accept()`: processed successfully; a regular queue removes the delivery.
- `requeue()`: not processed yet, allowing the broker to redeliver, **with no automatic delay/backoff**.
- `discard()`: rejected; may be dropped or dead-lettered if topology/policy supports it.

**Do not blindly map** `accept/requeue/discard` to Java Channel calls `basicAck/basicNack/basicReject`. They belong to different protocol APIs; delivery semantics are conceptually similar, but features, headers/annotations, security, and transactions must be tested against the specific client and version.

### 11.3. Replaying a stream with AMQP 1.0

```bash
mvn -q compile exec:java -Dexec.mainClass=lab.Amqp10Lab -Dexec.args=replay-stream
```

You should receive the first five messages still present. Run the command again: **they are read again**. This capability comes from the **stream queue type + offset consumer option**, not because AMQP 1.0 inherently adds history to classic/quorum queues.

AMQP 1.0 has RabbitMQ-specific v2 addresses such as `/queues/<queue-name>` and `/exchanges/<exchange>/<routing-key>`. The Java client here uses the `.queue(name)` builder to avoid malformed address strings or missing percent-encoding. When using a raw AMQP 1.0 client without builders, you must strictly follow RabbitMQ v2 address rules and virtual host encoding.

### 11.4. When not to use Lab B?

- The broker is not yet on RabbitMQ 4.0 native AMQP 1.0 and has no upgrade plan.
- Production applications already use AMQP 0-9-1 `RabbitTemplate`/`@RabbitListener` with no requirement to switch protocols; **do not switch just because the lab shows it**.
- Dependency on `tx.select/tx.commit`, channel interceptors, or AMQP 0-9-1 features not yet available in native AMQP 1.0 in your target version.
- Lack of compatibility testing for message properties/headers when producer and consumer use **two different protocols**.

AMQP 1.0 and AMQP 0-9-1 **can interoperate through RabbitMQ**, but complex headers and body mapping have conversion limits. Validate schemas with JSON/Avro/Protobuf payloads and explicit content types rather than assuming every field table is preserved one-to-one.

## 12. Bringing streams into Spring AMQP when the stack is compatible

If your system already uses Spring AMQP, **you do not necessarily have to use the raw Java Stream Client directly in every service**. Since Spring AMQP **2.4**, the `spring-rabbit-stream` module provides:

- `RabbitStreamTemplate`: publishes via the Stream protocol; **distinct from AMQP 0-9-1 `RabbitTemplate`**.
- `StreamListenerContainer`: consumes streams via the Java Stream Client.
- `StreamRabbitListenerContainerFactory`: uses `@RabbitListener` with a stream listener container.
- `StreamAdmin`: declares streams over the Stream protocol, useful when an app uses only stream components and does not open an AMQP 0-9-1 connection to trigger `RabbitAdmin`.

**Version guard:** class names and APIs below follow Spring AMQP 2.4+/corresponding 3.x/4.x versions. Verify compatibility with your Spring Boot BOM, JDK, and Stream Java Client. Examples use Java 17; do not pin Spring versions that conflict with your project's dependency management.

### 12.1. Spring dependencies

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

With an appropriate Spring Boot BOM, pick the `spring-rabbit-stream` version from the release train; without a managed BOM, specify a **verified** compatible version. The module pulls in the required dependencies per its setup; avoid mixing conflicting `stream-client` versions in large projects.

### 12.2. Declaring `Environment` and `StreamAdmin`

Concise example (on the local lab broker):

```java
import com.rabbitmq.stream.Environment;
import org.springframework.rabbit.stream.support.StreamAdmin;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
class AuditStreamConfiguration {

    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder().build();
    }

    @Bean
    StreamAdmin streamAdmin(Environment env) {
        return new StreamAdmin(env, creator -> {
            creator.stream("orders.audit.stream")
                    .maxAge(Duration.ofHours(2))
                    .create();
        });
    }

    @Bean
    RabbitStreamTemplate auditStreamTemplate(Environment env) {
        return new RabbitStreamTemplate(env, "orders.audit.stream");
    }
}
```

This configuration uses the **stream protocol** on port 5552. If you only have stream components, a `QueueBuilder.stream()` bean via `RabbitAdmin` might not get declared because `RabbitAdmin` typically waits for an AMQP connection; `StreamAdmin` solves declaration over the Stream protocol. When topology is managed by IaC, transfer ownership to the provisioner instead of letting runtime code declare arbitrarily.

Note that `maxAge(Duration.ofHours(2))` is for the lab only; production needs retention sized for storage capacity, replay windows, and recovery SLOs. If the stream already exists with different settings, inspect the effective retention and stream creator/policy rules instead of assuming calling `create()` updates all settings automatically.

### 12.3. Publishing with `RabbitStreamTemplate`

```java
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;
import java.util.concurrent.CompletableFuture;

@Service
class AuditPublisher {
    private final RabbitStreamTemplate template;

    AuditPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    CompletableFuture<Boolean> publish(String eventId) {
        return template.convertAndSend(eventId);
    }
}
```

The return value is a `CompletableFuture<Boolean>` — observe completion, false/exceptions, timeouts, and unknown outcomes. **Do not call `convertAndSend()` and assume the append succeeded without handling the future.** You can use an outbox, correlation IDs, and Stream Client producer deduplication when appropriate.

### 12.4. Consuming with `@RabbitListener` via a stream container

Dedicated stream listener example, **not** using `SimpleRabbitListenerContainerFactory`:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class AuditReplayListenerConfiguration {
    @Bean("replayStreamFactory")
    StreamRabbitListenerContainerFactory replayStreamFactory(
            Environment env) {
        StreamRabbitListenerContainerFactory factory =
                new StreamRabbitListenerContainerFactory(env);
        factory.setNativeListener(true);
        factory.setConsumerCustomizer((id, builder) -> {
            builder.offset(OffsetSpecification.first())
                    .noTrackingStrategy();
        });
        return factory;
    }
}

@Component
class AuditReplayListener {
    @RabbitListener(
            id = "audit-replay-lab",
            queues = "orders.audit.stream",
            containerFactory = "replayStreamFactory",
            autoStartup = "false")
    public void onStreamMessage(
            com.rabbitmq.stream.Message message,
            com.rabbitmq.stream.MessageHandler.Context context) {
        System.out.println(
                new String(message.getBodyAsBinary()));
        // Lab replay: read for observation. Do not write business state without
        // idempotent processing and explicit offset positioning.
    }
}
```

To start the container on demand, use `RabbitListenerEndpointRegistry` to look up listener ID `audit-replay-lab` and start it after a user/admin selects the exact replay scope. `autoStartup = "false"` prevents replaying the entire stream on every production application boot.

**`@RabbitListener` limitations with a stream factory:** attributes such as `concurrency`, `exclusive`, and `priority` from AMQP 0-9-1 listeners do not necessarily apply. Per the Spring AMQP documentation, only a subset of attributes such as `id`, `queues` (a single stream), `autoStartup`, and `containerFactory` are supported by the stream container; for super streams/concurrency, use the corresponding Stream Listener Container APIs.

**Do not ship `StreamAdmin` and an auto-replaying listener into a production application without feature flags and authorization.** Replaying into existing tables can cause duplicate side effects or overload the broker on every deploy.

## 13. Comparing the same event across three consumption paths

Suppose event `OrderCreated(eventId=evt-101)` has been published:

```text
               RabbitMQ broker
                 |
                 +-- classic/quorum work queue
                 |      -- @RabbitListener AUTO ack -->
                 |         Message acked; cannot replay by consumer offset
                 |
                 +-- orders.audit.stream
                        -- Stream Client offset first --> reads evt-101
                        -- Stream Client offset first --> reads evt-101 again
                        -- AMQP 1.0 stream offset FIRST --> reads evt-101 again
                        -- named consumer checkpoint --> resumes from progress
```

### Why not replace every queue with a stream?

| Requirement | Classic/quorum work queue | Stream |
| --- | --- | --- |
| One worker finishes work and message leaves the queue | Suitable. | Message remains in the log until evicted by retention. |
| Replaying full retained history | Not possible once acked/removed. | Suitable. |
| DLX/per-message TTL/queue-level poison message handling | Familiar mechanisms available. | Streams have retention/offsets, **no equivalent DLX/per-message TTL**. |
| Multiple consumers independently reading the same event | Needs multiple queues/bindings/groups. | Multiple consumers use separate offsets. |
| Exactly-once DB side effects | Requires idempotency/transactions. | **Still requires idempotency/transactions**. |
| Source for backfill/rebuild | Requires separate archive/outbox. | Can use a stream if retention is sufficient. |

**Do not use stream retention to replace a dead-letter queue for poison-message retries** without redesigning error handling. Streams do not have traditional queue-style "nack requeue so another worker picks up the message."

## 14. Automated testing and PASS/FAIL criteria

This section outlines integration tests against a real RabbitMQ broker. Mockito unit tests can check handler logic, but cannot prove that a stream retains messages, resumes offsets, or returns AMQP 1.0 publish dispositions.

### 14.1. Testcontainers test pattern

With Testcontainers RabbitMQ:

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class ReplayIntegrationTest {
    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:4.1-management"))
                    .withExposedPorts(5552);

    // Setup must enable rabbitmq_stream and configure advertised host/port
    // matching the network namespace reachable by the Java Stream Client.
    // Real tests will create the stream and send events with unique eventIds.
}
```

**Network configuration note:** The stream protocol returns node metadata; Testcontainers maps ports randomly, while the broker may advertise `rabbitmq@container` or port `5552` unreachable from the host. Therefore, the skeleton above is **not an immediately runnable test**; you must enable the plugin, expose/map the stream listener properly, configure `stream.advertised_host`/`advertised_port` or appropriate networking aliases, and construct `Environment` only after the container is ready. Do not hardcode host port 5552 assuming Testcontainers mapped it identically.

If you only test AMQP 1.0 queue send/receive, you can use the mapped AMQP port of `RabbitMQContainer` without the stream plugin. For Stream replay tests, it is best to rehearse on Docker Compose/staging with properly configured network metadata, then add Testcontainers integration once networking is solid.

### 14.2. Test matrix

| Test | Input/action | Expected |
| --- | --- | --- |
| Publish confirmed | Append 5 event IDs to the stream. | All publishes receive confirmation, no timeout. |
| Read first | Consume from `first`. | Retrieves all events still within retention. |
| Replay first | Create a new consumer from `first`. | Same event IDs are read again, stream retains records. |
| Offset replay | Start at `offset(2)`. | Starts from the specific offset, not necessarily business sequence #2. |
| Tail live | Start `next`, then publish 5 events. | Receives only new events produced after attaching. |
| Named consumer | Commit DB, store offset, restart with same name. | Resumes from checkpoint with possible slight overlap, no duplicate side effects. |
| Retention | Configure very low threshold on a **new test stream** and append many segments. | Expired data cannot be replayed, consumer lag alerts trigger. |
| AMQP 1.0 publish | Publish to a quorum queue, await disposition. | `ACCEPTED`; message arrives in the queue. |
| AMQP 1.0 consume | Consumer receives, calls `accept()`. | Message is settled; regular queue does not keep accepted messages. |
| AMQP 1.0 stream read | `.stream().offset(FIRST)` on a stream. | Replays history within the retention window. |
| Consumer crash | DB commits before checkpoint or settlement. | Event may be re-read/redelivered, idempotency prevents duplicate side effects. |
| Cross-protocol | AMQP 0-9-1 publish, AMQP 1.0 consume (or vice versa). | Necessary body/headers convert properly; do not assume complex field tables. |

### 14.3. Event-ID-based assertion model

Do not assert solely on Management UI message counts. Example:

```text
Published IDs = {E1, E2, E3, E4, E5}
First read    = {E1, E2, E3, E4, E5}
Replay read   = {E1, E2, E3, E4, E5}
New projection: each E1..E5 is applied exactly 1 time
Stream log: data remains available within the retention window
```

When a consumer fails between DB commit and offset checkpoint, the event read count may be **greater than 1**, but the valid side-effect count must **equal 1** for each event ID.

## 15. Troubleshooting: why won't streams or AMQP 1.0 work?

| Symptom | Possible cause | Check / resolution |
| --- | --- | --- |
| Stream client cannot connect to port 5552 | Plugin disabled, firewall, wrong listener or port mapping. | `rabbitmq-plugins list -e`, `rabbitmq-diagnostics listeners`, container logs. |
| Stream client connects initially then fails | `advertised_host/port` returns an unreachable node address. | Inspect metadata discovery and addresses in Docker/K8s/cluster. |
| `PRECONDITION_FAILED` when creating stream | Queue with same name already exists as classic/quorum or with different args. | Check `type`/arguments; never delete/purge production queues blindly. |
| Stream consumer prints nothing | Default offset is `next`, stream has no new events yet. | Use `first()` for replay; run producer or inspect stored offset. |
| Set `first` yet still resumes at tail | Named consumer already stored a prior offset. | Use a non-tracking replay consumer or a distinct name; do not reset production checkpoints. |
| Receives only partial history | Retention deleted old segments or timestamp/offset is too far back. | Check max-age, max-length-bytes, oldest offset, backups/archives. |
| Offsets do not increment uniformly | Offset tracking records and internal stream data make offsets non-contiguous. | Track business event ID/sequence, do not assume offset n = nth message. |
| Broker uses large disk space | Retention not configured or stream/segment size is large. | Configure age/bytes policy, capacity planning, and disk alerts. |
| AMQP 1.0 client gets protocol header error | RabbitMQ 3.x/old plugin, wrong endpoint, proxy blocking AMQP 1.0. | Use native RabbitMQ 4.x, correct port, and SASL. |
| AMQP 1.0 cannot authenticate | Wrong vhost/user/password, incompatible SASL mechanism. | Check URI, `%2F` for vhost `/`, auth backend/TLS. |
| AMQP 1.0 publish not ACCEPTED | Unroutable, missing target, write permissions, or resource limits. | Inspect `RELEASED/REJECTED`, target v2 address/permissions. |
| AMQP 1.0 consumer stalls after a while | Messages not settled, credits exhausted. | Call `accept/requeue/discard` appropriately after processing. |
| Using `RabbitTemplate` shows no AMQP 1.0 | Spring `RabbitTemplate` is AMQP 0-9-1. | Use the separate AMQP 1.0 Java client or Stream module for the stream protocol. |
| `@RabbitListener` stream ignores concurrency | Stream factory supports a subset of annotation attributes. | Use Stream container APIs and super streams if partitioning is needed. |
| Replay produces double payments/emails | Handler re-executes non-idempotent side effects. | Use projection isolation, unique event IDs, never replay uncontrolled side effects. |

### 15.1. Quick diagnostic commands

```bash
docker logs --tail 100 rabbitmq-stream-lab

docker exec rabbitmq-stream-lab rabbitmq-diagnostics listeners
docker exec rabbitmq-stream-lab rabbitmq-plugins list -e
docker exec rabbitmq-stream-lab rabbitmqctl list_queues -p / \
  name type durable messages consumers arguments
```

In production deployments, do not spam CLI commands instead of metrics. Collect Prometheus metrics from RabbitMQ along with application metrics/observations using low-cardinality labels; avoid using `eventId` as a metric label. With AMQP 1.0, note that Management UI message rates may have display limitations compared to AMQP 0-9-1 in some versions; cross-check appropriate broker/client metrics.

## 16. Operations checklist before enabling replay in production

1. Confirm **broker version**, stream plugin/port or native AMQP 1.0, client dependencies, and interoperability matrix.
2. Confirm the stream has **type=stream**, avoiding naming collisions with classic/quorum queues and never attempting in-place type changes.
3. Size retention for the **required replay window**; estimate disk/segments, monitor lag, and alert before consumers fall behind retention.
4. Use event IDs/aggregate versions; build projections in an isolated target without triggering unintended side effects.
5. If using offset tracking, choose manual/automatic strategy deliberately and ensure **DB commit happens before storing the offset**.
6. If using an AMQP 1.0 publisher, handle all outcomes and **UNKNOWN timeouts**, never equating `ACCEPTED` with consumer success.
7. Test cross-protocol conversion of payloads/headers and schema versions.
8. Add a kill switch, rate limit, and bounded offset/time window when running backfills.
9. Prepare rollback: do not drop the old projection before reconciliation; do not reset the production consumer checkpoint.
10. Run fault-injection tests: disconnects, client restarts, retention expiration, and poison events, verifying idempotency.

### Lab worksheet template

```text
LAB ID: SPRING-AMQP-STREAM-REPLAY
RabbitMQ version: ...
Stream plugin: enabled / not enabled
Stream name: ...
Client versions:
  com.rabbitmq:stream-client = ...
  com.rabbitmq.client:amqp-client (AMQP 1.0) = ...

Published event IDs: ...
Confirm outcomes: ...
Replay first IDs: ...
Replay offset N IDs: ...
Replay next IDs: ...
Named consumer stored checkpoint: ...
Restart and resume first offset: ...
Retention and oldest available data: ...
AMQP 1.0 ACCEPTED/RELEASED/REJECTED: ...
Business duplicate side effects: ...
Troubleshooting evidence: ...
PASS / FAIL / NEXT ACTION: ...
```

## 17. Extended exercises

### Exercise 1 — Replaying a single projection version accurately

Publish 20 `OrderChanged` events with distinct `eventId` and `orderVersion` values; build projection v2 from `first`. Then replay a second time into the same DB and prove that the unique event marker causes each event to be applied exactly once.

### Exercise 2 — Resuming across a failure window

Have the consumer process 12 messages and then crash after DB commit but before the final `storeOffset`. Restart with the same consumer name; record which events are re-read and verify idempotency. Explain why the final checkpoint is not automatically atomic with the DB transaction.

### Exercise 3 — Retention shorter than outage duration

Configure short retention on a **new test stream** and stop the consumer long enough for old segments to be evicted. After resuming, verify that a data gap occurred. Propose solutions: increase retention/capacity, archive, or backfill from an authoritative source.

### Exercise 4 — AMQP 1.0 and AMQP 0-9-1 on the same broker

Use `RabbitTemplate` to publish JSON with an event ID to an exchange/binding into a quorum queue; use the Java AMQP 1.0 consumer to read via `.queue(name)` and call `accept()` after processing. Then reverse directions: AMQP 1.0 publisher to exchange, AMQP 0-9-1 `@RabbitListener` consuming. Verify which headers/content types actually pass through rather than assuming all AMQP table types are preserved.

### Exercise 5 — One stream, two independent groups

Run two consumers with distinct names and separate offset tracking. Start group A from `first` and group B from `next`, then append 10 messages. Compare the number of messages received by each group; prove that group A reading does not delete the log for group B.

## 18. Self-assessment questions

1. Why don't Spring AMQP's `RabbitTemplate` and `@RabbitListener` automatically switch to AMQP 1.0 when the broker is upgraded to RabbitMQ 4.x?
2. What minimum broker version, plugin, and default port does RabbitMQ Streams require?
3. Which version introduced native AMQP 1.0 in RabbitMQ, and which port does it use by default?
4. Which two protocols correspond to the two Maven artifacts named `amqp-client` with different `groupId`s?
5. Why does reading from `first` twice still return the same data in a stream?
6. How do `last()` and `next()` differ?
7. Why should `OffsetSpecification.offset(42)` not be interpreted as the 43rd business message?
8. When a named consumer has already saved an offset, does configuring `first` on the next run force a full replay?
9. Does `storeOffset()` delete a message from a stream like `basicAck` on a quorum queue?
10. Why must the DB commit happen before storing the offset?
11. If the connection drops after DB commit but before the offset checkpoint, how do you prevent duplicate side effects?
12. Why might a timestamp offset return messages earlier than the requested timestamp?
13. Does retention allow recovering messages already removed by segment deletion?
14. Does `Publisher.Status.ACCEPTED` in AMQP 1.0 mean the consumer has finished processing?
15. Which settlement methods does the AMQP 1.0 Java client use instead of `basicAck`, `basicNack`, and `basicReject`?
16. Can an AMQP 1.0 consumer reading a regular quorum queue replay accepted messages? When can AMQP 1.0 replay?
17. Why can stream protocol metadata discovery fail under Docker port mapping even when TCP 5552 is reachable?
18. In Spring's `StreamRabbitListenerContainerFactory`, does the `concurrency` attribute on `@RabbitListener` behave the same as in a Simple container?
19. When should you create a separate projection DB rather than replaying directly into a serving table?
20. Why shouldn't the Management UI message count be used to reconcile exact business event counts in a stream?

**Answer key:** (1) Spring `RabbitTemplate` still uses AMQP 0-9-1; (2) RabbitMQ 3.9+, `rabbitmq_stream`, 5552; (3) RabbitMQ 4.0+, 5672; (4) `com.rabbitmq:amqp-client` is 0-9-1, `com.rabbitmq.client:amqp-client` is 1.0; (5) append-only streams keep records according to retention; (6) `last` starts from the last chunk, `next` only new records; (7) offsets have gaps/housekeeping records; (8) no, the stored offset can take precedence; (9) no; (10) checkpointing before commit can lose business progress; (11) unique event IDs/idempotency; (12) timestamps are tracked per chunk; (13) no, another data source is needed; (14) no; (15) `accept/requeue/discard`; (16) no on work queues, yes on streams with offset options; (17) the broker advertises an unreachable hostname/port; (18) no; (19) to avoid overwriting/duplicate side effects and retain rollback capability; (20) tracking records can affect UI metrics and do not represent individual business events one-to-one.

## 19. Summary

In this **SPRING_AMQP capstone hands-on lab**, clearly distinguish three layers:

1. **RabbitMQ Streams** is an **append-only log** structure allowing consumers to replay from an offset or timestamp within retention limits. It is the right choice for rebuilding projections, auditing, or processing historical events.
2. **RabbitMQ Stream Java Client** uses a dedicated protocol (port 5552, `rabbitmq_stream` plugin) with producer confirms, offset specifications, and server-side offset tracking. **Replaying** from `first`/`offset(n)` does not remove messages from the stream.
3. **AMQP 1.0 Java Client** is a different protocol/client, native on RabbitMQ **4.0+** via port 5672. It provides publish outcomes, consumer settlements, and can read a **stream queue** with offset options, but it does not give classic/quorum work queues replay capability.

When integrating with Spring, `spring-rabbit-stream` provides `RabbitStreamTemplate`, `StreamAdmin`, and `StreamRabbitListenerContainerFactory`; traditional `RabbitTemplate` continues serving AMQP 0-9-1. Regardless of protocol, **publisher confirm does not equal consumer business success**, and offset checkpoints do not commit atomically with DB transactions. Idempotency, retention sizing, version testing, and event-ID reconciliation are what make replay truly safe.

## References

- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams): stream queue, offset, replay, retention, limits vs. classic/quorum.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): enabling `rabbitmq_stream`, port 5552, advertised host/port, metadata discovery.
- [RabbitMQ — Java Stream Tutorial 1](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream): Environment, StreamCreator, Producer, Consumer from first.
- [RabbitMQ — Java Stream Tutorial 2: Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream): `first`/`offset`/`next`, named consumers, manual tracking, and resume.
- [RabbitMQ — Stream Java Client Reference](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): stream publisher/consumer API, offset tracking, retention, and recovery.
- [RabbitMQ — AMQP 1.0](https://www.rabbitmq.com/docs/amqp): native since 4.0, v2 addresses, SASL, inter-protocol conversion, and limitations.
- [RabbitMQ — AMQP 1.0 Client Libraries](https://www.rabbitmq.com/client-libraries/amqp-client-libraries): `Publisher.Status`, consumer `accept/requeue/discard`, stream offset options.
- [RabbitMQ — AMQP 1.0 Java Client Reference](https://rabbitmq.github.io/rabbitmq-amqp-java-client/stable/htmlsingle/): `AmqpEnvironmentBuilder`, connections, producers, consumers.
- [RabbitMQ — Java AMQP 1.0 Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java-amqp10): native Java client setup, publish outcome, and consumer settlement.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `spring-rabbit-stream`, `RabbitStreamTemplate`, `StreamAdmin`, `StreamListenerContainer`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing publisher confirms and consumer acknowledgements.

