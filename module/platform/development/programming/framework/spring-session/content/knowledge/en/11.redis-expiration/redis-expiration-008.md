# Listening to SessionDestroyedEvent and Reclaiming External Resources

## Lesson Objectives

A session can own or be linked to resources outside the session store: WebSocket connections, presence state, subscriptions, temporary data, business locks, or tracking records. When the session is deleted or expires in Redis, those resources also need to be reclaimed to avoid leaks and orphaned state.

Spring Session provides `SessionDestroyedEvent` so applications can react when a session ends. This lesson focuses on how to listen for the event, identify resources to clean up, handle delayed or duplicate events, and design fallback mechanisms when Redis expiration notifications are not received.

After this lesson, you will be able to:

- Explain `SessionDestroyedEvent` and its relationship with deletion and expiration events.
- Register a listener with `@EventListener` in a Spring application.
- Associate external resources with a Session ID and reclaim them idempotently.
- Distinguish synchronous cleanup, asynchronous cleanup, and processing via a message broker.
- Understand the role of Redis keyspace notifications in detecting session expiration.
- Design fallback TTLs, reconciliation jobs, and tests for multi-instance systems.
- Avoid using lifecycle events as the sole mechanism for business flows requiring no data loss.

## 1. Why Does Ending a Session Require Reclaiming External Resources?

Spring Session manages session data in a repository such as Redis. However, a real-world application can create additional resources in other systems throughout a session's lifecycle.

For example, when a user logs in and opens a live monitoring page:

- The application creates a session in Redis.
- The user opens a WebSocket connection.
- A presence service marks the session as online.
- A notification service registers a subscription tied to the session.
- A process creates temporary data or a lock supporting an ongoing operation.

When the user logs out, the session is invalidated. When the user leaves without logging out, the session can expire after an inactivity period. If resources outside Redis are not cleaned up, they can outlive the original session.

Common consequences:

- The WebSocket connection stays open even though the authenticated session has ended.
- The user still appears online in the presence system.
- Subscriptions continue receiving unnecessary notifications.
- Temporary data, locks, or linked records are left behind.
- Connection counters and metrics inaccurately report active users.

`SessionDestroyedEvent` lets the application recognize that a session has ended and initiate reclamation for resources attached to that session.

Crucially, the event is only a lifecycle signal. It does not automatically close sockets, delete subscriptions, or reclaim resources in other systems. The application must implement listeners and services to perform those actions.

## 2. What Is SessionDestroyedEvent?

Spring Session provides lifecycle events in the `org.springframework.session.events` package. Two key termination events are:

- `SessionDeletedEvent`: the session was deleted, usually because the application invalidated it or the repository executed a delete operation.
- `SessionExpiredEvent`: the session was detected as expired according to the time policy.

Both are concrete subtypes of `SessionDestroyedEvent`. Therefore, a listener accepting the base class can handle session termination cases uniformly.

| Event | Common scenario | Cleanup meaning |
|---|---|---|
| `SessionDeletedEvent` | User logs out, administrator deletes session | Reclaim resources attached to the deleted session |
| `SessionExpiredEvent` | Session exceeds inactivity timeout or TTL | Reclaim resources attached to the expired session |
| `SessionDestroyedEvent` | Base event class for termination cases | Common entry point for cleanup |

The session creation event `SessionCreatedEvent` is not a termination event and does not replace `SessionDestroyedEvent`.

### What Information Does the Event Provide?

Spring Session events typically provide the Session ID via `getSessionId()` and may provide session attributes via `getSessionAttributes()` depending on the version's API.

The Session ID is a convenient correlation key for locating auxiliary resources. However, never write this ID into public logs because it can act as a bearer credential to resume the session.

Read only the attributes you need. Never serialize or log full session attributes into logs or messages if they can contain credentials, personal data, or large objects.

### Distinguishing Termination Causes

