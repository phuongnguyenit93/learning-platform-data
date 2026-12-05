# Externalization failures and retries

A Spring Modulith application may record a successful payment in the database, publish a `PaymentCaptured` event, and externalize that event to Kafka for the accounting system to process. Yet what happens when Kafka is temporarily unavailable, the serializer fails to convert the payload, a connection times out, or the producer process crashes right after the broker accepts the message? Blindly retrying can cause **data loss, duplicate deliveries, or retry storms**.

**Externalization failures and retries** are a design problem covering **publication state, error classification, recovery, and safety under repeated delivery**. In Spring Modulith, the Event Publication Registry can help track incomplete publications and serve as a basis for resubmission when properly configured. However, **having a registry does not mean every error retries automatically**, and **successful sending does not mean the consumer has finished processing**.

This lesson belongs to the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module builds skills in verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event/database/integration testing, and combining CI quality gates to prevent invalid dependencies and regressions. This lesson focuses on **failure points, retry decisions, recovery conditions, and test verification**, rather than assuming messaging infrastructure is always available.

## 1. Which failure points does an event pass through?

Consider `PaymentCapturedV1` published by `orders`:

```mermaid
flowchart LR
    O["orders: transaction<br/>writes Payment CAPTURED"] --> E["publishEvent<br/>in JVM"]
    E --> R["Event Publication Registry<br/>if configured"]
    R --> X["Externalization adapter<br/>mapping/serializer"]
    X --> B["Broker<br/>Kafka/AMQP/JMS"]
    B --> C["Consumer<br/>accounting"]
    C --> D["Consumer database<br/>records result"]
```

Independent failure points:

1. **Producer transaction rollback**: business logic did not truly complete; a "payment captured" event must not be emitted.
2. **Failure to persist publication intent**: if durable publications are required yet data isn't stored, there is no reliable basis for recovery.
3. **Mapping/serialization failure**: the event is selected, yet the payload is invalid or schema-incompatible.
4. **Broker connection failure**: timeouts, refused connections, DNS, quotas, broker restarts, or permission errors.
5. **Broker received yet producer is uncertain**: ack was lost or the process crashed before recording completion.
6. **Consumer fails to process**: deserialization failure, business error, or consumer database rollback.

To handle failures properly, first pinpoint **which stage failed**. Do not use a generic "publish failed" label for every situation.

## 2. Four success milestones that must never be merged

| Milestone | What is actually known | What remains unknown |
| --- | --- | --- |
| `publishEvent(event)` completes | Spring application event was emitted under in-JVM semantics | Whether the publication was durably persisted |
| Publication recorded by registry | A send task to a target exists per registry configuration | Whether the broker received it |
| Broker acknowledgement | Transport accepted the message per adapter semantics | Whether the consumer committed side effects |
| Consumer commits business transaction | Receiving-side effects were applied | Whether the message will never be redelivered |

**Publication completion** usually reflects processing at the **publication target** per the integration adapter, **not a business acknowledgement from an out-of-JVM consumer**. A consumer may sit in a backlog even though the producer marked the publication complete.

Conversely, an incomplete publication **does not prove the broker never received it**. The broker may have received it while the producer crashed before recording completion. That is a failure window demanding special attention.

## 3. Reading publication state at the conceptual level

A publication can be modeled at the design level:

```mermaid
flowchart TD
    A["Register publication<br/>for a target"]
    B["Incomplete / awaiting dispatch"]
    C["Sending to broker"]
    D{"Clear outcome?"}
    E["Confirmed complete<br/>per adapter"]
    F["Deterministic error<br/>or uncertain outcome"]
    G["Classify / backoff / intervene"]
    H["Retry or resubmit"]
    A --> B --> C --> D
    D -->|Success| E
    D -->|No| F
    F --> G --> H --> C
```

The words **incomplete, processing, failed, completed** in the diagram are **conceptual labels**; they do not promise Spring Modulith has an enum or `status` column with those exact names in every persistence adapter. Some implementations express completion solely via a completion timestamp; how errors, target identities, and states are stored varies by version.

When building dashboards or integration tests, use the **official APIs and schemas of the Spring Modulith version and storage chosen by the project** rather than guessing table/column names and editing records manually.

## 4. Transient, configuration, and payload errors

Error classification determines **whether to retry or fix the root cause**.

| Error group | Examples | Auto-retry? | Key action |
| --- | --- | --- | --- |
| **Transient transport** | Broker restart, brief disconnect, random timeout | Usually viable | Backoff, concurrency limits, and monitoring |
| **Rate limit / throttling** | Broker quota, throttled producer | Conditional | Respect retry windows, slow down, and batch |
| **Authentication/authorization** | Bad credentials, missing topic publish permissions | Usually useless until fixed | Alert, fix credentials and ACLs |
| **Destination/topology** | Missing topic/queue/exchange, broken binding | Depends on infra | Provision properly and check routing |
| **Serialization** | Unserializable field, bad schema, invalid enum | No, when payload is unchanged | Fix mapper/schema; handle poison publication |
| **Permanent business contract** | Event no longer supported by consumers | Never retry forever | Versioning, migration, or approved handling |
| **Ambiguous outcome** | Broker received yet producer timed out before ack | Can resend, **duplicates possible** | Stable event ID and idempotent consumer |
| **Registry/persistence** | Unable to persist publication state | Depends on transaction and store | Verify consistency between business DB and registry |
| **Consumer failure** | Consumer fails after broker ack | Do not fix with arbitrary producer resubmits | Consumer retry/DLQ and idempotency |

The goal is not "retry everything just in case," but **identifying which errors can disappear upon retrying without changing data or configuration**.

## 5. Example event with stable identity

In the `orders` module, an integration event can be:

