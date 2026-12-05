# Choosing Synchronous vs. Asynchronous

When a Spring Modulith module publishes an application event, listeners can process it immediately on the calling thread or asynchronously later. Which approach you choose directly affects response latency, transaction boundaries, consistency guarantees, recoverability, and production operations.

There is no single right mode for every event. If the caller needs another module's result immediately to decide what to do next, a service call with a return value is usually better suited than an event. If a module is only announcing that a business occurrence happened and other modules can finish their work later, asynchronous events generally reduce temporal coupling and isolate failures better. In certain cases where an immediate reaction within the transaction is needed, a synchronous listener can be a reasonable choice.

This article presents a per-listener decision approach, explains the semantics of synchronous listeners, transactional event listeners, and `@ApplicationModuleListener`, and walks through evaluating latency, consistency, failures, ordering, capacity, and testing.

## 1. Distinguish synchronous and asynchronous

**Synchronous** means the listener is invoked on the same execution thread as the code publishing the event. `publishEvent()` returns only after synchronous listeners finish running, or after a listener throws an exception that fails the calling flow.

**Asynchronous** means the listener executes on a different thread/executor or is delivered through a broker. The publishing thread does not wait for the listener to finish. Processing outcomes arrive later and must be observed, retried, or error-handled through separate mechanisms.

With Spring Modulith, distinguish three common approaches:

| Registration style | Execution timing | Thread | Relationship with transaction |
|---|---|---|---|
| `@EventListener` | Immediately when the event is published | Same thread by default | Can participate in the current transaction if invoked within it |
| `@TransactionalEventListener` | By transaction phase; default `AFTER_COMMIT` | Same thread by default at the corresponding phase | Bound to the transaction that published the event |
| `@ApplicationModuleListener` | After commit | Asynchronous | Runs in a new transaction per annotation configuration |

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for cross-module listeners. It combines asynchronous execution, a transactional event listener, and a dedicated transaction for the listener. Check the API of the exact Spring Modulith version your project uses when configuring or upgrading.

One critical point: `AFTER_COMMIT` does not mean asynchronous. `@TransactionalEventListener` runs after commit by default, yet can still run synchronously on the thread completing the transaction. Conversely, `@Async` does not automatically mean the event is processed only after the source transaction commits.

## 2. Decide based on what the caller needs

The first question is not whether the system can run async, but what the caller needs to know before returning a result.

| Need | Appropriate direction |
|---|---|
| Immediate result needed to decide or return a response | Call an application service directly and get the result |
| Data changes needed in the same current transaction | Call a service in the transaction or use suitable synchronous handling |
| Only need to announce that an event happened | Publish an event; choose sync/async per listener requirements |
| Work can finish after the response | Async listener |
| Slow work that can be retried independently | Async listener with appropriate registry/persistence |
| Listener errors must not fail the initial request | Async, with monitoring and recovery mechanisms |
| Need confirmation that multiple systems finished processing | Stateful workflow, saga/process manager, or status query API |

For example, when placing an order, the API needs to know whether the order was validly created. Persisting the order and validating mandatory rules must complete before returning the response. However, sending an email, updating analytics, or syncing a read model can finish afterward.

If the caller needs a return value from the Inventory module to decide whether to accept the order, a fire-and-forget event cannot meet that need. Call the appropriate API/service or design an asynchronous process with a pending state and explicit outcome.

## 3. Use synchronous when the result is needed immediately

Synchronous listeners fit when processing is short, has predictable cost, and the outcome belongs in the same decision flow.

Cases to consider:

- Updating a slice of data required before the transaction commits.
- Performing a very lightweight internal reaction with no network dependency.
- Local validation or calculation that must finish before the publisher proceeds.
- Enforcing an invariant within the same transaction boundary, if the event and transaction design genuinely guarantee it.

Example of a synchronous listener:

~~~java
@Component
class UpdateOrderSummaryOnOrderPlaced {

    private final OrderSummaryRepository summaries;

    UpdateOrderSummaryOnOrderPlaced(
            OrderSummaryRepository summaries
    ) {
        this.summaries = summaries;
    }

