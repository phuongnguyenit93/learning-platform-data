# TTL, Data Cleanup, and Publishing Events According to Committed Capabilities

A custom Spring Session repository does more than just save a session and return it by ID. It must also uphold contracts for validity lifetime, updating access timestamps, deleting sessions, and announcing lifecycle transitions that the implementation actually detects. If a repository claims to support TTL yet only purges data on a schedule, expired sessions must still be rejected immediately on read; physical cleanup can happen later. If a repository claims to emit expiration events, it must have a mechanism to detect expiration and publish events within the documented scope.

This lesson focuses on designing three related yet distinct capabilities:

- **TTL and expiration:** determining when a session is no longer valid.
- **Cleanup:** reclaiming expired physical data to free storage.
- **Event publication:** notifying listeners and dependent systems when sessions are created, deleted, or expired.

A solid repository must explicitly document its guarantee level for each capability: whether expiration is checked on read or via native TTL; whether cleanup is active or passive; whether events are published only within the JVM or distributed to other nodes; and under which conditions events may be delayed, duplicated, or lost.

## 1. The SessionRepository Contract and Responsibility Boundaries

Spring Session provides the `SessionRepository<S extends Session>` abstraction. A typical implementation provides these operations:

```java
public interface SessionRepository<S extends Session> {

    S createSession();

    void save(S session);

    S findById(String id);

    void deleteById(String id);
}
```

The snippet above illustrates the repository's core operations; use the actual interface from your project's Spring Session version rather than redeclaring it.

Meaning of the operations:

| Operation | Responsibility |
| --- | --- |
| `createSession()` | Creates a new session with an appropriate ID and initial state |
| `save(session)` | Persists the session along with attribute changes, access timestamps, and expiration |
| `findById(id)` | Loads the session if it exists and is valid; expired sessions must be treated as no longer existing |
| `deleteById(id)` | Deletes the session by ID and performs any side effects/events committed to by the implementation |

`SessionRepository` does not mandate a single physical cleanup strategy. A repository may use Redis TTL, an expiration timestamp column in JDBC, a scheduled cleanup task, or a combination of these. However, the implementation must uphold session semantics: requests must not restore an expired session simply because its physical record has not been purged yet.

Distinguish clearly:

- **Expiration is a validity rule:** expired sessions must not be used to restore `SecurityContext`.
- **Cleanup is a storage task:** deleting expired keys or rows.
- **Events are notifications:** informing listeners that a lifecycle transition occurred or was detected.

Do not treat these three as a single operation or promise they happen at the exact same instant.

## 2. Where Is Session TTL Derived From?

In Spring Session, the inactivity lifetime is usually represented by `maxInactiveInterval`. The expiration timestamp is calculated from `lastAccessedTime` and the maximum inactive interval:

```text
expiresAt = lastAccessedTime + maxInactiveInterval
```

Example:

```text
lastAccessedTime      = 10:00:00
maxInactiveInterval   = 30 minutes
expiresAt             = 10:30:00
```

If a valid request accesses the session at 10:12 and the repository updates `lastAccessedTime`, the new expiration becomes 10:42. This is an idle timeout: valid activity refreshes the deadline. It differs from an absolute lifetime, which is a fixed deadline from session creation regardless of user activity.

An application may enforce both:

- Idle timeout limits how long a session can sit unused.
- Absolute lifetime limits the total lifespan of the session, even with continuous activity.

A Spring Session repository must implement the semantics of `Session#getMaxInactiveInterval()` and `Session#getLastAccessedTime()` consistently. If an application wants an absolute lifetime, store an additional creation timestamp or separate policy deadline; do not misinterpret idle timeout as an absolute timeout.

### 2.1. Special Timeout Values

Do not invent meanings for negative, zero, or null timeout values. Follow the contract of `Session` and the version in use. In many session APIs, negative values denote no inactivity timeout expiration; zero may cause immediate expiration. Check your implementation and test these edge cases explicitly.

