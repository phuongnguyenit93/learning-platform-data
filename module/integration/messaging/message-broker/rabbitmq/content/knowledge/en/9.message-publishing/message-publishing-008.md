# Limiting In-Flight Messages to Control Memory in RabbitMQ

## 1. Why can a publisher run out of memory even while RabbitMQ is still running?

An ordering service emits an `OrderCreated` event whenever a transaction succeeds. Under low load, Java or Spring AMQP sends messages rapidly, the broker routes through exchanges/bindings into queues, and returns **publisher confirms**. Yet during a traffic spike, when the broker is busy flushing to disk, a quorum queue is replicating data, or the network slows down, confirmations can arrive late.

If the publisher **keeps creating and holding an unbounded number of messages awaiting confirmation**, application memory grows. RabbitMQ does not even have to be broken: the publisher service itself may accumulate hundreds of thousands of payload objects, correlation data, futures, retry tasks, or items inside an unbounded `BlockingQueue`. Consequences include long GC pauses, rising latency, `OutOfMemoryError`, closed connections, and uncertain publish outcomes.

For asynchronous RabbitMQ systems using Java/Spring AMQP, a vital rule is **bounded publishing**: allow at most a fixed number of unconfirmed messages or bytes at a time, and propagate slowdown signals back to the event source when full.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish messages **queued to send inside the application**, messages **published yet unconfirmed**, messages **sitting in a queue**, and deliveries **unacknowledged by consumers**.
2. Estimate publisher memory by both **message count** and **payload size**.
3. Design a bounded **in-flight window** using a `Semaphore` or equivalent credit mechanism.
4. Handle publisher confirm `ack`/`nack`, the `multiple` flag, timeouts, and connection recovery without releasing permits twice.
5. Apply RabbitMQ Java Client and Spring AMQP examples; incorporate publisher returns, retries, outbox, and load observability.
6. Distinguish client-side backpressure from queue length limits, broker flow control, and consumer prefetch.

## 2. Identifying four distinct message groups

```mermaid
flowchart LR
    S["Data source<br/>API / outbox / batch"] --> A["Publisher app<br/>waiting for slot / send"]
    A -->|"basic.publish"| I["Client in-flight<br/>awaiting publisher confirm"]
    I -->|"TCP + AMQP"| B["RabbitMQ exchange"]
    B -->|"binding/routing"| Q[("Queue<br/>Ready")]
    Q -->|"basic.deliver"| U["Consumer<br/>Unacked"]
    B -.->|"publisher ack/nack"| I
    U -.->|"consumer basic.ack"| Q
```

| Group | Where does it live? | When is it freed? | Control mechanism |
|---|---|---|---|
| **Inbound awaiting publish** | Executor queue, app memory, batch, or outbox | When app dequeues to send or rejects/persists | Bounded queue, admission control, rate limit, outbox |
| **Publisher in-flight** | Client tracking state: sequence number, message ID, correlation/future, and possibly payload | When confirm arrives, timeout is handled, or connection closes/reconciles | **Semaphore/credit window**, publisher confirms |
| **Ready messages** | RabbitMQ queue, awaiting delivery | When broker delivers, TTL expires, policy drops, or admin action | Consumer capacity, TTL, queue limits, broker alarms |
| **Unacked messages** | Delivery sent to consumer yet unacked | When consumer acks/nacks or connection closes and broker handles redelivery | Consumer prefetch, concurrency, manual ack |

Never confuse **publisher confirm** with **consumer acknowledgement**: publisher confirm reports the broker accepted responsibility for the publish per exchange/queue semantics; consumer ack tells the broker a processed delivery can be completed. Confirm **does not mean** the consumer finished processing.

### 2.1. Why is limiting queue length alone not enough?

Setting `x-max-length=10000` on a queue affects the backlog **at the broker**, yet the publisher could still build an internal queue of a million Java objects before calling `basicPublish`. Queue limits do not clean up publisher heap.

Similarly, RabbitMQ can trigger memory/disk alarms or `connection.blocked` to slow publish traffic. If the application reacts by **pushing more messages into an unbounded in-RAM queue**, it merely moves the bottleneck from the broker to the application.

**Rule:** when no in-flight slot remains, the publisher must **wait with a timeout**, **reject early**, **throttle the source**, or **persist work into quota-bounded durable storage**. Never create another unbounded in-memory backlog just to avoid blocking a thread.

## 3. Estimating the memory budget

### 3.1. Limiting by message count

Suppose a publisher holds at most `W` unconfirmed messages; each message requires roughly `S` bytes of payload plus `H` bytes of object/correlation metadata:

\[
M_{\text{publisher}} \approx W \times (S + H).
\]

If `W=1000`, `S=64\,\text{KiB}`, before any overhead payloads alone can occupy about **62.5 MiB**. If payloads reach `2\,\text{MiB}`, the same window of 1000 corresponds to nearly **1.95 GiB** of payloads: identical message counts, completely different memory risk.

Quick estimate:

| Max window | Average payload size | Potential payload footprint if retained in full |
|---:|---:|---:|
| 64 messages | 4 KiB | 256 KiB |
| 256 messages | 32 KiB | 8 MiB |
| 1,000 messages | 64 KiB | Approx. 62.5 MiB |
| 1,000 messages | 2 MiB | Approx. 1.95 GiB |

These are **rough estimates**, not total exact heap usage. Java objects, UTF-8 encoding, serialization, TLS/native buffers, event-loop/network buffers, retry queues, and garbage collection also consume resources.

