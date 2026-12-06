# Shutting Down Publishers Safely and Draining In-Flight Publishes

A RabbitMQ publisher typically runs inside an API server, worker, scheduled job, or event-emitting service after writing data. When the application deploys a new version, is asked to stop, receives `SIGTERM`, or encounters an error requiring connection shutdown, the question is not just **"has `basicPublish()` been called?"** but also **"what happens to messages already accepted, queued to send, and awaiting broker confirmation?"**.

If an AMQP connection closes too early, the app can lose messages sitting in internal buffers or remain ignorant of whether messages awaiting **publisher confirms** were accepted by the broker. Conversely, waiting indefinitely pushes shutdown past orchestration deadlines, forcing the OS to kill the process and making send states even harder to recover.

This lesson belongs to the **Message Publishing** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, within the context of building asynchronous messaging systems with exchanges, queues, bindings, publisher confirms, consumer acknowledgements, retries/dead-lettering, load limits, security, and RabbitMQ clusters. The focus is **graceful shutdown of publishers**: stop accepting new work, finish sending accepted work, wait for outcomes of in-flight publishes, handle timeouts, and close resources in order.

> **Core principle:** graceful shutdown succeeds only when the app enforces an **intake boundary**, **tracks unresolved messages**, honors a **drain deadline**, and **recovers uncertain states**. Publisher confirms improve reliability yet **do not create exactly-once by themselves** and cannot replace durable work storage when business rules forbid message loss.

## 1. Why is `basicPublish()` returning not enough before closing the connection?

In AMQP 0-9-1, publishers send messages to an **exchange** with a **routing key**, and RabbitMQ finds destination queues via bindings. `Channel.basicPublish(...)` in the Java client mainly emits frames onto the client/channel; the method finishing **does not mean** the broker received, routed, and persisted the message per durability requirements.

Milestones to distinguish:

| Milestone | What is known | What **cannot** yet be concluded |
| --- | --- | --- |
| API accepts request and writes to app buffer | Work sits inside the publisher | Message was sent to broker |
| `basicPublish()` returns normally | Client ran send without immediate error | Broker definitely accepted message |
| Received **publisher confirm ACK** | Broker confirmed publish per confirm semantics and relevant queues | Consumer finished business logic |
| Received **publisher confirm NACK** | Broker could not confirm publish success | All side effects rolled back across all systems |
| Received **`basic.return`** with `mandatory=true` | Message failed to route to a queue per return/alternate-exchange semantics | A fallback queue automatically saved it |
| Consumer sent **`basic.ack`** | A delivery was acknowledged by consumer per app policy | Publisher can substitute it for publisher confirm |

Notably, publisher confirm can ACK **a message routed to no queue**: when `mandatory=false`, unroutable messages can be dropped; when `mandatory=true`, the broker can send `basic.return` **before** confirm ACK. Therefore, "successfully delivered to target queue" requires checking **both routing and confirms**, not ACK alone.

### Stopping the application mid-flight

```mermaid
sequenceDiagram
    participant API as HTTP API / Job Scheduler
    participant Pub as Java/Spring Publisher
    participant MQ as RabbitMQ
    participant Q as Queue
    API->>Pub: Create message A
    Pub->>MQ: basic.publish(A)
    API->>Pub: Create message B
    Note over Pub: B is in buffer, not yet sent
    MQ->>Q: Route A
    Note over Pub: Receives SIGTERM
    Pub-->>API: Stop accepting new work
    Pub->>MQ: basic.publish(B)
    MQ-->>Pub: Publisher confirm A
    MQ-->>Pub: Publisher confirm B
    Pub->>MQ: Close channel, connection
    Note over Pub: Process exits
```

The right sequence is **stop intake → finish sending → await confirms → close connection**. Closing the connection immediately on `SIGTERM` risks never sending B and leaving A's outcome uncertain if its confirm has not arrived yet.

## 2. Defining "in-flight" and the states to track

A modern publisher often spans multiple asynchronous layers: request threads, event/outbox relays, in-RAM buffers, publisher dispatch threads, TCP buffers, and broker queues. At shutdown, you cannot simply call `Thread.sleep(...)` or wait for `queue.isEmpty()` and declare everything done.

Suggested state machine for **a unit of work**:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED: Request received
    ACCEPTED --> QUEUED: Stored in buffer/outbox
    QUEUED --> SENDING: Picked up to send to RabbitMQ
    SENDING --> PENDING_CONFIRM: basicPublish called
    PENDING_CONFIRM --> CONFIRMED: Publisher ACK, routing meets contract
    PENDING_CONFIRM --> REJECTED: Publisher NACK / returned / definite failure
    PENDING_CONFIRM --> UNKNOWN: Timeout / connection lost / process stopped
    REJECTED --> RETRY_SCHEDULED: Retry policy
    UNKNOWN --> RECONCILE: Reconcile, idempotent retry
    CONFIRMED --> [*]
```

The diagram describes application states, **not** AMQP states stored by RabbitMQ. Notably, `PENDING_CONFIRM` can exist before frames even leave the client; if the connection is severed, whether the message reached the broker sometimes **cannot be known from the publisher side alone**.

To stop safely, answer:

1. **Admission:** can any new requests still enter as publish work?
2. **Internal pending:** how many accepted messages have not yet called publish?
3. **In-flight:** how many sent publishes still await confirms/returns or final outcomes?
4. **Failures/unknown:** where are failed or timed-out items persisted for retry/reconciliation?
5. **Deadline:** how long until the orchestrator forcefully kills the process?

**An empty queue does not mean all confirms arrived**. Likewise, **zero pending confirms does not mean the application buffer drained completely**. Verify all relevant layers together.

## 3. Ordered graceful shutdown procedure

```mermaid
flowchart TD
    A[Receive stop request / SIGTERM] --> B[Switch publisher state to DRAINING]
    B --> C[Stop accepting new publishes]
    C --> D[Stop creating new jobs, preserve accepted requests]
    D --> E[Drain outbound buffer within cap]
    E --> F[Await all relevant publisher confirms]
    F --> G{Any NACK, return, or timeout?}
    G -->|Yes| H[Persist failures/uncertain outcomes for retry or reconciliation]
    G -->|No| I[Mark session send portion complete]
    H --> J[Close channel and connection safely]
    I --> J
    J --> K[Release resources, exit process]
