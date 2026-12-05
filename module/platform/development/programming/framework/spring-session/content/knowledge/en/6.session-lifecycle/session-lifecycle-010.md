# Session Created, Deleted, Expired, and Destroyed Events

## Lesson Objectives

A session has a lifecycle from the moment it is created, used, and extended until it is deleted or expires. In a Spring Session application, lifecycle events allow other components to react when a session is created or terminated—for example, tracking active session counts, cleaning up auxiliary data, releasing resources, or updating operational metrics.

After this lesson, you will be able to:

- Distinguish session creation, active session deletion, session expiration, and session destruction events.
- Recognize Spring Session event classes such as `SessionCreatedEvent`, `SessionDeletedEvent`, `SessionExpiredEvent`, and `SessionDestroyedEvent`.
- Write listeners using @EventListener or equivalent listener mechanisms.
- Understand how Spring Session events are adapted into Servlet `HttpSessionListener` callbacks.
- Recognize how repositories, Redis keyspace notifications, and JDBC cleanup jobs affect event publication.
- Design listeners that are idempotent, safe in multi-instance deployments, and independent of exact expiration timing.
- Test creation, invalidation, expiration, and event handling flows in an integration environment.

## 1. Why Are Session Lifecycle Events Needed?

A session is more than a set of attributes stored in Redis or JDBC. It may also be tied to login state, temporary shopping cart info, multi-step workflow data, and various auxiliary resources.

When a session is created, the application may need to record the start time or initialize default data. When a session ends, the application may need to clear temporary state, revoke an association, or update operational counters.

If every controller had to manually call helper functions whenever creating or deleting a session, lifecycle logic would become scattered. Some sessions expire due to timeout or are deleted by administrative tasks without going through the application's logout endpoint. An event mechanism centralizes reactions into listeners.

For example, a session management application might need to:

- Record newly created sessions to measure new sessions over time.
- Update secondary state when a user logs out.
- Reclaim related temporary data when a session expires.
- Detect session termination to release separately managed resources.
- Emit signals to observability systems to monitor the session lifecycle.

Lifecycle events provide notification that a session was created or ended. They do not replace authentication, authorization, business transactions, or durable storage mechanisms.

## 2. Distinguishing Lifecycle Milestones

A session lifecycle typically includes these milestones:

1. **Creation**: the application or framework requests creating a new session.
2. **Usage**: subsequent requests send the session identifier, the repository restores the session, and the application reads or updates attributes.
3. **Renewal**: request activity may update the last accessed time and expiration deadline per configuration.
4. **Active deletion**: the application invalidates the session, an administrator deletes it, or the repository receives a delete command.
5. **Expiration**: the session is no longer considered valid after the configured inactivity period.
6. **Destruction**: the session state is terminated; Spring Session represents termination causes via specific event types.

Two common termination causes must be distinguished:

| Cause | Meaning |
|---|---|
| Deleted | An explicit deletion occurred, usually because the application called invalidate or the repository deleted by ID |
| Expired | The session exceeded its inactivity timeout or TTL and was recognized as expired by the repository |

Both represent session termination, yet their causes differ. An application may need to distinguish them for analytics or secondary rules. For instance, a user actively logging out is a different action from a session timing out due to inactivity.

Closing a browser window should not be equated with a session deletion event. The browser may stop sending the cookie, while data in Redis or JDBC can remain until timeout or cleanup runs.

## 3. Spring Session Events

Spring Session provides event classes in the `org.springframework.session.events` package. Key events include:

| Event | Meaning |
|---|---|
| `SessionCreatedEvent` | A new session was created |
| `SessionDeletedEvent` | A session was actively deleted or removed by the repository |
| `SessionExpiredEvent` | A session was recognized as expired |
| `SessionDestroyedEvent` | Base event class representing a terminated session |

`SessionDeletedEvent` and `SessionExpiredEvent` are subtypes of session destruction events. Therefore, a listener accepting `SessionDestroyedEvent` can handle both uniformly. If you need to distinguish the cause, listen to each specific subclass.

### SessionCreatedEvent

