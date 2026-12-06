# Building a Historical Replay Pipeline with RabbitMQ Streams

Suppose an order service emits events `CREATED → PAID → PACKED → SHIPPED`, and the analytics team later wants to rebuild order states **from the beginning of history** to repair a broken projection. With regular work queues, a successful consumer ACK removes the message from the queue, leaving no history to replay on demand. **RabbitMQ Streams** solves a different problem: recording events in a durable **append-only log** that lets multiple consumers read independently and replay from an **offset** or point in time within the data still kept by retention.

This is an **Integrated Hands-On Practice** in module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. We will build a stream, publish business events over the RabbitMQ **Stream protocol**, read from the beginning, read by offset/timestamp, tail new arrivals, store checkpoints to resume after restarts, and construct a Java **order-state projection**. It also ties together exchanges/queues, publisher confirmations, ACK/offset tracking, retries, idempotency, retention, replication, security, and cluster operations.

> **Key reminder:** Reading a RabbitMQ Stream **does not delete messages**. Nevertheless, data can still disappear due to **retention**, stream deletion, or storage/cluster failures. Broker-stored offsets represent **read progress**, not a replacement for transactional business-state commits. Replaying the same event multiple times requires an **idempotent projection**.

## 1. Learning Outcomes and Lab Scope

After completing this lab, you should independently verify:

1. Running RabbitMQ with `rabbitmq_stream` and `rabbitmq_stream_management` enabled, listening on stream TCP port `5552`.
2. Creating stream `history.orders.v1` with age and size retention while understanding the limits of each setting.
3. Publishing a sequence of events with stable `eventId`s, monotonically increasing publishing IDs, and **awaiting broker confirmations**.
4. Replaying the exact same events across two independent consumer passes without draining the stream empty.
5. Explaining `first`, `last`, `next`, `offset(n)`, and `timestamp(t)`.
6. Using a **named consumer + manual offset tracking** to resume across program restarts.
7. Distinguishing stream offsets, publishing IDs, business event IDs, and application-embedded payload timestamps.
8. Building an `orderId → status` projection and handling replays/duplicates without causing double side effects.
9. Inspecting stream status, retained data, consumer progress, disk/connections, and monitoring consumer lag.
10. Documenting test cases, expected outputs, troubleshooting steps, safe cleanup, and pass/fail gates.

**Scope:** Single-node Docker RabbitMQ to demonstrate APIs, retention, and replay—not a three-node HA failover test. Production extensions for quorum replicas, TLS, vhosts, monitoring, super streams, and database projections are called out explicitly.

## 2. From Work Queues to Streams: Different Message Lifecycles

```mermaid
flowchart LR
  P["Order service\nEvent publisher"] --> S["Stream history.orders.v1\nappend-only log"]
  S --> A["Consumer analytics\nfirst → full replay"]
  S --> B["Consumer projection\ncheckpoint → resume"]
  S --> C["Audit consumer\ntimestamp → time window"]
  S --> D["Live consumer\nnext → tail new records"]
  R["Age/size retention\ndeletes old segments"] -.-> S
```

| Aspect | Classic/quorum **work queue** | RabbitMQ **stream** |
|---|---|---|
| Common purpose | Work distribution, ACK to complete | Event history storage, replay, projections |
| After consumer processes | ACK settles delivery and removes message | Reading **never deletes** messages |
| Read position | Ready/Unacked, consumer prefetch | Offset inside an append-only log |
| Multiple consumer groups | Compete on one queue or create separate queues | Multiple independent subscriptions on one stream |
| Independent progress | Consumer ACK/delivery tag | Consumer name + stored offset or external checkpoint |
| Data deletion | ACK/TTL/DLX/overflow/queue deletion | Age/byte/segment retention, stream deletion |
| Durability | Depends on queue/message type | Streams are always persistent structures |
| Replication | Quorum queue uses Raft majority; classic does not replicate | Stream uses leader/replicas across cluster nodes |
| Retry/DLQ | Work queues support NACK/DLX/requeue | Native streams **lack work-queue DLX/ACK semantics** |
| Ordering | Per-queue/delivery under constraints | Offset order **per stream/partition** |

**RabbitMQ Streams are not simply RabbitMQ queues with long TTL.** Even though an AMQP queue can be declared with `x-queue-type=stream` and bound to an exchange, this lab deliberately uses the **dedicated RabbitMQ Stream protocol** and Java Stream Client. That unlocks offset tracking, named-producer deduplication, replay, and stream-native consumer flow control.

## 3. Four Identifiers You Must Not Mix Up

```mermaid
flowchart TB
  B["Order event\nEVT-0007, ORD-100, SHIPPED"] --> ID["Business eventId\nlogical event identity"]
  B --> PID["Publishing ID = 6\nper-producer publish dedup"]
  B --> OFF["Stream offset ≈ 6\nposition in log; not always contiguous"]
  OFF --> CK["Consumer checkpoint\nlast processed read position"]
```

| Value | Assigned by | Uniqueness scope | Used for |
|---|---|---|---|
| `eventId` | Business application | Domain-wide per contract | Idempotent processing / reconciliation |
| `publishingId` | Stream producer | **One named producer on one stream** | Broker-side publisher deduplication |
| `offset` | Stream broker | **One stream/partition** | Reading from a specific position |
| Stored offset | Consumer application | `stream + consumer name` | Resuming from prior run |
| Event timestamp | App (or broker arrival time) | UTC timestamp | Time-window queries, audit—not exact offsets |

**Important:** Stream offsets are **not guaranteed to be contiguous**, because the log also stores offset-tracking entries and other internal records. Never treat `offset + 1` as "next business message sequence" or use `offset % 100` to count exactly 100 messages. Clients resolve valid positions automatically when subscribing by offset.

## 4. Designing the Order History Stream

We model a **single stream** for learning, populated with synthetic events:

| publishing ID | eventId | orderId | action | amount |
|---:|---|---|---|---:|
| 0 | EVT-001 | ORD-100 | CREATED | 120 |
| 1 | EVT-002 | ORD-100 | PAID | 120 |
| 2 | EVT-003 | ORD-101 | CREATED | 80 |
| 3 | EVT-004 | ORD-101 | CANCELLED | 80 |
| 4 | EVT-005 | ORD-100 | PACKED | 120 |
| 5 | EVT-006 | ORD-102 | CREATED | 200 |
| 6 | EVT-007 | ORD-100 | SHIPPED | 120 |
| 7 | EVT-008 | ORD-102 | PAID | 200 |
| 8 | EVT-009 | ORD-102 | PACKED | 200 |
| 9 | EVT-010 | ORD-103 | CREATED | 50 |
| 10 | EVT-011 | ORD-103 | PAID | 50 |
| 11 | EVT-012 | ORD-102 | SHIPPED | 200 |

Later, we append four extra events at publishing IDs 12–15:

| publishing ID | eventId | orderId | action | amount |
|---:|---|---|---|---:|
| 12 | EVT-013 | ORD-104 | CREATED | 30 |
| 13 | EVT-014 | ORD-104 | PAID | 30 |
| 14 | EVT-015 | ORD-105 | CREATED | 99 |
| 15 | EVT-016 | ORD-105 | CANCELLED | 99 |

The lab's **message body** is UTF-8 formatted as `eventId|orderId|action|amount`, trivial to read from CLI/Java. This is **not** a production schema: real systems need JSON/Avro/Protobuf, `schemaVersion`, correlation/causation IDs, producer timestamps, domain validation, retention/privacy rules, and idempotency.

Rebuild output from the first 12 events:

```text
ORD-100 => SHIPPED, amount 120
ORD-101 => CANCELLED, amount 80
ORD-102 => SHIPPED, amount 200
ORD-103 => PAID, amount 50
```

The projection tracks only each order's latest status, ignoring inventory/payment side effects. Real domains must validate state transitions and avoid re-triggering charges or emails during replay.

## 5. Environment and Safety Preconditions

| Component | Recommended lab setting | Why |
|---|---|---|
| Docker | Docker Engine running with ≥ 2 GiB free RAM | Single disposable RabbitMQ broker |
| RabbitMQ | `rabbitmq:4-management` image | Management UI + Streams plugins included |
| Java | JDK 21 (JDK 17 also supported by client) | Stable Stream Client support |
| Maven | Maven 3.9+ or learner-provided wrapper | Build **outside the lesson repository** |
| RabbitMQ Stream Java Client | `com.rabbitmq:stream-client:1.13.1` | Verified dependency matching stable docs |
| Stream port | `127.0.0.1:5552` | Dedicated Stream protocol port |
| Management port | `127.0.0.1:15672` | Inspect queues/streams and connections |
| AMQP 0-9-1 port | `127.0.0.1:5672` | Optional comparison / AMQP declarations |
| Data | Dedicated Docker named volume `rmq-history-lab-data` | Preserves logs across restarts |
| Credentials | `history_lab / history_lab_local_only` | Strictly localhost lab use |

**Never run experiments against shared or production RabbitMQ brokers.** The image tag omits patch pins; enterprise deployments must use reviewed image digests and Stream Client versions, TLS, secrets management, RBAC, and network isolation. Avoid `guest/guest` for container/remote hosts since RabbitMQ restricts `guest` to loopback by default.

### Step Sequence

```mermaid
flowchart TD
  A["Run RabbitMQ Docker\nenable stream plugins"] --> B["Create stream with retention"]
  B --> C["Seed 12 events\nawait publish confirmations"]
  C --> D["Replay first → projection"]
  D --> E["Replay offset / last / timestamp"]
  E --> F["Tail next + append events"]
  F --> G["Named consumer checkpoint\nresume 5 + 7"]
  G --> H["Restart RabbitMQ, verify data"]
  H --> I["Diagnose retention/offset gaps\nclean up lab"]
```

## 6. Starting RabbitMQ Docker Properly

Official RabbitMQ documentation emphasizes **`advertised_host`**. The Stream Client connects on port 5552, fetches leader/replica metadata from the broker, and opens connections directly to the host advertised by the broker. If the Docker container advertises an internal hostname that Java running on the host **cannot resolve**, the initial connection succeeds while Producer/Consumer creation hangs or fails.

### 6.1. Launch the Broker and Dedicated Volume

On a POSIX shell (Linux/macOS/WSL):

```bash
docker volume create rmq-history-lab-data

docker run -d --rm \
  --name rmq-history-lab \
  --hostname rmq-history-lab \
  -p 127.0.0.1:5552:5552 \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_NODENAME=rabbit@rmq-history-lab \
  -e RABBITMQ_DEFAULT_USER=history_lab \
  -e RABBITMQ_DEFAULT_PASS=history_lab_local_only \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  -v rmq-history-lab-data:/var/lib/rabbitmq \
  rabbitmq:4-management
```

Host ports bind strictly to **loopback `127.0.0.1`**. In Windows PowerShell, put each command on one line or use PowerShell's backtick line continuation—never paste bash `\` continuations into PowerShell.

**Crucial detail:** Choosing a fixed `--hostname` and `RABBITMQ_NODENAME` ensures later restarts keep matching the data directory and Erlang node identity. Never rename the node while reattaching an existing volume and expect streams to keep working automatically.

### 6.2. Enable Stream Plugins and Verify

