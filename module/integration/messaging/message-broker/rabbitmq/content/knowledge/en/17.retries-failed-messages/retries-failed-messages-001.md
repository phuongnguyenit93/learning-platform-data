# Classifying Transient Errors, Data Errors, and Non-Retryable Business Errors

**Chapter:** Retries and Failed Messages  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Building asynchronous messaging systems with RabbitMQ, exchanges, queues, bindings, routing, and sending/receiving via Java/Spring AMQP; covering publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

A consumer fails to process `OrderPaid`. The following short handler looks reasonable:

```java
try {
    orderService.process(message);
    channel.basicAck(deliveryTag, false);
} catch (Exception ex) {
    channel.basicNack(deliveryTag, false, true);
}
```

However, `catch (Exception)` erases the most important information: **why processing failed, and whether reprocessing that exact same message is likely to succeed.**

- The database temporarily loses connectivity for 10 seconds: **likely** to succeed once the dependency recovers.
- The JSON payload has `quantity="abc"` instead of an integer: redelivering the **same bytes** 1,000 times will not fix the data.
- A refund request for a transaction that is **non-refundable under established business rules**: retrying may be both useless and cause extra load or incorrect actions.
- Calling a payment API times out after sending the request: the application **does not know whether the transaction was executed**; blind retry can create a duplicate transaction.
- The event was already processed and RabbitMQ redelivered it because the ACK was lost: this is not an "error", it is a **duplicate delivery** that requires idempotent handling.

A reliable messaging system does not have a single `retry=true` policy for every exception. It needs an **error taxonomy**, **classification criteria**, **retry budget**, **stopping point**, **evidence persistence mechanism**, and **ACK/ownership transfer rules**.

> **Principle:** Retry only when there is a specific reason to believe **the condition causing the error can change**, re-execution is **safe**, and the retry falls within **defined limits**. If the data is invalid or the domain confirms a permanent rejection, stop retrying and route the message to the appropriate error-handling/triage path.

## 1. Learning Objectives

After this lesson, you can:

1. Classify **TRANSIENT**, **PERMANENT_DATA**, **PERMANENT_BUSINESS**, **UNKNOWN_OUTCOME**, and **DUPLICATE** using evidence, rather than relying solely on the exception class name.
2. Determine which errors need **retry**, which must be **rejected with no-requeue**, and which require **reconciliation/idempotency** instead of blind retry.
3. Explain why an `HTTP 409`, `404`, `429`, or `timeout` error may need different policies depending on context.
4. Distinguish **in-process listener retry**, **broker requeue**, **delayed retry queue**, **parking DLQ**, and **quorum delayed retry**.
5. Apply `basicAck`, `basicReject`, and `basicNack` with the right semantics in RabbitMQ AMQP 0.9.1.
6. Configure **max attempts, backoff, jitter, deadline, and retry budget**, and stop when downstream is overloaded.
7. Understand why losing an ACK or publisher confirm makes the outcome indeterminate and creates the need for **idempotency**.
8. Write a Java AMQP 0.9.1 lab that classifies four sample messages, handling transient errors via a retry queue and permanent errors via DLX→DLQ.
9. Build a Spring AMQP listener that distinguishes fatal exceptions, retryable exceptions, and handles cases where the listener is not invoked due to conversion errors.
10. Design metrics, fault-injection tests, and operational runbooks to avoid poison-message loops, lost work, or duplicate business effects.

## 2. Taxonomy: Classify by Recoverability, Not Exception Class Alone

Minimum categories:

| Category | Nature | Examples | Conditional Default Action |
|---|---|---|---|
| **TRANSIENT** | External condition is likely to change within a reasonable time window | DB timeout, HTTP 503, rate limit 429, lock contention | Retry **with delay + bounds**, keep durable source |
| **PERMANENT_DATA** | Bytes/schema do not conform to the contract; resending unmodified will not self-heal | Malformed JSON, missing eventId, wrong field type | Do not retry same payload; quarantine/DLQ, fix source |
| **PERMANENT_BUSINESS** | Domain rejected an operation under terminal rules/state | Ineligible refund, invalid state transition event | Record rejection result, ACK or parking/audit per contract |
| **UNKNOWN_OUTCOME** | Side effect may have occurred, but the client did not receive the result | Payment timeout after sending request, lost DB commit response | **Query/reconcile + idempotency key** before further action |
| **DUPLICATE/STALE** | Logical event already processed or stale version | Redelivery from lost ACK, relay republish after confirm timeout | Do not repeat side effect; ACK after verifying committed |
| **OPERATIONAL_BLOCKER** | Missing config/permissions/topology or prolonged dependency failure | Wrong credentials, missing exchange, misconfigured schema registry | Alert, circuit breaker, halt hot automatic retries |

**Not every unprocessable payload is permanent.** If the payload is valid but the schema lookup service is temporarily unavailable, the fault is in the **dependency**, not the bytes. Conversely, a `TimeoutException` from a non-idempotent mutating API has an **UNKNOWN** outcome and must not be automatically labeled TRANSIENT and re-sent repeatedly.

### 2.1. Each Category Needs a Decision Question

- **TRANSIENT:** What condition must change for the next attempt to succeed? When is that expected?
- **DATA:** Can waiting fix this, or must the content/producer/schema be fixed?
- **BUSINESS:** Would a future valid domain state change allow this operation? Does the contract want a retry?
- **UNKNOWN:** Is there evidence of whether the side effect occurred? Is there an idempotency key/lookup API?
- **DUPLICATE:** Is there durable proof that this eventId has already committed successfully for this subscription?

### 2.2. Same HTTP Code, Different Nature

| Signal | Could Be | Decision Depends On |
|---|---|---|
| `HTTP 503` | TRANSIENT | Downstream outage, backoff, and deadline |
| `HTTP 429` | TRANSIENT / policy throttle | `Retry-After`, shared rate limit, retry budget |
| `HTTP 400` | DATA | Request violates contract; fix payload |
| `HTTP 401/403` | OPERATIONAL_BLOCKER or BUSINESS | Expired token can be refreshed; do not loop infinitely if unauthorized |
| `HTTP 404` | DATA/BUSINESS/TRANSIENT | Wrong object ID; deleted; or eventual consistency on newly created resource |
| `HTTP 409` | BUSINESS or TRANSIENT | Final invalid state; or optimistic concurrency needing state refresh |
| `HTTP 500` | TRANSIENT/UNKNOWN | Did the endpoint commit before the error response? |
| Socket timeout | TRANSIENT/UNKNOWN | Timed out before sending or after server received? Is the side effect idempotent? |
| Duplicate-key | DUPLICATE or data error | Same eventId already processed; or two events competing on the same business version? |
| SQL deadlock | TRANSIENT | Transaction actually rolled back; safe to retry within budget |
| SQL integrity violation | DATA/BUSINESS | Invalid data or state does not satisfy constraint |

An HTTP status mapping table can serve as a **hint**, but it is insufficient to replace the service contract and transaction boundaries.

## 3. Error Classification Decision Tree at the Consumer

```mermaid
flowchart TD
    START["Receive delivery with eventId"] --> VALID{"Envelope/schema readable?"}
    VALID -->|"No"| DATA["PERMANENT_DATA<br/>quarantine/triage"]
    VALID -->|"Yes"| DEDUP{"Event already committed for this subscription?"}
    DEDUP -->|"Yes"| DUP["DUPLICATE<br/>do not repeat effect; ACK"]
    DEDUP -->|"No"| RUN["Attempt business processing"]
    RUN --> OUT{"Outcome?"}
    OUT -->|"Commit succeeded"| ACK["ACK after commit"]
    OUT -->|"Recoverable dependency"| TEMP["TRANSIENT"]
    OUT -->|"Invalid payload/semantics"| DATA
    OUT -->|"Terminal domain rejection"| BUS["PERMANENT_BUSINESS"]
    OUT -->|"Side effect outcome unknown"| UNK["UNKNOWN_OUTCOME"]
    TEMP --> BUDGET{"Retry budget,<br/>deadline, and safe?"}
    BUDGET -->|"Yes"| DELAY["Schedule retry with backoff<br/>and durable handoff"]
    BUDGET -->|"No"| PARK["Parking DLQ / alert"]
    BUS --> POLICY{"Contract requires audit/parking?"}
    POLICY -->|"Yes"| PARK
    POLICY -->|"No"| ACKB["Record terminal outcome then ACK"]
    UNK --> RECON["Reconcile target state<br/>with idempotency key"]
```

**Note:** This diagram describes **business decisions**. The broker does not inherently understand whether `InvalidSchemaException` or `InsufficientFundsException` belongs to which group. RabbitMQ only receives protocol actions like ACK/NACK/reject and executes configured queue policies/DLX.

### 3.1. Every Path Needs a Terminal State