### 3.2. Limiting both count and total bytes

When message sizes vary, enforce all three simultaneously:

```text
inFlightMessageCount <= MAX_IN_FLIGHT_MESSAGES
inFlightEstimatedBytes <= MAX_IN_FLIGHT_BYTES
singlePayloadBytes    <= MAX_PAYLOAD_BYTES
```

Example:

```text
MAX_IN_FLIGHT_MESSAGES = 200
MAX_IN_FLIGHT_BYTES    = 32 MiB
MAX_PAYLOAD_BYTES      = 1 MiB
```

The publisher sends only when **all three** conditions hold. If a message exceeds the max payload size, reject it or choose a different transfer design (such as sending a reference to secure object storage rather than stuffing multi-MiB files into RabbitMQ).

Design note: a `Semaphore(200)` only bounds **message count**, not **bytes**. To bound bytes, use a weighted permit allocator or a byte counter with bounded wait/timeout, ensuring confirm callbacks never block while releasing slots.

### 3.3. Sizing the window from throughput and confirm latency

By Little's Law, the steady-state count of unconfirmed publishes can be estimated as:

\[
L \approx \lambda \times W_{\text{confirm}},
\]

where `L` is unconfirmed messages, `λ` is publish rate (messages/second), and `W_confirm` is average confirm latency (seconds).

For example, publishing `2000 messages/second` with `0.05 second` average confirm latency gives around `100 messages` awaiting confirmation. However, **use p95/p99 confirm latency and real message sizes** when sizing a safe window, because disk spikes, quorum queue leader elections, or congestion can spike latency.

Too small a window leaves the link idle and lowers throughput; too large a window increases memory, latency, and uncertain-outcome count on disconnect. Measure empirically under your system's workload.

## 4. Publishing strategies and load limits

| Strategy | How it works | Pros | Cons / when to use |
|---|---|---|---|
| Publish and ignore confirms | Send continuously, track no outcome | Short code | Unsuitable for reliable publishing; buffers can pile up before socket |
| Sync confirm per message | Send one message, call `waitForConfirms` | Simple, tiny outstanding footprint | Throughput can be low from waiting per confirm |
| Sync confirm per batch | Send up to N messages then wait for batch confirm | Easy window cap | On batch NACK/timeout, hard to isolate individual messages; batch pauses while waiting |
| **Async confirms + bounded window** | Send up to N pending, release slots in confirm callback | Pipelined with bounded memory | Requires sequence map, proper `multiple`/timeout/recovery handling |
| Durable outbox + bounded dispatcher | Persist events durably, read sequentially within quota | Absorbs bursts safely, fits business transactions | Increases DB/worker complexity and cleanup needs |

No strategy makes a publisher "immune" to an input rate exceeding broker capacity. If input arrives at 10,000 events/s while the broker durably accepts 2,000 events/s, the application must **shed/throttle input, persist into quota-bounded storage, or scale capacity**—it cannot just buffer infinitely.

### 4.1. Admission control right at the entry point

```mermaid
flowchart TD
    A["Need to publish an event"] --> V{"Payload valid<br/>and under byte limit?"}
    V -->|No| R["Reject / offload payload"]
    V -->|Yes| C{"Window slot available?"}
    C -->|Yes| P["Publish + register pending confirm"]
    C -->|No| B["Wait with timeout / throttle source<br/>or persist to quota-bounded outbox"]
    B --> C
    P --> F{"Publisher confirm / timeout"}
    F -->|Ack and valid route| S["Complete send state"]
    F -->|Nack / return / unknown| E["Record error state, reconcile / retry safely"]
```

In an HTTP API, exhausting slots can return an overload status or write to an outbox before returning durable acceptance. In a batch job, pause reading from the source. In a message consumer publishing downstream events, consider a **transactional outbox** so input is not acked before output is guaranteed.

## 5. Publisher confirms as the signal to release in-flight slots

### 5.1. Confirm sequence number and the `multiple` flag