If you only need general resource cleanup, a listener for `SessionDestroyedEvent` is usually sufficient. If you need to record the termination reason, you can listen separately for `SessionDeletedEvent` and `SessionExpiredEvent`.

Avoid registering both a base-class listener and a subclass listener and executing the same work twice. Spring's event listener matching includes supertypes; a subclass event can trigger both handlers.

One way to organize this is a shared cleanup service, with specific listeners passing in the Session ID and reason. If multiple handlers exist, the service must be idempotent so repeated calls do not cause harmful side effects.

## 3. Flow from Redis Expiration to the Listener

With a Redis repository that supports session events, Spring Session can receive notifications from Redis keyspace notifications when session-related keys are deleted or expire.

Conceptual flow:

~~~mermaid
sequenceDiagram
    participant A as Spring Application
    participant R as Redis Session Repository
    participant D as Redis
    participant L as Session Lifecycle Listener
    participant X as External Resource Service

    A->>R: Create or update session
    R->>D: Save session and TTL
    Note over D: Session key expires
    D-->>R: Keyspace expiration notification
    R->>L: Publish SessionExpiredEvent
    L->>X: Reclaim resources by Session ID
    X-->>L: Acknowledgement or processing result
~~~

On logout, the repository can publish a deletion event when the application invalidates the session. On automatic expiration, Redis must emit the notification the repository listens for.

Not every Redis repository or configuration emits events the same way. This capability is typically tied to an index/event-capable repository such as `RedisIndexedSessionRepository` and corresponding listener configuration. Verify your application's actual repository and Spring Session version.

### Redis Keyspace Notifications

Redis keyspace notifications are a publish/subscribe mechanism announcing changes on keys. To receive expiration events, Redis must have the corresponding notification group enabled.

A common configuration in Spring Session documentation is:

~~~text
notify-keyspace-events Egx
~~~

These configuration characters represent keyevent notifications, generic commands, and expired events. Verify the exact configuration against the documentation of the Spring Session/Redis version in use.

You can check the configuration on self-managed Redis with:

~~~text
CONFIG GET notify-keyspace-events
~~~

Some managed Redis services do not allow applications to run `CONFIG SET`. In that case, an administrator must enable notifications via the provider's service settings or control plane. Do not assume the application can change server configuration on its own.

If keyspace notifications are not enabled or the listener misses notifications, session data can still expire by TTL, yet cleanup listeners may not run. This is why fallback mechanisms are needed for external resources.

## 4. Registering a Listener with @EventListener

A Spring component can receive `SessionDestroyedEvent` using `@EventListener`.

Minimal listener example:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionDestroyedEvent;
import org.springframework.stereotype.Component;

@Component
public class SessionDestroyedListener {

    private final SessionResourceCleanupService cleanupService;

    public SessionDestroyedListener(
            SessionResourceCleanupService cleanupService) {
        this.cleanupService = cleanupService;
    }

    @EventListener
    public void onSessionDestroyed(SessionDestroyedEvent event) {
        String sessionId = event.getSessionId();

        cleanupService.cleanupBySessionId(sessionId);
    }
}
~~~

The listener only receives the event, extracts the identifier, and delegates work to a service. This structure separates Spring Session integration from the application's cleanup rules.

A service can manage the reclamation operations:

~~~java
import org.springframework.stereotype.Service;

@Service
public class SessionResourceCleanupService {

    private final SessionResourceRepository resourceRepository;

    public SessionResourceCleanupService(
            SessionResourceRepository resourceRepository) {
        this.resourceRepository = resourceRepository;
    }

    public void cleanupBySessionId(String sessionId) {
        resourceRepository.deleteAllBySessionId(sessionId);
    }
}
~~~

`SessionResourceRepository` is an application-defined abstraction for deleting auxiliary resource records by Session ID. It may be a JDBC repository, a dedicated Redis key namespace, or a client calling a resource management service.

The example above illustrates structure only. In a real system, implement a repository suited to the resource type and ensure deletion operations can run multiple times safely.

### Listening Specifically for Expiration Events