```bash
docker exec rmq-history-lab \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management

docker exec rmq-history-lab \
  rabbitmq-plugins list -e

docker exec rmq-history-lab \
  rabbitmq-diagnostics listeners

docker exec rmq-history-lab \
  rabbitmq-diagnostics alarms
```

Look for stream port `5552` and HTTP management port `15672` in listeners. Open the UI at `http://127.0.0.1:15672` using the lab credentials. `rabbitmq_stream_management` adds stream-specific management APIs/metrics, while `rabbitmq_stream` powers the Stream protocol itself.

**Do not use** `com.rabbitmq.client.ConnectionFactory` (the AMQP 0-9-1 Java Client) for the `Environment/Producer/Consumer` APIs below—they are **two separate protocols and libraries**. Streams can be declared as `x-queue-type=stream` over AMQP, whereas this program speaks the native Stream protocol directly.

### 6.3. Verify Users and Vhosts

```bash
docker exec rmq-history-lab rabbitmqctl list_users
docker exec rmq-history-lab rabbitmqctl list_vhosts
docker exec rmq-history-lab rabbitmqctl list_permissions -p /
```

On a **brand-new** volume, `RABBITMQ_DEFAULT_USER/PASS` create the account at database initialization. When reusing an existing named volume, they **do not reset credentials inside an existing database**. If login fails due to an older volume, create a **fresh lab volume with a new name** rather than wiping an unfamiliar volume.

## 7. Setting Up the Java Stream Client Project Outside the Lesson Repo

Create this layout **in your own separate lab workspace**, without modifying files under `learning-platform-data`:

```text
rabbitmq-stream-history-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── example/
                └── streams/
                    └── HistoryStreamLab.java
```

### 7.1. Maven `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.streams</groupId>
  <artifactId>rabbitmq-stream-history-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>stream-client</artifactId>
      <version>1.13.1</version>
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

Version `1.13.1` is a **lab reference point**, not a permanent production mandate. In production, select the latest supported release, pin Maven dependencies, and review security advisories. The Stream Java Client lives under `com.rabbitmq.stream`—do **not** substitute `spring-boot-starter-amqp` as a Stream Client API.

**JDK note:** `pom.xml` specifies `maven.compiler.release=21`; if your machine only has JDK 17, change it to `17` before compiling since Stream Client 1.x supports JDK 17. Do not run Java 17 against a POM requiring release 21 and blame RabbitMQ for `release version 21 not supported`.

### 7.2. Java Environment Variables

```bash
java --version
mvn --version

export RABBITMQ_STREAM_HOST=localhost
export RABBITMQ_STREAM_PORT=5552
export RABBITMQ_USERNAME=history_lab
export RABBITMQ_PASSWORD=history_lab_local_only
```

Set environment variables only in your local terminal/IDE session; never commit passwords. The lab exposes plaintext TCP strictly on loopback; production uses a TLS-enabled stream listener (commonly port 5551), hostname verification, and least-privilege credentials.

## 8. Complete Java Program: `HistoryStreamLab.java`

The program supports six modes:

| Mode | Command | Effect |
|---|---|---|
| `init` | `init` | Create stream with retention if absent |
| `seed` | `seed` | Append first 12 events with publishing IDs 0–11 |
| `append` | `append` | Append 4 additional events, IDs 12–15 |
| `replay` | `replay first 12` | Read from chosen position without storing checkpoints |
| `tail` | `tail 4` | Receive only events published **after** subscribing |
| `resume` | `resume 5` | Named consumer storing processed offset for subsequent runs |

All modes target the same **stream name** `history.orders.v1`. The lab uses a fixed producer name and **increasing publishing IDs** to demonstrate broker-side dedup. **Run only one publisher instance using that name at a time**; never run `append` before `seed`, because publishing IDs 12–15 would cause IDs 0–11 afterward to be filtered as stale duplicates by the broker.

### Full Source Code

Save the following as `src/main/java/example/streams/HistoryStreamLab.java` **inside your separate lab directory**:

```java
package example.streams;

import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerBuilder;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

/**
 * RabbitMQ Streams replay lab.
 * Java 21, com.rabbitmq:stream-client:1.13.1.
 * Synthetic events only; NOT a production outbox or projection store.
 */
public final class HistoryStreamLab {
    private static final String STREAM = "history.orders.v1";
    private static final String PRODUCER_NAME = "history-lab-publisher";
    private static final String CONSUMER_NAME = "history-lab-resumer";
    private static final Duration READ_TIMEOUT = Duration.ofSeconds(25);

    private record OrderEvent(
            String eventId, String orderId, String action, int amount) {
        String encode() {
            return eventId + "|" + orderId + "|" + action + "|" + amount;
        }

        static OrderEvent decode(byte[] bytes) {
            String line = new String(bytes, StandardCharsets.UTF_8);
            String[] parts = line.split("\\|", -1);
            if (parts.length != 4) {
                throw new IllegalArgumentException(
                        "Unexpected message schema: " + line);
            }
            return new OrderEvent(
                    parts[0], parts[1], parts[2],
                    Integer.parseInt(parts[3]));
        }
    }

    private static final List<OrderEvent> SEED = List.of(
            new OrderEvent("EVT-001", "ORD-100", "CREATED", 120),
            new OrderEvent("EVT-002", "ORD-100", "PAID", 120),
            new OrderEvent("EVT-003", "ORD-101", "CREATED", 80),
            new OrderEvent("EVT-004", "ORD-101", "CANCELLED", 80),
            new OrderEvent("EVT-005", "ORD-100", "PACKED", 120),
            new OrderEvent("EVT-006", "ORD-102", "CREATED", 200),
            new OrderEvent("EVT-007", "ORD-100", "SHIPPED", 120),
            new OrderEvent("EVT-008", "ORD-102", "PAID", 200),
            new OrderEvent("EVT-009", "ORD-102", "PACKED", 200),
            new OrderEvent("EVT-010", "ORD-103", "CREATED", 50),
            new OrderEvent("EVT-011", "ORD-103", "PAID", 50),
            new OrderEvent("EVT-012", "ORD-102", "SHIPPED", 200)
    );

    private static final List<OrderEvent> EXTRA = List.of(
            new OrderEvent("EVT-013", "ORD-104", "CREATED", 30),
            new OrderEvent("EVT-014", "ORD-104", "PAID", 30),
            new OrderEvent("EVT-015", "ORD-105", "CREATED", 99),
            new OrderEvent("EVT-016", "ORD-105", "CANCELLED", 99)
    );

    private static Environment environment() {
        String host = System.getenv().getOrDefault(
                "RABBITMQ_STREAM_HOST", "localhost");
        int port = Integer.parseInt(System.getenv().getOrDefault(
                "RABBITMQ_STREAM_PORT", "5552"));
        String user = System.getenv("RABBITMQ_USERNAME");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                    "Set RABBITMQ_USERNAME and RABBITMQ_PASSWORD");
        }
        return Environment.builder()
                .host(host)
                .port(port)
                .username(user)
                .password(pass)
                .build();
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }
        try (Environment env = environment()) {
            switch (args[0]) {
                case "init" -> init(env);
                case "seed" -> publish(env, SEED, 0);
                case "append" -> publish(env, EXTRA, 12);
                case "replay" -> {
                    if (args.length != 3) {
                        throw new IllegalArgumentException(
                                "replay requires <start> <count>");
                    }
                    OffsetSpecification start = parseStart(args[1]);
                    read(env, start, parseCount(args[2]), false);
                }
                case "tail" -> {
                    if (args.length != 2) {
                        throw new IllegalArgumentException(
                                "tail requires <count>");
                    }
                    read(env, OffsetSpecification.next(),
                            parseCount(args[1]), false);
                }
                case "resume" -> {
                    if (args.length != 2) {
                        throw new IllegalArgumentException(
                                "resume requires <count>");
                    }
                    read(env, OffsetSpecification.first(),
                            parseCount(args[1]), true);
                }
                default -> usage();
            }
        }
    }

    private static void usage() {
        System.out.println("Usage:");
        System.out.println("  init");
        System.out.println("  seed | append");
        System.out.println("  replay first|last|next|offset:N|time:ISO_UTC N");
        System.out.println("  tail N");
        System.out.println("  resume N");
    }

    private static int parseCount(String arg) {
        int count = Integer.parseInt(arg);
        if (count < 1 || count > 100_000) {
            throw new IllegalArgumentException(
                    "count must be between 1 and 100000");
        }
        return count;
    }

    private static OffsetSpecification parseStart(String arg) {
        if ("first".equals(arg)) {
            return OffsetSpecification.first();
        }
        if ("last".equals(arg)) {
            return OffsetSpecification.last();
        }
        if ("next".equals(arg)) {
            return OffsetSpecification.next();
        }
        if (arg.startsWith("offset:")) {
            long value = Long.parseLong(arg.substring("offset:".length()));
            if (value < 0) {
                throw new IllegalArgumentException("offset >= 0 required");
            }
            return OffsetSpecification.offset(value);
        }
        if (arg.startsWith("time:")) {
            Instant time = Instant.parse(arg.substring("time:".length()));
            return OffsetSpecification.timestamp(time.toEpochMilli());
        }
        throw new IllegalArgumentException(
                "start = first|last|next|offset:N|time:ISO_UTC");
    }

    private static void init(Environment env) {
        if (env.streamExists(STREAM)) {
            System.out.println(
                    "Stream already exists: " + STREAM
                    + " (retention not overwritten)");
            return;
        }
        env.streamCreator()
                .stream(STREAM)
                .maxAge(Duration.ofDays(7))
                .maxLengthBytes(ByteCapacity.MB(128))
                .maxSegmentSizeBytes(ByteCapacity.MB(16))
                .create();
        System.out.println("Created " + STREAM);
        System.out.println(
                "Retention: 7d / 128MB; segment target: 16MB");
    }

    private static void publish(
            Environment env, List<OrderEvent> events, long firstId)
            throws InterruptedException {
        if (!env.streamExists(STREAM)) {
            throw new IllegalStateException("Run init first");
        }
        CountDownLatch confirmed = new CountDownLatch(events.size());
        AtomicInteger negatives = new AtomicInteger();

        // Stable named producer + strictly increasing publishing IDs.
        // Only ONE active instance with this name per stream.
        try (Producer producer = env.producerBuilder()
                .stream(STREAM)
                .name(PRODUCER_NAME)
                .maxUnconfirmedMessages(100)
                .confirmTimeout(Duration.ZERO)
                .build()) {
            System.out.println(
                    "Broker last publishing ID before run: "
                    + producer.getLastPublishingId());

            for (int i = 0; i < events.size(); i++) {
                OrderEvent event = events.get(i);
                long publishingId = firstId + i;
                producer.send(
                        producer.messageBuilder()
                                .publishingId(publishingId)
                                .addData(event.encode()
                                        .getBytes(StandardCharsets.UTF_8))
                                .build(),
                        status -> {
                            if (!status.isConfirmed()) {
                                negatives.incrementAndGet();
                                System.err.printf(
                                        "NOT CONFIRMED id=%s code=%d%n",
                                        event.eventId(), status.getCode());
                            }
                            confirmed.countDown();
                        });
            }

            if (!confirmed.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Some publish confirms are UNKNOWN; "
                        + "do not assume messages were lost");
            }
            if (negatives.get() > 0) {
                throw new IllegalStateException(
                        "Negative confirmations: " + negatives.get());
            }
            System.out.printf(
                    "Confirmed %d publishing attempts, "
                    + "first publishing ID %d%n",
                    events.size(), firstId);
        }
    }

    private static void read(
            Environment env,
            OffsetSpecification start,
            int limit,
            boolean resume)
            throws InterruptedException {
        if (!env.streamExists(STREAM)) {
            throw new IllegalStateException("Run init first");
        }
        CountDownLatch done = new CountDownLatch(limit);
        AtomicInteger received = new AtomicInteger();
        AtomicLong lastProcessedOffset = new AtomicLong(-1);
        AtomicReference<Exception> failure = new AtomicReference<>();
        Set<String> seenIds = ConcurrentHashMap.newKeySet();
        Map<String, String> orderState = new ConcurrentHashMap<>();

        ConsumerBuilder builder = env.consumerBuilder()
                .stream(STREAM);
        if (resume) {
            // If the named consumer has a broker-stored offset,
            // it overrides first() on a later program invocation.
            builder = builder
                    .name(CONSUMER_NAME)
                    .offset(OffsetSpecification.first())
                    .manualTrackingStrategy()
                    .builder();
        } else {
            // An unnamed consumer has no server-side tracking state,
            // so the requested replay position is always applied.
            builder = builder.offset(start);
        }

        try (Consumer consumer = builder.messageHandler((ctx, message) -> {
            if (received.get() >= limit || failure.get() != null) {
                return;
            }
            try {
                OrderEvent event = OrderEvent.decode(
                        message.getBodyAsBinary());
                // In-memory idempotency is only for this LAB invocation.
                boolean uniqueHere = seenIds.add(event.eventId());
                if (uniqueHere) {
                    orderState.put(event.orderId(),
                            event.action() + ", amount " + event.amount());
                }
                int index = received.incrementAndGet();
                lastProcessedOffset.set(ctx.offset());
                System.out.printf(
                        "received=%d offset=%d eventId=%s order=%s"
                        + " action=%s newInThisRun=%s%n",
                        index, ctx.offset(), event.eventId(),
                        event.orderId(), event.action(), uniqueHere);

                if (resume) {
                    // Only request checkpoint AFTER processing succeeds.
                    ctx.storeOffset();
                }
                done.countDown();
            } catch (Exception error) {
                failure.compareAndSet(null, error);
                System.err.println(
                        "Processing failed, NOT checkpointing: " + error);
            }
        }).build()) {
            System.out.printf(
                    "Mode=%s limit=%d. Waiting for stream deliveries...%n",
                    resume ? "resume" : "replay/tail", limit);

            boolean reachedLimit = done.await(
                    READ_TIMEOUT.toMillis(), TimeUnit.MILLISECONDS);
            if (failure.get() != null) {
                throw new IllegalStateException(
                        "Invalid message or projection failure",
                        failure.get());
            }

            // Explicit final offset store for this short tutorial run;
            // in production coordinate checkpoint with durable DB commit.
            if (resume && lastProcessedOffset.get() >= 0) {
                env.storeOffset(
                        CONSUMER_NAME, STREAM, lastProcessedOffset.get());
                System.out.println(
                        "Requested checkpoint offset="
                        + lastProcessedOffset.get());
            }

            if (!reachedLimit) {
                System.out.println(
                        "Read timed out: received " + received.get()
                        + " of " + limit + " events."
                        + " This is expected with next/last or retention.");
            }
        }

        Map<String, String> sorted = new TreeMap<>(orderState);
        System.out.println(
                "In-memory projection for THIS invocation:");
        sorted.forEach((orderId, state) ->
                System.out.println(orderId + " => " + state));
        System.out.println(
                "Final observed offset=" + lastProcessedOffset.get()
                + " ; events this run=" + received.get());
    }
}
```

