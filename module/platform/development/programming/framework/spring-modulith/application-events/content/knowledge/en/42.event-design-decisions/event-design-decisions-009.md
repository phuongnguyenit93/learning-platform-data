# Choosing a Retry Strategy

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable modules to communicate through business facts that have occurred. Listeners may run after commit, asynchronously, or be externalized to a broker. When a listener or downstream system encounters a transient failure, retries help work continue without requiring users to resubmit commands. However, poorly designed retries can create tight loops, amplify load on failing dependencies, cause duplicate processing, or let a stale event block the entire pipeline.

**Choosing a retry strategy** is deciding which errors are retried, where retries happen, how long to wait, the maximum number of attempts, and when to transition to alternative handling. An appropriate strategy must reflect business semantics, idempotency capabilities, completion deadlines, and the delivery mechanism in use. No single retry policy fits every listener or every event.

## 1. What problem do retries solve?

In an asynchronous system, an event can fail because a dependency is temporarily unavailable. For example:

- The database temporarily runs out of connections.
- The payment service returns HTTP 503.
- The broker or network drops connectivity briefly.
- An external API rate-limits requests and returns 429.
- A consumer just restarted and is not ready yet.
- A transaction encounters a deadlock or optimistic locking conflict.

If the error is likely to resolve on its own after a short period, retries can allow the listener to finish without manual intervention.

Retries cannot fix every error. Payloads with invalid schemas, missing required fields, domain invariant violations, or expired credentials will not become valid simply by resending the same event. Retrying such errors infinitely only swells backlogs and obscures the real cause.

The goal of retries is to recover from transient failures within defined resource and time bounds while keeping business outcomes safe when an operation executes multiple times.

## 2. Classify errors before choosing retries

The first step is classifying errors by recoverability, not solely by exception class.

| Error category | Examples | Handling direction |
|---|---|---|
| Transient | Network timeout, connection reset, deadlock | Bounded retry with backoff |
| Overload | HTTP 429, HTTP 503, broker throttling | Slow down, honor `Retry-After` if present |
| Dependency unavailable | Database failover, service restarting | Retry after delay; optionally combine with a circuit breaker |
| Invalid data | Payload missing required field, malformed format | Quarantine/DLQ and investigate |
| Schema incompatibility | Consumer does not support the event version | Quarantine or route through upcaster/compatibility path |
| Business rejection | Insufficient stock, order already cancelled | Record business outcome; do not blindly retry |
| Config/permission error | Invalid credentials, ACL denied | Alert and fix configuration before retrying |
| Resolvable conflict | Optimistic lock conflict | Reload state and retry per domain rules |

Do not classify solely by HTTP status code or exception name. For example, HTTP 409 might be a transient conflict in one API, yet a non-retryable business outcome in another. Similarly, `DataIntegrityViolationException` usually requires investigating data/constraints rather than automatically retrying like a network error.

Each consumer should have an error classification table and an owner responsible for updating the policy.

## 3. Choose the retry boundary

Retries can be placed at multiple layers:

- Application listener or application service.
- Spring Modulith's Event Publication Registry.
- Outbox relay.
- Message broker/consumer container.
- HTTP client calling an external service.
- Operational job or scheduler.

Each layer has different visibility into errors and state. Retries at the HTTP client layer know response codes and `Retry-After`. Retries at the consumer know message IDs and acknowledgements. Retries via the publication registry know which listener publications remain incomplete.

Avoid having multiple layers retry the same error without an overall cap. For example, an HTTP client retrying 3 times, a listener retrying 4 times, and a broker redelivering 5 times can produce up to dozens of downstream calls for a single event. Designate one primary retry owner per boundary and explicitly document any other active retry layers.

Useful rules:
- Retry close to where the error is best understood.
- Do not retry the entire workflow if only one downstream step failed.
- Do not hold database transactions or request threads open during long backoff waits.
- Ensure every layer has finite timeouts and a retry budget.
- Track total attempts across layers whenever possible.

## 4. Retries in Spring Modulith application events

The Spring Modulith Event Publication Registry tracks publications of application events to individual listeners. When a listener completes successfully, the registry marks the publication complete. If the listener fails or the process terminates before completion is recorded, the publication can remain incomplete.

With a persistent registry, the application can locate and resubmit incomplete publications via APIs/operations supported by your Spring Modulith version. This supports listener recovery after failures or restarts.

