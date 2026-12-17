# Lifecycle of Listening, Accepting, Connecting, and Closing

Network communication typically starts by creating a socket, attaching it to an address, putting it into a listening state, or actively connecting to a peer. Once the connection is established, the applications exchange data over the connected socket. Finally, both sides need to end their data streams and release resources properly.

These steps are related but are not the same operation. A **listening socket** receives new connection requests; an **accepted socket** represents one specific connection. The client side calls connect to request establishing a connection; the server side handles the handshake and calls accept to obtain the connected socket. When closing, the application must distinguish stopping new connections, stopping sending, stopping receiving, closing the handle, and completing the protocol-level close.

This lesson belongs to the **Networking** chapter of **RUNTIME_FUNDAMENTALS**: understanding program and software runtimes in general, independent of any specific programming language. The content focuses on socket and connection lifecycles at the runtime/OS level, along with managing state, timeouts, errors, and safe shutdown.

## Learning Objectives

After this lesson, learners can:

1. Describe the basic socket lifecycle on the server and client sides.
2. Distinguish create, bind, listen, accept, and connect.
3. Explain backlog and the role of the pending connection queue awaiting accept.
4. Distinguish a listener socket from a connected socket returned by accept.
5. Describe blocking, nonblocking, readiness notification, and asynchronous completion.
6. Explain connection states and the conceptual meaning of handshakes.
7. Distinguish shutdown, close, half-close, graceful close, and abortive close.
8. Design timeouts, cancellation, retries, and error handling within the connection lifecycle.
9. Organize graceful shutdown for a server with active connections.
10. Identify ownership bugs, descriptor reuse, and races between close and I/O.
11. Propose metrics and tests for listeners, connections, and resource cleanup.

## 1. Sockets and Connections Are Two Related Concepts

A **socket** is a communication endpoint provided by the operating system or runtime. It is typically represented in the application by a handle, descriptor, or object. Depending on its type, a socket can be used to listen for connections, establish a connection, or send/receive datagrams.

A **connection** is the communication state between endpoints according to a protocol. For connection-oriented protocols like TCP, a connection has establishment, data exchange, and closing states. Having created a socket does not mean a connection has been established.

### 1.1. Common Roles

- **Listening socket / listener:** a server socket bound to a local address awaiting connection requests.
- **Connected socket:** a socket representing a specific established connection.
- **Client socket:** the socket on the side actively calling connect.
- **Peer:** the endpoint at the other end of the connection.
- **Local endpoint:** the local address and port of the socket.
- **Remote endpoint:** the address and port of the peer.
- **Handle/descriptor:** the identifier used by the application to operate on the socket.

The listener and connected sockets may belong to the same process, yet they have separate roles and lifecycles. Closing the listener does not mean all connected sockets currently being served automatically close.

### 1.2. General Lifecycle

```mermaid
flowchart TD
    A["Create socket"] --> B{"Role?"}
    B -->|Server| C["Bind local address"]
    C --> D["Listen"]
    D --> E["Accept connection"]
    E --> F["Connected socket"]
    B -->|Client| G["Connect to peer"]
    G --> H["Handshake / connection succeeds"]
    H --> I["Connected socket"]
    F --> J["Exchange data"]
    I --> J
    J --> K["Shutdown / close"]
    K --> L["Release handle and end lifecycle"]
```

This is a general model for connection-oriented communication. Datagram sockets can bind and send/receive datagrams without needing listen/accept in this model.

## 2. Creating a Socket and Initial Configuration

An application usually starts by asking the operating system to create a socket with attributes such as:
- Address family: the address family to use.
- Socket type: the data transmission style, such as stream or datagram.
- Protocol: the specific protocol if one needs to be specified.
- Flags: options such as nonblocking or close-on-exec if supported by the platform.

After creation, the socket exists as a system resource. Creation succeeding only indicates that the local endpoint resource has been allocated; it does not necessarily have a specific local address yet, is not listening, and is not connected to a peer.

### 2.1. Configuring Before Bind or Listen

