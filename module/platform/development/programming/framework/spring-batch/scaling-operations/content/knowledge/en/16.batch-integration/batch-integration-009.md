# Retrying message delivery in Spring Batch Integration

## Lesson objectives

When Spring Batch runs **remote chunking** or **remote partitioning** through Spring Integration, the manager and workers exchange messages over middleware. Networks can drop, brokers can restart, workers can die mid-transaction, replies can arrive late, and a single message can be delivered to consumers multiple times. You cannot design safe scaling by examining only the happy path of a message.

**Retrying message delivery** is the mechanism for re-attempting **message transport to the right place and handling delivery failures**. It differs from **business retries within a chunk** and also differs from **restarting a `JobExecution`**. Mixing these retry layers without clearly defining commit boundaries can cause the system to process the same data multiple times, trigger retry storms, or declare a job finished even though some work units lack confirmed outcomes.

This lesson belongs to the **Spring Batch Integration** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The goal is to scale Spring Batch using multi-threaded steps, parallel steps, partitioning, and distributed processing while measuring bottlenecks, ensuring thread safety, handling retries/restarts, and choosing architectures based on real resources.

After studying this lesson, you will be able to:

- Distinguish **publish retry**, **consumer retry**, **broker redelivery**, **request timeout**, and **Spring Batch retry/restart**.
- Understand why delivery generally must be designed to tolerate **at-least-once** rather than assuming exactly-once.
- Identify the safe point to ACK/reject a message when a worker performs data transactions.
- Apply backoff, retry caps, error classification, and dead-letter queues (DLQs).
- Explain core differences between RabbitMQ/AMQP and Kafka when handling redeliveries.
- Use Spring Integration retry advice/error handling intentionally without retrying across the wrong asynchronous boundaries.
- Design idempotent writers, correlation IDs, and reconciliation when a worker commits but its reply is lost.
- Test killing workers, disconnects, duplicate deliveries, poison messages, and restarts to verify correctness.

## 1. Context: messages in a distributed batch system

In **remote chunking**, the manager typically reads items, builds chunks, and sends work units through middleware to workers for processing/writing; workers return results according to the Spring Batch Integration protocol.

~~~mermaid
flowchart LR
    SRC[("Source")] --> M["Manager JVM<br/>read + build chunks"]
    M --> OUT["Outbound messaging"]
    OUT --> Q[["Request broker"]]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 --> D[("Target data")]
    W2 --> D
    W1 --> REP[["Reply broker"]]
    W2 --> REP
    REP --> IN["Reply inbound"]
    IN --> M
~~~

In **remote partitioning**, the manager creates worker `StepExecution`s along with their `ExecutionContext`s and sends requests to execute those work units; workers read their assigned data slice themselves and update metadata through Spring Batch mechanisms.

~~~mermaid
flowchart TB
    M["Manager<br/>Partitioner + handler"] --> Q[["Request channel"]]
    Q --> A["Worker A: StepExecution A"]
    Q --> B["Worker B: StepExecution B"]
    A --> J[("JobRepository")]
    B --> J
    M --> J
    A --> DB[("Source / target")]
    B --> DB
~~~

Both models must handle lost messages, retries, and worker crashes, yet **the unit of work differs**:

| Criterion | Remote chunking | Remote partitioning |
| --- | --- | --- |
| What the request represents | Chunk of items read by the manager | Request to execute a worker `StepExecution` |
| Worker reads source data itself | Normally no | Yes, per `ExecutionContext` |
| Relevant state | Manager step and chunk request/reply protocol | Worker `StepExecution`, `ExecutionContext`, and `JobRepository` |
| When a request repeats | May re-process/re-write the chunk | Risk of two workers attempting the same work unit |
| Key safeguards | Data idempotency, chunk status, and correlation | `StepExecution` metadata/ownership, stable input, idempotent writer |
| Transport retry | Per broker/adapter/handler | Per broker/adapter/handler |

A broker ACK mechanism cannot stand in for every type of state in Spring Batch. You must determine which layer manages **work completion** and which layer only manages **message transfer**.

## 2. “Retry” is an umbrella term for very different behaviors

A request can be “retried” at several layers:

| Layer | What is retried | Example | Risk |
| --- | --- | --- | --- |
| **Producer publish** | Sending a message from manager to broker | Connection drops before publish confirm | Broker may have received the message even though producer thought it failed |
| **Broker redelivery** | Re-delivering an unACKed message or uncommitted offset | Worker crashes after receiving | One request can be processed twice |
| **Consumer/handler retry** | Re-invoking processing logic when handler throws an exception | DB timeout during worker execution | May repeat side effects that occurred before the failure |
| **Spring Batch item retry** | Re-invoking reader/processor/writer per fault-tolerant policy | One item throws a transient error | Chunk may roll back and reprocess |
| **Request–reply timeout/retry** | Manager sees no reply yet and checks or re-dispatches | Reply lost after worker commit | Real work may be done without confirmation |
| **Job restart** | Recovering a failed job/step | Re-running the same `JobInstance` | Input and checkpoints must remain stable |

Layers can **nest**. If the producer retries three times, the broker redelivers twice, and the handler retries four times, business logic invocations can far exceed expectations. Do not treat the product of limits as an exact guarantee, yet always analyze **worst-case amplification** to prevent request floods during outages.

**Key question:** does this retry repeat the **send operation**, the **entire message**, the **chunk transaction**, or the **logical work unit after a restart**?

## 3. Delivery semantics: at-most-once, at-least-once, and exactly-once

Three common concepts:

**At-most-once delivery**: attempts not to deliver messages more than once, at the cost of potentially dropping messages on failures—for example, ACKing early before processing and then crashing.

**At-least-once delivery**: messages are redelivered when not confirmed as processed; increases completion likelihood while allowing duplicates. Consumers must handle redelivery safely.

**Exactly-once effect**: business side effects are applied once according to business definition. This **does not appear automatically** simply because a broker or SDK advertises a feature called “exactly once.”

Suppose a worker receives a message once, commits to the DB, and then the reply is lost. The manager cannot be sure of the outcome, so redelivery may happen. In that case, *delivery* may repeat while the *business effect* must remain safe to repeat.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant D as Database
    participant M as Manager

    M->>B: Chunk request R42
    B->>W: Deliver R42
    W->>D: COMMIT chunk R42
    D-->>W: Success
    W--xM: Reply lost
    B-->>W: May redeliver R42 per ack policy
    W->>D: Check and write idempotently
