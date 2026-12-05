# Reliability Limits of Direct Reply-To and Request Reprocessing

## 1. Context: Request Succeeds, Yet Caller Still Sees a Timeout

In the **Request and Reply** chapter of **Spring AMQP**, we can use `RabbitTemplate.convertSendAndReceive(...)` to send a request via RabbitMQ and wait for a result from a `@RabbitListener` method. When RabbitMQ supports **Direct Reply-To**, Spring AMQP typically uses it automatically to deliver replies without declaring a regular reply queue for each caller.

A critical point to grasp upfront: **a successfully processed request does not guarantee the reply reaches the caller**. Furthermore, the exact same request can be reprocessed by a consumer after a redelivery or after a client-side retry. These are two distinct problems, yet they frequently occur together.

For example, the **Order** service sends a command to reserve 2 units of inventory:

1. The service sends the request to a queue; the worker reserves the stock and commits the database transaction.
2. The caller times out or loses its connection before receiving the reply.
3. Not knowing the stock was already reserved, the caller resends the command.
4. If the worker does not recognize the duplicate send, inventory may be deducted by another 2 units.

Lesson goals:

- Explain how Direct Reply-To transports replies and **why it does not provide durable reply storage**.
- Distinguish reliability across **request**, **reply**, **ack/confirm**, and **business side effects**.
- Analyze timeouts, late responses, consumer crashes, redeliveries, and client retries.
- Design a `requestId` and **idempotent** handling so a business command can arrive multiple times while producing side effects only once.
- Know when to use a durable reply queue, events, or a status lookup API instead of relying on Direct Reply-To.

## 2. What Is Direct Reply-To Actually Doing?

Under the AMQP request–reply protocol, a request carries **`replyTo`** so the worker knows where to send the response and **`correlationId`** so the caller matches the reply to the waiting request. With a regular reply queue, the broker routes the reply into that queue. **Direct Reply-To** optimizes this by delivering the reply directly to the waiting consumer via a special address starting with `amq.rabbitmq.reply-to`, rather than going through a regular queue with long-term storage.

On the caller side, Spring AMQP may use `DirectReplyToMessageListenerContainer` to receive replies; `RabbitTemplate` tracks correlation metadata across concurrent RPCs. Specific mechanics depend on the Spring AMQP/RabbitMQ version and configuration, yet the application still calls `convertSendAndReceive(...)` like an RPC.

```mermaid
sequenceDiagram
    autonumber
    participant C as Caller / RabbitTemplate
    participant B as RabbitMQ
    participant W as Worker / @RabbitListener
    participant D as Database
    C->>B: Publish request (replyTo, correlationId)
    B->>W: Deliver request from queue
    W->>D: Execute business logic and commit
    D-->>W: Success
    W->>B: Publish reply to Direct Reply-To
    alt Caller still connected and waiting
        B-->>C: Deliver reply (best effort)
    else Caller timed out or disconnected
        Note over B,C: Reply may be dropped, not stored
    end
```

### Limits You Must Remember

| Characteristic | Consequence Under Direct Reply-To |
|---|---|
| **Replies are not stored in a durable queue** | Replies are not held for a client to reconnect and fetch later. |
| **At-most-once reply delivery semantics** | The broker delivers once or not at all; there is no durable redelivery for lost replies. |
| **Reply consumer operates in no-ack mode** | The client cannot use manual reply acknowledgements to ask the broker to replay a lost response. |
| **Depends on an active consumer** | Dropping the connection, stopping the wait, or process crash can prevent the reply from arriving. |
| **Lower reply-queue management overhead** | Fits fast RPCs where lost replies are handled via timeouts/reconciliation; not an end-to-end outcome guarantee. |

Direct Reply-To does not automatically turn the request itself into `at-most-once`. The request still flows through **exchange → binding → request queue** with its own storage and acknowledgement rules. Consequently, **a request can be delivered multiple times while its reply gets only one shot at delivery**.

