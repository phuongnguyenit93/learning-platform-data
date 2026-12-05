# Synchronization lag

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help modules communicate through events to reduce coupling and protect business boundaries. When one module publishes an event and another module processes it later, data in the two places may temporarily differ. The time elapsed from when the business fact is recorded until consumers finish updating their own data is called **synchronization lag**.

This lag is a natural characteristic of asynchronous and eventual consistency architectures. It becomes a problem when it exceeds what the business tolerates, goes unobserved, or causes users to misinterpret state. A sound design must determine which data can temporarily be stale, bound acceptable lag, measure latency at each stage, and provide recovery when consumers are slow or fail.

## 1. What is synchronization lag?

Suppose a customer places an order. The Orders module commits the order status as CONFIRMED and publishes OrderConfirmed. The Inventory module receives the event to update reservation demand; the Analytics module updates reports; the Notification module sends a notification. These modules do not necessarily update their data in the same transaction or at the same time.

In the interval between updates, the system may observe different states:

- Orders already shows the order as CONFIRMED.
- Inventory has not yet received the event, so it does not yet show the reservation.
- Analytics still computes metrics from before the order was confirmed.
- Notification has not yet sent the notification to the customer.

Synchronization lag is the time a change takes to propagate to a specific read target or consumer. There is no single number for the entire system; each projection, listener, or downstream has its own lag.

You can distinguish these milestones:

| Milestone | Meaning |
|---|---|
| occurredAt | Time when the business fact occurred |
| committedAt | Time when the data-owning transaction committed |
| publishedAt | Time when the event entered the delivery mechanism |
| receivedAt | Time when the consumer received the event |
| processedAt | Time when the consumer completed the update |
| visibleAt | Time when the new data can be queried from the read target |

A consumer's end-to-end lag can be measured from committedAt to visibleAt. To measure waiting time before the consumer receives the event separately, use receivedAt minus publishedAt. Consumer processing time is processedAt minus receivedAt. Agree on metric definitions so teams do not compare incompatible intervals.

Timestamps across machines can skew. When calculating latency across systems, synchronize clocks and monitor clock skew; for queues, the age of the oldest message and elapsed times within a single process are often more reliable than subtracting two unsynchronized timestamps.

## 2. Why does lag occur?

An event may pass through multiple stages before target data is updated. Each stage adds waiting time and potential failure points.

Common causes include:

- Listeners run asynchronously and start only after the business transaction commits.
- Executors or brokers build up backlog because event emission outpaces processing speed.
- Consumers process slowly due to database queries, locks, API calls, or large payloads.
- Retries and backoff delay failed events so they are processed later.
- Networks, brokers, or databases experience temporary disconnections.
- Consumers scale to zero, restart, or deploy new versions.
- A hot partition or aggregate causes other events to wait behind it.
- Projections require multi-step aggregation before data becomes queryable.
- Target systems enforce API quotas or rate limits.

Lag is not necessarily a bug. An analytical report updating every few minutes may suit business needs completely. Conversely, inaccurate inventory displayed while users place orders can cause overselling and requires tighter control.

## 3. Distinguishing strong consistency and eventual consistency

**Strong consistency** requires reads after a write to observe the committed outcome under system semantics. Within a single database and transaction boundary, this is usually the right choice for rules requiring immediate decisions, such as checking stock availability before confirming a reservation.

**Eventual consistency** allows replicas or projections to update at different times, yet if no further failures occur and events succeed, they converge to the same state. This is the common model when using application events to synchronize across modules or services.

Do not try to make every piece of data strongly consistent. Mandatory synchronous coordination across many services increases latency, reduces fault tolerance, and creates runtime coupling. Instead, classify by business requirement:

| Data category | Typical consistency level | Reason |
|---|---|---|
| Spendable balance | Strong within owning boundary | Prevent spending beyond balance |
| Inventory reservation | Strong within Inventory module | Prevent reserving the same unit multiple times |
| Displayed order status | Can be eventual with clear in-progress state | UI can update when the event arrives |
| Analytics dashboard | Eventual with stated lag | Users accept near-real-time data |
| Email/notifications | Asynchronous | No need to block the ordering transaction |
| Search index | Eventual | Can be rebuilt from the primary data source |

The domain-owning data source must be where business rules are decided. Projections or read models can lag and should not become the final decision source for operations requiring immediate correctness.

## 4. Setting a lag budget based on business needs

No single latency threshold fits every event. Define a **staleness budget** per consumer: how stale target data is allowed to be before impacting users or business outcomes.

Illustrative example:

| Flow | Hypothetical lag budget | When threshold is exceeded |
|---|---:|---|
| Order status update in tracking screen | 2 seconds | Show updating indicator and alert if prolonged |
| Search index update | 30 seconds | Allow delayed search indexing, monitor backlog |
| Operations dashboard | 2 minutes | Display data refresh timestamp |
| Aggregated analytics report | 15 minutes | Mark data as incomplete for the period |
| Confirmation email delivery | 1 minute | Retry and alert if notifications are stuck |

These are illustrative numbers, not Spring Modulith defaults. Actual budgets must be agreed with business owners and measured on production workloads.

Define at least three thresholds:

- **Target:** normal desired lag level.
- **Warning:** threshold requiring investigation because SLO breach is at risk.
- **Critical:** threshold violating the SLO or risking incorrect business decisions.

Do not set thresholds on average latency alone. p95, p99, and oldest event age typically capture poor experience and sustained backlogs much better.

## 5. Measuring lag at each stage

An end-to-end metric tells you how long users wait, but not where slowness originates. Measure each stage separately:

1. Transaction commit to publication recorded.
2. Publication recorded to listener execution start.
3. Listener start to processing completion.
4. Adapter sending message to broker acknowledgement.
5. Broker receipt to consumer receipt.
6. Consumer receipt to projection commit.
7. Projection commit to data becoming readable from the query path.

Each event should carry appropriate tracing metadata such as eventId, correlationId, causationId, eventType, and occurredAt. Consumers can log or record receivedAt and processedAt in metrics. There is no need to log full payloads.

Useful metrics:

| Metric | Purpose |
|---|---|
| Event publish rate | Measure rate of event emission |
| Event processing rate | Measure rate of consumer completion |
| Publication backlog | Number of incomplete publications |
| Oldest publication age | Age of the oldest pending publication |
| Consumer lag | Consumer delay relative to the message source |
| Processing latency p50/p95/p99 | Distribution of processing duration |
| Retry count/rate | Detect failures and repeated processing |
| Projection freshness | Timestamp when target data was last updated |
| Failed/dead-letter count | Messages that cannot be processed automatically |

For continuously updated projections, you can store lastProcessedAt or a watermark per consumer. The watermark should represent up to which event/sequence has been processed; storing only a timestamp may be insufficient if events arrive out of order or clocks skew.

## 6. Publication Registry and listener lag in Spring Modulith

Spring Modulith provides the Event Publication Registry to track delivery of application events to listeners. The registry records publications and processing status so the application can observe incomplete publications and recover them according to the configured store.

When a listener processes slowly or fails, the publication can remain incomplete. This is an important signal for measuring lag within the application boundary.

Distinguish clearly:

- Event Publication Registry tracks publications to application listeners.
- Executor queue holds asynchronous tasks waiting to run.
- Broker queue holds messages for external consumers.
- Projection store holds updated read data.

A publication is marked complete when the corresponding listener finishes according to registry mechanics; that does not mean every projection, broker consumer, or external system is synchronized. Measure each boundary separately.

When using an after-commit listener, the event is processed only after the business transaction commits. This avoids having listeners react to uncommitted changes. However, a standard after-commit listener does not automatically guarantee durable storage across all process crash scenarios. When publication recovery after restart is required, configure the publication registry and persistence suited to the Spring Modulith version in use.

Example listener handling an event after commit:

~~~java
@Component
class OrderProjectionListener {

    private final OrderProjectionRepository projections;

    OrderProjectionListener(OrderProjectionRepository projections) {
        this.projections = projections;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        projections.markConfirmed(
            event.orderId(),
            event.occurredAt()
        );
    }
}
~~~

This example illustrates when a listener runs after transaction commit. If the listener needs to run asynchronously, configure async execution and an appropriate transaction for the projection update. Do not assume an exception from an after-commit listener can roll back the already-completed business transaction.

## 7. Preventing lost publications between commit and processing

A major risk is that the business transaction commits, but the process stops before the event is handled. If you rely solely on an in-memory after-commit callback, the event may never be processed after a process restart.

With Spring Modulith, the Event Publication Registry is designed to record publications aligned with transaction boundaries and track listener state. Use a supported persistence implementation and verify the registry participates in the same transaction manager as the business data when atomicity is required.

For messages sent to a broker or external system, the transactional outbox is a common option: write the business change and an outbox record in the same transaction, then have a relay send the message. Outbox avoids dual writes between database and broker. Because the relay may resend when unsure whether the broker received a message, consumers still require idempotency.

Do not confuse the publication registry with a broker-integrated outbox. The registry tracks application event publications to listeners; an outbox is a pattern for persisting intent to emit messages over a transport. Both mechanisms may coexist in the same architecture while protecting different stages.

