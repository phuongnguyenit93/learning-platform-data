# Dependence on Event-Emitting Repositories and Notification Latency

In a Spring application using WebSocket, a connection can outlive many typical HTTP requests. Spring Session manages login sessions and can link the HTTP session to WebSocket connections so that when a user logs out or a session expires, associated connections are closed. This mechanism depends on the `SessionRepository`'s ability to emit events, how events are delivered to instances, and when listeners receive notifications.

Not every repository emits full lifecycle events, and not every event-emission mechanism guarantees messages are delivered exactly once or right on time. In multi-instance deployments, you must distinguish events inside a single application context from notifications transmitted across nodes. This is the foundation for designing WebSocket cleanup, handling latency, and protecting resources when notifications are lost.

## 1. Why Does WebSocket Need to Know the HTTP Session Lifecycle?

A WebSocket connection typically begins with an HTTP handshake. The browser sends the session ID cookie during the handshake; once the connection is upgraded, subsequent WebSocket messages do not necessarily create new HTTP requests. If the user logs out in another tab or the session expires in the repository, the existing WebSocket connection may remain open.

Spring Session WebSocket integration links the session ID to the WebSocket connection. When a session deletion or expiration event occurs, the registry manager can look up WebSocket connections belonging to that session and request to close them. In Spring Session integration, common components include:

- `SessionRepositoryMessageInterceptor`: connects the Spring Session lifecycle with WebSocket/STOMP handshakes and inbound messages; the interceptor stores the session ID in WebSocket session attributes and updates session activity on inbound messages.
- `WebSocketRegistryListener`: listens for session destruction events and coordinates closing WebSocket connections registered with the corresponding session.
- `SessionDestroyedEvent` along with specific events such as `SessionDeletedEvent` and `SessionExpiredEvent`: represent explicit session deletion or expiration.

Class names, registration approaches, and extension points may vary across Spring Session versions. Use the WebSocket integration configuration supported in your running release and verify that listeners/interceptors are actually registered in the application context.

## 2. Event Flow from Repository to WebSocket Connection

Overview flow when a user logs out or a session expires:

```mermaid
sequenceDiagram
    participant Client as Browser
    participant NodeA as Instance A
    participant Repo as SessionRepository
    participant Bus as Event transport
    participant NodeB as Instance B
    participant WS as WebSocket registry

    Client->>NodeA: Logout / session deleted
    NodeA->>Repo: deleteById(sessionId)
    Repo-->>NodeA: SessionDeletedEvent / SessionDestroyedEvent
    Repo->>Bus: Publish notification if repository supports distribution
    Bus-->>NodeB: Session lifecycle notification
    NodeB->>WS: Find connections bound to session
    WS-->>Client: Close WebSocket connection
```

This diagram illustrates the case with an inter-node event transport. If the repository only publishes a Spring `ApplicationEvent` within the JVM, the event reaches only listeners in the emitting instance. Other instances do not automatically receive that event. A repository or distributed messaging mechanism is needed to notify the node holding the socket.

WebSocket registries are usually kept local on the instance owning the connection. Therefore, if a user connects a WebSocket to node B yet logs out via node A, node B must receive the session destruction notification to close its socket.

## 3. Event-Emitting Repositories vs. Session-Only Repositories

`SessionRepository` is a storage abstraction; implementing this interface does not automatically guarantee all events are emitted and distributed identically. Event capability depends on the implementation, version, configuration, and backend.

| Repository/mechanism | Behavior to verify |
|---|---|
| Redis indexed session repository | Can use Redis keyspace notifications to emit events when sessions are deleted/expire; requires active notification config and listeners |
| Redis repository without corresponding indexed/event flow | Do not assume it has the same expiration events or lookup capabilities as an indexed repository |
| JDBC session repository | May emit events during repository operations or cleanup depending on implementation; Spring application events on one node do not broadcast to other nodes by default |
| Custom repository | Must define which events are emitted, emission timing, semantics, and cross-node distribution |
| External event bus | Can broadcast to multiple instances, but requires designing delivery, retries, retention, and idempotency |