```java
// com/example/shop/orders/PaymentCapturedV1.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.payment-captured.v1")
public record PaymentCapturedV1(
        UUID eventId,
        UUID paymentId,
        UUID orderId,
        long amountMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

`@Externalized` expresses that **this event type is selected** for externalization when the right adapter and policy are configured. The route value here is the example's intended destination; how it maps to a topic, exchange, routing key, or JMS destination still depends on the transport/version.

Values critical for retries:

- `eventId`: identifies **one specific business event**; kept unchanged when resending the same event.
- `paymentId`: business identifier of the payment; one order can have multiple payments.
- `orderId`: aggregate reference; cannot substitute for `eventId` when one order has multiple events.
- `amountMinorUnits` and `currency`: keep the exact **original meaning** during replay; never recompute at current exchange rates.
- `occurredAt`: business occurrence timestamp, never overwritten with retry time.

Never construct a new `PaymentCapturedV1` with a new UUID/timestamp on every broker error. Doing so prevents downstream from recognizing deliveries belonging to the same fact.

## 6. Publishing events inside a transaction: first step toward consistency

```java
// com/example/shop/orders/internal/CapturePaymentService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.PaymentCapturedV1;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CapturePaymentService {

    private final PaymentLedger payments;
    private final ApplicationEventPublisher events;

    CapturePaymentService(
            PaymentLedger payments,
            ApplicationEventPublisher events) {
        this.payments = payments;
        this.events = events;
    }

    @Transactional
    UUID capture(UUID paymentId, UUID orderId, long amountMinorUnits) {
        // Must verify state/idempotency before transitioning to CAPTURED.
        payments.markCaptured(paymentId, amountMinorUnits);

        var event = new PaymentCapturedV1(
                UUID.randomUUID(),
                paymentId,
                orderId,
                amountMinorUnits,
                "USD",
                Instant.now());

        events.publishEvent(event);
        return event.eventId();
    }
}
```

`PaymentLedger` is an internal repository/adapter abstraction not implemented in this snippet; a real implementation and transaction manager are needed to run. This snippet illustrates **persisting then publishing a Spring event**, not a complete production payment flow.

**Important:** `@Transactional` neither automatically proves the event only reaches the broker after commit nor creates a persistent Event Publication Registry. Verify the integration adapter, transaction-aware publication, and real storage/recovery.

### Command retries differ from publication retries

If the HTTP request to `capture(...)` is retried, the example code generates a new `UUID.randomUUID()`. Production business logic needs **command idempotency and durably persisted event identity** so it does not mint two business events for the same capture.

A **publication retry** of an already-recorded event must **reuse the original payload/`eventId`**, rather than calling `capture(...)` again to generate a new event. That is a mandatory boundary between business retries and transport retries.

## 7. Failure path A: producer transaction rolls back

Suppose the payment transaction updates the database, publishes `PaymentCapturedV1`, and then throws an exception causing a rollback.

```text
BEGIN TRANSACTION
  UPDATE payment SET status = CAPTURED
  publishEvent(PaymentCapturedV1(eventId=E))
  throw RuntimeException
ROLLBACK
```

Under a "payment captured" contract, **no external success event may reflect uncommitted state**. A plain listener or direct producer call before commit can violate this.

Verification requires:

1. The transaction truly rolls back in the database.
2. The externalization adapter does not emit an uncommitted business fact under the configured mechanism.
3. Publication intent (if stored in the same transaction) does not remain in a state eligible for erroneous resubmission.
4. No parallel sending path bypasses the transaction boundary.

**Never treat `entityManager.flush()` as proof of commit**; flushing SQL does not terminate a transaction. Commit/rollback tests need real transaction boundaries.

## 8. Failure path B: DB commits then broker is unavailable

A realistic timeline:

```text
T0  Payment status = CAPTURED commits
T1  Event externalization is triggered
T2  Kafka unavailable
T3  Adapter send fails
T4  No message acknowledged
```

If the business requirement is **not losing payment information**, the system needs a durable publication/intent record to retry after T3. Spring Modulith's Event Publication Registry can support this when persistence, listener integration, and recovery are properly configured.

However:

- Successful DB payment commit **does not mean the broker received it**.
- Broker failure after commit **cannot automatically roll back** the already-completed payment transaction.
- Having incomplete publications **does not mean a worker automatically resubmits them**.
- With in-memory-only persistence, restarts can lose unsent publication info.

Tests must distinguish "broker down, pending publication will recover" from "broker down, event actually lost."

## 9. Failure path C: broker send outcome is uncertain

This is a frequent cause of duplicates:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    participant R as Publication registry
    P->>B: Send event E
    B->>B: Persist event E
    B--xP: Ack lost / timeout
    P->>R: Publication E not confirmed complete
    Note over P,R: Retry will resend E
    P->>B: Resubmit event E
    B-->>P: Ack success
```

**A timeout does not prove the broker never received the message.** It may only prove the producer is uncertain of the outcome. When retrying to guarantee eventual broker delivery, you must **accept the possibility of duplicates** and design consumers to tolerate them.

Difference between two strategies:

- **At-most-once-oriented:** do not resend on ambiguous outcomes to avoid duplicates, risking **lost events**.
- **At-least-once-oriented:** resend incomplete publications, risking **duplicate delivery**.

You cannot achieve end-to-end exactly-once simply by having an `eventId` field, a Kafka producer, or a registry. Consider the entire chain: producer transaction, broker semantics, and consumer business transaction.

## 10. Failure path D: broker acks yet publisher crashes before completion

```text
1. Registry has incomplete publication E.
2. Adapter sends E to broker.
3. Broker confirms E was accepted.
4. Process dies before registry records complete.
5. After restart, E still appears to need sending.
6. Recovery sends E once more.
```

That is why **incomplete state does not mean "never sent."** When resubmitting, reuse the corresponding event identifier and payload instead of inventing a "new payment" event.

With multiple targets, completion must be interpreted **per publication/target**. Kafka succeeding does not prove RabbitMQ succeeded, and vice versa.

## 11. Failure path E: serialization fails

For example, the event contains a JPA proxy, an unsupported type for the serializer, or schema-invalid data:

```text
PaymentCaptured event
  -> mapping fails
  -> serializer throws
  -> no valid broker payload
  -> retrying same data fails again
```

This is typically a **deterministic error**, not cured by tight retry loops. Sensible steps:

1. Capture the error cleanly without logging payloads holding sensitive data.
2. Classify as **schema/serialization** rather than network.
3. Fix the contract/mapper/serializer through versioning workflows.
4. Ensure necessary publications remain identifiable if durability supports it.
5. Resubmit in a controlled manner after fixing, verifying real wire payloads on the broker.