> The name `amq.rabbitmq.reply-to` can tempt you into treating it like a queue to inspect in the RabbitMQ management UI. Under Direct Reply-To, it is a direct reply-transfer mechanism with different semantics from classic/quorum queues; do not apply durable-queue assumptions to it.

### Comparing Reply Reception Approaches

| Result Reception Approach | Advantages | Limits to Handle |
|---|---|---|
| **Direct Reply-To** | Minimal topology; no per-caller reply queue to manage; convenient for short RPCs. | Replies can be lost or arrive late; no durable reply backlog. |
| **Regular reply queue** | Can configure durable queue, persistent messages, consumer acks, and reconnects. | Must manage queues, consumers, correlation, TTLs, and orphaned replies. A durable queue alone still does not guarantee the caller processes the result once. |
| **Command + event / persisted result lookup** | Caller does not hold an RPC open; can receive late results or read them after reconnecting. | Must manage job state, result contracts, deduplication, and eventual consistency. |

For business operations that must never lose track of outcomes (such as payments or inventory reservations), **persist business state durably** regardless of how replies are transported. A durable reply queue improves reply message durability, but it does not replace storing results by `requestId`.

## 3. Why Delivery Confirmations Do Not Guarantee RPC Success

RabbitMQ and Spring AMQP provide several distinct layers of confirmation:

1. **Publisher confirm for the request:** the broker confirmed the publish at the broker layer; it does not mean the worker completed business logic.
2. **Consumer ack for the request:** the worker acknowledged consuming the request per ack policy; it does not mean the caller received the reply.
3. **Reply publish:** the worker or listener container published the response to the broker; publishing does not prove the client received or handled it.
4. **Caller receives reply:** `RabbitTemplate` matched a response by `correlationId`; it does not prove the external calling system durably recorded the outcome.
5. **Business commit:** data changed in the database; this step can happen **before the reply is even sent**.

Never collapse these layers into a single `success` flag.

| When Failure Occurs | What May Have Already Happened | Consequence |
|---|---|---|
| Request publish does not route to a queue | Worker never received the request | Caller times out if routing failure is uncaught; needs publisher returns/monitoring. |
| Request enters queue while worker is stopped | Message may sit waiting | Caller times out; when worker restarts, the request can still run. |
| Worker commits DB then crashes before ack | Business logic succeeded, request unacked | Broker may redeliver, causing duplicate execution unless idempotent. |
| Worker acks request then reply is lost | Broker no longer has the request to replay | Caller times out even though business logic succeeded. |
| Worker sends reply, caller disconnects | Reply may be dropped on Direct Reply-To | Caller must reconcile outcomes via another durable channel if needed. |
| Caller times out then resends | Two sends for the same business intent | Requires the same `requestId` to deduplicate; never trigger side effects twice. |
| Worker throws exception before commit | Request may retry/requeue or move to DLQ per config | Caller may still time out; DLQ does not automatically turn into an error reply. |

### Early Ack, Late Ack, and Failure Windows

- **Ack before completing business logic:** reduces redelivery likelihood, but if the worker crashes right after acking, the request may be lost without completing the business work.
- **Ack after completing business logic:** usually safer for requests, yet if the worker crashes **after commit and before ack**, the broker can redeliver. Idempotency is mandatory whenever side effects must not repeat.
- **Sending reply before/after ack:** no ordering makes the database, request ack, and Direct Reply-To delivery atomic together. They belong to separate systems and transport paths.

Manual acks, publisher confirms, AMQP transactions, and database transactions solve separate failure classes, yet they **do not create an automatic end-to-end atomic transaction** across RabbitMQ, the database, and the caller. For side-effecting requests, the sound model is **at-least-once delivery + idempotent processing**, rather than assuming exactly-once delivery.

## 4. A Timeout Is Not a Request Cancellation Command

With `RabbitTemplate`, `setReplyTimeout(2500)` limits how long the client waits for a reply; on expiration, `convertSendAndReceive(...)` returns `null`. Even so:

- The request may still be in the queue because workers are offline or slow.
- The request may currently be executing and not yet committed.
- The request may have **already committed** while the response has not arrived.
- A reply arriving after timeout may have no waiting call left to match; the application cannot treat it as a normally received outcome.