Before relying on events to close WebSockets, answer these questions:

1. Does the repository emit `SessionDeletedEvent` on `invalidate()` or `deleteById()`?
2. Does the repository emit `SessionExpiredEvent` when the idle timeout threshold is reached?
3. Is the event emitted when session expiration is detected, when cleanup deletes physical data, or at another time?
4. Is the event published only within the JVM or delivered to every instance?
5. When an application loses connection to the event transport, are messages retained for replay?
6. Do listeners restart and re-subscribe after Redis failover or network interruptions?

Do not infer event capabilities merely from a repository's ability to find and delete sessions. Check documentation for your exact repository implementation and run integration tests against a real backend.

## 4. Spring Session Events Differ from Distributed Notifications

Spring application events are an in-context publish/subscribe mechanism. For example, a repository can publish `SessionDeletedEvent`; an `@EventListener` in the same instance receives it. This mechanism is useful for metrics, auditing, or node-internal cleanup.

In a multi-instance deployment, each JVM has its own application context. An event published on node A does not automatically appear on node B. To close a socket living on B, there must be a cross-node notification mechanism, such as Redis keyspace notifications/Pub/Sub, a broker, or another repository-supported event transport.

Differences:

| Characteristic | Local Spring application event | Inter-node event transport |
|---|---|---|
| Scope | One application context/JVM | Multiple instances sharing the same transport |
| Used for | Internal listeners, metrics, in-node handling | Notifying other nodes that a session changed |
| Durability | Typically no queue storing messages | Depends on transport; Pub/Sub may not persist, durable brokers can persist |
| When a node disconnects | Local events are not sent to other nodes | May be lost or replayed depending on transport |
| Exactly-once guarantee | Should not be assumed | Must inspect actual semantics; idempotency is usually needed |

An application may need both layers: the repository emits Spring events for local listeners while an adapter/event transport distributes notifications to other nodes. Do not treat these two layers as the same mechanism.

## 5. Redis Keyspace Notifications and Expiration Latency

With an event-capable Redis repository, Spring Session can listen to Redis keyspace notifications to detect deleted or expired session keys. Redis keyspace notifications are Pub/Sub notifications; they are emitted when Redis processes the corresponding event, not a guaranteed real-time callback scheduled at the exact moment TTL hits 0.

For expiration, distinguish two milestones:

- **Logical deadline:** the session exceeds `maxInactiveInterval` from last access and is no longer valid per repository policy.
- **Physical key deletion:** Redis performs lazy or active expiration and deletes the expired key. Keyevent notifications are emitted in connection with the actual expiration process.

Redis combines lazy expiration (checking when a key is accessed) and active expiration (periodically scanning/evicting expired keys). Therefore, a key may be deleted some time after the deadline. Event listeners receive the notification after Redis emits the event and the message traverses the network to the subscriber. Total latency can include:

1. Delay before Redis executes expiration.
2. Delay in emitting and delivering the Pub/Sub message.
3. Processing delay inside the listener and WebSocket registry.
4. Delay sending the close frame and handling disconnect on the client.

With managed Redis services, keyspace notification settings may be governed by parameter groups or provider policies. Verify the exact notification flags per your Spring Session documentation and Redis version; do not assume every Redis enables expiration events by default.

## 6. Pub/Sub Is Not a Durable Queue

Redis Pub/Sub delivers messages to currently connected subscribers. If an instance holding WebSockets disconnects from Redis while an event is published, the message can be lost; when the subscriber reconnects, Redis does not replay missed Pub/Sub messages.

This means:

- A node may miss a logout event while reconnecting.
- A restarted listener does not prove every event during the outage was processed.
- Connection retries only restore future message delivery; they do not automatically fix open WebSockets whose prior events were missed.
- If processing guarantees are required, a reconciliation mechanism or durable transport is necessary.