A message cannot circulate indefinitely in a "wait and see" state.

```text
RECEIVED
  -> VALIDATING
  -> PROCESSING
     -> APPLIED_AND_COMMITTED -> ACK
     -> TRANSIENT -> WAITING_RETRY -> PROCESSING
     -> DATA_ERROR -> QUARANTINED
     -> BUSINESS_REJECTED -> RECORDED_TERMINAL -> ACK / PARKING
     -> UNKNOWN -> RECONCILING -> APPLIED / RETRY / MANUAL_REVIEW
```

If `MAX_ATTEMPTS` is reached and the failure is still TRANSIENT, the underlying cause may still be temporary; however, the **operational decision must be STOP_AUTO_RETRY and alert/parking**, rather than relabeling it as a "schema error".

## 4. Transient Errors: Retry Only When Conditions Can Change

### 4.1. Common Examples

- Database connection pool full during a load spike, likely to recover.
- Database deadlock/serialization failure where the transaction rolled back.
- Downstream HTTP returning `503 Service Unavailable` during a rolling restart.
- `429 Too Many Requests` with a recommended wait time.
- Brief DNS/network error while a backend cluster switches leaders.
- Distributed lock or token bucket not granted immediately, with a reasonable deadline.
- RabbitMQ connection temporarily drops while the publisher is transferring a message; requires handling **confirm UNKNOWN**.

### 4.2. Retry Is Only Useful When the Root Cause Can Recover

A good sanity-check question:

> "If I send this exact same message again in 10 seconds, will anything **external** be different so the outcome can change?"

If yes (e.g., DB comes back up), retrying is reasonable. If no (e.g., `quantity="abc"`), retrying is useless. If it is unknown whether the side effect occurred (payment timeout), **do not choose retry before checking idempotency**.

### 4.3. In-Process Retry or Delayed Retry?

| Approach | When Suitable | Limitations |
|---|---|---|
| Short in-process retry | Very brief glitch, transaction can be retried | Holds callback/thread, may keep delivery Unacked |
| Broker `requeue=true` | Want to return delivery immediately; have another loop-prevention mechanism | Can redeliver immediately, retry storm |
| Retry queue + TTL + DLX | Need delay across process restarts | Default DLX transfer has at-most-once caveat; TTL is not a precision clock |
| Quorum delayed retry 4.3+ | Quorum queue and supported version/config | Linear backoff mechanism, does not replace app retry budget |
| Outbox/inbox scheduler | Need durable workflow, jitter, deadline, and custom audit | Adds DB/state/worker |
| Circuit breaker | Widespread downstream unavailability | Does not hold messages itself; must coordinate with backpressure/durable source |

### 4.4. Do Not Turn a System-Wide Outage into Millions of Independent Retries

During a 5-minute payment API outage, 100 pods retrying every 100 ms will immediately overload the endpoint again as soon as it recovers. Use:

- Backoff and **jitter**.
- Per-service and per-tenant retry budgets.
- Circuit breakers, bulkheads, and concurrency caps.
- Honoring `Retry-After` when required by the contract.
- Failing fast or holding in a durable source when downstream is unavailable.
- Observability/alerts instead of logging a stack trace on every retry.

## 5. Data Errors: The Same Payload Will Still Fail After Retry

### 5.1. Invalid Data Categories

| Scenario | Classification | Handling |
|---|---|---|
| JSON missing closing brace | PERMANENT_DATA | Quarantine and fix producer/serializer |
| `quantity="abc"` when schema expects integer | PERMANENT_DATA | Do not retry old bytes |
| `eventId` empty when contract requires it | PERMANENT_DATA | Reject/quarantine; hard to make idempotent |
| Unsupported `eventType` enum in current version | Often DATA/COMPATIBILITY | Evaluate schema rollout, no hot retry |
| Payload fails checksum/signature | DATA/SECURITY | Isolate, secure, and audit |
| Message exceeds published max size | PERMANENT_DATA | Reject, do not parse unboundedly |
| Schema registry temporarily unavailable | **TRANSIENT dependency** | Delayed retry, do not conclude bytes are bad |
| Consumer deployed old version during rolling rollout | COMPATIBILITY/OPERATIONAL | Fix rollout/upcast per plan |

If schema v3 is not yet supported by the current consumer, you can **upgrade the consumer** and replay the old message. However, that is a **software/contract change**, not a reason to automatically retry the same message 10,000 times per second.

### 5.2. Decode Errors Can Occur Before the Business Handler Runs

In Spring AMQP, `MessageConverter` can throw an exception before the method annotated with `@RabbitListener` is invoked. A `try/catch` inside the listener **cannot catch** those errors.

Spring uses `ConditionalRejectingErrorHandler` by default to identify certain fatal errors (message conversion, validation/method argument mismatch, etc.) and reject with no-requeue instead of looping infinitely; there are options/version-specific behaviors related to `x-death` and manual ack. You must test against the actual Spring AMQP version and error handler in use. <https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html>

### 5.3. Good Quarantine Requires Enough Investigative Data

A data-error record should contain:

- `eventId`, `schemaVersion`, `contentType`, `sourceQueue`.
- Stable error code: `INVALID_JSON`, `MISSING_FIELD`, `UNSUPPORTED_VERSION`.
- Payload hash or encrypted payload stored in an access-controlled store.
- Timestamp, producer app version, consumer version, correlation/trace ID.
- Reason for not auto-retrying.
- Process to fix schema/producer and then perform a **controlled replay**.

**Do not log raw sensitive payloads** into application logs, metric labels, or default exception stack traces.

## 6. Non-Retryable Business Errors: Terminal Outcome, Not Infrastructure Failure

### 6.1. Examples Permanent by Contract

- `RefundRequested` for a transaction past the refund window where rules permit no exceptions.
- `OrderCancelled` after the order has already been delivered, where the contract specifies final rejection.
- State transition `CANCELLED -> PAID` forbidden by the domain state machine.
- Requester lacks permission for the operation, and permission will not be granted by retrying.
- Event violates a unique business invariant with no automated remediation flow.
- Reference to a permanently deleted entity with no valid reconciliation source.

In these scenarios, **identical retries** may increase load and clutter audits, but they will not change the domain outcome.

### 6.2. Do Not Confuse "Business Rejected" with "Message Should Be Dropped"

There are two right choices depending on the contract:

1. **Terminal ACK:** durably record `REJECTED_BUSINESS` status and reason in a business/audit table, then ACK. The message was **processed to reach a rejection decision**, not necessarily a "system failure".
2. **Parking DLQ:** if human review, policy adjustments, investigation, or conditional replay is needed, reject with no-requeue using a configured DLX.

Do not choose parking solely to put all errors in one place. A DLQ does not inherently understand the meaning of a domain decision.

### 6.3. "Non-Retryable" Conditions Can Change Over Time

`INSUFFICIENT_STOCK` is not always terminal: stock may arrive in 2 hours, or business rules may require immediate out-of-stock notification. If the system supports **backorder/wait-for-stock**, it may be `WAITING_BUSINESS_CONDITION`, a workflow distinct from network transient errors. If the customer's payment window has expired, it may be terminal.

Similarly, `HTTP 409` due to an optimistic version conflict can be handled by reloading state and retrying the transaction **with the new precondition**; it is not permanent by default.

**Classification is a context-dependent contract, not an immutable error-code table across all systems.**

### 6.4. A Business Retry May Be a New Event

When a customer corrects order data and requests the operation again, that is usually a **new command** correlated to the old command, not a blind replay of the old logical event as-is. Distinguish:

```text
eventId=E-100, payload invalid
  -> rejected + parked

customer fixes address and resubmits
  -> eventId=E-101, new valid business command
  -> track causationId=E-100
```

Do not modify the bytes of an already-committed event in the audit trail and assume it is still the exact same original logical event.

## 7. Unknown Outcome: Timeout Does Not Prove Failure

### 7.1. Payment API as a Classic Example

```mermaid
sequenceDiagram
    participant C as Consumer
    participant PSP as Payment API
    participant DB as Business DB
    participant Q as RabbitMQ
    Q->>C: ChargePayment(eventId=E-77)
    C->>PSP: POST charge idempotencyKey=E-77
    PSP->>PSP: Charge may have been recorded
    PSP--xC: Response lost or timed out
    Note over C: UNKNOWN_OUTCOME<br/>uncertain if charge succeeded?
    C->>PSP: GET operation status by key
    PSP-->>C: Confirmed / not-found / pending
    C->>DB: Reconcile per trusted state
    DB-->>C: COMMIT
    C-->>Q: ACK after durable conclusion
```

Do not do this:

```java
catch (SocketTimeoutException e) {
    paymentApi.charge(orderId, amount); // risk of double charge
}
```

If the API supports an **idempotency key valid across retries**, use the **same key**; otherwise, query the status or perform manual reconciliation before issuing another command.

