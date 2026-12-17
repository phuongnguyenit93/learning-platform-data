# Socket as a Managed Resource in a Program's Lifecycle

## 1. What Kind of Resource Is a Socket?

A program communicating over a network usually needs a **socket**. A socket is a communication endpoint provided by the operating system or runtime environment. The program uses the socket to send and receive data, while the operating system manages network state, buffers, queues, addresses, and related resources.

A program typically sees a socket through a handle: this may be a file descriptor, a socket handle, or an abstract object provided by the runtime. The handle allows the program to reference the system resource; that number or token itself is not the entire socket.

Because a socket consumes resources and has state that changes over time, it needs to be managed throughout the program's lifecycle:

1. Create the socket.
2. Configure the necessary options.
3. Bind an address and port if the role requires it.
4. Connect to a peer or transition into a listening state.
5. Exchange data.
6. Stop sending/receiving or cancel pending operations.
7. Close the handle and release resources.

If a processing branch forgets to close a socket, holds a socket for too long, or closes it while another worker is still using it, the program can leak resources, lose data, encounter handle access errors, or fail to accept new connections.

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood as the mechanisms and services that support the execution of **programs and software in general**, not belonging to a single programming language. This lesson views a socket as a system resource with ownership, state, and cleanup rules; API details depend on the operating system and runtime.

### Learning Objectives

After this lesson, learners can:

1. Explain how sockets and handles are managed within a process.
2. Distinguish a listening socket from an accepted connected socket.
3. Describe the phases of create, configure, bind, listen, accept, connect, and close.
4. Distinguish one-way shutdown from closing a socket.
5. Manage ownership when a socket is shared across multiple threads or tasks.
6. Handle timeouts, cancellation, pending I/O, and late completions.
7. Identify socket leaks, descriptor exhaustion, and common lifecycle bugs.

## 2. Socket, Handle, and Network Connection

These three concepts are related but not synonymous:

- **Socket:** a communication endpoint provided by the system, with a type, protocol, state, and buffers.
- **Handle:** a reference that a process uses to operate on a socket. On some systems it is an integer; on others it is an opaque value or object.
- **Connection:** a communication relationship between peers according to a protocol. For TCP, a connection is identified by its endpoints and protocol state; a socket handle is how a process operates on one end of the connection.

A socket may be unconnected, connecting, listening, or connected. Not every socket represents a TCP connection: a datagram socket can send/receive independent packets and has different semantics.

### 2.1. A Handle Is Not a Permanent Identifier

A handle can be reused by the operating system after it is closed. For example, a newly closed file descriptor may be reassigned to a new socket or file. Therefore, you should not store a handle number longer than the resource's lifetime and assume it always refers to the same object.

In asynchronous systems, a stale event can arrive after the handle has been closed and its numeric value has been reused. An operation ID or generation token can be used to determine which instance of use an event belongs to.

### 2.2. A Socket Is a Finite Resource

A socket consumes resources across multiple layers:

- Handles or descriptors in the process.
- Data structures and protocol state in the kernel.
- Send and receive buffers.
- Routing entries, connection state, and network resources.
- Memory of the runtime or application-side wrapper.

Therefore, creating sockets without bounds can exhaust process or system resources even if each socket has not transmitted much data.

## 3. General Lifecycle of a Socket

A server-side connection-oriented socket typically passes through the following conceptual states:

~~~text
          CREATED
             |
             v
        CONFIGURED
             |
             v
          BOUND
             |
             v
         LISTENING
             |
        accept request
             |
             v
       CONNECTED SOCKET
             |
       send / receive
             |
             v
      HALF-CLOSED or
       CLOSING / CLOSED
~~~

A client-side socket typically follows a different path:

~~~text
CREATED -> CONFIGURED -> CONNECTING -> CONNECTED
                                  \-> FAILED
CONNECTED -> SHUTDOWN -> CLOSING -> CLOSED
~~~

This is a conceptual model, not a mandatory state machine for every API. Datagram sockets, machine-local sockets, connectionless sockets, and other protocols may skip or alter some states.

### 3.1. Application State and System State

