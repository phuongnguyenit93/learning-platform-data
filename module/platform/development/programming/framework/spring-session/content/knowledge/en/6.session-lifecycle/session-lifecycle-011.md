# Cleaning Up Related Data When Events Arrive Late or Are Unsupported

Spring Session manages the HTTP session lifecycle and can publish events such as session creation, deletion, or expiration. Applications often need to perform extra work when a session ends: deleting temporary data, releasing session-bound resources, unsubscribing from notifications, or revoking auxiliary links. However, lifecycle events can arrive late, be missed, or lack full support in a given repository. Therefore, the system needs a cleanup strategy that is repeatable, recoverable, and not entirely dependent on a single event.

In the Spring Session module, sessions can be stored in Redis or JDBC so multiple instances can access them. Related resources may also reside in many places: caches, business tables, temporary file stores, queues, WebSockets, or external services. This lesson explains how to manage those resources when session-ending events do not arrive on time or are unavailable.

## 1. Session Data and Related Data Have Different Lifecycles

The session record is the data Spring Session manages in the repository. Related data is what the application creates to serve a specific session or device. For example:

- Temporary cache storing session search results.
- Anonymous shopping cart or multi-step workflow state.
- Temporary uploaded files before user confirmation.
- WebSocket connections, subscriptions, or notification registrations.
- Distributed locks or short-lived leases that the application attaches to a session.
- Tracking records for devices, logins, or running tasks.

Not all user data should be deleted when a session ends. Profiles, confirmed orders, invoices, transaction histories, and long-term business data usually belong to the account or business domain. They should not be deleted merely because one device logged out or one session expired.

Categorize data by ownership scope:

| Scope | Examples | When the Session Ends |
|---|---|---|
| Session-scoped | Temporary cache, wizard state, draft files by session ID | Can be deleted or left for TTL auto-cleanup |
| Device-scoped | Device token, user-approved browser metadata | Handled per device policy; may persist across multiple sessions |
| Account-scoped | Profile, orders, permissions, business history | Retained per business lifecycle; never deleted on a single session event |
| Leased resources | Locks, leases, temporary subscriptions | Renew, release, or let lease expire via a safe mechanism |

An essential design rule is attaching temporary resources to a specific session identifier. When cleanup is needed, the application can delete all resources belonging to that session ID without affecting the same user's other sessions.

## 2. Lifecycle Events in Spring Session

Spring Session includes these common lifecycle events:

| Event | Meaning | Use Case |
|---|---|---|
| **SessionCreatedEvent** | A new session was created | Record creation time, create metadata, or audit |
| **SessionDeletedEvent** | Session was actively deleted, e.g., application invalidated it | Clean up resources when a user logs out or a session is revoked |
| **SessionExpiredEvent** | Session expired due to inactivity duration | Clean up temporary data after session expiration |
| **SessionDestroyedEvent** | Base event class for cases where a session is destroyed | Listen uniformly for both deletion and expiration |

**SessionDeletedEvent** and **SessionExpiredEvent** are session-destruction event types in the Spring Session ecosystem; you can listen to the shared **SessionDestroyedEvent** class if cleanup logic is identical. Event names, attached payloads, and publication behavior must be checked against your Spring Session version and active repository.

Example of a minimal listener:

~~~java
@Component
public class SessionLifecycleListener {

    private final SessionCleanupQueue cleanupQueue;

    public SessionLifecycleListener(SessionCleanupQueue cleanupQueue) {
        this.cleanupQueue = cleanupQueue;
    }

    @EventListener
    public void onSessionDestroyed(SessionDestroyedEvent event) {
        cleanupQueue.enqueue(event.getSessionId());
    }
}
~~~

The listener simply pushes the session ID onto a cleanup queue. Actual cache deletion, file removal, or external service calls are executed by a dedicated worker. This avoids prolonging logout requests or running cleanup work directly on the notification-receiving thread.