If mapping runs **after commit** and consistently throws, check whether the registry stores the **source event** or **mapped payload** per adapter/version. Modifying the mapper later can cause a replay to produce a different representation than originally intended; that must fall under contract policy, never assumed safe.

## 12. Failure path F: broker receives, consumer fails

Suppose Kafka holds a valid message while the accounting consumer fails to write its transaction:

```text
Publisher: publication complete
Kafka:     event persisted
Consumer:  database unavailable -> processing failed
```

**Never resubmit from the producer merely because the consumer hasn't processed yet.** That is a consumer offset/ack, retry, DLQ, schema, or database issue. Unconditional producer resends flood downstream with needless duplicates.

To know whether the consumer **truly processed**, observe consumer side effects or a specifically designed **business acknowledgement**. Producer-side Event Publication Registry completion is not that acknowledgement.

## 13. Where does the Event Publication Registry help with retries?

The registry tracks **event publications to targets**. In externalization, when configured with a suitable persistence adapter, it can retain incomplete publications for recovery/resubmission mechanisms to process.

```mermaid
flowchart LR
    E["PaymentCapturedV1"] --> P["Publication record<br/>target Kafka"]
    P --> X["Adapter send"]
    X --> B["Broker"]
    X -.->|"success per adapter semantics"| C["Mark publication complete"]
    X -.->|"failure/uncertain"| I["Remains incomplete"]
    I --> R["Recovery/resubmit"]
    R --> X
```

### Things to verify against your actual version

- Which listener/adapter types does the registry track?
- Has a persistence module been added and configured?
- Does the publication record share the **same transaction** that writes business data?
- Under **what condition** does the adapter mark completion?
- Does resubmission trigger automatically or require a job/operator?
- Are limits/batching/concurrency configured for recovery?
- Do publication storage schemas and event serialization satisfy versioning/replay?

Do not assume simply adding `@Externalized` creates a persistent outbox or an infinite retry job. APIs and config properties vary across Spring Modulith versions; check docs for your exact version before copying configs.

## 14. Do not confuse the registry with Kafka client retries

At least two layers may retry:

1. **Transport producer retries**: the Kafka client/AMQP adapter retries an operation under library semantics.
2. **Application publication resubmission**: when a publication stays incomplete in the store, the application re-dispatches it after outages or restarts.

```text
Application event E
  -> Registry publication P
      -> Adapter send attempt A
          -> Client retry A.1
          -> Client retry A.2
      -> P incomplete
  -> Registry resubmit P
      -> Adapter send attempt B
```

Both layers can coexist. Configuring both to retry aggressively can multiply total attempts and broker load far beyond expectations.

**Design action:** document **who owns retries**, stop conditions, attempt counts, backoff, and metrics at each layer. Never use a single generic `retryCount` variable and assume it represents the whole system.

## 15. Immediate retries, backoff, and jitter

A transient connection error should normally be retried at increasing intervals rather than a tight loop.

Conceptual policy example:

```text
Attempt 1: immediately after error
Attempt 2: ~2 seconds
Attempt 3: ~4 seconds
Attempt 4: ~8 seconds
Attempt 5: ~16 seconds
Beyond threshold: flag for operator intervention or wait for another recovery schedule
```

These intervals are **examples only**, not Spring Modulith defaults. With broker quotas, long timeouts, or many instances, real intervals must reflect SLOs and infrastructure capacity.

### Why jitter matters

If thousands of instances all retry at exact 2, 4, 8 second marks, they can wake simultaneously in a **thundering herd**, overloading a recovering broker.

An illustrative formula:

```text
baseDelay = 2 seconds
maxDelay  = 60 seconds

exponentialDelay(attempt) =
    min(maxDelay, baseDelay * 2^(attempt-1))

jitterDelay =
    random between 0 and exponentialDelay(attempt)
```

**Full jitter** is one option. Equal/decorrelated jitter strategies also exist; the point is spreading retries to smooth load spikes. When protecting a broker, combine **rate limiting and concurrency control**, not solely per-request backoff.

## 16. Java example computing delay — not an auto-retry worker

```java
package com.example.shop.integration;

import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

final class BackoffPolicy {

    private static final long BASE_MILLIS = 2_000L;
    private static final long MAX_MILLIS = 60_000L;

    Duration delayForAttempt(int attempt) {
        if (attempt < 1) {
            throw new IllegalArgumentException(
                    "attempt must be >= 1");
        }

        long cap = BASE_MILLIS;
        for (int i = 1; i < attempt && cap < MAX_MILLIS; i++) {
            cap = Math.min(MAX_MILLIS, cap * 2);
        }

        long millis = ThreadLocalRandom.current()
                .nextLong(cap + 1);
        return Duration.ofMillis(millis);
    }
}
```

This class only illustrates a **delay computation policy**; it does not call Spring Modulith's registry or start a worker. In real implementations, connect the policy to the retry/resubmission mechanism supported by the adapter/version and handle shutdown/cancellation cleanly.

Never write a `while(true)` loop inside the business transaction waiting for the broker to recover. That holds connections/locks open, spikes latency, and risks transaction timeouts. Long-running retry work must be managed **outside the original transaction** via a suitable recovery mechanism.

## 17. Bounded retries vs. infinite retries?

No single attempt count fits every event. Separate two questions:

1. **How many automatic attempts before alerting/intervention?**
2. **Is permanently dropping an incomplete publication permitted?**

For non-critical reporting events, a policy may cap retries and reconcile periodically. For accounting or payment reconciliation events, "drop message after 5 attempts" may be unacceptable if contracts prohibit data loss.

A solid design can:

- Cap **consecutive** attempts within a window.
- After the threshold, keep the publication **incomplete**, route to an intervention queue or matching operational state.
- Alert the integration owner.
- Allow **audited manual resubmission** after fixing configuration/schemas.
- Run reconciliation in case events reached the broker with uncertain outcomes.

**Bounding retries does not mean deleting business intent.** Drop/state-transition rules must be decided based on SLOs and data governance policies.