For explicit logout operations, the application can add a queryable revocation state mechanism: such as a session version/revocation marker or a registry recording revoked session states. Nodes check this state when receiving messages or periodically. For workflows demanding delivery guarantees, use a broker with retention/acknowledgements or an outbox instead of relying solely on Pub/Sub.

## 7. Interceptor Integration to Update Session Activity

A WebSocket can send messages for a long period without creating new HTTP requests. If the HTTP session idle timeout still applies while inbound messages do not update `lastAccessedTime`, an active WebSocket user can be treated as idle and have their session expire.

`SessionRepositoryMessageInterceptor` is designed to connect the session repository with the message flow. When registered according to your Spring Session version's integration guide, the interceptor can:

- Put session ID information into WebSocket session attributes during the handshake.
- Read the associated session when inbound messages arrive.
- Update/save the session so WebSocket activity is reflected in the last-accessed time.
- Support the registry linking HTTP sessions with WebSocket connections.

Illustrative inbound channel configuration with STOMP:

```java
import org.springframework.messaging.simp.config.ChannelRegistration;
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;
import org.springframework.session.web.socket.server.SessionRepositoryMessageInterceptor;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

class SessionAwareWebSocketConfiguration
        implements WebSocketMessageBrokerConfigurer {

    private final SessionRepository<? extends Session> sessionRepository;

    SessionAwareWebSocketConfiguration(
            SessionRepository<? extends Session> sessionRepository) {
        this.sessionRepository = sessionRepository;
    }

    @Override
    public void configureClientInboundChannel(ChannelRegistration registration) {
        registration.interceptors(
                new SessionRepositoryMessageInterceptor<>(sessionRepository));
    }
}
```

This is an illustrative inbound configuration for Servlet/STOMP and imperative repositories. Depending on the version, the interceptor must also be attached to the handshake or registered automatically via the specialized WebSocket integration configurer. Follow the official API of your project's release, avoiding duplicate interceptor registration or omitting the handshake. WebFlux/reactive applications use corresponding reactive APIs rather than this Servlet interceptor directly.

The interceptor updates session activity on inbound messages; this does not mean every WebSocket byte, every TCP ping, or every UI interaction automatically refreshes the session. Define which message types count as activity and configure application-level heartbeats if needed.

## 8. Closing WebSockets When a Session Is Destroyed

Spring Session WebSocket integration provides `WebSocketRegistryListener` to track destroyed sessions and close connections registered under those sessions. Destruction events can come from explicit logout/invalidation or expiration. When the event reaches the right node, the registry finds associated WebSocket connections and requests closing them.

Scenarios:

- **Logout through the same node holding the socket:** a local event may suffice for that node to close the connection.
- **Logout through another node:** an inter-node event transport is needed so the socket-holding node learns the session was destroyed.
- **Natural session expiration:** events may arrive late depending on expiration/cleanup and repository notification capabilities.
- **Disconnected listener:** events can be missed if the transport is non-durable; reconciliation or state checks on the next incoming message are needed.

Do not close every WebSocket connection solely by username if a user has multiple sessions across multiple devices. The registry should bind by session ID or a protected session identifier so only connections belonging to the revoked session are closed.

## 9. Security Design When Notifications Are Delayed or Lost

Socket close notifications are a fast-reaction mechanism, not the sole authentication layer. If an event is delayed, a socket can remain open for some time after the session has expired. Therefore:

1. Authenticate and authorize every message according to the current principal and permissions.
2. For sensitive operations, verify session/revocation state on the server before executing business logic.
3. Never treat an open WebSocket connection as proof the session is still valid.
4. Enforce a policy to close sockets if state cannot be verified after a reasonable timeout.
5. On explicit logout, proactively close sockets on the current node and broadcast notifications to other nodes.
6. Use an absolute timeout if you need to cap total login age; inbound messages only refresh the idle timeout per policy and do not reset the absolute deadline.