After enabling confirm mode with `channel.confirmSelect()`, the RabbitMQ Java Client retrieves the **sequence number** of the next publish via `channel.getNextPublishSeqNo()`. The broker responds with publisher `basic.ack` or `basic.nack` carrying a **delivery tag** (the channel's publish sequence number) and a `multiple` flag.

| Broker response | Meaning for pending map |
|---|---|
| `ack(tag=42, multiple=false)` | Settles message with sequence 42. |
| `ack(tag=42, multiple=true)` | Settles **all unconfirmed sequences ≤ 42** on the channel. |
| `nack(tag=43, multiple=false)` | Message 43 was not confirmed by broker; handle failure. |
| `nack(tag=50, multiple=true)` | Multiple unsettled sequences ≤ 50 were nacked; handle each pending entry. |

Sequence numbers **are scoped only to the channel**; never substitute them for a business `eventId`. When a channel/connection is recreated or recovered, sequence numbers are not durable IDs across retries.

When a callback receives `multiple=true`, releasing only **one** permit for `deliveryTag` leaks slots and stalls the window even though many messages confirmed. Releasing permits **for already-settled sequences** lets the window exceed its limit. Therefore, release only when **removing a pending entry succeeds exactly once**.

### 5.2. `mandatory` and returned messages are a separate signal

If an exchange exists yet no queue matches the binding, RabbitMQ can send a publisher confirm `ack` even though the message was **not routed**. When you need to know whether a message reached at least one queue, use `mandatory=true` and handle `basic.return`/publisher returns.

**Do not treat `basic.return` as a publisher confirm:** return indicates unroutable, yet the confirm lifecycle still concludes separately. In the sample code below, permits are released when the **confirm** arrives; the return listener only flags the routing error. For concurrent messages, correlate returned messages and confirms via suitable IDs/correlation.

### 5.3. Callbacks must be fast and never block the I/O thread

RabbitMQ Java Client confirm/return callbacks execute on the client's dispatch context. Callbacks should **update pending state, metrics, and release permits quickly**—never `sleep`, never call slow network APIs, and never synchronously republish on the same channel.

Avoid calling `Semaphore.acquire()` inside a callback because when slots are exhausted, a blocked callback cannot release slots and risks deadlock. If retries are needed, **offload work to a bounded executor/queue** or record state in an outbox; never spawn unbounded `new Thread` instances from callbacks.

## 6. Java Client: asynchronous publisher confirms with a max window of 64 messages

Example using RabbitMQ Java Client (`com.rabbitmq:amqp-client`, 5.x API) and Java 17+. Prepare a lab environment with RabbitMQ and a vhost/user permitted to create exchanges, queues, bindings, and publish. `RABBITMQ_URI` provides connection details; do not hardcode credentials in source.

The demo generates `1000` small events in a loop, while **at most 64 messages are registered awaiting confirm at any moment**. One thread publishes; callbacks finish quickly, remove entries, and release permits. This illustrates **a single publishing thread / one channel**, not multi-threaded arbitrary sharing of a `Channel`.

### 6.1. Complete code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedPublisherDemo {
    private static final int TOTAL = 1000;
    private static final int MAX_IN_FLIGHT = 64;
    private static final String EXCHANGE = "lab.orders.x";
    private static final String QUEUE = "lab.orders.created.q";
    private static final String KEY = "orders.created";

    private static void settle(
        long tag,
        boolean multiple,
        boolean nack,
        ConcurrentNavigableMap<Long, String> pending,
        Semaphore slots,
        CountDownLatch completed,
        AtomicInteger nackCount
    ) {
        // multiple=true settles all unsettled sequences <= tag.
        Collection<Long> ids = multiple
            ? new ArrayList<>(pending.headMap(tag, true).keySet())
            : List.of(tag);

        for (Long sequence : ids) {
            String eventId = pending.remove(sequence);
            if (eventId != null) {
                if (nack) {
                    nackCount.incrementAndGet();
                    // Production: record metric/state for reconciliation;
                    // do not perform blocking retry inside callback.
                }
                slots.release();      // once per pending entry
                completed.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(10_000);
        // Demo: fail on connection loss so old confirms are not
        // confused with auto-recovered connections/channels.
        factory.setAutomaticRecoveryEnabled(false);

        Semaphore slots = new Semaphore(MAX_IN_FLIGHT);
        ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();
        CountDownLatch completed = new CountDownLatch(TOTAL);
        AtomicInteger nacks = new AtomicInteger();
        AtomicInteger returns = new AtomicInteger();

        try (Connection connection =
                 factory.newConnection("bounded-publisher-demo");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                QUEUE, true, false, false, null
            );
            channel.queueBind(QUEUE, EXCHANGE, KEY);

            channel.confirmSelect();
            channel.addConfirmListener(
                (tag, multiple) -> settle(
                    tag, multiple, false,
                    pending, slots, completed, nacks
                ),
                (tag, multiple) -> settle(
                    tag, multiple, true,
                    pending, slots, completed, nacks
                )
            );
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                // Do not log body/secrets.
                // Production: correlate messageId/correlation to handle.
            });

            for (int i = 1; i <= TOTAL; i++) {
                // Bounded wait: avoid unbounded buildup when broker is slow.
                if (!slots.tryAcquire(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Out of slots, publish timed out"
                    );
                }

                String id = "evt-" + i;
                String json = """
                    {"eventId":"%s","eventType":"OrderCreated"}
                    """.formatted(id);
                byte[] body = json.getBytes(StandardCharsets.UTF_8);
                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(id)
                        .deliveryMode(2)
                        .contentType("application/json")
                        .build();

                // Only this thread touches channel publish operations.
                long sequence = -1;
                boolean registered = false;
                try {
                    sequence = channel.getNextPublishSeqNo();
                    pending.put(sequence, id);
                    registered = true;
                    channel.basicPublish(
                        EXCHANGE, KEY, true, props, body
                    );
                } catch (Exception error) {
                    // Outcome of publish may be UNKNOWN if the
                    // exception occurred after frames were written.
                    if (!registered) {
                        slots.release();
                    } else if (pending.remove(sequence) != null) {
                        slots.release();
                    }
                    throw error; // stop demo, no blind retry
                }
            }

            if (!completed.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Confirm timeout; pending=" + pending.size()
                );
            }
            if (nacks.get() != 0 || returns.get() != 0) {
                throw new IllegalStateException(
                    "nacks=" + nacks.get() +
                    ", unroutable=" + returns.get()
                );
            }
            System.out.println(
                "Confirmed " + TOTAL +
                " publishes; max in-flight=" + MAX_IN_FLIGHT
            );
        }
    }
}
```

### 6.2. Why does this example bound memory?

1. **Before publishing:** `slots.tryAcquire(...)` requires a permit; when permits run out, the publishing thread pauses or times out.
2. **Before sending:** `getNextPublishSeqNo()` and `pending.put(sequence, eventId)` register the message awaiting confirm. Registration must happen **before `basicPublish`** so fast confirms do not arrive ahead of recording pending state.
3. **Upon confirm:** the callback finds the sequence (or all unsettled sequences up to `tag` for `multiple=true`), removes the entry, and only then calls `release()`.
4. **On nack:** still release the permit for the settled attempt, while recording the failure so another workflow handles retry/reconciliation.
5. **On timeout/disconnect:** the demo fails fast and **never claims send success**; production systems must manage unknown states rather than assuming pending messages never reached the broker.

An invariant to maintain:

```text
0 <= pending.size() <= MAX_IN_FLIGHT
0 <= availablePermits <= MAX_IN_FLIGHT
```

Because the demo uses a single sending thread, every new publish must acquire a permit first. Callbacks may run concurrently, yet `ConcurrentSkipListMap` and single-winner `remove(...)` prevent releasing twice for the same sequence.

**Limitations of the example:** the semaphore bounds only **message count awaiting confirm**, not bytes from large payloads; the loop builds tiny messages and never preloads all `TOTAL` messages into RAM. Real systems must add byte quotas and inbound queue bounds. The code also does not implement a durable retry/outbox, shutdown callback cleanup for pending items, or exactly-once semantics; see the following sections.

### 6.3. Common bugs in async confirm code

| Bug | Consequence | Correct approach |
|---|---|---|
| Calling `basicPublish` before recording pending | Confirm can arrive first, entry never removed | Fetch sequence and register pending before publishing |
| Releasing only 1 permit per confirm | `multiple=true` confirms leak permits and stall window | Settle all unconfirmed sequences ≤ delivery tag |
| Releasing permit even if pending was already removed | Window exceeds limit, memory cap broken | Release only when `pending.remove` succeeds |
| Sharing one `Channel` across multiple publisher threads | Races in publish/sequence/frame ordering | One channel per worker or serialize publishes on one thread |
| Retrying directly inside confirm callback | Blocks dispatch/I/O and risks deadlock | Record state, delegate retries to another bounded flow |
| Holding entire large bodies in an unbounded map | Heap grows with payload size and confirm latency | Bounded count + bytes, store only correlation metadata when sufficient |
| Treating confirm timeout as broker never received | Retries create duplicates when ACKs are lost | Use event IDs, outbox/inbox, idempotent consumers |

## 7. Extending limits to bytes instead of just message count

### 7.1. Weighted semaphore in KiB units

For widely varying payloads, one approach adds a `Semaphore` representing a byte budget in **1 KiB units**, while still enforcing a single-message size cap. Example:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final int MAX_BYTES = 32 * 1024 * 1024;  // 32 MiB
final int UNIT = 1024;                   // roughly 1 KiB per permit
Semaphore byteSlots = new Semaphore(MAX_BYTES / UNIT);

int payloadBytes = encodedMessage.length;
int estimatedOverheadBytes = 512; // example; measure in practice
long requiredLong =
    ((long) payloadBytes + estimatedOverheadBytes + UNIT - 1) / UNIT;
if (requiredLong < 1 || requiredLong > MAX_BYTES / UNIT) {
    throw new IllegalArgumentException("Message exceeds byte budget");
}
int permits = (int) requiredLong;
if (!byteSlots.tryAcquire(permits, 5, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Byte budget exhausted");
}
// Publish message with reserved byte budget.
// When confirm/attempt settles: byteSlots.release(permits)
// EXACTLY ONCE, handling exceptions/timeouts safely.
```