Some socket options need to be set before a specific milestone. For example:
- Address reuse according to platform semantics.
- Setting nonblocking mode.
- Configuring send/receive buffer sizes.
- Enabling keepalive or protocol options.
- Setting limits or policies related to connections.

Configuration order matters because some options only take effect before bind/listen or before a connection is established. The semantics of each option depend on the OS and API; do not assume options with the same name behave identically across all platforms.

### 2.2. Bind

**Bind** attaches a socket to a local address, typically consisting of an IP address and a port for IP network sockets.

The server side usually binds to the address where it wants to receive connections. The address may be:
- A specific interface address.
- A wildcard address to listen across multiple matching interfaces.
- A specific port.
- A port chosen by the OS if the API allows requesting an ephemeral port.

Bind can fail if the address does not exist, the port is already in use under current rules, permissions are insufficient, or resource limits are reached.

### 2.3. Bind Is Not Listen

Bind only attaches an address to the socket. For a server-side connection-oriented socket, the application also needs to call listen to transition the socket into the role of receiving connection requests. A socket that is bound but has not called listen is not yet a complete listener.

## 3. Listen and Backlog

**Listen** instructs the system to put a connection-oriented socket into a state accepting incoming connection requests. Afterward, the server can call accept to retrieve each established or ready connection according to OS semantics.

### 3.1. What Is Backlog?

Backlog is a hint/limit parameter related to the number of connections waiting to be accepted by the application. How the kernel enforces backlog and organizes queues depends on the OS, version, and protocol.

On some systems, it is necessary to distinguish:
- Connection requests currently in the middle of the handshake.
- Connections that have completed the handshake and are waiting for the application to accept.

Do not treat backlog as a limit on the total number of active connections on the server. It primarily pertains to connections not yet dequeued from the pending queue by the application.

### 3.2. Backlog Too Small

If the application accepts slowly or blocks for a long time, the queue can fill up. New connections may be delayed, rejected, or handled according to kernel and protocol policy. Observable effects from the client side can include timeouts, retries, or connection errors.

### 3.3. Backlog Too Large

Increasing backlog can absorb connection bursts better, but it does not solve having insufficient workers, CPU, or resources to serve accepted connections. Large queues can also mask downstream overload and increase wait times.

Backlog must be chosen alongside accept loop capacity, file descriptor limits, worker pools, memory budget, and connection processing rate.

```mermaid
flowchart LR
    C["Client requests"] --> H["Kernel connection handling"]
    H --> P["Pending / completed connection queue"]
    P --> A["Server accept loop"]
    A --> W["Worker / connection handler"]
    P -.->|"queue full"| R["Delay / reject / retry depending on system"]
```

## 4. Accept: Retrieving a New Connection

**Accept** retrieves a pending connection from the listener. With traditional socket APIs, accept typically returns a new socket representing the specific connection along with peer information. The listener remains alive to receive subsequent connections.

### 4.1. Listener vs. Accepted Socket

| Attribute | Listening socket | Accepted/connected socket |
| --- | --- | --- |
| Role | Receives new connection requests. | Exchanges data with a specific peer. |
| Address | Local address bound by the server. | Local and remote endpoints of the connection. |
| Typical APIs | listen, accept. | read/recv, write/send, shutdown, close. |
| Cardinality | Usually one or a small group of listeners per service. | May have many sockets for many clients. |
| Closing | Stops accepting new connections through that listener. | Ends a specific connection. |

Never use the listener to read client payloads as if the listener itself were each connection. The socket returned from accept has its own state and handle.

### 4.2. Accept Loop

A server typically loops calling accept:
1. Wait for an incoming connection.
2. Retrieve the new connected socket.
3. Hand off the socket to a worker or connection manager.
4. Loop back to wait for the next connection.

```mermaid
flowchart TD
    A["Listener is listening"] --> B["Accept"]
    B --> C{"Connection available?"}
    C -->|Yes| D["Receive connected socket"]
    D --> E["Hand off to handler / worker"]
    E --> A
    C -->|Not yet, nonblocking| F["Wait for readiness / completion"]
    F --> B
    C -->|Error| G["Classify error and apply policy"]
    G --> A
```

