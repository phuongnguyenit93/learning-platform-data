# One Session with Multiple WebSockets Across Multiple Nodes

A single user can open multiple tabs or devices, with each tab creating its own WebSocket connection. Those connections may be established to different Spring instances while all sharing a single HTTP session stored in Redis or JDBC. Spring Session enables sharing HTTP session state across instances, yet each WebSocket connection itself remains a long-lived network connection held on the node that handled its handshake.

Therefore, shared session data must be separated from local WebSocket connection state. Each node knows the WebSockets that it manages locally. When a session is logged out, expires, or is revoked, every node holding a WebSocket for that session must receive the destruction signal and close the corresponding connections. Simply deleting the session in Redis/JDBC without distributing the event to remaining nodes can leave sockets on other nodes open and continuing to send/receive messages.

## 1. One HTTP Session Can Bind to Multiple WebSockets

The HTTP session identifies the user's login state and application data. A WebSocket is a bidirectional connection opened via HTTP Upgrade or a compatible transport like SockJS. When the browser opens a connection, the handshake typically sends the session cookie. Spring Session reads that cookie and loads the HTTP session before the WebSocket handler finishes the handshake.

For example, a user opens three tabs:

- Tab A connects to node 1 and creates WebSocket A.
- Tab B is routed by the load balancer to node 2 and creates WebSocket B.
- Tab C connects to node 1 and creates WebSocket C.

All three handshake requests can carry the same session cookie. Consequently, three WebSockets can be associated with the same HTTP session ID, yet they are three independent connections with distinct connection IDs, transport states, and lifecycles.

```mermaid
flowchart TD
    U[Browser of user-42] --> A[Tab A: WebSocket A]
    U --> B[Tab B: WebSocket B]
    U --> C[Tab C: WebSocket C]
    A --> N1[Node 1]
    C --> N1
    B --> N2[Node 2]
    N1 --> R[(Redis / JDBC: HTTP session)]
    N2 --> R
    N1 --> L1[Node 1 local WebSocket registry]
    N2 --> L2[Node 2 local WebSocket registry]
```

Redis/JDBC shares session data; it does not migrate a TCP/WebSocket connection from node 1 to node 2. After the handshake, sockets A and C remain managed by node 1; socket B remains managed by node 2 until closed or until the corresponding node disconnects.

## 2. Two Kinds of State to Manage Separately

| State | Scope | Managing component |
| --- | --- | --- |
| HTTP session attributes, creation time, last access time, timeout | Shared across instances | Spring Session repository such as Redis or JDBC |
| Session ID bound to WebSocket handshake | Per connection | WebSocket handshake/session attributes and Spring Session integration |
| WebSocket connection, transport, socket ID | Local to the node receiving the handshake | WebSocket runtime and registry on that node |
| STOMP subscriptions and destination state | Depends on broker and configuration | Broker, message channels, and user registry |
| Authentication/principal at handshake | Bound to connection and security context | Spring Security with WebSocket handshake/interceptor |

Do not store WebSocket session objects, socket handles, or transport connections inside `HttpSession`. Those objects are tied to a specific process and open network connection; they cannot be serialized for another node to restore. The session should only hold small business data and required identifiers.

## 3. Handshake Flow and Binding to the HTTP Session

In a Servlet application using Spring Session and Spring WebSocket/STOMP, the initial handshake passes through the Servlet filter chain. `SessionRepositoryFilter` reads the session cookie and wraps the request so the WebSocket handshake handler sees the `HttpSession` managed by Spring Session.

At a high level:

1. The browser sends an HTTP Upgrade request to a node, carrying the session cookie.
2. `SessionRepositoryFilter` loads the HTTP session from the repository.
3. Spring Security authenticates the handshake request and determines the principal.
4. The WebSocket handshake creates the connection and attaches required session info to WebSocket attributes.
5. Spring Session WebSocket integration registers the relationship between the HTTP session ID and the WebSocket connection on the current node.
6. The connection continues sending/receiving frames without creating a new HTTP request per frame.

Spring Session provides WebSocket integration to maintain session access times when messages arrive and close related WebSockets when the session is destroyed. In versions providing `AbstractSessionWebSocketMessageBrokerConfigurer`, this configuration class registers the required components. Check the API of your Spring Session version; do not copy old configuration into a version that changed or removed that API.

Example STOMP configuration using the integrated approach in supported versions:

```java
@Configuration
@EnableRedisHttpSession
@EnableWebSocketMessageBroker
class WebSocketSessionConfig
        extends AbstractSessionWebSocketMessageBrokerConfigurer<Session> {

    @Override
    protected void configureStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws")
                .setAllowedOrigins("https://app.example.com");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.enableSimpleBroker("/topic", "/queue");
    }
}
```