~~~

**Pragmatic direction:** design work units so they **can be received/redelivered** without corrupting side effects, then configure acknowledged delivery, backoff, and appropriate observability. Never promise exactly-once across DB, broker, and HTTP without a system-wide transactional or idempotency strategy.

## 4. Failure windows must be analyzed individually

A request passes through multiple points where failure can strike:

~~~text
T0  Manager creates request
T1  Producer sends to broker
T2  Broker receives and persists per config
T3  Worker receives message
T4  Worker begins transaction
T5  Worker commits business data
T6  Worker emits reply
T7  Manager receives reply and reconciles state
~~~

| Failure point | Possible state | Action to consider |
| --- | --- | --- |
| Before T1 | Uncertain if ever sent | Bounded publish retries |
| T1–T2 | Producer unsure if broker persisted it | Use confirms, message identity, tolerate duplicates |
| T2–T3 | Broker holds request, consumer hasn't pulled it | Monitor backlog/retention; deliver per broker |
| T3–T4 | Message reached worker, not yet processed | If unACKed, broker can redeliver |
| T4–T5 | Transaction not committed | Rollback; retry depending on error type and context |
| After T5 before T6 | Business DB committed, reply not yet sent | Idempotency and outcome reconciliation |
| T6–T7 | Reply may arrive late or be lost | Correlation, timeouts, reconciliation |
| After T7 | Duplicate/extra reply arrives | Never count completion twice |

**You cannot conclude data is uncommitted solely because the manager has not received a reply.** This is a classic cause of duplicate writes and must be a mandatory test scenario.

## 5. Broker ACK is not the same as transaction commit

An ACK confirms at the **transport/consumer layer**; a writer commit confirms at the **business data layer**. The two operations do not automatically form one atomic transaction.

### ACKing too early

~~~text
Worker receives R42
  → ACK broker
  → begins DB write
  → JVM dies before commit
~~~

The broker may consider the request complete and **never redeliver** under standard ACK semantics, even though the DB never persisted the data.

### ACKing after processing

~~~text
Worker receives R42
  → processes chunk / commits DB
  → ACK broker
~~~

If the JVM dies **after commit, before ACK**, the broker can redeliver `R42`. This is the duplicate window you usually must accept in order not to lose work.

**Note:** a specific inbound adapter, gateway, or listener container may manage ACKs when the handler returns or rely on transaction/ack modes. Never guess when ACK occurs from a Spring Integration channel name alone. Read and test the actual adapter/consumer configuration.

### Four questions to answer

1. Is ACK sent on **receipt**, **handler return**, **DB commit**, or another callback?
2. If the handler throws an exception, will the container retry in-place, reject, requeue, or route to a DLQ?
3. If the worker processes successfully yet **reply publication fails**, what happens to the request's ACK?
4. If a message is redelivered, how will the worker detect already-committed business state?

When a shared atomic transaction between the broker and business DB is not feasible, **idempotency** or a durable inbox/outbox normally serves as the final safeguard.

## 6. RabbitMQ/AMQP: ACKs, requeue, and dead-lettering

With RabbitMQ, common concepts are **consumer acknowledgements**, **publisher confirms**, **basic.reject/basic.nack**, **requeue**, and **dead-letter exchanges (DLX)**. They do not substitute for one another.

- **Publisher confirms** tell the producer the broker confirmed publishing per config. They do not prove a worker processed it or the DB committed.
- **Consumer ACKs** tell the broker the message was processed to the extent the listener/container considers successful.
- **Reject/NACK + requeue** can cause the request to be redelivered.
- **Reject/NACK without requeue** can route the request to a DLX if the queue has dead-lettering configured; otherwise, the message may be dropped.
- **TTL + dead-letter routing** can build delayed retry queues, but must enforce retry caps to prevent infinite loops.

~~~mermaid
flowchart TD
    Q[["Request queue"]] --> W["Worker consumer"]
    W --> O{"Processing outcome"}
    O -->|Success| ACK["ACK per adapter policy"]
    O -->|Transient error| RETRY[["Retry / delay queue"]]
    O -->|Non-recoverable error| DLQ[["Dead-letter queue"]]
    RETRY --> Q
~~~

### Immediate requeue can create a hot loop

If the DB is unreachable, a worker receives a message and immediately NACK-requeues it. The broker can redeliver almost instantly, pinning consumer CPUs, flooding logs, and hammering the struggling DB further.

**Countermeasures:** bounded retries, backoff/delays, circuit breakers, or pausing consumers appropriately. If ordering by key matters, routing a failed message to a delayed queue can also let later messages overtake it; design ordering separately if needed.

### Verify per specific adapter

In Spring Integration AMQP, behavior can differ across inbound channel adapters, inbound gateways, and listener container configs. Some adapters support error channels, listener retries, or custom ACK modes; **do not assume one adapter's example guarantees the behavior of another**.

## 7. Kafka: offset commits, retry topics, and ordering

In Kafka, a consumer reads records from a topic partition and **commits offsets** to mark consumption progress. Offset commits do not automatically share the same transaction as Spring Batch's DB writer.

Scenario:

~~~text
Consumer reads offset=150
Worker commits data
JVM dies before offset=151 is committed
New consumer re-reads offset=150
~~~

The record can be reprocessed. Conversely, committing the offset too early before writing risks skipping records if the worker dies mid-write.

### Two common error-handling patterns

**In-partition seek/retry:** pauses progress on the failing record and retries per policy, preserving certain ordering guarantees at the risk of head-of-line blocking.

**Retry topic:** routes failing records to a delayed retry topic after backoff; the main consumer keeps moving, boosting throughput while allowing later records **to overtake earlier ones**. For stateful business-key workflows requiring strict order, add sequence guards or blocking mechanisms.

Kafka maintains log order **within each topic partition**, not global business commit order when multiple consumers/handlers process asynchronously. A Kafka key for partition routing is **not** a request–reply correlation ID or an idempotency key.

### Caution with “exactly-once” promises

