# Connection Lifecycle, Readiness State, and Closing Connections

RSocket maintains a bidirectional communication session over a transport connection. On that same session, client and server can open multiple independent streams, exchanging request-response, request-stream, request-channel, or fire-and-forget. Therefore, RSocket connection management must distinguish three lifecycles: the network connection, the RSocket session, and each application stream.

A successful TCP or WebSocket connection only indicates that both ends have established a transport path. The application should consider the RSocket session ready only after the protocol setup process completes. When the session closes, all streams still depending on it may terminate or report errors. Understanding these milestones helps the application start up at the right time, monitor session health, and recover after network incidents.

## 1. Distinguishing Transport, Connection, Session, and Stream

The following concepts are related but not synonymous:

| Concept | Meaning | Lifecycle Scope |
| --- | --- | --- |
| Transport | Path carrying RSocket frames, such as TCP or WebSocket. | From opening the network connection until the transport closes or drops. |
| RSocket connection/session | Protocol session established over the transport, carrying state and shared communication parameters. | From completing SETUP until the session is closed or invalidated. |
| Stream | A specific RSocket interaction with its own stream ID and signals. | Can end while the connection continues operating. |
| Payload | Data and metadata sent in a frame of an interaction. | Tied to the frame or stream carrying that payload. |

For instance, an application can open a TCP connection from client to server and then send hundreds of requests across many streams. Completing a request-response does not close the TCP connection. Similarly, cancelling a request-stream affects only that corresponding stream; other streams can continue.

TCP and WebSocket differ only in how frames are transported. Once the RSocket session is established, the stream model and RSocket interaction models remain unchanged. With WebSocket, opening the path includes an HTTP Upgrade; with TCP, both sides establish a direct TCP connection.

## 2. Stages in the Connection Lifecycle

From an application perspective, the lifecycle can be modeled with the following states:

~~~text
DISCONNECTED
     |
     v
 CONNECTING       Open TCP or WebSocket transport
     |
     v
  SETTING_UP      Exchange SETUP frame and validate session
     |
     v
    READY         Can send RSocket interactions
     |
     v
   CLOSING        Application actively closing or shutting down
     |
     v
    CLOSED

CONNECTING / SETTING_UP / READY
     |
     +---- unrecoverable error ----> FAILED
~~~

This is an application-layer state machine to organize handling, not a mandatory state enum provided by every RSocket library. An application can merge FAILED into CLOSED or add a RETRYING state depending on its needs.

**Stage 1 — DISCONNECTED.** Neither a transport nor an RSocket session exists yet. The application cannot send requests over that connection.

**Stage 2 — CONNECTING.** The client asks the transport to open a connection to the server address. With TCP, this establishes a TCP socket; with WebSocket, the client performs an HTTP Upgrade handshake to the WebSocket endpoint. At this stage, the transport can fail due to DNS, connection refusal, timeout, TLS, or an unavailable endpoint.

**Stage 3 — SETTING_UP.** After the transport opens, the client sends the first SETUP frame to start a new RSocket session. This frame carries setup details such as protocol version, keepalive parameters, MIME types for metadata and data, plus setup metadata or payload if used by the application. The server validates the request and initializes its RSocket side. If the server rejects setup, it can return a connection-level error and close the session.

**Stage 4 — READY.** Once RSocket setup succeeds, the client can use the RSocket to send requests and receive responses. The server side can also proactively send data on interactions created from the session. This is the appropriate time to mark the client ready to accept work that depends on RSocket.

**Stage 5 — CLOSING.** The application starts shutting down the session, for example during service shutdown, endpoint changes, or proactive connection replacement. The application should stop accepting new work and decide how to handle running streams.

**Stage 6 — CLOSED or FAILED.** The transport has closed or the session can no longer continue. The old connection can no longer be used for new requests; to communicate again, the client must establish a new session or invoke the resume mechanism if configured and still eligible.

## 3. When Is a Connection Truly READY?

Do not mark RSocket as READY merely because the TCP socket connected or WebSocket completed its HTTP Upgrade. Those steps confirm the transport, not that both sides have completed agreement at the RSocket layer.

A session can be considered ready when:

1. The transport has been established successfully.
2. The SETUP frame has been sent and accepted.
3. The library has created the RSocket session and handed session control to the application.
4. Any required application setups, such as authentication or application-level session initialization, have completed if the system requires them before accepting traffic.

The fourth condition is an application policy. A successful RSocket SETUP does not automatically prove that all business permissions are valid, all downstream dependencies are healthy, or all routes are ready.

In RSocket Java, the connect operation typically returns a Publisher that emits an RSocket only after connecting and session setup succeed. With Reactor, that result usually has type <code>Mono&lt;RSocket&gt;</code>. If the Publisher terminates with an error, the application must not transition the connection into the READY state.

Example creating a client using TCP:

~~~java
Mono<RSocket> connection = RSocketConnector.create()
    .keepAlive(Duration.ofSeconds(20), Duration.ofSeconds(90))
    .connect(TcpClientTransport.create("localhost", 7000));

connection.subscribe(
    rsocket -> {
        log.info("RSocket session is READY");

        rsocket.onClose()
            .doFinally(signal ->
                log.info("RSocket session closed: {}", signal))
            .subscribe();
    },
    error -> log.error("Cannot establish RSocket session", error)
);
~~~

When the callback receives the <code>RSocket</code> object, the connect operation has finished and the application can use the session. <code>onClose()</code> provides a signal to monitor when the session closes. In a Spring application, manage subscribing and holding the connection object in a component with a clear lifecycle, such as a connection manager bean; avoid creating ad-hoc connections per business request.

If using Spring Boot with an RSocket server over TCP, a basic configuration can be:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
~~~

With WebSocket, the server must be configured with the corresponding transport and mapping path. The client must connect to the exact WebSocket endpoint exposed by the server. Successful transport opening must still be followed by the SETUP process before the application considers the RSocket session READY.

## 4. Tracking Readiness State in the Application

A client often needs to know whether the current connection is usable to dispatch requests. A connection manager component can be built with these responsibilities:

- Store the current session after connect and SETUP succeed.
- Transition to READY upon receiving a valid session.
- Observe <code>onClose()</code> to know when the session has ended.
- Transition to FAILED or DISCONNECTED when the connection fails or closes.
- Allow business components to send requests only when the session is READY.
- Re-initiate connections according to a retry policy when permitted.

The READY state should be treated as point-in-time information. Immediately after checking READY, the network can still drop before a request is sent or completed. Thus, every send operation must still handle errors asynchronously; state checks do not replace error handling.

Do not rely on a single boolean variable if the application can perform multiple overlapping reconnects. An old connection can emit a close signal after a new connection is already READY. If the old callback overwrites the shared state to DISCONNECTED, the application will mistakenly believe the new connection also closed. A generation ID or session identifier can be attached to callbacks so state is updated only if the callback belongs to the current connection.

Conceptual state-management logic example:

~~~java
void onConnected(long generation, RSocket session) {
    if (generation != currentGeneration) {
        session.dispose();
        return;
    }

    currentSession = session;
    state = ConnectionState.READY;

    session.onClose()
        .doFinally(signal -> markClosedIfCurrent(generation, signal))
        .subscribe();
}
~~~

This is a sketch illustrating how to guard state against late callbacks. The <code>markClosedIfCurrent</code> method must verify the generation ID before updating state, and can use <code>SignalType</code> to distinguish normal completion, error, or cancellation. In a real implementation, use proper synchronization and dispose of old sessions cleanly. A simpler approach is encapsulating all state updates inside a state manager that serializes events.

## 5. Keepalive and Detecting Dead Connections

A TCP connection can still exist at the OS level while the remote application has stopped or an intermediary link has stopped forwarding data. RSocket includes a protocol-layer KEEPALIVE mechanism for both peers to verify session liveness.

During session setup, both sides exchange keepalive parameters, consisting of the keepalive send interval and the maximum accepted time without receiving frames from the peer. A peer can request the other side to respond to keepalives. If the agreed lifetime elapses without receiving appropriate traffic, the library can consider the connection lost and terminate the session.

Configuration example in RSocket Java:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .keepAlive(
        Duration.ofSeconds(20),
        Duration.ofSeconds(90)
    );
~~~