### Key Points Explained

1. **Long-lived `Environment`:** The client manages connections, topology, metadata, and recovery. This lab creates an `Environment` per CLI run because each run is a standalone invocation; real services should keep one long-lived instance and close it on shutdown.
2. **`env.streamExists` before creation:** `init` does not alter retention on an existing stream. To adjust retention, apply RabbitMQ policies cleanly rather than deleting/recreating streams holding data.
3. **Named producer:** `history-lab-publisher` plus publishing IDs 0–15 allow the broker to filter duplicate publishes by **highest publishing ID**. Publishing IDs are **not** stream offsets.
4. **Publisher confirmations:** `Producer.send(...)` uses a callback and `CountDownLatch`; timing out is **UNKNOWN**, never proof the event missed the stream. `confirmTimeout(Duration.ZERO)` disables internal callback timeout to support recovery/dedup while the caller enforces its own wait limit.
5. **Unnamed replay:** `replay first ...` omits `name()`, leaving zero broker checkpoints so runs repeat cleanly from the requested position.
6. **Named resume:** `history-lab-resumer` + `manualTrackingStrategy` invokes `ctx.storeOffset()` only after processing succeeds. On subsequent runs, the broker-stored offset overrides `first()` in code.
7. **25-second read timeout:** When reading `next` with no new messages or with fewer retained messages than requested, the program exits cleanly reporting how many were read—this is not a RabbitMQ error.
8. **In-memory projection:** Reflects events seen in **this single invocation**, not persisted across processes. Its goal is proving replay/offset mechanics; production must atomically persist projection state and checkpoints in a database.
9. **No work-queue-style consumer ACK:** Native Stream Clients use offset tracking rather than message-deleting settlement. A consumer can always re-read historical messages already handled by another consumer.
10. **Do not confuse app timestamps with broker arrival time:** When parsing `time:...`, the Java Client passes Unix epoch milliseconds so the broker selects chunks by **broker arrival time**, not any `createdAt` timestamp inside the producer's payload.

### Exact Limitations of the Demo Code

This is an educational program, not production-ready: it lacks DB transactions, schema registries, external offset stores, credential rotation, structured metrics/tracing, error streams/DLQs, partition rebalancing, and ownership leases. Because producer and consumer names are hardcoded, **never run two instances with the same name simultaneously**. Notably, if handling fails on one event while callbacks process later deliveries, checkpointing past the failed offset **skips the broken event on resume**; production workers must halt/quarantine partitions and checkpoint only contiguous processed offsets.

**Concurrency warning:** Consumer callbacks can run concurrently with main logic; the snippet uses concurrent collections, atomic counters, and `CountDownLatch` for demonstration. When per-key ordering or DB side effects matter, design explicit executor/partition ownership and never advance checkpoints past uncommitted messages.

## 9. Step 1 — Create the Stream and Inspect Retention

From inside `rabbitmq-stream-history-lab` containing `pom.xml` and Java source, run:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="init"
```

Expected:

```text
Created history.orders.v1
Retention: 7d / 128MB; segment target: 16MB
```

Run `init` again:

```text
Stream already exists: history.orders.v1 (retention not overwritten)
```

### Inspect Broker State

```bash
docker exec rmq-history-lab \
  rabbitmq-streams stream_status --vhost / history.orders.v1

docker exec rmq-history-lab \
  rabbitmqctl list_queues -p / \
  name type durable messages

docker exec rmq-history-lab \
  rabbitmq-diagnostics alarms
```

In Management UI, find `history.orders.v1` in vhost `/` and verify type `stream`. Do not confuse it with a classic queue of the same name in another vhost.

### Is Retention an Absolute Data Guarantee?

**No.** With `maxAge(7 days)` and `maxLengthBytes(128MB)`, the broker deletes **old closed segments** once retention limits are reached. This defines **how long/how much history stays available**, not a backup and not a wait-for-slow-consumers promise.

| Demo setting | Meaning | What it does NOT guarantee |
|---|---|---|
| `maxAge(Duration.ofDays(7))` | History older than 7d can be pruned | Not guaranteed to retain every message for exactly 168 hours |
| `maxLengthBytes(ByteCapacity.MB(128))` | Target stream size cap | Not a hard exact byte limit |
| `maxSegmentSizeBytes(ByteCapacity.MB(16))` | Splits log into segments; retention drops whole segments | Never deletes individual messages |
| Named consumer checkpoint | Saves read progress | Does not prevent retention from pruning unread segments |
| Replication across multiple nodes | Tolerates member loss under quorum | Never restores data already purged by retention |

Retention evaluates at **segment granularity** when segments roll over. With a couple dozen tiny lab messages, the stream stays inside a **single segment**, so retention will not delete anything to demonstrate age/size eviction. Dedicated retention tests must generate enough data for multiple closed segments or observe long-lived test clusters—**never fill real disks** just to test eviction.

## 10. Step 2 — Publish 12 Historical Events

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="seed"
```

Expected (initial last publishing ID varies with lab state):

```text
Broker last publishing ID before run: -1
Confirmed 12 publishing attempts, first publishing ID 0
```

When a stream/producer is brand new, the broker returns a sentinel such as `-1`; check your client version rather than hardcoding that literal into assertions. After `seed`, the highest publishing ID is typically `11`.

### Publisher Confirms in Stream Client

The code sends asynchronously via `Producer.send(message, confirmationHandler)`. The broker triggers callbacks upon confirmation or failure. `CountDownLatch` keeps the CLI open until **12 publish attempts report outcomes**. That reflects **publisher acceptance**, not consumer reads or ACKs.

**Never strip callbacks out of the lab and call it a reliable publisher.** If the connection drops after the broker wrote the message but before the confirm arrives, the producer outcome is **UNKNOWN**; a named producer + publishing ID filters duplicates on proper retries, while production still needs a durable application outbox.

### Why Name the Producer?

```java
Producer producer = env.producerBuilder()
    .stream("history.orders.v1")
    .name("history-lab-publisher")
    .confirmTimeout(Duration.ZERO)
    .build();

producer.send(
    producer.messageBuilder()
        .publishingId(0L)
        .addData("EVT-001|ORD-100|CREATED|120".getBytes(
            StandardCharsets.UTF_8))
        .build(),
    status -> System.out.println(status.isConfirmed())
);
```

The broker tracks the **highest publishing ID** per `(producer name, stream)`. If a producer resends an ID already accepted, the broker **filters out the duplicate while still confirming**. This works only while **publishing IDs increase strictly** and two live producers do not share one name interleaving IDs. If you send ID 20 first and ID 13 later, ID 13 can be **dropped as a duplicate** even though event 13 was never stored.

### Lab Proof of Deduplication

Run `seed` **a second time** with the same producer name and publishing IDs 0–11:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="seed"
```

Provided the stream was untouched, the producer name matched, and highest ID was already 11, the broker **does not append 12 more events**—it confirms the duplicate attempts while deduplicating storage. Prove this using `replay first 12` and checking event counts/offsets rather than merely seeing "Confirmed 12" twice in CLI output.

**Deduplication limits:** Publishing IDs are producer-specific and the broker keeps only the **high-water mark**, not an infinite set of exact IDs. For cross-producer business deduplication, enforce business `eventId` and an inbox/unique constraint in the consumer.

## 11. Step 3 — Replay All History from the Start

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay first 12"
```

On a fresh lab stream holding 12 seeded events, expect lines for `EVT-001 ... EVT-012` (showing broker-assigned offsets), followed by:

```text
In-memory projection for THIS invocation:
ORD-100 => SHIPPED, amount 120
ORD-101 => CANCELLED, amount 80
ORD-102 => SHIPPED, amount 200
ORD-103 => PAID, amount 50
Final observed offset=<real offset> ; events this run=12
```

**A projection rebuild is complete only when full ordered history remains available.** Once retention prunes older segments, `first` starts at the **earliest retained offset**, unable to reconstruct the full initial state on its own.

### Read a Second Time

Run the exact same command **twice** without republishing. You receive the exact same 12 events because **reading a stream never deletes messages**—a sharp contrast with AMQP work queues, where ACKing removes messages.

### Two Common Replay Patterns

- **Analytics / audit:** re-read the same data into an isolated computation without mutating production business DBs or calling external APIs.
- **Projection rebuild:** construct a new state table from a known snapshot plus subsequent events, or from full retained history, using idempotency/version guards and controlled cutover.

**Never trigger external payment APIs or outbound emails during replays.** Past events already executed their original side effects; replays must target isolated, side-effect-controlled pipelines.

## 12. Step 4 — Starting from a Specific Offset

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay offset:5 5"
```

You will receive **up to 5 events** beginning at or after offset 5, depending on retained data and stored offset-tracking records. On a brand-new stream with no checkpoints, message offsets often start near 0, yet **never hardcode** the assumption that the 6th event is always offset 5.

### Offsets Are Not Business Sequence Numbers

A stream segment might contain:

```text
Message EVT-005  stream offset=4
Tracking entry   occupies an offset internally
Message EVT-006  stream offset=6
Message EVT-007  stream offset=7
```

This diagram merely **illustrates** offset gaps. To build an exact "start reading from EVT-006" workflow, maintain an explicit **`eventId → stream offset` index** or filter by `eventId`/business keys rather than passing a `publishingId` into `OffsetSpecification.offset(...)`.

### When the Offset Was Pruned by Retention

Clients cannot resurrect deleted history. Depending on protocol/version, the broker clamps stale requested offsets forward to the earliest retained point or signals accordingly. Recovery procedure: inspect the earliest available offset, identify the **gap**, and restore from snapshot/backfill/DR—never assume offset 0 remains rewindable forever.

## 13. Step 5 — Distinguishing `first`, `last`, and `next`

| Offset specification | Behavior on non-empty stream | Use case |
|---|---|---|
| `first()` | Starts at the **earliest retained message** | Rebuilds / audits |
| `last()` | Starts at the **last chunk** available (may emit multiple messages) | Inspecting recent tail activity |
| `next()` | **Delivers no past history**; awaits newly published messages after subscribing | Live tailing |
| `offset(n)` | Starts at valid offset `n` (subject to retention bounds) | Resume / reprocess from checkpoint |
| `timestamp(t)` | Starts at chunk approximating broker write timestamp | Time-window replay |

### `last` Does Not Mean "Last Message Only"

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay last 5"
```

Stream records are grouped into **chunks**. `last()` targets the **last chunk**, which can deliver **more than one message**—potentially older than expected. When you need "the exact last 5 events", use an index/offset lookup and business-key filtering; `last()` is only a subscription-start hint.

### `next` Reads Nothing Previously Published

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay next 4"
```

Without a publisher sending **after the subscription opens**, the run waits and exits with `Read timed out ... 0 of 4 events`. That behavior is intentional. Beginners often think the consumer "is broken" because the Java Stream Client defaults to `next()`, **not** `first()`.

## 14. Step 6 — Tailing Live History While Publishers Write

Open **two terminals** inside the same lab folder with matching environment variables.

### Terminal A: Open a Live Subscription

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="tail 4"
```

Wait for `Waiting for stream deliveries...`, confirming the consumer is active. The read timeout is 25 seconds, so **run Terminal B while Terminal A is waiting**.

### Terminal B: Publish 4 New Events

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="append"
```

Terminal A should print `EVT-013` through `EVT-016`, while Terminal B reports 4 confirmed publish attempts. `EVT-001 ... EVT-012` **do not appear** in Terminal A because its subscription started at `next()`.

If `tail` timed out before `append` ran, it will not replay automatically; restart `tail` and publish events **above publishing ID 15**, or run `replay first 16` to see the appended records. **Re-running `append` with the same IDs 12–15 gets deduplicated by the broker** and emits nothing new for `tail`.

### Delivery Guarantees in Live Mode

`next()` keeps zero checkpoints. If the consumer stays down for 10 minutes, events published during those 10 minutes are missed on the next `next()` start. To **never drop events across downtime**, use a **named consumer + offset tracking** or an external checkpoint, never bare `next()` tailing for critical business pipelines.

## 15. Step 7 — Reading History by Timestamp

RabbitMQ selects the starting point using the **broker message arrival timestamp**, tracked at **chunk granularity**. This is **not** any custom timestamp field embedded inside the application payload.

### Record a Time Marker

On a POSIX shell, record UTC time **right before publishing a new batch**:

```bash
MARKER=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
echo "$MARKER"
```

If you haven't run `append` yet, run `append` right after capturing `MARKER`, then execute:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay time:$MARKER 4"
```

If `append` already ran earlier, choose a timestamp matching when those records were written (or spin up a clean lab stream) rather than expecting a brand-new timestamp to match older events.

**Results may exceed the exact four events:** Because the broker seeks to the **chunk** nearest the requested timestamp, deliveries can include records written slightly **before** the marker. For strict reporting windows ("all orders between 14:00:00Z and 14:15:00Z"), applications must **filter explicitly on `eventTime`** (accounting for timezones/clock skew) instead of treating `OffsetSpecification.timestamp(...)` like an exact SQL `WHERE` clause.

### Precision and Ordering Notes

- Broker arrival timestamps help start subscriptions; they do not represent business occurrence time.
- Producer clock skew can cause payload `createdAt` to diverge from broker timestamps.
- Streams preserve log order within each partition, yet concurrent producers can emit **out-of-order `eventTime`** entries.
- If events sharing a business key require strict ordering across shards, enforce stable key-based partition routing / super streams.

## 16. Step 8 — Named Consumer Stores Offsets and Resumes After Exit

`replay` mode always starts from the specified offset. For a **long-lived projection worker** that remembers progress across restarts, RabbitMQ Streams offers **server-side offset tracking**. This requires a **stable consumer `name()`** and calling store-offset (automatically or manually).

### 16.1. First Pass: Process 5 Events

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="resume 5"
```

In a **brand-new lab with no stored offset yet** for `history-lab-resumer`, `.offset(OffsetSpecification.first())` takes effect; the program reads the **first 5 events**, calling `ctx.storeOffset()` after each event succeeds. The trailing `env.storeOffset(CONSUMER_NAME, STREAM, lastProcessedOffset)` ensures the final checkpoint is requested before the CLI exits.

Example:

```text
Mode=resume limit=5. Waiting for stream deliveries...
received=1 offset=0 eventId=EVT-001 order=ORD-100 action=CREATED ...
received=2 offset=1 eventId=EVT-002 order=ORD-100 action=PAID ...
...
received=5 offset=4 eventId=EVT-005 order=ORD-100 action=PACKED ...
Requested checkpoint offset=4
Final observed offset=4 ; events this run=5
```

**Offsets above are illustrative only.** Once tracking entries enter the stream, raw stream offsets can become non-contiguous or differ from the sample; validate **`eventId`s and unique business event counts**.

### 16.2. Second Pass: Resume the Next 7 Events

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="resume 7"
```

Once the checkpoint persisted at the broker, the named consumer receives **EVT-006 ... EVT-012** instead of restarting from `EVT-001`. Notice how source code still specifies `first()`, yet the broker-stored offset for **`(stream, consumer name)`** takes precedence.

If you already ran `resume` against the same Docker named volume earlier, an old checkpoint already exists and output differs. To replay from scratch **without deleting production state**, choose a fresh consumer name for your replay workflow or use unnamed `replay first 12`; never tamper with a live worker's checkpoint.

### 16.3. Third Pass: Consume Only Unread Events

If `append` already wrote `EVT-013 ... EVT-016`, run:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="resume 4"
```

Expect the 4 appended events and an updated checkpoint. If nothing was appended or retention pruned older segments, timing out or seeing fewer than 4 reflects stream state, not a broken consumer.

### 16.4. Manual vs. Automatic Offset Tracking

| Strategy | Java Stream Client API | Pros | Limitations |
|---|---|---|---|
| No tracking | Omit consumer `name()` | Replay freely from first/offset/time | Does not resume across restarts |
| Auto tracking | `name("...").autoTrackingStrategy()...` | Convenient periodic/count storage | External side effects may not stay atomic with checkpoints |
| Manual tracking | `name("...").manualTrackingStrategy()...` + `ctx.storeOffset()` | Store explicitly **after success** | Must avoid advancing checkpoint past failed events |
| External tracking | DB checkpoint + `subscriptionListener` | Atomic with DB projection when designed properly | Higher complexity; must manage re-subscription and ownership |

Auto-tracking snippet:

```java
Consumer consumer = environment.consumerBuilder()
    .stream("history.orders.v1")
    .name("analytics-worker")
    .autoTrackingStrategy()
        .messageCountBeforeStorage(1000)
        .flushInterval(Duration.ofSeconds(5))
    .builder()
    .messageHandler((ctx, msg) -> {
        // Use only when processing semantics tolerate auto tracking.
        inspect(msg);
    })
    .build();
```

`1000` is illustrative; client defaults often store every **10,000 messages** or **5 seconds**. Production should never store an offset on **every single event**, since tracking records are appended into the stream and overly frequent checkpoints cause write amplification. The lab checkpoints frequently only because traffic is tiny and easy to observe.

### 16.5. A Stored Checkpoint Does Not Mean Exactly-Once Processing

```mermaid
sequenceDiagram
  participant S as Stream
  participant W as Worker
  participant DB as Projection DB
  S->>W: EVT-007 offset=8
  W->>DB: UPDATE order status=SHIPPED
  DB-->>W: COMMIT
  Note over W,S: Worker crashes before storeOffset
  W--xS: No new checkpoint stored
  Note over S,W: Next restart redelivers EVT-007
  W->>DB: Idempotent upsert/dedup EVT-007
```

If DB commit succeeds before the broker stores the checkpoint, restarts reprocess the event—making it **at-least-once projection processing**, requiring idempotency. Conversely, storing a checkpoint **before** DB commit risks **permanently skipping uncommitted events** if the DB fails. Always adhere to **process/commit first, checkpoint afterward**.

## 17. Step 9 — Restarting the Broker While Keeping Stream Data

Goal: distinguish **process restarts** from **data deletion** using a persistent Docker named volume.

### 17.1. Pre-Restart Snapshot

```bash
docker exec rmq-history-lab \
  rabbitmq-streams stream_status --vhost / history.orders.v1

docker exec rmq-history-lab \
  rabbitmqctl list_queues -p / name type messages

docker exec rmq-history-lab \
  rabbitmq-diagnostics alarms
```

Record observed `eventId`s, offsets, and last publishing ID from Java output. Gracefully exit any running producer/consumer processes so states stay clean to compare; production requires draining, quorum checks, and backup runbooks.

### 17.2. Stop the Container, Keep the Named Volume

```bash
# Container auto-removes via --rm; volume remains intact.
docker stop rmq-history-lab