This is an **illustrative fragment**, not a full program: `encodedMessage` must be the serialized byte array, and `permits` must be stored on each pending entry so callbacks know how many permits to release. In production, combine **count semaphore + byte semaphore** and roll back if acquiring only one succeeds. Set timeouts/stop flags so a publisher never hangs forever on disconnect.

This approximate byte budget **does not cover all heap/native memory** (e.g., TLS buffers, Jackson objects, framework channel caches, thread stacks, database caches). Measure overhead via heap profiling and leave a safety margin.

### 7.2. Bounding at the entry point

If 1,000 concurrent HTTP requests wait to acquire the semaphore, even with bounded in-flight messages the app can still hold 1,000 request objects, threads, or payloads in RAM. Apply **admission control before deserializing or buffering large payloads**:

- Bounded thread pools/queues and controlled timeouts.
- Payload size limits at HTTP gateways and services.
- Per-user/tenant rate limits and workload prioritization for distinct SLAs.
- For batch streams, read the next record only while credits remain.
- For outbox, fetch only a small page from the DB, send within window, and record confirm outcomes.

**Backpressure must propagate back to the message source**, not sit solely as a `Semaphore` at the bottom after the entire backlog already sits in heap.

## 8. Spring AMQP: bounding pending publisher confirms

In Spring Boot/Spring AMQP, `RabbitTemplate` and `CachingConnectionFactory` handle publishing, publisher confirms, and publisher returns. However, **the framework does not know your heap budget, payload sizes, or SLA**, so you must still bound in-flight sending/confirm work.

### 8.1. Enabling publisher confirms and returns

Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders
    requested-heartbeat: 30s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Assumes the broker has vhost `orders` and a properly authorized account. Placeholders pull from environment or secret manager; **never commit hardcoded passwords to Git**. When using TLS, configure SSL, CA/truststore, and hostname verification properly (not just changing the port).

`publisher-confirm-type: correlated` enables tracking confirms via `CorrelationData`. `publisher-returns: true` and `template.mandatory: true` detect unroutable messages. They **do not install rate limiters, retry logic, or in-flight bounds on their own**.