In this example, the client sends keepalives every 20 seconds and configures a maximum duration of 90 seconds without receiving data from the peer before treating the connection as unhealthy. Actual values should account for network latency, proxies/load balancers, infrastructure idle timeouts, and the application's failure-detection requirements. Values set too short can cause false reconnects on jittery networks; values set too long delay failure detection.

Distinguish three mechanisms:

| Mechanism | Scope | Purpose |
| --- | --- | --- |
| RSocket KEEPALIVE | RSocket session | Detects when the peer or path stops exchanging frames within the allowed window. |
| TCP keepalive | TCP socket and operating system | Checks TCP connection at the transport layer per OS settings. |
| Application heartbeat | Business logic | Confirms a specific application component or feature can still process requests. |

RSocket KEEPALIVE is not a business health check. A peer can reply to keepalives even while its database or downstream service is failing. If you need to know whether a business capability is functioning, build an application-level health check or heartbeat.

## 6. Closing a Stream vs. Closing the Entire Connection

Closing a stream and closing a connection have different impact scopes:

| Action | Impact Scope | Consequence |
| --- | --- | --- |
| <code>CANCEL</code> | One stream | Receiver stops processing or sending data on that corresponding stream per protocol rules. |
| <code>COMPLETE</code> | One stream | Indicates the sender has finished its data direction for that corresponding interaction. |
| Stream-level <code>ERROR</code> | One stream | Ends the interaction due to error; the connection can keep serving other streams. |
| Closing the RSocket connection | Entire session | Active streams on that session are impacted and cannot continue over the old connection. |

For example, a client is watching prices of three stock symbols on three request-streams. When the client cancels one symbol's stream, the remaining two streams can still receive data. If the client closes the entire RSocket session, all three streams lose their connection and must be handled per application policy.

This point is critical when designing realtime services: do not close a shared connection just because one stream failed or a user unsubscribed from one topic. Cancel only the corresponding subscription or stream.

## 7. Graceful Connection Closure

When an application needs to stop a connection, follow an ordered sequence to minimize data loss:

1. Transition the connection manager to CLOSING to reject new requests.
2. If business rules allow, wait for in-flight requests to finish within a bounded timeout.
3. Cancel long-lived streams or background tasks per shutdown policy.
4. Close the RSocket session and transport.
5. Record the closure timestamp, reason, and active stream count for observability.

In RSocket Java, <code>RSocket.dispose()</code> lets the application proactively close the session on the side managing that object. <code>onClose()</code> provides the signal to observe closure. At the protocol layer, a peer can signal connection closure with an ERROR frame carrying the CONNECTION_CLOSE code; the transport is then closed. If a process is killed or the network drops abruptly, the other peer may only detect the failure after a timeout or when an I/O operation fails.

Example closing a session when a connection manager stops:

~~~java
public final class RSocketSessionManager {
    private volatile RSocket current;

    public void close() {
        RSocket session = current;
        current = null;

        if (session != null) {
            session.dispose();
        }
    }
}
~~~

This is a minimal example. In real systems, coordinate <code>close()</code> with the state manager to block new requests before acquiring a session, handle race conditions between reconnect and shutdown, and set a timeout for waiting on completing streams. When using Spring, tie session closure to the bean lifecycle or application shutdown hook.

Closing a connection does not guarantee all running requests finish. If an important operation must be preserved, the application needs timeouts, business acknowledgments, idempotency, or state persistence independent of socket lifecycle.

## 8. Disconnections and Reconnecting

Connections can drop due to server restarts, client restarts, network partitions, proxy idle closures, TLS errors, or keepalive timeouts. When this occurs, in-flight requests may fail with errors; long-lived streams can no longer continue on the old session.

Reconnecting is the process of creating a new transport and a new RSocket session. A typical strategy includes:

- Detecting failure via connect results, request errors, or the <code>onClose()</code> signal.
- Transitioning the connection manager to DISCONNECTED or FAILED.
- Waiting using exponential backoff, adding jitter so multiple clients do not reconnect simultaneously.
- Attempting to establish a new transport and SETUP.
- Transitioning to READY only when the new session is successfully created.
- Restoring necessary subscriptions or business streams.