An application may mark a connection as **CLOSING** as soon as it begins shutting down. However, the kernel may still be processing already-sent data, connection close notifications, or pending I/O operations. The state of the application-side wrapper and the actual state of the system resource need to be coordinated.

### 3.2. Not Every Operation Succeeds

Bind can fail because the address or port is unavailable. Connect can time out or be refused. Accept can return transient errors. Read/write can be partial or report that the peer has closed. Each step needs an appropriate error handling and cleanup path.

## 4. Creating a Socket and Choosing the Communication Type

When creating a socket, a program typically specifies the address family, socket type, and protocol:

- **Address family:** the type of address, such as IPv4, IPv6, or a local machine address family.
- **Socket type:** the data transmission style, such as stream or datagram.
- **Protocol:** a specific protocol or the default choice matching the type.

### 4.1. Stream Socket

A stream socket provides an ordered byte stream. With TCP, the protocol provides connections, transmission control, and detection of certain connection-loss conditions. The application must still define message boundaries itself.

Sending one message on the application side does not guarantee that the receiving side receives it in a single corresponding read. Data may be split across multiple reads, or multiple sends may be coalesced into one read.

### 4.2. Datagram Socket

A datagram socket sends and receives discrete units of data. With UDP, each datagram has its own boundary, but there are no delivery, ordering, or deduplication guarantees like TCP. The application needs to handle those requirements itself if the business logic requires them.

### 4.3. Local Sockets and Other Types

Some systems provide sockets for inter-process communication on the same machine, raw sockets, or specialized socket types. Their capabilities, permissions, and lifecycles depend on the platform.

### 4.4. Creating a Socket Does Not Mean a Connection Exists

After creation, a socket is just a resource endpoint. It may not yet be bound, not yet connected, and not yet ready to exchange data. The application needs to go through the steps appropriate to its client, server, or datagram role.

## 5. Configuring a Socket Before Use

After creation, a program can configure attributes:

- Blocking or non-blocking mode.
- Wait durations or timeouts if the API supports them.
- Send/receive buffer sizes.
- Allowing or disallowing address reuse according to platform rules.
- Enabling/disabling certain protocol algorithms or features.
- Close-on-exec mode or handle inheritance behavior.
- Higher-layer security and protocol options.

There is no single optimal set of options for every socket. Choices must be made based on service type, load, platform, and communication contract.

### 5.1. Blocking and Non-blocking

With a blocking socket, an operation may wait until progress is made, it completes, or an error occurs according to the API contract. With a non-blocking socket, an operation returns immediately if it cannot make further progress right now; the program receives a status such as would-block and waits for the appropriate event.

Non-blocking is often useful when an event loop manages many connections. Blocking can be suitable for dedicated workers or simple programs with a small number of connections.

### 5.2. Configuration Must Match the I/O Model

If the runtime uses a readiness poller, the socket usually needs to be non-blocking so that readiness does not lead to a long wait operation. If using a completion API, the lifetime of buffers and operation contexts must follow that API's contract.

### 5.3. Do Not Assume Options Mean the Same Thing on Every OS

Option names may look identical, but details regarding address reuse, non-blocking inheritance, timeouts, and linger can differ. Rely on platform documentation rather than generalizing from a single operating system.

## 6. Bind: Attaching a Socket to a Local Address

**Bind** attaches a socket to a local address, usually consisting of an IP address and a port. A server typically binds to the address/port where it wants to receive connections or datagrams.

~~~text
socket = createSocket(STREAM)
configure(socket)
bind(socket, localAddress, localPort)
~~~

### 6.1. Binding to a Specific Address

A server can bind to a specific network interface address to receive only traffic arriving at that interface. This is useful when a machine has multiple network interfaces or needs to separate internal and public networks.

### 6.2. Binding to a Wildcard Address

A wildcard address typically means the socket receives on matching addresses of that address family. The exact meaning depends on the platform and IPv4/IPv6 configuration. Do not assume that binding an IPv6 wildcard always includes IPv4 or vice versa.

### 6.3. Port Already in Use

Bind can fail if the address/port conflicts with another socket or if system policy disallows it. Reuse options have specific rules; do not enable them mechanically to mask lifecycle management bugs.