`SessionCreatedEvent` is published when a new session is created and processed by the repository according to the active implementation's mechanism. Listeners can use this event to record session creation or initialize auxiliary state.

The key piece of information is usually the Session ID. Never log the full ID to public logs, because it can be used as a bearer secret to continue the session.

### SessionDeletedEvent

`SessionDeletedEvent` represents a session being deleted. A common case is when the application calls:

~~~java
HttpSession session = request.getSession(false);

if (session != null) {
    session.invalidate();
}
~~~

When the deletion is processed by the repository, Spring Session can publish the corresponding deletion event. Listeners can detect that the session ended due to a delete operation.

### SessionExpiredEvent

`SessionExpiredEvent` represents session expiration. The typical cause is exceeding the configured inactivity interval or repository TTL.

The time a listener receives the event does not necessarily match the exact millisecond the timeout was reached. The repository may detect expiration on access, when Redis sends a keyspace notification, or when a cleanup task runs. Detection behavior depends on the repository type.

### SessionDestroyedEvent

`SessionDestroyedEvent` is the base class for session-ending events such as deleted and expired. This event provides the session identifier and session attribute information as supported by the implementation.

A listener handling the base class can centralize shared cleanup logic. If listeners are registered for both the base class and each subclass simultaneously, the same event can trigger multiple handlers. Clearly separate shared and specialized logic to avoid sending duplicate notifications or deleting data twice.

## 4. Listening to Events with @EventListener

Spring application events allow components to register handler methods without controllers calling listeners directly.

Example:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionCreatedEvent;
import org.springframework.session.events.SessionDestroyedEvent;

@Component
public class SessionLifecycleListener {

    @EventListener
    public void onSessionCreated(SessionCreatedEvent event) {
        String sessionId = event.getSessionId();

        // Record session creation event using a protected ID.
        recordSessionCreated(sessionId);
    }

    @EventListener
    public void onSessionDestroyed(SessionDestroyedEvent event) {
        String sessionId = event.getSessionId();

        // Clean up auxiliary state attached to the ended session.
        cleanupSessionState(sessionId, event.getSessionAttributes());
    }

    private void recordSessionCreated(String sessionId) {
        // Replace with an appropriate metrics or audit service.
    }

    private void cleanupSessionState(
            String sessionId,
            java.util.Map<String, Object> attributes) {
        // Replace with an idempotent cleanup operation.
    }
}
~~~

The example above illustrates listener organization. In real applications, do not log raw Session IDs. If event correlation is required, use a hashed reference or a separate correlation ID that does not allow session hijacking.

`SessionDestroyedEvent` exposes session attribute data per the Spring Session API. Read only the attributes needed for cleanup and avoid serializing or logging the entire attribute map, as it may contain sensitive data.

### Separating Handlers by Termination Cause

If the application needs to distinguish logout from timeout, register separate handlers:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;
import org.springframework.stereotype.Component;

@Component
public class SessionEndReasonListener {

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        // Handle deleted session.
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        // Handle expired session.
    }
}
~~~

In this example, do not also register a `SessionDestroyedEvent` handler performing the same secondary task for both types unless deduplication is in place. If shared handling is needed, extract an internal helper method and call it intentionally from the specific handlers.

## 5. Spring Session Events and HttpSessionListener

The Servlet API defines `HttpSessionListener` with two callbacks:

- `sessionCreated(HttpSessionEvent event)` when an HTTP session is created.
- `sessionDestroyed(HttpSessionEvent event)` when an HTTP session is destroyed.

This is a familiar listener interface in traditional Servlet applications. When using Spring Session, sessions are managed via a repository outside the Servlet container. Therefore, do not assume container callbacks will automatically reflect the full session lifecycle in Redis or JDBC.

Spring Session provides `SessionEventHttpSessionListenerAdapter` to translate Spring Session events into Servlet `HttpSessionListener` callbacks. This adapter lets you reuse existing Servlet listeners in a Spring Session-integrated application.

High-level flow:

~~~text
Redis / JDBC Session Repository
              |
              v
     Spring Session Event
              |
              v