Understand the exact scope:

- The registry tracks publications to listeners within the application.
- If an event has multiple listeners, each listener has its own publication.
- An incomplete publication does not by itself state whether the error is transient or permanent.
- Resubmission can invoke the listener again; listeners must be idempotent.
- The registry does not automatically replace all retry policies, backoff schedulers, or broker DLQs.
- The registry does not track all external consumers or overall business workflow state.

Configure a persistent registry whenever recovery across restarts is needed. Storage details, transaction managers, resubmit APIs, and actuator integrations depend on the version/implementation; use supported APIs rather than mutating internal schemas directly.

With `@ApplicationModuleListener`, listeners are typically handled asynchronously after commit per Spring Modulith configuration. When processing fails, you need a way to detect incomplete publications and a controlled resubmission policy. Do not assume the annotation automatically provides an exponential backoff retry schedule for every error type.

## 5. Retries with after-commit listeners

`@TransactionalEventListener(phase = AFTER_COMMIT)` is invoked only after the event-publishing transaction commits successfully. If the listener fails, the original business transaction is already complete and cannot be rolled back by a listener exception.

Example:

~~~java
@Component
class InventoryListener {

    private final InventoryService inventory;

    InventoryListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        inventory.reserve(event.orderId(), event.items());
    }
}
~~~

If the listener writes to a database, it needs an appropriate separate transaction. With a persistent publication registry, publication state helps identify unfinished work for recovery. However, if the listener calls an external API successfully and the process crashes before the registry records completion, resubmission may invoke that API again.

Therefore, before enabling retries:
- Identify which side effects could have already occurred before the error.
- Record a stable event ID or operation ID.
- Use an inbox/unique constraint for database updates.
- Use an idempotency key on external APIs if the target service supports it.
- Do not mark a publication complete before side effects are protected and committed per contract.

## 6. Exponential backoff

Retrying immediately on failure can overload an already struggling dependency. Exponential backoff increases the wait time after each attempt.

A basic formula:

[
delay_n = min(delay_{max}, delay_{initial} \times 2^{n-1})
]

Example with an initial delay of 500 ms and a 20-second cap:

| Next attempt | Delay before cap |
|---:|---:|
| 1 | 0.5 seconds |
| 2 | 1 second |
| 3 | 2 seconds |
| 4 | 4 seconds |
| 5 | 8 seconds |
| 6 | 16 seconds |
| 7 | 32 seconds, capped to 20 seconds |

Numbers are illustrative only. Delays should fit downstream timeouts, normal latency, and business deadlines. Backoff without a maximum attempt cap can still hold events indefinitely; always pair it with a retry budget or state-transition policy.

## 7. Jitter to avoid synchronized retries

If thousands of events fail at once and all retry after 10 seconds, they can create a fresh spike of load right as the dependency recovers. This phenomenon is called retry synchronization or a thundering herd.

Jitter adds randomness to wait times to spread out attempts.

A common option is full jitter:

[
delay_n = random(0,min(delay_{max},delay_{initial} \times 2^{n-1}))
]

For example, if exponential backoff yields an 8-second cap, each event randomly picks a delay between 0 and 8 seconds. Another option is equal jitter, which keeps half the delay fixed and randomizes the remaining half.

Using jitter is especially helpful when many listeners or consumers depend on a shared database, API, or broker. If downstream provides a `Retry-After` header, combine that signal with your policy and maximum total wait limits.

## 8. Retry budget and maximum attempts

A retry budget bounds the total recovery cost the system tolerates for an operation. Budgets can be defined by:

- Maximum attempt count.
- Maximum elapsed time from receipt to completion.
- Business deadline.
- Total backoff wait time.
- Number of retries within a consumer/dependency time window.

For example, a notification might retry at most 5 times over 10 minutes. An inventory reservation task may have a shorter deadline because its outcome affects order acceptance. An analytics report may tolerate longer retries.

Do not use a single retry count for every event. Choose budgets according to criticality, business deadlines, and dependency recovery characteristics.

When the budget is exhausted:
- Move the message to a DLQ/quarantine or a state requiring intervention.
- Record the final error cause and attempt count.
- Emit alerts matching business severity.
- Preserve replayability after remediation.
- Never silently drop critical events.