In blocking mode, accept can wait until a connection arrives or an error occurs. In nonblocking mode, if no connection is present yet, the API may return a would-block status; the application needs to wait for readiness or retry according to the event loop.

### 4.3. Accept Does Not Mean the Application Has Processed the Client

Accept only creates or retrieves the connected socket. Afterward, the application still needs to:
- Configure required options on the new socket.
- Authenticate or perform application-layer handshakes.
- Create a connection context.
- Register with the event loop or dispatch to a worker.
- Apply timeouts and resource limits.
- Handle errors if handler initialization fails.

A server can accept quickly yet process slowly. Measure accept rate and handshake/application completion rate separately.

### 4.4. Errors in the Accept Loop

Errors may include:
- The listener has been closed.
- Temporarily no connection is available.
- The system is out of descriptors or resources.
- Transient network errors.
- The listener was cancelled during shutdown.
- Configuration or address errors.

Do not retry infinitely on every error. Some errors are transient, some require recreating the listener, and some are intentional shutdown signals.

## 5. Client Connect and the Connection Establishment Process

The client side typically creates a socket and calls **connect** to request a connection to a remote endpoint.

### 5.1. Synchronous Connect

With a blocking API, connect may hold the calling thread waiting for connection establishment or failure. Wait duration depends on the network, peer, timeout, and OS policy.

When connect succeeds, the socket can be used to send/receive data according to the protocol. Success at the TCP layer does not mean the application service is ready or the user is authenticated.

### 5.2. Asynchronous or Nonblocking Connect

With a nonblocking socket, connect may return immediately while establishment is still in progress. The runtime registers interest in writable/readiness or completion per the API. When notified that it can proceed, the application must check the connect outcome using the platform-specified mechanism.

A writable event by itself does not prove the connection succeeded; it may signal that connect finished with either success or error. Skipping the outcome check can cause the application to treat a failed socket as connected.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runtime
    participant N as Network / peer
    C->>R: Create socket and connect
    R-->>C: Connecting / pending
    R->>N: Perform connection
    N-->>R: Handshake succeeds or errors
    R-->>C: Readiness / completion
    C->>R: Check connect result
    R-->>C: Connected or error
```

### 5.3. Handshake

With TCP, establishing a connection involves a handshake so both endpoints synchronize state and protocol parameters. The application usually does not control individual handshake packets directly; the OS handles most of this work.

After TCP connect, the application may still need a higher-layer handshake, such as TLS or a custom protocol. Therefore, distinguish:
- Socket created.
- TCP connection established.
- TLS/session handshake completed.
- Application authenticated and ready to serve.

### 5.4. Timeouts and Retries

Connect can take time or fail. The client should have:
- Connect timeout.
- Overall deadline for the entire operation.
- Retry policy with backoff.
- Maximum attempt limit.
- Cancellation handling.
- Distinction between transient errors and invalid config/destination errors.

Retrying connect does not guarantee a prior application-layer operation did not occur. If the client loses connection after sending a request, idempotency or a status query mechanism is needed to avoid duplicate side effects.

## 6. Connection States and Data Lifecycle

With TCP, the kernel manages the connection state machine. Applications usually observe outcomes such as connected, EOF, I/O error, or close, rather than directly driving every internal state.

### 6.1. Conceptual States

- **Created:** the socket has been created.
- **Bound:** the socket is attached to a local address.
- **Listening:** the server is awaiting connections.
- **Connecting:** the client is establishing a connection.
- **Established:** the connection is established and can exchange data.
- **Half-closed:** one send or receive direction has ended, while the other may remain active.
- **Closing:** both sides are completing protocol close.
- **Closed:** the connection is no longer usable per the contract.
- **Failed:** establishment or exchange failed.

These are application/runtime-level states. TCP has a more detailed state machine, and kernel state names do not necessarily match one-to-one.

### 6.2. General State Machine

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Bound: bind
    Bound --> Listening: listen
    Listening --> Accepted: accept connection
    Created --> Connecting: connect
    Connecting --> Established: handshake succeeds
    Accepted --> Established: connection handed to app
    Connecting --> Failed: timeout / error
    Listening --> Closing: stop accepting new
    Established --> HalfClosed: one-way shutdown
    Established --> Closing: close
    HalfClosed --> Closing: close remaining direction
    Closing --> Closed: protocol close completes
    Failed --> Closed: cleanup
    Closed --> [*]
```

