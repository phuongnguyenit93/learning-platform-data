# Bounding Unconfirmed Publishes and Persisting Pending State

## 1. The Problem: Producers Publish Faster Than the Broker Confirms

In a **Spring AMQP** system integrated with RabbitMQ, a producer uses `RabbitTemplate` to send messages to an exchange, the broker routes them via bindings into queues, and `@RabbitListener` processes them. To track send outcomes, the producer enables **publisher confirms** and **publisher returns**.

Suppose the application emits 2,000 events per second. The producer calls `convertAndSend(...)` very quickly, whereas the broker needs time to persist messages, replicate quorum queues, or handle disk pressure. If every publish creates a `CorrelationData` and a callback without bounding how many are awaiting confirmation, the application can accumulate massive amounts of:

- `CorrelationData` instances and uncompleted futures;
- metadata such as `eventId`, exchange, routing key, and send timestamp;
- payload copies for retries if the application keeps them in RAM;
- pending operations, work queues, and reconciliation obligations after a disconnect.

**Bounding unconfirmed publishes (bounded in-flight confirms)** puts a ceiling on the number of sends currently in the **"emitted but lacking a reliable final outcome"** state. Alongside it, **persisting pending state** lets the application know what to do with each event upon receiving ACK, NACK, return, timeout, or after a process restart.

These are **two distinct responsibilities**:

1. **Throttling rate and resources:** never issue unbounded sends while prior ones remain unconfirmed.
2. **Preserving unfinished work:** event state remains recoverable after network failures or crashes, rather than living solely in a `ConcurrentHashMap`.

This lesson in the **Confirms and Returns** chapter walks through the full design—from in-flight windows, Spring AMQP configuration, state tables, Java examples, and transactional outboxes to failure testing and production observability.

## 2. What Do Publisher Confirms and Returns Confirm?

### 2.1. Three Commonly Misinterpreted Signals

| Signal | Semantics | Conclusion you **must not** draw |
| --- | --- | --- |
| Publisher confirm **ACK** | The broker processed the publish under the guarantees of the exchange and target queues. | That `@RabbitListener` finished processing; that the message definitely reached the right business queue from ACK alone. |
| Publisher confirm **NACK** | The broker could not successfully process the publish. | That the consumer called `basicNack`; these are two independent stages. |
| `basic.return` (with `mandatory=true`) | The message could not be routed to a matching queue under return rules. | Broker NACK; a **returned** message can still receive a confirm **ACK**. |

For **mandatory** messages without a destination queue, RabbitMQ sends `basic.return` **before** the publisher confirm. Spring AMQP correlates the returned message with `CorrelationData`, allowing `getReturned()` to be checked when the confirm future completes provided callbacks finish within documented timing bounds.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer / RabbitTemplate
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: publish(eventId, attemptId)
    alt Routed successfully
        B->>Q: Enqueue message
        B-->>P: Publisher confirm ACK
    else No route, mandatory=true
        B-->>P: basic.return / NO_ROUTE
        B-->>P: Publisher confirm ACK
    else Broker could not complete publish
        B-->>P: Publisher confirm NACK
    else Network lost before confirm reaches producer
        Note over P,B: Outcome unknown
    end
~~~

A publisher confirm ACK **does not replace consumer acknowledgment**. When a listener commits to the database but loses its ACK, RabbitMQ may redeliver the message. Consumer-side **idempotency** remains essential even when the producer received a confirm.

### 2.2. CorrelationData and Two Types of IDs

Spring AMQP provides `org.springframework.amqp.rabbit.connection.CorrelationData` to tie **one publish attempt** to its confirm and return:

~~~java
String eventId = "evt-1001";                      // Logical event, kept constant on retry
String attemptId = java.util.UUID.randomUUID().toString(); // New ID per publish attempt

CorrelationData correlation = new CorrelationData(attemptId);
rabbitTemplate.convertAndSend(
        "orders.events", "order.created", "ORD-1001",
        message -> {
            message.getMessageProperties().setMessageId(eventId);
            return message;
        },
        correlation
);
~~~

Distinguish them:

- **`eventId/messageId`:** identifies the *business event*. Stays unchanged when resending the same event.
- **`attemptId` in `CorrelationData`:** identifies *one send attempt*. Changes on every retry so late confirms cannot be misattributed to a newer attempt.
- **`correlationId` on message properties:** can identify a workflow/request; not automatically the publisher's `CorrelationData`.

If a message is retried three times because the producer missed confirms, there will be **three attempt IDs** yet only **one event ID**. This separates *attempt-level monitoring* from *event-level deduplication*.

## 3. What Does an "In-Flight" Publish Mean?

To the sender, an **in-flight** publish is a send admitted into the publish pipeline that **has not yet reached a terminal handling decision** under application policy.

