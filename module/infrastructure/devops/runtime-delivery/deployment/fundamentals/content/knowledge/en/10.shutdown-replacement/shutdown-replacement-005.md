# Long-Lived Connections, User Sessions, and Connection-Keeping Protocols

Many applications maintain connections over long periods instead of opening a new connection per operation. Examples include WebSockets for chat and real-time updates, Server-Sent Events (SSE) for unidirectional event streams, gRPC streaming for inter-service communication, HTTP keep-alive for connection reuse, and raw TCP connections for custom protocols. These connections can outlive a single deployment.

When replacing an application version, creating new instances and shifting traffic is not enough to ensure connected users experience no disruption. The system must stop accepting new connections on old instances, give active requests or streams time to finish, send protocol-compliant close notices, and support client reconnection. User session state also needs to exist independently of a single process's lifecycle so sessions can continue after instance replacement.

Within the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this topic connects rollout strategies with safe shutdown, traffic orchestration, and post-release user experience.

## 1. What is a long-lived connection?

A long-lived connection is a communication channel maintained across multiple data exchanges or over an extended period. It reduces repeated connection setup overhead, supports continuous data transfer, and enables real-time experiences.

Common forms:

- **HTTP keep-alive:** allows reusing one TCP connection for multiple sequential HTTP requests or according to protocol version rules.
- **HTTP/2:** one TCP connection can carry multiple independent streams, multiplexing many requests/responses.
- **WebSocket:** creates a bidirectional channel after an HTTP handshake; client and server can send frames throughout the connection's lifetime.
- **Server-Sent Events (SSE):** the server sends a unidirectional event stream over HTTP; clients typically use EventSource mechanisms to reconnect.
- **gRPC streaming:** maintains request or response streams over HTTP/2; streams can persist longer than a standard RPC.
- **TCP or custom protocols:** keeps sockets open to exchange messages with application-defined framing and rules.

Long-lived connections reduce latency and handshake overhead, but they also bind state to a specific instance. If the instance is replaced, that socket does not automatically move to a new instance. Clients must detect connection closure, re-authenticate if needed, and restore application state on a new connection.

## 2. Distinguishing keep-alive, heartbeat, and session

These three concepts often appear together, yet they solve different problems.

| Concept | Goal | Examples |
|---|---|---|
| Connection keep-alive | Maintain or reuse a connection at the protocol layer | HTTP persistent connection, TCP keepalive |
| Heartbeat / ping-pong | Check if the peer is still responsive and detect hung connections | WebSocket Ping/Pong, gRPC keepalive ping, application-level heartbeat |
| User session | Store user authentication state and business context | Session ID, access token, shopping cart, workflow progress |

TCP keepalive typically uses transport-layer probes to detect an unresponsive peer after a period of time. It does not prove the application on the other side is still handling business logic properly. Application-layer heartbeats can verify service responsiveness and help detect dropped connections according to protocol rules.

HTTP keep-alive is primarily about reusing HTTP connections. It is not a mechanism for storing user state. Similarly, WebSocket Ping/Pong confirms peer responsiveness, but does not by itself guarantee session data is durably stored.

A session is the logical state of a user or client. A session can span multiple connections and multiple instances if its state is stored somewhere with a longer lifetime than a process.

## 3. Why do long-lived connections affect deployment?

During rolling updates, blue-green deployments, or VM/container replacements, the orchestrator typically creates new instances, waits for them to become ready, and then scales down or stops old instances. For short requests, this happens quickly: new requests route to new instances while in-flight requests finish on old instances.

With long-lived connections, requests/streams may not end within a few seconds. If old instances are stopped immediately, users may lose WebSocket, SSE, or gRPC streams. Some systems also store sessions in the old process's memory; when the process exits, users lose login state or active progress.

Common risks:

- Connections close abruptly when containers or VMs are replaced.
- Clients reconnect simultaneously en masse, causing a connection storm.
- Users are routed to a new instance while their session exists only in the old instance's memory.
- An active data stream is cut off mid-transfer.
- Clients resend requests after reconnecting and create duplicate business effects.
- Load balancers hold connections longer than the platform's allowed drain time.
- Old instances cannot shut down because some connections never end.
- The new version cannot understand session or message formats created by the old version.

Therefore, replacement plans must manage connections, session state, and client recovery capabilities together.

## 4. Session architecture: do not depend on one instance's memory

If a session is stored only in process memory, users usually have to return to the exact instance that created the session. When that instance is replaced, state can be lost. Sticky sessions at the load balancer can reduce instance switching during normal operations, but do not turn local memory into durable storage.

A more replacement-friendly design decouples session state from the process:

- **Shared session store:** store sessions in a database, Redis, or another suitable store.
- **Signed tokens:** tokens carry authentication information and required claims; servers verify signatures and check expiration, revocation, or associated state.
- **Stateful workflow store:** store business progress, checkpoints, or transaction states in a durable system.
- **Controlled client-held state:** store only appropriate data on the client, protect integrity, and avoid placing sensitive secrets in unsafe locations.

Not all session data should be placed inside tokens. Large tokens inflate headers, are hard to revoke, and keep stale data alive until expiration. Data that changes frequently or requires rapid revocation should typically stay server-side or be referenced via a session ID.

A shared session store needs TTL, renewal, revocation, and access control mechanisms. If multiple application versions read/write concurrently, the session schema must remain compatible during rollout.

## 5. Sticky sessions do not replace session persistence

Sticky sessions (session affinity) try to route requests from the same client to the same backend instance. They can be helpful when an application still holds some local state or needs a connection pinned to a specific instance.

However, sticky sessions have limitations:

- Instances can fail or be replaced.
- Load balancers may change algorithms or affinity cookies.
- A single user may connect from multiple devices.
- Long-lived connections can cause uneven load distribution across instances.
- Scale-in or rollouts still need to move clients off old instances.
- Affinity does not guarantee session data survives after a process stops.

Treat affinity as a routing preference, whereas session persistence is a data lifecycle requirement. If an application requires durable session state, store it in a shared store or design appropriate recovery mechanisms. Do not rely on sticky sessions as the sole mechanism for preserving user sessions.

## 6. Graceful shutdown and connection draining workflow

When preparing to replace an instance, the system should have it stop accepting new work before terminating the process. General workflow:

1. Mark the instance as no longer ready to accept new connections or requests.
2. Wait for routers and load balancers to update their backend lists.
3. Stop accepting new connections at the application or proxy.
4. Give in-flight requests and existing connections time to finish or close in a controlled manner.
5. Send protocol-level close signals so clients know to reconnect.
6. Save checkpoints or finish ongoing business operations.
7. Close sessions, sockets, workers, and dependency connections.
8. Exit the process within the grace period.
9. Verify the instance has stopped and is no longer receiving traffic.

Connection draining is the period allowing current connections or requests to conclude after a backend is removed from the pool receiving new traffic. Exact mechanisms depend on load balancers, ingress, service mesh, and protocols. Some systems stop creating new connections while keeping existing ones; others close connections after a deregistration delay.

Coordinate readiness, deregistration delay, application drain timeout, and termination grace period. If the grace period ends before the drain deadline, the platform may force-stop the process while active connections remain.

~~~mermaid
sequenceDiagram
    participant Orchestrator as Orchestrator
    participant LB as Load balancer
    participant Old as Old instance
    participant Client as Client
    participant New as New instance
    Orchestrator->>New: Create and verify new instance
    New-->>Orchestrator: Ready
    Orchestrator->>Old: Begin shutdown/drain
    Old->>LB: Report NotReady / deregister
    LB-->>Old: Stop sending new connections
    Client->>Old: Continue current stream
    Old-->>Client: Send controlled close signal
    Client->>New: Reconnect and restore session
    Old->>Orchestrator: Drain complete
    Orchestrator->>Old: Terminate old instance