### 6.4. Does a Client Need to Bind?

A client usually lets the operating system automatically choose an appropriate local address and port when connecting. However, a client may bind beforehand if it needs to select a specific interface, source address, or source port.

## 7. Listen and Accept on the Server Side

For connection-oriented sockets, the server typically transitions a bound socket into a listening state using the listen operation. This socket is called a **listening socket**.

~~~text
listener = createSocket(STREAM)
configure(listener)
bind(listener, serverAddress, serverPort)
listen(listener, backlog)

while serverRunning:
    connectionSocket = accept(listener)
    handleConnection(connectionSocket)
~~~

### 7.1. A Listening Socket and an Accepted Socket Are Two Different Resources

The listening socket receives new connection requests. When accept succeeds, the system returns a new socket representing the connection with a specific client.

The listening socket continues to exist to receive other connections. The accepted socket is managed separately and must be closed when the corresponding communication session ends.

Closing an accepted socket does not mean closing the listener; closing the listener also does not automatically replace the cleanup of every accepted socket held by the application.

### 7.2. Backlog

Backlog typically relates to the number of connection requests that can wait to be accepted, though how the operating system interprets and caps the value can differ. It is not a limit on the total number of clients currently being served by the application.

If the application accepts slowly, the connection queue can fill up or the system can reject/drop requests according to platform policy.

### 7.3. Accept Can Be Blocking or Non-blocking

In the blocking model, accept waits until a connection arrives or an error occurs. In the readiness model, the listener reports readable when a connection can be accepted; non-blocking accept still has to handle the case where no connection is ready at the moment of the call.

### 7.4. Configuring the Accepted Socket

Do not assume every option of the listener is inherited identically by the accepted socket. Depending on the platform, non-blocking mode or close-on-exec may need to be set explicitly on the accepted socket.

## 8. Connect on the Client Side

A client usually creates a socket and then calls connect to the server's address and port:

~~~text
clientSocket = createSocket(STREAM)
configure(clientSocket)
connect(clientSocket, serverAddress, serverPort)
~~~

Connect can succeed, be refused, fail due to routing, or time out. With a blocking connect, the thread may wait during establishment. With a non-blocking connect, the operation may report in-progress; the runtime needs to wait for the appropriate event and then check the final result.

### 8.1. Writable Alone Does Not Prove Connect Succeeded

In some non-blocking models, a socket reports writable when the connect process has reached an outcome that needs inspection. The application must query the error state or use completion status according to the API. Writable can correspond to either connect success or failure.

### 8.2. Timeouts and Retries

A connect timeout does not necessarily indicate that the server received no packets at all. The network state may be unknown. Retries need limits, backoff, and proper handling of creating a new socket or closing the old socket according to the contract.

### 8.3. Every Connect Needs a Lifecycle Policy

If connect fails, the application must decide whether the socket can be reused according to the API or needs to be closed and a new socket created. Do not keep a failed socket in a pool and hand it to another request without verifying its state.

## 9. Exchanging Data over a Socket

After connecting or setting up the appropriate endpoint, the application can read and write data.

### 9.1. A Stream Is a Byte Stream

With a stream socket, the application must define framing, for example:

- Length prefix.
- Delimiter.
- Header with a length field.
- Fixed-size data frames.
- A message format with clear parsing rules.

Do not assume one send corresponds to one receive.

### 9.2. A Datagram Preserves Packet Boundaries

With datagrams, one receive typically returns one datagram or an associated status. If the receive buffer is smaller than the datagram, the remainder may be truncated or handled according to API rules. Check the size and truncation status if the platform provides it.

### 9.3. Partial Reads and Partial Writes

A read or write may process only part of the requested bytes. The application needs to track the offset, remaining data, and parser state. Never drop unwritten bytes or resend already-written bytes.

### 9.4. EOF and One-Way Close

With a stream socket, EOF on the read side typically indicates that the peer has finished sending data. That does not necessarily mean the local side cannot send more data. Consider half-close and the application protocol before closing the entire socket.

## 10. Sockets in Asynchronous Models