### 8.2. Publisher pattern with semaphore and `CorrelationData`

Spring AMQP example compatible with versions providing `CorrelationData.getFuture()` as `CompletableFuture` and Java 17+. `RabbitTemplate` is configured as above. The snippet limits to 100 attempts awaiting confirm **at a time**, without queueing unpermitted work unboundedly.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BoundedSpringPublisher {
    private static final int MAX_PENDING = 100;

    private final RabbitTemplate rabbitTemplate;
    private final Semaphore pendingSlots = new Semaphore(MAX_PENDING);
    private final AtomicInteger failures = new AtomicInteger();
    private final AtomicBoolean accepting = new AtomicBoolean(true);

    public BoundedSpringPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(
        String json, String eventId
    ) throws InterruptedException {
        if (!accepting.get()) {
            throw new IllegalStateException("Publisher has not recovered");
        }
        if (!pendingSlots.tryAcquire(3, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Too many unconfirmed publishes"
            );
        }
        if (!accepting.get()) {
            pendingSlots.release();
            throw new IllegalStateException("Publisher is paused");
        }

        CorrelationData data = new CorrelationData(eventId);
        AtomicBoolean released = new AtomicBoolean(false);
        Runnable releaseOnce = () -> {
            if (released.compareAndSet(false, true)) {
                pendingSlots.release();
            }
        };

        // Register callback before sending so fast confirms are not missed.
        data.getFuture()
            .orTimeout(15, TimeUnit.SECONDS)
            .whenComplete((confirm, error) -> {
                boolean ack = error == null &&
                    confirm != null && confirm.isAck();
                boolean routed = data.getReturned() == null;

                if (!ack || !routed) {
                    failures.incrementAndGet();
                    // Production: record eventId for reconciliation/outbox;
                    // do not perform blocking retry inside callback.
                }
                if (error != null) {
                    // Timeout does not prove the broker never received it.
                    // Stop accepting new publishes; reset/reconcile channel
                    // and pending attempts before resuming.
                    accepting.set(false);
                }
                releaseOnce.run();
            });

        try {
            rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                json,
                message -> {
                    var p = message.getMessageProperties();
                    p.setContentType("application/json");
                    p.setMessageId(eventId);
                    p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                data
            );
        } catch (RuntimeException error) {
            // Throwing an exception can still leave an uncertain outcome.
            accepting.set(false);
            failures.incrementAndGet();
            releaseOnce.run();
            throw error;
        }
    }
}
```

**Meaning and limitations of the code:**

- `tryAcquire(3, TimeUnit.SECONDS)` waits for a bounded time when 100 publish attempts await confirms. Also **limit concurrent ingress requests** so requests waiting for permits do not pile up unboundedly.
- The `CorrelationData` callback releases the permit **once** using `AtomicBoolean`. If sending throws and the callback also fires later, permits are not released twice.
- `confirm.isAck()` reports broker confirmation; `getReturned()!=null` detects unroutable messages when returns/mandatory are properly configured. This **does not replace** business acknowledgement.
- **Timeout is an uncertain outcome**, not a nack. The example sets `accepting=false` to halt new publishes on timeout, preventing the window from expanding while old attempts remain unresolved. Recovery/reconciliation and resetting `accepting=true` must live in a dedicated supervisor **after managing connection/channel and pending state**, not flipped back arbitrarily.
- The snippet does not persist failed `eventId`s or implement a restart supervisor; thus it is **only an illustrative component**, not a full production solution. When zero message loss is required, use an outbox for reconciliation and replay.
- `MAX_PENDING` only caps **attempt count**. Add a byte budget/payload cap as in Section 7.

**An important trap:** calling `orTimeout` on a future completes that future exceptionally when expired, yet **does not prove the broker finished handling the attempt**. Never release a slot and keep publishing endlessly on the same channel simply because a local timer expired; maintain a paused state and controlled recovery workflow.

### 8.3. Why is an Executor queue alone not enough?

For example, `Executors.newFixedThreadPool(4)` uses an **unbounded** work queue by default. Even with only 4 AMQP sender threads, a burst of 100,000 requests can pile 100,000 `Runnable` tasks and payloads into RAM.

If you need a dedicated executor, use a `ThreadPoolExecutor` with a **bounded queue**, an explicit rejection/backpressure policy, plus an in-flight window for publisher confirms:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor publisherWorkers = new ThreadPoolExecutor(
    2, 2,
    0, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
```

`AbortPolicy` throws `RejectedExecutionException` when pool and queue are full; callers must return overload, throttle, or write to outbox. Switching to `CallerRunsPolicy` can push backpressure onto calling threads, yet may also slow HTTP/consumer threads; review the whole dependency chain to avoid deadlocks.

**A bounded executor queue and bounded pending confirms protect two different buffers.** Having only one still allows backlogs to grow in the other.

## 9. Failure recovery: never let the window jam or expand unboundedly

### 9.1. Table of publish attempt outcomes

| Outcome | What can be asserted? | How to release window? | Business handling |
|---|---|---|---|
| Publisher confirm `ack`, not returned | Broker accepted responsibility per confirm rules; routed appropriately if mandatory/returns properly configured | Remove pending and release once | Mark publish accepted; **do not** assume consumer processed |
| Publisher confirm `nack` | Broker did not confirm attempt succeeded | Remove pending and release once | Mark failure, controlled retry |
| `basic.return` | Message reached no destination queue under mandatory conditions | Record return state; still manage corresponding confirm | Check exchange, binding, and routing key |
| Confirm timeout | **Uncertain** whether broker received it | Pause channel/generation; reconcile/reset pending safely | Retry with stable `eventId`, idempotency |
| Connection/channel closed | Pending confirms may be unresolved | Retire old generation, clean pending structures as supervisor starts new generation | Reconcile outbox; avoid mixing sequences across channels |
| Publisher blocked by resource alarm | Confirm latency rises, permits may exhaust | Keep limit; do not add unbounded RAM queues | Throttle, check broker memory/disk, signal overload |