```mermaid
sequenceDiagram
    autonumber
    participant C as Caller
    participant B as RabbitMQ
    participant W as Worker
    C->>B: Request requestId=R1
    B->>W: Deliver request R1
    Note over W: Slow processing
    Note over C: replyTimeout expired
    C-->>C: Report unknown status
    W->>W: Commit business changes
    W->>B: Reply for R1
    Note over B,C: Direct Reply-To reply may not arrive
    C->>B: Retry requestId=R1
    B->>W: Redeliver R1
    W-->>B: Return saved result; do not re-execute
    B-->>C: Retry reply, if caller is still waiting
```

A timeout should be interpreted as **"outcome unconfirmed."** Only conclude **business failure** when the worker returns an explicit failure per contract or a durable state query confirms it.

Do not treat request TTL as a transaction cancellation mechanism: TTL can limit how long a message sits **in a queue**, but it does not roll back an in-progress request or a committed transaction. If cancellation is required, design explicit cancellation state and handle races with concurrent completion.

## 5. Spring AMQP Implementation: Stable requestId and Potentially Lost Replies

The following example models an **inventory reservation** command. The caller may send the same request multiple times, yet the worker must create only **one** reservation per `requestId`. The AMQP pipeline uses `RabbitTemplate`, `@RabbitListener`, a direct exchange, queue, and binding.

To keep focus on retry mechanics, the illustrative payload uses `requestId|sku|quantity`, and the reply uses `STATUS|requestId|value`. In real applications, use schema-backed JSON, validation, compatible converters across services, and never rely on unescaped delimiters.

### 5.1. Declaring Topology and Reply Timeout

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InventoryRpcConfig {
    public static final String EXCHANGE = "inventory.rpc";
    public static final String QUEUE = "inventory.reserve.requests";
    public static final String ROUTING_KEY = "inventory.reserve";

    @Bean
    DirectExchange inventoryExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue reserveQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding reserveBinding(Queue reserveQueue, DirectExchange inventoryExchange) {
        return BindingBuilder.bind(reserveQueue)
                .to(inventoryExchange).with(ROUTING_KEY);
    }

    @Bean
    RabbitTemplate inventoryRpcTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyTimeout(2_500L);
        return template;
    }
}
```

With a supporting broker and compatible configuration, `RabbitTemplate` can automatically use Direct Reply-To for RPC; no reply queue needs to be declared in this example. `QueueBuilder.durable(...)` only declares a durable **request queue**. Protecting requests against broker failures also requires considering message persistence, publisher confirms, and broker configuration; none of those change the non-durable nature of Direct Reply-To.

### 5.2. Caller: Retrying with the Same requestId

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class InventoryRpcClient {
    private final RabbitTemplate template;

    public InventoryRpcClient(RabbitTemplate template) {
        this.template = template;
    }

    // requestId must be generated once per business intent,
    // and preserved across retries.
    public String reserve(String requestId, String sku, int quantity) {
        if (requestId == null || requestId.isBlank() ||
                sku == null || sku.isBlank() || sku.contains("|") ||
                quantity <= 0) {
            throw new IllegalArgumentException("Invalid request");
        }

        String payload = requestId + "|" + sku + "|" + quantity;
        Object raw = template.convertSendAndReceive(
                InventoryRpcConfig.EXCHANGE,
                InventoryRpcConfig.ROUTING_KEY,
                payload
        );

        if (raw == null) {
            // Do not assert that the worker did not execute.
            throw new IllegalStateException(
                    "TIMEOUT_UNCONFIRMED: query status of requestId="
                    + requestId + " before retrying");
        }
        if (!(raw instanceof String reply)) {
            throw new IllegalStateException("Invalid reply format");
        }

        String[] fields = reply.split("\\|", 3);
        if (fields.length != 3 || !requestId.equals(fields[1])) {
            throw new IllegalStateException("Reply mismatched requestId/format");
        }
        if ("REJECTED".equals(fields[0])) {
            throw new IllegalArgumentException(fields[2]);
        }
        if (!"OK".equals(fields[0])) {
            throw new IllegalStateException("Unknown reply status");
        }
        return fields[2]; // persisted reservationId
    }
}
```