A socket can be registered with a poller to receive readiness notifications or attached to pending completion operations.

### 10.1. Readiness

The runtime registers interest in readable/writable states. Upon receiving readiness, the application performs non-blocking I/O and checks the actual result. The socket and handle must remain valid for as long as the poller can return events for them.

### 10.2. Completion

The runtime submits an I/O operation. The buffer, operation context, and socket must remain valid per the contract until completion or the corresponding terminal state is received.

### 10.3. Unregister Before Releasing

When closing a socket, the runtime usually needs to stop watching the handle and deal with events already returned by the poller that have not yet been dispatched. Unregistering does not necessarily remove all events already in the batch. Handlers need to check state and generation before accessing the socket.

### 10.4. Do Not Let Callbacks Hold Sockets Indefinitely

A callback or background task can inadvertently hold a reference to a socket after a request has completed. Clearly define who holds ownership and when references must be released.

## 11. One-Way Shutdown and Full Socket Close

For connection-oriented sockets, **shutdown** and **close** serve different purposes:

- **Shutdown:** disables one or both send/receive directions according to API and protocol semantics.
- **Close:** closes the process's handle and begins or completes releasing the reference to the socket resource according to platform rules.

### 11.1. Half-Close

TCP supports one-way closing. For example, the client side can signal that it will send no more data while continuing to receive a response. The server side reads EOF on the client's send stream, processes the received data, and sends the response over the remaining direction.

~~~text
Client                         Server
  |                               |
  | -------- request ------------>|
  |                               |
  | ---- shutdown send ---------->|
  |                               |
  | <------- response ------------|
  |                               |
  | -------- close -------------->|
~~~

This is a conceptual diagram. The specific sequence and closing signals depend on the application protocol.

### 11.2. Shutdown Receive and Shutdown Send

An API may allow disabling the receive direction or send direction separately. After shutting down send, queued data may be processed per system rules and the peer then receives an end-of-stream signal. After shutting down receive, the application can no longer receive data in the normal way.

Do not call shutdown merely because a read operation temporarily returned would-block.

### 11.3. Close Does Not Mean the Peer Has Processed the Data

Closing the local handle is not a business-level confirmation that the peer has received and processed every byte. If confirmation is needed, the application protocol must have a separate ACK or confirmation response.

### 11.4. Linger and Close Behavior

Some platforms provide options affecting whether close waits for outbound data or how unacknowledged data is handled. This behavior can change how close returns and how the connection terminates. Do not rely on the assumption that close always flushes all data or always returns immediately.

## 12. Ownership: Who Is Responsible for Closing the Socket?

A socket needs clear ownership rules. If multiple components hold the handle, it must be clear:

- Who creates the socket?
- Who is allowed to read and write?
- Who has authority to shutdown?
- Who is responsible for closing?
- Who handles the final error?
- Who ensures pending operations have completed?

### 12.1. Single Owner

A model that is easy to reason about has one component own the socket and take responsibility for closing it. Other components send requests or use an interface provided by the owner instead of closing the handle arbitrarily.

For example, the event loop owns the connected socket; workers only receive copied data or buffers whose ownership was transferred, and then return results to the event loop.

### 12.2. Shared Reference Does Not Mean Shared Close Authority

Multiple components may hold a reference to a socket wrapper object, but that does not necessarily mean every component has the authority to close it. You can use a single owner and time-bounded borrowed references.

### 12.3. Duplicate Handles

Some operating systems allow duplicating or inheriting handles. Those handles may refer to the same underlying resource or share certain state. Closing one handle does not necessarily release the final resource if other references remain.

Duplication semantics vary by platform. Each duplicate must be managed and you must track when the final reference is closed.

### 12.4. Ownership Transfer

If a component transfers a socket to a worker or another component, the contract should clearly define the point of transfer:

1. The old component stops accessing it.
2. The new component assumes ownership.
3. State and pending operations are transferred or completed.
4. Only the current owner decides cleanup.

Unclear ownership transfer can lead to double-close or use-after-close.

## 13. Sockets Shared Across Multiple Threads

A socket can be used by multiple threads, but the safety of each API and data ordering must be considered separately.

