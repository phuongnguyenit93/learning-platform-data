# Describing Timing

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, an application event may be emitted inside a transaction, delivered to one or more listeners, processed synchronously or asynchronously, and go on to trigger other events or messages sent to a broker. When documenting an event, describing only its name and payload is not enough. Readers need to know **when the event is emitted, when listeners start, at what point the outcome is considered complete, and what delays can occur**.

A timing description is the operational contract of an event. It tells the producer when a business fact may be published, tells consumers when data becomes observable, helps testers pick the right synchronization point, and helps operators distinguish slow processing from failures. Documentation must explicitly distinguish what is guaranteed by transactions/frameworks from what is merely typical behavior under normal load.

## 1. Why timing needs to be described

Two events with identical payloads can still carry different timing semantics.

For example, `OrderConfirmed` might be published as soon as a domain method changes state, while the transaction has not yet committed. A synchronous listener may run immediately on the thread calling the publisher. Another listener using `@TransactionalEventListener` runs only after commit. An asynchronous listener may be queued on an executor and start even later.

If documentation only states "when an order is confirmed, the event is emitted", consumers may mistakenly assume that:

- Order data is already committed and readable from every query path.
- All listeners have completed before the API returns.
- Events are always processed in the exact order they were emitted.
- A single publish call means the message has been durably stored by the broker.
- A caller timeout means the listener was canceled.

These assumptions are not automatically true. A timing contract must describe transaction boundaries, listener modes, start conditions, completion milestones, and ordering/latency limits.

## 2. Distinguishing time milestones

An event flow has several distinct milestones. Using consistent names keeps teams from calling all of them "event time".

| Milestone | Meaning |
|---|---|
| `occurredAt` | When the business fact occurred according to the domain |
| `publishedAt` | When the producer passed the event to the application event mechanism |
| `transactionCommittedAt` | When the transaction owning the business change committed |
| `listenerStartedAt` | When a listener began processing |
| `listenerCompletedAt` | When the listener finished its own work |
| `externalizedAt` | When an adapter passed the event to the externalization mechanism |
| `brokerAcceptedAt` | When the broker acknowledged receipt of the message, if the transport provides this milestone |
| `consumerReceivedAt` | When an external consumer received the message |
| `effectCommittedAt` | When the consumer's side effect committed to its owned data store |

Not every system persists all of these timestamps. Documentation should commit only to milestones that can be observed or guaranteed. For internal listeners, `brokerAcceptedAt` does not apply. For publishers using a broker adapter, `publishedAt` does not prove the broker received the message either.

An event can occur at T1, be published at T2, have its transaction commit at T3, start its listener at T4, and finish at T5. Depending on the design, T2 may precede T3 while the listener is allowed to run only after T3; or a synchronous listener may run inside the publish call before the transaction commits. Document the actual configuration accurately.

## 3. Publish timing is not processing timing

Calling `ApplicationEventPublisher.publishEvent(...)` forwards the event to the application event multicaster. Under Spring's typical default configuration, listeners are invoked synchronously on the event-publishing thread. If the multicaster is configured with a task executor or a listener is marked asynchronous, processing can happen on another thread.

Key points:

- Publishing an event is the act of handing the event to the in-application mechanism.
- Listener start is a separate milestone.
- Listener completion is another milestone.
- Listener completion does not mean all consumers or downstream systems have finished.

For instance, if `OrderConfirmed` has three listeners, the publisher only needs to emit the event; the listeners may finish at different times. Documentation should describe timing per listener whenever they have different requirements.

Never write "once published, every module is updated". State specifically which listeners run synchronously, which run after commit, which run asynchronously, and under what conditions results become readable.

## 4. Synchronous listeners

With a synchronous listener, the listener is invoked on the publisher's execution flow under the default multicaster mechanism. The publish call may not return until the listener finishes.

Example:

~~~java
@Component
class OrderAuditListener {

    @EventListener
    void on(OrderConfirmed event) {
        auditLog.record(event.orderId(), event.occurredAt());
    }
}
~~~