Kafka transactions/offset semantics can guarantee specific operations inside the Kafka ecosystem under strict conditions, yet **they do not bring external business DB/HTTP side effects into the same atomic transaction**. You still need idempotency or coordinated transaction patterns when writing outside Kafka.

## 8. Comparing transports to choose a retry policy

| Aspect | RabbitMQ/AMQP | Kafka |
| --- | --- | --- |
| Delivery unit | Message in a queue/consumer | Record in a topic partition |
| Confirmation point | Consumer ACK/NACK per mode and adapter | Offset commit/transaction per consumer framework |
| Redelivery | Requeue/redelivery, queue/DLX policies | Re-consumption on seek/rebalance, retry topics, or app logic |
| Ordering nature | Depends on queue, consumers, prefetch, requeue | Log order within a partition |
| Delay/backoff | Retry queues, TTL/DLX, delayed scheduling, or advice/container | Consumer backoff, retry topics, and scheduling |
| Dead lettering | DLX/DLQ per bindings | DLT/error topic per producer and consumer policies |
| Request–reply | Reply-to, correlation properties, or gateways | Requires reply topics, correlation, and routing rules |
| Checkpoints to verify | ACK mode, default requeue, publisher confirms, redelivery | Offset commits, retry policy, ordering, and topic retention |

There is no universal answer to “which broker retries better” for every system. What matters is **the adapter's execution contract + business correctness requirements + operational capability**.

## 9. Spring Integration: where does retry advice operate?

Spring Integration offers error-handling mechanisms such as **error channels**, **service activators**, **`RequestHandlerRetryAdvice`**, and integration with **Spring Retry**. They are useful, provided their scope is understood accurately.

**`RequestHandlerRetryAdvice`** typically wraps calling **a single `MessageHandler`** and retries when that handler throws an exception. It does not track asynchronous work spawned after the handler returns.

~~~mermaid
flowchart LR
    IN["Input message"] --> H["MessageHandler"]
    A["Retry advice"] --> H
    H --> S["Business service"]
    S --> DB[("DB / API")]
    H --> OUT["Output/reply"]
~~~

If the handler hands work off to an executor and returns immediately, retry advice on that handler **will not see exceptions thrown on the async thread**. To retry accurately, place the mechanism where errors and real commit boundaries are observable.

### Choosing the right place for retries

| Where applied | Suitable when | Risk |
| --- | --- | --- |
| Retry around synchronous handler | Transient errors happen before handler returns | Repeats side effects if not idempotent |
| Listener/container retry | Need to govern ACK/requeue after multiple attempts | May replay the entire message rather than one item |
| Broker redelivery | Consumer fails to confirm completion | Unknown whether pre-crash side effects already committed |
| Fault-tolerant Spring Batch step | Retryable item/chunk errors managed by the framework | Does not replace middleware publish/reply retries |
| Job restart | Recovering failed executions via metadata | Does not manage in-flight messaging retries automatically |

**Do not stack multiple retry layers just because every library offers a `@Retryable` annotation or a `retryLimit` property.** Each layer needs an independent purpose and cap.

## 10. Java example: retry advice for a synchronous MessageHandler

The example below shows **Spring Integration + Spring Retry** configuration for a synchronous handler with bounded attempts and exponential backoff. This is a structural learning example; in real remote chunking, check which handlers/adapters are owned by Spring Batch Integration before attaching advice.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.integration.handler.advice.RequestHandlerRetryAdvice;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.support.RetryTemplate;

@Bean
public RequestHandlerRetryAdvice transientHandlerRetryAdvice() {
    RetryTemplate retryTemplate = new RetryTemplate();

    // maxAttempts includes the initial attempt.
    SimpleRetryPolicy retryPolicy = new SimpleRetryPolicy();
    retryPolicy.setMaxAttempts(3);
    retryTemplate.setRetryPolicy(retryPolicy);

    ExponentialBackOffPolicy backOff =
            new ExponentialBackOffPolicy();
    backOff.setInitialInterval(200L); // ms
    backOff.setMultiplier(2.0);
    backOff.setMaxInterval(2_000L);    // ms
    retryTemplate.setBackOffPolicy(backOff);

    RequestHandlerRetryAdvice advice =
            new RequestHandlerRetryAdvice();
    advice.setRetryTemplate(retryTemplate);
    return advice;
}
~~~

**Important caveats about this example:**

- `SimpleRetryPolicy` above illustrates attempt counts only; it **does not yet classify retryable vs. non-retryable exceptions**. Production policies should match specific error classes.
- Backoff inside a synchronous handler holds the processing thread during sleep; with many failing messages, all consumer threads can become tied up.
- `RequestHandlerRetryAdvice` does not ACK the broker or move requests to a DLQ; that depends on the adapter, error flow, and recovery logic.
- If a handler invocation committed an external side effect before throwing an exception, the advice will re-invoke the whole handler. Use only when operations are protected by transactions or idempotency.
- The snippet reflects standard Spring Integration/Spring Retry APIs; verify against your project's versions before applying.

### Why classify exceptions?

If a payload lacks `stepExecutionId` or has a wrong business-key type, retrying three times will not make invalid data valid. Conversely, a transient DB connection timeout may clear after a few seconds.

**Retries should apply only when the root cause can resolve without changing data or code.**

## 11. Error channels and recovery must have explicit destinations

Spring Integration can route errors to an **error channel** as messages carrying the exception and metadata. However, “having an error channel” **does not mean** messages are automatically retried or sent to a DLQ.

A recovery strategy should specify:

1. Is the error transient or permanent?
2. Can the message still be retried in place?
3. Once retries are exhausted, does the adapter throw, reject/NACK, publish to a DLQ, or mark `FAILED`?
4. If a DB commit may have occurred, how is that state checked?
5. If an error reply is needed, can the manager protocol receive and handle it?
6. If parked in a DLQ, who owns reprocessing and reconciliation?

~~~mermaid
flowchart TB
    I["Worker processes request"] --> D{"Error?"}
    D -->|No| OK["Commit / reply per contract"]
    D -->|Yes| C{"Retryable?"}
    C -->|Yes| R["Bounded retry + backoff"]
    R --> X{"Succeeded?"}
    X -->|Yes| OK
    X -->|No| F["Fail request + recovery policy"]
    C -->|No| F
    F --> Q[["DLQ / alert / reconciliation"]]