### 13.1. Multiple Readers

If multiple threads simultaneously read from a stream socket, bytes can be split across reads depending on execution scheduling. One thread might receive the beginning of a message while another receives the rest. This makes the parser difficult to manage if the protocol requires processing as a unified byte stream.

A common design is to have a single reader own the input stream, parse complete messages, and then dispatch tasks to workers.

### 13.2. Multiple Writers

If multiple threads simultaneously write to a stream, data from the writes can interleave depending on the API and operation size. Never assume every large message is always sent as an indivisible block.

You can use a write queue and a single writer, or locks/protocols that guarantee framing order. Track partial writes and offsets for each message.

### 13.3. Close Concurrent with I/O

One thread may be reading while another thread closes the socket. The resulting behavior depends on the OS and API; the operation may fail, be cancelled, or encounter an invalid state. A stopping protocol is needed:

- Mark the socket as closing.
- Stop accepting new operations.
- Cancel or wait for pending operations per the contract.
- Wait until workers are no longer accessing the resource.
- Unregister from the poller.
- Close exactly once according to ownership.

### 13.4. Locks Do Not Replace Ownership

Locks can protect concurrent operations, but they do not by themselves resolve who has the authority to close the socket or how long buffers live. Both ownership rules and synchronization are needed.

## 14. Timeouts, Cancellation, and Pending Operations

A socket can outlive a specific request. A request timeout does not necessarily mean the socket needs to be closed; a connection can be reused for the next request if the protocol allows it.

### 14.1. Connect Timeout

Connect may not have completed when the deadline arrives. The application needs to cancel or close the socket per the API contract, release the operation context, and prevent an old completion from being applied to a new request.

### 14.2. Read/Write Timeout

A timeout on a single read may simply mean the current request cannot wait any longer. The socket may still be valid and continue serving other requests if the protocol supports it. However, if a stream parser has consumed part of a message, the application must know the state of received bytes so it does not corrupt framing.

### 14.3. Cancellation Does Not Always Stop I/O Immediately

An already-submitted I/O operation may continue in the system after the application requests cancellation. Buffers and contexts must not be freed until a terminal status confirms the operation is no longer accessing them.

### 14.4. Late Completions

If a request has timed out or the socket has transitioned to CLOSING, a completion arriving afterward must be checked using operation ID, generation, and state. The stale result may need to be ignored, but the associated resources must still be released properly.

## 15. Socket Leaks and Resource Exhaustion

A **socket leak** occurs when a socket is no longer needed, yet its handle or resource reference is still retained. An application might continuously create sockets and only close them on the success path; omitted error, timeout, or cancellation branches will accumulate handles.

Symptoms may include:

- The process cannot create new sockets or open new files.
- Accept/connect errors appear even though network configuration has not changed.
- Handle/descriptor counts grow over time.
- Kernel memory or process memory grows.
- Old connections remain alive longer than expected.
- Shutdown takes a long time because many sockets are still active.

### 15.1. Common Causes

- Forgetting to close when connect fails.
- Not closing an accepted socket after handling a request.
- Failing to clean up when parsing or authentication fails.
- Timing out while the worker still holds the socket.
- Callbacks or closures holding references longer than necessary.
- Duplicate or inherited handles not being closed in every process.
- A pool holding sockets without bounds or failing to evict broken connections.
- Unregistering from the poller but forgetting to close the handle, or closing while retaining stale registrations/events.

### 15.2. Descriptor Limits

Operating systems typically impose limits on the number of descriptors or handles a process can open. When hitting the limit, socket creation or accept operations can fail. Some systems also enforce resource limits at the user, container, or system-wide level.

Do not handle descriptor exhaustion with infinite retries. Shed load, close unnecessary resources, investigate leaks, and have a recovery policy.

### 15.3. Ephemeral Ports and Connection States

Clients typically use ephemeral source ports chosen by the operating system. Creating and closing connections too rapidly or holding many connections in protocol states can exhaust port ranges or network resources. Consider connection reuse, concurrency limits, and appropriate timeout behavior.

## 16. Deterministic Cleanup and Wrapper Lifecycle