    @EventListener
    void on(OrderPlaced event) {
        summaries.createInitialSummary(event.orderId());
    }
}
~~~

If the event is published inside a transaction and the repository participates in the same transaction manager, this operation can commit or roll back with the source transaction. That must be verified against the actual transaction configuration; using a listener annotation alone does not guarantee atomicity across arbitrary datasources or transaction managers.

Synchronous execution also fits when a listener error must fail the source operation. For example, if an internal validation step is mandatory for accepting the business action, throwing an exception can cause the source transaction to roll back.

However, if this is actually a request for a result from another module, calling a service directly usually expresses intent more clearly than publishing an event and waiting for a listener to mutate a shared variable.

## 4. The cost of synchronous listeners

Every synchronous listener lengthens the publishing call path. If an event has four listeners taking 30 ms, 50 ms, 100 ms, and 200 ms respectively, waiting time can increase by at least around 380 ms, before counting overhead and database access.

Risks include:

- API responses slow down by the sum of listener durations.
- Transactions hold connections and locks longer.
- One slow listener forces subsequent listeners to wait.
- Listener exceptions can propagate back to the publisher.
- Unavailable external dependencies can fail the request.
- Rising load in one module directly impacts the module publishing the event.

Do not make HTTP calls, send emails, or wait for broker confirmations inside a long synchronous transaction unless the business explicitly requires it. A transaction holding locks while waiting on the network can increase contention and trigger cascading timeouts.

If there are multiple synchronous listeners, clearly identify which listeners are mandatory parts of the use case and which are side effects that can run later. Do not turn every subscriber into part of the critical path simply because Spring's default event multicaster runs synchronously.

## 5. Choose asynchronous when work can complete later

Async fits when the publisher only needs to announce the occurrence and does not need to wait for each listener to finish.

Common cases:

- Sending emails, push notifications, or webhooks.
- Updating projections/read models.
- Recording auxiliary analytics or audit entries.
- Syncing data to another system.
- Generating documents or processing files.
- Running downstream steps with variable processing times.
- Executing work that can be retried independently.

Example listener in Spring Modulith style:

~~~java
@Component
class SendOrderConfirmation {

    private final EmailService emailService;

    SendOrderConfirmation(EmailService emailService) {
        this.emailService = emailService;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        emailService.sendOrderConfirmation(event.orderId());
    }
}
~~~

The publisher does not wait for the email to be sent. The listener triggers after the source transaction commits and runs in its own transaction according to `@ApplicationModuleListener` semantics.

Async decouples processing time across modules, but it does not make the work disappear. The system still needs capacity, backpressure, retries, idempotency, timeouts, observability, and policies for failed messages.

## 6. Transaction phases and consistency

Choosing sync/async must go hand in hand with asking when the event is emitted.

### 6.1. `@EventListener`

`@EventListener` is invoked immediately when `publishEvent()` runs. If the publisher is inside a transaction, a synchronous listener can participate in the current transaction flow when operations share the same transaction resource and compatible propagation.

If the listener throws an exception, the exception can propagate to the publisher and roll back the source transaction. This behavior is necessary in some cases, but can be undesirable for auxiliary side effects.

### 6.2. `@TransactionalEventListener`

`@TransactionalEventListener` binds execution to a transaction phase. The default is `AFTER_COMMIT`; you can choose phases such as `BEFORE_COMMIT`, `AFTER_ROLLBACK`, or `AFTER_COMPLETION` as appropriate.

~~~java
@Component
class AuditOrderPlacement {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        // Record the action after the source transaction commits
    }
}
~~~

An `AFTER_COMMIT` listener still runs synchronously by default unless combined with an async mechanism. Because the transaction has already committed, an exception in the listener cannot roll back the source data. If the listener needs to write new data, configure an appropriate separate transaction; do not assume post-commit writes will commit with the old transaction.

If an event is published outside a transaction, a transactional listener normally does not run unless `fallbackExecution` is enabled. Only enable fallback when handling events without a transaction is permitted by the business.

### 6.3. `@ApplicationModuleListener`

`@ApplicationModuleListener` is designed for cross-module event communication using async execution and a separate transaction. Events are handled after commit; the listener gets an independent transaction to perform the receiving module's work.