~~~text
READY -> ACQUIRE_SLOT -> REGISTER_PENDING -> SEND
                                           |
                  +------------------------+-------------------+
                  |                        |                   |
               CONFIRM ACK              CONFIRM NACK       TIMEOUT/LOST
                  |                        |                   |
          CHECK RETURNED MESSAGE          RETRYABLE?        UNKNOWN
                  |                        |                   |
          CONFIRMED / UNROUTABLE          RETRY             RECONCILE
                  |
             RELEASE_SLOT
~~~

One way to count the send window:

\[
\text{inFlight} = \text{attempts that acquired a slot} - \text{attempts that released their slot}
\]

If the limit is `maxInFlight=200`, at most **200 attempts may hold slots** at once—not 200 total messages inside RabbitMQ. This cap **lives in the producer** and is completely distinct from:

| Setting | Function |
| --- | --- |
| Application `maxInFlight` | Limits how many publish attempts the producer tracks concurrently. **Self-implemented** via semaphore/queue/worker pool. |
| `spring.rabbitmq.cache.channel.size` | Number of idle channels cached; can act as a channel limit when checkout timeout is enabled. **Not automatically the app's unconfirmed-event cap.** |
| RabbitMQ `channel_max` | Maximum AMQP channels negotiated per connection. |
| `spring.rabbitmq.listener.simple.prefetch` | Unacked deliveries on the **consumer** via QoS; does not cap publisher confirms. |
| `RabbitTemplate.replyTimeout` | Request/reply RPC timeout; **not** a per-event publisher confirm deadline. |
| `CorrelationData.getFuture()` | Future for one attempt's outcome; **does not create a bounded window itself**. |

**Scope note:** in Spring AMQP, `RabbitTemplate` operations usually borrow channels from `CachingConnectionFactory`; holding or caching channels while awaiting confirms is separate from **the ceiling on concurrent producer work**. Never use channel counts as a substitute for an `inFlight` gauge.

## 4. Why Must Unconfirmed Attempts Be Bounded?

### 4.1. Without a Cap

~~~text
Publisher                  RabbitMQ
  send 1  -------------------->
  send 2  -------------------->
  send 3  -------------------->   Broker processing slowly
  ...                                 |
  send 100_000  ---------------->      |

Producer holds massive numbers of futures/pending entries
-> heap pressure -> GC -> timeouts -> reconnects -> retry storm
~~~

Making callbacks asynchronous **does not create backpressure automatically**. A producer can keep emitting messages and accumulating RAM state faster than confirmations return; failures may surface long after individual `convertAndSend` calls returned.

### 4.2. Bounded In-Flight Window

~~~mermaid
flowchart LR
    SRC["Outbox / event stream"]
    SLOT{"Slot available in<br/>in-flight window?"}
    SEND["RabbitTemplate<br/>publish"]
    WAIT["Pending map<br/>attemptId → metadata"]
    RESULT["Confirm / Return<br/>or deadline"]
    NEXT["Release / reconcile"]
    PAUSE["Wait / backpressure<br/>stop creating new attempts"]
    SRC --> SLOT
    SLOT -- Yes --> SEND --> WAIT --> RESULT --> NEXT --> SLOT
    SLOT -- No --> PAUSE --> SLOT
~~~

At capacity, the producer must **slow down or pause accepting new work**, instead of minting more futures and piling them into an unbounded RAM queue. Strategies include:

- **Source-driven backpressure:** workers only read more outbox records when slots are available.
- **Fail fast:** APIs or background jobs return `BUSY` to retry later without buffering payloads in RAM.
- **Bounded queues:** cap waiting items, define full-queue policies, and export metrics.
- **Circuit breaker:** pause new publishes when confirms stall en masse, the broker raises alarms, or connections destabilize.

**Never block a confirm callback waiting on a semaphore** or performing slow DB I/O. Callbacks must stay lightweight and fast; delegate DB updates, retries, and investigation to bounded workers/executors.

### 4.3. Choosing an Initial Ceiling

An estimate via *Little's Law*:

\[
\text{average inFlight} \approx
\text{publish rate/sec} \times
\text{average confirm wait time (sec)}
\]

For example, if a producer targets **400 messages/sec** and average confirm latency is **0.2 seconds**, steady state already needs roughly **80 attempts** in flight. You might try a ceiling with headroom such as **160–320** and measure in practice; these are **not RabbitMQ-guaranteed numbers** for every workload.

Do not pick a cap from average throughput alone. Also measure:

- `p95/p99` confirm latency, especially when disk writes or quorum replication slow down;
- payload size and state retained per attempt;
- application instance count, connection count, and total broker load;
- recovery time after the broker temporarily pauses confirmations;
- wait/retry policies and outbox capacity when the broker is unavailable.

If each attempt retains large payloads in RAM, 1,000 pending entries can consume significant memory. If you only hold `eventId/attemptId` and references to outbox records, memory usage is much lower. **Use durable storage as the source of truth** instead of cloning full payloads into in-memory futures solely for retry convenience.

## 5. Persisting Pending State: RAM Map vs. Durable Outbox

### 5.1. Two Layers of State