This example targets Servlet applications using STOMP and the configurer API present in the corresponding version. `AbstractSessionWebSocketMessageBrokerConfigurer` handles the necessary session integration parts such as the access-time-updating interceptor and WebSocket registration by HTTP session. If your project's version no longer includes this class, follow that version's WebSocket integration guide; do not assume merely adding `@EnableWebSocketMessageBroker` provides full session lifecycle integration.

## 4. WebSocket Registries Are Typically Local Per Node

To close sockets associated with an HTTP session, a node must know which WebSocket connections were opened under that session. Spring Session WebSocket integration uses a registry/listener to track the relationship between session IDs and active WebSocket sessions on that node.

An in-memory registry on node 1 might hold:

```text
HTTP session S-42
  ├── WebSocket A-101
  └── WebSocket C-103
```

Node 2's registry might hold:

```text
HTTP session S-42
  └── WebSocket B-102
```

These two registries do not automatically share connection objects with each other. When node 1 receives a session destroyed event, the listener on node 1 can close A-101 and C-103. Node 2 must also receive the corresponding event to close B-102.

This is why event fan-out is critical. A notification published only inside node 1's `ApplicationContext` does not automatically appear in node 2's context. A mechanism is needed so every node holding sockets for that session learns that the session has been revoked.

## 5. Closing WebSockets When the HTTP Session Is Destroyed

When a user logs out, the application typically invalidates the HTTP session. When a session expires or is deleted by an administrative action, the repository can emit lifecycle events such as `SessionDeletedEvent` or `SessionExpiredEvent`. Spring Session WebSocket integration uses session destruction events to look up related connections in the local registry and close them.

Desired flow:

```mermaid
sequenceDiagram
    participant Client as Browser
    participant N1 as Node 1
    participant N2 as Node 2
    participant Store as Session repository
    participant E as Shared event channel
    Client->>N1: Logout using session S-42
    N1->>Store: Invalidate S-42
    Store-->>N1: Session deleted
    Store-->>E: Session destroy/delete event
    E-->>N1: Notify session S-42 destroyed
    E-->>N2: Notify session S-42 destroyed
    N1->>N1: Close WebSockets A-101 and C-103
    N2->>N2: Close WebSocket B-102
    N1-->>Client: Logout response
    Note over Client,N2: All related sockets close when events reach each node
```

Do not assume that deleting a session row in a database automatically closes TCP connections on every node. Socket closure only happens if the node receives the event or has an equivalent revocation check. Socket close latency depends on event emission/delivery latency and local registry processing.

## 6. Distributing Session-Destroyed Events Across Nodes

### Redis

With a Redis repository, Spring Session can use keyspace notifications to detect when session keys are deleted or expire. Application nodes must be configured to listen for the right events and receive notifications for keys in the application's namespace.

Items to verify:

- Redis has the keyspace/keyevent notification types enabled for deletion and expiration events, typically involving `del` and `expired`.
- Each node's listener mechanism is subscribed and reconnects after connection loss.
- Every node uses the same Redis endpoint, database, and namespace.
- If using Redis Cluster, verify listeners receive events from every primary that can own keys; subscribing on a single node does not automatically cover the entire cluster.
- Do not treat a successful Redis `PING` as proof that the event listener is working.

Keyspace notifications are Pub/Sub, not a durable queue. If a node loses its subscription while a session is deleted, that node can miss the event. Upon reconnecting, Redis does not replay missed notifications. The system needs recovery measures such as reconnecting, verifying the session before processing subsequent messages, and closing sockets if the session ID is no longer valid.

### JDBC

A shared database guarantees nodes can read the same session data, yet a `DELETE` statement on node A does not automatically publish a Spring application event to node B's context. Application events are normally scoped to the emitting process. If WebSockets across all nodes must close, ensure session destruction notifications are distributed to the other nodes.

You can use a supplementary notification channel such as a message broker, Redis Pub/Sub, or an outbox/event table consumed by nodes. Events should carry the session identifier to revoke and the event type—never cookies, tokens, or full session attributes. Consumers on each node look up their local registry and close matching sockets.

If using Spring Session JDBC, verify exactly which events your repository/version publishes and under what circumstances (explicit deletion, expiration via cleanup, manual cleanup). Do not assume scheduled cleanup on one node automatically broadcasts `SessionExpiredEvent` to every node. If cluster-wide socket closure is mandatory, test the actual event path and add event distribution with retry/reconciliation where needed.

## 7. Updating lastAccessTime While WebSockets Are Active

A WebSocket is a long-lived connection; after the handshake, frames do not pass through the Servlet filter chain like new HTTP requests. Without a mechanism to update `lastAccessTime`, an HTTP session can hit its idle timeout even while the socket remains open.

