# Stale reads in applications using application events

A business command may update data successfully, yet a read screen immediately afterward still displays the pre-update state. This phenomenon is commonly called a **stale read**: a query returns data that was valid at an earlier point in time, without yet reflecting the latest change the user just made. In applications using application events, the common cause is that read models are updated asynchronously after the write transaction commits.

In the `SPRING_MODULITH_APPLICATION_EVENTS` module, publishers and listeners decouple modules using business events. This organization can introduce eventual consistency between the write model and the read model. To prevent users from being misled or acting on outdated data, the application must define the consistency level each read flow requires, propagate data version information, and provide an appropriate read strategy when projections have not yet caught up.

## 1. How do stale reads occur?

Suppose a customer confirms an order. The order module updates the status from `PENDING` to `CONFIRMED` in a transaction and publishes `OrderConfirmed`. A listener in the reporting module receives the event and updates the `order_summary` table serving the list page.

The order-update transaction may commit at 10:00:00.010. The listener updating the projection runs tens of milliseconds or a few seconds later. If the browser calls the API to read `order_summary` at 10:00:00.020, the result can still be `PENDING`. The data is not necessarily wrong; it simply has not reflected the latest event yet.

```mermaid
sequenceDiagram
    participant UI as UI
    participant O as Order module
    participant E as Application event
    participant P as Projection listener
    participant R as Read model
    UI->>O: Confirm order
    O->>O: Update status and commit
    O-->>UI: Return CONFIRMED result
    O->>E: Publish OrderConfirmed
    UI->>R: Read order summary immediately after
    R-->>UI: May still return PENDING
    E->>P: Deliver event asynchronously
    P->>R: Update projection
    UI->>R: Read again
    R-->>UI: CONFIRMED
```

The interval between when the source change commits and when the read model reflects that change is called projection lag. Lag can be very brief when the system is healthy, or grow longer when listeners are slow, the database is busy, the broker is disrupted, or events require retries.

The key distinction is that a committed business command transaction does not mean every read model, cache, or external system has finished updating. The API must accurately express the guarantee it can provide.

## 2. Sources of stale data

Stale reads do not occur only in event-driven architectures. Identify the true source of delay to choose the right remedy.

| Source | Mechanism | Common symptoms |
| --- | --- | --- |
| Asynchronous projection | Listener has not processed the event or committed the read model yet | Write model is new, but the projection table is still old |
| Database read replica | Replication has not propagated changes from primary to replica | Reading primary shows new data, reading replica shows old data |
| Cache | Cache TTL has not expired or cache was not invalidated | Database is updated, but API returns old results |
| Concurrent updates | A request reads before another transaction commits | Results depend on transaction timing and ordering |
| Late or out-of-order events | Projection receives an older event after a newer one or misses an event | Some fields are up to date, others are out of sync |
| Client holds stale state | UI has not refetched or is using cached data | API returns new data, but the screen still shows old data |

A single flow can encounter multiple causes at once. For example, a listener updates the projection successfully while a cache was not cleared; in that case the projection database is already updated, yet users still see stale data. Observing each layer separately avoids increasing listener retries when the real issue lies in caching.

## 3. Strong consistency and eventual consistency

An application should choose consistency levels based on business requirements rather than assuming every query must immediately see the latest data.

- **Strong consistency / linearizable read:** after a write operation succeeds, subsequent queries observe that change in a consistent order with other operations. This level typically requires reading from a source with matching guarantees or tight transaction coordination.
- **Read-your-writes:** users see changes they themselves just performed, even if other users may still see an older projection briefly.
- **Monotonic reads:** a user is never served an older version than one they have already seen earlier in the same read flow.
- **Causal consistency:** if one operation occurs after and depends on an earlier operation, the system ensures the earlier outcome is observed before processing the causally dependent outcome.
- **Eventual consistency:** if no new updates occur and events continue to be processed successfully, read models will eventually converge to a state matching the source.

The Event Publication Registry helps track event delivery to listeners, but does not by itself turn an asynchronous projection into strong consistency. Eventual consistency is only a convergence guarantee when the system can keep processing events without persistent data errors and the projection applies changes properly.

## 4. Determining which queries must see fresh data immediately

Not every screen requires the same level of consistency. A summary reporting page may tolerate a few seconds of delay. A payment confirmation or credit-limit check screen may need fresh data immediately to prevent wrong decisions.