```

### Step 1 — Close new publish intake

Switch the publisher to `DRAINING`. From that instant, every publish entry point must either:

- **Reject new requests** with a suitable error, e.g., HTTP `503` or stopping scheduler job intake; or
- **Persist requests to durable storage** (outbox/DB) for another instance to publish later, returning API success per contract only after durable write succeeds.

Do not merely flip an unsynchronized `stopping=true` flag and hope all threads see it immediately. If a thread checks the flag and **pushes a message into the buffer after the shutdown thread already finished counting**, work gets skipped. Admission and enqueueing need a **clear synchronization boundary** (lock, closed-queue contract, coordinator, or transaction/outbox).

### Step 2 — Drain the outbound buffer

The publisher worker keeps pulling accepted messages from its **bounded** buffer and sending them to RabbitMQ. Use one or a managed pool of channels with proper lifecycles; RabbitMQ Java client `Channel` instances **must not be shared arbitrarily across threads** as that corrupts frame/confirm ordering.

If the buffer lives in RAM, failing to drain before deadline loses data. For critical workloads, the source of truth should be an **outbox table, job store, or other durable storage**, rather than solely a heap `BlockingQueue`.

### Step 3 — Wait for publisher confirms

Once no more messages can enter the channel, await ACK/NACK for all **tracked** publishes. Use a **finite** deadline, emit an outstanding count metric, and know exactly which items remain unconfirmed.

- ACK: mark publish confirmed **per broker guarantees**.
- NACK or return: handle per routing/reliability contract.
- Timeout, lost channel/connection: record **uncertain outcome**, never automatically mark "definitely failed."

While new messages continue publishing on the same channel, waiting for confirms at an arbitrary moment **does not cover work accepted afterward**. Closing admission and coordinating workers must complete before treating confirm waiting as a session barrier.

### Step 4 — Close in order and within deadline

Only after settling outcomes for relevant items should you close **publisher channel → physical connection → application** (or let the framework manage lifecycles cleanly). If the deadline expires, **halt cleanly and recover from durable storage** instead of waiting forever.

Never close a connection while publishing threads still actively use its channels; nor should you use `connection.abort()` as the first step of graceful shutdown. Aborting/severing sockets is a **last resort** when draining fails or rapid exit is forced, leaving uncertain-outcome publishes behind.

## 4. Publisher confirms: what does "wait for all" mean?

In AMQP 0-9-1, publishers enable confirm mode on a **channel** with `confirmSelect()`. Each publish on the channel gets a client-tracked **sequence number**; the broker can send ACK/NACK for a single sequence or **multiple sequences** via the `multiple` flag.

### 4.1. Three ways to track confirms

| Approach | How it works | Pros | Cons |
| --- | --- | --- | --- |
| `waitForConfirmsOrDie(timeout)` | Waits for confirms of publishes already issued on the channel in scope | Simple for **single-thread** publishers, finite batches | Blocks thread; does not maintain durable per-event status |
| Confirm listener + sequence map | Stores `sequenceNo → eventId`, clears on ACK/NACK (handling `multiple`) | Efficient with many in-flight messages | Requires bounding map, handling races, timeouts, callbacks, reconnects |
| Spring AMQP `CorrelationData` futures/callbacks | Tracks outcomes by message ID on `RabbitTemplate` | Fits framework and async flows | Must manage open futures and interaction with returns/context close |

### 4.2. Waiting for confirms does not replace routing checks

Example:

```text
Publisher sends order.paid
      |
      +-- Exchange exists, yet no matching binding
      |      |
      |      +-- mandatory=false: may be dropped and still ACKed
      |      +-- mandatory=true: broker can send basic.return before ACK
      |
      +-- Exchange routes to matching queue
             |
             +-- Publisher confirm ACK when broker accepts per semantics
             +-- Consumer ACK is a separate event occurring later
```

**Note:** `mandatory=true` detects messages routed to **no queue** under applicable semantics. It **does not prove every expected queue** is bound. Verify topology and consumption flows separately.

### 4.3. Long waits and uncertain outcomes

A publisher sends `evt-42`, and the connection drops before confirm arrives. Two histories produce the same symptom:

- Broker **never received** the message: zero copies in the queue.
- Broker **received and persisted** the message, yet confirm never reached the client: message is already in the queue.

Therefore, **confirm timeout ≠ message not sent**. Retrying after timeout can produce duplicate messages. For critical business flows, use a stable `eventId`, **idempotent consumers**, transactional outbox, and state reconciliation for practical reliability.

## 5. Java client example: single-thread publisher with a bounded buffer

The example below combines an **admission gate**, bounded buffer, single-thread channel owner, publisher confirms, and deadline-bounded stop. To keep focus on lifecycle, it **does not** implement an outbox or persist the RAM buffer; in critical systems, add durable storage to recover unknown-state messages.

### 5.1. Design approach

A `DrainingPublisher` holds:

- `ArrayBlockingQueue`: accepts only a bounded number of jobs.
- `gate`: lock protecting checking `accepting` and calling `queue.offer(...)` **atomically together**.
- `Thread sender`: the **sole thread** calling `basicPublish` on the channel.
- `channel.confirmSelect()`: enables publisher confirms before publishing.
- `waitForConfirmsOrDie(...)`: waits for the entire sent batch before thread exit.
- `stopGracefully(deadline)`: stops intake, awaits sender, then closes resources or handles timeout.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

public final class DrainingPublisher {
    public record Event(String eventId, byte[] payload) {}
    public enum StopStatus { CONFIRMED, NEEDS_RECONCILIATION, TIMED_OUT }

    private final Object gate = new Object();
    private final BlockingQueue<Event> buffer = new ArrayBlockingQueue<>(500);
    private final Set<String> returnedIds = ConcurrentHashMap.newKeySet();
    private final Connection connection;
    private final Channel channel;
    private final Thread sender;

    private volatile boolean accepting = true;
    private volatile Throwable sendFailure;

    public DrainingPublisher(ConnectionFactory factory) throws Exception {
        connection = factory.newConnection("orders-api/publisher");
        channel = connection.createChannel();
        channel.confirmSelect();

        // Completely unroutable messages may be returned before confirm ACK.
        channel.addReturnListener(
                (code, reason, exchange, routingKey, properties, body) -> {
                    returnedIds.add(properties.getMessageId());
                });

        sender = new Thread(this::sendLoop, "rabbit-publisher-sender");
        sender.start();
    }

    // false: system is stopping or buffer is full.
    public boolean tryPublish(Event event) {
        synchronized (gate) {
            return accepting && buffer.offer(event);
        }
    }

    private void sendLoop() {
        try {
            while (true) {
                Event event = buffer.poll(100, TimeUnit.MILLISECONDS);
                if (event != null) {
                    AMQP.BasicProperties properties =
                            new AMQP.BasicProperties.Builder()
                                    .messageId(event.eventId())
                                    .deliveryMode(2) // persistent
                                    .build();
                    channel.basicPublish(
                            "orders.events",
                            "order.created",
                            true, // mandatory
                            properties,
                            event.payload());
                } else if (!accepting && buffer.isEmpty()) {
                    break;
                }
            }
            // No other thread publishes to this channel.
            channel.waitForConfirmsOrDie(15_000);
        } catch (Exception failure) {
            sendFailure = failure;
        }
    }

    public StopStatus stopGracefully(Duration deadline)
            throws InterruptedException {
        if (deadline.isNegative() || deadline.isZero()) {
            throw new IllegalArgumentException("Deadline must be positive");
        }
        // Lock prevents race between enqueueing and closing intake.
        synchronized (gate) {
            accepting = false;
        }

        try {
            // Java's join(0) means wait forever, so avoid it!
            sender.join(Math.max(1, deadline.toMillis()));
        } catch (InterruptedException interrupted) {
            connection.abort();
            sender.interrupt();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
        if (sender.isAlive()) {
            // Deadline expired: publish states are no longer guaranteed.
            connection.abort();
            sender.interrupt();
            return StopStatus.TIMED_OUT;
        }

        StopStatus status = sendFailure == null && returnedIds.isEmpty()
                ? StopStatus.CONFIRMED
                : StopStatus.NEEDS_RECONCILIATION;
        // Close only after sender stopped using the channel.
        try {
            channel.close();
        } catch (Exception closingFailure) {
            // Even if confirms arrived, log/meter close errors.
            System.err.println("RabbitMQ channel close: " + closingFailure);
        }
        try {
            connection.close();
        } catch (Exception closingFailure) {
            System.err.println("RabbitMQ connection close: " + closingFailure);
            connection.abort();
        }
        return status;
    }
}
```