## 18. Retries and circuit breakers are not the same

Retries handle **a single failed send** by trying again. A circuit breaker can **temporarily halt new calls** when a target fails continuously to shed load and let the system recover.

```text
Broker healthy:
  circuit closed -> allows sends

Broker failing continuously:
  circuit opens -> rejects/throttles new sends

After wait period:
  half-open -> tests a few probe requests
```

With a durable publication store, opening the circuit allows holding publishing tasks for later processing per policy. However, **a circuit breaker does not persist events by itself** and does not turn a skipped send call into a durable publication.

Combining retries, breakers, rate limits, timeouts, and backpressure must avoid **every layer retrying at once**. Especially with multiple replicas, keep send rates within broker quotas.

## 19. Poison publications: when retrying cannot fix the error

A **poison publication** is a send task that repeatedly fails because payload, schema, or conditions do not change across attempts.

Example:

```text
eventType = orders.payment-captured.v1
currency  = null
serializer requires valid currency
retry 1 -> error
retry 2 -> error
retry 3 -> error
...
```

Such errors should be **classified and halted quickly** instead of exhausting worker resources.

A handling process:

1. Record publication ID, event type, target, and error category (never log secrets).
2. Determine whether the fix requires updating **mapper/schema** or **source data**.
3. Check the contract: is emitting a **new correction/version event** allowed instead of mutating a historical event?
4. Fix the root cause through normal review and testing workflows.
5. Resubmit under control after confirming the representation still reflects the true business fact.
6. Reconcile downstream in case partial data arrived through another path.

Never edit raw bytes of persisted publication records without understanding contracts and serialization/replay mechanics; doing so can break audit trails or turn a historical event into a fabricated fact.

## 20. Dead-letter queues and the publication registry solve different stages

A **dead-letter queue (DLQ)** is normally where messages **not successfully processed in a transport/consumer pipeline** go per policy; exact definitions depend on Kafka/RabbitMQ/JMS and libraries.

The **Event Publication Registry** on the producer side tracks **publishing work** to targets. The two mechanisms are not identical:

| Item | Publication registry | Consumer-side DLQ |
| --- | --- | --- |
| Location | Publisher / externalization target side | Usually receiver or broker routing side |
| Question | Was sending to target successful? | Could the consumer process the received message? |
| Typical errors | Broker outage, adapter send failure | Deserialization, domain validation, consumer DB failure |
| Recovery | Resubmit incomplete publications | Controlled DLQ reprocessing/re-drive |
| Duplicate risk | Resending on ambiguous outcomes | Re-driving after partial side effects ran |

**Do not push every producer error into a consumer DLQ** just because the word "message" appears. If the broker never received the message, a consumer-side DLQ cannot see it at all.

In RabbitMQ, dead-letter exchanges and queues have different broker semantics from Kafka retry topics/DLTs. Configure and test for the real transport rather than merging two systems into an imaginary shared property.

## 21. Error channels, async sends, and completion recording

When using Spring Messaging/Spring Integration, a handler can send messages asynchronously to a broker:

```text
MessageChannel.send(message) -> accepted
  |
  v
Outbound handler calls Kafka producer
  |
  v
Producer future completes later
  |-- success
  '-- exception
```

`MessageChannel.send(...)` returning `true` may reflect only successful channel **handoff**. It does not automatically prove the broker acknowledged.

If an externalization adapter or custom bridge marks a publication complete **right when the channel accepts**, yet the broker future fails later, you can lose the chance to retry because the registry thinks the job is done.

Therefore verify:

- Which **point counts as success** for the adapter: handoff, callback, future completion, or publisher confirm?
- Are async failures fed back into the publication lifecycle or telemetry?
- For error channels, are there consumers/error handlers and durable persistence where needed?
- Is completion recorded **after the contract-required confirmation condition**?

**An in-memory error channel does not automatically become a durable outbox.** Error handling and recovery layers must be integrated cleanly for your stack.

## 22. One event, multiple targets: retry per publication

Suppose `PaymentCapturedV1` must go to Kafka and an integration webhook:

```mermaid
flowchart TD
    E["PaymentCapturedV1<br/>eventId=E"]
    E --> K["Publication target: Kafka"]
    E --> H["Publication target: Webhook"]
    K --> KS["Completed"]
    H --> HF["Incomplete / retry"]
```

If Kafka succeeds while the webhook fails, **do not unconditionally resubmit to Kafka** simply because "event E isn't completely done." Publication granularity must be **per target**, as supported by configured framework/adapters.

In a custom gateway/router, developers must persist per-target state if independent recovery is required. Spring Modulith's registry does not automatically manage arbitrary custom targets built outside the listeners/targets it recognizes.

When events are sent in multiple contract versions (v1/v2), avoid letting consumers subscribe to both and double-count the same business fact. Versioning and idempotency must not be forgotten during retries.

## 23. Retrying in multi-instance systems

A modular monolith may run across **multiple replicas**. When the broker recovers, if every replica scans the same incomplete publications without coordination:

```text
Replica A: claim publication E -> send E
Replica B: claim publication E -> send E
Replica C: claim publication E -> send E
```

This can trigger duplicates and retry storms. Check the **claim/lock/lease/concurrency** support provided by your Spring Modulith/persistence version's resubmission mechanism. If building custom workers, handle contention safely using database/store primitives.

Even with locks, duplicates can still occur when acks are lost. **Concurrency control reduces needless duplicates**, yet does not replace consumer idempotency.

Do not assume a `@Scheduled` job on every replica is safe simply because publication rows use primary keys.

## 24. Message ordering and delayed retries

Suppose the same order has two business events:

```text
E1: PaymentCaptured(orderId=O, sequence=10)
E2: PaymentRefunded(orderId=O, sequence=11)
```

If E1 stalls, E2 sends successfully, and then E1 retries, the consumer may receive **refund before capture**.

To control this:

1. Distinguish **business commit order** from **dispatch/recovery order**.
2. If per-aggregate ordering is needed in Kafka, choose matching keys/partitioning **and verify the adapter sends the key**.
3. Include `aggregateVersion` or sequence when consumers must detect stale events.
4. Use consumer state machines/reconciliation for out-of-order events.
5. Do not assume Kafka partition ordering solves **late retried events** or ordering across **two topics**.