A runtime may wrap a socket handle in a managed object. When the wrapper is destroyed or no longer referenced, the wrapper's memory may be reclaimed, but closing the system socket must follow the resource contract.

### 16.1. Explicit Close

A safe approach is to provide an explicit close/dispose/shutdown operation and call it on every exit path:

~~~text
socket = createSocket()

try:
    configureAndUse(socket)
finally:
    closeSocket(socket)
~~~

This is pseudocode. Mechanisms like `finally`, scope guards, RAII, or equivalent APIs help ensure cleanup when a function returns or raises an error.

### 16.2. Do Not Rely on Garbage Collection to Close Sockets Promptly

If a wrapper is only closed when GC reclaims the object, the closing time can be non-deterministic. The socket may continue occupying descriptors and network resources after the application no longer needs it.

Finalizers or cleanup hooks can serve as a fallback layer in some runtimes, but they should not replace explicit close.

### 16.3. Idempotent Close

A wrapper API can design close to be safe when called multiple times: the first call transitions the state to CLOSED and releases the resource; subsequent calls do not perform duplicate releases. However, do not assume every system API allows closing the same handle multiple times safely, especially if the handle value has already been reused.

A wrapper should track state and ensure only the owner performs the actual close once.

## 17. Graceful Shutdown of a Server

When a server stops, closing the listener immediately is not enough if connections and in-flight requests remain. A graceful shutdown procedure typically includes:

1. Transition the server to stop accepting new requests.
2. Stop accepting or unregister the listener.
3. Notify existing connections of the impending stop if the protocol supports it.
4. Give in-flight requests a bounded period to complete.
5. Stop accepting new data or reject new requests on draining connections.
6. Send final responses and shutdown the send direction appropriately.
7. Cancel or wait for pending I/O according to a deadline.
8. Close accepted sockets and the listener.
9. Release poller registrations, timers, buffers, and worker contexts.

### 17.1. Draining

Draining is the phase where no new work is accepted, while already-accepted work is allowed to finish. A deadline is required so shutdown does not wait indefinitely if a client stops sending data or a worker is blocked.

### 17.2. Force Close

If the deadline expires, the server may have to cancel requests and close remaining sockets. At that point, the application needs to record interrupted requests and rely on the protocol so clients can retry safely.

### 17.3. Do Not Let Workers Outlive the Owner

If a worker still holds sockets or buffers after the server has freed its management objects, use-after-close or leaks can occur. Shutdown needs to wait for workers to finish or transfer ownership according to clear rules.

## 18. Security and Socket Lifecycle Configuration

Socket management also has security aspects:

- Bind only to necessary addresses and network interfaces.
- Limit the number of connections and concurrent requests.
- Set timeouts for handshakes, reads, writes, and requests.
- Limit message and buffer sizes.
- Close the socket when authentication or protocol checks fail.
- Prevent sensitive sockets from being unintentionally inherited by child processes.
- Verify the peer and use an appropriate security layer when communicating over untrusted networks.

### 18.1. Sockets Do Not Automatically Provide Application Encryption

A TCP socket only provides a byte transmission channel. If content confidentiality, peer authentication, and integrity are required, the application needs a security protocol such as TLS or another appropriate mechanism. A security session's lifecycle may have its own handshake and close notification steps.

### 18.2. Closing Secure Connections

For protocols with a session-closing message such as TLS close notification, closing the underlying socket without performing the proper termination procedure can leave the peer unable to distinguish a clean termination from a truncated connection. Follow the protocol and the application's shutdown deadline.

### 18.3. Idle Connections

An open socket with no traffic can hold resources for a long time. Idle timeout, keepalive, or health check policies can help detect dead connections, but these mechanisms have different semantics and latencies; they should not be used interchangeably.

## 19. Observing and Diagnosing Socket Lifecycles

The following metrics help understand how sockets are being created, used, and reclaimed:

| Metric | Question to Answer |
| --- | --- |
| **Open socket count** | How many sockets is the process currently holding? |
| **Accepted connections** | How many connections were accepted over a period of time? |
| **Active/idle connections** | How many connections are processing or waiting? |
| **Connect success/failure** | Did connect fail due to timeout, refusal, or resource errors? |
| **Accept errors** | Is the listener overloaded or hitting descriptor errors? |
| **Socket age** | Which sockets have lived longer than expected? |
| **Close reason** | Did the socket close due to completion, timeout, peer close, or error? |
| **Outstanding I/O** | How many read/write operations are still pending? |
| **Send/receive queue** | How many bytes are waiting to be sent or processed? |
| **Descriptor usage** | What is handle usage relative to the process limit? |
| **Timeout/cancellation count** | How many connections or requests expired/were cancelled? |
| **Connection reuse** | How many connections did the pool reuse and how many did it discard? |

### 19.1. Attach Identifiers and Close Reasons

Log the connection ID or generation, peer endpoint at an appropriate level, creation timestamp, state, associated request, and close reason. Do not log only the descriptor number because that number can be reused.

### 19.2. Distinguishing a Socket Leak from a Valid Idle Connection

A long-lived socket is not necessarily a leak. Connection pools or long-lived connections may be intentional by design. Compare socket age against idle timeout policy, owner state, request count, and whether it is reusable.

### 19.3. Observe Both Process and OS Sides

The socket count reported by an application wrapper can differ from the handle count held by the kernel if there is duplication, inheritance, or cleanup bugs. When suspecting a leak, cross-check runtime statistics with OS tools.

## 20. Comprehensive Example: Client Managing a Connection

A client connects to a service, sends a request, receives a response, and then closes the connection:

~~~text
socket = createSocket(STREAM)

try:
    configureTimeouts(socket)
    configureNonBlockingIfNeeded(socket)

    connectWithDeadline(socket, serverAddress)
    sendAllWithDeadline(socket, requestBytes)
    response = receiveFramedResponse(socket, deadline)

    return parseResponse(response)

finally:
    unregisterFromPollerIfRegistered(socket)
    cancelOrResolveOutstandingOperations(socket)
    closeSocketOnce(socket)
~~~

### 20.1. Cases That Must Clean Up

- Socket creation succeeds, but configuration fails.
- Connect is refused or times out.
- Sending the request succeeds only partially and then errors.
- Receiving a malformed response.
- The request is cancelled.
- The worker errors midway while using the socket.
- A completion arrives after the request has already ended.
- Shutdown occurs while the connection is still active.

Every branch must bring the socket to a deterministic state and release ownership properly.

## 21. Comprehensive Example: Server Managing a Listener and Connections

A server typically has one listener that lives throughout the period of accepting connections, while each accepted socket has its own lifecycle:

~~~text
listener = createSocket(STREAM)
configureListener(listener)
bind(listener, address, port)
listen(listener, backlog)

try:
    while serverAccepting:
        clientSocket = acceptNonBlocking(listener)

        if clientSocket.wouldBlock:
            waitForListenerReadiness()
            continue

        configureAcceptedSocket(clientSocket)
        connection = createConnectionOwner(clientSocket)
        registerConnection(connection)

    stopAccepting()
    drainActiveConnections(deadline)

finally:
    unregisterListenerIfNeeded(listener)
    closeSocketOnce(listener)
    closeRemainingConnectionsByOwner()
~~~

This is pseudocode. In practice, the accept loop may be driven by an event loop; draining and closing each connection is performed by its corresponding owner. Do not let the listener and accepted sockets share a single ownership variable that could cause a cleanup branch to close the wrong resource.

## 22. Common Misconceptions

**Misconception 1 — “A socket is the connection.”**  
A socket is a resource endpoint; it may be unconnected, listening, or used for datagrams.

**Misconception 2 — “A listening socket is also the socket used to exchange data with clients.”**  
The listener receives connection requests; accept creates a separate socket for each connection session.

**Misconception 3 — “A successful accept means the listener is no longer needed.”**  
The listener continues accepting new connections until the server stops serving.

**Misconception 4 — “Writable after a non-blocking connect means connect succeeded.”**  
You must check the completion or error status according to the API.

**Misconception 5 — “One send corresponds to one receive.”**  
A stream is a byte stream; the application must handle framing and partial I/O itself.