If querying the database/Redis on every message for verification, balance protection level against latency and load. A short-lived revocation cache or TTL-bounded session version can be used, provided you clearly define acceptable maximum lag and cache invalidation behavior.

## 10. Listeners Must Be Idempotent and Tolerate Event Ordering

A session may be explicitly logged out right near its natural expiration time. Listeners can observe deletion and expiration events in unexpected order, or receive duplicate notifications from retry mechanisms.

Design handlers around these principles:

- **Idempotency:** closing an already closed WebSocket connection causes no business error; removing a mapping that is already gone still counts as complete.
- **Do not rely on a single event type:** you may receive `SessionDeletedEvent` or `SessionExpiredEvent` depending on cause and repository.
- **Tolerate delays:** events arriving after the socket has already disconnected or session metadata was cleaned up must be handled cleanly.
- **Do not assume global ordering:** multiple nodes and multiple event channels do not produce a single global transaction order without explicit guarantees.
- **Use timeouts and concurrency bounds:** listeners should not make unbounded external service calls or block message-processing threads.
- **Include metrics:** measure received events, processing time, listener errors, and closed connections.

Example metrics listener that does not log identifiers:

```java
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;
import org.springframework.stereotype.Component;

@Component
class SessionWebSocketLifecycleMetrics {

    @EventListener
    void onDeleted(SessionDeletedEvent event) {
        // Increment session_deleted_event_received metric.
        // Do not write session ID or attributes to logs.
    }

    @EventListener
    void onExpired(SessionExpiredEvent event) {
        // Increment session_expired_event_received metric.
        // Do not assume the event arrives at the exact TTL end time.
    }
}
```

These events illustrate repositories that publish them. If a backend does not publish `SessionExpiredEvent`, a listener cannot fabricate that event; another verified cleanup/notification mechanism is required.

## 11. Measuring Notification Latency

Do not set an SLA stating "sockets must close at the exact instant TTL ends" if the event source has no real-time guarantee. Instead, measure each leg:

| Metric | How to measure | Meaning |
|---|---|---|
| Event publish time | Record timestamp when repository/event adapter emits notification | Observation start point |
| Event receive time | Record timestamp when node receives event | Measures transport latency |
| Listener processing duration | Measure event handling duration | Detects slow or blocked listeners |
| WebSocket close latency | Measure from event receipt to sending close | Measures reaction time on the socket-holding node |
| Active socket count | Open connections per node | Detects sockets surviving past logout/expiry |
| Listener reconnects/errors | Count of subscriber disconnects or errors | Highlights windows at risk of losing events |

If measuring from expiry deadline to socket close, capture both the session deadline and close timestamps; do not treat the moment a Redis key disappears as an exact proxy for the logical deadline. Metrics should use low-cardinality labels like service, environment, instance, and event type. Never use session ID, username, or cookies as labels.

## 12. Testing Repository Dependence and Event Latency

Testing WebSockets on a single JVM typically misses inter-node event distribution bugs. Combine tests across the repository, event listeners, and real WebSockets or corresponding test clients.

Important scenarios:

1. **Event-capable repository:** create a session, delete it explicitly, and verify the repository emits the corresponding event.
2. **Expiration event:** let a session exceed idle timeout and verify the event fires per backend capabilities.
3. **WebSocket mapping:** handshake with a session cookie, verify the connection is linked to the right session.
4. **Inbound activity:** send a STOMP message and verify `lastAccessedTime` updates per interceptor configuration.
5. **Same-node logout:** invalidate the session and verify the socket closes.
6. **Cross-node logout:** open WebSocket on instance B, log out on instance A, and verify event transport delivers the notice to B.
7. **Delayed event:** delay notification and verify sensitive messages are still rejected under auth/revocation policy.
8. **Subscriber disconnect:** disconnect listener when event fires, reconnect, and verify reconciliation or state checks handle open sockets.
9. **Duplicate/out-of-order events:** send duplicate delete/expire events and verify listener idempotency.
10. **Repository without event support:** verify the application does not silently assume events will close sockets; fallback policies must work.