This diagram combines several server/client states into one learning model. A listener can remain alive while many accepted connections sequentially pass through Established and Closed.

### 6.3. A Connection Is Not a Single Data Transmission

Once established, a stream socket provides a byte stream. One send does not necessarily correspond to one recv on the other side; data can be split or coalesced. Application-layer protocols need framing such as length prefixes, delimiters, or structured message formats.

Therefore, connection lifecycle and message lifecycle are two different layers. A single connection can transmit many messages until one side ends or errors.

## 7. Data Exchange and EOF State

While a connection is active, both sides can send and receive independently per the protocol. Operations may be blocking, nonblocking, or asynchronous.

### 7.1. EOF

With a connection-oriented stream, when the peer gracefully closes its send direction, the other side typically observes EOF after reading all remaining data in the receive buffer. EOF indicates the peer will send no more bytes in that direction.

EOF does not necessarily mean the local endpoint's send direction is also closed. A connection can be in a half-closed state.

### 7.2. EOF Differs from Errors

- EOF usually marks the protocol-level end of the peer's send stream.
- Reset or I/O errors indicate the connection terminated abnormally or the operation cannot continue.
- Would-block indicates no data/progress is currently available in nonblocking mode.
- Timeout indicates the wait deadline expired per application or API policy.

Do not treat every case where recv returns no payload as EOF; read the exact API semantics.

### 7.3. Readiness and Completion

- **Readiness notification:** the socket can read/write without blocking under conditions at notification time; the application must still invoke the operation and handle partial results/would-block.
- **Completion notification:** an I/O operation was submitted and the system later notifies that the operation completed along with its result.

These two models differ. Readiness does not mean a complete message's data is ready; completion does not mean a larger application-level transfer is finished if the API permits partial transfers.

## 8. Shutdown, Close, and Half-Close

Closing a network connection is more than deleting a variable or freeing an object. You must distinguish disabling send/receive at the socket layer from releasing the local handle and the protocol closing process at both endpoints.

### 8.1. Shutdown

Shutdown typically allows disabling one or both communication directions:
- Stop sending.
- Stop receiving.
- Stop both sending and receiving.

With TCP, shutting down the send direction can emit an end-of-stream signal (FIN) after queued data according to system semantics. The application can still continue reading on the receive side if only the send direction was shut down.

### 8.2. Half-Close

**Half-close** is the state where one direction of a connection has ended while the other direction remains active. For example, a client finishes sending a request and shuts down its send direction; the server receives EOF on the request stream but can still send the response.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Send request
    C->>S: Shutdown send direction
    Note over C,S: Server receives EOF on request direction
    S->>C: Send response
    C->>S: Continue reading response
    S->>C: Close send direction when finished