**Misconception 6 — “Close guarantees the peer has received and processed the data.”**  
Closing a local handle is not a business-level ACK. If confirmation is needed, the protocol must provide it.

**Misconception 7 — “Shutdown and close are the same operation.”**  
Shutdown can disable one communication direction; close closes the local handle according to platform rules.

**Misconception 8 — “A request timeout means every socket must be closed.”**  
The socket may be reusable if the protocol and state allow; distinguish request lifecycle from connection lifecycle.

**Misconception 9 — “Once the wrapper is reclaimed by GC, the socket is guaranteed to close immediately.”**  
GC does not guarantee reclamation timing; explicit close or deterministic cleanup is needed.

**Misconception 10 — “Multiple threads using the same socket is always safe.”**  
You must consider byte ordering, parsers, concurrent operations, ownership, and close coordination.

**Misconception 11 — “Closing one duplicate handle always frees the underlying socket.”**  
The resource can stay alive while other handles still reference it; semantics depend on the operating system.

**Misconception 12 — “If descriptor counts aren't rising, there cannot be a socket leak.”**  
Wrappers, connection pools, buffers, or I/O state can still be retained even if descriptor measurements do not fully reflect it.

## 23. Self-Check

### Scenario A: Listener and Accepted Socket

A server successfully accepts a client. After finishing processing that client, should it close the listener?

**Hint:** No, if the server still needs to accept new connections. Close the client's accepted socket; keep the listener until stopping service.

### Scenario B: Non-blocking Connect

A socket reports writable after an asynchronous connect. Can you send a request immediately without checking the connect status?

**Hint:** No. Writable may signal that the connect process reached either success or an error. You must check completion/error according to the API.

### Scenario C: Partial Write

An application needs to send 1,000 bytes, but the first write sends only 300 bytes. What is the next step?

**Hint:** Save offset 300 and continue from byte 300 when writable; do not resend all 1,000 bytes from the beginning.

### Scenario D: Half-Close

A client finishes sending a request and shuts down its send direction, yet still needs to receive a response. The server reads EOF. Does it have to close the connection immediately?

**Hint:** No. The server can process the received data and send the response over the remaining direction if the protocol permits.

### Scenario E: Timeout and Late Completion

A request times out while an I/O operation is still pending. Can the buffer be freed immediately?

**Hint:** Not until the API confirms the operation is no longer accessing the buffer. Late completions must be matched by operation ID/generation and handled according to request state.

### Scenario F: Socket Leak

Open socket counts steadily climb after each time a client encounters an authentication error. What should be checked?

**Hint:** Whether the authentication error path closes the accepted/client socket; whether callbacks, workers, or pools still hold references; and whether unregister and close are executed by the proper owner.

### Scenario G: Multiple Writers

Two workers concurrently write long messages onto the same stream socket. Why might the receiving parser encounter interleaved data?

**Hint:** Writes do not implicitly create message boundaries. Use a single write queue/owner or synchronization mechanism to preserve framing and order.

## 24. Core Takeaways

**A socket is a system resource with its own handle, state, ownership, and lifecycle.** Managing a socket properly requires coordinating protocol state with application and runtime state.

- Creating a socket only creates the resource endpoint; bind, listen, accept, or connect perform subsequent steps depending on the role.
- A listening socket and an accepted socket are two distinct resources.
- Readiness only permits attempting I/O; read/write can be partial and must handle EOF, would-block, or errors.
- Completion and cancellation require clear operation context, buffer lifetime, and terminal state.
- Shutdown can close one communication direction; close closes the local handle per the platform contract.
- Ownership must define who reads, writes, shuts down, and closes; duplicate handles must be managed separately.
- Socket leaks and descriptor exhaustion typically stem from error paths, timeouts, callbacks, or workers failing to clean up.
- Graceful shutdown requires stopping new work, draining in-flight requests, and closing sockets in the proper order.
- GC does not replace explicit close for system resources.

When sockets are treated as resources with a deterministic lifecycle, a program can avoid handle leaks, handle network errors in a controlled way, and shut down safely. These are principles of **program and software runtimes in general**, independent of any programming language.