~~~

This diagram is conceptual: it does **not** imply Spring Batch Integration automatically creates these channels. In particular, having a worker send a successful reply to the manager and only later enter an error flow must be revisited if the job requires side effects to finish before reporting success.

### Do not swallow exceptions carelessly

An error handler that merely logs an error and returns “normally” can cause the inbound listener to ACK the message. The manager may then never learn that part of the work failed.

Decide explicitly when an error is **handled and finalized**, versus when it must **propagate** so the listener applies its retry/rejection policy.

## 12. Classifying errors: retryable vs. non-retryable

| Error type | Examples | Recommended action |
| --- | --- | --- |
| Transient network | TCP reset, broker disconnect, brief timeout | Bounded retry, backoff, and monitoring |
| Short-term DB overload | Connection timeout, retryable deadlock | Bounded retry; reduce concurrency if recurring |
| Quota/rate limit | HTTP 429 with `Retry-After` | Honor requested wait duration; throttle rate |
| Transient HTTP server errors | 502/503/504 under appropriate conditions | Safe retry if idempotent or keyed |
| Malformed payload schema | Missing fields, wrong type, deserialization error | Usually fail fast, DLQ/quarantine |
| Business violation | Invalid state, non-existent key | Fail or handle per business policy; never retry infinitely |
| Authentication/authorization | 401/403 due to credentials/config | Fix config/permissions; continuous retries rarely help |
| Unique conflict | Duplicate data or contention | Distinguish benign duplicates from real conflicts |
| Worker JVM killed | No handler exception logged on the dead worker | Broker redelivery/manager reconciliation and restart |
| Lost reply | Business work may already be done | Reconcile state before blindly re-running |

Do not rely solely on **exception class names**; a `TimeoutException` can occur after the target service already accepted the command and committed. For non-idempotent actions, automatic retries can be dangerous even when the error looks transient.

### Retrying according to HTTP semantics

- Side-effect-free `GET` requests are safer to retry, though load must still be bounded.
- Payment/resource-creation `POST` requests normally require API-supported **idempotency keys**.
- `429` responses may carry `Retry-After`; never use a backoff shorter than the quota allows.
- If an API returns an uncertain result (timeout after sending), prefer **querying status by business operation ID** before repeating the call.

## 13. Exponential backoff, jitter, and retry budgets

A simple backoff formula:

\[
d_n = \min(d_{\max}, d_0 \times \alpha^{n-1})
\]

Where `d_0` is initial delay, `\alpha` is the multiplier, and `d_max` is the cap. Example `d_0=200ms`, multiplier `2`, cap `2s`:

| Retry attempt | Delay before retry |
| ---: | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 2,000 ms (capped) |

This table illustrates a policy with **five retries after the initial send/execution attempt**; note that `maxAttempts` normally **includes** the initial attempt in many retry APIs, whereas a variable named `maxRetries` may count only additional tries.

### Jitter to prevent retry storms

If 1,000 workers hit a DB outage simultaneously, identical fixed backoff causes all of them to retry together after exactly 1 second, knocking over the recovering DB again.

Adding randomized **jitter** within bounds—such as full jitter up to the delay cap—spreads out retry timing. Design for:

- A delay ceiling.
- Maximum total retry duration (*retry budget/deadline*).
- Finite attempts.
- Mechanisms to stop or pause when downstream is overloaded.
- Ability to cancel work once a job has failed or been stopped.
- Metrics for attempts, wait times, and in-flight requests.

**Not every operation needs immediate in-thread retries.** For longer waits, delayed queues/schedulers save worker threads, at the cost of greater ordering, state, and recovery complexity.

## 14. Configuring a retry budget to prevent work explosions

Suppose one worker JVM runs 16 consumers, each message gets up to four attempts, and the manager can also re-dispatch requests on timeout. During a DB outage, the cluster can generate floods of failed transactions in seconds.

Define an **end-to-end retry budget**:

| Limit | Policy example | Purpose |
| --- | --- | --- |
| Handler attempts | Max 3 tries including initial attempt | Prevent endless loops on a worker |
| Message redeliveries | Max 3 tries using durable retry count | Cap repeats via the broker |
| Retry deadline | No more than 2 minutes for transient errors | Drop stale/expired requests |
| Concurrency | Max 4 requests/worker JVM | Bound DB load |
| Manager outstanding | Cap at N unresolved chunks | Create backpressure |
| Circuit breaker | Pause during widespread DB/API outages | Avoid synchronized retry storms |
| DLQ threshold | Budget exceeded → quarantine/alert | Enable manual investigation |

These numbers are **illustrative**, not universal defaults. What matters is that per-layer budgets **do not accidentally multiply out of control** and fit within SLA/restart windows.

### How to count retries?

If an application increments a custom `attempt` header when re-sending, **broker redeliveries may not increment that header**. To enforce redelivery caps durably, use native broker/adapter mechanisms and persist attempt state where needed.

Never trust an in-memory counter inside a worker JVM to cap total retries across crashes; it resets to 0 when the process restarts.

## 15. Dead-letter queues: preserving evidence, not “done”

A **dead-letter queue (DLQ)** or dead-letter topic holds messages that cannot be processed under current policies. It is a quarantine and investigation area—**never automatically “work completed.”**

A DLQ should preserve:

- Original payload in a safely inspectable format.
- Standardized error reason and exception type.
- Correlation/request ID and job/step execution IDs when present.
- Attempt count or reliable redelivery indicators.
- Receipt and failure timestamps.
- Application and message schema versions.
- Retention rules, ACLs, and sensitive-data protection.
- A runbook deciding between fixing payloads, replaying, approved skipping, or failing the job.

### Caution when replaying

If a DLQ message is replayed after partial side effects already committed, writers must prevent duplicates. If the manager already ended the `JobExecution` as `FAILED` and the `JobInstance` gets restarted, replaying the DLQ **in parallel** can create two recovery mechanisms racing over the same data.

**A single recovery orchestrator must have clear ownership.** DLQ replays must never be decoupled from Spring Batch state if they can reprocess the same unit of work.

### Do not treat every DLQ event as a valid skip

Spring Batch supports item-level skip policies per business rules, but shunting an entire **chunk request/partition request** to a DLQ and marking the step successful is not equivalent to valid item skipping. The manager must know whether a work unit was skipped, failed, or remains unresolved.