## 9. Retries and timeouts must be designed together

A timeout bounds a single attempt; a retry budget bounds the entire process. If a single call has a 30-second timeout and allows 10 attempts, one operation can drag on for several minutes before terminating.

Define:
- HTTP client connect and response timeouts.
- Database query or lock acquisition timeouts.
- Listener execution timeout.
- Delays between attempts.
- Overall deadline of the business operation.
- Whether remaining time is enough for another attempt.

Before starting a retry, verify enough time remains before the deadline for a meaningful attempt. Do not initiate a new request once the operation has passed its business deadline.

Estimation formula for total time:

[
T_total = sum(attempt_time_i) + sum(delay_i)
]

Where `attempt_time_i` is bounded by the timeout of the corresponding attempt. Use this formula to verify that the budget aligns with SLOs and user-acceptable wait times.

## 10. Do not retry permanent business rejections

An event may be processed cleanly from a technical standpoint yet yield a business rejection. For instance, Inventory receives a reservation request when stock is insufficient. That is not an infrastructure error to keep retrying.

Distinguish:
- **Technical failure:** listener cannot complete due to a dependency or runtime issue.
- **Business outcome:** domain logic evaluated and produced a result such as ReservationRejected.
- **Invalid message:** event cannot be interpreted per contract.
- **Configuration failure:** system lacks permissions or configuration to execute.

Business outcomes should be represented via explicit states or outcome events, not by throwing exceptions merely to trigger retries. If business conditions might change later, that is a new workflow or an intentional retry request with an explicit deadline—not infinite redelivery of the old event.

## 11. Idempotency is a precondition for safe retries

At-least-once delivery and resubmission mean a listener can receive the same event multiple times. Retries are safe only when repeated execution produces no extra business side effects.

Common mechanisms:

**Inbox pattern:** store `consumerName + eventId` with a unique constraint. Write the inbox entry and domain update in the same transaction.

**Idempotency key:** when a single business operation may be emitted under multiple message IDs, use a stable operation key such as `capture-payment:order-123`.

**Conditional state transition:** update only when the current state permits it; subsequent repeats become valid no-ops.

**Version/sequence:** ignore stale snapshots or detect sequence gaps according to event semantics.

**External API idempotency:** pass the same key on every retry if the target service supports it.

Do not deduplicate only in memory or via a separate `exists()` then `save()`. Two concurrent consumers can both pass the check simultaneously. Use unique constraints and atomic claiming operations to guard against concurrency.

## 12. Retrying calls to external services

When a listener calls a payment gateway, email provider, or other API, a timeout does not tell you for sure whether the target service already executed the side effect.

Example:
1. Consumer sends a payment capture request.
2. Payment gateway executes it successfully.
3. The response is lost on the network.
4. Consumer times out and retries.
5. Without gateway idempotency, the customer may be charged twice.

Solutions:
- Use a stable idempotency key tied to the business operation.
- On timeout, query operation status before resending when the API supports it.
- Persist operation state and attempt history.
- Offload side effects to an outbox command if recovery across restarts is needed.
- Run reconciliation when target-system outcomes are unknown.
- Never generate a new key on each retry.

For emails, you can store a notification operation ID and check provider message IDs if supported. For payments, refunds, or shipments, stricter protection and auditing are required because of the high business impact.

## 13. Outbox, Inbox, and retries

A transactional outbox protects the producer side: domain changes and message-send intent are persisted in the same transaction. A relay reads the outbox and sends messages; if unsure whether the broker received a message, the relay can resend it.

An inbox protects the consumer side: the event ID is claimed in the same transaction as domain updates. If a message is redelivered after the consumer already committed, the consumer recognizes the duplicate and avoids repeating side effects.

~~~mermaid
flowchart TD
    A[Producer transaction] --> B[Update domain]
    B --> C[Write outbox]
    C --> D[Commit]
    D --> E[Relay publish]
    E --> F[Broker]
    F --> G[Consumer receives]
    G --> H[Atomic inbox claim]
    H --> I{First delivery?}
    I -- No --> J[Ack duplicate]
    I -- Yes --> K[Apply domain change]
    K --> L[Commit inbox and domain]
    L --> M[Ack message]
    E --> N[Retry relay on transient failure]
    N --> E
~~~