**Two identifiers that must never be conflated:** AMQP's `correlationId` helps `RabbitTemplate` pair replies for **each individual RPC attempt**; `requestId` in the payload represents **the same business operation**, so it must **stay unchanged across retries**. If the caller generates a fresh UUID on every attempt, the worker treats them as independent operations and cannot detect retries.

Proper calling pattern:

```java
String requestId = java.util.UUID.randomUUID().toString();
try {
    String reservationId = client.reserve(requestId, "SKU-42", 2);
    // Save reservationId into the order workflow.
} catch (IllegalStateException timeoutOrTransportError) {
    // First reconcile requestId status via a durable mechanism.
    // If policy allows retry, call again with the SAME requestId.
}
```

Do not automatically retry every error: validation errors or insufficient stock will not succeed on resend. For transient failures, use bounded retries with backoff, jitter, and an **overall deadline** for the transaction. An individual RPC call can time out while the underlying work keeps running.

### 5.3. Consumer: Execute Once, Return the Saved Result on Duplicates

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryRpcListener {
    private final ReservationService reservations;

    public InventoryRpcListener(ReservationService reservations) {
        this.reservations = reservations;
    }

    @RabbitListener(queues = InventoryRpcConfig.QUEUE)
    public String handle(String body) {
        String[] parts = body.split("\\|", 3);
        if (parts.length != 3) {
            return "REJECTED|unknown|INVALID_REQUEST";
        }

        String requestId = parts[0];
        String sku = parts[1];
        int quantity;
        try {
            quantity = Integer.parseInt(parts[2]);
        } catch (NumberFormatException ex) {
            return "REJECTED|" + requestId + "|INVALID_QUANTITY";
        }
        if (requestId.isBlank() || sku.isBlank() || quantity <= 0) {
            return "REJECTED|" + requestId + "|INVALID_REQUEST";
        }

        ReservationResult result =
                reservations.reserveOnce(requestId, sku, quantity);
        return result.status() + "|" + requestId + "|" + result.value();
    }
}

// Business contract; durable implementation in Section 6.
interface ReservationService {
    ReservationResult reserveOnce(String requestId, String sku, int quantity);
}