## 16. Poison messages and errors that waiting cannot fix

A **poison message** is one that always fails under current code/config and data—for example, an invalid schema, nonexistent step name, or permanently violated business rule.

Without retry caps, a poison message can:

- Keep consumers busy indefinitely.
- Stall queue progress.
- Flood logs with millions of identical stack traces.
- Block subsequent messages under strict ordering.
- Trigger manager timeouts and duplicate dispatches.
- Spawn endless DLQ/redelivery loops.

### How to handle

1. Validate schemas and required fields immediately on receipt.
2. Classify unrecoverable errors and stop retrying them repeatedly.
3. Route to quarantine/DLQ when contract and infrastructure support it.
4. Notify the manager/workflow that the work unit failed.
5. Preserve reconciliation metadata.
6. Maintain a controlled data-fix and replay procedure.

Never **ACK a request as successful** just to drain a queue while business work remains unprocessed. If deliberately skipping per policy, record the skip explicitly and reflect it in final outcomes.

## 17. Idempotency at the item and business-operation level

When deliveries can repeat, writers should be designed so re-invoking the same business operation does not corrupt results.

### Upsert for snapshot records

PostgreSQL example:

~~~sql
INSERT INTO normalized_transaction (
    transaction_id, normalized_amount_cents, source_version
)
VALUES (:transactionId, :amountCents, :sourceVersion)
ON CONFLICT (transaction_id)
DO UPDATE SET
    normalized_amount_cents =
        EXCLUDED.normalized_amount_cents,
    source_version = EXCLUDED.source_version
WHERE normalized_transaction.source_version
      <= EXCLUDED.source_version;
~~~

This pattern fits when source records represent **snapshots or versioned overwrites** with a `UNIQUE` constraint on `transaction_id`. If two records can share a version with differing payloads, add conflict detection; `<=` permits overwriting at the same version if business rules allow, yet does not distinguish inconsistent payloads on its own.

### Ledger for additive side effects

Suppose an event carries a delta to add to a balance **exactly once**. Never use a bare `UPDATE balance = balance + delta` when requests can repeat.

Illustrative schema:

~~~sql
CREATE TABLE applied_transaction (
    transaction_id UUID PRIMARY KEY,
    account_id BIGINT NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Within one DB transaction:

1. Claim ownership of `transaction_id` via the unique constraint.
2. If already present, verify payload hash matches; if identical duplicate, skip re-applying; if hash differs, fail.
3. If absent, update the balance per business rules.
4. Commit **the ledger and business update together**.
5. On rollback, both revert together under the transaction manager/resource.

Design concurrency/locking properly; a `SELECT` check followed by `INSERT` is **not enough** because two workers can both see no row. A DB unique constraint is an essential safeguard.

**Important:** this ledger protects the database inside the transaction. Sending emails, calling payment gateways, or publishing to other brokers requires additional idempotency keys, outboxes, or dedicated reconciliation jobs.

## 18. Chunk idempotency is not message ID idempotency

A chunk may hold 500 items; after a rollback/restart, chunk boundaries can shift due to filtering, skipping, or altered inputs. Therefore:

- `MessageHeaders.ID`: typically identifies an envelope.
- `correlationId`: pairs requests and replies.
- `chunkSequence`: identifies chunk order per protocol/run if defined.
- `business event ID`: identifies the record/side effect to deduplicate.

**Never assume chunk 42 after a restart holds the exact same 500 items as chunk 42 in the previous run.** Deduplicating across restarts by `chunkSequence` risks skipping or corrupting data.

Safe designs **reconcile and enforce idempotency at the business key/event ID level**, while respecting Spring Batch Integration checkpoints and protocol state.

### Message redelivery ≠ chunk rollback

An old message can be redelivered even though the first chunk already committed. Conversely, a chunk can roll back while the worker stays alive without any broker redelivery. Both paths must be tested independently.

## 19. Lost replies: a case needing reconciliation more than blind retries

Suppose a remote chunking manager sends request `C42`. The worker writes successfully, then the reply broker connection fails.

~~~text
Manager: SENT C42
Worker:  COMMITTED C42
Reply:   LOST / NOT OBSERVED
Manager: TIMEOUT C42
~~~

A timeout only indicates the manager **has not observed a valid reply**—not that the worker stopped or failed to commit.

You may need:

- Correlation IDs tied to requests/chunks per protocol.
- Job/Step execution metadata or application state for reconciliation.
- Business-key ledgers/idempotency to detect already-committed side effects.
- Retry and timeout policies preventing two workers from running unchecked concurrently.
- Handling for late or duplicate replies.

### Three-reply scenario

~~~text
Requests A, B, C sent in order A→B→C
Reply B arrives first, C next, A last
~~~

The manager must match **B with B, C with C, A with A**. Retries or redeliveries can make the same correlation appear more than once; never increment completion counts twice.

**Correlation answers “which request”; idempotency answers “was the side effect already applied.”** Both are required, and neither replaces the other.

## 20. Remote partitioning: do not re-run the same StepExecution unchecked

With remote partitioning, a worker receives a request to execute an **existing `StepExecution`**. If Worker A receives the request and is actively running, and the manager times out and re-dispatches to Worker B, **both risk executing the same `StepExecution` concurrently**.

What to do:

- Verify `StepExecution` status and whether the prior worker is still running.
- Follow the dispatch/restart management rules of your `PartitionHandler` and framework version.
- Never fabricate a new `StepExecution` merely by copying a request ID.
- Never blindly “retry on another worker” without confirming the old worker has stopped.
- Keep partition names and `ExecutionContext` inputs stable across restarts.
- Enforce business keys/idempotency to prevent duplicate writes even in edge cases.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant A as Worker A
    participant J as JobRepository
    participant B as Worker B

    M->>A: StepExecutionRequest P7
    A->>J: Start StepExecution P7
    M--xA: Disconnect / no reply seen
    Note over M: Does not mean Worker A stopped
    M->>J: Inspect P7 status
    M->>B: Re-dispatch only per safe recovery policy
~~~

The diagram emphasizes **reconciliation before re-execution**. Exact mechanisms for detecting stale executions or cleaning up state depend on Spring Batch version, repository, and worker supervision architecture; no single broker ACK setting solves it alone.

## 21. Message retries vs. Spring Batch fault tolerance

Spring Batch supports **retry/skip** policies on chunk-oriented steps at the item/chunk level. Spring Integration and brokers have retries at the message level.

Example fault-tolerant worker step configuration:

~~~java
@Bean
public Step retryableWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputRow> reader,
        ItemProcessor<InputRow, OutputRow> processor,
        ItemWriter<OutputRow> writer) {

    return new StepBuilder("retryableWorkerStep", jobRepository)
            .<InputRow, OutputRow>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .build();
}
~~~