Do not assume every repository emits the exact same set of events. Event publication depends on repository type, configuration, and version. In particular, expiration events may depend on the datastore's expiration notification mechanism. Verify this capability in the documentation and tests of the actual implementation.

## 3. Why Can Events Arrive Late?

The time a session logically expires and the time the application receives the event do not necessarily coincide.

With Redis, TTL expiration does not mean a callback is dispatched at the exact millisecond the session expires. Redis emits expiration events via keyspace notifications; emission timing depends on how Redis detects and processes expired keys. Spring Session Redis requires appropriate notification configuration to receive the relevant events. If the Redis server does not enable the required notification flags or the repository configuration disables event support, the application may not receive events as expected.

Furthermore, Redis Pub/Sub delivers notifications ephemerally. If the application is disconnected or a listener is down when a notification is published, that notification can be lost. Never treat Pub/Sub notifications as a durable queue capable of replay.

With JDBC, cleaning up expired sessions is usually tied to a data cleanup task or a delete query based on the expiration timestamp. A record detected and deleted on the next sweep may be processed later than the actual expiration time. Depending on the repository and version, deleting data may not publish the same event types the application expects.

Other situations also cause delays:

- Slow listeners or a congested processing queue.
- The event-receiving instance restarts or loses connection to the broker.
- An external resource-cleanup service is temporarily unavailable.
- Concurrent requests extend the session while a cleanup task is being scheduled.
- An event arrives after the user has already logged back in with a new session.

Therefore, an event is a signal to initiate cleanup. It is neither absolute proof that all related resources have been deleted nor an access-control mechanism.

## 4. Separating Expiration Time from Cleanup Completion Time

Suppose a session has a maximum inactive interval of 30 minutes. Once the deadline passes, the repository treats the session as expired per its rules. The event may be published afterward, the listener may process it after a queue delay, and a file storage service might only delete the file on a subsequent retry.

Thus, distinguish three milestones:

1. **Session expired or invalidated:** the session is no longer valid for the application to continue using.
2. **Event published and received:** the application knows there is a session requiring cleanup.
3. **Cleanup completed:** related resources have been deleted or transitioned to a processed state.

Never allow request access simply because the cleanup job has not run yet. Authentication and authorization must check valid session state according to Spring Security/Spring Session mechanics. Auxiliary data cleanup can finish later, while session access privileges must be revoked immediately via the repository-supported invalidation or expiration flow.

For example, a user logs out. The application invalidates the current session and clears authentication state. If the draft-file deletion job is delayed by a few minutes, that file must never become publicly accessible data. The file download endpoint must verify ownership and business state, or files must stay in private storage until confirmed.

## 5. Designing Session-ID-Scoped and Repeatable Cleanup

A good cleanup task must be able to run multiple times while yielding the same final outcome. That is idempotency. For example, deleting cache entries by session ID a second time must not raise errors or delete another session's data.

A worker can be structured along this pattern:

~~~java
@Component
public class SessionCleanupWorker {

    private final SessionResourceRepository resources;
    private final CleanupLedger ledger;

    public SessionCleanupWorker(
            SessionResourceRepository resources,
            CleanupLedger ledger) {
        this.resources = resources;
        this.ledger = ledger;
    }

    public void cleanup(String sessionId) {
        if (ledger.isCompleted(sessionId)) {
            return;
        }

        resources.deleteAllForSession(sessionId);
        ledger.markCompleted(sessionId);
    }
}
~~~

This is a conceptual example; in a real system, marking and deletion must handle failures and contention across multiple workers. If a worker stops after deleting resources but before marking completion, the next run will delete again. Therefore, the delete operation must be safe when repeated.

Key principles:

- Use session ID as the cleanup scope key.
- Delete using a specific condition, such as **WHERE session_id = ?**, rather than deleting by user ID when business rules only require ending one session.
- Do not assume the resource still exists; a delete finding no matching record can still count as success.
- Mark completion only after mandatory operations succeed.
- Log errors and retry instead of silently dropping work permanently.
- If multiple workers can process the same event, use claims/leases or a locking mechanism to avoid expensive duplicate work.