### 9.2. Automatic recovery does not replace an outbox

The RabbitMQ Java Client provides automatic connection/topology recovery under suitable conditions. Spring AMQP also has its own connection management. However:

- Publishers **must not assume unconfirmed messages will automatically replay exactly once**.
- When connections/channels are recreated, publish sequence numbers from the old generation must not mix with the new generation.
- Consumers can be redelivered messages already processed whose ack was lost; idempotency belongs on the **consumer**, not just the publisher.
- On service process crash, any RAM-only pending state is lost. If a business transaction committed without durable event emission, you need a transactional outbox or equivalent.

**A controlled approach:**

1. Pause new attempts when detecting a channel error or confirm timeout.
2. Mark old-generation pending messages as **unknown**, never assuming failed.
3. Close/recover connection/channel per policy, re-register confirm/return callbacks, and allocate fresh window state.
4. Reconcile durable outbox; retry only policy-eligible events, preserving `eventId`.
5. Consumer deduplicates and acks after commit. Reopen admission control only once the new publish path is healthy.

### 9.3. Transactional outbox for tasks that cannot be dropped

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Application DB + Outbox
    participant D as Bounded dispatcher
    participant R as RabbitMQ
    participant C as Consumer
    API->>DB: Commit order + outbox event in same transaction
    D->>DB: Fetch at most N unsent events
    D->>R: Publish using in-flight credits
    R-->>D: Publisher confirm
    D->>DB: Mark outbox accepted by broker
    R->>C: Deliver message
    C->>C: Idempotent business commit
    C-->>R: Consumer acknowledgement
```

An outbox keeps events from depending on unbounded RAM retention, yet the **outbox dispatcher** itself must also have a bounded batch size and finite pending window. When the DB builds a backlog, enforce appropriate quotas/capacity/retention and alert on unsent record age. Mark an outbox row "sent" only upon **confirmed** publish outcomes, never simply from calling `convertAndSend`.

## 10. Hands-on lab: controlling in-flight and observing backpressure

### 10.1. Preparing a safe lab

Prepare a **dedicated lab RabbitMQ** with management plugin, an account authorized on the right vhost, and a Java project using `com.rabbitmq:amqp-client`. The Management UI is normally accessed at `http://localhost:15672` when mapped locally; the Java AMQP client connects to the AMQP listener (usually `5672`, or the TLS listener), **not** the UI port.

Configure a properly percent-encoded URI, e.g., **syntactically**:

```text
amqp://<user>:<encoded-password>@localhost:5672/%2F
```

`%2F` represents the default vhost `/`. This example only illustrates syntax, not immediately usable credentials. Provide `RABBITMQ_URI` through a safe secret mechanism and avoid logging or committing it. Create lesson-specific queue/exchange names and never run destructive tests on production resources.

`BoundedPublisherDemo` in Section 6 declares direct exchange `lab.orders.x`, durable queue `lab.orders.created.q`, and binding `orders.created`. If colliding with another resource having incompatible type/arguments, use a separate vhost or lab names to avoid `PRECONDITION_FAILED`.

### 10.2. Scenario A — Healthy broker, normal confirmations

1. Run the Java publisher with `TOTAL=1000`, `MAX_IN_FLIGHT=64`.
2. Open RabbitMQ Management UI and observe publish/confirm rates, queue `Ready`, and connection `bounded-publisher-demo` while running.
3. Verify that once the program finishes cleanly, every attempt received a publisher confirm with zero returns/nacks per demo checks.
4. With no consumer, the queue may hold 1000 **Ready** messages; this does not mean the publisher is holding 1000 pending entries in RAM.
5. With a fast consumer running, the queue may appear empty even though all messages routed/consumed; use deliver/ack metrics to distinguish.

To observe the window easily, record **metrics for pending count and max pending** in the application (without logging full payloads). In the example, `pending.size()` never exceeds 64 as long as the logic stays intact and no other threads touch the channel.

**Expected result:** the program publishes 1000 messages over time, yet never tracks 1000 pending confirms simultaneously. That is the difference between **total work** and **in-flight work**.

### 10.3. Scenario B — Slow confirms

Only on an **isolated, controlled lab**, generate a workload that raises publisher confirm latency (e.g., moderately larger payloads, multi-replica quorum queues, or simulated I/O conditions). Never intentionally fill up disk/memory on a cluster shared with other teams.

Observe:

- Once pending reaches `MAX_IN_FLIGHT`, the publisher **stops calling** `basicPublish` until a permit frees.
- Confirm callbacks release slots, allowing the publisher to resume.
- If confirms do not return within the configured wait, `tryAcquire` or `await` reports a timeout; never claim waiting messages never reached the broker.
- If raising the window from 64 to 256 does not increase throughput, the bottleneck already sits at the broker/I/O/network; raising further only increases uncertain attempts during a failure.

**Do not confuse slow consumers with slow confirms.** Publisher confirms verify broker acceptance of the publish; a slow consumer can grow queue backlog while the broker still confirms publishes quickly until resources become constrained. Inspect both confirm latency and queue Ready/Unacked.