### 7.2. RabbitMQ Publisher Confirm UNKNOWN

The publisher sends a persistent message but loses the connection before seeing the confirm:

- The broker **may have received and persisted** it.
- The broker **may not have received** it either.
- To achieve at-least-once publish, the publisher maintains an outbox and retries with the **same `eventId`**.
- The consumer must deduplicate because retries can create another queued copy.

`basicPublish()` returning normally does not prove the consumer processed it. A publisher confirm ACK alone does not prove the message entered the **right business queue** unless mandatory returns/alternate exchanges are accounted for.

### 7.3. Database Commit Outcome UNKNOWN

If the DB client loses connection right during COMMIT, do not call local `rollback()` and assume the transaction certainly did not commit. Read the state using a business transaction ID/idempotency marker in the DB or run a reconciliation procedure.

**Principle:** When the outcome is ambiguous, ask **"is there a way to check the actual effect?"** before retrying a non-idempotent action.

## 8. Consumer ACK/NACK/Reject: Protocol Behavior Differs from Error Taxonomy

RabbitMQ does not read application exceptions. The broker only knows whether the consumer **acknowledged**, **rejected/nacked**, or **lost the channel**.

| AMQP 0.9.1 Command | Broker Meaning | When to Use |
|---|---|---|
| `basicAck(tag,false)` | Delivery complete; remove broker responsibility | Business commit or durable handoff succeeded |
| `basicReject(tag,false)` | Reject without requeue; dead-letter if source has DLX | Data/permanent error needing parking |
| `basicNack(tag,false,false)` | NACK without requeue; dead-letter if source has DLX | Terminal after retry budget exhausted and DLX exists |
| `basicReject(tag,true)` | Requeue | Only with mechanisms limiting retries and appropriate delay |
| `basicNack(tag,false,true)` | Requeue | Risk of immediate redelivery, hot loop |
| `basicNack(tag,true,false)` | NACK multiple Unacked ≤ tag | Extreme caution when consumer processes concurrently |
| Channel/connection closes while Unacked | Broker may requeue/redeliver | Crash/restart, not necessarily payload error |

### 8.1. ACK After Commit, Not After Merely Enqueuing into RAM

```java
// DANGEROUS:
executor.execute(() -> business.process(message));
channel.basicAck(tag, false); // Task is not guaranteed to have run!
```

The JVM could die right after ACK; the broker no longer holds the message, and the executor queue is lost with RAM. Properly, ACK after **DB commit** or after transferring ownership to a committed **durable inbox**.

### 8.2. Error Classification Does Not Automatically Pick Which DLQ

If the source queue has:

```text
dead-letter-exchange = orders.parking.dlx
dead-letter-routing-key = dead.orders
```

then both `basicReject(false)` due to invalid JSON and `basicNack(false,false)` due to exhausted retry budget go through the **same DLX/routing key**. To separate `data.dlq`, `business.dlq`, and `retry.dlq`, design distinct routing in the application or topology—do not expect the broker to inspect exception types.

### 8.3. DLX and DLQ May Be Missing or Unrouted

Rejecting with no-requeue **does not mean** the message is guaranteed to land in a DLQ. The source must have a DLX, the exchange must exist, and the DLQ must have the proper binding. Default dead-lettering has **at-most-once** failure modes; quorum sources have an at-least-once DLX option under specific conditions. <https://www.rabbitmq.com/docs/dlx>

**Good practice:** test both messageId and `x-death.reason/queue` in the DLQ; do not merely assert that the source queue's Ready count dropped to 0.

### 8.4. Requeue Hot Loop

```mermaid
flowchart LR
    Q[("orders.work")] --> C["Consumer"]
    C -->|"DB still down"| N["basicNack(requeue=true)"]
    N --> Q
```

During a prolonged dependency outage, the consumer can receive the same event continuously, consuming CPU/network, occupying broker I/O, and starving other messages.

Prefetch `1` does not turn this loop into delayed retry. Replace it with **bounded retry** featuring backoff/retention, or stop the consumer and trip a circuit breaker after ensuring a durable source.

## 9. Retry Budget: Limiting Attempts, Time, and Capacity

### 9.1. Defining Attempts

Standardize definitions:

- `attempt=1`: the first business processing attempt.
- `maxAttempts=4`: **at most four processing attempts in total**, including the first.
- `retryCount=max(0,attempt-1)`: number of retries already started.
- `deadline`: final cutoff per SLA/SLO where the result is still meaningful.
- `maxAge`: maximum logical event age for auto-retry.
- `maxTotalDelay`: maximum cumulative time spent on retries.
- `retryBudget`: ratio/number of retries relative to successful processing or downstream capacity.

Two libraries may define `maxRetries` differently from `maxAttempts`. Read the API documentation carefully and document the counting convention.

### 9.2. Fixed Backoff, Exponential Backoff, and Jitter

Example without jitter:

\[
d_k = \min(d_{\max},\, d_0 \times 2^{k-1})
\]

Where `k=1` is the first retry, `d0=1s`, and `dmax=30s`:

| Retry #k | Base Cap Delay | Illustrative Schedule |
|---:|---:|---|
| 1 | 1 s | After first failure |
| 2 | 2 s | After second failure |
| 3 | 4 s | After third failure |
| 4 | 8 s | After fourth failure |
| 5 | 16 s | After fifth failure |
| 6 onward | ≤30 s | Cap reached |

With **full jitter**, choose:

\[
d^{\mathrm{actual}}_k \sim U(0,\,d_k)
\]

Jitter prevents swarms of consumers/pods from retrying at the exact same instant. However, 0 is a possible value, so ensure a minimum delay policy if the workload cannot tolerate immediate retries.

### 9.3. Do Not Retry Past the Business Deadline

A `ReserveInventory` event has a 10-minute business TTL. If retried after 12 minutes, the business action may become invalid even if the DB recovered. The contract should carry an `expiresAt`/deadline, checked on every execution to stop/quarantine when expired.

**Message TTL in RabbitMQ and business deadline are two distinct concepts.** TTL can expire messages per broker policy; the business deadline determines whether applying the side effect is still permitted.

### 9.4. Distinguish Delivery Count from Business Attempts

- Publisher retries can create multiple **queue copies**.
- Broker redeliveries can deliver the same queued message multiple times.
- Spring in-process retry can invoke the handler multiple times within **one delivery**.
- `x-death.count` only increments on **dead-letter events** for a queue/reason pair, not all business attempts.
- `redelivered=true` only states that a delivery was redelivered; it is not a counter.

If you need an exact budget across crashes, persist `(subscription,eventId,attemptState,deadline)` in a **durable store** or use an appropriate broker mechanism—not just an `AtomicInteger` in a single JVM.

### 9.5. Exhausted Retries Do Not Change the Error Category

After four timeouts, the root cause may still be transient. However, the **operational action** is `RETRIES_EXHAUSTED → PARKED/ALERT`.

Good naming:

```text
classification = TRANSIENT
retryable      = false  // current budget exhausted
disposition    = PARKED_FOR_MANUAL_REVIEW
lastError      = DOWNSTREAM_503
```

Do not record `classification=PERMANENT_DATA` merely because it was retried multiple times.

## 10. Recommended Architecture: Classify First, Route/Retry Second

```mermaid
flowchart LR
    P["Publisher + confirms"] --> X{"orders.events"}
    X --> W[("orders.work")]
    W --> C["Consumer + classification"]
    C -->|"SUCCESS/DUPLICATE"| A["Commit + ACK"]
    C -->|"TRANSIENT, budget left"| R["Durable retry scheduler<br/>delay/backoff"]
    R --> W
    C -->|"DATA permanent"| D[("data parking DLQ")]
    C -->|"BUSINESS terminal"| B["Audit result + ACK<br/>or business DLQ"]
    C -->|"UNKNOWN"| U[("Reconciliation inbox/outbox")]
    C -->|"Retry exhausted"| E[("failed parking DLQ")]
```

This diagram is a **target architecture**; RabbitMQ only executes redirections declared via exchanges, queue bindings, DLX, and client actions. There is no built-in consumer that understands `TRANSIENT`, `PERMANENT_DATA`, or `UNKNOWN` branches.

### 10.1. Separate "Storing Failures" from "Scheduling Retries"

A parking DLQ used for triage does not mean messages will automatically re-run. A retry queue using TTL and DLX can return messages to the work queue, but it must have an **attempt limit**. If the broker supports native quorum delayed retry, evaluate whether it fits your version, durability, and SLA before building complex TTL/DLX loops.

### 10.2. Two Failure Windows Requiring Dedicated Design

**Consumer business commit → ACK:**

```text
DB commit succeeds → connection drops before ACK
→ broker may redeliver
→ consumer needs idempotency
```

**Republish to retry queue → ACK source:**