A reliability-valid retry policy can still alter the arrival order seen by consumers. Test this scenario if downstream state depends on sequence.

## 25. Consumer idempotency: preventing double accounting

A consumer receiving `PaymentCapturedV1` may record revenue in a database. Reprocessing the same event must not double-count data.

Illustrative **consumer** schema, not Spring Modulith's Event Publication Registry:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);

CREATE TABLE payment_projection (
    payment_id VARCHAR(36) PRIMARY KEY,
    amount_minor_units BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL
);
```

Processing logic requires atomicity:

```text
BEGIN CONSUMER TRANSACTION
  INSERT processed_events(eventId)
  IF unique conflict:
      skip already-applied side effect for eventId
  ELSE:
      INSERT/UPDATE payment_projection per business semantics
COMMIT
ACK MESSAGE
```

**The processed record and side effect must share the same transaction**, or use an equivalent idempotency mechanism. Recording the marker first while the projection update fails causes retries to wrongly skip. Updating the projection first without committing the marker causes retries to double-record.

With concurrent consumers, use a **unique constraint** or matching atomic DB operation—never just `if (!exists(eventId))` followed by a separate insert without race protection.

## 26. Defining retry budgets by SLA/SLO

The system must clarify: how long may an event be delayed? Must every publication eventually reach consumers? These choices shape policy:

| Event | Illustrative requirement | Policy to consider |
| --- | --- | --- |
| Analytics clickstream | Partial loss acceptable per agreement | Bounded retries, sampling, loss metrics |
| Order confirmation for fulfillment | Late arrival tolerable, loss unacceptable | Durable publications, recovery, and reconciliation |
| Payment captured for accounting | Needs audit and reconciliation | Durable publications, idempotency, tight monitoring |
| Cache invalidation | Cache can be rebuilt | TTL/rebuild, infinite retries unnecessary |

Thresholds like "retry 5 times" or "alert after 10 minutes" are **not universal Spring Modulith defaults**. They must be approved based on risk assessment, integration SLAs, and operational recovery capacity.

Especially, **exceeding a retry budget** does not automatically mean deleting incomplete publications. For audited flows, retain state for supervised operational handling.

## 27. Which metrics reveal dangerous retries?

Monitor at minimum:

| Metric | Meaning | Typical alert |
| --- | --- | --- |
| `incomplete_publications` | Incomplete publications in store | Continuously growing backlog |
| `oldest_incomplete_age` | Age of oldest incomplete publication | Single event stuck long even if total count is low |
| `externalization_attempts` | Dispatch attempts by target/event type | Retry storm, abnormal load spike |
| `externalization_failures` | Adapter failure rate by cause | Kafka outage, ACL, schema |
| `serialization_errors` | Deterministic errors in mapper/serializer | Poison event / contract regression |
| `broker_ack_latency` | Broker acknowledgement latency | Overloaded transport |
| `consumer_lag` | Consumer processing delay | Broker received, downstream still lagging |
| `deduplicated_messages` | Duplicate messages ignored by consumer | Increasing recovery/network ambiguity |

These names are **suggested metric names**, not names Spring Modulith is guaranteed to emit. Configure instrumentation for your adapter/framework.

**Distinguish publish latency from end-to-end processing latency.** The broker may ack fast while consumer lag spans hours. Producer-side registry completion does not answer whether accounting updated its ledger.

## 28. Structured logs, correlation, and security

A helpful log entry during retry:

```text
eventType=orders.payment-captured.v1
eventId=E-123
publicationTarget=kafka.orders.payment-captured.v1
attempt=3
outcome=timeout
nextAction=resubmit-after-backoff
correlationId=ORDER-456
```

This is an **illustrative log structure**, not a default library format.

Never dump raw payloads containing emails, card numbers, tokens, or sensitive personal data just for debugging convenience. Instead, log IDs and **classified error categories**. If persistent registry storage keeps source events containing PII, restrict read permissions and retention, and encrypt where data policy requires.

When tracing multiple retries, use the same `eventId` and a **publication identifier/target identifier** to distinguish:

- Resending the same event to the same target.
- Sending the same event to a different target.
- A brand-new business event for the same payment/order.

## 29. Runbook: broker stops, then comes back up

A concrete operational procedure:

1. **Confirm transport incident:** producer errors, broker health, ACL/quota/destination.
2. **Check business DB:** which payments/orders committed and which events were emitted.
3. **Check publication store:** incomplete count and oldest age if persistent registry is used.
4. **Classify error:** transient or deterministic? Broker outage differs from schema mismatch.
5. **Prevent retry storms:** throttle concurrency, apply backoff/jitter, or trip circuits if needed.
6. **Resolve root cause:** restore broker, fix credentials/routes, or fix schemas.
7. **Controlled resubmission** per Spring Modulith/adapter mechanism, with audit logs.
8. **Verify event identity:** same event keeps original ID/contract payload.
9. **Check downstream:** consumer lag, DLQ, idempotency, accounting transaction counts.
10. **Reconcile:** publication completion does not replace business-state reconciliation.

Never manually mark incomplete publications as `completed` in the database just to turn a dashboard green. Doing so can permanently abandon unfinished deliveries.

## 30. Runbook: one publication keeps failing retries

When only a single event is stuck while the broker is healthy:

```mermaid
flowchart TD
    A["Incomplete publication<br/>age increasing"] --> B{"Broker/ACL working?"}
    B -->|No| C["Fix transport/config<br/>then resubmit"]
    B -->|Yes| D{"Mapper/schema valid?"}
    D -->|No| E["Handle poison publication<br/>fix contract/mapping"]
    D -->|Yes| F{"Outcome clear?"}
    F -->|Uncertain| G["Check broker + consumer<br/>prepare idempotent retry"]
    F -->|Other error| H["Investigate registry/adapter<br/>and transaction"]