An outbox does not make the broker deliver only once. An inbox does not guarantee the producer published successfully. Both patterns protect two separate boundaries and must be paired with suitable retry policies.

## 14. Retries, dead-letter queues, and quarantine

When the retry budget is exhausted or a message cannot be processed automatically, you need a place to hold the message for investigation and recovery. DLQs/quarantine prevent one failing message from blocking the main stream.

Information to record:
- Event/message ID.
- Event type and schema version.
- Consumer or listener.
- Attempt count and timestamp of the most recent attempt.
- Exception class and normalized error code.
- Correlation ID/causation ID.
- Timestamp moved to DLQ.
- Quarantine reason and manual remediation status.

DLQ workflow:
1. Alert when new messages enter the DLQ or counts exceed thresholds.
2. Classify data, schema, configuration, or dependency failures.
3. Fix the root cause.
4. Confirm the listener/consumer is healthy.
5. Replay a small batch.
6. Monitor duplicates, latency, and backlog.
7. Audit the outcome.

Do not mass-replay while the dependency is still overloaded. Do not clear a DLQ just to make a dashboard look clean if messages retain business value. With Spring Modulith, incomplete publications in the internal registry and messages in a broker DLQ are two separate categories of work; maintain separate runbooks.

## 15. Circuit breakers and bulkheads

Retries can increase pressure on a failing dependency. A circuit breaker stops repeated calls when error rates cross a threshold; a bulkhead isolates resources allocated to a dependency or listener group.

Common combination:
- Timeouts bound each call.
- Circuit breaker opens when a dependency fails repeatedly.
- Backoff/jitter delays the next attempt.
- Retry budget caps total attempts.
- Bulkhead limits concurrency so one downstream cannot exhaust all threads/connections.
- DLQ/quarantine holds work that cannot recover automatically.

Decorator ordering must be chosen based on library semantics and goals. For instance, retry inside circuit breaker lets the breaker observe every attempt; circuit breaker outside sees the result after all retries. There is no single right order for every case; check how your library counts failures and metrics.

Do not use a circuit breaker to discard messages. When the circuit is open, consumers must retain the message or transition to backoff retry per transport mechanics.

## 16. Retries and ordering

Retries can cause an older event to finish after a newer event. If a listener processes per aggregate, this can regress state or skip state transitions.

Example:
- `OrderConfirmed` is delivered first.
- Listener hits an error and retries after 10 seconds.
- `OrderShipped` succeeds in the meantime.
- The retried `OrderConfirmed` arrives late and risks overwriting the newer state.

Requirements:
- Attach aggregate version or sequence.
- Define ordering guarantees per aggregate/partition.
- Use conditional state transitions.
- Quarantine events missing sequences or arriving out of order if needed.
- Avoid retrying one partition in a way that blocks unrelated messages.
- Design consumers to be idempotent and capable of detecting stale events.

If ordering is mandatory, retry policies must account for head-of-line blocking. If independent aggregates can be processed in parallel, partitioning by aggregate ID preserves local ordering while still scaling throughput.

## 17. Retries for transient errors vs. poison messages

A poison message is a message that always fails because of its contents or an unrecoverable condition—such as a payload missing a required field, an unsupported schema, or data causing parse failures. Retrying repeatedly will not make the message valid.

How to handle:
- Limit fast initial retries.
- Move the message to quarantine once a non-retryable error is identified.
- Record payload hash and sufficient metadata for investigation.
- Fix the producer or write a migration/upcaster if needed.
- Replay only after confirming the fix is compatible.
- Preserve the original event ID or operation ID so idempotency still works.

For transient errors, retry with backoff and rejoin the main flow. For poison messages, isolate early to avoid stalling consumers and inflating operational costs.

## 18. Retries and graceful degradation

Not every event must finish processing before serving users. Some features can operate on temporarily stale data while keeping work queued for retries.

Examples:
- Search index updates lag: search results may trail within published limits.
- Analytics updates lag: dashboards display the latest refresh timestamp.
- Notifications lag: orders can still be confirmed if notification is not a mandatory business precondition.
- Inventory reservation lags: if reservation is a precondition for order confirmation, the workflow needs a pending state and must not claim completion prematurely.

Retry policies must match consumer criticality. A consumer serving auditing or finance may require strict retention and alerting; an analytics consumer may tolerate a longer backlog.

## 19. Observing and operating retries