### 10.4. Scenario C — Large payloads make a count limit insufficient

In the **lab**, increase payloads from a few KiB to hundreds of KiB while keeping `MAX_IN_FLIGHT=64`. Compare heap, GC pauses, and broker confirms. Then add a **byte budget** per Section 7, setting `MAX_IN_FLIGHT_BYTES` to fit the application's heap.

| Change | Count limit only | With count + byte budget |
|---|---|---|
| Average payload grows 50× | 64 pending can still hold huge bytes | Pending count scales down with message size |
| Single message exceeds cap | Can allocate massive buffers and spike GC | Rejected / offloaded to external storage |
| Broker slow, upstream backlog grows | May accumulate in unbounded executor queue | Also needs bounded ingress/executor/outbox |

Do not measure only `pending.size()`; also track `estimatedInFlightBytes`, heap usage, and source-side waiting requests/records.

### 10.5. Scenario D — Disconnect or confirm timeout

In an isolated lab, inject a **controlled** fault mid-publish. The goal is not to force a deterministic outcome (disconnecting mid-flight is inherently uncertain), but to verify:

1. The publisher stops or throttles new attempts when the connection is unhealthy.
2. Threads never hang forever on `Semaphore.acquire` or equivalent.
3. Unconfirmed messages are recorded as **unknown/pending reconciliation**, never silently purged from the outbox.
4. Upon recovery, only a supervisor creates a new channel/generation and reopens admission control.
5. Consumers handle retries/redeliveries safely thanks to `eventId` and idempotency.

Never test by shutting down real nodes in a production cluster; that can disrupt other apps or break quorum.

## 11. Monitoring pending counts and memory

### 11.1. Minimum publisher-side metrics

| Metric | What to know | Warning signal |
|---|---|---|
| `publisher.inflight.count` | Attempts sent yet unconfirmed | Sustained near cap |
| `publisher.inflight.bytes` | Estimated total bytes awaiting confirm | Approaching byte budget |
| `publisher.confirm.latency` | p50/p95/p99 distribution from publish to confirm | Rising p99 dragging backlog |
| `publisher.confirm.ack.rate` | Attempts confirmed by broker | Abnormally low vs publish rate |
| `publisher.confirm.nack.rate` | Nacked attempts | Sudden spike |
| `publisher.return.rate` | Unroutable mandatory messages | Spikes after binding/routing changes |
| `publisher.slot.wait.time` | Wait duration for a permit | Input exceeds capacity |
| `publisher.slot.timeout.count` | Slot timeouts / admission rejections | Overload or slow broker |
| `publisher.input.backlog` | Work waiting before publish layer | Is backpressure reaching the source? |
| `publisher.connection.blocked` | Connection blocked by broker on resource alarm | Investigate memory/disk alarms |
| JVM heap/GC and native memory | Actual application footprint | Long GC pauses, heap near max |

Metric names in the table are **application telemetry design suggestions**, not assertions that RabbitMQ or Spring exports these exact names. Tag by service/queue/channel/tenant in a bounded way; avoid one time series per `eventId` to prevent cardinality explosion.

A useful ratio:

```text
window_utilization = in_flight_count / max_in_flight_count
estimated_byte_utilization = in_flight_bytes / max_in_flight_bytes
```

For example, `window_utilization` frequently above 90% with rising p99 confirm latency shows the publisher is nearing saturation. Yet **never automatically increase the window** if heap is already high or the broker has memory/disk alarms; locate the bottleneck first.

### 11.2. RabbitMQ Management UI and cluster metrics

On the broker side, check simultaneously:

- Exchange: publish rate, routing/unroutable stats where tooling provides them.
- Queue: `messages_ready`, `messages_unacknowledged`, consumer count, deliver/ack rates, TTL/queue limits.
- Connections/channels: counts, churn, connection blocked, throughput, reconnects.
- Broker nodes: memory alarms, disk free alarms, CPU, network, and confirm capacity.
- Quorum queues: leader/replicas, quorum health, replication load, and leader elections.

When a connection is **blocked** by RabbitMQ due to a resource alarm, the Java client can register a listener:

```java
import com.rabbitmq.client.BlockedListener;
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean blocked = new AtomicBoolean(false);
connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) {
        blocked.set(true);
        // Emit metric and pause publish source; do not block callback.
    }

    @Override
    public void handleUnblocked() {
        blocked.set(false);
        // Supervisor can consider reopening admission control.
    }
});
```

This snippet assumes `Connection connection` exists. Not every confirm slowdown emits `connection.blocked`; monitor confirm latency and window saturation independently. Nor should you immediately jump back to full rate upon unblocking if queues/cluster still hold massive backlogs.

### 11.3. Evaluating throughput instead of tuning the window by guesswork

A sound experiment holds queue type, message size, consumers, node count, and publisher count constant, then measures:

| Window | Confirm p99 | Sustainable throughput | In-flight bytes p99 | Heap/GC | Assessment |
|---:|---|---|---|---|---|
| 16 | Measure | Measure | Measure | Measure | May under-pipeline |
| 64 | Measure | Measure | Measure | Measure | Baseline comparison |
| 128 | Measure | Measure | Measure | Measure | Check incremental gain |
| 256 | Measure | Measure | Measure | Measure | Stop raising once throughput plateaus |

These window numbers **are only test steps**, not universal optimal values. Test both under normal conditions and elevated confirm latency. Choose safe thresholds based on heap budget and SLA, not peak raw throughput alone.