# Confirm the named volume still exists.
docker volume inspect rmq-history-lab-data
```

### 17.3. Restart with the **Same Hostname, Nodename, and Volume**

```bash
docker run -d --rm \
  --name rmq-history-lab \
  --hostname rmq-history-lab \
  -p 127.0.0.1:5552:5552 \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_NODENAME=rabbit@rmq-history-lab \
  -e RABBITMQ_DEFAULT_USER=history_lab \
  -e RABBITMQ_DEFAULT_PASS=history_lab_local_only \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  -v rmq-history-lab-data:/var/lib/rabbitmq \
  rabbitmq:4-management

# enabled_plugins may not persist on the data volume in some images,
# so always verify and re-enable plugins on fresh containers.
docker exec rmq-history-lab \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
```

Container startup can take a few seconds; if CLI commands report broker not running, inspect logs/readiness before proceeding. Never mount the same RabbitMQ data directory read-write across multiple running containers.

### 17.4. Verify Retained Data After Restart

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.streams.HistoryStreamLab \
  -Dexec.args="replay first 12"

docker exec rmq-history-lab \
  rabbitmq-streams stream_status --vhost / history.orders.v1
```

The stream and all 12 events remain readable within retention. Running `resume 1` resumes **after the stored checkpoint** rather than resetting to `first()`. If the checkpoint already reached the end, timing out is expected.

**Never treat a single-node Docker restart test as proof of HA.** Restarting survives process shutdown, not disk or host failure without backups/replication. Production clusters need three RabbitMQ nodes across separate failure domains with monitored stream replicas and leaders.

## 18. Retention vs. Consumer Lag: Why History Cannot Replay Forever

Stream retention depends on **segment age and log size**, not whether consumers have finished reading. Suppose:

```text
Stream retention = 7 days / 128 MB
Analytics worker processed through offset 1,000,000
Audit worker paused for 10 days
Broker discarded old closed segments

Audit worker resumes at offset 100,000
→ Earliest retained offset might now be 800,000
→ Events 100,000..799,999 are no longer available in stream
```

Offsets are synthetic; the critical risk is a **checkpoint falling behind the earliest retained offset**. Monitor continuously:

| Quantity | Meaning | Alert when |
|---|---|---|
| Last written offset | Current stream head | Zero ingress when traffic is expected |
| Last processed/stored offset | Consumer progress | Stagnant while stream keeps growing |
| Offset lag | Distance between head and consumer | Unbounded growth |
| Oldest unprocessed event age | Business-time SLA lag | Approaching retention window |
| Earliest retained offset | Oldest available history | Approaching or passing consumer checkpoint |
| Stream disk bytes | Storage consumed | Approaching retention or disk alarms |

**Do not use `latestOffset - consumerOffset` as an exact message count:** gaps and internal tracking entries skew raw differences. Track business SLAs via event timestamps, commit timestamps, and processed counts. With partitioned super streams, measure lag **per partition** instead of adding offsets across partitions.

### Recovering When Needed History Is Gone

1. **Halt cutover** to the incomplete projection and report the data gap explicitly.
2. Check earliest retained offset/timestamp against checkpoints and the last complete snapshot.
3. If a **durable snapshot + event archive/outbox/event store** exists: restore the snapshot, backfill missing ranges, and replay retained tail events.
4. Without a backfill source, **never promise exact state reconstruction**—perform domain reconciliation and document the gap.
5. Expand retention windows/capacity based on RPO and maximum tolerable consumer downtime. Never shrink retention or purge streams "to restart faster".

### Why Are There No Work-Queue-Style Native DLQs?

Native RabbitMQ Streams do not use `basic.ack`/`basic.nack(requeue)` to settle or shunt single messages into a DLX. A broken event stays in the retained log; consumers either **halt at that offset** or publish the bad record to a dedicated **error stream/quarantine topic** (awaiting confirm) before checkpointing past it per policy.

When AMQP-style delayed retries and DLQs are required, split the pipeline: keep history in the stream while a bridge worker feeds work into a quorum work queue with retry/DLX using stable `eventId`s for deduplication. **Never claim RabbitMQ Streams give automatic exactly-once retries simply because offsets exist.**

## 19. From In-Memory Demo to Proper Database Projections

In the demo Java code, `orderState` starts empty on each run, so running `resume 5` followed by `resume 7` **does not build one complete projection on disk**—separate processes don't share in-memory maps. That is not a RabbitMQ bug; it reflects **application state boundaries**. Production replay architectures separate **the input log** from the **projection database**.

### Projection Architecture with External Checkpoints

```mermaid
flowchart LR
  S["Stream history.orders.v1"] --> W["Projection worker\none logical owner"]
  W --> T["DB transaction\ninbox + projection + checkpoint"]
  T --> P["orders_projection"]
  T --> I["projection_inbox\nUNIQUE(eventId)"]
  T --> C["projection_checkpoint\nstream → lastOffset"]
  C -.-> W
  A["Analytics reader\nunnamed from first"] -.-> S
```

**Atomicity rule:** Commit both the **idempotent business state** and the **external checkpoint** inside a single DB transaction. If the worker crashes before commit, the event replays; if it crashes right after commit before acknowledging externally, replay detects the duplicate in the inbox and avoids re-applying side effects.

### 19.1. Suggested SQL Schema (PostgreSQL)

```sql
CREATE TABLE orders_projection (
    order_id TEXT PRIMARY KEY,
    last_status TEXT NOT NULL,
    amount INTEGER NOT NULL,
    last_event_id TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE projection_inbox (
    projection_name TEXT NOT NULL,
    stream_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (projection_name, stream_name, event_id)
);

CREATE TABLE projection_checkpoint (
    projection_name TEXT NOT NULL,
    stream_name TEXT NOT NULL,
    last_processed_offset BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (projection_name, stream_name)
);
```

**Schema disclaimer:** Illustrative model only, not a complete production migration—production requires timezones, `schemaVersion`, optimistic locking, row-level ACLs, archiving, partition migrations, and backup/restore. Avoid storing raw PII casually inside historical logs.

### 19.2. Single-Message Processing Transaction

Conceptual pseudocode, not a runnable stored procedure:

```text
BEGIN DB TRANSACTION:
  1. Lock checkpoint row for (projectionName, streamName).
  2. Validate event schema and business transition rules.
  3. INSERT inbox(eventId) ON CONFLICT DO NOTHING.
  4. If inbox insert succeeded:
       UPSERT orders_projection(orderId, status, amount, eventId).
     Else:
       Skip duplicate business side effect.
  5. Advance projection_checkpoint to this event offset.
     Only if no unprocessed prior event is being skipped.
COMMIT TRANSACTION;

If COMMIT succeeds:
  application can acknowledge progress in its own orchestration.
If any step fails:
  ROLLBACK; do not store a higher checkpoint.
```

**A checkpoint is not a distributed lock.** If two workers share one logical projection, protect ownership and ordering with DB row locks, leases, or fencing tokens. Never start two Stream Client instances with the same `consumer name` expecting the broker to balance competing consumers like an AMQP work queue.

### 19.3. Subscribing from a Database-Stored Checkpoint

Stream Java Client supports `subscriptionListener` to resolve the start position prior to subscribing (and on reconnects). Illustrative API usage:

```java
// db is a learner-implemented transactional projection store.
Consumer projectionConsumer = environment.consumerBuilder()
    .stream("history.orders.v1")
    .subscriptionListener(ctx -> {
        Long lastProcessed = db.loadLastCommittedOffset(
            "orders-projection", "history.orders.v1");
        ctx.offsetSpecification(
            lastProcessed == null
                ? OffsetSpecification.first()
                : OffsetSpecification.offset(lastProcessed + 1));
    })
    .messageHandler((ctx, msg) -> {
        OrderEvent e = decodeAndValidate(msg);
        db.commitEventAndCheckpointAtomically(
            "orders-projection",
            "history.orders.v1",
            ctx.offset(),
            e);
        // No broker offset tracking: DB checkpoint is source of truth.
    })
    .build();
```

This snippet is **illustrative only and does not compile verbatim**—`db`, `OrderEvent`, and `decodeAndValidate` must be written for your project. Client docs mark `subscriptionListener` as experimental; verify compatibility, reconnect behavior, and tests on your exact release. When storing checkpoints in a DB, disable broker offset tracking (`noTrackingStrategy()` if named, or omit the name unless Single Active Consumer requires it).

**Why `lastProcessed + 1`?** The DB records the last committed offset; restarting resumes after it. Even when RabbitMQ offsets have internal gaps, the broker/client advances to the next valid record. What matters is **never skipping uncommitted records**, not treating offsets as consecutive row IDs.

### 19.4. Full Rebuild Using Blue-Green Projections

Instead of truncating the live serving table:

1. Create an independent `orders_projection_v2` table or schema.
2. Record a snapshot/high-watermark offset if a bounded end point is required.
3. Start a **new consumer** from `first()` or the retained snapshot anchor.
4. Apply idempotent events into V2 with V2's own checkpoint.
5. Catch up to the current stream head, validating row counts, hashes, and latest states.
6. Verify V2 read APIs, error rates, and consistency.
7. Shift read traffic to V2 **in a controlled cutover**, keeping V1 briefly for rollback.

If the earliest retained offset has already passed your snapshot anchor, a full stream-only rebuild is impossible—backfill from archival storage first or block cutover.

## 20. Streams, Exchanges, and AMQP Queues: Choosing the Integration Path

A RabbitMQ stream can be declared as `x-queue-type=stream` over AMQP 0-9-1 and bound to exchanges:

```java
// AMQP 0-9-1 Java Client — topology illustration only.
Map<String, Object> args = Map.of(
    "x-queue-type", "stream",
    "x-max-age", "7D",
    "x-max-length-bytes", 134_217_728L);

channel.queueDeclare(
    "history.orders.v1",
    true,  // durable
    false, // non-exclusive
    false, // non-auto-delete
    args);
channel.exchangeDeclare("orders.events", "topic", true);
channel.queueBind(
    "history.orders.v1",
    "orders.events",
    "order.#");
```

**Never run this AMQP declaration against a lab stream whose arguments differ:** mismatched arguments trigger `406 PRECONDITION_FAILED` and close the channel. In this lab, **use only `StreamCreator`** to create the stream. The AMQP snippet illustrates how legacy exchange publishers can route into a stream.

### Which Client Should You Choose?

| Need | Recommendation |
|---|---|
| Work queues, ACK, retry/DLX | AMQP 0-9-1 Java Client or Spring AMQP |
| Offset/time replay, consumer tracking, high-throughput append | Native RabbitMQ Stream Java Client |
| Fan-in from legacy exchange publishers | Bind AMQP stream queue to exchange and publish via routing keys |
| Rebuilding projections from history | Native Stream Client + external DB checkpoint/idempotency |
| Partitioned parallelism with per-key order | Super Stream + deterministic key partitioning |
| End-to-end exactly-once side effects | No broker API provides this alone; design idempotent transactions |

### Spring Boot: Integrating Stream Client as a Dedicated Service Bean