Before selecting a technique, answer:

1. Who needs to see the change: the user who just wrote it, all users, or another system?
2. How fresh does the data need to be: immediately after commit, within a few seconds, or before the next processing step?
3. Can the query read from the write model, or must it use a separate projection?
4. If the projection has not caught up, can the UI show a syncing state or must it wait?
5. When a listener fails for an extended period, does the business allow proceeding or must dependent actions be blocked?

For example, an order list page can show the projection with its last-updated timestamp. A detail page right after order confirmation can use the command result or read the write model directly. A subsequent payment operation that must verify status may need to check the authoritative data source rather than relying on a lagging projection.

## 5. Simplest approach: return the command result to the writer

After a business transaction commits successfully, the command handler typically already knows the new state and can return that data to the client. For an operation that just created or updated an aggregate, the response should include the identifier and committed state.

```java
public record ConfirmOrderResult(
        UUID orderId,
        String status,
        long aggregateVersion
) {}
```

```java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public ConfirmOrderResult confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm();

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                order.getVersion()
        ));

        return new ConfirmOrderResult(
                order.getId(),
                order.getStatus().name(),
                order.getVersion()
        );
    }
}
```

The response is sent as successful only after the method's transaction commits under Spring's transaction mechanism. The client can immediately update its view with the returned state without re-reading the asynchronously processed projection.

This approach is especially useful for read-your-writes. It does not guarantee that every other screen or client immediately sees the same state. If a client needs aggregated data from multiple modules, the command response might not contain everything and a follow-up mechanism is needed.

## 6. Using versions to require the read model to catch up

An explicit way to coordinate commands and queries is to attach a monotonically increasing version to source changes. The command returns the committed version; the projection stores the latest version it has applied. When the client reads, it supplies the minimum version it needs to observe.