When a user has two sessions on a laptop and a phone, an event for the laptop session must clean up only the laptop session's resources. Deleting cache by user ID or canceling all account subscriptions would unintentionally disrupt the phone session.

## 6. Do Not Depend on Session Attributes After the Session Is Gone

A common design mistake is waiting for SessionDestroyedEvent and then trying to read session attributes to find file names, task IDs, or resources to delete. When the event arrives late, the session may already have been removed from the repository. Some events may carry session metadata or attributes depending on event type and implementation, but never assume that will always hold.

If data is needed for cleanup, record association metadata before the session ends. For example:

- Store the `session ID → temporary file list` mapping in a dedicated metadata table.
- Namespace cache keys by session ID.
- Store subscription or task IDs in a time-bounded registry.
- Store expected expiration time and cleanup status in a separate record.

When the event arrives, the listener only needs the session ID to query the registry. If the event never arrives, a periodic sweep job can still find overdue metadata and clean it up. Metadata should never contain authentication secrets or session cookies.

If business logic needs to delete an external resource that cannot be derived from the session ID, store the resource's reference key in the registry as soon as it is created. Never count on recovering full details from an already-deleted session.

## 7. Using TTL for Automatic Cleanup

TTL is a useful safety net for temporary data. If a cache key or temporary file has an expiration, the storage system can remove it automatically when expired without requiring listeners to run on time.

For example, with Redis, you can set TTL on auxiliary data:

~~~text
session-resource:<session-id>:draft -> TTL 30 minutes
session-resource:<session-id>:cache -> TTL 30 minutes
~~~

This is merely a namespace illustration; use a protected session ID and never put raw IDs in logs. The TTL of auxiliary resources must align with the actual lifecycle of the session.

One nuance to watch: session timeout is usually an inactivity duration. While the user stays active, the session can be extended. If auxiliary data TTL is set only once at session creation, auxiliary data may expire while the session is still alive. Conversely, if auxiliary data is extended indefinitely, it may outlive the session. Choose a clear policy:

- If auxiliary data does not need to live for the whole session, use a short independent TTL.
- If it needs to live alongside the session, refresh auxiliary data TTL on activity or use a registry and reconciliation mechanism.
- If data is high-value or needs auditing, use durable records with explicit status and expiration rather than relying solely on cache TTL.

TTL reduces the need for instantaneous cleanup but does not replace access control. A TTL-expired file must still be protected while awaiting physical deletion by the storage system.

## 8. Periodic Reconciliation Jobs When Events Are Missing or Lost

When a repository does not support suitable events or notification infrastructure is unreliable, an independent cleanup path is required. A scheduled job can find expired resource metadata and delete them in batches.

Example registry table:

~~~sql
CREATE TABLE SESSION_RESOURCE (
    RESOURCE_ID VARCHAR(100) PRIMARY KEY,
    SESSION_ID VARCHAR(200) NOT NULL,
    RESOURCE_TYPE VARCHAR(40) NOT NULL,
    EXPIRES_AT TIMESTAMP NOT NULL,
    CLEANUP_STATUS VARCHAR(20) NOT NULL
);

CREATE INDEX IDX_SESSION_RESOURCE_EXPIRY
    ON SESSION_RESOURCE (CLEANUP_STATUS, EXPIRES_AT);
~~~

The periodic task selects incomplete records where EXPIRES_AT is earlier than the current time, claims a batch of records, deletes the associated resources, and marks them complete. Cap batch sizes to avoid load spikes. When multiple instances run the job, use a distributed lock, FOR UPDATE SKIP LOCKED if supported by the database, or a leased claim mechanism so multiple instances do not process the same batch concurrently.

It is not always necessary to query the entire session repository to find every expired session. You can track auxiliary resource lifetimes in a dedicated registry. If you need to verify whether a session still exists, use the repository's appropriate API and account for read cost; avoid scanning the entire session store on every cycle.