Spring Boot apps can expose `Environment` as a singleton bean and manage `Producer`/`Consumer` with Spring lifecycles, yet **`spring-boot-starter-amqp` and `RabbitTemplate` do not expose native Stream Client APIs directly**. If adopting Spring RabbitMQ Stream integrations, check version-specific compatibility and avoid mixing `@RabbitListener` work-queue semantics with native `MessageHandler.Context#offset`.

Bean lifecycle example:

```java
@Configuration
public class StreamClientConfig {
    @Bean(destroyMethod = "close")
    public Environment streamEnvironment(
            @Value("${app.stream.host:localhost}") String host,
            @Value("${app.stream.port:5552}") int port,
            @Value("${app.stream.username}") String username,
            @Value("${app.stream.password}") String password) {
        return Environment.builder()
            .host(host).port(port)
            .username(username).password(password)
            .build();
    }
}
```

This is a **supplementary integration snippet** requiring `org.springframework.context.annotation.*`, `@Value`, `com.rabbitmq.stream.Environment`, and the matching Spring starter/module dependencies. Do not paste it straight into standalone `HistoryStreamLab` without a Spring context. Inject credentials via a secret manager or Kubernetes Secrets—never hardcode them.

## 21. Observability: Measuring Stream Replay Accurately

### Read-Only RabbitMQ Commands

```bash
docker exec rmq-history-lab \
  rabbitmq-streams stream_status --vhost / history.orders.v1

docker exec rmq-history-lab \
  rabbitmq-streams list_stream_connections conn_name user vhost

docker exec rmq-history-lab \
  rabbitmqctl list_queues -p / \
  name type consumers messages messages_ready

docker exec rmq-history-lab \
  rabbitmq-diagnostics status

docker exec rmq-history-lab \
  rabbitmq-diagnostics alarms
```

**`stream_status`** reports stream health, leader, and replicas, while `list_stream_connections` shows native Stream protocol connections (distinct from AMQP `rabbitmqctl list_connections`). Exact columns vary by broker release; check `rabbitmq-streams help` and real outputs before scripting parsers.

### Stream Management HTTP API

Enabling `rabbitmq_stream_management` adds stream HTTP endpoints. Read-only lab examples:

```bash
# Stream-protocol connections in vhost /.
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  'http://127.0.0.1:15672/api/stream/connections/%2F'

# Queue/stream metadata (default vhost URL-encoded).
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  'http://127.0.0.1:15672/api/queues/%2F/history.orders.v1'
```

In production, enforce HTTPS, least privilege, pagination, or vhost scoping rather than polling unbounded cluster-wide lists. API payloads expose usernames and client metadata; sanitize before storing logs publicly.

### Essential Metrics

| SLI | Question it answers |
|---|---|
| Stream publish confirmed/s, NACK/timeout | Is the broker accepting events reliably? |
| Publisher last publishing ID | Is the producer advancing, or retrying/filtering? |
| Stream leader/follower health | Do replicas maintain quorum? |
| Earliest/latest stream offset | What offset span remains in history? |
| Per-consumer last stored/processed offset | Which consumer is lagging? |
| Oldest unprocessed event age | Business-time SLA lag |
| Stream disk bytes / free disk / IOPS | Can storage/IO handle retention and replay? |
| Consumer deliveries/s vs. projection commits/s | Are callbacks fast while DB commits stall? |
| Duplicate `eventId` count | Are replays/redeliveries deduplicated properly? |
| Checkpoint store failures | Why did restarts replay too far back? |
| Error/quarantine stream depth | Are invalid/poison events handled safely? |

**Never treat Management UI's "queue messages count" as exact business event count:** internal offset-tracking records may be counted alongside messages, inflating totals. Count unique `eventId`s and outcomes at the application tier.

### Distinguishing Delivery Speed from Durable Progress

During replay, a consumer can read rapidly to the **latest offset** while DB commits lag behind. Never checkpoint the **last delivered offset**—checkpoint the **last durably processed offset**. Graph two separate series: received offset and committed offset. A wide gap between them signals an in-flight processing queue requiring memory/backpressure controls.

## 22. Production HA: Replicas, Leader, and Failure Domains

A replicated RabbitMQ Stream has one **primary writer (leader)** and zero or more replicas. A 3-node cluster with proper member placement maintains availability if one node/failure domain drops while majority remains. This single-node Docker lab has only one stream member and **zero node-failure tolerance**.

```mermaid
flowchart TB
  APP["Java Stream Producer"] --> LEADER["Stream leader\nNode A / AZ-a"]
  LEADER <-->|"replicate / quorum"| F1["Follower Node B / AZ-b"]
  LEADER <-->|"replicate / quorum"| F2["Follower Node C / AZ-c"]
  REPLAY["Consumer replay"] -.->|"read from suitable replica"| F1
  TAIL["Consumer tail"] -.-> LEADER
```

In a 3-member stream, majority is **2/3**. If one AZ fails, two surviving valid members elect/keep a leader; expect brief disruption and design clients to recover automatically. Never promise **zero downtime** or **zero duplicates**: unconfirmed in-flight publishes on disconnect become UNKNOWN and may trigger duplicates on retry.

### Pre-Maintenance Cluster Checks

```bash
# Run against a real cluster broker node (read-only).
rabbitmqctl cluster_status
rabbitmq-streams stream_status --vhost / history.orders.v1
rabbitmq-diagnostics alarms
```

Kubernetes deployment notes:

- RabbitMQ Cluster Operator / StatefulSets provide stable identities and **dedicated PVCs per node**.
- Pod anti-affinity / topology spread helps scatter Pods across AZs/hosts, yet it does **not alone verify stream members span all three AZs**.
- Zonal PVs stay pinned to a single AZ; do not assume a Pod's disk in AZ-a mounts in AZ-b.
- Before rolling upgrades or node drains, inspect stream membership, quorum, lag, and PDB/quorum-critical rules.
- Never force-delete PVCs or reset nodes to "reopen offsets".

### Comparing Stream Replication/Retention vs. Quorum Queues

| Criterion | Quorum work queue | RabbitMQ Stream |
|---|---|---|
| Replication | Raft majority | Replicated stream with leader/followers |
| Consumer progress | ACK/NACK, Ready/Unacked | Offset / consumer tracking |
| After consumer processes | Settled deliveries leave queue | Log remains until retention expires |
| When a follower lags | Can affect quorum health | Monitor replication lag and reader/writer availability |
| When a stream member drops | Adding consumers does not fix replicas | Restore member/leader per runbook |

**Never set a low replication factor just to score high lab throughput and carry it into critical history pipelines.** Size retention, disk IOPS, network bandwidth, and replica placement alongside RPO/RTO.

## 23. Super Streams When One Stream Hits Throughput Limits

A single stream preserves total order across one append-only log, though throughput can saturate **one leader/hot path**. RabbitMQ **Super Streams** partition a logical stream across multiple underlying streams using a deterministic routing strategy.

```mermaid
flowchart LR
  P["Events keyed by orderId"] --> HASH["Partition routing\nstable key hash"]
  HASH --> S0["orders-history-0"]
  HASH --> S1["orders-history-1"]
  HASH --> S2["orders-history-2"]
  S0 --> C0["Consumer partition 0\nindependent offset 0"]
  S1 --> C1["Consumer partition 1\nindependent offset 1"]
  S2 --> C2["Consumer partition 2\nindependent offset 2"]
```

**What changes when scaling out to Super Streams:**

1. Partition by `orderId` so events for one order consistently land in the **same partition**.
2. Each partition maintains independent offsets and retention; there is **no global offset** across the super stream.
3. Producer names / publishing IDs apply per stream partition; IDs must rise strictly per partition under consistent routing.
4. Projection checkpoints store a map `partitionName → lastCommittedOffset` instead of one global integer column.
5. Replaying multiple partitions interleaves deliveries, offering **no global chronological order** across unrelated orders.
6. Consumer group coordination / per-partition SAC enables failover; test rebalancing, resubscription, and checkpoint handoffs thoroughly.

Stream Client exposes `producerBuilder().superStream(...)` and `consumerBuilder().superStream(...)`, yet **partition topology and routing require checking your exact release** and cannot be grafted onto a single-stream lab with a one-line tweak. If domain owners demand strict global ordering across every event system-wide, discuss the sharding trade-offs upfront.

## 24. Performance: Heavy Replay Can Contend with Live Traffic

Streams optimize sequential segment I/O and rely heavily on the **kernel page cache** for reads. Scanning hundreds of gigabytes during a replay competes for disk IOPS, network bandwidth, and page cache with live publishers/consumers; unthrottled analytics replays can push publish confirm P99 up or cause disk pressure.

| Parameter | If too low | If too high |
|---|---|---|
| Consumer flow credits | Pipeline stalls waiting for chunks; low throughput | Higher client memory / in-flight pressure |
| Replay worker concurrency | Slow catch-up | Hot disk/network, DB connection exhaustion |
| Per-message DB commit | Hard to hit high throughput | Huge batches cause lock contention and cutover lag |
| Retention `max-age` | Insufficient audit/rebuild window | Inflated disk footprint |
| Segment size | Excessive files and metadata overhead | Coarse retention pruning granularity |
| Stream replica count | Weak HA | Higher disk/network replication overhead |
| Payload size | Low I/O footprint | Large payloads strain storage and caches |

### Rough Capacity Calculation

Suppose a stream ingests 3,000 events/s with 2 KiB average payloads for seven days:

\[
3{,}000 \times 2\,048 \times 86{,}400 \times 7
\approx 3.38\ \text{TiB raw data per full copy}
\]

Across three replicas, raw payload storage alone reaches **~10.14 TiB**, before counting segment/index metadata, offset-tracking records, internal overhead, retention granularity slack, snapshots, and headroom. Benchmark against real **payload size distributions, compression, append rates, fsync latency, cache hit ratios, and replica layout**. The lab's 128 MB / 7-day config is strictly educational, **never** sized for this workload.

### Estimating Catch-Up Duration

A projection consumer needs to replay 200 million events; its DB sustains 20,000 unique commits/s while live traffic appends 10,000 events/s. Net catch-up speed is 10,000 events/s assuming zero poison retries:

\[
T_\mathrm{catchup} \approx
\frac{200\,000\,000}{20\,000-10\,000}
= 20\,000\ \text{seconds} \approx 5.56\ \text{hours}
\]

If useful commit throughput `≤` ingress rate, the consumer will never catch up. Treat this calculation as a **steady-state heuristic**—ignoring cache warm-up, DB batch overhead, rebalances, retention boundaries, and retries. Always measure **unique DB commits/s** rather than stream delivery rate.

### Admission Control for Replays

Production setups should enforce:

- Bounded consumer counts and flow credits within resource budgets.
- Per-partition throttling/backpressure when DBs or downstream APIs slow down.
- Reading replays from designated replicas or isolated infrastructure where supported.
- Alerts on oldest unprocessed age and earliest-retained watermark proximity.
- Abort/cutover gates so jobs never fall off the retention edge before catching up.
- Never toggle queue purge or manually delete segments "to free replayed history"—let broker retention manage cleanup.

## 25. Security, Privacy, and Retention Compliance

Historical streams hold high-value business data and often **PII or business secrets**; retaining a stream for 7 days does not automatically satisfy compliance rules.