## 8. Handling read-after-write in UIs and APIs

A common source of confusion occurs when a user writes data successfully, yet immediately reads a projection and sees old values. For instance, the user confirms an order, the API returns success, but the list view still shows PENDING because the read model has not received the event yet.

Several approaches handle this:

**Return state from the owning source.** After a command succeeds, the API can return the committed state from the owning module instead of reading immediately from an eventual projection.

**Display an updating status.** The UI indicates the order is confirmed and related data is synchronizing. It can also show the last-updated timestamp.

**Read-your-writes.** Attach the change's version or sequence to the response. When the client reads back, the query path can wait for the projection to reach at least that version within a bounded window; if not yet reached, return a pending status or use an appropriate read source.

**Read from primary when needed.** For critical operations, queries can read from the owning data source instead of a lagging read replica or projection.

**Polling or push updates.** Clients can poll by order ID or receive updates via WebSocket/SSE. Rate-limit polling and enforce timeouts to avoid unnecessary load.

Do not return a "completed" status if the system has only accepted the request. Distinguish request accepted, business committed, and downstream projection synchronized.

## 9. Read models and CQRS

In CQRS, the write model owns business rules and handles commands; the read model is updated from events to optimize queries. Read models are typically eventually consistent because they update asynchronously.

Each projection should define:

- The event source and event types it consumes.
- Projection and consumer identifiers.
- Event application rules and duplicate handling.
- Version or sequence to detect stale or out-of-order events.
- Watermark or lastProcessedPosition.
- Lag budget and how freshness is displayed.
- Rebuild or replay procedure if the projection becomes corrupted.

If a projection updates via accumulation, duplicate events can double-count values. Use processed event IDs or per-aggregate versions to guard updates. With snapshot events, you can apply only newer versions; with delta events, ensure intermediate sequences are not skipped.

A projection can recover by replaying events from durable storage or reconstructing from authoritative data. Verify whether event retention is long enough to rebuild; the publication registry is not by default an unbounded event history store.

## 10. Event ordering and per-aggregate lag

Synchronization lag becomes harder to handle when events arrive out of order. For instance, OrderShipped reaches a consumer before OrderConfirmed due to retries, multiple consumers, or multiple partitions. If a projection blindly applies the newer event and later receives the older one, data can regress.

Control techniques:

- Attach a monotonically increasing sequence/version per aggregate.
- Apply events in order within an aggregate scope when business rules require it.
- Ignore events with version less than or equal to the applied version when semantics permit.
- Detect sequence gaps and wait, retry, or reconcile.
- Do not rely solely on timestamps to infer order.
- Limit serialization scope so overall system throughput is not degraded.

Not all events need global ordering. Usually ordering is only needed per orderId, accountId, or relevant aggregate ID. This enables parallel processing across distinct aggregates.

## 11. Retries, backoff, and backlog

When a consumer fails, retries can extend synchronization time. Immediate retries can create hot loops, adding load to a struggling database or service.

Retry policies should classify errors:

- Transient errors such as timeouts, connection drops, or rate limits: retry with exponential backoff and jitter.
- Invalid data or schema errors: quarantine for investigation rather than retrying endlessly.
- Unrecoverable business errors: emit a failure outcome event or route to manual handling.
- Configuration/permission errors: alert clearly and avoid aggressive retries.

Monitor backlog alongside oldest event age. A large backlog that is shrinking may be less severe than a small backlog whose oldest event keeps aging. When downstream recovers, rate-limit replay to avoid sudden load spikes.

Consumers must be idempotent because an event may be redelivered after succeeding if the acknowledgement was lost. For database updates, record the processed event ID with a unique constraint in the same transaction as the projection update. For external APIs, use an idempotency key if the service supports it.

## 12. Reconciliation and repair when data fails to converge

Retries do not solve every problem. An event might be lost due to an old configuration error, a projection might have a bug, or data might have been edited manually. A reconciliation process is needed to compare the authoritative source against read models and detect discrepancies.

A reconciliation workflow can:

1. Select the dataset or time range to inspect.
2. Read state from the authoritative source.
3. Read the corresponding projection.
4. Compare by business ID and version.
5. Classify discrepancies: slow projection, missing event, duplicate processing, or faulty projection logic.
6. Repair via controlled replay, rebuild, or repair commands.
7. Audit the number of repaired records and outcomes.

Do not edit domain source data directly to match a projection just so the two places look identical. The owning domain source defines truth; the projection is rebuilt or updated according to defined rules.