```

Half-close is useful when a protocol uses EOF in one direction to mean “I have finished sending,” while still needing the remaining data in the other direction. Not every socket type or protocol shares TCP's half-close semantics.

### 8.3. Close

Close releases the handle/descriptor or decrements the reference to the socket according to the OS model. When no references and no required operations remain, local resources are reclaimed per system rules.

Close does not necessarily:
- Prove the peer received all desired application data.
- Guarantee data is durable on the peer side.
- Wait for all asynchronous operations to finish unless specified by the API.
- Immediately terminate all TCP state in the kernel.
- Close other duplicated handles referencing the same socket.

If a descriptor was duplicated or shared across processes, closing one reference does not necessarily terminate the underlying socket.

### 8.4. Graceful Close and Abortive Close

**Graceful close** allows already-sent data to be processed according to normal closing protocol, usually involving FIN/ACK exchange in TCP. **Abortive close** terminates abnormally, which can cause the peer to observe a reset and lose untransferred data per the contract.

Abortive closing can be triggered by socket options or system conditions. Do not use it as a default “quick cleanup” if the application needs to ensure final data is handled.

### 8.5. FIN and RST Conceptually

- **FIN** indicates an endpoint will send no further data in that direction.
- **RST** indicates an abnormal connection termination/reset according to the protocol.

FIN enables orderly closing; RST typically causes pending operations to fail and the peer to receive an error/reset. Applications need to distinguish graceful EOF from connection errors when handling the protocol.

### 8.6. TIME_WAIT

In TCP, an endpoint may remain in TIME_WAIT after closing to handle delayed segments and ensure safety when reusing the endpoint pair according to protocol rules. This is a kernel state and does not mean the application must keep a socket handle open to keep sending data.

Exact duration and behavior depend on the TCP stack and OS. Do not address TIME_WAIT by arbitrarily changing address-reuse options without understanding semantics and risks.

## 9. Managing Ownership of Listeners and Connections

A server usually has at least two ownership layers:
- A server component owns the listener.
- A connection handler or connection manager owns each accepted socket.

Separating ownership enables shutting down the listener without inadvertently closing all active connections being served, or vice versa.

### 9.1. One Listener, Many Connections

```mermaid
flowchart TD
    S["Server component"] --> L["Listening socket"]
    L --> A["Accept loop"]
    A --> C1["Connection 1"]
    A --> C2["Connection 2"]
    A --> C3["Connection 3"]
    C1 --> H1["Handler 1"]
    C2 --> H2["Handler 2"]
    C3 --> H3["Handler 3"]
    S --> M["Connection manager"]
    M --> C1
    M --> C2
    M --> C3