| Layer | Example | Lost on process crash? | Purpose |
| --- | --- | --- | --- |
| **In-memory pending** | `ConcurrentHashMap<attemptId, Pending>`, `Semaphore`, futures | **Yes** | Correlating callbacks, enforcing the send window, measuring latency in the current process lifetime. |
| **Durable pending/outbox** | `outbox_events` and `publish_attempts` tables | **No**, if database and transactions are durable | Recovering unresolved events when the application restarts. |

Using only `ConcurrentHashMap` to "hold pending messages" **cannot prevent event loss** when the JVM is killed or a container is replaced. For critical business events, persist the event into durable storage **before** taking responsibility for emitting it.

### 5.2. Suggested States for a Logical Event

| State | Meaning | Next action |
| --- | --- | --- |
| `PENDING` | Event sits in outbox, not yet claimed by a worker. | Wait for a slot and claim work. |
| `CLAIMED` | A worker claimed the record with a lease/owner. | Record attempt and publish. |
| `WAITING_CONFIRM` | Send started, awaiting ACK/NACK/return. | Monitor callback and deadline. |
| `CONFIRMED` | Broker confirm ACK received, no return observed per contract. | Mark the publish stage complete. |
| `UNROUTABLE` | Broker returned the message as unroutable. | Inspect exchange, routing key, queue, binding, vhost. |
| `NACKED` | Broker NACK or categorized negative outcome. | Investigate cause and retry when appropriate. |
| `UNKNOWN` | Lost confirm, disconnect, deadline exceeded, or worker crash mid-send. | Reconcile and retry with same event ID, accepting duplicate possibility. |
| `FAILED_PERMANENT` | Unrecoverable error or max attempts exceeded per policy. | Alert/quarantine/manual repair; **never silently delete the event**. |

`UNROUTABLE` is not automatically `NACKED`: a return usually accompanies a publisher **ACK**. Likewise, `UNKNOWN` must never be silently converted to `NACKED`; it means **uncertain**.

### 5.3. Suggested Data Model

~~~sql
-- Logical example for PostgreSQL; adapt to your actual RDBMS.
CREATE TABLE outbox_events (
    event_id          VARCHAR(100) PRIMARY KEY,
    aggregate_id      VARCHAR(100) NOT NULL,
    event_type        VARCHAR(100) NOT NULL,
    exchange_name     VARCHAR(200) NOT NULL,
    routing_key       VARCHAR(200) NOT NULL,
    payload_json      TEXT NOT NULL,
    state             VARCHAR(40) NOT NULL,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    current_attempt   VARCHAR(100),
    lease_until       TIMESTAMPTZ,
    next_retry_at     TIMESTAMPTZ,
    last_error        TEXT,
    created_at        TIMESTAMPTZ NOT NULL,
    confirmed_at      TIMESTAMPTZ
);

CREATE INDEX idx_outbox_ready
    ON outbox_events (state, next_retry_at, created_at);

CREATE TABLE publish_attempts (
    attempt_id        VARCHAR(100) PRIMARY KEY,
    event_id          VARCHAR(100) NOT NULL,
    started_at        TIMESTAMPTZ NOT NULL,
    completed_at      TIMESTAMPTZ,
    outcome           VARCHAR(40),
    return_code       INTEGER,
    return_text       TEXT,
    confirm_reason    TEXT
);
~~~

This is a **reference schema**, not a complete migration suite. With multiple publisher workers, use transactions/row locking, leases, indexes, and **atomic** state transitions. PostgreSQL `FOR UPDATE SKIP LOCKED` or an equivalent mechanism prevents multiple workers from claiming the same event simultaneously.

**Crucial invariant:** `event_id` remains stable across retries, while `attempt_id` is unique per **send attempt**. When a late callback arrives, it updates only its matching attempt without overwriting a newer attempt's state for that event.

### 5.4. Why Record Every Attempt?

Example:

~~~text
Event evt-1001

Attempt A1: sent at 10:00:00; timed out -> UNKNOWN
Attempt A2: retried at 10:00:10; broker ACK -> CONFIRMED
Attempt A1: late confirm arrives at 10:00:12
~~~

If you only kept `Map<eventId, Future>` and replaced the future on retry, **A1**'s late result could be misattributed to **A2**. With a distinct `attemptId` and conditional updates by version/lease, the system keeps accurate history without corrupting current state.

## 6. Spring AMQP Configuration: Correlated Confirms and Returns

### 6.1. Dependencies and `application.yml`

Example for **Spring Boot 3.x / Spring AMQP 3.x**, RabbitMQ AMQP 0-9-1:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
~~~

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    cache:
      channel:
        size: 30
~~~

The first three settings drive tracking:

1. `publisher-confirm-type: correlated`: correlates ACK/NACK with `CorrelationData`.
2. `publisher-returns: true`: enables handling returned messages.
3. `template.mandatory: true`: requests the broker to return unroutable messages under matching rules.

`cache.channel.size=30` sets the cached channel pool size for reuse; **it is not `maxInFlight`**. The value 30 is illustrative. In production, inspect channel churn, dedicated publisher connections, listener concurrency, and connection counts before tuning.