| Concern | Operational requirement |
|---|---|
| TLS | Stream protocol uses TLS listener (typically 5551) with CA/SAN/hostname verification |
| Vhost isolation | Dedicated vhosts and permissions per environment/tenant |
| Publisher permissions | Grant declare/write only on designated pipeline streams |
| Consumer permissions | Read-only access for audit streams; never admin roles |
| Management API | Scoped credentials, never exposed publicly, restricted endpoints |
| Replay authorization | Never allow arbitrary developers to replay production PII |
| Data encryption | Encryption at rest for PVs, backups, and log archives |
| GDPR / privacy | Do not assume segment retention satisfies record-level deletion requests |
| Logs / traces | Never log raw payloads, tokens, payment card numbers, or sensitive customer IDs |
| Producer dedup | Stable producer name; never shared across live concurrent producers |
| Credential rotation | Secret management integration and reconnect recovery |

### Retention Is Not "Delete Any Single Event"

Streams store immutable append-only segments. When legal erasure requests demand removing one customer's personal data, segment-based retention lacks record-level granularity. Architectures may need **pseudonymous/reference IDs**, encrypted payloads with key separation (crypto-shredding), short retention on sensitive fields, data governance, and tombstones applied in read models. Never promise that an app can surgically delete one arbitrary message inside a stream without touching neighboring records.

### Spring / Java Secrets

The lab passes credentials via environment variables for ease of learning; production must use:

- Kubernetes Secrets or an external secret manager with minimal read ACLs.
- No debug logging of raw AMQP/stream frames carrying PII.
- Strict certificate validation (never `trustAll`).
- Coordinated username/password/TLS cert rotation with connection backoff/recovery.
- Connection and subscription quotas per tenant.

## 26. Common Failure Modes and Triage

| Symptom | Likely cause | Source to verify | Resolution |
|---|---|---|---|
| Connection refused on port 5552 | Stream plugin disabled or port not exposed | `rabbitmq-diagnostics listeners`, Docker ports | Enable plugin / expose listener |
| Initial connection works; Producer creation fails on hostname | `advertised_host` points to container hostname unresolvable from host | Stream metadata/logs, DNS | Set reachable `advertised_host` |
| `AUTH_FAILED` | Wrong user/password/vhost or missing permissions | Broker auth logs, permissions | Fix secrets and ACLs |
| `init` reports already exists with different retention | Stream existed with old config | Stream args/UI/CLI | Adjust policy cleanly; never wipe data |
| `seed` timeout | Broker memory/disk alarm, network drop, lost majority, publish error | Logs/alarms/producer callbacks | Keep UNKNOWN; never discard events |
| Second `seed` adds no new messages | Broker dedup by publishing ID | Last publishing ID, replay `eventId`s | Expected behavior |
| `append` ran before `seed`, then `seed` drops events | Highest publishing ID already reached 15 | Named producer dedup state | Use clean lab / new producer per runbook |
| `replay next` gets no history | `next` waits only for future messages | Offset mode, publish timeline | Use `first`/`offset`/`timestamp` |
| `replay last` emits more than final event | `last` jumps to last chunk | Chunk/segment layout | Never assume `last` equals SQL `LIMIT 1` |
| `replay first` skips `EVT-001` | Retention pruned early segments | Earliest offset / retention metrics | Restore from snapshot/backfill |
| `resume 5` doesn't start at `EVT-001` | Named consumer already stored checkpoint | Name/stream/stored offset | Use separate replay name; never wipe live worker offset |
| `resume` reprocesses final event | Delayed checkpoint or crash between DB and offset store | App logs / DB commits | Idempotency + atomic external DB checkpoint |
| Corrupted projection state | Replaying mid-log into empty DB or misordered transitions | History completeness / state rules | Rebuild completely from snapshot/`first` |
| Two same-named consumers race on checkpoint | Missing ownership enforcement | Consumer lists, running instances | Enforce leases/fencing or proper SAC |
| Stream disk keeps expanding | Segment has not rolled over or policy missing | Stream status, disk, policies | Size properly; never delete segment files by hand |
| Missing stream members/quorum | Node/PV/replica down | `stream_status`, `cluster_status` | Restore cluster/replica cleanly |
| Consumer reads fast yet DB lags | Callbacks outpace commit capacity | DB pools, projection lag | Throttle, tune flow credits, batch commits |
| `rabbitmqctl list_connections` hides Stream Client | Checking AMQP connection list | `rabbitmq-streams list_stream_connections` | Use stream-specific CLI |
| `GET /api/stream/...` returns 404 | Stream management plugin disabled or bad URL | Plugins / HTTP API docs | Enable plugin / fix endpoint |
| Out-of-order events in Super Streams | Different partition keys / multi-partition | Routing keys / partition offsets | Keyed routing; drop global order assumptions |

### Decision Tree

```mermaid
flowchart TD
  A["Reader misses expected history"] --> B{"Stream exists and plugin/port OK?"}
  B -->|No| INFRA["Enable plugin / verify 5552,\nadvertised host, TLS, user/vhost"]
  B -->|Yes| C{"Offset mode is next?"}
  C -->|Yes| NEXT["Wait for new publishes or use first/offset"]
  C -->|No| D{"Named consumer has stored checkpoint?"}
  D -->|Yes| NAMED["Checkpoint overrides explicit offset\nUse a separate replay identity"]
  D -->|No| E{"Earliest retained offset > required?"}
  E -->|Yes| GAP["Retention gap:\nrestore from snapshot/archive"]
  E -->|No| APP["Check callback exceptions, filters,\nflow credits, and DB backpressure"]
```

### Things You Must NEVER Do on Error

Never delete PVCs, Erlang data directories, snapshots, or entire streams to fix skewed offsets. Never invoke `rabbitmq-streams restart_stream` as a checkpoint-reset trick—it is an operational command impacting stream availability. Never change `RABBITMQ_NODENAME` while reusing a data volume. Never treat broker offset tracking as proof that the DB committed.

## 27. Hands-On Test Suite: Expected Outcomes

Run these sequentially against a **clean Docker volume dedicated to this lab**. If reusing a volume holding old checkpoints or data, note that expected outcomes depend on prior state—never wipe unrelated data just to match the sample table.

| ID | Test | Action | Expected outcome |
|---|---|---|---|
| T01 | Plugin active | `rabbitmq-diagnostics listeners` | Stream TCP port 5552 listening |
| T02 | Stream exists | `init` | Creates `history.orders.v1` with type `stream` |
| T03 | Idempotent init | Run `init` a second time | Does not overwrite or delete existing stream |
| T04 | Seed | `seed` | 12 publish attempts confirmed |
| T05 | Publisher dedup | Run `seed` a second time | Unique stored events stay at 12 |
| T06 | Replay full #1 | `replay first 12` | `EVT-001..EVT-012` and all 4 order states correct |
| T07 | Replay full #2 | Second `replay first 12` | Same 12 events delivered; non-destructive read |
| T08 | Replay offset | `replay offset:5 5` | Up to 5 events starting from matching offset |
| T09 | Last semantics | `replay last 5` | Starts at final chunk, not guaranteed exact single event |
| T10 | Next semantics | `replay next 4` with no new publishes | Waits and times out 0/4 by design |
| T11 | Live tail | Terminal A `tail 4`, Terminal B `append` | Tail receives `EVT-013..EVT-016` (while subscribed) |
| T12 | Replay all after append | `replay first 16` | All 16 business events retained |
| T13 | Named consumer | `resume 5` on fresh un-checkpointed lab | Receives first 5 events; stores offset post-processing |
| T14 | Resume | `resume 7` after T13 | Receives `EVT-006..EVT-012` from stored checkpoint |
| T15 | Resume remaining | `resume 4` after T14 and append | Receives `EVT-013..EVT-016` |
| T16 | Restart broker | Stop/restart with same volume; `replay first` | Data remains intact within retention |
| T17 | Separate consumer identity | Unnamed reader from `first` | Reads full history without altering named checkpoint |
| T18 | Timestamp | `replay time:... 4` | Seeks chunk by broker time; may include earlier events |
| T19 | No blind deletion | Zero purge / `DELETE stream` commands in tests | No historical events lost outside retention |
| T20 | Negative test | Wrong creds, bad advertised host, or disabled plugin in isolated lab | Fails explicitly rather than reporting "empty history" |

### Mandatory PASS Criteria

- **Reads are non-destructive:** T06/T07 reliably reproduce all 12 `eventId`s from the same log.
- **Valid routing/identities:** `seed` and `append` use stable IDs; dedup blocks accidental duplicate business writes.
- **Accurate positioning:** `first/last/next/offset/timestamp` match Stream semantics without assuming offsets equal event indexes.
- **Checkpoint resume:** Named consumer resumes past its last committed/stored offset on subsequent runs.
- **Retention understood:** Learner explains why consumers lagging past retention cannot replay pruned data.
- **Business correctness:** Full replay outputs exact states for all four orders without re-calling payment/email APIs.
- **Safety:** Zero production actions, zero PVC/stream deletions, and zero leaked credentials.

**Exact byte-for-byte console output matching this guide is not required.** Raw offsets, chunk boundaries, leader details, log lines, and timestamps depend on broker versions and stream state. Evaluate **behavior** and business `eventId`s rather than sample offset integers.

## 28. Controlled Incident Drills

### Scenario A — Consumer Dies After DB Commit Before Checkpoint

**Hypothetical setup:** A projection worker commits `EVT-007` to PostgreSQL and crashes before calling `storeOffset`. On restart, the broker redelivers `EVT-007` from the older checkpoint.

**What to prove:** Unique inbox keys stop duplicate business updates, and checkpoints advance only after transaction commit. If the projection invokes external HTTP APIs, pair it with external idempotency keys. Never silently suppress duplicates if reconciliation still needs them.

### Scenario B — Broker Accepts Publish Yet Confirm Is Lost

**Hypothetical setup:** Publisher emits `EVT-011`, broker persists it, and the connection drops before the confirmation callback fires. The app keeps the `eventId` in its durable outbox and republishes with the **exact same producer name and publishing ID**.

**Expected:** The broker filters the duplicate when sequence order matches and still confirms the attempt. If the producer name changed or IDs drifted, broker dedup cannot catch it—the consumer inbox must still protect business state. Never treat a confirm timeout as proof the event was dropped.

### Scenario C — Schema-Invalid Event Mid-History

**Hypothetical setup:** The event at the 10th offset lacks an `amount` field. If the worker logs an error, continues processing, and checkpoints a higher offset, subsequent resumes skip that broken event forever.

**Safe handling:**

1. Fail validation and record sanitized error metadata (no PII).
2. **Never advance the last committed offset past the failing event** when sequential processing of every event is mandatory.
3. Halt the partition/worker and alert the domain owner to fix the producer/schema or approve quarantine.
4. If policy allows skipping, persist the decision and `eventId` to a durable quarantine/error stream, **await error-stream publish confirmation**, and only then advance the checkpoint past the event.
5. Replay from the pre-error checkpoint and reconcile final state.

Never rely on work-queue ACK/NACK expecting RabbitMQ to dead-letter a stream message into a DLX automatically. Error handling belongs in the application pipeline.

### Scenario D — Consumer Checkpoint Falls Behind Retention

**Hypothetical setup:** The source stream retains 7 days while a consumer stops for 14 days. Upon resuming, it starts from the earliest remaining offset past its old checkpoint.