```text
Retry publish ACK from broker → source ACK lost
→ source may redeliver
→ retry queue also already holds a copy
→ two copies of the logical event can exist
```

No default AMQP transaction provides atomic exactly-once across two queues and a DB. You need a stable `eventId`, publisher confirms, duplicate suppression, and durable state.

## 11. Java AMQP 0.9.1 Lab: Classifying Four Messages

This isolated lab demonstrates **one classification policy producing different dispositions**:

1. `E-OK`: succeeds immediately, ACK.
2. `E-TEMP`: simulated dependency failure on the first two attempts; **republish with confirm** to the retry queue, wait for retry queue TTL, then DLX returns it to work; succeeds on the third attempt.
3. `E-DATA`: malformed envelope; **reject no-requeue** so the broker routes it to the parking DLQ.
4. `E-BUSINESS`: domain rule permanently rejects; in this demo, send to **parking DLQ** for inspection without retrying.

**Expected assertions:** two logical events succeed (`E-OK` and `E-TEMP`), `E-TEMP` has two retry handoffs, two permanent dead letters land in the DLQ, and each permanent message has `x-death.reason=rejected`.

This lab does **not** simulate unknown payment timeouts, durable DB idempotency, or cluster failover. The business check uses an in-memory Set only.

### 11.1. Environment

- JDK 17+.
- RabbitMQ AMQP 0.9.1, e.g., local `localhost:5672`.
- Java client 5.x.
- No other consumers and no vhost-wide policies affecting the lab queues.
- New exchange/queue names have a UUID suffix; do not purge/delete shared queues.

If you need a **dedicated lab broker** and ports are free:

```bash
docker run -d --name rabbitmq-failure-classification-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

These are **local lab** credentials; do not use them in production. Do not create the container if another broker already occupies the ports; change host ports/connection settings or use an authorized environment.

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

### 11.2. Topology

```mermaid
flowchart LR
    P["Publisher<br/>4 logical events"] --> WE{"work exchange<br/>direct"}
    WE --> W[("work queue<br/>manual ACK")]
    W --> C["Classifier"]
    C -->|"SUCCESS"| ACK["business success<br/>basicAck"]
    C -->|"TRANSIENT attempt 1,2"| RETRY[("retry.wait<br/>x-message-ttl=700ms")]
    RETRY -->|"expired"| WE
    C -->|"DATA/BUSINESS permanent<br/>basicReject(false)"| DE{"parking DLX"}
    DE --> DLQ[("parking DLQ")]
```

**An important point:** the retry queue has its DLX pointing to the **work exchange**, while the work queue has its DLX pointing to the **parking exchange**. Those are two distinct **source→DLX relationships**—not every dead letter is a permanent failure message.

### 11.3. Complete Java Code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

public final class FailureClassificationLab {
    private static final long CONFIRM_TIMEOUT_MS = 5_000;
    private static final int MAX_RETRY_HANDOFFS = 2;

    private enum Category {
        SUCCESS, TRANSIENT, PERMANENT_DATA, PERMANENT_BUSINESS
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String suffix = UUID.randomUUID()
                .toString().substring(0, 8);
        String workExchange = "lab.failure.work.ex." + suffix;
        String workQueue = "lab.failure.work.q." + suffix;
        String retryQueue = "lab.failure.retry.q." + suffix;
        String parkingExchange = "lab.failure.dead.ex." + suffix;
        String parkingQueue = "lab.failure.dead.q." + suffix;

        // Callback basic.return runs on the client dispatch thread.
        Set<String> returnedIds = ConcurrentHashMap.newKeySet();
        Set<String> applied = new HashSet<>();
        int retryHandoffs = 0;

        try (Connection connection =
                     factory.newConnection("failure-classifier-" + suffix);
             Channel admin = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel worker = connection.createChannel();
             Channel parkingReader = connection.createChannel()) {

            admin.exchangeDeclare(
                    workExchange, BuiltinExchangeType.DIRECT, true);
            admin.exchangeDeclare(
                    parkingExchange, BuiltinExchangeType.DIRECT, true);

            admin.queueDeclare(
                    parkingQueue, true, false, false,
                    Map.of("x-queue-type", "classic"));
            admin.queueBind(
                    parkingQueue, parkingExchange, "dead");

            Map<String, Object> workArgs = new HashMap<>();
            workArgs.put("x-queue-type", "classic");
            workArgs.put("x-dead-letter-exchange", parkingExchange);
            workArgs.put("x-dead-letter-routing-key", "dead");

            admin.queueDeclare(
                    workQueue, true, false, false, workArgs);
            admin.queueBind(workQueue, workExchange, "work");

            Map<String, Object> retryArgs = new HashMap<>();
            retryArgs.put("x-queue-type", "classic");
            retryArgs.put("x-message-ttl", 700);
            retryArgs.put("x-dead-letter-exchange", workExchange);
            retryArgs.put("x-dead-letter-routing-key", "work");

            admin.queueDeclare(
                    retryQueue, true, false, false, retryArgs);

            publisher.confirmSelect();
            publisher.addReturnListener(returned ->
                    returnedIds.add(
                            returned.getProperties().getMessageId()));

            // Publish 4 events, each with a distinct eventId.
            publishConfirmed(
                    publisher, workExchange, "work",
                    "E-OK", "ok|E-OK", 0, returnedIds);
            publishConfirmed(
                    publisher, workExchange, "work",
                    "E-TEMP", "transient|E-TEMP", 0, returnedIds);
            publishConfirmed(
                    publisher, workExchange, "work",
                    "E-DATA", "not-an-envelope", 0, returnedIds);
            publishConfirmed(
                    publisher, workExchange, "work",
                    "E-BUSINESS", "business|E-BUSINESS",
                    0, returnedIds);

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(15);

            while (System.nanoTime() < deadline) {
                GetResponse response =
                        worker.basicGet(workQueue, false);

                if (response == null) {
                    if (applied.size() == 2
                            && admin.queueDeclarePassive(parkingQueue)
                                    .getMessageCount() == 2) {
                        break;
                    }
                    Thread.sleep(40);
                    continue;
                }

                long tag = response.getEnvelope().getDeliveryTag();
                String eventId = response.getProps().getMessageId();

                int retryCount = retryCount(response);
                Category category = classify(response, retryCount);

                switch (category) {
                    case SUCCESS:
                        // IN-MEMORY simulation of idempotency ONLY.
                        applied.add(eventId);
                        worker.basicAck(tag, false);
                        System.out.println("ACK success " + eventId
                                + " retryCount=" + retryCount);
                        break;

                    case TRANSIENT:
                        if (retryCount >= MAX_RETRY_HANDOFFS) {
                            // Budget exhausted: parking, no loop.
                            worker.basicReject(tag, false);
                            System.out.println(
                                    "PARK exhausted " + eventId);
                            break;
                        }

                        // Publish to retry queue and WAIT for confirm
                        // BEFORE ACKing the delivery on work queue.
                        publishConfirmed(
                                publisher, "", retryQueue,
                                eventId,
                                new String(
                                        response.getBody(),
                                        StandardCharsets.UTF_8),
                                retryCount + 1,
                                returnedIds);

                        worker.basicAck(tag, false);
                        retryHandoffs++;
                        System.out.println("SCHEDULE retry " + eventId
                                + " nextRetryCount=" + (retryCount + 1));
                        break;

                    case PERMANENT_DATA:
                    case PERMANENT_BUSINESS:
                        // DLX is configured on work queue.
                        // Error is logged with classification in the app.
                        // x-death.reason will be rejected for both.
                        worker.basicReject(tag, false);
                        System.out.println(
                                "PARK " + category + " event=" + eventId);
                        break;
                }
            }

            require(applied.equals(Set.of("E-OK", "E-TEMP")),
                    "Expected 2 successful logical event IDs");
            require(retryHandoffs == 2,
                    "Transient event must schedule 2 retries");
            require(
                    admin.queueDeclarePassive(parkingQueue)
                            .getMessageCount() == 2,
                    "Expected exactly 2 parked messages");

            Set<String> parkedIds = new HashSet<>();
            for (int i = 0; i < 2; i++) {
                GetResponse parked =
                        parkingReader.basicGet(parkingQueue, false);
                require(parked != null, "Expected parking delivery");

                String eventId = parked.getProps().getMessageId();
                require(parkedIds.add(eventId),
                        "Unexpected duplicate in clean lab");

                String reason = deathReason(parked);
                require("rejected".equals(reason),
                        "Expected x-death.reason=rejected");
                System.out.println("DLQ eventId=" + eventId
                        + " reason=" + reason);

                parkingReader.basicAck(
                        parked.getEnvelope().getDeliveryTag(), false);
            }

            require(
                    parkedIds.equals(Set.of("E-DATA", "E-BUSINESS")),
                    "Only permanent messages should be parked");

            System.out.println("PASS: transient retried, "
                    + "permanent parked, success ACKed");
            System.out.println("Resources prefix: lab.failure.*."
                    + suffix);

            // Delete only lab resources with this suffix
            // AFTER evidence is saved. Durable queues do not
            // auto-delete when Connection closes.
        }
    }

    private static Category classify(
            GetResponse response, int retryCount) {

        String text = new String(
                response.getBody(), StandardCharsets.UTF_8);
        String[] fields = text.split("\\|", -1);
        String eventId = response.getProps().getMessageId();

        if (fields.length != 2
                || eventId == null
                || !eventId.equals(fields[1])) {
            return Category.PERMANENT_DATA;
        }

        return switch (fields[0]) {
            case "ok" -> Category.SUCCESS;
            case "transient" ->
                    retryCount < MAX_RETRY_HANDOFFS
                            ? Category.TRANSIENT : Category.SUCCESS;
            case "business" -> Category.PERMANENT_BUSINESS;
            default -> Category.PERMANENT_DATA;
        };
    }

    private static int retryCount(GetResponse response) {
        Map<String, Object> headers =
                response.getProps().getHeaders();
        if (headers == null) {
            return 0;
        }
        Object raw = headers.get("app-retry-count");
        return raw instanceof Number
                ? ((Number) raw).intValue() : 0;
    }

    private static void publishConfirmed(
            Channel channel, String exchange, String routingKey,
            String eventId, String body, int retryCount,
            Set<String> returnedIds) throws Exception {

        Map<String, Object> headers = new HashMap<>();
        headers.put("app-retry-count", retryCount);

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .deliveryMode(2)
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .headers(headers)
                        .build();

        channel.basicPublish(
                exchange, routingKey, true, props,
                body.getBytes(StandardCharsets.UTF_8));

        // Broker ACK does not prove the consumer processed it.
        channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);

        // Mandatory return can accompany a publisher ACK.
        require(!returnedIds.contains(eventId),
                "Unroutable eventId=" + eventId);
    }

    private static String deathReason(GetResponse response) {
        Map<String, Object> headers =
                response.getProps().getHeaders();
        require(headers != null, "Missing headers");

        Object history = headers.get("x-death");
        require(history instanceof List<?>, "Missing x-death");
        List<?> events = (List<?>) history;
        require(!events.isEmpty(), "Empty x-death");

        Object first = events.get(0);
        require(first instanceof Map<?, ?>,
                "Invalid x-death AMQP table");

        return String.valueOf(
                ((Map<?, ?>) first).get("reason"));
    }

    private static void require(boolean pass, String detail) {
        if (!pass) {
            throw new IllegalStateException(detail);
        }
    }
}
```