The `guest` account is only for local RabbitMQ demos, typically restricted to loopback connections. Production needs dedicated users/vhosts/permissions and secret protection.

### 6.2. Declaring Exchange, Queue, and Binding Before Sending

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "order.created";
    public static final String QUEUE = "orders.created.q";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
~~~

Spring `RabbitAdmin` declares topology from these beans when appropriately configured. Publishing to a non-existent exchange can make the broker close the channel with `NOT_FOUND` instead of returning a `NO_ROUTE` message. Receiving a confirm ACK with no return also **does not replace** verifying that topology is declared properly.

## 7. Example Publisher with a Bounded In-Flight Window

To illustrate bounding, this example uses:

- `Semaphore` granting at most **100 slots** per **publisher instance**.
- `ConcurrentHashMap` tracking **pending attempts** and matching callbacks.
- `CorrelationData.getFuture()` to receive publisher confirm ACK/NACK.
- `CorrelationData.getReturned()` to detect returns accompanying an ACK.
- Deadlines and **fail-closed** behavior: if confirms go missing or expire, stop admitting new sends so the system doesn't keep pumping indefinitely while broker status is uncertain.

**This is a single-JVM throttling pattern, not a durable outbox.** If the app crashes, RAM entries disappear; production must persist events/state in a database as in sections 5 and 8.

### 7.1. Java Service

~~~java
import jakarta.annotation.PreDestroy;
import java.time.Duration;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BoundedConfirmPublisher {

    public enum State {
        CONFIRMED, UNROUTABLE, NACKED, UNKNOWN, REJECTED
    }

    public record Outcome(
            String eventId, String attemptId, State state, String detail) {}

    private static final int MAX_IN_FLIGHT = 100;
    private static final Duration CONFIRM_DEADLINE = Duration.ofSeconds(15);

    private final RabbitTemplate template;
    private final Semaphore slots = new Semaphore(MAX_IN_FLIGHT);
    private final Map<String, Pending> pending = new ConcurrentHashMap<>();
    private final AtomicBoolean accepting = new AtomicBoolean(true);
    private final ScheduledExecutorService deadlines =
            Executors.newSingleThreadScheduledExecutor();

    static final class Pending {
        final String eventId;
        final CompletableFuture<Outcome> outcome = new CompletableFuture<>();
        final AtomicBoolean completed = new AtomicBoolean();
        volatile ScheduledFuture<?> timer;

        Pending(String eventId) {
            this.eventId = eventId;
        }
    }

    public BoundedConfirmPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Outcome> publish(String eventId, String body) {
        // Fail fast: never build an unbounded RAM queue when slots are exhausted.
        if (!accepting.get() || !slots.tryAcquire()) {
            return CompletableFuture.completedFuture(
                    new Outcome(eventId, null, State.REJECTED, "Publisher busy/paused"));
        }
        if (!accepting.get()) {
            slots.release();
            return CompletableFuture.completedFuture(
                    new Outcome(eventId, null, State.REJECTED, "Publisher paused"));
        }

        String attemptId = UUID.randomUUID().toString();
        Pending entry = new Pending(eventId);
        CorrelationData correlation = new CorrelationData(attemptId);
        pending.put(attemptId, entry);

        entry.timer = deadlines.schedule(() -> {
            // Timeout does NOT mean the broker NACKed or never received the message.
            accepting.set(false); // stop issuing new attempts until reconciled/reset
            finish(attemptId, entry, State.UNKNOWN, "Confirm deadline exceeded");
        }, CONFIRM_DEADLINE.toMillis(), TimeUnit.MILLISECONDS);

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                accepting.set(false);
                finish(attemptId, entry, State.UNKNOWN, "Confirm unavailable");
            } else if (!confirm.isAck()) {
                finish(attemptId, entry, State.NACKED, confirm.getReason());
            } else if (correlation.getReturned() != null) {
                finish(
                        attemptId, entry, State.UNROUTABLE,
                        correlation.getReturned().getReplyText()
                );
            } else {
                finish(attemptId, entry, State.CONFIRMED, "ACK, no return");
            }
        });

        try {
            template.convertAndSend(
                    OrderTopology.EXCHANGE,
                    OrderTopology.ROUTING_KEY,
                    body,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    correlation
            );
        } catch (AmqpException sendError) {
            // Broker may have received bytes before the error was detected.
            accepting.set(false);
            finish(attemptId, entry, State.UNKNOWN, sendError.toString());
        }

        return entry.outcome;
    }

    private void finish(
            String attemptId, Pending entry, State state, String detail) {
        if (!entry.completed.compareAndSet(false, true)) {
            // Late confirms after timeout may arrive: route to audit/reconciler.
            return;
        }
        if (entry.timer != null) {
            entry.timer.cancel(false);
        }
        pending.remove(attemptId, entry);
        slots.release();
        entry.outcome.complete(new Outcome(entry.eventId, attemptId, state, detail));
    }

    public int inFlight() {
        return pending.size();
    }

    public boolean isAccepting() {
        return accepting.get();
    }

    @PreDestroy
    void shutdown() {
        accepting.set(false);
        deadlines.shutdownNow();
    }
}
~~~