Never let one node interpret a negative timeout as "never expires" while another interprets it as "expires immediately". If the custom repository stores the interval in seconds, preserve special values and required precision during conversion.

## 3. Expiration Logic Must Be Enforced on Read

Native TTL or scheduled cleanup is not sufficient to guarantee expired sessions are rejected immediately. The repository must check expiration on read or use a storage primitive that guarantees keys expire before being returned.

For a self-managed custom repository, high-level logic looks like:

```java
public Session findById(String id) {
    StoredSession stored = store.load(id);
    if (stored == null) {
        return null;
    }

    Instant expiresAt = stored.getExpiresAt();
    if (expiresAt != null && !clock.instant().isBefore(expiresAt)) {
        expireAndRemove(stored);
        return null;
    }

    return toSession(stored);
}
```

This is pseudocode; `StoredSession`, `store`, and `expireAndRemove` belong to your implementation. The key point is comparing against a consistent time source and never returning an expired session to the caller.

If the repository calls `Session#isExpired()` on the restored object, ensure the object carries accurate `lastAccessedTime`, `maxInactiveInterval`, and clock semantics. Never check TTL only inside a cleanup task while returning stale sessions during the wait window before cleanup runs.

## 4. Physical TTL and Logical Expiration Are Two Layers

A repository can store an absolute deadline in the record while setting a native TTL in storage:

| Layer | Goal | Example |
| --- | --- | --- |
| Logical expiration | Reject the session immediately once deadline passes | `findById` compares `expiresAt` with current time |
| Physical TTL | Let storage reclaim keys/records automatically after deadline | Redis `PEXPIRE` or equivalent TTL |
| Cleanup job | Purge remaining expired records | JDBC batch delete by `EXPIRY_TIME` |
| Event publication | Announce that the session ended | `SessionExpiredEvent` |

Even if native TTL has lag or a cleanup job runs every few minutes, logical expiration must still protect requests. Cleanup only reclaims disk space, indexes, and metadata.

Setting storage TTL slightly longer than the logical deadline can give events/cleanup time to process, provided it never makes the session valid past the logical deadline. Conversely, a physical TTL shorter than the deadline can delete sessions earlier than policy permits, causing premature logouts.

Determine required precision: seconds or milliseconds. Rounding timeouts down can expire sessions early; rounding up is only acceptable if logical checks still reject at the exact deadline.

## 5. Refreshing TTL When a Session Is Accessed

Each time a valid request uses a session, `lastAccessedTime` may be updated according to Spring Session's lifecycle. A custom repository must persist the new access time and recompute expiration with accurate semantics.

Example:

```java
public void save(MySession session) {
    Instant lastAccessed = session.getLastAccessedTime();
    Duration inactiveInterval = session.getMaxInactiveInterval();
    Instant expiresAt = calculateExpiry(lastAccessed, inactiveInterval);

    store.save(
            session.getId(),
            serialize(session),
            expiresAt);
}
```

This is a conceptual example. Real implementations must handle unlimited intervals, zero values, serialization, and appropriate atomic storage operations.

Common mistakes:

- Updating attributes while forgetting to update TTL.
- Updating `lastAccessedTime` on the object without persisting it.
- Extending TTL by a hardcoded value unrelated to `maxInactiveInterval`.
- Computing TTL from save time instead of `lastAccessedTime`, causing delayed saves to unintentionally extend sessions.
- Setting TTL on the primary key while forgetting secondary indexes or metadata.

If the repository uses Redis, `EXPIRE`/`PEXPIRE` must be applied to the right keys synchronously with session content. If using JDBC, `EXPIRY_TIME` must be updated alongside the record in an appropriate transaction.

## 6. Race Condition Between Refreshing Requests and Cleanup

A critical issue arises when two operations run concurrently:

1. Request A loads a session and prepares to update `lastAccessedTime`.
2. Cleanup worker B reads and sees the old deadline has passed.
3. Request A saves the new deadline.
4. Cleanup worker B deletes the session based on its stale read.