If the application only wants to react to expired sessions, it can listen for `SessionExpiredEvent`:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionExpiredEvent;
import org.springframework.stereotype.Component;

@Component
public class SessionExpiredListener {

    private final SessionResourceCleanupService cleanupService;

    public SessionExpiredListener(
            SessionResourceCleanupService cleanupService) {
        this.cleanupService = cleanupService;
    }

    @EventListener
    public void onSessionExpired(SessionExpiredEvent event) {
        cleanupService.cleanupBySessionId(event.getSessionId());
    }
}
~~~

If a `SessionDestroyedEvent` listener already performs the same cleanup, do not add this expiration listener without preventing duplicate execution. Choose one shared entry point or split tasks cleanly by termination reason.

## 5. Associating External Resources with Session ID

To reclaim resources when a session ends, the application needs to know which resources belong to which Session ID.

A common pattern is storing a mapping:

| Session ID | Resource type | Resource identifier |
|---|---|---|
| session-A | WebSocket | connection-101 |
| session-A | Presence | user-presence-42 |
| session-A | Subscription | subscription-8 |
| session-B | WebSocket | connection-205 |

When receiving an event for `session-A`, the cleanup service looks up mappings for that ID and reclaims the corresponding resources.

### Creating Mappings When Resources Are Opened

For example, when a WebSocket connection is authenticated with a session, the application can record the link between the Session ID and connection ID:

~~~java
public void registerConnection(
        String sessionId,
        String connectionId) {
    resourceRepository.save(sessionId, "WEBSOCKET", connectionId);
}
~~~

When the socket closes normally, the application should delete the mapping immediately as well. The session destroyed event serves as an additional reclamation path when a client disconnects unexpectedly or the session expires.

Never store live socket objects, threads, executors, or real connections inside session attributes. Store only identifiers or small metadata in an application-managed registry.

### Scoping by Session or by User?

A user may log in from multiple devices or browsers. Each device can have its own session. If cleanup keys off user ID, logging out on one device could inadvertently close connections on other devices.

Typically:

- Use Session ID to reclaim resources belonging to that specific session.
- Use user ID for statistics or account-wide policies.
- Only clean up by user ID when business rules require logging out all sessions or revoking all user connections.

Do not confuse a single session with an entire user account.

## 6. Example: Reclaiming WebSockets and Presence State

Suppose an application has a connection management service. Each WebSocket connection is linked to an authenticated Session ID.

When the session ends, the listener can instruct the service to close connections registered under that ID:

~~~java
@Service
public class WebSocketCleanupService {

    private final SessionConnectionRegistry registry;

    public WebSocketCleanupService(SessionConnectionRegistry registry) {
        this.registry = registry;
    }

    public void closeConnectionsForSession(String sessionId) {
        var connectionIds = registry.findConnections(sessionId);

        for (String connectionId : connectionIds) {
            registry.closeIfOpen(connectionId);
        }

        registry.removeSessionMappings(sessionId);
    }
}
~~~

In a single-instance environment, the registry might live in memory. When the application runs multiple instances, however, the WebSocket connection may be held by a different instance.

A listener running on App A cannot directly close a socket living in App B's memory. You need a sharing or routing mechanism:

1. A shared registry stores Session ID, connection ID, and the instance holding the socket.
2. The cleanup service dispatches a command to the instance owning the connection.
3. That instance closes the local socket and confirms status.
4. The mapping is deleted or marked reclaimed.

You can use a message broker, pub/sub, a distributed registry, or a connection manager service to route commands to the right instance.

### Presence and Subscriptions

Presence resources can often be represented by a mapping or lease with a TTL. When the session expires, the listener deletes the mapping; the TTL acts as an extra safeguard if the event is missed.

Subscriptions to a message broker should also be managed by a revocable identifier. When the session ends, the cleanup service cancels the subscription and removes the mapping. If the subscription lives in an external service, use an idempotent API so cancellation commands can be resent if needed.