This illustrates common **Spring Batch 5.x** APIs, assuming imports, DTOs, and infrastructure beans are declared. `TransientDataAccessException` comes from Spring DAO; in real projects, select the exact retryable exceptions and test transaction boundaries.

**Do not infer** that `.retryLimit(3)` on a worker step means the broker will deliver the request at most three times. That limit belongs to the **Spring Batch step**, whereas broker redelivery is governed by the messaging layer.

### Total attempt count

If a step retries three times in one transaction while a message is redelivered twice, the same business operation can execute many times. With non-idempotent HTTP side effects, damage can occur before code even reaches the DB.

Maintain an intentional configuration matrix stating **which retry layer is the primary owner** for each failure category.

## 22. Concurrency, ordering, and backpressure during retries

Retries add load to an already degraded system. If the manager produces 10,000 chunk requests while workers clear only 2,000, queue backlog and latency rise.

Notably, **failed messages may be placed back at the tail of a queue**, allowing newer requests to overtake older ones. Where business rules require ordering per account/order, enforce sequence guards or key-based routing rather than assuming retry queues preserve commit order.

### Three limits to coordinate

1. **Manager outstanding chunks/partitions:** do not dispatch unbounded work while workers fall behind.
2. **Worker consumer concurrency:** concurrent executions sized to CPU and connection budgets.
3. **Downstream capacity:** DB, HTTP quotas, broker throughput, transaction logs, and index locks.

A simple model:

\[
R_{\mathrm{job}}
\leq \min(R_{\mathrm{read}},R_{\mathrm{worker}},
         R_{\mathrm{write}},R_{\mathrm{transport}})
\]

All rates must be expressed in the same item units; if processors filter items, adjust for input/output ratios. Retries increase **work attempted** without increasing **business work committed**.

### A longer queue does not mean higher throughput

If producers push 3,000 chunks/s while workers complete 2,500 chunks/s, backlog grows by roughly 500 chunks/s at steady load. Retrying another 300 chunks/s makes things worse. Apply backpressure, lower concurrency, or pause when downstream saturates.

## 23. Testing retries with realistic fault injection

Happy-path tests only prove messages take the right route. To verify recovery, inject failures **before and after commits**.

| Experiment | What to prove |
| --- | --- |
| Kill worker before DB commit | Uncommitted chunk/partition reprocesses safely |
| Kill worker after commit before ACK | Redelivery does not duplicate business effects |
| Broker disconnects during producer publish | No lost work; duplicates recognized |
| Broker disconnects while worker sends reply | Manager reconciles instead of re-sending blindly |
| DB timeout inside worker | Bounded retries/backoff; no retry storm |
| Invalid schema/step name | Fails fast; routes cleanly to DLQ/error flow |
| Single poison message | Does not stall queue forever; never falsely ACKed |
| Duplicate request | No two side effects for the same business key |
| Duplicate reply | Manager never marks completion twice |
| Reply B arrives before A | Correlation matches accurately; no mix-ups |
| Retry via delayed queue | Does not violate business ordering rules |
| Restart `JobInstance` | Reader checkpoints and idempotent writers preserve exact data |
| Old worker still running when manager times out | Same `StepExecution` is not launched concurrently unchecked |
| DLQ replay | Does not run alongside a conflicting restart |

### Suggested test sequence

1. Build a small snapshot/dataset with clear business keys and expected outputs.
2. Run a single worker with a real or containerized broker matching production.
3. Enable logs/correlation IDs to trace requests and replies.
4. Add workers and inject varied delays to force out-of-order completions.
5. Inject failures at publish, receive, commit, ACK, and reply boundaries.
6. Trigger duplicate messages, non-retryable exceptions, and timeouts.
7. Inspect broker state, `JobRepository`, and business ledgers.
8. Reconcile outputs against an accepted sequential baseline.
9. Verify no connection/thread leaks and that retries stop within budget.

## 24. Integration-test example simulating duplicate delivery

The code below is a **service-level** example demonstrating idempotency when the same event arrives multiple times. It does not replace testing RabbitMQ/Kafka or Spring Batch `JobRepository`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import org.junit.jupiter.api.Test;

class IdempotentEventServiceTest {

    @Test
    void sameEventMayBeDeliveredTwiceButAppliedOnce() {
        UUID eventId = UUID.fromString(
                "00000000-0000-0000-0000-000000000042");

        FakeLedgerAndBalanceStore store =
                new FakeLedgerAndBalanceStore();
        IdempotentEventService service =
                new IdempotentEventService(store);

        service.apply(eventId, 42L, 150L);
        service.apply(eventId, 42L, 150L); // redelivery

        assertEquals(150L, store.balance(42L));
        assertEquals(1, store.appliedEventCount());
    }
}
~~~

`FakeLedgerAndBalanceStore` and `IdempotentEventService` are **hypothetical classes**, not Spring Batch library types. To test real concurrency, use a database with unique constraints and have two consumers process the same event simultaneously; an in-memory fake store cannot expose real race conditions or transaction isolation bugs.

### Mandatory test variants

- Send the same `eventId` with a different payload: must raise a conflict.
- Send two events for the same account concurrently: verify atomicity/ordering per business rules.
- Call an external API with an idempotency key and inject a timeout after the API accepted the request.
- Kill the JVM between writing the ledger and updating business state: when sharing one transaction, no half-applied state appears.
- Re-run the same business operation in a new `JobExecution`: outcome remains accurate.

## 25. Observability: which metrics prove retries are safe?

In distributed operations, do not count total messages alone. Distinguish **processing attempts** from **completed business work**.