Usage example (assumes topology already exists with publish permissions):

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setUsername(System.getenv("RABBITMQ_USER"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

DrainingPublisher publisher = new DrainingPublisher(factory);
boolean accepted = publisher.tryPublish(
        new DrainingPublisher.Event(
                "evt-100",
                "{\"eventId\":\"evt-100\"}".getBytes(
                        java.nio.charset.StandardCharsets.UTF_8)));

if (!accepted) {
    // Do not return "accepted" unless persisted durably elsewhere.
    throw new IllegalStateException("Publisher draining or buffer full");
}

// Example: invoked from app shutdown orchestrator, not per request.
DrainingPublisher.StopStatus status =
        publisher.stopGracefully(Duration.ofSeconds(20));
System.out.println("Publisher shutdown result: " + status);
```

### 5.2. Reading the example's limitations accurately

**The sample proves shutdown ordering, not a complete production publisher.**

1. **RAM buffer is non-durable:** a JVM crash or `SIGKILL` loses unpersisted items; returning `tryPublish() == true` is insufficient to promise "work is safely stored." If API contracts require that guarantee, write to a DB outbox/job store before returning success.
2. **Batch confirm, not per-event reconciliation:** `waitForConfirmsOrDie` reports pass or fail for the channel batch; on error/timeout, you need to know each pending `eventId` from a durable source. An in-heap `Set` of returns cannot survive restarts.
3. **Return does not mean NACK:** `mandatory=true` triggering a return callback indicates unrouted routing; ACK may still occur. The example flags the whole session `NEEDS_RECONCILIATION` on any return rather than claiming every item succeeded.
4. **Deadlines must span multiple stages:** `join` in the example bounds only the sender thread; closing channels/connections afterward still takes time. Real systems allocate budgets per phase and track an overall deadline.
5. **Channel belongs to one thread:** only `sender` calls publish and wait-for-confirms, preventing request threads from publishing concurrently onto the same channel. The return listener runs in client callback context, updating only a thread-safe ID set.
6. **On force-abort:** `connection.abort()` in the timeout branch is not a graceful close. Unconfirmed messages may already have been accepted by the broker; the app must reconcile and retry idempotently.
7. **Connectivity edge cases:** handle connection initialization failures, reconnect/automatic recovery, telemetry, network timeouts, and missing callbacks. These failures cannot be inferred solely from buffer state.

If using **multiple publishing channels**, track outstanding confirms and drain barriers **per channel**; `waitForConfirmsOrDie()` on channel A proves nothing about channel B.

## 6. Tracking asynchronous publishes individually by sequence number

In high-throughput publishers, waiting synchronously on a batch can be inefficient. A common pattern maintains a `sequenceNo → eventId` map for all unconfirmed publishes and handles callbacks as the broker emits ACK/NACK.

Conceptual skeleton with the RabbitMQ Java client:

```java
import com.rabbitmq.client.Channel;
import java.util.NavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

NavigableMap<Long, String> outstanding =
        new ConcurrentSkipListMap<>();
channel.confirmSelect();

channel.addConfirmListener(
        (deliveryTag, multiple) -> {
            if (multiple) {
                // ACK all outstanding sequences <= deliveryTag.
                outstanding.headMap(deliveryTag, true).clear();
            } else {
                outstanding.remove(deliveryTag);
            }
        },
        (deliveryTag, multiple) -> {
            // Before removing, push NACKed events to retry/alert system.
            if (multiple) {
                var failed = new java.util.ArrayList<>(
                        outstanding.headMap(deliveryTag, true).values());
                recordPublishFailures(failed);
                outstanding.headMap(deliveryTag, true).clear();
            } else {
                String eventId = outstanding.remove(deliveryTag);
                recordPublishFailure(eventId);
            }
        });

// Must run seq fetch + map put + publish on the channel-owning thread:
long sequence = channel.getNextPublishSeqNo();
outstanding.put(sequence, eventId);
channel.basicPublish(exchange, routingKey, true, properties, body);
```

`recordPublishFailure(...)` and `recordPublishFailures(...)` in the skeleton are **business hooks you must implement yourself**; this is not a standalone runnable program. For production:

- Avoid heavy I/O or synchronous DB calls inside confirm callbacks: enqueue completion/reconciliation work to a managed executor.
- **Never treat `headMap().clear()` as a transaction between the memory map and DB.** If a crash strikes between the callback and updating the outbox, the system still needs reconciliation/retries.
- Control races between the publishing thread, callbacks, and map teardown; bind sequences strictly to **a single channel/session**.
- Bound **in-flight** message counts, rejecting admission or applying backpressure when the map nears its cap.
- When a connection/channel reconnects, sequence numbers and channel generations change; never carry an old channel's sequence numbers onto a new channel. Use durable `eventId`s to reconcile across sessions.
- If `basicPublish` throws or times out, **never simply delete the event from durable storage as "unsent"**; an unknown state may exist.

A graceful shutdown sequence for this model: **stop new emitters → finish publish loop → wait for outstanding map to empty or hit deadline → persist any undecided items → close channel/connection**. Never rely solely on `outstanding.isEmpty()` while other threads can still publish more items.

## 7. Spring AMQP: `RabbitTemplate`, confirms, and lifecycle

In Spring Boot, `RabbitTemplate` usually publishes through `CachingConnectionFactory`. Channels may be cached and reused. Therefore, closing `ApplicationContext` or calling `CachingConnectionFactory.destroy()` **before** waiting for relevant confirms can strip the app of its chance to receive send results.

### 7.1. Enabling publisher confirms and returns

With Spring Boot/Spring AMQP supporting these settings, e.g.:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5672,rabbit-b.internal:5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Verify these properties against your **library version and how `ConnectionFactory` is constructed**. If the app manually instantiates multiple `CachingConnectionFactory` beans, do not assume auto-configuration properties apply automatically to every factory. `mandatory` and returns detect unroutables; confirms acknowledge publishing; they solve two different requirements.

### 7.2. Tracking `CorrelationData` on publish

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;

@Service
public class ConfirmTrackingPublisher {
    private final RabbitTemplate template;
    private final ConcurrentHashMap<String,
            CompletableFuture<CorrelationData.Confirm>> inFlight =
            new ConcurrentHashMap<>();

    public ConfirmTrackingPublisher(RabbitTemplate template) {
        this.template = template;
    }

    // Call only after admission layer confirmed system still accepts work.
    public void send(String eventId, Object event) {
        CorrelationData correlation = new CorrelationData(eventId);
        inFlight.put(eventId, correlation.getFuture());

        try {
            template.convertAndSend(
                    "orders.events",
                    "order.created",
                    event,
                    correlation);
        } catch (RuntimeException error) {
            // Persist unknown outcome to outbox/job store before continuing.
            inFlight.remove(eventId);
            throw error;
        }

        correlation.getFuture().whenComplete((confirm, error) -> {
            try {
                if (error != null || confirm == null || !confirm.isAck()
                        || correlation.getReturned() != null) {
                    recordForReconciliation(eventId, error);
                } else {
                    markConfirmed(eventId);
                }
            } finally {
                inFlight.remove(eventId, correlation.getFuture());
            }
        });
    }

    private void markConfirmed(String eventId) {
        // Must implement durable outbox/job store update.
    }

    private void recordForReconciliation(String eventId, Throwable error) {
        // Must implement retry/alert and handle uncertain outcomes.
    }
}
```

The code demonstrates **tracking** via `CorrelationData` in Spring AMQP supporting `getFuture()` and `getReturned()`. To become a production publisher, add:

- **An admission gate** shared with the shutdown coordinator, preventing enqueueing after snapshotting pending futures.
- **Uniqueness of in-flight `eventId`s**; overwriting with the same ID drops the handle to the prior publish.
- **Persist state before reporting success**, preventing DB callback failures from leaving the system thinking the message finished.
- **Per-future timeouts**, handling failed futures and persisting uncertain outcomes.
- **In-flight and callback resource bounds**; avoid unbounded maps or executors.
- **Managed message converters and schemas**: a Java object does not guarantee a valid JSON contract without a configured converter.

**Specifically:** `inFlight.remove()` only means no longer tracked in RAM, **not** proof the outbox was marked confirmed successfully. If the callback fails writing to the DB, recovery from durable records must still exist. The sample intentionally leaves business persistence methods empty.

### 7.3. Waiting for futures before Spring tears down resources

A coordinator can execute, after **closing the admission gate and waiting for active publishing threads to drain**:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

void awaitPendingConfirms(
        List<CompletableFuture<?>> snapshot,
        Duration deadline) throws Exception {
    CompletableFuture<?> combined = CompletableFuture.allOf(
            snapshot.toArray(new CompletableFuture[0]));
    combined.get(deadline.toMillis(), TimeUnit.MILLISECONDS);
}
```

This is a **helper taking a snapshot captured at the right moment by the coordinator**. Calling `allOf` on a snapshot while request threads can still add futures **does not** ensure full draining. After waiting, inspect each `Confirm.isAck()`, returned messages, and durable persistence; `CompletableFuture` completing **does not equal confirm ACK**.

The Spring shutdown order should be:

1. Flip readiness/admission so no new publish work is accepted.
2. Wait for active requests/producers or persist them to outbox.
3. Stop scheduled publish relays after in-progress work concludes cleanly.
4. Wait for confirm futures and handle ACK/NACK/return/timeout outcomes.
5. **Afterward** let Spring destroy `RabbitTemplate`, `CachingConnectionFactory`, and `ApplicationContext` per lifecycle.

`@PreDestroy` can serve as a final line of defense, yet a single callback **does not guarantee** the web server, schedulers, and remaining beans stopped accepting work in the right order. For complex systems, use an explicit coordinator/lifecycle (e.g., `SmartLifecycle` with tested phases and dependencies) to shut admission before RabbitMQ connections close.

## 8. Why is an outbox the foundation for truly reliable shutdown?

Suppose an HTTP API receives an order update, commits to DB, and calls the publisher to emit `order.paid`. If the message sits only in publisher RAM, the process can be killed right after DB commit yet before the message reaches RabbitMQ. Even with a great graceful shutdown design, power loss, OOM, `SIGKILL`, or node termination can bypass normal stop hooks.

**Transactional outbox** closes this gap: the app writes **business data and event emission intent** in the same DB transaction, and a separate relay reads unsent records to publish to RabbitMQ.

```mermaid
sequenceDiagram
    participant Req as HTTP request
    participant DB as Database
    participant Relay as Outbox relay
    participant MQ as RabbitMQ
    participant C as Consumer
    Req->>DB: Transaction: update order + insert outbox(evt-42)
    DB-->>Req: Commit succeeded
    Req-->>Req: Return durable acceptance response
    Relay->>DB: Fetch PENDING outbox
    Relay->>MQ: basic.publish(evt-42)
    MQ-->>Relay: publisher confirm ACK
    Relay->>DB: Mark evt-42 confirmed
    MQ->>C: Deliver evt-42
    C->>C: Idempotent processing
    C->>MQ: consumer basic.ack
```

If the relay is stopped:

- Unsent outbox records **stay in the DB** for the next relay session to pick up.
- Events published yet not marked confirmed may be resent, because the relay cannot tell whether the previous attempt succeeded.
- Consumers must use `eventId`/business keys and durable constraints to **prevent duplicate effects**, instead of expecting RabbitMQ to filter every resend.

### Suggested outbox states

| State | Meaning | During shutdown |
| --- | --- | --- |
| `PENDING` | Record not yet started publishing | Left for next relay session |
| `SENDING` / leased | Claimed by worker for publishing | Wait for confirm within deadline; lease must expire/reclaim if worker dies |
| `CONFIRMED` | Publisher confirm ACK and routing met requirements | No resend needed per policy |
| `RETRYABLE` | Known to need retry, with backoff | Await retry schedule |
| `UNKNOWN` | Timeout/disconnect, uncertain if broker received | Reconcile or retry idempotently |
| `FAILED_FINAL` | Unsendable due to contract/routing/validation bug | Alert and handle manually, no tight retries |

States are an **application design**, not fields RabbitMQ generates. If using leases across multiple relay replicas, guarantee **at most one worker claims each record at any valid moment**, leases expire, and stale workers cannot overwrite status after losing ownership.

### Distinguish "RabbitMQ ACK" from "DB commit"

An outbox does not turn RabbitMQ and the database into a single atomic distributed transaction:

1. The broker can ACK.
2. The relay crashes before updating the outbox to `CONFIRMED`.
3. A new relay sees the record still pending and republishes.

That is why **at-least-once + idempotency** is usually the practical implementation goal. In payments, "never charge twice" must be protected by **idempotency keys and business data constraints**, not solely by graceful publisher shutdown.

## 9. Deadlines, `SIGTERM`, and Kubernetes

Orchestrators do not wait forever. In Kubernetes, when a Pod terminates, termination has a **grace period**; `preStop` hooks (if any) and container teardown draw from **the same time budget**. Once the budget expires, the process can be forcefully killed, cutting off remaining Java callbacks.

Typical plan:

```text
Pod termination requested
    |
    +-- Remove Pod from traffic / fail readiness
    |
    +-- Stop accepting new publish work
    |
    +-- Wait for in-flight accepted requests and running outbox relay
    |
    +-- Wait for publisher confirms up to internal deadline
    |
    +-- Close channel/connection, flush metrics, exit
    |
    +-- Grace period expired? Runtime may force-kill
```

### 9.1. Partition time budgets; do not spend the entire grace period waiting on confirms

Suppose a Pod has `terminationGracePeriodSeconds: 45`. That is the **total shutdown budget**, not a promise the Java publisher gets 45 full seconds solely to wait for confirms. Subtract time for:

| Phase | Illustrative budget |
| --- | ---: |
| Close admission/readiness, stop new traffic | 5 seconds |
| Let in-flight HTTP requests, job executors, and outbox relay finish | 15 seconds |
| Wait for remaining outstanding confirms | 15 seconds |
| Close connection, export telemetry, and flush buffers safely | 5 seconds |
| Safety margin | 5 seconds |
| **Total** | **45 seconds** |

Numbers are illustrative only. Measure real latency, quorum queue publish/confirm times, peak load, and slow network scenarios before selecting deadlines.

### 9.2. Related deployment configuration

```yaml
# PodSpec/Deployment excerpt, not a complete Kubernetes manifest.
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders-api
          image: example/orders-api:stable
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

When switching to `DRAINING`, `/ready` should report **not ready for new requests** per ingress/service design. Yet changing readiness **does not mean all old connections/requests have left the Pod immediately**; coordinate with HTTP server shutdown, load balancers, ingress, and the in-app admission gate.

If using a `preStop` hook, avoid arbitrarily long sleeps: hook duration **also consumes the grace period**, leaving Java less time to work. With scheduled jobs or consumers that also publish, stop receiving new deliveries/jobs in an order coordinated with publisher draining.

### 9.3. Be careful when an application has both consumers and publishers

A consumer might process an input message and then **publish the next event**:

```text
RabbitMQ input queue --> Consumer handler --> Database --> Publisher --> RabbitMQ output exchange
```

If the publisher closes admission **before** stopping input deliveries and waiting for active handlers, a handler can finish its DB write yet fail emitting the output event. That is a lifecycle ordering bug.

Safer sequence for this pipeline:

1. Stop accepting **new deliveries/jobs** at the consumer or scheduler.
2. Let active handlers complete or ensure business transaction + outbox committed; ACK input deliveries per contract.
3. Stop the outbox relay from taking new batches.
4. Drain remaining output publishes and wait for confirms.
5. Finally close the RabbitMQ publisher connection and related beans.

If sharing **one physical connection** for consuming and publishing, test close order thoroughly. In high-load systems, separating publish and consume connections helps prevent publisher blocking from resource alarms from hindering consumer ACKs and complicating shutdown.

## 10. When to keep waiting, retry, or exit with uncertain state?

Shutdown can stall due to network partitions, unavailable RabbitMQ nodes, quorum queues lacking a replica majority, or resource alarms blocking publishers. A sound stop mechanism needs **a deadline and fallback handling**.

| Event during drain | What can be concluded? | Appropriate action |
| --- | --- | --- |
| All messages sent, confirm ACKed, no unexpected returns | Batch publish portion confirmed by broker per contract | Persist confirmed state and close connection |
| Publisher confirm NACK occurred | Broker rejected confirming the publish | Record retry/failure by `eventId`, never treat as success |
| `basic.return` with `mandatory=true` | Message unrouted per return semantics | Inspect exchange/bindings/AE; do not merely wait longer |
| Confirm future completed exceptionally | No successful confirmation | Persist uncertain outcome or retry by error type |
| Confirm timeout | Broker **may** have received message | Persist `UNKNOWN`, idempotent retry or reconcile |
| Channel/connection closed mid-batch | Unconfirmed messages and possibly buffered items remain | Recover from outbox; never assume entire batch definitely failed |
| `connection.blocked` due to memory/disk alarm | Broker is throttling publishers | Reduce inflow, avoid reconnect storms; bound wait time |
| Quorum queue lacks quorum | Cannot confirm publishes normally | Inspect members/leader/quorum and outbox |
| Pod shutdown deadline expired | Hook may be force-killed | Preserve jobs/outbox, emit incomplete metric, exit cleanly |

### `connection.blocked` differs from disconnect

RabbitMQ can temporarily block publishing connections when a node/cluster hits a **memory or disk alarm**. Sockets may remain open while publishes/confirms stall or make no progress. Respond by **throttling sends, waiting for alarms to clear, and preserving the outbox**; repeatedly opening new connections to other nodes **will not clear** cluster-wide alarms.

If waiting while blocked threatens the deadline, end the session with unconfirmed events left in `UNKNOWN`/`RETRYABLE` inside durable storage. Never turn shutdown into a tight retry loop that adds even more load to a resource-starved broker.

## 11. Backpressure and bounding in-flight messages for predictable shutdown

A publisher holding 200,000 messages awaiting confirms cannot stop quickly. Enforcing load limits during normal **RUNNING** state makes shutdown durations predictable.

Limits to consider:

- **Bounded inbound queue:** cap accepted work in RAM awaiting publish.
- **Maximum in-flight confirms:** stop sending more when outstanding hits threshold.
- **Batch size:** tune how many messages publish before waiting on confirms, balancing throughput and latency.
- **Publisher concurrency:** manage channels properly; avoid unbounded threads/connections.
- **Max message size:** for large files, consider sending an **object storage reference** instead of oversized payloads.
- **Multi-layer timeouts:** request admission, publish, confirm, cleanup, and overall deadline.
- **SLO:** max age of an outbox record, average/p95/p99 drain duration, unconfirmed items at Pod stop.

Illustrative estimate:

- Buffer holds **300 messages**.
- Publisher reliably pushes **100 messages/second** to broker.
- Broker then needs extra time to confirm in-flight messages.

Draining the buffer alone needs about **3 seconds** at steady speed, **before** counting network, confirms, resource alarms, cluster failovers, or retries. With only a 2-second grace period, the stop plan is unrealistic. Shrinking RAM buffers and keeping a durable outbox lets publishers stop sooner without losing unfinished work.

Never take normal-state throughput as a hard shutdown guarantee: deployments often coincide with traffic bursts, connection recoveries, or rolling broker upgrades.

## 12. Monitoring: how do you know the publisher stopped cleanly?

A log line `RabbitMQ connection closed` does not tell you all messages were confirmed. Observe **accepted input, sent output, unresolved outcomes, and drain latency**.

| Signal group | Suggested metrics/logs | Meaning during shutdown |
| --- | --- | --- |
| Admission | `publisher_accepting`, rejected requests while `DRAINING` | Verifies no new work entered after stop time |
| Buffer | `publisher_buffer_depth`, oldest message age | Shows if accepted messages remain unsent |
| In-flight | `publisher_unconfirmed_count`, oldest unconfirmed age | Shows if sent publishes still await confirms |
| Confirms | ACK/NACK counts, confirm latency p95/p99 | Shows if broker responds steadily |
| Routing | `basic.return` count, exchange/routingKey | Shows misrouted or unbound messages |
| Outbox | `pending`, `sending`, `confirmed`, `unknown`, relay lag | Shows what needs recovery after shutdown |
| Connection | blocked/unblocked, disconnect/reconnect | Separates broker backpressure from network faults |
| Shutdown | `drain_started_at`, `drain_duration`, outcome, deadline exceeded | Evaluates whether grace period suffices |
| Business | Undelivered events, unfinished jobs, DLQ depth | Shows end-to-end impact beyond TCP state |

Example log **without sensitive payloads**:

```text
INFO publisher-shutdown-start service=orders-api instance=orders-7df
     phase=DRAINING buffer=144 unconfirmed=26 deadlineMs=20000
INFO publisher-drain-progress buffer=0 unconfirmed=4 confirmP95Ms=190
WARN publisher-shutdown-outcome status=UNKNOWN pendingOutbox=4
     returned=0 elapsedMs=20000 reason=confirm-timeout
INFO publisher-connection-closed service=orders-api instance=orders-7df
```

Numbers are illustrative. `UNKNOWN pendingOutbox=4` must reside in **DB/outbox**, not solely in logs. Avoid putting passwords, tokens, PII, full payloads, or presigned URLs into logs; bound metric cardinality by not tagging per `eventId`.

### Success signals of a shutdown session

A **successful confirmed-drain** outcome should satisfy:

1. No thread/job can admit more work into that publisher session.
2. Internal buffers emptied or remaining work is durably saved for a later session.
3. Every message needing emission received its confirm/routing outcome or was persisted as unknown for recovery.
4. No publish activity remains on channels about to close.
5. Connections closed after completing the prior steps.

**`publisher_unconfirmed_count=0` is necessary yet insufficient**: it can hit 0 simply because a channel closed and the app wiped its pending map while events went unreconciled. Inspect **final state counts in durable storage**.

## 13. Runbook for deployments and unclean shutdowns

### 13.1. Pre-rollout checks

Verify:

- Publishers enabled **publisher confirms**, plus `mandatory`/returns where routing contracts require them.
- A mechanism identifies messages **accepted by the app yet unconfirmed**.
- One admission gate covers all send paths: HTTP handlers, scheduled jobs, background tasks, and relays.
- Buffers/in-flight are bounded; no producer bypasses the coordinator on a rogue channel.
- Orchestrator grace period is long enough, readiness reflects `DRAINING`, and shutdown duration was tested under high load.
- Uncertain-outcome sends can **replay safely** via outbox/event ID/idempotent consumers.
- Queues/cluster, vhost permissions, and broker health look good; avoid deploying mid-resource-alarm without a plan.

### 13.2. On receiving a stop request

```text
T0    Log shutdown started + final deadline
T1    Flip readiness / block all new publish admissions
T2    Stop taking new deliveries/jobs; let active handlers reach clean completion
T3    Let sender/relay flush accepted batch or leave outbox PENDING
T4    Wait for confirms/returns within remaining time
T5    Persist ACK, NACK, RETURN, UNKNOWN by eventId in durable store
T6    Stop sender, close channel then connection
T7    Flush metrics/exit status and terminate process
```

Steps T3–T5 can run concurrently via callbacks by design; the timeline lists **conditions to satisfy before claiming a clean stop**, not strictly sequential blocking steps.

### 13.3. If the deadline expires with outstanding items left

At minimum:

1. Record pending count and IDs/outbox records needing recovery.
2. **Never mark them `CONFIRMED`** without verified confirmation.
3. Ensure another session/replica can claim them after lease expiry or via reconciliation.
4. Close/abort connections within remaining budget, preparing for orchestrator process kill.
5. After restart, replay with backoff and idempotency; monitor duplicates and business state.
6. Analyze root cause: missing quorum, memory/disk alarm, network partition, oversized publisher batch, confirm latency, or stuck drain logic.

**Never fabricate an ACK just to make dashboards look clean.** "Safe exit" can mean **stopping the publisher session with a durably recorded set of outbox rows needing recovery**, rather than forcing every message to confirm before the JVM exits.

## 14. Testing graceful shutdown in a test environment

Test suites should target a **development/test** RabbitMQ, dedicated vhost, without touching business messages. Distinguish **confirmed-drain outcomes** from **crash resilience**.

### Case A — Stopping with items in buffer

1. Create a publisher with a bounded buffer and send a multi-message batch with unique `eventId`s.
2. Trigger shutdown while the buffer still holds messages.
3. Immediately after closing the gate, try submitting a new message: it must be **rejected**, with no event silently accepted.
4. Wait for drain up to deadline; verify IDs were published/confirmed or stayed in the outbox.
5. Verify no event was marked confirmed without actually receiving an ACK.

**Expected:** the worker never drops already-accepted work just because the app switched to `DRAINING`; the RAM queue drains empty or the outbox preserves unsent data.

### Case B — Slow publisher confirms

1. In a lab, create controlled load or simulation causing late confirms.
2. Watch `unconfirmed` count during shutdown.
3. Verify the publisher **does not close the connection as soon as the buffer empties**.
4. When confirms arrive within deadline, status transitions to confirmed.
5. Past deadline, unsettled items are recorded `UNKNOWN` for later handling, not marked definitely failed.

**Expected:** always enforces a **finite timeout** and produces accurate outcomes for ACK, NACK, and `UNKNOWN`.

### Case C — Exchange with no matching route

1. Create a test exchange with no binding for the test routing key.
2. Publish with `mandatory=true` and confirms enabled.
3. Observe `basic.return` and confirm result.
4. Verify the publisher does not treat "confirm ACK" as proof the message reached the business queue.

**Expected:** returned messages are recorded and handled per appropriate routing/retry config.

### Case D — Connection lost while messages are unconfirmed

1. In an isolated test environment, create outbox messages and start publishing.
2. Simulate severing the connection while outcomes remain undetermined (never on a production cluster).
3. Verify outbox records are not arbitrarily marked confirmed.
4. Restart the relay, allow resending with the **same `eventId`**.
5. Verify the idempotent consumer does not execute business effects twice.

**Expected:** zero loss of durably persisted events and no uncontrolled duplicate effects.

### Case E — Rolling deployment with both consumer and publisher

1. Consumer processes a delivery and emits an output event.
2. Stop the Pod while the handler is still running.
3. Verify stop order: **stop taking new deliveries → handler finishes/writes outbox → drain publisher**.
4. Verify "handler ACKed input yet lost output event" never occurs.

**Expected:** consumer ACKs follow the business contract; with DB+outbox, commit work/output intent before ACKing input to recover across restarts.

### Case F — `terminationGracePeriodSeconds` expires

1. Set a test deadline intentionally **shorter** than expected drain time.
2. Verify the app returns `TIMED_OUT`/`UNKNOWN` instead of hanging forever.
3. Simulate force-kill in an isolated environment.
4. After restart, verify the outbox replays and durably accepted work is not lost.

**Expected:** graceful shutdown is tuned to minimize unfinished work, **not** a guarantee the process always gets to finish every hook.

### Case G — Cluster under resource alarm

On a test broker, simulate a memory/disk alarm in a **controlled** way within safe limits, or use mocks/configs causing slow confirms; never fill a shared volume. Verify the publisher throttles inflow, avoids reconnect storms, preserves the outbox, and stops within deadline.

**Expected:** never turns a broker incident into a retry/reconnect loop piling on additional load.

## 15. Common implementation mistakes

| Anti-pattern | Problem | Alternative |
| --- | --- | --- |
| Calling `connection.close()` right on SIGTERM | Loses chance to send buffer/receive confirms | Close intake, drain, then close |
| Waiting only for `buffer.isEmpty()` | Already-sent messages may still await confirms | Track **both buffer and in-flight** |
| Waiting only for `unconfirmed == 0` | Items remain in internal queue un-published; or map cleared on error | Check whole pipeline and durable outcomes |
| `Thread.sleep(5000)` then shutdown | Independent of actual state; can be either excessive or too short | Use signals, futures, latches, deadlines, metrics |
| Waiting for confirms forever | Pod killed at grace period | Finite timeout, outbox/reconcile |
| Opening and closing a connection per request | High handshake/I/O, confirms unmanaged | Reuse lifecycle-managed connections/channels |
| Immediately retrying every timeout | Can duplicate publishes, especially if broker accepted | Keep `eventId`, backoff, idempotent consumer |
| Treating `basic.return` as confirm NACK | Confuses routing with broker publish acceptance | Track returns and confirms separately |
| Forgetting to stop schedulers or HTTP intake | New messages sneak in after pending snapshot | Single admission gate coordinating all sources |
| Stopping publisher before consumers finish publishing | Handler's output event is lost | Stop input intake, drain handlers/outbox, then publisher |
| Relying on `@PreDestroy` without bean order control | ConnectionFactory may close early or mid-request | Lifecycle coordinator and integration tests |
| RAM-only pending map yet API returns success | JVM crash loses jobs broker never received | DB outbox or durable job store |
| Not monitoring returns/NACKs/UNKNOWN | False 100% "success" reporting | Track outcomes by event ID and alert |
| Force-aborting immediately on connection blocked | Ignores root resource issue and leaves undecided data | Backpressure, timeouts, and outbox preservation |

### "Done waiting" also depends on the API contract

Suppose `POST /orders` returns HTTP `200` right after `tryPublish` while the buffer lives only in RAM. If the process is killed before the sender delivers the message to the broker, the client saw success yet the message vanished. Two explicit contract models exist:

- **Durably accepted work:** the API returns success only after committing DB/outbox or a durable job store; the publisher can emit the event afterward.
- **Emitted with confirm:** the API can wait for RabbitMQ confirm before returning, with a timeout; on timeout, return an accurate outcome or `PENDING` status for client polling.

Each model trades off latency and reliability. Do not try to fix the gap merely by extending `terminationGracePeriodSeconds` while the API promises more than a RAM buffer can guarantee.

## 16. Exercises and review questions

### Exercise 1 — Distinguish three states

A publisher accepted 100 events: 20 in buffer, 15 called `basicPublish` yet unconfirmed, 65 received confirm ACK. Upon receiving `SIGTERM`, can it close the connection right away? Propose a stop order and criteria to confirm the remaining 35 events reached known outcomes.

### Exercise 2 — Confirm timeout

Event `evt-42` has an outbox record. The publisher sends the event and loses connection before receiving confirm. Explain why you **cannot conclude the broker never received it**, and design `eventId`/consumer idempotency so retries cause no duplicate effects.

### Exercise 3 — Multi-sequence ACK callback

A channel has outstanding sequences `{101, 102, 103, 104}`. The broker sends ACK with `deliveryTag=103, multiple=true`. Which sequences remain in the map? If NACK `104, multiple=false` arrives next, which event must the app persist and retry?

### Exercise 4 — Mandatory return

A publisher sends `order.shipped` to an existing exchange with no queue bound to that key. It receives `basic.return` and then confirm ACK. Did the publish satisfy "event must reach the Shipping queue"? Why not?

### Exercise 5 — Spring lifecycle

A `@Scheduled` method is still calling `RabbitTemplate.convertAndSend` while another bean's `@PreDestroy` already started awaiting `CorrelationData` futures. Point out the race condition and how an admission gate plus scheduler shutdown resolves it.

### Exercise 6 — Kubernetes grace period

A Pod has `terminationGracePeriodSeconds=30`; the endpoint takes 6 seconds to drain HTTP requests, the relay takes 15 seconds to publish its buffer, and confirms can take 12 seconds. Why is the total deadline **insufficient** in the worst case? Propose architectural improvements rather than just raising the grace period.

### Exercise 7 — Consumer that also publishes

A handler updated the DB and ACKed the input message, yet the publisher was already closed and could not emit the output event. What design makes this recoverable when the process is killed? Detail the order of outbox commit, input ACK, and output drain.

### Exercise 8 — Empirical verification

Build a test against an isolated RabbitMQ broker: send 500 uniquely ID'd events through a bounded buffer, issue stop mid-send, measure accepted/rejected/confirmed/unknown counts, and verify durably accepted events are never forgotten. Repeat with slow confirms and a short deadline.

**Key hints:** (1) drain buffer and 15 in-flight; (2) unknown + idempotent retry; (3) 104 remains, then handle NACK for 104; (4) return means unroutable; (5) close admission before snapshotting futures; (6) totals 33s, reduce outstanding and use outbox; (7) commit DB+outbox before ACKing input; (8) never declare PASS just from buffer size hitting 0.

## 17. Pre-production publisher checklist

| Question | Minimum criterion |
| --- | --- |
| Are `RUNNING/DRAINING/STOPPED` states and a gate blocking new publishes implemented? | Yes, shared across all entry points |
| Is it defined when a request counts as accepted? | After durable write or explicit contract commitment |
| Are bounded buffers/in-flight and backpressure in place? | Yes, matched to memory and throughput |
| Are publisher confirms enabled on the actual channel? | Yes, checking ACK/NACK and timeouts |
| Are `mandatory`/returns used when routing must be checked? | Yes, separating returns from confirms |
| Are IDs of waiting items tracked? | Yes, from durable storage for critical data |
| Is there a plan for confirm timeout/connection loss? | Yes, mark `UNKNOWN`, idempotent retry |
| Is stop ordering clear across HTTP, schedulers, consumers, and relays? | Yes, tested against races |
| Are shutdown timeouts and grace periods sufficient? | Yes, including close/telemetry time and margin |
| Is there a plan for force-kill/`SIGKILL`? | Yes, outbox/job store, lease expiry/recovery |
| Are queues, quorum, resource alarms, and confirm latency monitored? | Yes, with alerts and runbooks |
| Are mid-batch stops and rolling deployments tested? | Yes, in an isolated environment |
| Are duplicate events handled across restarts/retries? | Yes, via business-level idempotent consumers |

## 18. Summary

**Shutting down a publisher safely is more than just closing the AMQP connection.** An ordered stop must **stop accepting new work, drain accepted items, await publisher confirms/returns within a finite deadline, handle NACK/timeout/`UNKNOWN`, and only then close channels/connections**. With the Java client, use `waitForConfirmsOrDie` for finite batches or confirm listeners to track per-sequence; with Spring AMQP, use `CorrelationData` futures/callbacks and a lifecycle coordinator.

Even a flawless graceful shutdown **cannot protect against every crash**. If events cannot be lost, keep publish intent in a transactional outbox/job store, replay with the same `eventId`, and protect consumers with idempotency. Enforce load limits and design deadlines from normal operations; when Pods terminate or RabbitMQ gets blocked/loses quorum, unresolved events still have a safe path to recovery.

### References

- [RabbitMQ – Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm ACK/NACK, delivery tags, and consumer acknowledgement.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): publishing, unroutable messages, and publisher behavior.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failure scenarios and recovery.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publishing connections blocked during resource alarms.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, confirm listeners, publishing, and recovery.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): consult publisher confirms/returns, `CorrelationData`, and template configuration for your Spring AMQP version.
- [Kubernetes – Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod termination and grace periods.