**Read the scope of this example carefully:**

1. `MAX_IN_FLIGHT=100` is a **per-application-instance** cap, not a cluster-wide publisher cap. Across 10 instances, total in-flight can exceed 100.
2. `tryAcquire()` rejects immediately when slots are full. Outbox workers should pause/throttle at the **source**, rather than busy-looping on `REJECTED`.
3. Future callbacks complete `entry.outcome`; **never run blocking DB transactions inside callbacks**. Consumers of `outcome` should delegate durable state updates to an appropriate worker/executor.
4. When a deadline expires, the code transitions to **`UNKNOWN` and pauses new publishes**. It releases the RAM slot, yet **does not assume the broker cancelled the attempt on the wire**. Resuming after `UNKNOWN` requires a reconciliation/fencing step or safe connection/publisher reset—not blindly flipping `accepting=true`.
5. When a confirm callback arrives **late** after timeout, this snippet skips the RAM entry. Production must **audit late outcomes by attempt ID** and update the outbox via compare-and-set/versioning so it never overwrites another retry's state.
6. If the app terminates abruptly, `Pending` entries vanish. That is why a durable outbox is required; the code above **illustrates bounded pending tracking**, not a complete zero-loss event pipeline.
7. This example uses one scheduled thread solely to demonstrate deadlines. Production should use application-managed schedulers/executors with monitoring and clean shutdown; callbacks must never hold or block critical RabbitMQ threads.

### 7.2. Why Not Just Use a `Semaphore` and Wait for Each ACK?

Code like the following is simple yet **serializes all sending**:

~~~java
// Easy to read, but poor throughput in a sequential loop:
CorrelationData data = new CorrelationData(attemptId);
rabbitTemplate.convertAndSend("orders.events", "order.created", body, data);
var confirm = data.getFuture().get(15, TimeUnit.SECONDS);
~~~

With a thread waiting for the previous event's ACK before sending the next, only one publish awaits confirmation at a time. That works for very low-volume tasks, but is usually unsuitable for high throughput or elevated confirm latency.

An **in-flight window** allows sending many messages **concurrently** and receiving confirmations asynchronously. Conversely, an **unbounded window** can boost short-term throughput yet build massive pending state when the broker slows down.

RabbitMQ also supports **batch publishing and waiting for batch confirms**. That approach is simpler, yet may require resending an entire batch when partial outcomes are unclear; for critical business events, keeping attempt-level IDs and per-event state makes reconciliation much more accurate.

## 8. Production Flow: Transactional Outbox + Bounded Worker

### 8.1. Recommended Durable Workflow

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Business service
    participant DB as DB: orders + outbox
    participant W as Bounded publisher worker
    participant MQ as RabbitMQ
    participant C as Idempotent @RabbitListener
    A->>DB: Transaction: order + eventId PENDING
    W->>DB: Claim up to available slots
    DB-->>W: Event + attemptId + lease
    W->>MQ: publish messageId=eventId
    alt ACK without return
        MQ-->>W: confirm ACK
        W->>DB: attempt ACK, event CONFIRMED
    else basic.return
        MQ-->>W: return + confirm
        W->>DB: UNROUTABLE, fix topology
    else NACK
        MQ-->>W: confirm NACK
        W->>DB: NACKED, schedule retry
    else Lost confirm or worker crash
        Note over W,DB: Lease expired, state UNKNOWN
        W->>DB: Recover/reconcile, schedule retry
    end
    MQ->>C: Delivery
    C->>C: processed_event(eventId) deduplication
    C-->>MQ: Consumer ACK after commit
~~~

This is a **controlled at-least-once** flow, not exactly-once delivery. Events are persisted before emitting; retries can produce duplicate deliveries; consumers use `eventId` and DB transactions to avoid repeating business side effects.

### 8.2. Claiming Up to Available Window Slots

Pseudocode for a worker:

~~~text
LOOP:
  if publisher is PAUSED:
      alert / reconcile / wait for recovery
      continue

  available = maxInFlight - inFlight
  if available <= 0:
      wait for confirm or bounded timer
      continue

  claim at most available outbox events
      WHERE status IN (PENDING, RETRYABLE)
      AND next_retry_at <= now
      USING database row locking/lease

  FOR each claimed event:
      create unique attemptId
      persist attempt + lease / WAITING_CONFIRM
      register confirm callback
      publish with eventId in messageId

  ON ACK + no RETURN:
      atomically mark matching attempt CONFIRMED
  ON RETURN:
      mark matching attempt UNROUTABLE; stop hot retry
  ON NACK:
      record NACK and schedule policy-driven retry
  ON CONFIRM TIMEOUT:
      mark UNKNOWN; pause/fence session; reconcile before resuming
~~~

With multiple concurrent workers, each event must be claimed with a lease/transaction and updated conditionally, e.g., `WHERE event_id=? AND current_attempt=?`. When a stale attempt's callback arrives late, it must never overwrite a newer attempt's outcome.