```

The listener only accepts new connections. The connection manager tracks active sockets and coordinates shutdown/draining.

### 9.2. Ownership Transfer After Accept

When accept returns a new socket, the server must define who owns it:
- The accept loop handles and closes it directly.
- Ownership is transferred to a worker.
- Registered in the connection manager and borrowed by a worker.
- Placed into an event loop with a connection context.

If accept succeeds but handing off to the worker fails, the new socket still must be closed. If ownership transfers successfully, the accept loop should not subsequently close that socket under its own cleanup.

### 9.3. Descriptor Reuse and Stale Handles

An integer descriptor can be reused after close. If one thread holds an old descriptor number and uses it after another thread closed it, that number may represent an entirely different resource.

Safeguards:
- Use wrappers/handles with clear state and ownership.
- Synchronize close with running operations.
- Cancel or drain tasks before releasing.
- Do not share raw descriptors without a lifetime protocol.
- Use generations or tokens if the management layer needs to detect stale handles.

### 9.4. Close Races

One thread reading a socket while another closes it can produce platform- and timing-dependent results. It might error, wake up, or interact with a reused handle if the design fails to manage lifetimes properly.

A safe protocol typically:
1. Transitions the connection to a Closing state.
2. Prevents new I/O submissions.
3. Cancels or waits for running I/O per the API.
4. Waits for handlers to stop accessing the socket.
5. Shuts down/closes the handle.
6. Removes the connection from the registry.

## 10. Timeouts, Cancellation, and Retries

### 10.1. Connect Timeout

Connect timeout limits how long connection establishment waits. Upon expiration, cancel or close the socket per the API contract, because the socket may still be in a pending connect state.

Do not reuse a failed/pending connect socket for another connect attempt unless the API allows it. Usually a new socket must be created per platform rules.

### 10.2. Read/Write Timeout

Read/write timeouts limit how long an operation waits for progress. Distinguish:
- Timeout of a single I/O operation.
- Overall request deadline.
- Connection idle timeout.
- Transport-layer keepalive/probe timeout.

An operation timeout does not necessarily close the connection automatically. The application must decide whether to retry, continue, cancel the request, or close the connection.

### 10.3. Cancellation

Cancellation may be a request to stop an operation or a connection handler. Determine:
- Can the API cancel a pending I/O operation?
- How is completion after cancellation reported?
- Is the buffer still being used by the system?
- Is the socket still valid for subsequent operations?
- Who is responsible for closing?

Do not free the buffer or socket merely because cancel was issued; track the completion/cancellation status of the operation.

### 10.4. Retries and Uncertain Outcomes

If the connection breaks after the client sends a request but before receiving the response, the client does not know whether the server processed it. Retrying can create duplicate side effects.

Solutions can include:
- Idempotency keys.
- Request IDs and status queries.
- Server-side transactions or deduplication.
- Retrying only operations defined as idempotent.
- Backoff and retry limits.

Retrying connect is different from retrying a request. A new connection may succeed without resolving uncertainty about the old request.

## 11. Graceful Shutdown of a Server

A running server has a listener and potentially many active connections. Good shutdown needs to stop accepting new work, give current work a chance to finish within a deadline, and then release resources.

### 11.1. General Shutdown Sequence

1. Transition the service to a Draining state.
2. Stop advertising the endpoint or stop receiving new traffic at the orchestration layer.
3. Stop accepting new connections and close the listener in a way that wakes up the accept loop.
4. Mark existing connections as draining if the protocol supports it.
5. Stop accepting new requests on connections or reject new requests.
6. Wait for in-flight requests and pending I/O to complete.
7. Send responses/flush remaining outbound data within the deadline.
8. Shutdown/close remaining connections according to policy.
9. Stop related workers, event loops, and timers.
10. Release server registries, pools, and resources.

The actual sequence depends on architecture. For example, some systems must deregister from a load balancer before closing the listener; others use internal listeners or a coordinating supervisor.

### 11.2. Shutdown with a Deadline

Graceful shutdown should not wait indefinitely. It can be divided into:
- Grace period: let current requests finish.
- Cancellation phase: request overdue work to stop.
- Forced close: close remaining connections.
- Final cleanup: release workers and metadata.

Timeouts must propagate down to child layers so a handler does not keep waiting indefinitely after the parent deadline has expired.

### 11.3. Closing the Listener While Accept Is Waiting

If the accept loop is blocking, the server needs a mechanism to wake it up on shutdown. Depending on the platform, closing the listener, using a cancellation handle, a separate event, or another wakeup mechanism may be used. The resulting accept outcome must be classified as expected shutdown rather than logged as a critical error.

### 11.4. Connection Draining

Some protocols allow a server to stop accepting new requests while keeping the connection open for in-flight responses to complete. With multiplexed connections, distinguish active streams/requests from the overall connection. Closing the connection immediately can drop multiple in-flight requests.

## 12. TLS and Handshake Layers

In systems with TLS, the TCP connection and the TLS session are two distinct lifecycle layers.

Typically:
1. The TCP socket is established.
2. The TLS handshake authenticates the peer and negotiates security parameters.
3. The application exchanges data through the TLS record layer.
4. A TLS shutdown/close alert is sent according to the contract.
5. The transport socket is closed.

A successful TCP connect does not mean the TLS handshake succeeded. Similarly, closing the TCP socket without executing the proper TLS closing sequence can cause the peer to see an abnormal termination or miss session termination information.

TLS handshakes and close alerts can have their own timeouts, certificate errors, cancellations, and pending data. Applications must manage both layers.

## 13. Measuring Connection Lifecycle

To understand whether a server is accepting and closing properly, track metrics at each phase.

### 13.1. Listener Metrics

- Number of active listeners.
- Successfully bound addresses/ports.
- Successful and failed accept counts.
- Accept rate over time.
- Errors due to resources or descriptors.
- Time the accept loop spends waiting.
- Number of pending connections if provided by the platform.

### 13.2. Connection Metrics

- Active connection count.
- Connect success/failure/timeout.
- Time from connect to established.
- Time from accept to application-ready.
- Idle and busy connection counts.
- EOF, reset, and timeout counts.
- Bytes sent/received.
- In-flight requests per connection.
- Connection age and idle duration.
- Close reasons and drain duration.

### 13.3. Shutdown Metrics

- Time from starting draining to listener closed.
- Active connections remaining at the deadline.
- Completed, cancelled, and force-closed request counts.
- Pending I/O count after cancellation.
- Open descriptors remaining after cleanup.
- Close and cleanup error counts.

Metrics should be associated with safely managed connection IDs or trace IDs; avoid logging raw payloads or unnecessary sensitive data.

## 14. Testing Listener and Connection Lifecycles

A test that only verifies a client can connect is insufficient. You must test success paths, error paths, load, timeouts, and shutdown.

### 14.1. Server Scenarios

- Creating, binding, and listening succeed.
- Binding to a nonexistent address or an already-used port.
- Multiple clients connecting simultaneously.
- Accept loop slowed down or paused.
- Backlog absorbing connection bursts.
- Worker failing to receive the socket after accept.
- Listener closed while accept is waiting.
- Server shutting down with idle connections.
- Server shutting down with in-flight requests.
- Server shutting down with pending I/O.
- Grace period expiration and forced close.

### 14.2. Client Scenarios

- Successful connect.
- Connect timeout.
- Peer refusal or reset.
- Nonblocking connect completing with success and with failure.
- Read receiving partial data.
- Read receiving EOF after half-close.
- Write partial or would-block.
- Timeout/cancel during I/O.
- Connection loss after request sent but before response arrives.
- Retries with and without idempotency.

### 14.3. Ownership and Race Scenarios

- Connection accepted, but handler creation fails.
- Worker and manager concurrently request close.
- Close while read/write is pending.
- Descriptor reused after close.
- Connection removed from registry while a callback is running.
- Repeated shutdown invocations.
- One connection handler fails, yet the listener must continue accepting.

### 14.4. Tools and Observability

You can use:
- Connection tracing and request correlation IDs.
- OS socket/descriptor metrics.
- Runtime task/worker metrics.
- Packet capture when analyzing handshakes or FIN/RST.
- Fault injection for delays, resets, and timeouts.
- Load tests to generate connection bursts.
- Leak detection for descriptors and handles.
- State transition logs with connection IDs.

Avoid drawing conclusions solely from current connection counts. A server might have few active connections while its backlog is full, or have many sockets in kernel closing states no longer directly managed by the application.

## 15. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Bind means the server is listening." | Bind attaches an address; server-side connection-oriented sockets still require listen. |
| "The listener is also the socket used to exchange data with clients." | Accept typically returns a separate connected socket for each peer. |
| "Closing the listener closes all accepted connections." | Listener and accepted sockets have separate lifecycles; the connection manager must clean up active sockets. |
| "Accept succeeding means the application is ready." | Accept only retrieves the connection; handlers, authentication, and protocol handshakes may still follow. |
| "Backlog is the limit on total connected clients." | Backlog pertains to connections waiting to be accepted; active connections are managed separately. |
| "Socket writable after nonblocking connect means connect succeeded." | Check the connect result per API; readiness can signal a completed error as well. |
| "One send corresponds to one recv." | A stream is a byte stream; message framing belongs to the application protocol. |
| "EOF means both directions are closed." | EOF usually reports the peer ended its send direction; local can still send during half-close. |
| "Close guarantees the peer received all data." | Close does not prove application data was processed by the peer; use protocol acknowledgments if required. |
| "Close immediately frees all TCP state." | The kernel may continue handling FIN, retransmissions, or TIME_WAIT after the application handle closes. |
| "Cancelling I/O means the buffer is no longer in use." | Wait for completion/cancellation confirmation per the contract before reusing buffers. |
| "Retrying a request after disconnect is always safe." | The server may have already executed side effects; idempotency or status queries are needed. |
| "Server shutdown only requires closing the listener." | You must drain/cancel connections, requests, workers, and running I/O. |
| "TIME_WAIT means the application forgot to close the socket." | TIME_WAIT is a kernel TCP state following a standard closing sequence. |

## 16. Self-Check Exercises

### Exercise 1. Bind and Listen

A server creates a socket, binds to a port, and waits for client connections without calling listen.

- Which steps have completed?
- Why is the socket not yet a complete listener?
- What needs to be done next?

**Hint:** The socket has been created and bound to an address; for connection-oriented sockets, listen is needed before accepting connection requests.

### Exercise 2. Listener and Accepted Socket

A server accepts three clients and then closes the listener.

- Do the three connected sockets necessarily close along with it?
- Which component should own each socket?
- How can the server continue serving existing connections while stopping new clients?

**Hint:** The listener and accepted sockets are independent in role and lifetime. The connection manager or handler owns accepted sockets; closing the listener stops new accepts, while existing connections can continue.

### Exercise 3. Nonblocking Connect

A client calls nonblocking connect, gets a pending status, and then receives a writable event.

- Can it immediately conclude connect succeeded?
- What must be checked?
- If a timeout occurs, how should the socket be handled?

**Hint:** Writable only indicates the connect process produced a result; check the socket error/result per API. On timeout, cancel/close the socket per the contract and do not reuse it arbitrarily.

### Exercise 4. Half-Close

A client finishes sending a request and shuts down its send direction. The server receives EOF yet still sends a response.

- Why can the server still send?
- What does EOF indicate?
- When do both sides close completely?

**Hint:** Only the client's send direction ended; the server-to-client direction remains active. After the response and necessary data finish, both sides close the remaining direction per the protocol.

### Exercise 5. Close Race

One thread closes a socket while another thread has pending I/O.

- What risks can arise?
- How should cancellation and completion be coordinated?
- Why can raw descriptors be dangerous after close?

**Hint:** I/O may fail or still reference buffers; numeric descriptors can be reused. Stop new operations, cancel/drain I/O, wait for completion, then close; use ownership/handle wrappers.

### Exercise 6. Graceful Shutdown

A server has 500 active connections when it receives a shutdown signal.

- Why shouldn't it just close the listener and exit the process immediately?
- Name the shutdown phases.
- When are deadlines and forced close needed?

**Hint:** In-flight requests may lose responses and buffers/workers may not clean up. Draining, stop accepting, stop new requests, wait for requests/I/O, flush, close; forced close when the grace period expires.

### Exercise 7. Retry After Disconnect

A client sends an order creation command, and the connection is reset before receiving the response.

- Does the client know whether the order was created?
- Why could a retry create a duplicate order?
- Name mechanisms to make retries safer.

**Hint:** The outcome is uncertain; the server may have already committed. Use idempotency keys, request IDs and status lookup, or server-side deduplication.

### Exercise 8. Backlog and Accept Loop

A server has a large backlog, but the accept loop is blocked by a slow processing task.

- What does a large backlog help with?
- What problem does it not solve?
- How should accept and connection processing responsibilities be separated?

**Hint:** Backlog absorbs bursts of pending connections within system limits, but it does not increase worker capacity. The accept loop should retrieve sockets quickly and hand them off to a connection manager/workers with bounded queues and backpressure.

## 17. Takeaways

- A socket is an endpoint/resource; a connection is the communication state between endpoints.
- A connection-oriented server lifecycle typically consists of create, configure, bind, listen, accept; a client typically does create, connect, handshake, then data exchange.
- The listener and accepted sockets have separate roles and ownership; closing the listener does not automatically close connections currently being served.
- Backlog pertains to connections awaiting accept, not the total number of active connections.
- Nonblocking connect requires checking the outcome when notified of readiness/completion; writable alone does not prove the connection succeeded.
- Stream sockets transmit a byte stream; one send does not correspond to one recv, and applications need framing.
- EOF usually indicates the peer ended its send direction; half-close allows the remaining direction to continue.
- Shutdown controls send/receive directions; close releases the handle per contract; FIN, RST, and TIME_WAIT belong to protocol/kernel semantics.
- Buffers and sockets may only be freed after pending I/O and borrowers have finished per the contract.
- Graceful shutdown requires stopping new work, draining requests, handling I/O, closing connections, and releasing workers within a deadline.
- Retrying after disconnect must account for uncertain outcomes and idempotency.
- These principles apply to **program and software runtimes in general**, not tied to a single programming language.