You cannot operate retries simply by counting exceptions. You need metrics showing whether retries are recovering work or degrading the system.

Useful metrics:
- Attempt count by listener/event type.
- Retry rate and retry success rate.
- Delay between attempts.
- Retry budget exhausted count.
- Oldest retry age.
- Incomplete publication count and oldest age.
- DLQ/quarantine count.
- Downstream error rate and latency.
- Circuit breaker state.
- Consumer lag/backlog.
- Duplicate/idempotency hit rate.

Logs should include event ID, listener, attempt number, error category, next retry time, correlation ID, and remaining deadline. Avoid logging full payloads or secrets.

Alert on business impact: critical publications exceeding deadlines, growing DLQs, dropping retry success rates, or oldest event age breaching SLOs. Do not alert on every normal single retry.

## 20. Example policies across consumers

| Consumer | Retryable error types | Illustrative policy | When budget exhausted |
|---|---|---|---|
| InventoryListener | Deadlocks, transient DB connection errors | 3–5 attempts, exponential backoff + jitter, short deadline | Alert and keep publication for recovery |
| NotificationListener | Provider 429/503, timeouts | Honor `Retry-After`, backoff, longer budget | DLQ/quarantine and query provider status |
| AnalyticsProjection | Transient DB failures | Bounded retries, batch/replay | Keep backlog, controlled rebuild/replay |
| PaymentCapture | Timeouts with unknown outcome | Query operation status, reuse same idempotency key | Manual reconciliation |
| SchemaConsumer | Unsupported version | No continuous retries | Quarantine, upgrade consumer/upcaster |

Exact numbers must be calibrated to real workloads and SLOs. This table illustrates selection by business character, not default Spring Modulith settings.

## 21. Retry decision process

For each event listener or consumer, answer in sequence:

1. Can this error resolve on its own?
2. Which exceptions/responses identify retryable errors?
3. Could side effects have already occurred before the failure?
4. Is the consumer idempotent?
5. At which boundary do retries execute?
6. What are the per-attempt timeout and overall deadline?
7. Which backoff and jitter schedule is used?
8. What is the maximum retry budget by count or duration?
9. When budget is exhausted, where is the message held?
10. Who receives alerts and who is authorized to replay?
11. Does the event require per-aggregate ordering?
12. Are metrics in place to tell whether retries are recovering work or causing a retry storm?

If you cannot yet answer the questions about idempotency and side effects, do not turn on automatic retries for critical side effects.

## 22. Retry strategy selection checklist

- [ ] Classified errors into retryable, permanent, and business outcomes.
- [ ] Assigned one clear retry owner per boundary.
- [ ] Prevented multiple retry layers from multiplying attempts unchecked.
- [ ] Configured finite timeouts per attempt.
- [ ] Added exponential backoff and jitter where appropriate.
- [ ] Defined an overall retry budget/deadline.
- [ ] Honored `Retry-After` or downstream throttling signals.
- [ ] Made listeners idempotent against redelivery/resubmission.
- [ ] Placed database inbox and domain updates in an atomic transaction.
- [ ] Protected external side effects with idempotency keys or reconciliation.
- [ ] Configured the Event Publication Registry with persistence when recovery is needed.
- [ ] Operated the publication registry and broker DLQ as two distinct boundaries.
- [ ] Established DLQ/quarantine and replay procedures.
- [ ] Protected ordering/versioning when retries cause late event arrival.
- [ ] Applied circuit breakers/bulkheads where pressure must be limited.
- [ ] Added metrics for retry success, oldest age, budget exhausted, and DLQ.
- [ ] Defined runbooks, ownership, and audit controls for resubmission/replay.

## 23. Principles for choosing retries

Retries are part of reliability engineering, not a loop that catches exceptions. Classify errors, choose the boundary that best understands the cause, set timeouts, exponential backoff, jitter, and a retry budget; when budget is exhausted, transition to a DLQ/quarantine or controlled business handling.

In Spring Modulith, the Event Publication Registry helps track and recover incomplete listener publications, yet it does not replace idempotency, outbox/inbox patterns, or broker retry policies. Choose strategies tailored to side effects, ordering, deadlines, and the criticality of each consumer. When retries are bounded, observable, and paired with clear recovery paths, the system can withstand transient faults without triggering cascading load or unintended duplicate business actions.