Example event:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long aggregateVersion
) {}
```

The read model stores the `aggregate_version` column:

```sql
CREATE TABLE order_summary (
    order_id UUID PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

When applying the event, the projector updates only if the version is newer than the stored version and must process events in the proper business order:

```java
@Transactional
public void on(OrderConfirmed event) {
    orderSummaryRepository.applyIfNewer(
            event.orderId(),
            event.aggregateVersion(),
            "CONFIRMED"
    );
}
```

`applyIfNewer` is an illustrative repository operation; the implementation must use a conditional update statement or appropriate locking to prevent race conditions. If the projection depends on intermediate events, merely checking for a greater version is not enough: the projector must ensure required events are not skipped or must recompute the projection from an appropriate source state.

The client can send the desired version via a query parameter or header:

```http
GET /orders/7d8.../summary?minVersion=12
```

The API reads the projection and compares `aggregate_version` with `minVersion`:

- If the projection version meets or exceeds the required version, return the projection data.
- If it has not reached it yet, return a not-ready status according to the API contract, or wait within a bounded timeout.
- If the projection has persistent failures, return an observable error status instead of pretending the data is current.

A version is a useful consistency token when it belongs to the same aggregate or stream. Do not compare versions of two different aggregates as if they sat on a single shared ordering axis.

## 7. Waiting for the projection within a bounded timeout

Some flows need to wait for the read model to catch up before proceeding, without holding requests indefinitely. Bounded waiting can be implemented with polling, notifications, or condition waiting.

General flow:

1. The command commits and returns the required `aggregateVersion`.
2. The client or query API checks the projection's version.
3. If the projection has not reached it yet, wait briefly and check again.
4. Stop when the version is reached or when the deadline expires.
5. If the deadline expires, return a syncing status so the client can display progress or retry later.

Avoid tight polling loops. Use increasing wait intervals, jitter if there are many clients, and an overall deadline. When possible, notifications from the projector or push mechanisms reduce repeated queries; however, notifications should also be treated as signals that can arrive late or be lost, so the projection state remains the final source of confirmation.

For example, an HTTP contract can use `202 Accepted` when the request has been recorded but the projection has not reached the required version:

```json
{
  "status": "PROCESSING",
  "resourceId": "7d8...",
  "requiredVersion": 12,
  "currentProjectionVersion": 10,
  "statusUrl": "/orders/7d8.../projection-status"
}
```

This is an application-designed response format, not a default Spring Modulith response. The API can provide `Retry-After` so clients do not poll too aggressively. Once the projection reaches version 12, the status endpoint returns the new data or a link to the read model.

Synchronous waiting should be used only for flows with a clear requirement. If every request waits on the projection, listener latency turns directly into API latency and can exhaust thread or connection pools.

## 8. Reading from the write model when authoritative data is needed

If a query needs the latest state of the exact aggregate that was just updated, reading from the write model can be a sensible option. The write model is the authoritative data source for business operations, whereas the read model is optimized for queries and may lag.

You can apply these rules:

- Queries that drive business decisions or require the latest state: read from the authoritative source and validate inside an appropriate transaction.
- Queries for lists, reports, or large aggregations: read from the projection and accept the defined lag.
- Queries immediately following a user's command: prefer using the command result or reading the write model for that resource.

Do not convert every query into a direct write-model read just to eliminate stale reads. That negates the benefits of read models, increases load on the transactional database, and creates coupling between modules. Reserve authoritative reads for cases that truly require them.

If the write model and read model live in separate databases, reading the write model still does not guarantee other systems have updated. It only guarantees the query is reading the chosen authoritative source.

## 9. Being careful with caches and read replicas

Even when the projection version meets the requirement, an API can still return stale data because of caches or read replicas.

### Cache

Caches need an invalidation or versioning strategy aligned with events. You can:

- Evict the cache key when the projection commits successfully.
- Attach the version to the cache entry and replace it only with a newer version.
- Include a generation/version in the cache key so clients never read an old entry again.
- Set a short TTL as a final safety net, never treating TTL as a consistency guarantee.

Invalidation can also fail or arrive late. If strict read-your-writes is required, the API must bypass the cache or verify the version from a trusted source before returning data.

### Read replica

Database replicas can lag behind the primary. If the write model committed on the primary but a query immediately reads a replica, the result can still be stale. Depending on the database, you can wait for the replica to reach a replication position or route read-after-write queries to the primary. Exact mechanics depend on the database.

Do not confuse projection lag with replication lag: both delays can happen independently and require separate metrics.

## 10. Event Publication Registry and stale reads

The Spring Modulith Event Publication Registry tracks event publications to listeners. With a persistent repository, the application can retain incomplete publications across restarts and support replay according to configured mechanisms. This increases event delivery reliability.

However, the registry does not mean projections are updated the moment the publisher emits an event. Several milestones must be distinguished:

1. The business transaction commits.
2. The event publication is recorded.
3. The listener begins processing.
4. The listener updates the read model and commits its transaction.
5. The registry records listener completion.
6. Any associated caches or replicas reflect the change if applicable.

Only after the read model commits in step 4 can direct queries against the read model observe that version, subject to isolation levels and caching. Marking a publication complete in the registry signals that the listener finished within its configured processing boundary; it does not confirm that all caches, replicas, or external consumers have updated.

If a listener fails, the incomplete publication can be retried. During that time, the API must continue indicating that the projection is lagging. Do not mark a publication complete inside a `catch` block just to suppress retries, as doing so hides the cause of stale reads.

## 11. Preventing old events from overwriting newer data

Stale reads can persist if events are processed out of order. For example, a projection applies `OrderConfirmed` version 8 and later receives `OrderPlaced` version 1. If the projector overwrites status without checking versions, the read model regresses to an older state.

Projectors should apply defensive rules:

- Use a sequence/version issued by the aggregate or event source.
- Skip already-applied events only after verifying projection state consistency.
- Detect gaps if the projection requires the complete event sequence.
- Use conditional updates or locking to prevent two workers from overwriting each other.
- Design idempotent listeners so redelivered events do not duplicate side effects.

If an event carries a full snapshot of the new state, you can apply versions greater than the current version. If an event is a delta, such as `BalanceDebited(amount)`, skipping intermediate versions produces wrong results; you must process in order or rebuild from an authoritative state.

## 12. Designing the UI when data is not yet synchronized

You do not always need to block the user. The UI can communicate data state transparently:

- After a successful command, display the result from the command response immediately.
- Mark summary sections as updating if the projection has not reached the desired version.
- Auto-refresh upon receiving a notification or after a bounded wait.
- Display the last-updated timestamp on reports that rely on eventual consistency.
- If the sync deadline expires, inform the user they can retry and provide a reference ID for support.

Avoid presenting stale data as though it were the latest state. If you must show stale data to keep the UI usable, inform the user that the data is lagging and disallow risky actions based on unconfirmed state.

## 13. Testing stale reads and read-your-writes

Tests should verify both the window when the projection has not caught up and when it has synchronized. Important scenarios include:

| Scenario | What to verify |
| --- | --- |
| Command committed, listener not yet run | Command response contains committed status and version; projection API reports version not yet reached |
| Listener succeeds | Projection updates data and version in the same transaction |
| Listener fails | Projection version does not advance; publication is tracked according to registry configuration |
| Event retried | Projection does not apply side effects twice |
| Out-of-order event | Older version does not overwrite newer data; gaps are detected if required |
| Wait timeout | API returns in-progress or timeout status per contract, without waiting forever |
| Uninvalidated cache | Tests verify cache does not serve stale data when a higher version is requested |
| Lagging read replica | Read-after-write flow uses the appropriate source or waiting mechanism |
| Two requests update the same aggregate | Versioning and concurrency control prevent lost updates |
| Projection recovers after restart | Incomplete events are processed and projection catches up with source |

With Spring Modulith tests, you can use application module tests or integration tests to publish events, control listeners, and inspect publications. To test stale reads, deliberately hold the listener from processing, query the projection first, then allow the listener to run and query again. Tests that merely wait until the listener is eventually called do not prove the API handles the stale window correctly.

## 14. Observing projection lag in operations

Stale reads are usually a latency problem, so measure latency rather than merely counting exceptions.

Metrics to track:

- Time from source transaction commit to projection commit.
- Number of incomplete publications and age of the oldest publication.
- Pending event count, processing throughput, and retry count per listener.
- Latest aggregate version compared to the version applied by the projection.
- Projection checkpoint or offset per stream/partition if applicable.
- Cache hits, invalidation failures, and replication lag where those layers exist.
- Number of requests waiting on projections, p95/p99 wait time, and timeout rate.

Logs should correlate via `eventId`, aggregate ID, aggregate version, correlation ID, and projection name. Metrics should not use per-aggregate UUIDs as high-cardinality labels; group by projection, listener, destination, or error type.

Set alert thresholds based on business SLOs. A revenue report can tolerate longer lag than an order-tracking page. When lag rises, identify which listener is slow, which event is stuck, and which database or broker is bottlenecking throughput.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming command commit means all projections are updated | Users see stale data right after their action | Return command result or use a version token |
| Treating Event Publication Registry as proof all read models are fresh | Ignores projection lag and caching | Monitor each listener/projection and read layer independently |
| Continuous unbounded polling | Increases database and API load | Use deadlines, backoff, jitter, and notifications where suitable |
| Using timestamps as versions | Ordering breaks on identical timestamps or clock skew | Use aggregate versions or ordered cursors |
| Comparing versions across different aggregates | Produces invalid consistency conclusions | Compare only within the same aggregate/stream |
| Checking only greater-than version for delta events | Skips intermediate changes | Enforce ordering or rebuild from authoritative state |
| Caching without invalidation | Projection is fresh while API remains stale | Invalidate or version cache entries |
| Reading a replica right after write without accounting for lag | Read-after-write is not guaranteed | Route to primary or wait for replica if database supports it |
| Swallowing listener exceptions | Projection stays stale while system treats it as success | Let errors be observable so publications can retry |
| Waiting for projections on every request | Increases latency and exhausts resources | Wait only on flows that require it; otherwise show sync status |

## 16. Process for choosing a read strategy

When a screen or API might read stale data, follow this sequence:

1. Identify the source of stale reads: projection, cache, replica, or client state.
2. Determine the required consistency level: read-your-writes, monotonic reads, or eventual consistency.
3. If the writer must see the result immediately, return status/version in the command response.
4. If reading a projection, store the committed version at the source and the applied version in the projection.
5. When necessary, wait for the projection to reach the minimum version within a bounded deadline.
6. For business decisions requiring authoritative state, read from the write model or authoritative source.
7. Check whether caches and read replicas introduce additional staleness.
8. Protect projectors against duplicates, gaps, out-of-order events, and concurrent processing.
9. Test the window before the projection catches up, retries, and timeouts.
10. Monitor projection lag, incomplete publications, and read-after-write success rate.

Stale reads are a predictable consequence of separating writes and reads with application events. When an application clearly defines consistency requirements per flow, uses command results or version tokens for read-your-writes, protects projections with transactions and idempotency, and measures projection lag, users receive data aligned with business expectations while preserving the benefits of an independent modular architecture.