Under the default configuration, this listener runs synchronously with the publish call. That means listener execution time adds directly to the latency of the event-emitting command/request.

However, actual timing also depends on the multicaster, transactions, and async configurations. If the application configures a shared executor for the application event multicaster, the listener may no longer run on the publisher's calling thread. Documentation must state the active configuration instead of inferring behavior from annotations alone.

When a synchronous listener throws an exception, the exception can propagate back to the caller and affect the publish/transaction flow depending on configuration. This is an important difference compared to asynchronous listeners or post-commit listeners.

## 5. Post-commit listeners with @TransactionalEventListener

`@TransactionalEventListener` binds a listener to a transaction phase. The default phase is `AFTER_COMMIT`, meaning the listener is invoked only after the associated transaction commits successfully.

Common phases:

| Phase | Timing |
|---|---|
| `BEFORE_COMMIT` | Before the transaction commits |
| `AFTER_COMMIT` | After successful commit |
| `AFTER_ROLLBACK` | After transaction rollback |
| `AFTER_COMPLETION` | After the transaction finishes, whether committed or rolled back |

Example:

~~~java
@Component
class OrderProjectionListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        // Update a projection after the order transaction commits.
    }
}
~~~

If there is no active transaction, a transactional listener is normally not invoked. Setting `fallbackExecution = true` allows the listener to run in that case, but it changes semantics and must be used intentionally.

With `AFTER_COMMIT`, the business transaction has already committed before the listener runs. If the listener fails, the original transaction cannot be rolled back. Listener side effects require their own transaction and an appropriate recovery mechanism.

A common pitfall: transaction resources may still remain bound during the post-commit callback, yet additional writes made to that already-committed transaction will not commit again. If the listener needs to write to the database, use a proper new transaction—such as `REQUIRES_NEW` propagation—or a separate persistence mechanism.

## 6. @ApplicationModuleListener in Spring Modulith

Spring Modulith provides `@ApplicationModuleListener` to express module listeners that typically require asynchronous processing after commit. This annotation is designed as a composed annotation combining async semantics, a post-commit transactional event listener, and a separate transaction for listener execution.

Example:

~~~java
@Component
class InventoryListener {

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // Reserve inventory in the Inventory module.
    }
}
~~~

This clearly communicates intent: the module reacts to the event after the publishing transaction commits, and listener processing gets its own transaction. Specific annotation composition details and executor settings should be verified against the Spring Modulith version in use.

Do not interpret `@ApplicationModuleListener` as "the listener is guaranteed to run immediately after commit". Async only means work is handed off to an executor; when a thread actually starts depends on load, queues, thread pools, and scheduling. A listener can start noticeably later when an executor is saturated.

When documenting an event with listeners using this annotation, state "scheduled after commit" and document observed latency/SLOs if available. Avoid promising a fixed duration without corresponding operational guarantees.

## 7. Asynchronous listeners and executor queues

When a listener runs asynchronously, publishing the event and executing the listener split into two separate activities. Once the event is submitted to the executor, the publisher can proceed with its work while the listener waits for a thread.

When the listener starts depends on:

- Number of active threads.
- Number of queued tasks in the executor queue.
- Processing duration of other listeners sharing the same executor.
- Thread pool size and queue capacity.
- Rejection policy when the executor is full.
- CPU, GC, and downstream resources.
- How the application shuts down or restarts.

Documentation should specify which executor a listener uses, whether it is shared with other tasks, expected concurrency, and behavior when the queue fills up if those factors affect the contract.

Do not use the word "immediate" for async listeners without scheduling guarantees. "Scheduled after commit" describes the start milestone much more accurately.

## 8. Timing of the Event Publication Registry

The Event Publication Registry tracks publications to individual listeners inside the application. The registry can record a publication when an event is published and mark the publication completed when the corresponding listener succeeds according to implementation semantics.

Milestones to distinguish:

1. Event is emitted.
2. Publication is recorded for a listener.
3. Listener is invoked or task is scheduled.
4. Listener finishes.
5. Registry records the publication as completed.