### 11.4. Illustrative Output

```text
ACK success E-OK retryCount=0
SCHEDULE retry E-TEMP nextRetryCount=1
PARK PERMANENT_DATA event=E-DATA
PARK PERMANENT_BUSINESS event=E-BUSINESS
SCHEDULE retry E-TEMP nextRetryCount=2
ACK success E-TEMP retryCount=2
DLQ eventId=E-DATA reason=rejected
DLQ eventId=E-BUSINESS reason=rejected
PASS: transient retried, permanent parked, success ACKed
```

Log order may vary due to TTL/delivery scheduling; do not assert line ordering. What matters is that **the two permanent messages are not retried**, and the transient message completes after two scheduled retries.

### 11.5. Accurate Analysis of x-death and Counters in the Lab

`E-TEMP` enters `retryQueue` and expires its TTL, so it can carry `x-death.reason=expired` upon returning to the work queue. In the lab code, when **the application republishes the message** to the retry queue, it **creates new BasicProperties** and **only copies app-retry-count**, rather than using `x-death.count` as the processing count.

The two messages `E-DATA` and `E-BUSINESS` are dead-lettered by the broker from the work queue, so they have `x-death.reason=rejected`. That header **does not indicate** data vs. business; the classification comes from code and should be recorded in logs/audits accordingly.

### 11.6. Limitations to Disclose

- This is a **lab**, not a complete production application.
- Idempotency uses an in-memory `HashSet`; if the JVM crashes, state is lost.
- `E-TEMP` is programmed to succeed on the second retry; there is no real DB/API outage.
- Retry queue TTL uses an approximate delay, not an exact timing guarantee.
- Source→retry publish ACK followed by source ACK is **not atomic**, so duplicates can still occur.
- Default DLX routing from the retry queue back to work or from work to parking has an at-most-once caveat; when stronger safety is needed, evaluate source quorum at-least-once DLX and its conditions.
- `app-retry-count` is an application header; do not treat it as a security boundary from untrusted sources.
- Add try/catch/reconnect handling, metrics, source outbox, and durable idempotency before production.
- Clean up only the queues/exchanges with the lab's UUID suffix; do not purge shared queues.

## 12. Spring AMQP: Classifying Exceptions Before Container Decisions

Spring has multiple error-handling layers:

1. **Message converter** can fail **before invoking the listener**.
2. The listener runs validation/domain processing and can throw exceptions.
3. A retry interceptor (if configured) can retry within/across deliveries.
4. The container/error handler decides ACK, reject/no-requeue, or requeue.
5. Broker DLX/policy decides where rejected messages go.

### 12.1. Listener Code Distinguishing Data, Business, and Dependencies

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ClassifiedOrderListener {
    private final OrderProcessor processor;

    public ClassifiedOrderListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
            queues = "orders.work",
            containerFactory = "ordersListenerContainerFactory")
    public void handle(Message message) {
        try {
            // OrderProcessor is an application service.
            // It must commit the business transaction/idempotency
            // before the method returns normally.
            processor.validateAndProcessOnce(message.getBody());

        } catch (InvalidOrderMessageException badData) {
            throw new AmqpRejectAndDontRequeueException(
                    "DATA_PERMANENT", badData);

        } catch (PermanentOrderDecisionException terminal) {
            // Demo chooses parking; if the business rejection
            // is already a committed result, you can ACK instead of DLQ.
            throw new AmqpRejectAndDontRequeueException(
                    "BUSINESS_TERMINAL", terminal);

        } catch (TemporaryDependencyException transientError) {
            // Do not wrap in ARADRE immediately: let the retry policy
            // handle bounded retries before parking.
            throw transientError;
        }
    }
}
```

The classes `OrderProcessor`, `InvalidOrderMessageException`, `PermanentOrderDecisionException`, and `TemporaryDependencyException` are defined by the application.

### 12.2. AUTO Is Spring Container ACK After Listener, Not Broker autoAck

With `AcknowledgeMode.AUTO`, Spring ACKs when the listener completes successfully. `AcknowledgeMode.NONE` is what corresponds to broker-level autoAck. If a listener only submits work to an in-memory executor and returns, AUTO can ACK **before the business effect commits**.

Do not both manually call `basicAck` and leave AUTO ACK enabled on the same delivery without thoroughly understanding the container contract.

### 12.3. Configuring Bounded Retry on the Listener Container

Spring Boot example for `SimpleMessageListenerContainer`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password from SPRING_RABBITMQ_PASSWORD
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 4
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 2s
```

**Explanation:** `default-requeue-rejected: false` prevents a listener exception after retries are exhausted from being requeued infinitely; the broker dead-letters it if the queue has a DLX. The `max-attempts` property belongs to Spring Boot's configuration contract; check the framework version you are running.

**Important warning:** Default Spring Retry configuration **does not automatically distinguish every business exception**. An `AmqpRejectAndDontRequeueException` thrown by the listener may still be intercepted/retried by the retry interceptor before reaching the container if the retry classifier has not excluded it. To ensure **permanent data/business errors are not retried even inside the interceptor**, configure a `RetryPolicy` with an **exception classifier** checking the root cause and `traverseCauses=true`, or separate validation/listener layers before the retry advice.

Do not present the YAML above as a guarantee that "only transient errors are retried" without testing the actual exception cause chain.

### 12.4. More Detailed RetryOperationsInterceptor Configuration

Spring AMQP provides `RetryInterceptorBuilder` and `MessageRecoverer`. This example illustrates the mechanism; add a classifier/transaction context for production:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