A practical strategy typically combines:
1. Event listeners to trigger early cleanup when notifications arrive.
2. TTL to auto-delete temporary data that can expire independently.
3. Scheduled reconciliation to handle missed events, listener failures, or lingering data.
4. A retry queue to handle external services that are temporarily unavailable.

## 9. Durable Queues, Retries, and Deduplication

If cleanup only deletes a cache key, a simple synchronous listener may suffice. If it must delete files from object storage, cancel subscriptions in another service, or release critical resources, avoid executing all that work inside the event listener.

A listener can write a cleanup request to a durable queue or outbox table. An independent worker reads the task, processes it, and marks its status. When an operation fails transiently, the worker retries with backoff and a retry cap. Once the threshold is exceeded, the task moves to a dead-letter queue or an attention-required state.

High-level flow:

    SessionDeletedEvent / SessionExpiredEvent
                    |
                    v
             Event listener
                    |
                    v
       Write durable cleanup request
                    |
                    v
              Cleanup worker
                    |
             +------+------+
             |             |
          Success   Transient error
             |             |
             v             v
       Mark complete  Retry with backoff
                           |
                           v
                   Dead-letter / alert

In-process Spring application events are not automatically a durable queue. If the application stops after receiving the event but before finishing cleanup, the work can be lost. An outbox or durable broker preserves the request so a worker can resume after restart.

Each cleanup request should carry an idempotency key, such as the session ID combined with the resource type or task ID. If an event is delivered twice, the worker recognizes the completed request and skips finished work. Never mark completion before mandatory resources are cleaned up.

## 10. Late Events After the User Logs Back In

An error-prone scenario occurs when a user logs out on device A and then logs back in or keeps using device B. The destruction event for session A may be processed after session B is already active. If the listener deletes data by user ID, it may accidentally wipe state belonging to the new session.

Keep the boundaries clear:

- A destruction event for one session ID cleans up only resources tied to that session ID.
- Revoking all sessions of an account is a separate business operation that must enumerate target sessions and act according to policy.
- If a resource is shared across multiple sessions, delete it only when no remaining session or owner needs it.
- If the ID can be rotated after login for session fixation protection, update resource links according to an explicit session-transfer policy.

For example, a user has an account-bound shopping cart and two active sessions. Logging out one session should not delete the account cart. If the cart is an anonymous cart bound solely to a session ID, only that session's data is handled; merging it into the account upon login must be handled by business logic.

Never use cleanup events as an access-revocation mechanism. Once the old session is invalidated, requests using the old cookie must be rejected based on repository state and security checks, regardless of whether the worker has deleted temporary files yet.

## 11. When the Repository Does Not Emit Events: Alternatives

If the implementation or configuration does not publish expiration events, choose one or more of the following options:

| Approach | When Suitable | Things to Watch |
|---|---|---|
| TTL on resource store | Caches, temp data, files that can expire independently | TTL must stay aligned with session renewal policy if needed |
| Cleanup on logout | User explicitly logs out | Does not cover abrupt browser closure or natural session timeout |
| Lazy cleanup on access | Data can be checked and purged when user returns | Needs a reconciliation job to handle users who never return |
| Scheduled reconciliation | Metadata exists for resources and expiry times | Needs batching, claiming, and retry tracking |
| Database cascade or SQL job | Auxiliary resources reside in the same database | Use cascades only when ownership and deletion policies truly match |
| Durable broker/outbox | Cleanup calls multiple services or cannot drop requests | Needs idempotency, retries, and dead-letter handling |

Not every alternative fully replaces events. For instance, TTL works well for caches but cannot call an API to cancel an external service subscription. A reconciliation job can detect expired records and emit cleanup requests to that service.

With Redis keyspace notifications, confirm the server permits the notification types Spring Session needs. Some managed Redis environments restrict CONFIG or leave notifications disabled. Spring Session auto-configuration may offer options to tell Boot to configure notifications, skip configuration, or leave setup to administrators; property names and values depend on the version. Do not assume simply adding the Redis module guarantees expiration events will always appear.