## 12. Common design mistakes

| Mistake | Why is it dangerous? | Fix |
|---|---|---|
| Using default unbounded `LinkedBlockingQueue` for publisher | Bursts dump all payloads into heap | Use bounded queue, reject/backpressure, or durable outbox |
| Bounding only `pending count`, ignoring body size | A few hundred huge messages can still OOM | Add byte budget and payload size cap |
| Increasing in-flight window whenever broker slows | Increases memory and uncertain-outcome count | Measure confirm latency, inspect broker, maintain safe cap |
| Releasing permit right after `basicPublish` | Window only bounds method calls, not pending confirms | Release when confirm/attempt is settled per state |
| Failing to handle confirm `multiple=true` | Permits leak, publisher eventually stalls | Remove all unconfirmed pending entries up through tag |
| Releasing permit twice when timeout races with late ack | Exceeds max in-flight, breaks budget | State machine/generation + release once |
| Retrying synchronously in confirm callback | Can block dispatch and cause deadlock | Use bounded executor or outbox dispatcher |
| Treating `basic.return` as confirm nack | Routing and broker acceptance are separate mechanisms | Track returns and confirms separately, correlate |
| Treating confirm timeout as message never sent | Retries can duplicate if ack was lost | Use `eventId`, outbox/reconcile, and idempotent consumer |
| Publishing from multiple threads on one channel unchecked | Frame/sequence races corrupt confirm map | One publisher thread/channel or proper channel management |
| Treating `x-max-length` as client RAM limit | Broker queue limit does not stop app buffers | Admission control at producer and bounded executors |
| Treating consumer prefetch as publisher limit | Prefetch only limits consumer unacked deliveries | Build a separate producer in-flight window |
| Logging full payloads/URIs during overload | Leaks sensitive data and inflates logs/heap | Log only `eventId`, state, byte count; never secrets |

### When should you separate publish and consume connections?

If a service both consumes and publishes messages, consider a dedicated **publisher connection** separate from the **consumer connection** when publishing workloads risk blocking/backpressure, minimizing impact from send stalls on receiving/acking. Two channels on a single TCP connection do not provide full transport isolation.

Separating connections **adds no broker RAM or disk**, does not automatically bound pending messages, and does not solve business transactions. You still need semaphores/byte budgets for publishers, prefetch for consumers, resource monitoring, and proper HA/quorum policies.

## 13. Self-assessment questions and checklist

### 13.1. Questions

1. A publisher sends 1 million messages total, yet allows at most 64 messages awaiting confirms simultaneously. How do total messages and the in-flight window differ?
2. If each message is 2 MiB, is `MAX_IN_FLIGHT=1000` still safe with only 1 GiB of service heap?
3. RabbitMQ returns `ack(tag=200, multiple=true)`: how many sequences must the callback settle?
4. Why not release the permit immediately after `basicPublish` returns?
5. Is confirm `ack` enough to conclude `orders.created` entered the intended queue?
6. Why does a confirm timeout not allow a "guaranteed duplicate-free" retry?
7. If an executor queue is unbounded while the pending window has only 20 slots, can the application still OOM?
8. Does consumer prefetch 10 mean the publisher is limited to sending 10 messages?

**Answers:**

1. **One million** is total sends over the whole batch; **64** is the max unconfirmed attempts at one instant. Large batches still process incrementally.
2. No. Payloads alone could reach nearly 2 GiB before overhead. Both count and byte budgets are needed.
3. All **unconfirmed** sequences **≤ 200** on that channel, not just sequence 200.
4. Because `basicPublish` returning is not a publisher confirm; releasing early defeats the window.
5. No. You must evaluate routing key, bindings, `mandatory`/returns, and channel errors to detect unroutables.
6. The broker may have received the message while the confirm was lost. Retrying risks creating duplicates.
7. Yes. Backlog can accumulate in the executor queue before ever reaching the pending window.
8. No. Prefetch limits unacked deliveries at the consumer; publishers must bound outstanding publishes themselves.

### 13.2. Implementation checklist

- [ ] Bounded **in-flight message count** per publisher channel/connection, not just consumer count.
- [ ] Bounded **bytes/payloads**, including serialization buffers and inbound sources.
- [ ] Producer/executor queues have a max size, timeout, or clear overload response.
- [ ] Confirm `ack`/`nack`, `multiple`, and publisher returns handled, releasing permits exactly once.
- [ ] Timeouts, channel shutdowns, and connection recovery handled via **unknown + reconcile**, never blind retries.
- [ ] Every publish carries a stable `eventId`; consumers implement idempotency and ack after commit.
- [ ] Outbox/batch dispatchers bound both fetched record count and active send attempts.
- [ ] Monitored pending count/bytes, p95/p99 confirm latency, slot wait, returns, queue Ready/Unacked, and broker resource alarms.
- [ ] Least-privilege account/vhost permissions, TLS where required, and no secrets/sensitive payloads in logs.
- [ ] Tested normal, overload, and disconnect scenarios **in a dedicated lab environment**.

**Remember:** to stop a RabbitMQ publisher from exhausting memory, setting queue lengths or scaling broker capacity alone is not enough. You must **bound unconfirmed message counts and bytes inside the application**, push backpressure to the source, handle confirms/returns/timeouts safely, and avoid unbounded RAM queues at other layers. Combine these limits with a durable outbox, publisher confirms, consumer acknowledgements, retries/DLQ, quorum queues, and monitoring so the system both withstands load and preserves correctness during failures.