If events must be replayed, verify event IDs, sequences, schema versions, retention, and side effects. Replaying projections must not re-send emails, recharge payments, or trigger unintended external actions. Separate projection handlers from side effects or use a safe replay mode.

## 13. When to wait for synchronization and when not to?

Do not force every request to wait for all listeners to complete. Doing so increases latency and ties request availability to every consumer.

Wait only when the synchronized result is a prerequisite for the next business decision. For example, confirming a reservation needs to know whether Inventory accepted it. For emails, analytics, or search indexes, asynchronous processing is usually fine.

You can use a decision table:

| Question | Approach |
|---|---|
| Does the consumer outcome determine whether the command may succeed? | Consider synchronous communication or a workflow with explicit feedback |
| Does the consumer only update display data? | Accept eventual consistency with a freshness indicator |
| Does the consumer call a slow external service? | Do not hold the request thread; use async with progress status |
| Must the user read newly written data immediately? | Use read-your-writes or read from the owning source |
| Does the event trigger non-repeatable side effects? | Require idempotency and processing tracking |

If an immediate response is needed while work finishes later, the API can return 202 Accepted with a process ID or resource status URL. The client checks progress afterward. Do not return 200 with a "completed" message when work was merely queued.

## 14. Example order synchronization flow

Suppose Orders owns order state. After the order-confirmation transaction commits, OrderConfirmed is recorded. Inventory updates reservations, Search updates its index, and Analytics updates metrics.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Orders
    participant R as Publication Registry
    participant I as Inventory
    participant S as Search Projection
    participant A as Analytics

    C->>O: Confirm order
    O->>O: Commit CONFIRMED
    O->>R: Record OrderConfirmed publication
    O-->>C: CONFIRMED + version
    R->>I: Deliver event
    R->>S: Deliver event
    R->>A: Deliver event
    I->>I: Update reservation
    S->>S: Update search index
    A->>A: Update report
~~~

The client receives status from Orders right after commit. Projections update afterward. If Search is slow, the search screen may not show the new order yet; the order detail screen can still read status from Orders or display synchronization status.

Lag for Inventory, Search, and Analytics should be measured separately. Never mark the entire synchronization pipeline complete just because one listener finished.

## 15. Testing lag and consistency

Tests must verify both correctness and convergence time. A test checking only that a listener was invoked is not enough to catch backlogs, retries, or version regressions in projections.

Scenarios to test:

- Events are processed promptly after commit under normal conditions.
- Consumers run slower than event emission rate.
- Consumers pause temporarily and then drain backlog.
- Listener fails and the publication is retried.
- Application restarts while incomplete publications remain.
- Event is redelivered after the consumer already committed.
- Events arrive out of order or with missing sequences.
- Projection rebuilds from historical events.
- Clock skew affecting latency metrics.
- API reads right after write before the projection updates.
- Reconciliation detects and repairs projection drift.

Measure p50, p95, p99, oldest event age, backlog, and convergence time. Test under both normal and peak load. SLOs should be evaluated per consumer rather than lumping flows with different requirements together.

## 16. Synchronization lag design checklist

- [ ] Identified the authoritative data owner for each domain.
- [ ] Classified data requiring strong vs. eventual consistency.
- [ ] Defined staleness budgets, targets, and alert thresholds per consumer.
- [ ] Measured latency from commit to target data readability.
- [ ] Included appropriate eventId, correlationId, and timing metadata.
- [ ] Configured durable Publication Registry persistence when recovery is needed.
- [ ] Used outbox for broker message intent when atomic write is required.
- [ ] Implemented idempotency and version/sequence rules in projections.
- [ ] Provided read-after-write handling in APIs and UIs.
- [ ] Configured retries with backoff, jitter, and limits.
- [ ] Added metrics for backlog, oldest event age, and projection freshness.
- [ ] Built reconciliation or rebuild processes for drifted projections.
- [ ] Ensured replay does not repeat unintended side effects.
- [ ] Tested slow consumers, restarts, redeliveries, and out-of-order events.
- [ ] Set alerts and runbooks for lag budget breaches.

## 17. Operational principles

Synchronization lag should be treated as a contractual property of each event flow. Decide which data may be stale, for how long, and how users will see that state. Measure elapsed time from transaction commit until target data is genuinely readable, while monitoring backlog, retries, and oldest event age.

In Spring Modulith, application events and the Event Publication Registry support inter-module communication and publication tracking. For asynchronous read systems, projections require idempotency, versioning, rebuild capability, and reconciliation. When lag budgets, observability, and recovery are cleanly designed, a system can embrace eventual consistency while maintaining a reliable user experience and trustworthy business rules.