| Metric/log | Meaning |
| --- | --- |
| `message_publish_attempts_total` | Total publish attempts by the producer |
| `message_publish_confirm_failures_total` | Failed publish confirmations |
| `message_redeliveries_total` | Redeliveries observed by broker/consumer |
| `handler_retry_attempts_total` | Handler invocations due to retries |
| `retry_exhausted_total` | Requests exhausting their retry budget |
| `dead_letter_messages_total` | Messages routed to DLQ/DLT |
| `dead_letter_oldest_age` | How long failed work has sat unresolved |
| `duplicate_business_events_total` | Duplicates blocked by writers |
| `message_request_timeout_total` | Manager/gateway wait timeouts |
| `late_reply_total` | Replies arriving after timeout |
| `inflight_request_count` | Requests awaiting a final outcome |
| `queue_age` | Real broker backlog age |
| `worker_chunk_duration` | Worker processing and commit latency |
| `db_lock_wait` / `connection_wait` | DB contention caused by retries/concurrency |
| `reconciliation_failures_total` | Wrong, missing, or duplicate output records |

### Illustrative correlation log

~~~text
jobExecutionId=19001
managerStepExecutionId=19042
logicalWorkId=chunk-000452
correlationId=run-19001-step-19042-request-452
workerInstance=worker-jvm-03
attempt=2
redelivered=true
failureClass=TransientDatabaseTimeout
businessCommitStatus=UNKNOWN
recoveryAction=RECONCILE
~~~

This is an application logging example; it is **not** a mandatory header format from Spring Batch Integration. Standardize field names across manager, broker, and workers.

**Cardinality:** dynamic IDs belong in logs/traces; never put per-message `correlationId`, `eventId`, or `StepExecutionId` values into metric labels, as they can spawn millions of time series.

### Measuring retry effectiveness

A system reporting “100,000 messages processed/s” where 30% are duplicates or retries achieves far less real work. Measure:

\[
R_{\mathrm{useful}} =
\frac{\text{validly committed business items}}
{\text{elapsed time}}
\]

When items are filtered or skipped, define `business item` explicitly for consistent comparisons. Rising retry attempts without higher `R_useful` signal a tuning problem, not a throughput success.

## 26. Illustrative scenario: 15 million records and DB timeouts

A system ingests **15,000,000 transactions** within a **30-minute** window. The manager sends 500-item chunks over a broker to workers; writers persist to a database keyed by unique `transaction_id`.

Minimum input rate under ideal division:

\[
R_{\mathrm{required}} =
\frac{15,000,000}{30\times60}
\approx 8,333\ \mathrm{items/s}
\]

Suppose without errors, 8 workers sustain 10,500 output items/s. Under peak load, DB connection timeouts begin and workers start retrying.

### Version A — immediate infinite retries

- Broker immediately requeues whenever a handler fails.
- Multiple worker consumers continuously re-pull old failing messages.
- Manager also times out and dispatches fresh requests.
- The struggling DB receives even more connections and transactions.
- Queue age climbs, worker CPUs burn on errors, and committed items drop.

Suppose useful throughput drops to **4,800 items/s**. This is a **hypothetical** figure to explain retry amplification, not a default property of Spring Batch.

### Version B — budgeted retries and idempotency

Redesign:

1. Bounded handler retries for brief DB errors.
2. Backoff with jitter or appropriate delayed retries.
3. Consumer concurrency capped to match the connection pool.
4. No retries on schema/validation errors.
5. DLQ/alerts when budget is exceeded; never silently mark the job complete.
6. Idempotent writers keyed by `transaction_id` and source version.
7. Manager reconciles timeouts/late replies rather than blindly re-dispatching.
8. Post-restart reconciliation by business key.

Hypothetical benchmark table:

| Configuration | Workers | Retry behavior | Useful throughput | Result |
| --- | ---: | --- | ---: | --- |
| No errors, baseline | 8 | Minimal retries | 10,500 items/s | PASS |
| DB timeout + hot requeue | 8 | Immediate loop | 4,800 items/s | Slow, heavy wasted load |
| Bounded retry + backoff | 8 | Capped | 8,900 items/s | PASS after fault injection |
| Bounded retry + more workers | 16 | Capped, but high DB wait | 8,600 items/s | No net gain |
| Bounded retry + 6 workers | 6 | Lower contention | 8,700 items/s | May fit SLA |

**Interpretation:** for 15 million items, 8,700 items/s gives an ideal time of `15,000,000 / 8,700 ≈ 28.7 minutes`. That excludes startup, backoff pauses, finalization, and restart headroom. With a strict 30-minute SLA, relying on average throughput alone is risky; benchmark the entire job under realistic fault injection.

### Verification plan

- Log full request/reply correlation and ACK/commit timelines.
- Briefly take the DB offline and observe whether retries flood the queue.
- Kill a worker right after committing a chunk.
- Restart and reconcile every `transaction_id`.
- Verify exact committed row counts and zero duplicate side effects.
- Confirm the DLQ holds no forgotten work units outside policy.
- Size workers according to SLA **and** connection/CPU/DB budgets.

The lesson is that **good retries help finish accurate work, rather than piling extra load onto a failing downstream**.

## 27. When do you need a circuit breaker or consumer pause?

Per-message retries make sense when isolated requests fail. However, if an entire database, HTTP API, or downstream broker is in an outage, 20 JVMs retrying together burn resources with near-zero chance of success.

Consider:

- **Circuit breaker:** opens when error rates spike, probing periodically for recovery.
- **Pause/resume consumer:** pauses pulling new messages while the DB is unavailable.
- **Backpressure:** throttles new requests emitted by the manager.
- **Bulkhead:** isolates failing work categories so healthy work keeps progressing.
- **Rate limiter:** protects target API/DB quotas.
- **Admission control:** rejects or defers new work when capacity is exhausted.

These controls must coordinate with **`JobExecution` status, stop/restart, and SLAs**. Pausing consumers does not mean messages finished; the job must know whether it is waiting, failing, or safely resumable later.

**Never bypass Spring Batch's retry/restart mechanisms with a homegrown circuit breaker ignorant of framework metadata.** Design must preserve work ownership and reconciliation.