### 8.3. When Should Outbox Records Be Deleted?

Never delete an event **right after calling `convertAndSend`**. Define an explicit retention policy:

- `CONFIRMED` events may be archived/purged after a business-defined reconciliation window.
- `UNKNOWN` events must be retained even across worker timeouts or container restarts.
- `UNROUTABLE`/`NACKED` events need root-cause and routing metadata preserved for remediation.
- Events exceeding max retries must not be silently dropped; transition to `FAILED_PERMANENT` and alert.

When publishing to multiple queues or an alternate exchange, define `CONFIRMED` strictly by contract: ACK + no return never implies that *every* downstream consumer has finished processing.

## 9. Timeouts and the Difference Between "Expired" and "Failed"

### 9.1. Confirms Have No Broker-Guaranteed Fixed SLA

RabbitMQ emits confirms asynchronously; ACK latency depends on queue type, disk flush, quorum replication, system load, network, and broker resource alarms. With persistent messages on durable queues, disk writes add latency; with quorum queues, a majority of replicas must accept per quorum rules.

`confirmDeadline=15s` in the example is an **application deadline**, not a promise from RabbitMQ that it abandoned the publish after 15 seconds. Upon expiry:

1. Record `UNKNOWN`, never defaulting to `NACKED` or `NOT_SENT`.
2. Throttle or stop emitting more to prevent attempt pileups.
3. Inspect connection/channel shutdowns, broker logs, publisher latency, and outstanding events.
4. On recovery, retry with the **same event ID** once deduplication safeguards are confirmed.

### 9.2. Why Must Releasing Slots on Timeout Be Handled Carefully?

Releasing a semaphore slot only reduces the count of **attempts tracked in-process**. It **does not cancel an already-sent publish** or pull a message out of RabbitMQ.

If you naively do "timeout → release slot → immediately send another message" while the broker stops confirming, the actual number of unprocessed publishes can grow without bound **even while `pending.size() <= maxInFlight`**. Therefore, to maintain a **true bound on in-flight work**:

- pause issuing new attempts when confirms time out en masse;
- reset/fence the producer session or connection per policy;
- keep durable pending records and reconcile `UNKNOWN` attempts;
- resume only after confirming recovery and overall load limits.

The Java example in section 7 sets `accepting=false` on `UNKNOWN` to illustrate **fail-closed** behavior. Production systems may use error-rate and duration-based circuit breakers, yet should never keep publishing endlessly when confirmation capability is lost.

### 9.3. Late Confirms After Retry

If Attempt A1 times out, A2 resends the same event and gets ACKed, and then A1 also ACKs:

- Never treat the two ACKs as two separate business events.
- Update the attempts table per **A1, A2**, while the events table tracks the single logical event `evt-1001`.
- Consumers must still check `eventId` to prevent duplicate side effects.
- Audit late confirms to tune timeout thresholds and analyze broker latency.

## 10. ReturnsCallback, CorrelationData, and Concurrency Concerns

`RabbitTemplate` can use:

~~~java
template.setReturnsCallback(returned -> {
    System.err.printf(
            "RETURN exchange=%s key=%s code=%d text=%s%n",
            returned.getExchange(),
            returned.getRoutingKey(),
            returned.getReplyCode(),
            returned.getReplyText());
});

template.setConfirmCallback((correlation, ack, cause) -> {
    System.out.printf(
            "CONFIRM attempt=%s ack=%s cause=%s%n",
            correlation == null ? null : correlation.getId(),
            ack,
            cause);
});
~~~

These lines are illustrative **inside a method holding `RabbitTemplate template`**, not a standalone class. Only **one callback of each type exists per `RabbitTemplate`**; never let different services overwrite each other.

When managing individual attempts, `CorrelationData.getFuture()` cleanly pairs outcomes. When confirms and returns are both properly enabled, Spring AMQP populates the returned message on `CorrelationData` before completing the future with ACK, provided the return callback does not block beyond the framework's wait bound.

**Do not block callbacks for long.** When DB calls, resends, or heavy logic are needed, push a status event onto a monitored **bounded executor/queue**, or let an outbox worker handle it. Even though modern Spring AMQP invokes callbacks on an executor rather than the raw connection I/O thread, slow work still causes backlogs, delayed confirmations, and slow recovery.

### 10.1. If the Future Completes with No Return

The condition `confirm ACK && returned == null` means the producer **observed no `basic.return`** under configured settings. It does not mean the consumer finished processing.

If `mandatory` or publisher returns are disabled, seeing no return proves little about routing. Ensure **all four** are in place: correlated confirms, publisher returns, mandatory flag, and correct topology.

### 10.2. If the Broker Closes the Channel Due to a Non-Existent Exchange

Publishing to a missing exchange can cause the broker to close the channel with `404 NOT_FOUND`. This is **not** a standard `NO_ROUTE` `basic.return`. Spring may complete confirms with a reasoned NACK upon detecting shutdown, or callbacks/logs will surface channel failures. When outcomes arrive incomplete, classify as `UNKNOWN` rather than guessing.