public class ListenerRetryConfiguration {
    public RetryOperationsInterceptor boundedAdvice() {
        return RetryInterceptorBuilder.stateless()
                .maxRetries(3)
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }
}
```

`RejectAndDontRequeueRecoverer` rejects with no-requeue once the retry policy exhausts its budget, allowing the broker DLX to handle it if the topology is valid. You must **attach the advice** to the listener container and configure **exception classification**, rather than treating this interceptor as an automatic feature requiring no design.

If the listener participates in a transaction spanning the callback or needs delivery rollback across retries, consider **stateful retry**; stateless is not suitable for every transaction model. With stateful retry, you need a stable message identity and must handle missing `messageId` appropriately for your version. <https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html>

### 12.5. Errors Occurring Before the Listener Is Invoked

Spring AMQP's default `ConditionalRejectingErrorHandler` recognizes certain fatal errors:

- `MessageConversionException`.
- Validation / method argument mismatch.
- Certain exceptions from method conversion or type mismatch.

If fatal, the container can reject with no-requeue to avoid a poison loop. When a message already has `x-death` and encounters a fatal exception, options such as `discardFatalsWithXDeath` and `rejectManual` can alter behavior depending on version.

**Test "invalid bytes before the listener" too**, not just exceptions thrown by the business method. The source queue needs a DLX/binding if you want to retain rejected messages.

### 12.6. RepublishMessageRecoverer Is Not Equivalent to Broker DLX

Spring provides `RepublishMessageRecoverer`: once retries are exhausted, **the application itself publishes** the failed message to another exchange. When the recoverer handles it and returns normally, the source delivery can be ACKed, so it is **not** broker dead-lettering and does not automatically generate `x-death`.

When safety during republish is required, see `RepublishMessageRecovererWithConfirms` to check confirms/returns before considering the transfer successful. Idempotency is still required because the source ACK can be lost after a successful republish.

**Do not conflate "Spring republisher" with "RabbitMQ DLX republish" as a single mechanism.**

## 13. Idempotency Rules for Every Retryable Branch

### 13.1. A Logical Event Can Appear Multiple Times

```text
Logical event ID: E-177
  Publish attempt 1 → confirmed but confirm ACK lost
  Publish attempt 2 → same eventId
  Delivery attempt 1 → DB commit, consumer ACK lost
  Delivery attempt 2 → redelivery

Business effect expected: exactly once per subscription/eventId
```

Do not infer from `redelivered=false` that the eventId has never been processed; a publisher retry creates a **new queued copy** that the broker will not mark as redelivered.

### 13.2. Unique Constraint + Transaction

```sql
CREATE TABLE processed_events (
    subscription VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscription, event_id)
);

CREATE TABLE inventory_reservations (
    order_id VARCHAR(150) PRIMARY KEY,
    quantity BIGINT NOT NULL DEFAULT 0
);
```

Transaction mindset:

```text
BEGIN DB TX
  INSERT processed_events(subscription,eventId,payloadHash)
    IF NOT EXISTS
  IF insert succeeded:
      apply business side effect
  ELSE:
      validate stored payload hash/identity
      do not repeat business effect
COMMIT

Only after commit:
  ACK RabbitMQ delivery
```

Do not place the `INSERT` and the business update in **two independent transactions**; if a crash occurs in between, the idempotency marker could say "already processed" while the side effect never happened.

### 13.3. Retries Can Face Changed External State

A request rejected due to "insufficient stock" and retried after restocking may succeed, yet it still needs to check the `deadline`/order expiration and order status; do not apply an expired action. Idempotency **does not replace** checking business preconditions.

### 13.4. External APIs Do Not Participate in the DB Transaction

If the consumer charges a card, sends an email, or calls a third-party API, DB uniqueness **does not automatically** make the external side effect exactly-once. Use an idempotency key downstream or an outbox/workflow capable of reconciliation.

## 14. RabbitMQ 4.3+ Quorum Delayed Retry and Delivery Limit

### 14.1. Native Delayed Retry as an Alternative to TTL+DLX

As of RabbitMQ 4.4, quorum queues from **4.3** onward support configurable delayed retry with **linear backoff** for returned messages:

```text
delay = min(min_delay × delivery_count, max_delay)
```

Supported queue args/policies include `delayed-retry-type`, `delayed-retry-min`, and `delayed-retry-max` per the docs/version. Retry types can apply to all/failed/returned. **Do not confuse application exponential backoff** with a broker mechanism that uses linear delay.

### 14.2. basic.reject and basic.nack Differ in Poison Counting

As of RabbitMQ 4.3+:

- `basic.reject` with requeue can increment the **failed-delivery count**.
- `basic.nack` with requeue **does not** increment `delivery-count` under the new semantics.
- `x-acquired-count` records how many times the broker delivered/acquired the message; it differs from `x-delivery-count`.
- The quorum default delivery limit starting in RabbitMQ 4.0 is **20** (configurable).
- Therefore, if a consumer repeatedly uses `basic.nack(requeue=true)` and relies solely on `delivery-limit` to move poison messages to the DLQ, messages **can loop unboundedly** on 4.3+.

Source: <https://www.rabbitmq.com/docs/quorum-queues>.

### 14.3. Quorum delivery-limit Does Not Replace Application Classification

The poison limit is a **broker safeguard**, not a domain rule evaluator. An invalid message can be rejected on the very first attempt without waiting through 20 deliveries. A transient error may need a few retries with backoff per SLA, rather than treating delivery-limit as a scheduler.

### 14.4. Default DLX and At-Least-Once Dead-Lettering

Default internal dead-lettering has **at-most-once transfer** failure modes. A source quorum queue can enable `dead-letter-strategy=at-least-once` with `overflow=reject-publish` and other conditions; the source holds messages pending until the target confirms, though this can create **duplicates** in the DLQ.

Do not claim "we have a DLQ so no messages are lost" without verifying queue type, routing, confirms/strategy, and the failure model. <https://www.rabbitmq.com/docs/dlx>

## 15. Testing Classification: Both Positive and Negative Tests Are Required

A regression suite must test more than the happy path `OK → ACK`. You also need tests asserting that **permanent errors are not retried** and **transient errors are not discarded prematurely**.

| ID | Input / Fault | Expected Category | Appropriate Action | Oracle |
|---|---|---|---|---|
| **F-00** | Valid payload, DB OK | SUCCESS | Commit + ACK | Effect count=1 |
| **F-01** | DB timeout before transaction | TRANSIENT | Bounded retry | Eventually applied once |
| **F-02** | DB deadlock rollback | TRANSIENT | Retry transaction | No partial commit |
| **F-03** | Brief HTTP 503 | TRANSIENT | Backoff + jitter | Retry count ≤ max |
| **F-04** | HTTP 429 + Retry-After | TRANSIENT/rate limited | Respect delay | Do not exceed rate |
| **F-05** | Invalid JSON syntax | PERMANENT_DATA | Reject→DLQ | Retry count=0 |
| **F-06** | Missing required eventId | PERMANENT_DATA | Quarantine | Do not generate random eventId to mask it |
| **F-07** | Converter fails before listener | PERMANENT_DATA | Spring fatal handling | Listener does not run, DLQ receives |
| **F-08** | Unsupported schema version | DATA/COMPATIBILITY | Quarantine/rollout | No hot loop |
| **F-09** | Order already shipped, cancel permanently forbidden | PERMANENT_BUSINESS | Audit+ACK/parking | State untouched |
| **F-10** | Insufficient inventory, workflow allows waiting for restock | BUSINESS_WAIT | Workflow deadline | Not mistaken for network error |
| **F-11** | Optimistic lock conflict | TRANSIENT/CONFLICT | Reload+retry with bounded attempts | Version invariant |
| **F-12** | Payment request timeout after send | UNKNOWN_OUTCOME | Reconcile/idempotency | No double charge |
| **F-13** | Publisher confirm timeout | UNKNOWN_OUTCOME | Outbox retry same eventId | Business effect once |
| **F-14** | Consumer crash after DB commit before ACK | DUPLICATE on redelivery | Dedup + ACK | No repeated effect |
| **F-15** | Source queue has no DLX | DISPOSITION CONFIG ERROR | Alert | Do not pretend "parked" |
| **F-16** | Retry queue TTL expired, DLX target down | TRANSFER FAILURE | Detection, recovery plan | Do not silently treat as success |
| **F-17** | Transient persists until max attempts | RETRY_EXHAUSTED | Parking+alert | No endless loop |
| **F-18** | Quorum continuous `basic.nack(requeue=true)` | HOT REQUEUE | Block, fix policy | Do not rely on delivery-limit |
| **F-19** | Two messages with same eventId but different payloads | IDENTITY CONFLICT | Quarantine/audit | Do not ACK fake duplicate |
| **F-20** | DLQ operator replay | REPLAY | Confirm-first, dedup | No second effect |
| **F-21** | Schema registry outage but payload valid | TRANSIENT DEPENDENCY | Delayed retry | Do not misroute to DATA DLQ |
| **F-22** | Payment API lacks idempotency support | UNKNOWN + RISK | Manual reconciliation | No auto duplicate |
| **F-23** | Retry after business deadline | EXPIRED_BUSINESS | Stop + audit | Do not apply expired command |
| **F-24** | Queue overflow reject-publish | PUBLISH NOT ACCEPTED | Backpressure, outbox retained | Source event not lost |
| **F-25** | Two replicas/pods retry same event | DEDUP/CONCURRENCY | DB unique+lock | Exactly one DB effect |

### 15.1. Inject Faults at the Exact Cut Points

To test F-14, stop the consumer **after DB COMMIT but before ACK**; do not use a random sleep and claim you verified the failure window.

To test F-12, the mock API must have a branch where **the server committed but the response was lost**, not just throwing an exception before processing.

To test F-05, ensure the converter actually receives **malformed bytes**, rather than the business method throwing an error with the same name.

### 15.2. Key Invariants

```text
For event E-101:
  durableSourceExistsOrAlreadyCommitted = true
  businessEffectCount(E-101, subscription) <= 1
  autoRetryAttempts(E-101) <= configuredMaxAttempts
  permanentDataRetryCount(E-101) = 0
  terminalOutcomeEventuallyRecorded(E-101) = true