record ReservationResult(String status, String value) {}
```

This illustrates the RPC flow; `ReservationService` must be backed by a real repository and transaction to guarantee idempotency. Never use an in-memory `ConcurrentHashMap` as the source of truth for critical business flows: duplicate history vanishes on service restart, and multiple replicas do not share memory.

When a listener returns a `String`, Spring AMQP automatically publishes that value to the request's `replyTo` address. If the listener throws an exception and the request is retried/requeued, **never assume that exception turns into a delivered error reply for the caller**. Explicitly distinguish errors returned as `REJECTED` from errors routed to retries/DLQ.

## 6. Designing Request Reprocessing with a Database

Idempotency is a business property: **the same `requestId` + same payload** can arrive multiple times, yet final state and side effects are created only once. If a `requestId` is reused with different content, return a conflict error instead of silently returning the old operation's result.

Example relational schema (PostgreSQL):

```sql
CREATE TABLE reservation_requests (
    request_id       VARCHAR(100) PRIMARY KEY,
    sku              VARCHAR(100) NOT NULL,
    quantity         INTEGER NOT NULL,
    status           VARCHAR(20) NOT NULL,
    reservation_id   VARCHAR(100),
    response_value   VARCHAR(200),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Inventory table and business reservation table
-- must be updated in the same transaction as the request_id row.
```

An algorithm for `ReservationService.reserveOnce(...)` when **business data resides in the same database**:

1. Open a database transaction.
2. Attempt to `INSERT` a row for `requestId` (e.g., PostgreSQL `ON CONFLICT DO NOTHING`), then read and lock that row with `SELECT ... FOR UPDATE`. The unique constraint and lock coordinate so two workers receiving the same request do not execute concurrently.
3. If `sku` or `quantity` differs from the stored payload, return **IDEMPOTENCY_CONFLICT**.
4. If the row already holds a terminal status `OK` or `REJECTED`, read the stored `response_value` and return **the exact previous result**.
5. If this is the first execution, check inventory, insert the reservation, and decrement inventory **in the same transaction**, updating the request's status and response.
6. Commit the transaction. Return the result for the listener to reply only after commit succeeds. If commit fails, never pretend it succeeded; the request can be retried.

```mermaid
flowchart TD
    A["Receive requestId + payload"] --> B["Transaction: insert or lock requestId"]
    B --> C{"requestId already exists?"}
    C -->|Yes| D{"Same payload as before?"}
    D -->|No| E["Error IDEMPOTENCY_CONFLICT"]
    D -->|Yes and completed| F["Read saved result"]
    D -->|Yes but not completed| G["Wait/assess status and bounded retry"]
    C -->|No| H["Execute business logic"]
    H --> I["Save result + commit same transaction"]
    I --> J["Return result"]
    F --> J
```

When inventory can be modified concurrently, the inventory update itself must prevent race conditions, for example via a conditional update:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
-- Must verify row count = 1 before treating the reservation as successful.
```

For calls to **external systems outside the database** (payment gateways, partner HTTP APIs, sending emails), a local database transaction cannot roll back external side effects. You then need partner-supported idempotency keys, outbox/inbox tables, intermediate states, reconciliation, or compensating workflows depending on the domain. Never claim a single `@Transactional` annotation gives system-wide exactly-once execution.

### How Long Should Results Be Retained?

The retention window for `requestId` must cover **the full practical retry window**: caller timeouts, broker redeliveries, manual retries, offline windows, and reconciliation jobs. Purging history too early turns an old request into "never seen before," allowing side effects to repeat. Choose retention based on SLAs and domain requirements; only purge once valid retries are guaranteed not to recur or another layer still enforces deduplication.

### How Do Broker Redeliveries and Caller Retries Differ?

| Situation | Origin | Observable Signals | Correct Policy |
|---|---|---|---|
| **Broker redelivery** | Unacked message, consumer disconnect, or requeue | AMQP `redelivered` header/flag may be set | Deduplicate via `requestId`; ack after reading back the saved result. |
| **Client retry** | Caller timed out or judged outcome unknown | Brand-new message; `redelivered` is not necessarily set | Preserve the same `requestId` in the payload across sends. |
| **Two callers trigger the same operation** | Duplicate job or repeated upstream event | Multiple messages sharing a business key | Enforce unique constraints and locks/transactions; never rely solely on local cache. |

The `redelivered` flag is not a reliable deduplication key: a request republished by the client is a brand-new message yet still represents the same business intent. Use a `requestId` independent of delivery tags, channels, and per-attempt RPC correlation IDs.

## 7. Retries, Dead-Lettering, TTL, and Load Limiting

To let workers recover from transient failures without infinite loops:

- Only retry genuinely transient errors (database connection drops, overloaded downstream dependencies); enforce max attempts, backoff, and jitter.
- Invalid data or idempotency conflicts should generally return a structured error result instead of requeuing forever.
- Route poison messages to a **dead-letter exchange/queue (DLX/DLQ)** after appropriate attempts; a DLQ supports investigation and controlled replay—it is **not an automatic error reply** to a timed-out caller.
- Configure request TTL when business deadlines require it, remembering that TTL does not cancel transactions already started.
- Limit `prefetch`, consumer concurrency, queue depth, and in-flight RPC counts; alert when queue wait time consumes most of the reply timeout.

When replaying from a DLQ, keep the **original `requestId`** and check persisted outcomes before running business logic. If a request already committed successfully while its reply was lost, replay should return the stored result from the database rather than creating a second reservation.

When you need **replies guaranteed to remain retrievable after an outage**, consider this design:

```text
POST /reservations  -> 202 Accepted + requestId
           |
           v
      RabbitMQ command queue
           |
           v
     Idempotent worker processing
           |
           v
 Database persists durable state/result
           |
           +--> Event "ReservationCompleted" / webhook
           |
           +--> GET /reservations/{requestId}
```

With this pattern, the caller can reconnect and read the result regardless of whether an RPC reply was lost. If durable result messages are needed, use a dedicated reply/event queue with consumer acknowledgements and publisher confirms, while still handling replays and deduplication.

## 8. Observability, Fault Testing, and Criteria for Choosing Direct Reply-To

### Metrics to Track

| Group | Metrics and Significance |
|---|---|
| Caller | RPC attempts, successes, timeouts, publish errors, p50/p95/p99 latency, in-flight request count. |
| Request queue | `ready`, `unacked`, throughput, redeliveries, message age, consumer count, DLQ depth. |
| Worker | Processing duration, error rates, retry counts, duplicate `requestId` hits, idempotency conflicts, transaction failures. |
| Business | Unique `requestId` commits, actual reservations created, unresolved/unknown statuses, age of unconfirmed requests. |
| Reply | Rate of callbacks producing results after caller timeout, late/ignored replies, connection/channel drops. |

Include the business `requestId` in logs alongside each call's `correlationId` and trace context headers to trace the end-to-end request–reply journey. Never log sensitive payload data. When timeouts occur, inspect **queue depth**, worker processing time, and reply latency; simply increasing `replyTimeout` just keeps caller threads blocked longer without fixing system bottlenecks.

### Fault Scenarios to Test Yourself

1. **Timeout after commit:** delay the worker response past `replyTimeout` while still committing the reservation. Resend the same `requestId`; verify only **one** reservation exists.
2. **Crash after commit before ack:** intentionally inject a fault at this boundary in a test environment. Observe redelivery and confirm the worker returns the saved outcome.
3. **Caller disconnects before reply:** disconnect the client right after sending the request. Confirm the worker may finish while Direct Reply-To provides no reply replay.
4. **Concurrent duplicates:** send two messages with the same `requestId` across two consumers; verify unique constraints/transactions permit only one side effect.
5. **Conflicting payload:** reuse the same `requestId` with a different SKU or quantity; the system must return **IDEMPOTENCY_CONFLICT**.
6. **Poison message:** send a malformed payload; verify reject/DLQ rules and confirm no infinite retries occur.

### Decision Matrix

| Requirement | Approach to Consider |
|---|---|
| Immediate result needed; losing an occasional reply is safely handled by timeout and resend | Direct Reply-To with sensible timeouts, idempotency, and bounded retries. |
| Reply must survive brief broker/client disconnections | Durable reply queue, publisher confirms, persistent messages, and consumer acks, plus correlation/expiry. |
| Outcome is critical and must remain queryable hours or days later | Persist state/results by `requestId`, emit events, or expose a query API; RPC is optional convenience at most. |
| Processing runs longer than HTTP deadlines | Asynchronous command returning a job/request ID plus status tracking; avoid long blocking RPCs. |

## 9. Review Questions

1. Why is a `durable` request queue not enough to guarantee a Direct Reply-To reply reaches the caller?
2. When `convertSendAndReceive(...)` returns `null`, can you conclude the worker did not modify data? Give at least two possibilities.
3. When resending the same business command twice, should you keep `correlationId` or `requestId` unchanged? Explain each identifier's role.
4. Analyze what happens when a worker commits to the database and crashes before acking the request. What must the system design include so redelivery is safe?
5. Why is `@Transactional` on the worker insufficient if the business operation also calls an external payment gateway?
6. How must the system store outcomes so a client reconnecting a day later can still learn that a request succeeded even if the reply was lost?

**Remember:** Direct Reply-To optimizes the return path for short RPCs, yet **replies can be lost and are not persisted for replay**. Requests can also be reprocessed due to broker redelivery or caller retries. Real reliability comes from a **stable `requestId`, durable idempotency, proper transactions, bounded timeouts/retries, and post-failure outcome lookup**.