```

Do not simply spin up more workers whenever incomplete publications appear. If the adapter hasn't registered the target, the selector skips the event, or the route is wrong, more retries only repeat failures. Find the **configuration root cause** first.

## 31. Where should retry logic live to preserve module boundaries?

The `orders` module must not import `KafkaTemplate`, `RabbitTemplate`, or `integration.internal.RetryScheduler` just to handle broker failures itself.

Desired model:

```mermaid
flowchart LR
    O["orders<br/>publishes PaymentCapturedV1"] --> E["Spring event infrastructure"]
    E --> X["Externalization integration<br/>adapter + registry"]
    X --> B["Broker"]
    X -.-> R["Recovery policy<br/>owned by integration/operations"]
```

**Business modules own events**, the externalization layer owns adapters/routing/retry policies, and consumers own side effects/idempotency. If using custom gateways/channels, place ports/adapters along the right dependency direction without making business modules depend on internal integration implementations.

An event listener in `integration` accepting `orders.PaymentCapturedV1` creates an **`integration → orders`** edge. This relationship can be verified with `ApplicationModules.verify()`. Retry logic must never sneak in a reverse `orders → integration` edge.

## 32. Verifying architecture: `ApplicationModules.verify()`

JUnit test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks applicable Spring Modulith structural rules: no dependency cycles, no illegal API/internal access, and compliance with `allowedDependencies` when declared.

**What `verify()` does NOT prove:** whether the broker received events, which ack condition the adapter uses, whether the registry has persistence, whether retries run on restart, or whether consumers deduplicate safely. Those are responsibilities of integration tests.

If someone adds a `RetrySupport` class inside `orders` directly calling `integration`'s implementation while `integration` imports `orders`'s events, a cycle can form. Do not "fix the test" by blindly opening allowlists; revisit ownership and dependency direction.

## 33. Test layer one: was the business event published?

Spring Modulith Test offers `@ApplicationModuleTest` and `PublishedEvents`:

```java
// src/test/java/com/example/shop/orders/internal/CapturePaymentTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.PaymentCapturedV1;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class CapturePaymentTests {

    @Autowired CapturePaymentService service;

    @Test
    void publishesCapturedEvent(PublishedEvents events) {
        service.capture(
                UUID.randomUUID(),
                UUID.randomUUID(),
                1234L);

        assertThat(events.ofType(PaymentCapturedV1.class))
                .hasSize(1);
    }
}
```

This test needs a `PaymentLedger` implementation, fixture data, and an appropriate transaction manager. It is a structural example of an **internal module test**, not a runnable standalone project without a real repository.

**Valid conclusion:** the application published a Spring event of the right type within test scope.

**Invalid conclusion:** the publication was saved to a persistent registry, Kafka received the message, or recovery will run after a crash. Subsequent test layers are required.

## 34. Test layer two: broker outages and incomplete state

With integration tests using a real database/broker or Testcontainers:

```text
Given:
  Spring Modulith externalization adapter of the right version is running
  persistent publication repository and valid transaction manager
  Kafka/RabbitMQ test broker, destination provisioned

When:
  1. Temporarily stop the broker or block transport in a controlled way.
  2. Capture payment and COMMIT business transaction.

Then:
  3. Payment state is committed in the database.
  4. Publication to externalization target is not yet complete,
     still observable via version-appropriate API/store.
  5. Send error is recorded in telemetry.

When:
  6. Restore the broker.
  7. Trigger recovery/resubmit per configuration.

Then:
  8. Broker receives PaymentCapturedV1 with original eventId.
  9. Publication is marked complete per adapter.
```

**Never assume step 7 runs automatically when the broker comes back.** Depending on Spring Modulith version and recovery settings, a startup hook, scheduled resubmission, or operator action may be needed. Tests must **actually trigger** the deployed mechanism.

When a broker/producer returns an uncertain outcome, also inspect data on the broker; relying solely on "test consumer has not polled anything yet" is insufficient to conclude nothing was sent.

## 35. Test layer three: retries do not create new business events

An important test case is **identity preservation**:

```text
Given:
  PaymentCapturedV1(eventId=E, paymentId=P, amount=1234)
  publication E fails transport after DB commit

When:
  retry/resubmit publication E

Then:
  broker receives payload for eventId=E
  CapturePaymentService.capture(...) is NOT called again
  no new eventId=E2 is generated for the same publication
  PaymentLedger does NOT record a second capture
```

Retrying a persisted publication must be tested along the **recovery path**, not by re-invoking the business API and comparing event names. Whether the business API is idempotent is a separate command-handling test.

## 36. Test layer four: consumer duplicate handling

In consumer integration tests, intentionally deliver **two messages with the same `eventId`** to the consumer:

```text
Send event E -> consumer processes, COMMITs.
Send event E a second time -> consumer receives.

Assert:
  processed_events contains exactly one marker for E
  payment_projection records exactly one payment
  total revenue is not doubled
  consumer ack/offset handled per transport policy
```

Tests need a real database transaction/unique constraint, and should include a **failure between writing the marker and writing the side effect** to confirm both commit or roll back together. Asserting merely that an in-memory listener ran once does not prove idempotency.

## 37. Test layer five: serializer, permission, and route failures

A negative test matrix should cover:

| Scenario | What to observe |
| --- | --- |
| Payload fails serialization | Adapter reports error, publication never silently completes |
| Schema registry rejects schema | Contract error clearly classified; no tight infinite retries |
| Broker lacks publish permission | ACL/auth error detected; alert/intervention triggered |
| Topic/queue does not exist | No silent success; check provisioning/routing |
| Producer times out when broker may have received | Recovery safe against duplicates |
| Registry DB unavailable | Transaction/intent policy enforced properly |
| Resubmission after restart | Publication persists when using durable storage |
| Multiple replicas running recovery simultaneously | Concurrency/duplicates governed per configured mechanism |
| Consumer consistently throws exceptions | Consumer retry/DLQ handles separately; publisher does not spam arbitrary resubmits |

These failure cases sit at different test levels. Do not cram all of them into one slow test; split into **unit/policy**, **registry persistence**, **broker integration**, and **consumer** suites to prevent flakiness and ease diagnosis.

## 38. Rollback test: never retry an uncommitted fact

A severe failure is externalizing a "payment captured" event when the producer transaction rolls back.

```text
Begin transaction
  update Payment -> CAPTURED
  publish PaymentCapturedV1(E)
  throw RuntimeException