The result is that a freshly renewed session gets deleted. This is the race condition between refresh and expiration cleanup.

Ways to reduce this risk:

- Conditional delete matching the observed deadline/version, never blind delete by ID.
- Use optimistic versioning or atomic compare-and-delete.
- With JDBC, use a conditional delete on `EXPIRY_TIME` with appropriate database locking/transaction strategy.
- With Redis, use a Lua script or atomic operation that checks deadline/version before deleting.
- If the session was renewed before cleanup commits, cleanup must detect the changed deadline and skip it.

Illustrative SQL example:

```sql
DELETE FROM APP_SESSION
WHERE SESSION_ID = :sessionId
  AND EXPIRY_TIME <= :observedExpiryCutoff;
```

This is illustrative only. A statement like this must use an appropriate cutoff/version and ensure the predicate reflects the exact deadline observed by cleanup; using too broad a cutoff can still delete a refreshed session. Row locking and isolation semantics depend on the database.

With Redis, never do a two-step client-side `GET` followed by `DEL` if refreshes can interleave. Use a Lua script or atomic primitive to check and delete in a single operation.

## 7. Passive Cleanup vs. Active Cleanup

A custom repository can combine multiple strategies:

### 7.1. Lazy Cleanup on Read

When `findById` detects an expired session, the repository deletes it or marks it for deletion and returns no session.

Pros:

- No need for a job scanning the entire store.
- Expired sessions are cleaned up as they are accessed.

Cons:

- Sessions never accessed again can linger physically for a long time.
- Expiration events are emitted only when the repository detects expiration.
- Cleanup overhead can fall onto the request path.

### 7.2. Scheduled Cleanup

A worker periodically queries sessions whose deadline has passed and deletes them in batches.

Pros:

- Cleans up sessions that no longer receive requests.
- Batch sizes and storage load can be controlled.

Cons:

- Physical data can remain past its deadline until the next run.
- Multiple instances running the job concurrently can collide.
- Requires locking, leases, or idempotent deletes.

### 7.3. Storage Native TTL

Redis or other stores can evict keys automatically after TTL. This efficiently reclaims keys, though physical deletion timing may not be exact. If events are needed, the repository must know whether notifications are enabled and reliably received.

### 7.4. Combining Approaches

Typical designs use logical expiration on read, native TTL for automatic key reclamation, and a cleanup job to repair secondary indexes/mappings. Each layer serves a distinct goal; never rely on a delayed cleanup job to enforce authorization.

## 8. Designing Scheduled Cleanup for a Custom Repository

A safe cleanup job should:

1. Select a batch of sessions with deadlines less than or equal to current time.
2. Cap the number of records per batch.
3. Delete conditionally so freshly renewed sessions are never deleted.
4. Commit deletion before publishing events if events describe a deleted state.
5. Continue to the next batch within time/load budgets.
6. Emit metrics for candidate count, successful deletes, skips due to refreshes, and errors.

Pseudocode example:

```java
public CleanupResult cleanExpired(Instant now, int batchSize) {
    List<ExpiredCandidate> candidates =
            store.findExpiredCandidates(now, batchSize);

    int deleted = 0;
    for (ExpiredCandidate candidate : candidates) {
        boolean removed = store.deleteIfStillExpired(
                candidate.id(),
                candidate.observedVersion(),
                now);
        if (removed) {
            deleted++;
            publishExpired(candidate.snapshot());
        }
    }
    return new CleanupResult(candidates.size(), deleted);
}
```

`ExpiredCandidate`, `CleanupResult`, and store methods here are illustrative abstractions. Implementations must ensure `deleteIfStillExpired` is atomic or properly transactional/locked. Events must not be emitted just because a record appeared in the candidate list; emit only once the state transition is confirmed.

Do not scan the entire table/keyspace every second. With JDBC, create an appropriate index on the expiration column and use batch deletes. With Redis, leverage native TTL and scan only necessary metadata. Choose cleanup intervals based on capacity, SLA, and acceptable lag.