~~~java
@Component
class UpdateInventoryOnOrderPlaced {

    private final InventoryService inventory;

    UpdateInventoryOnOrderPlaced(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserve(event.orderId());
    }
}
~~~

If the listener fails, the listener's separate transaction can roll back. With a durably configured Event Publication Registry, incomplete publications can be observed and resubmitted using the API of the Spring Modulith version in use.

Do not treat the registry as an exactly-once guarantee. A listener might perform a side effect and then fail before the publication is marked complete; on resubmission, the side effect can be invoked again. Design listeners to be idempotent.

## 7. Consistency and user experience

Async typically introduces eventual consistency: the emitting module's data has committed, while projections or receiving modules have not yet updated immediately.

This must be reflected in API contracts and the user interface.

Example:

- The API returns `201 Created` when the order is created.
- The response includes `orderId` and status `PROCESSING` or `PENDING_FULFILLMENT`.
- Inventory and Shipping process afterward.
- The client polls order status or receives a notification when complete.

Do not return status `COMPLETED` just because an event was published. Publishing an event starts delegation; the completed status should only be recorded once the final business step confirms success.

If the user needs an immediate outcome, consider a synchronous service call for the decision part and async events for auxiliary side effects. A single use case can combine both approaches rather than picking a single mode for every event.

## 8. Reliability and recoverability

Async creates a time window between source commit and listener execution. That window must be managed.

With Spring Modulith, the Event Publication Registry tracks publications to transactional listeners. With an appropriate persistence implementation, the application can locate incomplete publications and resubmit them after fixing the root cause.

Determine:

- Which persistence backend is the registry using, and has the schema been deployed?
- Which publications are tracked, and what is the retention policy?
- How are listener failures or stuck publications detected?
- Who is authorized to resubmit, and using which tool/runbook?
- Is the listener idempotent when receiving the event again?
- Which exceptions should be retried, and which require quarantine?

If events must go to a broker, an internal registry does not automatically replace a transactional outbox, publisher confirms, or broker acknowledgements. Choose a delivery guarantee mechanism matched to the transport boundary.

For critical side effects, do not use async fire-and-forget without persistence or monitoring. If the process stops after commit but before the listener executes, a durable mechanism is needed so work is not lost.

## 9. Ordering and concurrency

Synchronous listeners on the same thread usually follow a deterministic invocation order based on listener configuration and `@Order`, though you should not rely on incidental order if the business requires a strict sequence. Use `@Order` when listener order is genuinely part of the contract and tested.

Async listeners can run concurrently or complete in an order different from publication order. Multiple events for the same aggregate can be processed in parallel if the executor allows it.

If ordering is mandatory:

- Include `aggregateId` and `aggregateVersion`/sequence in the event.
- Partition by aggregate key when using a broker that supports per-partition ordering.
- Use optimistic locking or a mechanism to serialize projection updates.
- Detect sequence gaps and have a wait/reconcile procedure.
- Do not assume a single executor thread is a durable ordering solution when scaling across multiple instances.

You can process concurrently across independent aggregates while serializing within the same aggregate. Choose concurrency levels according to business invariants, not solely for maximum throughput.

## 10. Latency, throughput, and backpressure

Async is not automatically faster. It moves processing time off the request thread, while total work and database load remain.

When evaluating capacity, measure:

- Event arrival rate.
- Listener completion rate.
- Processing latency P50/P95/P99.
- Incomplete publication count and oldest age.
- Executor active threads, queue depth, and task rejections.
- Database connection pool, CPU, I/O, and lock waits.
- Retry, redelivery, and DLQ rates.

If the arrival rate consistently exceeds the completion rate, backlog grows. Adding threads can overload the database or external APIs. Use bounded queues, concurrency limits, rate limits, and appropriate backpressure.

For synchronous paths, limit critical path length and avoid non-essential work before returning the response. For async paths, define completion SLAs and alert when publication age exceeds thresholds.

## 11. Failure semantics and exception handling

Synchronous and async modes have different failure behaviors.