## 7. Cleanup Must Be Idempotent

In a distributed system, never assume an event is processed only once. Several scenarios can occur:

- The event is redelivered or a listener receives a duplicate.
- Two paths request cleanup concurrently, such as logout and expiration.
- The external service deleted the resource, but the response was lost.
- An instance finished processing, but failed before recording the outcome.
- A retry task resends the delete command.

Idempotent means invoking the same operation multiple times leaves the system in the exact same final state.

For example, deleting mappings by Session ID should tolerate the case where no mappings remain. Connection-closing APIs should succeed even if the connection is already closed. Subscription-canceling APIs should accept a nonexistent subscription.

A design rule:

~~~java
public void cleanupBySessionId(String sessionId) {
    // DELETE ... WHERE session_id = ? is a repeatable operation.
    resourceRepository.deleteAllBySessionId(sessionId);

    // Cancel subscription by ID; no error if already canceled.
    subscriptionService.cancelAllForSession(sessionId);
}
~~~

If an operation is not idempotent, use a deduplication lock or store processing state by event key. Do not rely on an in-memory boolean flag in one instance because other instances cannot see it.

### Avoiding Accidental Deletion of a New Session's Resources

If a Session ID changes after login or privilege escalation, the application must understand whether resource mappings are tied to the old ID or the new ID. Do not assume an ID change always equates to logout or session destruction.

If resource mappings must survive an ID change, update mappings during the ID rotation flow or use a stable internal correlation ID throughout the logical lifecycle. Cleanup of the old session must never mistakenly delete resources transferred to the new identifier.

## 8. Do Not Perform Slow Work Directly Inside the Listener

A listener may be invoked on Spring's event-processing thread or on the thread receiving notifications from the repository. If the listener performs many synchronous network calls, event processing time increases and can stall the notification intake flow.

Cleanup tasks should be classified:

| Work type | Appropriate handling |
|---|---|
| Deleting a small mapping in the same database | Can be handled directly if the operation is fast |
| Deleting many records or secondary caches | Delegate to a service with timeouts and metrics |
| Calling external APIs or closing sockets on another instance | Dispatch a command to a worker or message broker |
| Mandatory business work that cannot lose messages | Use durable messaging, retries, and reconciliation |
| Work that can finish via TTL | Use TTL as fallback; events only accelerate reclamation |

You can use `@Async` for work that does not require durable delivery guarantees, but understand that an in-memory executor is not a message broker. If the application stops before the task runs, the task can be lost.

Example illustrating only offloading work to an executor:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class AsyncSessionCleanupService {

    @Async
    public void cleanup(String sessionId) {
        // Perform time-bounded and idempotent cleanup.
    }
}
~~~

To use `@Async`, the application must enable async processing and configure an appropriate executor. For critical tasks, publish a command to a durable queue instead of relying solely on an async executor.

## 9. Redis Expiration Events Are Not Durable Messages

Redis keyspace notifications are emitted via publish/subscribe. This mechanism helps applications learn that a key expired or was deleted, but it is not a durable event log capable of replaying everything when a consumer disconnects.

If the listener container or application is down when a notification is emitted, the cleanup event can be missed. In that case, the session key still expires, while external resources may remain alive.

Therefore, combine events with fallback measures:

- Set TTLs on auxiliary resources when those resources can expire on their own.
- Use bounded leases instead of infinite-lifetime presence records.
- Run a reconciliation job to locate mappings attached to sessions that are no longer valid.
- Provide retryable and idempotent cleanup APIs.
- Track counts of received events, successful cleanups, errors, and latency.
- If delivery guarantees are needed, offload work to a message broker or durable outbox.

### Fallback TTL for Auxiliary Resources

For example, a presence mapping can have a short TTL and be renewed while the session stays active. If the listener misses the event, the mapping still expires automatically.

~~~text
Session TTL:       30 minutes
Presence lease:    35 minutes
Cleanup event:     Delete presence immediately when session ends
Reconciliation:    Find and clean up leftover overdue mappings
~~~