**Expected:** Never pass off an earliest-retained replay as full history. Emit a data-gap alert, restore from snapshots/archives/backups if available, and reconcile business totals before cutover.

### Scenario E — Cannot Resolve Advertised Host

**Symptom:** The client constructs `Environment` cleanly, then hangs or throws hostname resolution errors for `rmq-history-lab` when creating Producers/Consumers from the host machine.

**Investigation:** Check Docker logs, stream metadata, DNS, and port bindings. Configure `RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS` `advertised_host` appropriately for the lab network—never disable TLS hostname verification or expose public AMQP ports as a workaround.

### Scenario F — Heavy Replay Slows Live Producers

**Isolated cluster test setup:** Replay deep history while live producers append continuously. Measure confirm P99, disk I/O, CPU/page cache, projection DB pools, and consumer credits.

**Expected:** Rate-limit replay consumers, schedule heavy rebuilds off-peak, or target replica reads appropriately. Never buy replay speed by disabling publisher confirms or dropping replicas down to one—both undermine durability and data safety.

## 29. Acceptance, Operational Checklist, and Safe Cleanup

### 29.1. Post-Lab Worksheet

```text
Lab ID:
Learner / reviewer:
RabbitMQ image exact digest:
Stream client version: 1.13.1 (or verified version)
Java version:
Stream name: history.orders.v1
Data volume: rmq-history-lab-data
Plugin stream listener: 5552 active?
Retention: 7d, 128MB, 16MB segment?
Seed: expected 12, actually confirmed:
Dedup second send: duplicate filtering observed?
Replay first #1 / #2: eventIds match?
Projection final states for ORD-100..103:
Replay offset & last observations:
Tail + append: 4 events observed?
Named consumer checkpoint after 5:
Named consumer second run first eventId:
Docker restart / persistent volume readback:
RabbitMQ alarms/quorum status:
Data gap or unsupported operations encountered:
Safety checks (non-prod, no PII, no destructive commands):
Reviewer decision: PASS / NEEDS FOLLOW-UP
```

### 29.2. Production GO / NO-GO Criteria

| Gate | GO when | NO-GO when |
|---|---|---|
| Data retention | Sized to write rate, RPO, and max consumer outage | Retention `<` rebuild window |
| Replication | Stream members distributed across proper failure domains | Single node/volume holds entire history |
| Schema contract | Versioning, validation, idempotency keys enforced | Unchecked producer change breaks replayer |
| Producer safety | Confirms + named producer IDs or outbox strategy | Success inferred from method return alone |
| Projection correctness | Atomic DB state + checkpoint, unique `eventId` | Checkpoint stored before DB commit |
| Replay isolation | Resource budgets, throttling, staging projections in place | Replay saturates live broker or DB |
| Security / privacy | TLS, least privilege, PII retention rules enforced | Sensitive data replayable by unauthorized users |
| Observability | Head/earliest/lag metrics, alerts, restore drills proven | Monitoring only checks stream existence, missing lag |
| Rollback | V1 projection kept until V2 verified | V1 dropped before V2 finishes rebuilding |

### 29.3. Cleaning Up Without Deleting the Wrong Resources

Before removing anything, **verify the active Docker context and resource names**; commands below belong solely to this lab:

```bash
docker context show
docker ps --filter name=rmq-history-lab
docker volume inspect rmq-history-lab-data

# Stop container (auto-removed via --rm).
docker stop rmq-history-lab

# DESTRUCTIVE: only run if intentionally wiping this LAB's entire event history.
# docker volume rm rmq-history-lab-data
```

**Keep the volume by default** so restarts and resumes remain testable later. Never run `docker volume prune`, `docker system prune --volumes`, `rabbitmqctl reset`, `rabbitmq-streams restart_stream`, or delete PVCs on shared environments just to tidy up a lab.

## 30. Self-Check Questions

1. Why do RabbitMQ Streams suit an application that needs to replay events from the beginning?
2. Does reading a stream delete messages like consumer ACKs on a work queue?
3. Which default TCP port does the native Stream Java Client use?
4. Why must Docker's `advertised_host` resolve cleanly from the client host?
5. How do `rabbitmq_stream` and `rabbitmq_stream_management` differ in purpose?
6. How do `eventId`, `publishingId`, and `offset` differ in uniqueness scope?
7. Why must a named producer's publishing IDs increase strictly?
8. What happens if the same producer sends ID 20 followed later by ID 13?
9. Does broker-side dedup replace consumer business idempotency?
10. What does a publish confirm ACK mean? Does it prove the projection committed?
11. If a publisher disconnects before confirmation, what is the publish outcome?
12. Why does `first()` not always return offset 0?
13. Does `last()` target the final event or the final chunk?
14. Does `next()` deliver history published prior to subscribing?
15. Why can `timestamp(...)` deliver messages earlier than the requested timestamp?
16. Is the broker timestamp identical to a producer-supplied `eventTime` inside the payload?
17. Why are stream offsets not always contiguous?
18. Should you compute exact message counts using `latestOffset - earliestOffset`?
19. Once a named consumer stores an offset, does `first()` in builder config still override it?
20. Should `ctx.storeOffset()` be called before or after the DB transaction commits?
21. Why does named-consumer checkpointing alone not guarantee exactly-once processing?
22. How do auto tracking and manual tracking differ?
23. What overhead does checkpointing after every single event impose on the broker?
24. Can a consumer resuming behind retention read back segments already pruned?
25. Does a 7-day stream guarantee an app can replay 30 days of history?
26. Why can two consumers on the same stream read the same event independently?
27. Why did the demo's in-memory `Map` projection not persist between two `resume` runs?
28. How do you atomically save a projection and checkpoint in PostgreSQL?
29. Why does replay require a `UNIQUE` inbox constraint on `eventId`?
30. Should a full rebuild overwrite the live serving projection or build V2 alongside it?
31. When should you adopt a Super Stream over a single stream?
32. In a Super Stream, is there a single global offset across all partitions?
33. What ensures events for the same order stay on the same partition?
34. Why must you not assume global chronological order across partitions?
35. How can a massive replay inflate publisher confirm latency?
36. Which metrics warn you that a consumer checkpoint is close to falling off retention?
37. Do native RabbitMQ Streams support quorum-style NACK/DLX?
38. When encountering a schema-invalid event, should the worker silently checkpoint past it?
39. Why does restarting a single Docker broker with a preserved volume not prove cluster HA?
40. What evidence proves a production historical-replay pipeline is complete and safe?

**Answer guide:** (1) append-only log with non-destructive reads; (2) no; (3) 5552; (4) client connects directly to advertised hosts from broker metadata for leader/replicas; (5) stream transport protocol vs. stream-specific UI/HTTP API; (6) domain ID, named-producer dedup ID, broker log position; (7) broker tracks only highest publishing ID; (8) ID 13 may be dropped as duplicate even if unseen; (9) no; (10) broker accepted publish, not DB commit; (11) UNKNOWN; (12) retention pruning and offset records; (13) final chunk; (14) no; (15) chunk-granularity timestamps; (16) no; (17) offset tracking entries and metadata records; (18) no; (19) no, stored offset takes precedence; (20) after successful DB commit; (21) DB commit and broker offset store are not atomic; (22) interval/count automatic flushing vs. explicit app control; (23) extra tracking entries and write amplification; (24) no; (25) no; (26) reads are non-destructive; (27) each CLI process has fresh RAM; (28) single DB transaction for inbox + projection + checkpoint; (29) redelivery/replay can repeat events; (30) build V2 alongside and cut over after verification; (31) when sharding throughput/parallelism is needed; (32) no; (33) deterministic routing by `orderId`; (34) partitions hold independent offsets; (35) disk/IOPS/page cache/network contention; (36) earliest retained, last committed, oldest unprocessed age; (37) no, handle via error stream/app retry policy; (38) no; (39) no node/disk fault tolerance; (40) complete data and checkpoints, schema/idempotency/snapshots, sized retention + HA + privacy, verified catch-up, DR, and business reconciliation.

## 31. Key Takeaways

- **RabbitMQ Streams are append-only, persistent, and replayable**; reading **does not delete** messages. Choose streams when history, projection rebuilds, and audits matter rather than forcing streams into every work-queue role.
- **The dedicated Stream protocol** runs on port `5552` via `com.rabbitmq:stream-client`. Containers must set `advertised_host` so clients can connect to leaders/replicas.
- `first()` starts from the earliest **retained** record; `last()` starts at the **last chunk**; `next()` reads only new arrivals; `offset(n)` and `timestamp(t)` are start hints, not exact SQL queries.
- **Publishing ID ≠ stream offset ≠ business `eventId`**. Named-producer dedup works only with strictly rising publishing IDs and one active producer per `(name, stream)`. Consumers must still be idempotent.
- **Named consumers + offset tracking** support resume; broker-stored offsets override `first()` in client config. Full rebuilds should use separate replay identities/checkpoints.
- **Offset tracking does not ensure exactly-once DB processing**. For durable projections, commit inbox + state + external checkpoint **in one DB transaction**, then subscribe from that checkpoint.
- **Retention deletes whole segments**, never waiting for slow consumers or retaining history forever. Once data ages out, only snapshots/archives/backfill/DR can bridge gaps.
- **A single Docker broker** tests APIs and restart persistence, **not HA**. Production requires replication, member placement, monitoring, TLS, backups, and capacity planning.
- **Super Streams** shard logs into partitions for parallelism, though offsets and ordering are **per partition**, with no global sequential offset.
- Approve production replay pipelines only with proof of **complete history, idempotent projections, sufficient retention, zero skipped schema errors, DB catch-up meeting SLOs, and safe cutover**.

## Reference Documentation

- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams): append-only semantics, AMQP stream queues, retention, offsets, producer dedup, and constraints.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): port 5552, TLS listeners/advertised host, and protocol settings.
- [RabbitMQ — Tutorial 1: Java Stream Client](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream): Docker setup, enabling plugins, and producer/consumer basics.
- [RabbitMQ — Tutorial 2: Java Stream Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream): `first`/`next`/stored offsets, consumer names, and manual checkpoints.
- [RabbitMQ Stream Java Client — Reference 1.x](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `Environment`, `Producer`, `Consumer`, offset tracking, deduplication, and flow control.
- [RabbitMQ Stream Java Client — API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/): Builder interfaces, return types, `OffsetSpecification`, and consumer context.
- [RabbitMQ — Stream CLI](https://www.rabbitmq.com/docs/man/rabbitmq-streams.8): `stream_status`, stream connections, and broker operations.
- [RabbitMQ — HTTP API](https://www.rabbitmq.com/docs/http-api-reference): stream management endpoints and queue metadata.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): stream age/byte retention limits.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node/connection/queue metrics.
- [RabbitMQ — Prometheus](https://www.rabbitmq.com/docs/prometheus): broker observability/alerting and stream metrics where supported.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): contrasting work-queue majority vs. stream semantics.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): cluster membership, node identity, and metadata.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): restoring data, definitions vs. message stores, and DR caveats.
- [RabbitMQ — Java Library Support](https://www.rabbitmq.com/client-libraries/java-versions): Java compatibility and branch lifecycles.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): publisher confirmations and data safety during reconnects.