With Redis, use a test Redis instance configured with keyspace notifications matching the target environment. With JDBC or custom repositories, tests must prove which events fire, which node receives them, and what broadcasts them. Avoid fixed `Thread.sleep()` expecting events at exact milliseconds; poll conditions with reasonable timeouts and measure real latency.

## 13. Choosing a Distribution Mechanism Based on Requirements

| Requirement | Mechanism to consider | Limitations to understand |
|---|---|---|
| Local listener on same node | Spring application event | Does not broadcast to other JVMs |
| Close sockets when Redis session expires | Repository supporting Redis keyspace notifications | Depends on configuration, expiration delay, and subscriber connectivity |
| Notify logout across all nodes | Pub/Sub or message broker broadcast | Pub/Sub can drop messages when subscribers are offline |
| Need reprocessing after node offline | Durable broker, outbox, or reconciliation | Must manage offsets/acks/retries/idempotency |
| Clean up orphaned sockets | Registry timeout, heartbeats, and reconciliation | Cannot rely solely on expiration events |
| Per-message access control | Server-side security checks/revocation state | Has lookup/cache cost and requires defining acceptable lag |

Choose the mechanism according to business assurance needs. For typical chat apps, fast events paired with heartbeats and per-message permission checks may suffice. For admin dashboards or sensitive transaction flows, enforce tighter revocation checks and recovery mechanisms when events are lost.

## 14. Common Pitfalls and Investigation Steps

| Symptom | Possible cause | What to check |
|---|---|---|
| Logged out yet WebSocket stays open | Socket-holding node did not receive event or repository does not emit matching events | Check repository capability, listener, and inter-node event transport |
| Session expires yet socket closes only after delay | Redis active expiration or slow listener event processing | Measure deadline, event receive time, and close latency separately |
| Event received on logout node but not on socket node | Local-only Spring application events or failing Pub/Sub subscriber | Check broadcast transport and subscriber health on each node |
| WebSocket active yet HTTP session expires | Inbound messages do not update `lastAccessedTime` | Check `SessionRepositoryMessageInterceptor` and handshake/channel config |
| Old sockets remain after Redis reconnect | Pub/Sub does not replay missed messages | Run reconciliation or check revocation state when next message arrives |
| Repeated listener execution breaks cleanup | Handler is not idempotent | Make close/mapping removal safe to run multiple times |
| No `SessionExpiredEvent` | Repository unsupported, notifications disabled, or cleanup has not detected keys | Check repository docs, Redis notification flags, and integration tests |
| Wrong devices' sockets closed | Registry binds by user instead of specific session | Bind connections to protected session ID and matching lifecycle |

When investigating, record event type, node, timestamp, and correlation ID. Never log raw session IDs, cookies, `SecurityContext`, or message payloads containing personal data.

## 15. Implementation Guidelines

- WebSocket connections must be linked to the HTTP session if policy requires closing sockets when the session is destroyed.
- Verify the repository actually emits `SessionDeletedEvent`/`SessionExpiredEvent` for the right causes and configuration.
- Spring application events are scoped to a single application context; multiple instances require an inter-node event transport to notify the socket-holding node.
- Redis keyspace notifications depend on configuration and when Redis deletes keys; expiration events are not precision timers.
- Redis Pub/Sub does not retain messages for replay to offline subscribers; reconciliation or a durable transport is needed for high assurance.
- Use `SessionRepositoryMessageInterceptor` per your version's guide so inbound WebSocket messages update session activity where appropriate.
- Use `WebSocketRegistryListener`/matching registry integration to close connections belonging to destroyed sessions; confirm the listener is registered on every node.
- Listeners must be idempotent, tolerate delayed/duplicate events, and never serve as the sole authentication layer.
- Verify permissions and revocation status on the server for sensitive messages; never treat an open socket as proof the session remains valid.
- Measure publish, receive, processing, and close latency; test cross-node logout, lost events, and Redis reconnects.