SessionEventHttpSessionListenerAdapter
              |
              v
       HttpSessionListener
       /                \
sessionCreated()    sessionDestroyed()
~~~

When using the adapter, register the adapter and Servlet listeners in the manner required by your Spring Session version. The adapter translates Spring Session events to the Servlet model; it does not make every repository automatically emit every event type.

### Which Listener Should You Use?

| Need | Choice |
|---|---|
| Handle specific Spring Session events like expired and deleted | `@EventListener` with the corresponding event class |
| Reuse existing code implementing `HttpSessionListener` | `SessionEventHttpSessionListenerAdapter` |
| Logic needed only inside a logout endpoint | Call logout/cleanup service in the logout flow, while still handling sessions ending outside the endpoint |
| Durable auditing where events must not be lost | Use an appropriate durable audit or message/outbox mechanism; do not rely solely on in-memory application events |

## 6. How Repositories Affect Event Publication

How events are published depends on the `SessionRepository` implementation and storage configuration. Never assume all repositories share identical event capabilities or emission timing.

### Redis

Redis repositories can use Redis keyspace notifications to detect when session keys are deleted or expire. With index-based implementations, Spring Session can subscribe to keyspace events to publish corresponding application events.

Redis must be configured to allow the notification groups used by the implementation. A common configuration in Spring Session documentation for delete/expire events is:

~~~text
notify-keyspace-events Egx
~~~

Here, the configuration flags represent keyevent, generic command, and expired event notifications. Verify the exact settings against the Spring Session and Redis repository versions in use.

Some managed Redis services do not allow applications to run the CONFIG command. In that case, do not expect the application to alter Redis configuration itself. Administrators must enable notifications in the service configuration; the application can configure itself not to modify the server automatically as guided by the documentation for the version in use.

Redis keyspace notifications are delivered via publish/subscribe. This is not a durable message queue that replays every event after a consumer disconnects. If a listener is down at the moment an event is emitted, the application may miss that notification. Therefore, never use these events as the sole source for business requirements demanding lossless auditing.

### JDBC

The JDBC repository stores sessions in relational tables. Expiration typically relies on a stored expiry timestamp and a cleanup mechanism for overdue records. Events may be published when the implementation detects a session has expired or been deleted, though capability and timing depend on the repository and version.

Do not infer that a listener will be invoked the instant a row passes its expiry time. A periodic cleanup job or an incoming lookup request may be required for the repository to recognize the session has expired.

When choosing JDBC, inspect the API documentation for your exact version and write integration tests to confirm required events are actually published in your application's path.

### Custom Repositories

If implementing a custom `SessionRepository` or repository wrapper, clarify responsibility for event publication. A repository that only saves and returns sessions without publishing lifecycle events will not generate events for listeners automatically.

When writing a custom repository, ensure events accurately reflect successfully persisted operations, and avoid emitting an event before a session deletion transaction commits if listeners perform secondary work assuming the session is already deleted.

## 7. Expiration Events Do Not Necessarily Arrive at the Exact Timeout Moment

Session timeout normally expresses the maximum inactivity duration. Once the deadline passes, the session is no longer valid by policy. However, when a listener receives the event depends on how the repository detects expiration.

For example:

- Redis may emit an expired notification when the expired key is processed by the server.
- JDBC may require a cleanup task to remove overdue records.
- A repository may detect an expired session when the next request attempts to load the old ID.
- Some repositories or configurations do not provide full lifecycle events.

Therefore, do not use event arrival time to measure the exact moment a user stopped being active. If precise idle-time metrics are needed, store an activity timestamp or use dedicated telemetry.

Also avoid relying on expiration events to perform hard-deadline actions such as revoking access at an exact second. Session validity checks must rely on the repository and timeout policy at request processing time.

## 8. Listeners Must Be Idempotent and Multi-Instance Safe

In a multi-instance environment, events may be observed in multiple places depending on the repository, pub/sub mechanism, and configuration. An event handler might also be retried by an external system or triggered multiple times via different paths.

**Idempotent** means executing the same operation multiple times yields the same final result as executing it once. Listeners should be designed around this principle.