If UNKNOWN:
  no repeated non-idempotent action before reconciliation
```

You cannot demand that the system always finishes within 1 second when downstream can have prolonged outages; liveness invariants require **deadlines/assumptions**.

## 16. Observability: Which Metrics Reveal Misclassification?

| Recommended Metric | Signal |
|---|---|
| `consumer_success_total` | Messages processed and committed successfully |
| `consumer_transient_failure_total` | Retryable dependency failures |
| `consumer_data_rejection_total` | Invalid payload/schema |
| `consumer_business_terminal_total` | Terminal domain rejections |
| `consumer_unknown_outcome_total` | Side effect outcome unknown |
| `consumer_duplicate_suppressed_total` | Duplicates without repeated effect |
| `retry_scheduled_total` | Durable retry handoffs |
| `retry_attempts_total` | Business processing attempts |
| `retry_exhausted_total` | Budget exhausted/stopped |
| `retry_queue_oldest_age_seconds` | Is the retry backlog delayed too long? |
| `parking_dlq_messages_ready` | Messages awaiting triage |
| `parking_dlq_oldest_age_seconds` | Triage backlog age |
| `publisher_confirm_unknown_total` | Publishes with unknown outcome |
| `publisher_returns_total` | Unroutable to target queue |
| `downstream_circuit_open_total` | Dependency outage/rate limit |
| `business_reconciliation_pending` | UNKNOWN requests awaiting investigation |
| `db_pool_pending` / `db_deadlock_total` | DB bottleneck |
| `queue_messages_ready` / `queue_messages_unacknowledged` | Pending and in-flight workload |
| `consumer_redelivery_total` | Lost ACK, crash, or broker retry |

Metric names are **instrumentation suggestions**, not a guarantee that the RabbitMQ exporter provides these exact names.

### 16.1. Do Not Use eventId as a Metric Label

`eventId`, `orderId`, and `transactionId` have high cardinality; keep them in structured logs/traces with appropriate access control. Prometheus labels should be bounded values such as `service`, `queue`, `failureClass`, and `errorCode`.

### 16.2. Record Structured Error Records

```json
{
  "eventId": "E-101",
  "subscription": "order-processor",
  "failureClass": "TRANSIENT",
  "errorCode": "DB_CONNECTION_TIMEOUT",
  "attempt": 2,
  "maxAttempts": 4,
  "nextRetryAt": "2026-11-28T09:00:04Z",
  "deadlineAt": "2026-11-28T09:10:00Z",
  "disposition": "WAITING_RETRY",
  "sourceQueue": "orders.work",
  "retryQueue": "orders.retry.wait",
  "lastErrorRef": "trace-abc-123"
}
```

Do not write raw credentials, auth headers, payment tokens, or bodies containing PII to unauthorized logs/DLQs.

### 16.3. Signs Classification Is Wrong

- `transient_failure_total` climbs while `retry_success_total` stays near 0 over a long period.
- Queue Ready=0 while Unacked is high and the DB pool is saturated: too many retries may be held inside callbacks.
- A schema error causes dozens of redeliveries: fatal/poison policy is not working.
- The DLQ contains 80% brief 503 errors: the retry budget may be too small or downstream was not recovered properly.
- Payment side effects are duplicated for the same eventId: idempotency is not durable.
- After upgrading Spring AMQP, fatal conversion errors vanish from the DLQ: check `ConditionalRejectingErrorHandler` and `discardFatalsWithXDeath`.

## 17. Runbook for a Mass Failure Incident

### Step 1 — Freeze Further Damage, Do Not Purge Immediately

When the DLQ spikes, do not purge. Record the timestamp, queue/vhost, application release, broker version, policies, and error codes. If consumers are hot-requeuing and generating load, reduce concurrency/open the circuit within operational bounds.

### Step 2 — Classify Using a Verified Sample

Sample eventIds, failure causes, and protected payload metadata. Check schema, validation, DB/API status, and event business state. Do not assume all errors are transient just because they happen at the same time.

### Step 3 — Determine Blast Radius

- Only one message/schema version or all messages?
- One tenant or system-wide?
- One instance or all pods?
- Any publisher returns/confirm timeouts?
- Any quorum unavailability/connection blocked/disk alarms?

### Step 4 — Choose Strategy per Category

- **DATA:** stop retries, fix producer/consumer compatibility, quarantine and audit.
- **BUSINESS TERMINAL:** record rejection decision; ACK/park per contract.
- **TRANSIENT:** shed load, wait for dependency health, retry with backoff + budget.
- **UNKNOWN:** reconciliation and idempotency; no blind repeated side effects.
- **DUPLICATE:** verify marker, ACK if already processed.
- **OPERATIONAL BLOCKER:** fix permissions/topology/config, do not alter message classification.

### Step 5 — Controlled Replay

When replaying the DLQ:

1. Select the exact set of eventIds and check business deadlines.
2. Verify downstream is ready and the code fix is deployed.
3. Preserve logical `eventId`, add a separate `replayAttemptId` for audit.
4. Publish with confirms + mandatory/returns checks; do not ACK the DLQ before proof of proper routing.
5. Use idempotent consumers because confirm/ACK loss can create duplicates.
6. Respect aggregate ordering/versioning when replaying old events.
7. Monitor throughput, p99 latency, DLQ age, and downstream saturation.

### Step 6 — Add a Regression Test for the Root Cause

If the incident happened because malformed JSON was requeued 30,000 times, the regression test must prove that **malformed bytes are rejected with no-requeue even when the listener does not run**, not merely that "the JSON parser throws an exception".

## 18. Anti-Patterns to Catch in Code Review

| Anti-Pattern | Why It Is Wrong | Replacement |
|---|---|---|
| `catch(Exception) { nack(true); }` | Retries every error type, prone to hot loops | Classify and use bounded delayed retry |
| `catch(Exception) { ack(); }` | Can delete uncommitted messages | ACK after commit/durable handoff |
| Retrying data errors 100 times | Bytes will not fix themselves | Quarantine, fix producer/schema |
| Treating business reject as DB outage | Causes load, domain mismatch | Terminal decision + audit |
| Retrying payment timeout with new charge key | Double charge | Stable idempotency key + status query |
| `maxRetries` without deadline | Retries expired commands | Deadline + maxAttempts + budget |
| Retry count only in RAM | Crash resets budget | Durable counter/appropriate broker mechanism |
| Using `x-death.count` as handler attempts | Different concepts | App attempt state |
| Source DLX without target binding | Discards on reject | Declare/bind and test |
| Dumping all errors into one shared DLQ | Hard to triage, wrong retention/security | Group by severity/service/tenant |
| Spring AUTO + fire-and-forget executor | ACKs before business commit | Async completion or durable inbox |
| Spring retries all exceptions then `defaultRequeueRejected=true` | Can redeliver infinitely after exhaustion | Classifier + terminal routing |
| Republish retry then ACK source without confirm | Can lose transfer | Confirm/return check before ACK |
| Quorum `basic.nack(true)` relying on delivery limit | 4.3+ does not increment failed-delivery count | Separate retry control and version awareness |
| Treating 429 as data error | Ignores rate limiter | Backoff/Retry-After |
| Treating 409 as always permanent | May be optimistic conflict | Inspect domain/transaction contract |
| Treating 404 as always transient | Many 404s are permanently missing resources | Retry only with eventual consistency evidence |
| Logging raw stack traces containing secrets | Data leak | Redaction, structured errors |
| Purging DLQ to "fix the dashboard" | Destroys evidence and data | Triage/replay/archive with audit |

## 19. Exercises and Practice Questions

### Exercise A — Scenario Classification

Fill in `TRANSIENT`, `PERMANENT_DATA`, `PERMANENT_BUSINESS`, `UNKNOWN`, or `DUPLICATE`:

1. DB returns `SQLTransientConnectionException` before the transaction starts.
2. JSON is missing a closing brace.
3. Payment API times out after sending POST; unknown whether the server charged.
4. Message with eventId already in `processed_events`, matching hash.
5. Order is already SHIPPED; CANCEL command is permanently forbidden.
6. Schema registry is unreachable for 10 seconds.
7. Consumer receives a message with an amount field as the string `"one dollar"`.
8. HTTP 409 from optimistic locking when a newer version was already committed.

**Suggested Answers:** (1) TRANSIENT; (2) DATA; (3) UNKNOWN; (4) DUPLICATE; (5) BUSINESS; (6) TRANSIENT dependency; (7) DATA; (8) needs state reload: conditional transaction retry may apply, not automatically permanent.

### Exercise B — Negative Product Quantity Error

Event `ReserveStock(quantity=-2)` enters the consumer. Is this malformed JSON, semantic validation, or business terminal? Identify the data sources and contracts to check to decide. If a correction arrives via a new command, why should the old bytes not be retried?

### Exercise C — basicAck, basicNack, and basicReject

Given three cases:

- Successful DB commit.
- Invalid schema that must go to DLQ.
- Downstream 503 with retry budget remaining.

Choose the RabbitMQ ACK/reject action, and explain why immediate `basicNack(requeue=true)` is not delayed retry.

### Exercise D — Unknown Payment Outcome

Draw a sequence diagram when a charge succeeds on the PSP but the response times out. Design a stable idempotency key and status lookup API. If the PSP supports neither idempotency nor lookup, how do you limit double charges?

### Exercise E — Backoff

`maxAttempts=4` including the first attempt, `d0=2s`, multiplier 2, `maxDelay=10s`. Compute the three base delays between attempts: **2s, 4s, 8s**, before jitter. If 3 seconds remain until the business deadline, should an 8-second retry be scheduled?

### Exercise F — Java Lab

Run `FailureClassificationLab` on a lab broker and record:

- How many times E-TEMP is republished to the retry queue.
- How many times the E-TEMP handler is invoked.
- The two eventIds in the parking DLQ.
- `x-death.reason` of the parked events.
- Why `x-death` on messages from the retry queue does not equal app retry attempts.
- What can happen if a publisher confirm times out after the message entered the retry queue but before source ACK?

### Exercise G — Spring Converter Error

A message with an invalid `content_encoding` fails before the listener method is entered. Why cannot `try/catch InvalidPayloadException` inside the listener catch it? Which error handler should be checked? Why must DLQ routing be asserted rather than just seeing an exception log?

### Exercise H — Business Conditions Are Not Always Terminal

A customer requests ReserveStock, stock is temporarily short, but the business rule is "pre-order reservation held for 48 hours". Is this truly `PERMANENT_BUSINESS`? Design a deadline, condition trigger, or scheduled workflow instead of a few-second network retry.

### Exercise I — Retry Budget Across Crashes

A transient event has maxAttempts=4. The consumer runs twice and then the pod restarts, resetting an `AtomicInteger` to 0. Explain how to store attempts durably and why the broker `delivery-limit` does not always equal the number of business method executions.

### Exercise J — Data Poison Test

Create malformed JSON followed by a valid message. The test must assert:

- Malformed does not occupy the consumer forever.
- Malformed goes to parking or is terminally audited.
- The valid message is processed.
- No hot loop or blocking of the whole queue.
- No message loss due to a missing DLX binding.

### Exercise K — When to Return Success Instead of Retrying

A duplicate eventId arrives because an ACK was lost; `processed_events` already has a row with a matching hash. Why should the handler **ACK after verifying already processed**, instead of calling the payment API again or sending it to the DLQ?

### Exercise L — Design Your Own Matrix

For the `inventory-reserver` service, create 10 cases with the columns:

```text
ScenarioId | ErrorCode | FailureClass | RetryableNow |
MaxAttempts | Deadline | DelayPolicy | AckDisposition |
DLQDestination | Evidence | ExpectedBusinessEffect
```

At least two cases must be negative tests detecting **data poison being retried** and **unknown side effect being executed twice**.

## 20. Production Checklist Before Enabling Retries

- [ ] Have a stable taxonomy and error codes for DATA, BUSINESS, TRANSIENT, UNKNOWN, and DUPLICATE.
- [ ] Base classification on **root-cause and side-effect contracts**, not exception class or HTTP status alone.
- [ ] Distinguish invalid schema from schema registry/serializer dependency outages.
- [ ] Audit business terminals; do not auto-retry hoping state changes.
- [ ] Payment/external API timeouts have idempotency keys or reconciliation.
- [ ] `eventId` is stable across publisher retries and consumer redeliveries.
- [ ] Unique constraint + DB transaction prevents duplicate business effects.
- [ ] ACK after business commit or durable handoff, never while the task is only in RAM.
- [ ] Retries have maxAttempts, maxAge/deadline, backoff, jitter, and budget.
- [ ] Honor rate limiters/Retry-After and apply circuit breakers during widespread outages.
- [ ] Never `basicNack(requeue=true)` infinitely in a hot loop for all exceptions.
- [ ] Exhausted retries transition to parking/alert/triage rather than infinite looping.
- [ ] Source queue has an appropriate DLX and DLQ has the right binding; no-binding case tested.
- [ ] Aware of default DLX at-most-once caveats and quorum at-least-once prerequisites if required.
- [ ] Spring listener has a policy for converter errors **before method invocation**.
- [ ] Spring Retry classifier excludes permanent exceptions, checking nested causes.
- [ ] Verified `defaultRequeueRejected` and the recoverer used after retry exhaustion.
- [ ] Do not confuse `RepublishMessageRecoverer` with broker dead-lettering.
- [ ] Quorum 4.3+ properly accounts for `basic.reject`/`basic.nack` and delivery-limit.
- [ ] Retry queues/parking DLQs have appropriate retention, quotas, metrics, and permissions.
- [ ] Audit records include failureClass, eventId, attempt, deadline, sourceQueue, and disposition.
- [ ] Metrics have bounded labels; logs/traces use redaction.
- [ ] Crash tested after business commit before ACK and after retry republish confirm before source ACK.
- [ ] Never purge production DLQs or delete volumes to "clear retries".
- [ ] Have a runbook for root-cause checks and replay using publisher confirms/returns + idempotency.
- [ ] Have triage SLAs and alerts when DLQ oldest age exceeds thresholds.
- [ ] Fault-injection experiments run only on dedicated lab resources.

## 21. Summary and References

**Six core takeaways:**

1. **Do not retry every exception.** Retry only recoverable errors where the action is safe and budget/deadline remain. Retrying malformed data or terminal business decisions only creates poison loops.
2. **Data errors need quarantine/source fixes; terminal business errors need a clear domain/audit outcome.** Not every business rejection needs a DLQ, but critical evidence must not be silently dropped.
3. **Timeout after a side effect is UNKNOWN_OUTCOME.** Do not blindly retry non-idempotent requests; use idempotency keys, lookup/reconciliation, and durable state.
4. **RabbitMQ only understands ACK/NACK/reject and queue policies.** Classification is the application's responsibility; `requeue=true` can hot-loop, and `requeue=false` only reaches the DLQ if DLX/routing works.
5. **Retries require end-to-end control.** Backoff+jitter, budgets, deadlines, circuit breakers, publisher confirms on republish, timely ACKs, and durable idempotency.
6. **Spring and RabbitMQ versions affect semantics.** Converters can fail before the listener; Spring retries/recoverers have specific default behaviors; quorum 4.3+ differs between `basic.reject` and `basic.nack` on requeue.

**Official references to check per version:**

1. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.reject`, `basic.nack`, requeue, publisher outcomes.
2. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers, DLX policy/routing, `x-death`, at-most-once caveat.
3. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, RabbitMQ 4.3+ `basic.reject` vs `basic.nack`, delayed retry, and at-least-once dead-lettering.
4. [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message/retry queue TTL and queue expiry.
5. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): overflow and impact on publishing/retrying.
6. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failure, at-least-once, duplicates, and recoverability.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel lifecycle, ACK thread safety, publisher confirms.
8. [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal exceptions, and pre-listener handling.
9. [Spring AMQP — Resilience and Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry interceptor, classifier, recoverers, and stateful/stateless retry.
10. [Spring AMQP — Message Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledge modes, `defaultRequeueRejected`, concurrency, and prefetch.
11. [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, returns, republish confirmations.
12. [Spring Retry — Reference](https://docs.spring.io/spring-retry/reference/): retry policies, backoff, and exception classification.

Proper error classification is the first step in designing safe retries: **TRANSIENT is retried within limits; DATA fixes the source and quarantines; BUSINESS terminal records the decision; UNKNOWN reconciles; DUPLICATE verifies and suppresses repeated effects**. Mapping these decisions onto RabbitMQ with DLX, publisher confirms, timely ACKs, and durable idempotency lets the system recover from intermittent infrastructure glitches while avoiding worsening data errors or business errors that retrying cannot fix.