Spring Session WebSocket integration provides `SessionRepositoryMessageInterceptor` in supported configurations to update access times when STOMP messages arrive. Spring Session's integrated configurer normally registers this interceptor. When configuring WebSocket message channels manually, verify the interceptor is installed properly and uses the corresponding repository.

Illustration of the flow:

1. Client sends a STOMP `SEND` or inbound message.
2. The inbound channel interceptor identifies the associated HTTP session.
3. The repository updates the session's access time.
4. The session remains valid under the idle timeout when matching activity occurs.

Do not assume every network frame refreshes the idle timeout. STOMP heartbeats may be handled at the transport/broker layer and do not necessarily follow the same inbound message path as application messages. Outbound messages sent by the server do not necessarily update `lastAccessTime` either. Test heartbeats, inbound messages, and timeouts against your actual configuration.

If a session expires while the WebSocket is still open, the session destroy event should close the socket. Do not raise the timeout indefinitely just to keep connections open; define appropriate policies for idle timeout, heartbeats, reconnects, and maximum lifetime.

## 8. One User with Multiple Connections on the Same Node and Across Nodes

The registry must support multiple WebSocket connections bound to a single session ID. Do not use a simple `sessionId -> one websocket` map if a user can open multiple tabs. Store a collection of connections, handle connect/disconnect idempotently, and remove only the closed connection when one tab closes.

Example of desired state:

| Node | HTTP session ID | WebSocket connection | Status |
| --- | --- | --- | --- |
| node-1 | S-42 | A-101 | Open |
| node-1 | S-42 | C-103 | Open |
| node-2 | S-42 | B-102 | Open |
| node-2 | S-77 | D-104 | Open |

When S-42 logs out, node 1 closes A-101 and C-103; node 2 closes B-102; socket D-104 belonging to session S-77 stays active. This is why events must carry the exact session ID and registries must support one-to-many mappings.

When one WebSocket closes normally, the listener only removes that connection from the registry. Do not invalidate the HTTP session simply because one tab closed its socket, unless business rules explicitly dictate it. A session may still be in use by another tab or other HTTP requests.

## 9. Broker Relay and User Registry Do Not Replace Session Events

In a multi-node STOMP system, `enableSimpleBroker` is typically an in-process simple broker. It does not automatically distribute subscriptions/messages across instances. A STOMP broker relay to an external broker like RabbitMQ or ActiveMQ can be used so multiple nodes share message routing.

However, a broker relay solves STOMP message distribution; it does not automatically close WebSocket transports on nodes when an HTTP session is invalidated. Similarly, `SimpUserRegistry` or a user registry serving user/session messaging does not replace the registry linking HTTP sessions to WebSocket connections, nor does it replace session-destroyed events.

In a multi-node design, check separately:

- Are messages from clients to application destinations handled properly by nodes?
- Are messages to a user whose socket is on another node routed by the broker/user registry?
- Do session destroy events reach every node holding a socket?
- Does the receiving node close all local WebSockets bound to that session ID?

Do not treat STOMP messages being delivered across multiple nodes as proof that logout events are also distributed. These are two distinct notification flows with different goals and semantics.

## 10. Security at Handshake and When Receiving Messages

Handshakes typically rely on session cookies and a principal resolved by Spring Security. Allow only trusted origins; never use `setAllowedOrigins("*")` arbitrarily when endpoints rely on cookie authentication. With STOMP, protect `CONNECT` and destinations with appropriate authorization rules.

Principles:

- Accept only permitted origins; validate cookies/sessions at the handshake.
- Do not let clients pass arbitrary session IDs via query parameters to pick another session.
- Use the principal from the authenticated security context; do not trust a username in the message payload.
- Check permissions for each destination/message; handshake authentication does not replace business authorization.
- After logout, close sockets and reject subsequent messages tied to the revoked session/principal.
- Do not write cookies, session IDs, remember-me tokens, or sensitive content into WebSocket logs.

A socket can retain the `Principal` attached at the handshake. If a session is revoked while the socket-close event is delayed or lost, the principal on the connection may still remain. For sensitive operations, check revocation state or authentication version before executing rather than relying solely on the old principal attached to the socket.

If authentication finishes after a socket is already open, or if the session ID rotates after the handshake due to session fixation protection, check how Spring Session WebSocket integration updates the relationship between session and socket. A simpler design completes login / session ID rotation before opening the WebSocket; if the application allows ID changes while sockets are open, test that registries and event cleanup use the current ID.

## 11. Node Shutdown and Client Reconnect

If a node holding WebSockets crashes or is removed from the load balancer, sockets on that node drop. The HTTP session may still exist in Redis/JDBC; clients can reconnect to another node using a valid session cookie.

Clients should have a reconnect strategy:

- Use exponential backoff and jitter to prevent all clients from reconnecting simultaneously after an outage.
- Distinguish transient network loss from close codes indicating logout or policy violation.
- Do not reconnect infinitely after the server confirms the session has been revoked.
- On reconnect, perform a fresh handshake and re-validate the session from the repository.
- Restore subscriptions once the new connection is authenticated and registered successfully.

If logout has occurred yet the client receives an abnormal close, reconnection must be rejected because the session is no longer valid. If remember-me or auto-login mechanisms can create a new session, explicitly decide whether WebSocket reconnects are allowed with the new authentication or whether the user must log in again.

## 12. Testing One Session with Multiple WebSockets Across Multiple Nodes

Testing on a single instance does not prove event fan-out. You need at least two application instances sharing a session repository and a way to open multiple WebSocket connections carrying the same session cookie.

| Scenario | What to verify |
| --- | --- |
| Two tabs on same session connected to one node | Both sockets are registered; closing one does not close the other |
| Two tabs on same session connected to two nodes | Each node holds its connection in its own local registry |
| Logout from node 1 | Event reaches node 1 and node 2; all sockets of the session close |
| Logout session S-42 | Sockets of session S-77 are not mistakenly closed |
| Session exceeds idle timeout | Repository marks expired and related sockets close on event |
| Inbound STOMP message | Access time updates per configured interceptor |
| Heartbeat only | Verify whether heartbeats refresh the session in the actual configuration |
| Event listener disconnected | Loss of subscription is detected and reconnect/reconciliation works |
| Redis Cluster failover | Events from the new primary continue reaching application nodes |
| JDBC cleanup | Verify whether expiration events distribute cluster-wide or need an outbox/broker |
| Node holding socket stops | Client reconnects to another node if session remains valid |
| Logout then client reconnects with old cookie | Handshake must not restore a revoked session |

In an integration test, create an HTTP session first, capture the cookie, and open two WebSocket connections with the same cookie while forcing the handshakes to hit two different instances. Then log out via an HTTP request on one node and observe close events on both nodes. With STOMP, verify both broker message routing and socket closure; never substitute one assertion for the other.

Test Redis using a real Redis or Testcontainers with required notifications enabled. With JDBC, test repository events and the actual broadcast mechanism. Add a case where the listener temporarily disconnects during logout to verify the system does not leave sockets alive indefinitely after session revocation.

## 13. Observability and Troubleshooting

Useful indicators:

- Open WebSockets per node and connection counts per session ID at a safe metric level.
- Connect/disconnect counts and close reasons.
- Session destroy/expire events received per node.
- Latency from logout/session expiry until the last socket closes.
- Redis Pub/Sub subscription or event consumer status.
- Errors during connection closing and sockets remaining open after session revocation.
- Successful/failed reconnect counts and rejected handshakes due to invalid sessions.

Never put full session IDs, cookies, or tokens into metric labels. You may use a protected correlation ID or short-lived hash to correlate logs, while avoiding high cardinality or turning logs into bearer credential stores.

If logout finishes yet a socket on another node can still send messages, check in order: did the repository delete the session; was the event emitted; did the socket-holding node receive the event; does the registry map the session ID accurately; did the close operation succeed; does the inbound message handler perform supplementary revocation checks?

If a session expires while the WebSocket is active, check `SessionRepositoryMessageInterceptor`, the inbound message path, idle timeout, and how the broker handles heartbeats. If only sockets on one node close, check event subscriptions/fan-out on the remaining nodes before modifying the local registry.

## 14. Implementation Checklist

- Confirm the handshake carries the session cookie and the Spring Session filter loads the HTTP session properly.
- Enable version-appropriate Spring Session WebSocket integration to link sessions to sockets and update access times.
- Track multiple WebSocket connections per session; registries must be one-to-many on every node.
- Keep a shared session repository and consistent configuration across all instances.
- Distribute session-destroyed/expired events to every node that may hold sockets.
- With Redis, verify keyspace notifications, listener subscriptions, Redis Cluster coverage, and reconnects.
- With JDBC, do not assume database writes broadcast events automatically; use a broker/outbox or suitable distribution mechanism when required.
- Distinguish the STOMP broker relay/user registry from socket closure on session destruction.
- Verify inbound messages update the idle timeout; confirm whether heartbeats count.
- Protect handshakes, origins, STOMP destinations, and message authorization.
- Test logout, timeouts, multiple tabs, multiple nodes, failover, and reconnecting with an old cookie.

One HTTP session can bind to multiple WebSocket connections across multiple nodes, yet sockets remain managed locally on the node that received the handshake. Spring Session shares session data; for logout or expiration to close every socket, the system must also distribute session lifecycle events to all nodes and have each node close connections in its own registry. Separating the session store, local WebSocket registries, STOMP broker, and event fan-out lets the application manage multiple tabs/devices consistently without confusing deleting a session with automatically closing every network connection.