Rollback

Expect:
  Payment is not in committed CAPTURED state
  broker has no successful publication for E
  registry holds no valid intent to resubmit E as a captured fact
```

When writing tests:

- If the test class has `@Transactional`, Spring Test rolls back by default. `PublishedEvents` tests can pass even without a commit.
- Use `TestTransaction.flagForCommit()/end()` when observing a real commit of a test-managed transaction.
- Use `TestTransaction.flagForRollback()/end()` or exception/rollback-only tests to verify the failure branch.
- Read DB state via a fresh transaction/connection after completion, not just the open JPA persistence context.
- Use an isolated test broker and bounded observation; never treat a single 1 ms poll as total proof of message absence.

**After-commit and durable retries solve two different problems**: after-commit protects the truth of business facts, while registry/outbox + recovery protect delivery across transport failures. Both must be tested if the integration contract requires them.

## 39. Negative tests: "no message" is prone to flakiness

A weak test:

```java
// Anti-example of an insufficiently strong assertion:
assertThat(consumer.poll(Duration.ofMillis(1)).isEmpty()).isTrue();
```

Reading no message after 1 ms **does not prove** one will not appear shortly afterward. The test might be on the wrong offset, the consumer group might not have subscribed yet, or the adapter hasn't dispatched yet.

Better design:

1. Isolated broker/container and consumer group/queue per test whenever possible.
2. Test-specific event IDs rather than inferring from an empty shared topic.
3. Separate **selection/transaction phase** tests to verify root causes.
4. Reasonable bounded waits and explicit observation conditions.
5. Observe the publication store under exact semantics where applicable.
6. Never share uncontrolled messages/offsets across tests running in parallel.

No finite-timeout negative integration test proves "an event will never appear under any future circumstance"; combine **configuration evidence and layered tests** for appropriate confidence.

## 40. Verifying allowed dependencies when adding retry mechanisms

Suppose `integration` has a listener accepting `orders.PaymentCapturedV1`. That creates an **`integration → orders`** edge because Java code imports an event type owned by `orders`.

If `orders` simultaneously imports `integration.internal.KafkaRetryScheduler`, the following can arise:

```mermaid
flowchart LR
    O["orders"] -->|"retry scheduler"| I["integration"]
    I -->|"PaymentCapturedV1"| O
```

This is a **dependency cycle** that can violate Spring Modulith, not to mention `integration.internal` is internal implementation that must not be imported by another module.

Cleaner design: `orders` publishes only its business events/APIs, while `integration` and externalization infrastructure handle retries/recovery.

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {
    @Test
    void moduleBoundariesHold() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks for cycles, illegal internal API access, and compliance with `allowedDependencies` if declared. It **does not verify backoff timing, Kafka retries, or consumer idempotency**; dedicated integration tests are required.

## 41. CI quality gate for externalization failures

```text
Pull request
    |
    v
Compile + unit tests
    |-- Event identity and mapper accurate?
    '-- Retry classifier/backoff policy right?
    |
    v
ApplicationModules.verify()
    |-- No cycles or illegal internal API access?
    '-- Valid allowedDependencies?
    |
    v
@ApplicationModuleTest + PublishedEvents
    '-- Domain service emits right events?
    |
    v
Schema/serialization contract tests
    '-- Payload/version valid, no data leaks?
    |
    v
Persistence/transaction integration tests
    |-- Commit/rollback accurate?
    '-- Incomplete publications durable during broker failures?
    |
    v
Broker outage/recovery tests
    |-- Resubmission after broker restart?
    '-- Preserves eventId, no lost or false facts?
    |
    v
Consumer integration tests
    |-- Duplicate deliveries don't duplicate side effects?
    '-- Out-of-order/DLQ handled per policy?
    |
    v