## 11. Production Observability and Metric Selection

| Metric | Interpretation | Alert signal |
| --- | --- | --- |
| `publisher_inflight_attempts` | Attempts currently holding slots on an instance. | Stuck near max without draining after broker recovery. |
| `publisher_window_utilization` | `inFlight/maxInFlight`. | Sustained high utilization paired with rising confirm latency. |
| `publisher_confirm_latency_seconds` (p50/p95/p99) | Time from publish attempt to confirm. | p99 spikes sharply over baseline. |
| `publisher_confirm_ack_total` | Broker ACK count. | Drops sharply relative to publish attempts. |
| `publisher_confirm_nack_total` | NACK count. | Any abnormal increase. |
| `publisher_return_total` | `basic.return` / unroutable count. | Rises after new route/key/vhost deployments. |
| `publisher_unknown_total` | Attempts lacking a definitive outcome before deadline. | Sudden spike or sustained elevation. |
| `publisher_backpressure_rejected_total` | Rejections due to exhausted slots. | Source needs throttling / outbox backlog growing. |
| `outbox_oldest_pending_age_seconds` | Age of oldest unconfirmed record. | Exceeds event processing SLA. |
| `outbox_pending_count` | Events not yet durably confirmed. | Climbing steadily, meaning producer lags event generation. |
| `publisher_connection_errors_total` | Connection/channel failures. | Correlates with broker restarts, network issues, disk/memory alarms. |

Supplement with traces/logs containing `eventId`, `attemptId`, exchange, routing key, vhost, queue, confirm outcome, and outbox status. **Never log entire sensitive payloads** just for debugging convenience.

### 11.1. Diagnostic Checklist

1. Is `inFlight` climbing because of high publish rate, or prolonged confirm latency?
2. Is `publisher_confirm_ack_total` rising alongside `publisher_return_total`? If so, the issue is likely **unroutable** messages, not missing confirms.
3. Did `inFlight` drop after timeouts while `outbox_pending_count` keeps growing? The producer may have paused for reconciliation per fail-closed policy.
4. Is the broker churning channels, blocking connections, or hitting disk alarms?
5. Across multiple producer instances, does aggregate in-flight plus backlog exceed RabbitMQ capacity?
6. Message is `CONFIRMED`, yet consumers aren't processing: check queue `Ready`/`Unacked`, listener concurrency, ack mode, retries, and DLQs.

**Never use publisher ACK rate to measure business completion rate.** An event can be broker-accepted while the listener fails, retries, and lands in a DLQ. Both stages need separate dashboards linked by a shared event ID.

## 12. Hands-On Lab

Test against local RabbitMQ with Management UI and Spring Boot using section 6's topology. Never disrupt connections or flood pending state in production.

| Step | Action | Expected observation |
| --- | --- | --- |
| 1 | Enable correlated publisher confirms, returns, and mandatory. | Can receive ACK/NACK/return per `CorrelationData`. |
| 2 | Use `BoundedConfirmPublisher` with `MAX_IN_FLIGHT=100` and send events with distinct IDs. | `inFlight` rises on slot acquisition and drops when attempts finish. |
| 3 | Lower limit to `2` in test and fire at least three concurrent requests while the first two wait. | Overflow requests immediately return `REJECTED` without piling futures into memory. |
| 4 | Send an unbound routing key to a valid exchange with `mandatory=true`. | Returned message carries reply code/reason; confirm may still ACK, final state is `UNROUTABLE`. |
| 5 | Send to a non-existent exchange (test only). | Channel closes with `NOT_FOUND`; handled as NACK or `UNKNOWN` per received signals. |
| 6 | Stop RabbitMQ mid-publish batch. | `UNKNOWN`/timeout attempts occur; producer fails closed and stops emitting endlessly. |
| 7 | Restart broker and application. | In-memory pending map is gone; `PENDING`/`UNKNOWN` outbox records remain for recovery. |
| 8 | Retry one logical event with the **same `eventId`** and a new `attemptId`. | Attempt history stays distinct; idempotent consumer avoids duplicate side effects. |
| 9 | Stop consumer, keep queue intact, and publish. | Publisher still gets confirm ACK; queue holds `Ready` messages without consumer ACK. |
| 10 | Send an invalid payload/schema to the consumer with DLQ configured. | Consumer-side failure **after publish**; does not flip publisher ACK into NACK. |

### Lab Observation Sheet

~~~text
RabbitMQ / Spring AMQP version:
maxInFlight per instance:
number of publisher instances:
payload size:
publish attempt rate:
confirm latency p50/p95/p99:
inFlight peak:
pending outbox count / oldest age:
ACK / NACK / return / UNKNOWN count:
connection/channel errors:
publisher paused / resumed:
same eventId across retries?:
late confirm detected?:
consumer redelivery / idempotency result:
~~~