For example, deleting auxiliary records by session ID should be callable multiple times without causing business errors. If sending emails or notifications, use a deduplication key or a processed-event record.

Guidelines:

- Never assume a listener runs exactly once across the entire cluster.
- Never use an in-memory counter on a single instance as a cluster-wide session metric.
- Never use a local lock to guard tasks processed across multiple instances.
- If duplicate processing must be prevented, use a shared lock or idempotency table.
- Avoid long network calls or blocking operations inside listeners if they can stall event dispatch.
- If offloading listener work asynchronously, pass needed event data safely without depending on an expired session object.

Session-ending events should not be the only place updating critical business data. For instance, on user logout, the logout flow should revoke authentication state as the primary mechanism. Listeners can handle secondary tasks such as analytics, cache eviction, or telemetry.

## 9. Do Not Use Lifecycle Events in Place of Durable Auditing

Spring application events are useful for decoupling components within an application. However, in-process event listeners do not inherently provide durable delivery guarantees.

If the application crashes, a listener fails, or a Redis notification is dropped, some secondary tasks may never execute. For requirements involving auditing, finance, or compliance, use a durable persistence mechanism.

Options include:

- Writing the audit event in the same transaction as the business operation whenever possible.
- Using a transactional outbox to store events to be published atomically with data changes.
- Using a message broker with durable storage, acknowledgements, and proper retries.
- Running a periodic reconciliation job to catch uncleaned auxiliary data.
- Recording event processing state with an idempotency key.

For example, on logout, the application can invalidate the session and record the audit entry inside the business flow. A `SessionDeletedEvent` listener can evict an auxiliary cache; if the cache wasn't cleared due to a listener error, a reconciliation task or cache TTL can clean it up afterward.

## 10. Testing Creation, Deletion, and Expiration Events

Tests should isolate each termination cause and use a real repository when verifying repository-dependent behavior.

### Testing Session Creation

1. Start an application context with Spring Session enabled.
2. Send a request causing the application to call `getSession()`.
3. Wait for or collect `SessionCreatedEvent`.
4. Verify the event contains the new session identifier.
5. Verify the response returns a cookie or header per the configured resolver.

Do not simply instantiate `new MockHttpSession()` and conclude the Spring Session repository published an event. A mock Servlet session does not represent the full repository flow.

### Testing Active Deletion

1. Create a session and store an attribute.
2. Send a logout request or call invalidate in the test.
3. Verify the repository no longer returns the session for the old ID.
4. Verify `SessionDeletedEvent` or the corresponding event is published per implementation.
5. Verify the cleanup listener produces the intended side effect only once.

### Testing Expiration

To test timeouts, avoid merely running a long `Thread.sleep` and expecting the event at the exact millisecond. Instead:

- Configure a short timeout in the test.
- Use a real repository or corresponding integration test setup.
- Wait with bounded polling/assertions rather than a long fixed sleep.
- Verify the session can no longer be loaded after the deadline.
- Verify the expiration event if supported by the repository with proper notification/cleanup configuration.
- Isolate namespaces or database tables per test so tests do not interfere with each other.

### Testing Idempotent Listeners

Publish the same event type or invoke the cleanup task multiple times in a test and verify the final state remains correct. If the listener publishes messages, test deduplication keys and retry state.

## 11. Example Service Organization for Lifecycle Handling

Avoid placing all business logic directly inside listeners. A listener should delegate to a dedicated service:

~~~java
import org.springframework.stereotype.Service;

@Service
public class SessionCleanupService {

    public void cleanup(String sessionId) {
        // Examples:
        // - Clear auxiliary cache bound to the session.
        // - Remove temporary associations.
        // - Mark secondary state as ended.
        //
        // Operation must be idempotent.
    }
}
~~~

The listener can invoke the service:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionDestroyedEvent;
import org.springframework.stereotype.Component;

@Component
public class SessionCleanupListener {

    private final SessionCleanupService cleanupService;

    public SessionCleanupListener(SessionCleanupService cleanupService) {
        this.cleanupService = cleanupService;
    }