Illustrative durations must be chosen to match product requirements. A resource TTL should not be shorter than the duration the application allows a user to stay normally active, or auxiliary state could vanish while the session is still valid.

## 10. Error Handling and Retries

Cleanup can fail because an external service is unavailable, times out, hits network errors, or the mapping data no longer exists.

A handling strategy should specify:

1. Which errors are retryable, such as transient timeouts or HTTP 5xx.
2. Which errors need no retry, such as a resource already deleted.
3. Retry counts and backoff intervals.
4. How completed commands are recorded.
5. How persistently failing tasks move to a dead-letter queue or reconciliation list.
6. Metrics and alerts for backlogged cleanups.

Never retry indefinitely inside the listener. Synchronous retries can tie up processing threads and stall the listener container. For external work, emitting a command with an idempotency key to a worker is usually easier to control.

A cleanup event can be represented as a small command:

~~~java
public record CleanupSessionResources(String sessionId) {
}
~~~

The command should carry only the data needed to locate resources. Do not send full session attributes if workers do not need them.

If using a message broker, messages may be delivered multiple times. Consumers must remain idempotent and mark completion only after processing succeeds according to system policy.

## 11. Event Listener Registration and Redis Checks to Verify

For expiration-event cleanup to work, verify the entire path:

- The application uses a Redis repository that supports publishing the required session events.
- Redis keyspace notifications for expiration are enabled.
- The listener container and connection to Redis are healthy.
- The Spring application context has registered the listener.
- Session timeouts and TTLs are configured accurately.
- The listener uses the right event class and extracts the Session ID properly.
- The resource registry stores mappings keyed by Session ID.
- The cleanup service is repeatable and uses reasonable timeouts.

Do not conclude the listener ran merely because a Redis key disappeared. Observe the event and verify actual external resource state.

## 12. Testing SessionDestroyedEvent and Cleanup

Include unit tests for the cleanup service and integration tests for events emitted by the repository.

### Unit Tests for the Cleanup Service

Test cases to cover:

- Multiple resources attached to one Session ID.
- Zero resources attached.
- Resources already deleted earlier.
- Same cleanup command called multiple times.
- An external service failing temporarily.

Ensure repeated invocations produce no business errors and never delete resources belonging to another session.

### Integration Test for Deleted Sessions

1. Start the Spring context with Spring Session Redis.
2. Create a session and write attributes.
3. Register a test listener to capture events.
4. Call invalidate or the logout endpoint.
5. Verify the deletion or destroyed event is received per repository behavior.
6. Verify the resource registry no longer holds resources tied to that Session ID.

### Integration Test for Expired Sessions

1. Use real Redis or Testcontainers.
2. Configure a short timeout in the test.
3. Ensure Redis keyspace notifications are enabled.
4. Create a session and record a resource mapping with a TTL.
5. Wait with bounded timeout until the expiration event is received.
6. Verify cleanup ran and external resources were reclaimed.
7. If the repository in use does not publish events, verify session expiration behavior and document the support boundary.

Use bounded polling or an await utility rather than a single fixed sleep assuming the event has already arrived. When Redis emits a notification can differ from when the TTL deadline arrives.

### Multi-Instance Integration Test

Start two application instances sharing Redis. Create a session on App A, register a resource on App B or a shared resource service, then let the session expire. Verify the event is handled and the cleanup command reaches the right instance or service owning the resource.

This test is especially critical for WebSockets or local connections, because a listener on one instance cannot directly access another instance's memory.

## 13. Common Mistakes

**Cleaning up only on logout.**  
Sessions can expire without going through the logout endpoint. Handle expiration events as well or maintain a reconciliation mechanism.

**Assuming every Redis repository emits the same events.**  
Event emission depends on implementation and configuration. Verify your repository and write integration tests.

**Redis does not emit expiration notifications.**  
Check keyspace notification configuration and Redis admin privileges. Managed Redis may require enabling via the control plane.