## 9. Multi-Instance Cleanup

If every application node runs a scheduled cleanup job, multiple nodes may pick up the same expired session. That is not necessarily wrong if deletes are idempotent and event consumers tolerate duplicates, though it can increase load and emit duplicate events.

Options:

- **Single leader/lease:** only one worker holding a lease runs cleanup; handle lease expiry and leader failover.
- **Partitioned work:** split by shard or key range so workers handle distinct slices.
- **Concurrent batches with atomic delete:** multiple workers run together, but conditional deletes ensure only the worker that actually deletes emits the event.
- **Database locking/skip locked:** leverage database support to claim batches without row contention.

Never use a `static` field or `synchronized` lock inside a JVM to ensure only one cleanup worker runs across a cluster. Local locks protect only a single process.

When a worker crashes after deleting a session but before publishing the event, the event can be lost unless both actions share a transaction. The next section covers defining event guarantees and handling this gap.

## 10. Session Lifecycle Events in Spring Session

Spring Session defines common lifecycle events:

| Event | Meaning |
| --- | --- |
| `SessionCreatedEvent` | A new session was created/saved per repository mechanics |
| `SessionDeletedEvent` | A session was explicitly deleted |
| `SessionExpiredEvent` | An expired session was detected and processed |
| `SessionDestroyedEvent` | General parent event for ended sessions; listeners can handle both deletes and expirations via this base type |

Events typically contain the session or session identifier information. Listeners can use events to:

- Close WebSockets bound to the session.
- Revoke subscriptions or auxiliary resources.
- Update active session metrics.
- Record lifecycle audit logs.
- Clean up application-managed indexes or mappings.

Do not assume a repository automatically emits every event. Event support depends on the implementation and integration. A custom repository must explicitly state which events are supported, which operations emit them, and what conditions prevent delivery.

## 11. Publishing Events from a Custom Repository

In Spring, a component can accept `ApplicationEventPublisher` to publish application events:

```java
public class CustomSessionRepository
        implements SessionRepository<CustomSession> {

    private final ApplicationEventPublisher eventPublisher;

    public CustomSessionRepository(ApplicationEventPublisher eventPublisher) {
        this.eventPublisher = eventPublisher;
    }

    private void publishCreated(CustomSession session) {
        eventPublisher.publishEvent(
                new SessionCreatedEvent(this, session));
    }

    private void publishDeleted(CustomSession session) {
        eventPublisher.publishEvent(
                new SessionDeletedEvent(this, session));
    }
}
```

This snippet illustrates publishing; constructors, generic types, and how session snapshots are obtained must match your Spring Session version's API. Do not copy example classes into a project while ignoring actual repository contracts.

Principles:

- Emit `SessionCreatedEvent` only after creating/saving the session succeeds per chosen semantics.
- Emit `SessionDeletedEvent` only once deletion is confirmed.
- Emit `SessionExpiredEvent` only when the repository detects an expired session and completes the corresponding state transition.
- Never emit expiration events merely because a TTL was set; setting a deadline does not mean the session has expired.
- Never emit `SessionDeletedEvent` for a failed delete.
- Event listeners must tolerate duplicates unless a stronger guarantee is explicitly provided.

For `save`, decide whether the created event fires at `createSession()` or when the session is first persisted. Follow compatible Spring Session implementation semantics and avoid firing twice for the same session. If a session was created in memory and not yet persisted, do not describe the event as though storage confirmed creation.

## 12. Local Application Events Are Not Distributed Events

`ApplicationEventPublisher` dispatches events within the current Spring `ApplicationContext`. It does not automatically broadcast events to other JVMs.

In a multi-instance system:

1. Node A deletes a session in Redis or JDBC.
2. A publishes `SessionDeletedEvent` inside A's `ApplicationContext`.
3. Listeners on A receive the event.
4. Listeners on B do not automatically receive the event merely because B uses the same repository.

If events only serve local cleanup on the node executing the delete, local events may suffice. If you need to close WebSockets or revoke resources held on other nodes, use a distribution channel:

- Redis Pub/Sub or a message broker.
- Database outbox and publisher worker.
- An internal event bus configured for the cluster.
- Command routing to the node owning the resource.

Do not confuse shared session data with shared application events. Shared storage does not automatically turn local events into cluster-wide events.

## 13. Event Guarantees: Best Effort, At-Least-Once, and Outbox

When designing a custom repository, state guarantees clearly:

| Model | Characteristics | Consequence |
| --- | --- | --- |
| Best effort local event | Published inside JVM after storage operation | Can be lost on process stop; other nodes do not receive it |
| Direct broker publish | Sends message after storage changes | Gap if process crashes between commit and publish |
| At-least-once delivery | Messages may be retried | Consumers must be idempotent and tolerate duplicates |
| Transactional outbox | Writes session state and outbox row in the same DB transaction | Publisher may resend after crash; consumers should still be idempotent |
| Exactly-once end-to-end | Requires strong semantics across storage, broker, and consumers | Never promise without concrete design and proof |

If a custom repository uses the same relational database for sessions and outbox, an outbox row can be written in the same transaction as the delete. A separate worker reads the outbox and publishes to the broker; once the broker acknowledges, it marks the event sent. If the worker crashes after publishing but before marking, the event may be resent, so consumers need idempotency keys.

If sessions live in Redis while the outbox lives in another database, there is no default atomic transaction across both stores. Choose a source of truth, accept an explicit consistency model, or use an appropriate durable workflow; never call it an atomic transactional outbox when the two operations do not share a transaction.

## 14. Publishing Order and Event Snapshots

Events must carry enough information for listeners to perform cleanup without carrying all sensitive session attributes.

Information commonly needed:

- Session ID or event identifier needed by consumers.
- Event type: created, deleted, or expired.
- Timestamp when the event was created.
- Version/sequence if ordering must be handled.
- Principal name if policy permits and listeners genuinely need it.
- Correlation ID or source node.

Session IDs are sensitive identifiers; never write them to regular logs and never send them to clients. Avoid serializing the entire `SecurityContext`, access tokens, refresh tokens, or attributes containing personal data into event messages.

For delete/expiration events, a minimal snapshot may need to be captured prior to deletion so listeners know the associated principal or resources. Capture the snapshot before deleting, but publish only after deletion is confirmed. If auditing is needed, store minimal audit metadata separately rather than keeping the entire session object.

Events can arrive out of order if published through multiple workers or distinct broker partitions. If consumers require per-session ordering, use a stable partition key or sequence/version and discard stale events. Never assume global ordering across all sessions.

## 15. Expired Events Differ from Deleted Events

Both cases end a session, yet their causes differ:

- **Deleted:** logout, administrator revocation, or application delete call.
- **Expired:** idle timeout/absolute expiration detected by the repository.

Listeners can handle both via `SessionDestroyedEvent`, but auditing and business logic sometimes need to distinguish causes:

| Need | Handling |
| --- | --- |
| Close WebSockets on any termination | Listen to parent `SessionDestroyedEvent` |
| Track explicit user logouts | Listen to `SessionDeletedEvent` or audit logout separately |
| Track idle expirations | Listen to `SessionExpiredEvent` |
| Revoke resources per account | Use authenticated principal/session metadata; never infer from incomplete events |

Do not infer that every `SessionDeletedEvent` came from a user clicking logout. Sessions can be deleted by admins, cleanup, or business code. If you need to know the actor and reason, record a dedicated audit entry when performing the action.

## 16. Cleaning Up Indexes and Auxiliary Data

Repositories often store extra indexes or metadata:

- Principal name → session IDs.
- Session ID → node/resource mappings.
- WebSocket session registry.
- Outbox events.
- Session activity metadata.

When a session expires, clean up or keep secondary indexes safe:

- Deleting a session without clearing its principal index can cause queries to return orphaned IDs.
- Deleting indexes first and then failing to delete the session leaves the session alive yet unfindable by principal.
- Emitting cleanup events before commit can cause consumers to tear down resources while the session is still valid.
- Duplicate events require auxiliary cleanup to be idempotent.

With Redis, multiple keys may belong to a session; ensure TTL and cleanup apply properly to both primary keys and indexes. With JDBC, foreign keys/cascades or batch cleanup must avoid orphaned rows and avoid accidentally deleting newer data.

## 17. Clocks and Time Precision

Expiration depends on time. If nodes A and B have skewed clocks, they can reach different conclusions about the same session:

- A sees the session as valid and renews it.
- B sees the session as expired and deletes it.

Principles:

- Synchronize node clocks with NTP or infrastructure time services.
- Store timestamps in UTC/`Instant`, avoiding local timezone dependencies.
- Choose consistent precision when persisting deadlines.
- Inject a `Clock` into code for testing.
- Never mix client time with server time when deciding session expiration.
- For multi-node cleanup, use a consistent cutoff or storage/database-provided time if design requires.

Do not add an arbitrary grace period just to "patch" clock drift. If policy includes a grace period, explicitly define whether it applies to logical expiration or only physical cleanup.

## 18. Observability for TTL, Cleanup, and Event Pipelines

Essential metrics:

| Metric | Purpose |
| --- | --- |
| Session count by state | Track active/expired/pending-cleanup sessions |
| Expired candidates | Sessions detected by cleanup workers |
| Physical deletes | Sessions actually deleted |
| Cleanup lag | Gap between deadline and physical deletion time |
| Cleanup batch duration | Spot overly slow batches |
| Cleanup errors/retries | Detect storage errors or contention |
| Created/deleted/expired events | Monitor event publication |
| Event publish failures | Spot gaps between storage and events |
| Event delivery lag/backlog | Measure time until consumers receive events |
| Duplicate event count | Evaluate retries and idempotency |
| Orphan index count | Detect metadata lacking a backing session |

Do not attach session IDs or principal names as metric labels due to high cardinality and data exposure risks. Use node ID, repository type, operation, and event type as controlled dimensions.

Logs should include correlation ID, batch ID, node ID, and record counts. Never log session attributes or `SecurityContext`.

## 19. Testing TTL, Cleanup, and Events

Do not only test that `findById` returns `null` after waiting out a timeout. Test expiration logic, physical cleanup, and event guarantees as well.

Scenarios:

1. **Idle timeout:** create a session, set `lastAccessedTime` and `maxInactiveInterval`, verify validity before the deadline and invalidity after it.
2. **Access refresh:** access the session before the deadline, confirm `lastAccessedTime`/TTL updates, and verify cleanup does not delete the renewed session.
3. **Expired read:** session expired while physical record remains; `findById` must still treat it as nonexistent.
4. **Lazy cleanup:** read an expired session and confirm metadata is cleaned or queued for cleanup per design.
5. **Scheduled cleanup:** create multiple expired sessions, run a batch, and verify only expired records are deleted.
6. **Concurrent refresh/delete:** run a saving request concurrently with cleanup; renewed sessions must not be deleted by stale candidates.
7. **Multiple cleanup workers:** concurrent workers must not delete active sessions and events must not cause unsafe duplicate effects.
8. **Created event:** emit only at the exact point the repository commits creation/persistence.
9. **Deleted event:** successful delete emits the event; failed delete must not report deletion.
10. **Expired event:** event fires only when the repository detects and processes expiration per implementation.
11. **Crash window:** simulate process termination after delete but before publish; verify outbox/reconciliation fulfills documented guarantees.
12. **Duplicate delivery:** consumers handle repeated events safely.
13. **Multi-instance:** events from Node A reach Node B if the implementation claims distributed events.
14. **Clock boundary:** test exact deadlines, rounding, and controlled clock skew.
15. **Index cleanup:** principal indexes and auxiliary metadata no longer point to deleted sessions.