A proper test must generate **sustained load long enough** to exercise the in-flight window, rather than synchronously sending and waiting one message at a time. Also measure **outbox backlog age**: holding a steady cap of 100 does not mean events ship on time if event creation outpaces broker confirmation throughput.

## 13. Common Mistakes

**"`CorrelationData` automatically caps unconfirmed messages."** No. It correlates results to attempts; window bounds must be implemented by the app, e.g., semaphore plus backpressure.

**"`channelCacheSize=100` means the producer holds at most 100 in-flight publishes."** No. Channel cache size and logical unconfirmed events are two different concepts.

**"When a future times out, the message definitely failed so we can mint a new event ID."** No. Outcome is `UNKNOWN`; the broker may have accepted it. Retry with the same logical event ID.

**"Delete pending records right after `convertAndSend` to save DB space."** Wrong for critical events. Wait for definitive publish signals or retain state for reconciliation.

**"ACK means routed and processed by the consumer."** Wrong. A publisher ACK can accompany `basic.return`, and consumer ACK is a separate signal.

**"Setting `messageId` on the payload makes the broker deduplicate automatically."** Wrong. RabbitMQ AMQP 0-9-1 does not drop duplicate IDs by default; consumers require idempotency.

**"Using `ConcurrentHashMap` preserves pending state across crashes."** Wrong. An in-memory map lives on the heap; use a durable outbox/database when events must not be lost.

**"When a deadline expires, releasing the slot and sending endlessly still enforces the cap."** Wrong. It only caps **visible RAM entries**; the broker may still be processing timed-out attempts. Fail-closed/fencing and reconciliation are needed.

**"Retrying right inside the NACK callback is better."** Not always. Callbacks can run on the connection factory executor; blocking I/O or unbounded retries stall confirm handling. Offload retries to workers with backoff and caps.

## 14. Self-Check Questions

**Question 1.** Why must a producer bound unconfirmed attempts even though `convertAndSend` usually returns quickly?

**Answer:** Because confirms are asynchronous. When the broker slows down, every unfinished attempt retains futures/state; without a bound, heap pressure, callbacks, and backlogs grow uncontrollably.

**Question 2.** Do publisher `maxInFlight=50` and listener `prefetch=50` mean the same thing?

**Answer:** No. `maxInFlight` caps tracked publish attempts on the **producer**; `prefetch` caps unacked deliveries on the **consumer**.

**Question 3.** Confirm is ACK, yet `CorrelationData.getReturned()` holds `NO_ROUTE`. What state should the event enter?

**Answer:** `UNROUTABLE`; an ACK does not prove the message reached a business queue. Fix topology/routing.

**Question 4.** Event `evt-1001` timed out and is retried. Which ID stays constant and which changes?

**Answer:** Keep `eventId/messageId=evt-1001`, and generate a **new `attemptId`** for the new publish attempt. Consumers use the event ID to deduplicate.

**Question 5.** When slots are full, should you keep queueing all events into an unbounded `LinkedBlockingQueue` in RAM?

**Answer:** No. Apply backpressure or bounded queues, preferring durable outbox storage for backlogs and claiming work only when slots are free.

**Question 6.** Why must timeouts not be treated as broker NACKs?

**Answer:** A timeout only says the producer **received no result within the deadline**; the broker may have accepted the message. A NACK is an explicit negative confirmation.

**Question 7.** Why must an outbox store `attemptId` separately from `eventId`?

**Answer:** To audit each send attempt, attribute late confirms accurately, and protect current state from stale callbacks belonging to expired attempts.

**Question 8.** With a durable outbox and publisher confirms in place, do you still need an idempotent `@RabbitListener`?

**Answer:** Yes. Retries after `UNKNOWN` or consumer redeliveries from lost ACKs can still produce duplicates; an outbox does not create exactly-once side effects.

## 15. References

- [Spring AMQP — AmqpTemplate: Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData.getFuture()`, returned messages, callbacks, and confirm limits.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, confirms/returns, and channel cache.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK semantics, confirm latency, queue persistence, and quorum confirmations.
- [RabbitMQ — Reliable Publishing with Publisher Confirms, Java](https://www.rabbitmq.com/tutorials/tutorial-seven-java): per-message, batch, and asynchronous confirm handling compared.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirmations, unroutable handling, connection blocking, and publisher reliability mechanisms.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, listener acknowledgments, and error handling in the Spring ecosystem.

**Key Takeaway:** **Asynchronous publisher confirms require a bounded in-flight window** to prevent unbounded accumulation of futures and pending state. A `Semaphore` or bounded worker pool only solves **in-RAM throttling**; for critical business events, pair it with a **durable outbox** storing `eventId`, `attemptId`, and states `PENDING/WAITING_CONFIRM/CONFIRMED/UNROUTABLE/NACKED/UNKNOWN`. When confirms are lost or expire, **never guess the message wasn't sent**: pause, reconcile, and retry with the same `eventId`, combining publisher returns, accurate routing, idempotent `@RabbitListener`s, consumer ACKs, retry/dead-lettering, and system observability for reliable asynchronous processing.