Do not retry infinitely with a very short fixed interval. That can overload the server right as it recovers. Bound retry duration, classify retryable errors, and provide a way to move the system into an alert/intervention state when endpoints or credentials remain invalid over time.

In particular, never assume an interrupted in-flight request was definitely not processed by the server. The server may have executed the side effect while the response never reached the client. If the client resends an order-creation or debit request, the operation could execute twice. Side-effecting commands require idempotency keys, transaction IDs, or business-layer deduplication.

## 9. Resume and Session Recovery Limits

RSocket has a Resume extension to support continuing a session after a temporary transport interruption. When both sides configure and support Resume, the client can reconnect and provide session information so the peer can determine whether it can continue from the last acknowledged frame position.

Resume has conditions and limitations:

- It must be enabled and configured compatibly on both sides.
- Both sides must retain session state and required frame data within buffer limits.
- The outage duration must fall within the session's state retention window.
- If state or required frames have been evicted, the session cannot resume and the application must create a new session.

Resume does not mean every business operation executes exactly once. It recovers frame transmission within protocol bounds; correctness of side effects, transactions, and business state must still be protected at the application layer. For many systems, reconnecting and re-subscribing to streams can be simpler and more suitable than resume.

## 10. Observing and Testing Connection Lifecycle

A connection manager should record meaningful milestones:

| Event | Information to Observe |
| --- | --- |
| Connect start | Target address, transport, start time, generation ID. |
| Transport open | Transport open duration, endpoint type, TLS if present. |
| SETUP success | Session setup time, protocol version and config suitable for diagnostics. |
| READY | Ready connection count, ready timestamp, elapsed time from connect start. |
| Keepalive timeout | Time without frames, peer, and termination reason if known. |
| Connection closed | Graceful or error closure, session lifetime, active stream count. |
| Reconnect | Attempt count, backoff duration, outcome, and recovery time. |

Do not log sensitive payloads or authentication metadata. A connection ID or generation ID can correlate logs belonging to the same session without exposing security information.

Test scenarios should include:

1. Server running: client connects successfully, SETUP completes, and transitions to READY.
2. Server not listening: connect fails and client does not mark READY.
3. Server rejects SETUP: session is not put into use.
4. Multiple streams active: cancel one stream while remaining streams continue operating.
5. Graceful session close: new requests are blocked and close callback is observed.
6. Abrupt network drop: client detects error or timeout, then reconnects per policy.
7. Close callback from old session arrives after new session is READY: new session state stays accurate.
8. Resume enabled: test both successful resume and fallback to creating a new session.

Test with both TCP and WebSocket if the application supports both transports, as path establishment and infrastructure errors can differ even though the RSocket layer maintains the same interaction models.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Marking READY right after TCP connect | Requests can be sent before SETUP completes. | Mark READY only when the connect Publisher emits the RSocket session. |
| Treating a completed stream as a closed connection | Application mistakenly closes a shared session. | Track stream signals and connection signals separately. |
| Not observing <code>onClose()</code> | Application retains a reference to a dead session. | Attach a close listener in the connection manager. |
| Retrying every error immediately | Creates reconnect loops and increases load on the server. | Use backoff, jitter, retry limits, and error classification. |
| Resending non-idempotent commands | Side effects may be executed twice. | Use idempotency keys or deduplication. |
| Using keepalive as a business health check | Connection can appear healthy while app dependencies fail. | Add separate business health checks or heartbeats. |
| Not guarding callbacks from old sessions | Late callbacks overwrite the new connection's state. | Use generation IDs or synchronize state per session. |

## 12. Key Takeaways

- Successful transport opening does not mean the RSocket session is READY; SETUP must complete.
- One RSocket connection can carry multiple independent streams; ending one stream does not close the connection.
- <code>onClose()</code> lets you observe when a session terminates; <code>dispose()</code> lets the application proactively close a session.
- KEEPALIVE detects a silent peer or path past the allowed duration, but does not confirm business health.
- Reconnect creates a new session; required streams must be restored according to application policy.
- Resume is an extension requiring configuration and having state retention limits; it does not replace idempotency or guarantee exactly-once business execution.
- Managing READY, CLOSING, and CLOSED states in a connection manager helps applications handle shutdowns, network errors, and reconnects consistently.