## 28. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| “Retrying a message means Spring Batch retries items automatically.” | Broker/handlers and fault-tolerant steps are separate layers. |
| “Broker ACK means the DB committed.” | ACKs are not automatically atomic with business transactions. |
| “At-least-once means exactly-once.” | At-least-once permits duplicates; writers must repeat safely. |
| “Publisher confirm means a worker processed it.” | Confirm is a broker/producer event per policy, not business completion. |
| “A manager timeout means the worker stopped.” | The worker may still be running or already committed. |
| “Immediate requeue is the fastest and best retry.” | It can trigger hot loops and retry storms. |
| “Having an error channel automatically sends failures to a DLQ.” | Error handling requires explicit recovery flows/adapter policies. |
| “DLQ means the work has been handled.” | A DLQ is quarantine; it still requires triage, replay, and reconciliation. |
| “Worker step `retryLimit(3)` caps broker redeliveries.” | The two configurations do not synchronize automatically. |
| “Retrying timeouts is always safe.” | Timeouts can happen after side effects already committed. |
| “Message ID is the best idempotency key.” | Envelopes can change on redelivery; use durable business keys. |
| “Retry topics do not affect ordering.” | Newer events can overtake retrying ones. |
| “More workers reduce latency during an outage.” | They can worsen lock waits, queues, and error rates. |
| “`COMPLETED` guarantees zero duplicate side effects.” | Reconcile business keys and non-DB resources. |
| “Adding retries replaces restarts.” | Restarts need `JobRepository`/checkpoints and stable inputs. |

## 29. Message delivery retry design checklist

- [ ] Identified the retry unit: publish, message, handler, chunk, or `JobExecution`.
- [ ] Clear timeline across send → broker → receive → DB commit → ACK → reply.
- [ ] Know exact point where ACK/offset commit occurs per adapter/container.
- [ ] Producer handles publish confirms/exceptions and tolerates duplicates.
- [ ] Request–reply correlation IDs cannot mismatch when replies arrive out of order.
- [ ] Correlation/message IDs are never substituted for business idempotency keys.
- [ ] Writers re-execute safely; DB uses unique constraints/ledgers where needed.
- [ ] Retryable vs. non-retryable errors classified; malformed schemas never retry forever.
- [ ] Every retry layer has explicit max attempts, backoff, deadline, and observability.
- [ ] Jitter, circuit breakers, or backpressure protect against retry storms.
- [ ] Explicit DLQ/DLT policy covering retention, ACLs, alerts, and replay runbooks.
- [ ] DLQ is never treated as business completion unless contractually allowed.
- [ ] Manager handles timeouts, late replies, and duplicate replies per protocol.
- [ ] Remote partitioning never re-dispatches the same `StepExecution` unchecked.
- [ ] Restarts preserve stable inputs/checkpoints and replay side effects safely.
- [ ] Verified source/destination withstand total concurrency and connection pools.
- [ ] Where ordering matters, retry topics/requeues do not break business sequence.
- [ ] Fault injection tests kill workers before/after commit and drop replies.
- [ ] Metrics track retry attempts, redeliveries, DLQ age, in-flight count, and useful throughput.
- [ ] Data reconciled and retry cost budgeted inside SLA before scaling workers.

## 30. Self-check questions

**1. A worker commits to the DB, then the JVM crashes before ACKing the broker. What can happen?**

The broker may redeliver the message because it never received an ACK. If the writer is not idempotent, already-committed data may be written again. Protect side effects with business keys/transactions or proper idempotency.

**2. Distinguish Spring Batch item retry from broker redelivery.**

Item/chunk retry is configured in the step to handle business or transactional errors per Spring Batch policy. Broker redelivery re-sends unacknowledged messages, potentially reprocessing an entire request/chunk/partition. They do not share a single default attempt limit.

**3. Why does `maxAttempts=3` not necessarily mean three retries?**

In many `RetryPolicy` implementations, this count includes **the initial attempt**, leaving at most two additional retries. Always check the API contract you are using.

**4. Why is jitter needed with backoff?**

When many workers fail together due to a downstream outage, jitter spreads out retry timing, preventing synchronized retry waves from overloading the target again.

**5. Does a RabbitMQ publisher confirm prove the writer committed?**

No. Confirms only tell the producer/broker that publishing was acknowledged per policy; worker receipt, processing, and DB commit happen separately.

**6. Is a committed Kafka offset equivalent to committed DB side effects?**

Not by default. Committing offsets before DB writes risks losing work; committing DB before offsets risks reprocessing. Coordinate via idempotency or matching transaction designs.

**7. When should a message go to a DLQ?**

When the error cannot be resolved by waiting or the configured retry budget is exhausted. A DLQ requires alerts, forensic data retention, and a safe replay runbook; it does not automatically mean work is done.

**8. A manager times out on a partition; should it immediately send the same `StepExecution` to another worker?**

Not until confirming the old worker has stopped. Verify `StepExecution` status/ownership, `PartitionHandler` recovery rules, and writer safety.

**9. Why are `messageId`/`correlationId` insufficient for idempotency across restarts?**

They typically identify an envelope or conversation. Across a restart, the same business operation can appear in a different message/chunk; idempotency needs a stable business key across executions.

**10. Does a Spring Integration error channel automatically retry requests up to three times?**

No. An error channel is a routing path for errors; you must explicitly configure retry advice, container retries, or recovery logic and test adapter behavior.

**11. When the DB is overloaded, why can adding workers make a job slower?**

More workers create more transactions, lock waits, connection waits, and retries. Useful throughput can drop even as attempted processing counts rise.

**12. To verify an at-least-once system is safe, which failure test is most critical?**

At minimum, kill a worker **after DB commit but before ACK/reply**, allow redelivery, and confirm zero duplicate side effects, accurate metadata, and clean job recovery.

---

**Takeaway:** **Retrying message delivery is an uncertain-state delivery problem**, not merely re-calling a function on an exception. In Spring Batch Integration, distinguish retries across producers, brokers, handlers, chunks, and `JobRepository`/restarts; pinpoint exact ACK/commit boundaries and handle cases where workers committed data unbeknownst to the manager. Resilient designs combine **bounded retries, jittered backoff, error classification, DLQs, correlation, idempotency, and reconciliation**, then measure useful throughput and inject real failures before scaling workers. The goal is **completing accurate data within SLA**, not re-sending messages as aggressively as possible.