~~~

Actual sequences vary across platforms. Specifically, marking NotReady and updating load balancers do not necessarily happen instantaneously. Allow time for the control plane to propagate state and verify no new connections reach the old instance.

## 7. Closing connections by protocol

No single close signal fits all connection types.

### HTTP/1.1 keep-alive

The server can stop accepting new requests on the connection or send a `Connection: close` directive in appropriate responses to tell clients not to reuse that connection. Allow in-flight requests to finish within the drain limit. Proxies and load balancers may have their own idle timeout and connection reuse policies.

### HTTP/2 and gRPC

HTTP/2 supports multiple streams over a single connection. Closing the connection immediately can interrupt multiple active RPCs. Graceful shutdown can use a `GOAWAY` frame to tell the peer not to open new streams on that connection, while allowing already-accepted streams time to complete. gRPC provides graceful server shutdown mechanisms built on HTTP/2 behavior; check deadlines and client behavior in your chosen library.

### WebSocket

WebSocket has its own handshake and close handshake. The server can send a Close frame with an appropriate code, such as `1001 Going Away`, to indicate the endpoint is shutting down. Clients should handle the close event, wait a brief bounded delay, and reconnect to the current endpoint. If the server closes TCP abruptly, clients may only see a generic network error and not know whether to attempt resumption.

### Server-Sent Events

SSE runs over a long-lived HTTP response. The server can end the response so the client detects the stream has closed. `EventSource` typically reconnects automatically; the `Last-Event-ID` header and event `id` field help the server resume from the right position if the application stores event history. Design retention and duplicate event handling accordingly.

### TCP or custom protocols

Applications must define shutdown messages, drain limits, and how clients reconnect. TCP FIN closes a connection orderly at the transport layer, but does not by itself tell the application whether the final message was processed. Custom protocols should define framing, acknowledgements, sequence numbers, or checkpoints matching data requirements.

## 8. Heartbeats, ping/pong, and idle timeouts

Network components commonly enforce idle timeouts: if no data is observed for a period, a proxy, firewall, or load balancer may close the connection. For quiet long-lived connections, client and server may not realize an intermediary has dropped the connection.

Heartbeats help detect dead connections and can keep connections alive across some intermediaries. However, intervals must be configured around the shortest timeout along the entire path:

- Client timeout.
- Server timeout.
- Load balancer idle timeout.
- Ingress or reverse proxy timeout.
- Firewall/NAT timeout.
- Service mesh connection idle timeout.
- Protocol- or library-specific timeouts.

The heartbeat interval must be shorter than the idle timeout to be traversed, with headroom for jitter and load. Avoid sending heartbeats too frequently, as thousands of connections can generate noticeable traffic and processing overhead.

Distinguish TCP keepalive from application heartbeats. TCP keepalive detects peer disconnection at the transport layer, but often defaults to long intervals and does not reflect business health. Application-layer ping/pong can be tuned closer to SLAs, while still requiring clear timeouts and reconnect policies.

If a heartbeat receives no response, the client should close the broken connection and attempt to reconnect per policy. Avoid leaving half-open sockets around for too long.

## 9. Controlled reconnection and avoiding connection storms

When an instance is replaced, many clients may receive close signals together and reconnect immediately. If tens of thousands of clients reconnect at once, new backends can be overwhelmed right at startup.

Use exponential backoff and jitter to spread out retry timing. A common policy increases wait times after each failure, caps at a maximum delay, and adds randomness. Also consider:

- Capping retry counts within a time window.
- Resetting backoff after a connection stays stable long enough.
- Honoring `Retry-After` or server retry hints if supported by the protocol.
- Limiting new connections per client.
- Using circuit breakers or client-side rate limits when backends are overloaded.
- Staggering reconnects over time instead of using a fixed periodic timer.
- Keeping connection timeouts finite and releasing old sockets before retrying.