| Scenario | Synchronous | Asynchronous |
|---|---|---|
| Listener throws exception before commit | Can propagate to publisher and roll back the transaction | Does not propagate to the already-returned request; listener transaction can roll back |
| External dependency timeout | Can prolong the request/transaction | Increases retries/backlog; requires timeout and retry policies |
| Process terminates | Uncommitted work can roll back with the transaction | Requires durable registry/outbox/broker to recover |
| Retries | Usually controlled by caller/use case | Driven by registry, listener retry, or broker policy |
| Observability | Logs on the request path | Requires backlog, publication age, and listener outcome metrics |

Do not catch and swallow exceptions in a synchronous listener if doing so misleads the publisher into thinking everything succeeded. Likewise, in async mode, do not catch and return normally when side effects did not complete; the framework may consider the listener successful and mark the publication complete.

Classify transient errors vs. permanent errors. Database timeouts can be retried; unsupported payload schemas generally require quarantine or consumer updates rather than infinite retries.

## 12. Do not use events to replace calls needing a result

Events describe an occurrence that happened; commands request an action; queries request data. These three communication types should not be mixed up.

Unsuitable examples:

- Publishing CheckCreditLimit and waiting for a listener to update a shared variable.
- Publishing FindCustomerAddress and waiting for a reply event in the same request.
- Using an async event for a step whose outcome must be known before committing the order.

If the caller needs an immediate result, call an application service/query API and receive a clear return value. If a process has multiple steps and may be long-running, use a saga/process manager with durable state and queryable status.

Events fit better when a module announces OrderPlaced, PaymentCaptured, or InventoryReserved so other modules can react independently.

## 13. Combining sync and async in the same event flow

A single event can have multiple listeners with different requirements. For example, after an Order is created:

- A lightweight synchronous listener updates required data in the same transaction if an invariant demands it.
- An `AFTER_COMMIT` transactional listener records auxiliary audit data.
- An asynchronous `@ApplicationModuleListener` asks Inventory to process.
- An outbox adapter sends an integration event to a broker.

Each listener needs a clear justification for its execution mode. Avoid putting all listeners on the same mode purely for configuration convenience.

~~~text
Order service
    |
    | publish OrderPlaced within transaction
    |
    +--> synchronous listener
    |      updates mandatory data
    |
    +--> AFTER_COMMIT listener
    |      records post-commit entry
    |
    +--> @ApplicationModuleListener
    |      async, separate transaction
    |
    +--> outbox adapter
           sends integration message durably
~~~

The diagram illustrates architectural choices, not that every application needs all four branches. Keep only the branches that meet defined business and reliability requirements.

## 14. Decision example for an order placement use case

Suppose an order placement use case needs to validate inputs, create an Order, and then execute fulfillment.

| Task | Choice | Reason |
|---|---|---|
| Validate command and Order creation rules | Synchronous in use case | Must decide before returning response |
| Persist Order | Synchronous in transaction | Primary outcome of the request |
| Compute mandatory data to accept the order | Synchronous or direct service call | Immediate result needed |
| Send confirmation email | Async | Can be sent later and retried independently |
| Update read model | Async if eventual consistency is accepted | No need to block the request waiting for projection |
| Reserve inventory | Depends on business rules; often async if separate stateful process | May need retries/compensation without holding Order transaction |
| Send event to partner system | Outbox/async transport | Needs durable delivery and confirmation tracking |
| Return fulfillment status | Status query or notification | Outcome arrives after downstream finishes |

If the system requires rejecting orders when inventory cannot be reserved, there are two distinct directions: call Inventory synchronously for an immediate decision, or accept the Order in a pending state and run an asynchronous saga. Do not use async and still return a response as if reservation had already succeeded.

## 15. Testing synchronous and asynchronous listeners

Tests must accurately reflect transaction boundaries and execution timing.

### 15.1. Testing synchronous listeners

With `@EventListener`, you can publish an event and assert outcomes immediately after `publishEvent()` returns, provided the listener genuinely executes synchronously with no other async mechanism.

Verify:

- The listener is called once as expected.
- Side effects participate in the transaction as designed.
- Whether exceptions propagate back to the publisher.
- Whether rollback undoes same-transaction side effects.
- Listener ordering if ordering is a mandatory contract.

### 15.2. Testing transactional listeners