    @EventListener
    public void onSessionDestroyed(SessionDestroyedEvent event) {
        cleanupService.cleanup(event.getSessionId());
    }
}
~~~

In production, the service must handle cases where auxiliary data is already gone, an auxiliary store is temporarily unavailable, or the event arrives multiple times. If failures must be retried, route the task through an appropriate retry/durable messaging mechanism rather than throwing an exception and hoping the event is redelivered.

## 12. Common Pitfalls

**Listening only to `SessionDeletedEvent` and ignoring timeouts.**  
Expired sessions have a different cause from active deletions. If you need to handle all termination cases, handle `SessionExpiredEvent` as well or use the base class `SessionDestroyedEvent`.

**Assuming `SessionDestroyedEvent` is a separate event fired only on container shutdown.**  
It is the base class in Spring Session's event hierarchy for termination events such as deleted and expired. It does not mean the JVM or application is shutting down.

**Assuming closing the browser immediately triggers a destroyed event.**  
Closing the browser does not send a reliable logout signal. Sessions typically end via timeout or server-side invalidation/deletion.

**Redis does not emit expiration events.**  
Check keyspace notifications, Redis configuration permissions, repository type, and listener containers. On managed Redis services, notifications may need to be enabled in server settings.

**Listener processes the same session twice.**  
Check whether listeners exist for both `SessionDestroyedEvent` and a subclass, and account for multiple instances or retry mechanisms. Design for idempotency and deduplication.

**Listeners slow down requests.**  
Offload heavy work from callbacks, use an appropriate executor or message broker, and monitor asynchronous processing errors.

**Using events to revoke permissions at an exact wall-clock deadline.**  
Expiration events can arrive late depending on the repository. Check session validity at request time rather than relying on when a listener receives notification.

**Logging all session attributes.**  
Attributes may contain personal data or secrets. Log only minimal metadata and mask sensitive data.

## 13. Self-Check

1. What does `SessionCreatedEvent` represent?
2. How does `SessionDeletedEvent` differ from `SessionExpiredEvent` in cause?
3. Why can `SessionDestroyedEvent` be used to handle session termination cases uniformly?
4. How does `HttpSessionListener` differ from Spring Session listeners?
5. What role does `SessionEventHttpSessionListenerAdapter` play?
6. Why is an expiration event not necessarily received at the exact millisecond the session timeout is reached?
7. What do Redis keyspace notifications help detect?
8. Why should Redis pub/sub lifecycle events not be used as the sole audit source?
9. What problem do idempotent listeners solve in multi-instance setups?
10. What should be tested to verify that a repository genuinely emits expiration events?

### Answer Hints

1. It represents a newly created session.
2. Deleted reflects a delete operation; expired reflects a session that exceeded its time policy.
3. It is the base event class for termination events such as deleted and expired.
4. `HttpSessionListener` is a Servlet API callback; Spring Session listeners receive events published by Spring Session's session management mechanism.
5. The adapter translates Spring Session events into `HttpSessionListener` callbacks so existing Servlet listeners can be reused.
6. The repository may detect expiration when a notification arrives, a request accesses the session, or a cleanup job runs.
7. They help the repository detect session keys being deleted or expiring according to configuration.
8. Pub/sub is not a durable message store that replays missed events after a consumer disconnects.
9. They ensure repeating the same task does not create duplicate business side effects.
10. Use a real repository, configure appropriate timeouts/notifications/cleanup, verify the session cannot be loaded, and verify the expiration event is received.

## Conclusion

Spring Session represents the session lifecycle through events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`. The two termination events are subtypes of `SessionDestroyedEvent`, allowing applications to handle them uniformly or distinguish causes. In Servlet applications, `SessionEventHttpSessionListenerAdapter` converts Spring Session events into `HttpSessionListener` callbacks.

Event emission capability and delivery timing depend on the repository, Redis keyspace notifications configuration, or JDBC cleanup mechanisms. Keep listeners concise, idempotent, and protective of Session IDs and sensitive data. For business requirements needing durable auditing or guaranteed delivery, use transactions, an outbox, or an appropriate message broker rather than relying solely on application events.