An incomplete publication record may mean the listener has not run yet, is currently running, failed, or the application stopped before completion status was persisted. Specific states and resubmission behavior depend on the implementation and version.

The registry is not a stopwatch for the entire business process. Inventory's publication completing does not mean Notification and Analytics have finished. Nor does the registry automatically track external broker consumers or downstream projections.

When writing a timing contract, rely on the Registry only for milestones that the active API/implementation actually provides. If you need to measure listener start/completion latency, add instrumentation inside the listener.

## 9. Timing of externalization and brokers

If an event is externalized, additional stages follow internal listeners or adapters: payload conversion, serialization, message sending, broker confirmation, and consumer receipt. Each stage has its own timing.

Example:

~~~mermaid
sequenceDiagram
    participant C as Command
    participant O as Orders
    participant T as Database
    participant R as Publication Registry
    participant L as Internal Listener
    participant A as Broker Adapter
    participant B as Broker
    participant X as External Consumer

    C->>O: Confirm order
    O->>T: Update order and commit
    O->>R: Record publication
    R->>L: Schedule listener after commit
    R->>A: Externalize event
    L->>L: Process event
    L->>R: Mark listener publication complete
    A->>B: Publish message
    B-->>A: Broker confirmation
    B->>X: Deliver message
~~~

The diagram only illustrates conceptual milestones. The exact order between internal listeners and externalization depends on the adapter/configuration. Never assume broker confirmation happens in the same transaction as the database or at the exact moment internal listeners finish.

Documentation should clearly state:
- Which adapter externalizes the event.
- Whether messages are sent after commit or via another mechanism.
- Whether publisher confirms are enabled.
- Delivery semantics and redelivery possibilities.
- At which milestone consumer acknowledgment occurs.
- Whether retries, backoff, or DLQs are configured.

## 10. occurredAt, publishedAt, and committedAt

Timestamps inside payloads need stable semantics. Typically:

- `occurredAt` represents when the business event occurred.
- `publishedAt` represents when the producer emitted the event.
- `committedAt` represents when the transaction committed, if the system can record that milestone reliably.

Never set `occurredAt` to the time a listener receives the event. Listeners can receive events late due to async scheduling, retries, or broker lag. Likewise, do not call `publishedAt` the commit time if the timestamp was generated before transaction commit.

Example event:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    long aggregateVersion
) {}
~~~

Event payloads should contain the business timestamps consumers need. Operational milestones such as `listenerStartedAt` or `listenerCompletedAt` usually belong in logs/traces/metrics rather than domain events, because they describe the processing of a specific consumer.

If an exact commit timestamp is required, define how it is obtained from the transaction/database or record a post-commit milestone by design. Never assume `Instant.now()` called before commit equals the commit time.

## 11. System clocks and clock skew

Wall-clock timestamps across different machines can drift apart. If producer and consumer run on unsynchronized clocks, `consumerReceivedAt - publishedAt` can be negative or skewed.

Key principles:

- Use UTC and `Instant` for timestamps exchanged across systems.
- Synchronize machine clocks via appropriate infrastructure mechanisms.
- Document the source that generates each timestamp.
- Use a monotonic clock to measure durations within the same process when tools support it.
- Never use a standalone timestamp as proof of absolute ordering across services.
- Use aggregate sequence/version when business ordering must be established.

`System.nanoTime()` is suitable for measuring elapsed durations within a single JVM; never send it over a broker as a timestamp because it has no shared epoch across machines. For distributed tracing, use timestamps and span durations managed by the tracing SDK/collector while keeping clock skew in mind.

## 12. Timing does not imply ordering

An earlier event can be processed after a later event if async listeners, retries, or broker partitioning alter observed execution order.

For example, `OrderConfirmed` is emitted before `OrderShipped`, yet the listener handling `OrderConfirmed` enters retry while `OrderShipped` is processed quickly. A consumer may observe `OrderShipped` first.

If business order matters:
- Include an aggregate version or sequence in the event.
- Define the ordering scope, usually per aggregate ID.
- Validate state transitions before applying an event.
- Buffer early-arriving events if waiting for an earlier sequence is required.
- Do not substitute `occurredAt` for sequence numbers if clocks may skew.