Merge when required gates PASS
```

Integration tests with real brokers/databases are heavier than unit tests. They can run in separate jobs, yet if they guard critical commitments, they must execute at **mandatory pre-merge/pre-release gates** and block progression on failure.

Do not claim a retry quality gate exists when tests only mock `KafkaTemplate` and assert `send` was called once. Behavior after timeouts, restarts, and duplicates needs a real environment to test.

## 42. Checklist before taking retries to production

| Item | Question to confirm |
| --- | --- |
| **Business fact** | Does the event represent truly committed state? |
| **Event identity** | Does the same publication keep its `eventId` across retries/replays? |
| **Error classification** | Are transient/config/schema/ambiguous outcomes distinguished? |
| **Transport semantics** | When does the adapter consider broker ack successful? |
| **Persistent registry** | Does storage survive restarts in the right transaction? |
| **Recovery trigger** | Who resubmits? Scheduled, startup, or operator? |
| **Backoff/jitter** | Are retry storms, quotas, and thundering herds mitigated? |
| **Retry budget** | Are alert thresholds and stuck-publication handling defined? |
| **Multi-replica** | Does recovery use claiming/locking or concurrency controls? |
| **Poison event** | Is there a path for deterministic errors and auditing? |
| **Target tracking** | Does each destination track its own publication state? |
| **Ordering** | Can late retries invert downstream state? |
| **Consumer idempotency** | Are side effects and processed markers atomic? |
| **Monitoring** | Incomplete age, failures, broker acks, consumer lag? |
| **Privacy** | Could registry/logs/DLQ expose sensitive data? |
| **Tests** | Are rollback, outage, restart, duplicate, serializer, and schema tests present? |
| **CI** | Are required checks actually executed, not skipped? |

Do not use this checklist to guess framework APIs, properties, or database table names. Cross-check your actual Spring Modulith version, storage adapter, and broker adapter.

## 43. Exercises and answers

### Exercise 1 — Is a timeout a guaranteed failure?

Producer sends event E to Kafka, yet the request times out before receiving an acknowledgement.

**Question:** Can we assert the broker never received E?

**Answer:** **No.** The broker may have received it while the ack was lost. Retrying E risks duplicates; stable identity and an idempotent consumer are needed.

### Exercise 2 — Schema errors and network errors

One event consistently fails serialization; another fails due to a 30-second broker restart.

**Question:** Should both retry at the same cadence?

**Answer:** **No.** Broker outages are transient and suitable for backoff/jitter retries. Deterministic serialization errors are usually poison events requiring mapper/schema fixes and controlled resubmission.

### Exercise 3 — Does having a registry mean automatic retries?

The database holds incomplete publications, yet no resubmission job or trigger is enabled.

**Question:** Can we conclude messages will be resent automatically?

**Answer:** **No.** Persistence holds unfinished tasks; an actually running recovery/resubmission mechanism per version/configuration is required.

### Exercise 4 — Retrying by re-calling the business service

Kafka fails, so an operator re-invokes `CapturePaymentService.capture(...)`, creating a different `eventId`.

**Question:** What is the risk?

**Answer:** Business capture/recording may run twice and emit a brand-new event instead of resending the old publication. Transport retries must reuse the recorded event; business commands need separate idempotency.

### Exercise 5 — Broker ack, registry incomplete

Kafka acked E, yet the app crashed before recording completion, and recovery resends E.

**Question:** Does this prove the system is exactly-once?

**Answer:** **No.** Duplicate delivery is a real possibility. Registry and retries aid recovery, while consumers must prevent duplicate side effects.

### Exercise 6 — Registry completed, consumer failed

The producer registry marks complete, yet analytics fails to write to its DB.

**Question:** Should the producer immediately resubmit all completed publications?

**Answer:** **Not automatically.** Check consumer offsets, retry/DLQ, and the consumer DB. Publication completion is not a business ack. Unconditional producer resubmits can increase duplicates.

### Exercise 7 — What is jitter for?

100 instances use identical exponential backoff, all retrying at 2, 4, and 8 seconds.

**Question:** What can happen?

**Answer:** Instances hammer the broker simultaneously, creating a thundering herd. Jitter spreads retries out and, combined with concurrency/rate limiting, helps the broker recover smoothly.

### Exercise 8 — Poison publication

`PaymentCapturedV1.currency` is `null`; serializer/schema validation always fails.

**Question:** Will raising retry counts solve it?

**Answer:** Usually **no**. Classify deterministic errors, fix data or contracts per process, and resubmit the proper event if valid—never tight-retry infinitely.

### Exercise 9 — Retries and ordering

`PaymentRefunded(sequence=11)` arrives before `PaymentCaptured(sequence=10)` because capture was retried late.

**Question:** What must the consumer consider?

**Answer:** Do not rely solely on arrival order. Aggregate sequences/versions, state machines, and reconciliation are needed when events arrive out of order.

### Exercise 10 — Multi-replica resubmission

Two replicas concurrently scan and send publication E without a claiming mechanism.

**Question:** Is only one message guaranteed?

**Answer:** **No.** Duplicates may be sent. Coordinate appropriately for the storage/adapter, while still maintaining consumer idempotency because duplicates also occur from ack ambiguity.

### Exercise 11 — `MessageChannel.send` returns true

A gateway calls `MessageChannel.send(...)` and gets `true`; the Kafka producer future later fails.

**Question:** Should publication be marked complete right when the channel accepts?

**Answer:** **No**, if the contract requires broker acknowledgement. Channel handoff and broker ack are two distinct milestones; verify the adapter's completion semantics.

### Exercise 12 — Testing `PublishedEvents`

`@ApplicationModuleTest` confirms `PublishedEvents` contains `PaymentCapturedV1`. There are no broker integration tests.

**Question:** Have retries and recovery been proven to work?

**Answer:** **Not yet.** The test proves only that a Spring event was published. Persistence, broker outage, resubmission/restart, and consumer idempotency tests are needed.

### Exercise 13 — One target succeeds

Event E is sent to Kafka and AMQP. Kafka succeeds; AMQP remains incomplete.

**Question:** Should both targets be resent?

**Answer:** Not **by default**. Track publications per target; resubmit only the incomplete target per the chosen framework/architecture to avoid duplicating the already-completed target.

### Exercise 14 — After commit yet lost event

The app emits events via a hand-written `AFTER_COMMIT` listener without persistent publications. The app crashes right after commit before the listener runs.

**Question:** Is there a risk of losing the event?

**Answer:** **Yes.** `AFTER_COMMIT` controls timing, not durable intent storage. A suitable registry/outbox and recovery are required if zero event loss is promised.

### Exercise 15 — Is QA sufficient yet?

CI runs `ApplicationModules.verify()`, a mapper unit test, and a `PublishedEvents` test; all pass.

**Question:** Can we declare the system resilient against event loss during Kafka outages?

**Answer:** **Not yet.** You must test transaction and publication persistence, broker outages/restarts/resubmission, `eventId` preservation, and duplicate handling. Architecture tests do not replace reliability integration tests.

## 44. Summary

**Externalization failures and retries** must be viewed as a chain of responsibility across **domain transaction → publication registry → externalization adapter → broker → consumer transaction**. Some errors are transient and worth retrying, some deterministic and must be fixed, and some have *ambiguous outcomes* causing the same event to be delivered multiple times. **An incomplete publication does not prove the broker never received it; a completed publication does not prove the consumer processed it.**

Spring Modulith provides the **Event Publication Registry** and externalization mechanisms to structure event publishing, yet **persistence, recovery/resubmission, and completion conditions must be verified for the version and adapter in use**. Safe retries require **stable event IDs, backoff/jitter, error classification, concurrency limits, operational runbooks, idempotent consumers, and monitoring**. For critical events, never discard incomplete publications just to silence alerts.

In the `SPRING_MODULITH_VERIFICATION_TESTING` module, combine **`ApplicationModules.verify()`** to preserve module boundaries, **`@ApplicationModuleTest`/`PublishedEvents`** to verify producers, **transaction/registry persistence tests** for commits/rollbacks, **broker failure/recovery tests** for resubmission, and **consumer integration tests** for duplicates/out-of-order handling. Put these mandatory checks in **CI quality gates** so integration bugs never become production data incidents.

## References

- [Spring Modulith — Application Events, Publication Registry, and Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Integration — Error Handling](https://docs.spring.io/spring-integration/reference/error-handling.html)
- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html)