With `@TransactionalEventListener`, establish a real transaction and verify the corresponding phase. Test methods with default rollback behavior may not trigger `AFTER_COMMIT` as expected.

Use real transaction commits in tests or appropriate transaction control utilities. Test both rollback scenarios and publishing outside a transaction if the application supports fallback execution.

### 15.3. Testing async listeners

With `@ApplicationModuleListener`, do not assert immediately after the publisher returns. Use Spring Modulith's `Scenario`, Awaitility, or a latch with timeout to wait for the resulting event/state.

Verify:

- The listener is invoked after commit.
- The listener uses a separate transaction as configured.
- Listener exceptions leave publications incomplete when a durable registry is configured.
- Resubmission after fixing the error works.
- Duplicates do not produce repeated side effects.
- Context/MDC is propagated and cleaned up properly if logs require correlation IDs.

Do not use fixed `Thread.sleep()`. Tests should await the actual condition with a bounded timeout.

## 16. Decision process

When designing a listener, answer in order:

1. Does the caller need the listener's result before returning a response?
2. Must the side effect commit in the same source transaction?
3. If the listener fails, must the source business operation fail?
4. Can the work finish later, and do users accept a pending state?
5. Can the listener retry independently and remain idempotent?
6. Is per-aggregate ordering required?
7. Is appropriate registry/outbox/broker persistence in place?
8. Can downstream capacity keep up with the arrival rate?
9. Are metrics, alerts, and a runbook defined for the listener?
10. Do tests verify the exact transaction phase and failure semantics?

After answering, document the decision per listener: mode, transaction phase, timeout, retry policy, idempotency key, ordering requirement, SLA, and owner.

## 17. Common design mistakes

**Choosing async just to make requests faster.** If the caller still needs the result, pending states must be explicitly designed or a direct service call is needed.

**Making every listener synchronous.** The critical path lengthens and one slow listener impacts all modules.

**Confusing `AFTER_COMMIT` with async.** Transaction phase and execution thread are two distinct concepts.

**Using `@Async` without thinking about transactions.** Another thread does not automatically inherit the source transaction. Choose transactional listeners and separate transactions when appropriate.

**Fire-and-forget for critical side effects.** The process can terminate and work will not recover without persistence.

**Not making listeners idempotent.** Resubmission or redelivery can repeat side effects.

**Increasing concurrency without measuring downstream.** The database or external APIs may become the new bottleneck.

**Assuming async preserves order.** Events for the same aggregate can finish out of order without sequences/serialization.

**Using events for request-response.** The caller ends up waiting for a reply event, creating temporal coupling. Use a service/query API or stateful workflow.

**No SLA for eventual consistency.** Users do not know when downstream state should settle, and operators have no alert thresholds.

## 18. Checklist before choosing a mode

- [ ] Determined whether the caller needs an immediate result or only needs to announce an event.
- [ ] Distinguished between event, command, and query.
- [ ] Identified the transaction phase and transaction manager.
- [ ] Evaluated the listener's impact on response latency.
- [ ] Defined behavior when the listener throws an exception.
- [ ] Async listeners have suitable durable persistence/registry or transport.
- [ ] Listeners have idempotency and duplicate handling.
- [ ] Ordering and aggregate sequences are protected if required.
- [ ] Timeouts, retries, backpressure, and DLQ/quarantine are configured appropriately.
- [ ] Metrics exist for backlog, processing latency, and oldest publication age.
- [ ] API/UI reflects pending states under eventual consistency.
- [ ] Tests cover commit, rollback, async completion, and failure paths.

## 19. Decision conclusion

Choose synchronous when the work is part of the current decision, needs an immediate result, or must participate in the source transaction. Choose asynchronous when the event announces a fact that happened, the listener can finish later, failure isolation is needed, or independent retries are desired. When a caller needs immediate feedback from another module, use a service/query API instead of turning events into request-response.

In Spring Modulith, `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener` have different semantics for timing, threads, and transactions. The right decision must be made per listener based on consistency, failure handling, ordering, capacity, and SLAs. Good design does not merely make requests fast or run listeners in parallel; it enables modules to collaborate with the exact level of consistency and reliability the business actually requires.