Event documentation must explicitly state whether ordering is guaranteed, at what scope it is guaranteed, and how consumers must handle out-of-order events.

## 13. How retries affect timing

Retries alter when a listener completes. An event may be received, partially processed, fail, wait through backoff, and be redelivered. Time from publish to completion then includes waiting periods and multiple attempts.

Retry documentation should cover:
- Which error conditions are retried.
- Retry count or time limit.
- Backoff and jitter.
- When events move to a dead-letter queue or manual review.
- How `eventId` and `correlationId` are preserved across retries.
- Idempotency of the listener and side effects.
- How operators resubmit publications or messages.

Never promise "the listener finishes within 2 seconds" if the retry policy allows waiting for several minutes. Document normal-case latency separately from failure recovery duration.

## 14. Timing and transaction boundaries

Documentation must state clearly which transaction emits the event and at what point listeners observe data state.

Example with `@TransactionalEventListener(AFTER_COMMIT)`:

1. The application service starts a transaction.
2. The aggregate is updated.
3. The event is published inside the transaction.
4. The transaction commits.
5. The listener is triggered after commit.
6. The listener uses its own transaction if it needs to write data.
7. The listener completes and the publication is recorded.

If the transaction rolls back, an `AFTER_COMMIT` listener does not run under normal semantics. If there is no active transaction, a transactional listener does not run unless fallback execution is enabled.

Do not write that the event is "published after commit" if the code actually calls `publishEvent` before commit. Write accurately: "The event is published within the transaction; `AFTER_COMMIT` listeners are invoked only after the transaction commits successfully."

## 15. Timing in APIs and user experience

An API returning after a command commits does not necessarily wait for all listeners to finish. If downstream work runs asynchronously, the response should reflect the committed state and the fact that follow-up work is still in progress.

Examples:
- `OrderConfirmed` committed: the API can return status `CONFIRMED`.
- Search projection not yet updated: search screens may temporarily not show the order.
- Notification not yet sent: the notification will be delivered later.
- Inventory not yet confirmed: if stock reservation determines success, the workflow needs a `pending` state or a separate feedback flow.

Documentation should distinguish:
- Command accepted.
- Domain change committed.
- Listeners completed.
- Downstream projections synchronized.
- Multi-step workflow completed.

If an API returns `202 Accepted` for an asynchronous process, describe the resource/status endpoint and how clients poll or check progress. Never call a request "completed" if it has only been queued.

## 16. Writing a timing contract per event

Useful event documentation can follow a consistent structure:

| Item | Content to record |
|---|---|
| Trigger | Action or domain transition creating the event |
| Publish point | Code/transaction boundary where the event is published |
| Transaction phase | In-transaction, `BEFORE_COMMIT`, `AFTER_COMMIT`, or non-transactional |
| Listener mode | Synchronous, async executor, or broker consumer |
| Start condition | Condition for the listener to begin |
| Completion condition | When the listener is considered done |
| Ordering | Whether sequence/order guarantees exist and at what scope |
| Retry | Attempts, backoff, and dead-letter behavior |
| Expected latency | SLO or observed percentiles, if available |
| Failure behavior | What happens if the listener fails or the process restarts |
| Read visibility | When new data becomes readable from query paths |
| Correlation | Event ID, correlation ID, and business key |

Do not copy a single guessed value across all events. If no SLO exists yet, state "no hard real-time guarantee; processing time depends on executor capacity and load" instead of inventing numbers.

## 17. Example timing documentation for OrderConfirmed

Sample description:

**Trigger:** Orders transitions the aggregate from `PAID` to `CONFIRMED` after domain invariants are satisfied.

**Publish point:** The application service calls `ApplicationEventPublisher.publishEvent` inside the transaction that updates the Order.

**Transaction phase:** The event is published inside the transaction; listeners using `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener` start only after commit per their configuration.

**Listeners:**
- `InventoryListener`: async after commit; completes when the reservation is persisted or handled as failed per policy.
- `NotificationListener`: async after commit; completes when the notification request is accepted by the adapter.
- `AnalyticsListener`: async after commit; completes when the projection is updated.