Use a fake/injectable `Clock` for expiration unit tests so you do not wait real wall-clock time. Run integration tests against real Redis/JDBC to check TTL, cleanup queries, notifications, and transactions. For async events, use latches or bounded polling instead of long fixed sleeps.

## 20. Common Design Mistakes

- **Relying solely on scheduled cleanup to decide session validity:** overdue sessions remain readable while waiting for the job.
- **Setting native TTL without checking expiration:** custom repositories can return invalid sessions if storage has not evicted the key yet.
- **Renewing the key without updating `lastAccessedTime`:** nodes may compute expiration differently.
- **Computing TTL from save time instead of last access:** delayed saves alter idle timeout semantics.
- **Cleanup deleting based on stale candidates:** sessions freshly refreshed by requests still get deleted.
- **Scanning the entire store too frequently:** adds load and hurts the request path.
- **Nodes emitting local events assuming cluster-wide delivery:** listeners on other nodes never receive them.
- **Publishing events before delete commits:** consumers react to changes that have not actually completed.
- **Promising durable events without an outbox:** process crashes can lose events after the session is deleted.
- **Assuming exactly-once:** retries and crashes normally create duplicates; consumers must be idempotent.
- **Putting the entire session into events/logs:** leaks `SecurityContext`, tokens, and personal data.
- **Failing to clean secondary indexes:** deleted sessions still appear in principal indexes or registries.
- **Ignoring clock drift:** nodes disagree on expiration outcomes.

## 21. Checklist for Publishing Custom Repository Capabilities

Before adopting the repository, implementation documentation should state clearly:

- [ ] How deadlines are computed from `lastAccessedTime` and `maxInactiveInterval`.
- [ ] How special timeouts such as never-expire or immediate-expire are handled.
- [ ] Whether `findById` rejects expired sessions even before records are purged.
- [ ] Whether native TTL is used and at what precision.
- [ ] Whether cleanup is lazy, scheduled, native TTL, or hybrid.
- [ ] Cleanup schedule, batch size, locking/lease, and retry behavior.
- [ ] How cleanup is prevented from deleting freshly renewed sessions.
- [ ] How principal indexes and auxiliary metadata are cleaned up.
- [ ] Which created/deleted/expired events are supported.
- [ ] How events are emitted after storage operations are confirmed.
- [ ] Whether events are local or distributed, and which nodes receive them.
- [ ] Delivery guarantees: best effort, at-least-once, or other evidenced guarantees.
- [ ] How crashes between commit and publish are handled (e.g., outbox/reconciliation).
- [ ] How consumers must handle duplicates and ordering.
- [ ] Metrics, logs, and alerts expose no session IDs or attributes.
- [ ] Tests exist for expiration boundaries, concurrent refresh/cleanup, and multi-instance events.

## 22. Self-Check

You have mastered this lesson if you can answer:

- How is idle session TTL calculated from `lastAccessedTime` and `maxInactiveInterval`?
- Why must logical expiration be checked on read even when storage has native TTL?
- How does physical cleanup differ from expiration semantics?
- How do you prevent cleanup from deleting a session just renewed by another request?
- Why does multi-node scheduled cleanup require claims/leases, partitioning, or atomic deletes?
- How do `SessionExpiredEvent` and `SessionDeletedEvent` differ in cause?
- Why does `ApplicationEventPublisher` not automatically deliver events to other JVMs?
- Which crash window does a transactional outbox close, and why do consumers still need idempotency?
- What information should and should not be included in lifecycle events?
- What guarantees must a repository publish regarding TTL, cleanup, and events so users do not overestimate its actual capabilities?

A custom Spring Session repository must reject expired sessions even when physical cleanup has not run, update TTL from the true access timestamp, and delete data without colliding with concurrent refreshes. Events should reflect only transitions the repository actually detected and processed; local events are not distributed events, and durable delivery requires an outbox or equivalent mechanism. Clearly state the scope, latency, and failure modes of TTL, cleanup, and events rather than promising guarantees the implementation does not fulfill.