## 12. Safety When Deleting Data and Handling Errors

Cleanup usually runs after the original request has ended, so the worker must verify the scope of resources permitted for deletion itself. Never accept an arbitrary session ID from a public API and delete data based solely on that value.

Safety principles:

- Only internal listeners or trusted admin flows may create cleanup requests.
- Verify the session ID belongs to the application's namespace and module.
- Never write full cookies or session IDs to logs; use a hashed or truncated reference if correlation is needed.
- Restrict worker permissions across Redis, databases, and object storage.
- Avoid overly broad prefix deletions; scope precisely by session ID and resource type.
- Audit cleanup requests, statuses, attempt counts, and outcomes.
- If data has legal or audit retention requirements, apply a separate retention policy instead of deleting along with the session lifecycle.

If the repository is unavailable, logout requests must still follow security policy. Depending on architecture, invalidation may fail if the session store cannot be written/deleted; the application must report errors properly and avoid falsely confirming logout success. When emergency revocation is needed, add a durable denylist or account/session revocation state, provided that mechanism is checked on every authentication path.

## 13. Testing Delayed, Lost, and Duplicate Events

A test that only verifies a listener is invoked once is insufficient. Test realistic scenarios:

1. Publish SessionDeletedEvent for a session and confirm only that session's resources are deleted.
2. Publish SessionExpiredEvent delayed past expiration and confirm cleanup still succeeds.
3. Publish the same event twice and confirm the operation is idempotent.
4. Simulate worker failure after deleting part of the resources, rerun, and confirm it finishes cleanly.
5. Disable the listener or disconnect event delivery, then run scheduled reconciliation and confirm leftover resources are cleaned up.
6. Create two sessions for the same user, publish an event for the first session, and confirm the second session's resources remain intact.
7. Test missing metadata or previously deleted resources and confirm the worker handles them safely.
8. Simulate Redis not emitting keyspace expiration events or JDBC cleaning only in batches to confirm the fallback path works.
9. Verify requests using an invalidated session are rejected even while auxiliary resource cleanup is still pending.
10. Test retries, backoff, dead-letter handling, and alerts when an external service is unavailable long-term.

For Redis, write integration tests using notification settings similar to production. For JDBC, test cleanup queries, expiry indexes, and multiple concurrent workers. These tests catch false assumptions about event timing or repository event-publishing capabilities.

## 14. Observing and Operating Cleanup

Data cleanup is a background pipeline and requires structured metrics and logs. Useful metrics include:

- Counts of created, deleted, and expired events received by type.
- Latency from expected expiration time to cleanup completion.
- Pending, running, retrying, and dead-lettered request counts.
- Deleted resource counts and already-missing resource counts.
- Error counts by target service, resource type, and cause.
- Age of the oldest incomplete cleanup record.

Never log raw session IDs. Use a hashed correlation token or a cleanup request ID to link steps. Alert when backlogs grow continuously, cleanup latency exceeds SLA, or overdue uncleaned resources spike abnormally.

Operational thresholds can be set—for example, alerting when the oldest incomplete cleanup record lingers too long or retry counts exceed limits. Specific thresholds depend on volume, resource criticality, and datastore capacity.

## Conclusion

Spring Session lifecycle events help applications kick off resource cleanup when sessions are deleted or expire, yet emission capability and timing depend on the repository, configuration, and infrastructure. Redis expiration notifications can arrive late or be lost when listeners disconnect; JDBC may detect expired sessions through periodic cleanup tasks. Therefore, bind auxiliary resources to the session ID, persist needed metadata before the session vanishes, design idempotent cleanup, apply TTL to temporary data, and maintain scheduled reconciliation or durable queues as recovery paths. Keep access control dependent on valid session state, while auxiliary data cleanup completes safely via eventual consistency.