**Ordering:** No global ordering across the three listeners. The event carries `orderId` and `aggregateVersion` so consumers can detect stale state or out-of-order arrivals.

**Retry:** Transient failures are retried according to each listener/adapter policy; listeners must be idempotent.

**Visibility:** Orders reflects `CONFIRMED` right after commit. Inventory, Notification, and Analytics projections update on their own schedules and must not be assumed synchronous.

This description helps consumers know precisely what they can rely on and what must be awaited or reconciled.

## 18. Testing timing contracts

Tests should verify timing milestones and activation conditions rather than relying on fixed sleeps.

Cases to test:
- Synchronous listeners are invoked during the publish call under default configuration.
- `AFTER_COMMIT` listeners run only when the transaction commits.
- `AFTER_COMMIT` listeners do not run when the transaction rolls back.
- Async listeners are triggered after commit and tests await outcomes using bounded timeouts.
- Events do not appear when the transaction fails to commit.
- The publication registry records per-listener status.
- Retries/resubmissions do not cause duplicate side effects.
- Late or out-of-order events are handled per contract.
- API responses do not claim downstream work is finished while listeners are still running.
- Timestamps use UTC and durations are measured over the right scope.

With the Spring Modulith Scenario API, wait for expected events or state changes with explicit timeouts. A test timeout limits the observation window; it does not cancel the listener or roll back an already committed transaction. Use unique IDs per test and clean up data so late-arriving events do not affect other tests.

## 19. Common mistakes when describing timing

**Calling publish "complete".** Publishing only hands the event to the application event mechanism; listeners may not have started yet.

**Omitting the transaction phase.** Consumers assume data is committed while the listener actually runs pre-commit.

**Calling async "instant".** Executors have queues and scheduling delays.

**Using one latency for every listener.** Each listener has different dependencies and SLOs.

**Confusing publication complete with business process complete.** The registry tracks listener publications, not the entire saga or downstream systems.

**Using timestamps as ordering.** Clock skew and retries can cause events to arrive out of order.

**Omitting retry details.** A listener may complete only after multiple attempts and backoff waits.

**Not describing late events.** Listeners can still execute after a caller request or test times out.

**Promising hard real-time without guarantees.** An average latency number is not an SLA.

## 20. Timing documentation checklist

- [ ] The business trigger creating the event is clearly described.
- [ ] The publish point and transaction boundary are accurately documented.
- [ ] Publish, listener start, and listener completion are distinguished.
- [ ] Synchronous, `AFTER_COMMIT`, or async listener modes are stated explicitly.
- [ ] Executors or scheduling mechanisms affecting timing are noted.
- [ ] Completion conditions for each listener are defined.
- [ ] Listener completion is distinguished from downstream/business completion.
- [ ] Ordering guarantees and aggregate sequence/version are specified.
- [ ] Retries, backoff, redelivery, and DLQ handling are documented.
- [ ] `occurredAt`, `publishedAt`, and processing timestamps are distinguished.
- [ ] Timestamps use UTC; durations use a monotonic clock where appropriate.
- [ ] SLOs/latencies are grounded in measurements rather than arbitrary promises.
- [ ] Read visibility and read-after-write behavior are described.
- [ ] Commit/rollback, async, timeout, and late-event tests exist.
- [ ] Event IDs/correlation IDs are defined for tracing.

## 21. Principles for describing timing

Timing documentation must clarify where in the transaction an event is published, by which mechanism listeners start, when listeners complete, and when data becomes readable. With Spring Modulith, distinguish synchronous listeners, `@TransactionalEventListener`, `@ApplicationModuleListener`, the Event Publication Registry, and externalization; each component has its own timing boundary.

Use timestamps with clear semantics, do not infer ordering from clocks, and do not promise latencies without an SLO or enforcing mechanism. When timing contracts are written per listener—including retries, ordering, visibility, and failure behavior—producers, consumers, testers, and operators can coordinate accurately in an asynchronous event system.