Do not retry indefinitely at high speed. When the service is not yet ready, clients should continue waiting per backoff or display a temporary status to the user.

## 10. Resuming streams and avoiding duplicate message processing

Reconnecting only restores the communication channel; it does not automatically restore the position of exchanged data. For streams or consumers, a resume mechanism is needed:

- Sequence numbers or offsets for messages.
- Event IDs and acknowledged checkpoints.
- `Last-Event-ID` for SSE when supported by the application.
- Expiring resume tokens tied to the user/session.
- Acknowledgements after the client or server has processed a message.
- Idempotency keys for business operations that may be resent.

For example, a client receives events with sequences 100, 101, and 102 and loses connectivity before acknowledging 102. On reconnect, the client can ask to resume from checkpoint 101. The server may resend 102; the client must handle duplicates safely or acknowledge messages per protocol.

Reconnection alone cannot always guarantee exactly-once delivery. Many real-world systems provide at-least-once delivery; applications must tolerate duplicate messages and be designed to be idempotent. For requests creating payments, orders, or irreversible effects, do not blindly resend after losing a connection. Use idempotency keys or query transaction status before retrying.

## 11. Session compatibility across application versions

During a rolling deployment, old and new versions may run concurrently for a period. Both may read and write shared session state. If the new version changes session structure in a way the old version does not understand, users may lose sessions or hit errors when routed to a different instance.

Guidelines:

- Evolve session schemas in a backward-compatible direction.
- Add new fields first, deploy code capable of reading both old and new schemas, and only then stop writing old fields.
- Include a version in the session payload when making incompatible changes.
- Avoid serializing objects tightly coupled to internal classes or runtimes if multiple versions need to read them.
- Enforce TTLs and expiration policies for old sessions.
- Test sessions created by the old version when read by the new version and vice versa during the transition period.
- If session data conversion is needed, perform controlled migrations that can be rolled back.

Authentication tokens also have their own lifecycles. When rotating signing keys, support an overlap period so valid tokens verify during the transition before retiring old keys per policy. Do not break verification of non-expired tokens simply because of a rollout.

## 12. Configuring timeouts and drain budgets

Drain durations must be based on request and connection characteristics. A typical API request may finish in seconds, whereas a WebSocket or gRPC stream can last hours. You cannot set an infinite grace period waiting for every connection to close on its own.

Define:

- **Maximum request duration:** maximum time for a regular request.
- **Maximum stream lifetime:** maximum lifetime for a stream before requiring reconnect.
- **Idle timeout:** inactivity period before closing a connection.
- **Heartbeat interval/timeout:** send interval and response wait limit.
- **Load balancer deregistration delay:** time for a backend to stop receiving new connections and drain current ones.
- **Application drain deadline:** time the application waits for requests/streams to end.
- **Termination grace period:** time the platform gives the process to exit before force-killing.

A sound configuration ensures the application drain deadline and cleanup fit within the termination grace period, while accounting for propagation time for the load balancer to stop sending new connections. If streams can outlive the drain budget, the server must send controlled close signals and clients must implement a resume protocol.

Setting a maximum stream lifetime can help distribute connections evenly across instances and let rollouts proceed naturally. Clients should reconnect before or upon connection expiration using backoff and state resumption.

## 13. Protecting in-flight requests and work

Not every connection can be closed immediately. Before shutting down, the application should distinguish:

- Completed requests.
- In-flight requests that can finish within the drain deadline.
- Requests that can be safely canceled.
- Requests with committed side effects or unclear outcomes.
- Streams resumable via checkpoints.
- Background work that must be returned to a queue or checkpointed.

For consumers, stop accepting new messages before exiting the process, and finish or reject acknowledgements for in-flight messages per queue semantics. If the process is stopped before acking, the message may be redelivered. Handlers must be idempotent to prevent duplicate side effects.

For HTTP requests, clients may receive errors when connections close. If a request has business impact, the client needs to know whether it was processed. Use idempotency keys and status-query endpoints rather than resending a new request with a different ID.