**Listener deletes resources for the whole user.**  
One user can have multiple sessions. Cleanup should usually be scoped by Session ID.

**Listener makes synchronous external API calls and hangs.**  
Set timeouts, keep listener work minimal, and offload long tasks to workers or a message broker.

**Event is missed and resources live forever.**  
Use fallback TTLs/leases, reconciliation jobs, and metrics tracking orphaned resources.

**Duplicate cleanup runs cause failures.**  
Design idempotent operations, using idempotency keys or shared processing state.

**Using SessionDestroyedEvent as a substitute for logout auditing.**  
Expiration and deletion events have different causes; application events also lack durable persistence. Critical audits should be recorded in the business flow or a separate durable mechanism.

## 14. External Resource Cleanup Design Checklist

Before deploying, confirm:

- Which resources are linked to a session?
- Where is the mapping stored and can it be queried by Session ID?
- Can the resources expire on their own via a TTL or lease?
- Does the listener receive both explicit deletion and expiration?
- Have Redis keyspace notifications been enabled and tested?
- Is cleanup idempotent?
- Does the listener make long network calls?
- Could resources reside on a different instance?
- Is there a message broker or retry mechanism for critical tasks?
- Is there a reconciliation job to clean up orphaned resources?
- Are metrics, Session-ID-masked logs, and cleanup failure alerts in place?

## 15. Self-Check

1. What does `SessionDestroyedEvent` represent?
2. How do `SessionDeletedEvent` and `SessionExpiredEvent` differ?
3. Why can a listener for the base class handle multiple session termination types uniformly?
4. What do Redis keyspace notifications help detect?
5. Why are expiration events not durable messages?
6. How do you associate a WebSocket or subscription with a session?
7. Why should cleanup be idempotent?
8. Why cannot a listener on App A directly close a socket held in App B's memory?
9. What scenarios do fallback TTLs and reconciliation jobs help handle?
10. When should cleanup be offloaded to a message broker?
11. Why should Session IDs or full session attributes never be written to logs?
12. What should you test to verify external resources are reclaimed when a session expires?

### Suggested Answers

1. It is the event class representing that a session has ended.
2. Deleted usually stems from explicit deletion or invalidation; expired stems from the session exceeding its inactivity limit.
3. Both concrete termination events are subtypes of the base class, so a listener can receive both via the parent type.
4. They allow applications to receive notifications when Redis keys are deleted or expire, if configured appropriately.
5. Pub/sub does not store events for complete replay when a consumer loses its connection.
6. Store a mapping from Session ID to connection ID or resource ID in a registry accessible from whichever instance performs cleanup.
7. Because events or commands can be processed repeatedly, retried, or arrive from multiple paths.
8. The socket belongs to App B's memory and runtime; App A must send a command via a registry or message broker to the owning instance.
9. They help reclaim resources when events are missed or cleanup does not finish.
10. When cleanup calls external services, requires retries, or cannot afford dropped tasks.
11. Session IDs are bearer secrets; session attributes may contain sensitive data.
12. Use real Redis, enable notifications, create session/resource mappings, wait for the event, verify cleanup, and test retries/idempotency.

## Conclusion

`SessionDestroyedEvent` is the integration point for applications to reclaim resources tied to a session after it is deleted or expires. A listener can receive the event with `@EventListener`, extract the Session ID, and hand the work off to a cleanup service. Resources such as WebSockets, presence, subscriptions, and temporary data must be clearly linked to the Session ID for properly scoped reclamation.

In a Redis environment, expiration events depend on an event-capable repository and keyspace notification configuration. Because pub/sub notifications can be missed, critical cleanup must be idempotent and paired with fallback TTLs or leases, retries, and reconciliation. For resources residing on another instance or external service, route commands through a registry or message broker; never let a synchronous listener execute prolonged network work. Events enable prompt reclamation, while session validity checks and durable persistence must still be designed separately.