## 14. Observing connections and user sessions

To assess whether a rollout disrupts users, monitor both connection metrics and business metrics:

- Active connection counts by instance, protocol, and version.
- New connections per second and handshake success rate.
- Connection closures by code or reason.
- Mean, p95, and p99 drain durations.
- Streams terminated due to shutdown.
- Reconnect success rate and session recovery time.
- Reconnects hitting retries or throttling.
- Session lookup latency and session-not-found rate.
- Redelivered, duplicated, or checkpoint-lost message counts.
- Failed requests and ambiguous transactions during rollout.

Logs should include connection ID, masked/anonymized session ID, appropriate user/tenant reference, instance ID, release version, and close reason. Do not log tokens, cookies, personal data, or sensitive message contents.

Use trace or correlation IDs to link handshakes, reconnects, and subsequent business requests. This helps distinguish users intentionally closing a tab from connections dropped due to instance shutdown.

## 15. Example: replacing a WebSocket service in a rolling deployment

Suppose a notification service uses WebSockets to push order status updates. When releasing a new version:

1. The orchestrator creates new instances from the new artifact.
2. Startup and readiness probes confirm the new instance can accept connections.
3. The load balancer begins routing new connections to the new instance.
4. The old instance is marked NotReady and begins draining.
5. The old server sends WebSocket close notices with an appropriate code, such as `1001 Going Away`.
6. The client receives the close event, retaining its session token and last checkpoint.
7. The client reconnects with exponential backoff and jitter to the current endpoint.
8. The new instance validates the session, reads state from the shared session store, and resumes sending events from the checkpoint.
9. The client ignores already-processed events or handles duplicates safely via event ID.
10. Once no connections or work remain to drain, the old instance closes resources and exits.

If clients reconnect too early before new instances are ready, they may encounter transient errors. Therefore, readiness and routing must be verified before initiating bulk draining. If a client does not support resume, the user may need to reload current state via an API after reconnecting.

## 16. Checklist before replacing instances

Before rollout:

- [ ] Identify protocols with long-lived connections and cap their lifetimes.
- [ ] Session state does not depend solely on the memory of instances being replaced.
- [ ] Session schemas and tokens remain compatible while multiple versions run concurrently.
- [ ] Clients support reconnection, backoff, jitter, and resumption if needed.
- [ ] Business operations have idempotency or status-lookup mechanisms.
- [ ] Load balancers, ingress, and service meshes have appropriate drain configurations.
- [ ] Readiness can exclude old instances from new connections.
- [ ] Heartbeats and idle timeouts are coordinated end-to-end.
- [ ] Drain deadline fits within the termination grace period.

During rollout:

- [ ] New instances are Ready before shifting new connections.
- [ ] Old instances stop accepting new connections.
- [ ] Clients receive protocol-compliant close notices.
- [ ] In-flight requests, streams, and messages complete or checkpoint.
- [ ] Reconnect rates do not trigger a connection storm.
- [ ] Remaining connection counts and drain duration are monitored.

After rollout:

- [ ] No unexpected connections or workers remain on old instances.
- [ ] Sessions continue working on the new version.
- [ ] Clients reconnect and resume successfully.
- [ ] No uncontrolled event loss or duplicate processing occurs.
- [ ] Critical business requests are verified.
- [ ] Metrics, logs, and close reasons show no abnormal disruption.
- [ ] Old instances have exited and resources have been reclaimed.

## Conclusion

Long-lived connections and user sessions have their own lifecycles that can span multiple deployments. When replacing instances, stop accepting new connections, drain current requests and streams, close according to protocol, persist session state durably, and support controlled client reconnection. Keep-alive, heartbeats, and sessions solve distinct problems; sticky sessions do not replace session persistence. Combining sensible timeouts, resume checkpoints, idempotency, connection observability, and graceful shutdown helps rollouts reduce disruption and maintain a stable user experience.
