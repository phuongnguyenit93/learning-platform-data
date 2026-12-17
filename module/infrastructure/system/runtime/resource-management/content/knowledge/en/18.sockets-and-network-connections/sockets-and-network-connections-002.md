# Ownership of Sockets, Input Streams, and Output Streams

## Objectives

A TCP connection in Java is typically represented by a Socket together with two data streams: an InputStream for receiving bytes and an OutputStream for sending bytes. These three objects appear to be three separate resources, but their lifecycles are tightly coupled. Closing either stream provided by a Socket closes the Socket; closing the Socket also closes both streams.

If multiple components believe they are the owner, one component can accidentally close the connection while another is still reading or writing. Conversely, if no one claims clear ownership, sockets and file descriptors can remain held after a request finishes, exhausting connection ports or process resources.

After this lesson, learners can:

- Identify the owner of a Socket and its attached streams.
- Understand the lifecycle relationship between Socket, InputStream, and OutputStream.
- Use try-with-resources without accidentally closing connections prematurely.
- Distinguish closing the entire socket from shutdownInput and shutdownOutput.
- Safely transfer ownership of an accepted socket to a worker.
- Design APIs that prevent multiple components from closing the same connection.
- Handle timeouts, I/O errors, cancellation, and connection pools according to proper ownership.

The examples focus on TCP Socket in Java. Some APIs such as HTTP clients, TLS sockets, SocketChannel, or connection pools have their own contracts; check the implementation documentation before applying resource-closing patterns.

## 1. One Socket, Two Data Streams

When creating a TCP connection with Socket, the application can obtain:

- InputStream from Socket.getInputStream() to read received data.
- OutputStream from Socket.getOutputStream() to write outgoing data.

The two streams represent the two data transfer directions of one connection. They are not two independent sockets and do not have independent lifecycles.

~~~text
                 Socket
                    |
          +---------+---------+
          |                   |
          v                   v
     InputStream         OutputStream
      read bytes          write bytes
          |                   |
          +---------+---------+
                    |
              TCP connection
~~~

A Socket owner is responsible for terminating the connection and ensuring both transfer directions are released. Wrappers such as BufferedInputStream, BufferedOutputStream, DataInputStream, or BufferedWriter only wrap the underlying stream; they do not create a new TCP connection.

## 2. Critical Close Rules for Socket

Java defines the following relationships:

- Calling Socket.close() closes the socket and associated streams.
- Closing the InputStream returned from Socket.getInputStream() also closes the associated socket.
- Closing the OutputStream returned from Socket.getOutputStream() also closes the associated socket.
- Once the socket is closed, neither stream can continue to be used for communication.

Therefore, closing InputStream cannot be treated as releasing only the read direction while keeping OutputStream operational. To stop one transfer direction while keeping the other active, use Socket's half-close methods.

### Example: Closing One Stream Closes the Entire Connection

~~~java
Socket socket = new Socket(host, port);
InputStream input = socket.getInputStream();
OutputStream output = socket.getOutputStream();

input.close();

// Socket is already closed; cannot continue writing through output.
output.write(data);
~~~

After input.close(), the write call is no longer valid because the socket is closed. Similarly, output.close() also closes the socket and renders the read direction unusable.

This is a common source of bugs when a helper method simply wants to release a stream without knowing that the stream belongs to a Socket owned by the caller.

## 3. Choosing One Owner for the Entire Socket

A simple and easily verifiable rule is: the component that creates or receives ownership of the Socket is responsible for closing the Socket exactly once at the lifecycle boundary.

Other components may:

- Receive the Socket to execute the protocol.
- Read and write through provided streams.
- Use wrappers to buffer or convert bytes.
- Report errors to the owner when unable to continue.

However, helpers must not arbitrarily close the underlying stream if the contract does not grant them that authority.

### Ownership in a Synchronous Call

~~~java
public Response callServer(
        String host,
        int port,
        byte[] request) throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(
            new InetSocketAddress(host, port),
            3000
        );
        socket.setSoTimeout(5000);

        InputStream input =
            new BufferedInputStream(socket.getInputStream());
        OutputStream output =
            new BufferedOutputStream(socket.getOutputStream());

        output.write(request);
        output.flush();

        return readResponse(input);
    }
}
~~~

Socket is the resource managed by try-with-resources. Both wrappers live only within the socket's scope; upon exiting scope, the socket closes both underlying streams. This example assumes readResponse() reads the response completely per protocol framing and does not close input.

Do not declare Socket, InputStream, and OutputStream as three independent resources in try-with-resources if a full-duplex connection must be maintained. When closing the output wrapper, it closes the underlying stream and cascades to closing the Socket before code can continue reading the response.

## 4. Wrapper Streams Inherit Ownership of the Underlying Stream

Wrappers typically call close() on the stream they wrap:

| Wrapper | Impact on Close |
| --- | --- |
| BufferedInputStream | Closes underlying InputStream |
| BufferedOutputStream | Closes underlying OutputStream |
| DataInputStream | Closes underlying InputStream |
| DataOutputStream | Closes underlying OutputStream |
| InputStreamReader / BufferedReader | Closes reader and underlying stream |
| OutputStreamWriter / BufferedWriter | Closes writer and underlying stream |
| ObjectInputStream | Closes underlying input stream |
| ObjectOutputStream | Closes underlying output stream |
| PrintWriter | Closes underlying writer; pay attention to I/O error reporting |

If the underlying stream comes from a Socket, closing the wrapper generally leads to closing the Socket. Wrapping a stream does not transfer socket ownership into an independent resource.

### Helpers Should Not Close Borrowed Streams

Error-prone pattern:

~~~java
void writeMessage(OutputStream output, byte[] message)
        throws IOException {
    try (OutputStream owned = output) {
        owned.write(message);
    }
}
~~~

This method closes the stream passed in by the caller. If the stream belongs to a Socket session still needed to read a response, the connection is closed unexpectedly.

A better pattern when a helper only borrows the stream:

~~~java
void writeMessage(OutputStream output, byte[] message)
        throws IOException {
    output.write(message);
    output.flush();
}
~~~

The method contract should clearly state that the stream is a borrowed resource: the helper does not close it. The Socket owner will close the connection when the entire transaction finishes.

If a method receives a resource and is responsible for closing it, express this clearly via naming or API documentation, such as consumeAndClose() or an AutoCloseable abstraction with dedicated ownership.

## 5. Flush Is Not Close

BufferedOutputStream and BufferedWriter may hold data in an application-side buffer. Calling flush() pushes buffered data down to the underlying stream without closing it.

~~~java
BufferedOutputStream output =
    new BufferedOutputStream(socket.getOutputStream());

output.write(requestBytes);
output.flush();

// Can still continue reading response from the socket.
Response response = readResponse(socket.getInputStream());
~~~

For request/response protocols, flushing is usually necessary before waiting for a response so request data does not remain in the application buffer.

Flush does not guarantee the peer has received, processed, or committed the data. It only forwards data through the underlying stream layer; final communication state must be confirmed at the application protocol level.

Do not use close() merely to force a buffer to write if further reads or writes are still needed on the same socket. Call flush() on the buffer and continue the session.

## 6. Half-Close: Closing One Transfer Direction

TCP supports independently closing the send and receive directions. Socket provides:

- shutdownOutput(): stops sending data from the local side; the peer will receive EOF after previously sent data is delivered.
- shutdownInput(): stops receiving data; subsequent reads return EOF and later incoming data is discarded.

These two methods differ from close(). The socket can still be used in the remaining direction after an appropriate half-close.

### Sending Request, Signaling EOF, Then Reading Response

Some protocols use EOF to signal that the client has finished sending its request:

~~~java
try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress(host, port), 3000);
    socket.setSoTimeout(5000);

    BufferedOutputStream output =
        new BufferedOutputStream(socket.getOutputStream());
    InputStream input =
        new BufferedInputStream(socket.getInputStream());

    output.write(requestBytes);
    output.flush();
    socket.shutdownOutput();

    byte[] response = readUntilEof(input);
    processResponse(response);
}
~~~

Order is critical: flush the buffer first, then shutdownOutput(). The client continues reading the response until the peer closes its send direction. Finally, try-with-resources closes the entire Socket.

If output.close() were called instead of shutdownOutput(), the Socket would be closed completely per stream contracts; the client could lose the ability to read the response.

### When to Use shutdownInput()?

shutdownInput() is useful when the application decides not to receive further data but still wants to keep the send direction open for some time. It is not a way to release only InputStream while continuing to use OutputStream by calling input.close().

Use half-close only when the protocol defines clear semantics for EOF or stopping one direction. Many application protocols require keeping both directions open until the exchange completes.

## 7. Closing Socket from Another Thread to Cancel I/O

A thread may be blocking in read() while the owner receives a cancellation request. With classic Socket, closing the Socket from the owner usually causes pending I/O operations to terminate with IOException or SocketException.

Model example:

~~~text
Owner / lifecycle thread
       |
       | socket.close()
       v
     Socket ------------------+
       ^                      |
       |                      v
       +---------------- Reader thread
                              blocking in read()
                              receives IOException
                              runs cleanup
~~~

This is one way to wake up a worker waiting on I/O, but clear ownership is required: the owner is authorized to close the Socket, and the worker knows cancellation errors can occur and does not misreport them as normal protocol errors.

Do not let multiple components arbitrarily close the same Socket. A single owner should coordinate cancellation and close; remaining components signal a stop request or finish their own work.

## 8. Timeouts for Connections and Read Operations

A Socket can hold resources for a very long time if connect or read waits indefinitely. Set timeouts aligned with the request deadline.

### Connect Timeout

~~~java
Socket socket = new Socket();
try {
    socket.connect(
        new InetSocketAddress(host, port),
        3000
    );
    communicate(socket);
} finally {
    socket.close();
}
~~~

The timeout parameter limits how long connection establishment waits. If connect fails or times out, the owner must still close the created Socket.

### Read Timeout

~~~java
socket.setSoTimeout(5000);
~~~

Read timeout applies to read operations on the Socket. When time expires, read throws SocketTimeoutException. The Socket remains open; the application can decide to retry, continue waiting, or close the connection per policy.

A timeout does not automatically close the socket. The owner must decide lifecycle actions after timeout and ensure the connection is never left unmanaged.

### Timeout Is Not Overall Deadline

If a transaction has multiple reads, each read can consume nearly the entire read timeout. Total transaction time can therefore exceed the configured timeout.

Compute an overall deadline using a monotonic clock and set remaining time for each operation. When the deadline expires, the owner requests termination, closes the socket if needed, and waits for the worker to finish within limits.

## 9. Client Socket: Closing on Every Exit Path

Clients typically open a socket for a single transaction or session. Use try-with-resources to close the socket on success, protocol error, timeout, or exception:

~~~java
public Result request(
        String host,
        int port,
        byte[] payload) throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(
            new InetSocketAddress(host, port),
            2000
        );
        socket.setSoTimeout(4000);

        InputStream input = socket.getInputStream();
        OutputStream output = socket.getOutputStream();

        writeFrame(output, payload);
        output.flush();

        return readFrame(input);
    }
}
~~~

Socket is the resource owner in this scope. InputStream and OutputStream are borrowed to execute the protocol; they are not closed independently mid-session.

If retries are needed, each attempt must have its own Socket lifecycle. Never keep a failed socket and reuse it as if it were still in a valid state.

## 10. ServerSocket and Accepted Socket Are Two Different Resources

ServerSocket listens for new connections. Each successful accept() gives the server a separate Socket representing that client.

Closing ServerSocket:

- Stops the listener and releases the listening port.
- Causes blocking accept() calls to terminate with a socket error.
- Does not automatically close all previously accepted Sockets.

Each accepted Socket needs its own owner, usually a worker or connection handler. Thus the server must manage both the listener and the set of active connections.

~~~text
ServerSocket (listener owner)
       |
       +-- accept() --> Socket A --> Handler A
       |
       +-- accept() --> Socket B --> Handler B
       |
       +-- accept() --> Socket C --> Handler C
~~~

The listener and accepted sockets have independent lifecycles. Shutting down the listener does not replace closing running connection handlers.

## 11. Transferring Accepted Socket Ownership to a Worker

When a server submits an accepted Socket to an executor, ownership must be transferred explicitly:

1. The accept loop creates or receives the Socket.
2. The accept loop transfers ownership to the handler by submitting the task.
3. The handler closes the Socket in try-with-resources.
4. If the executor rejects the task, the accept loop retains ownership and must close the Socket.

Example:

~~~java
Socket client = server.accept();

try {
    executor.execute(() -> {
        try (Socket ownedSocket = client) {
            handleClient(ownedSocket);
        } catch (IOException e) {
            recordClientFailure(e);
        }
    });
} catch (RejectedExecutionException e) {
    try {
        client.close();
    } catch (IOException closeError) {
        e.addSuppressed(closeError);
    }
    recordRejectedConnection(e);
}
~~~

When execute() succeeds, the handler is responsible for closing the socket. When execute() fails, the handler does not run, so the accept loop must close the socket. Skipping the rejection branch can leak an accepted socket every time the executor is overloaded.

Do not close client immediately after execute() succeeds; that would leave the handler with an already-closed socket.

## 12. Server Shutdown and Active Connections

A server typically needs two phases:

1. Stop accepting new connections by closing ServerSocket.
2. Allow current handlers to finish within a grace period; after the deadline, request cancellation and close remaining sockets.

A connection registry can help the owner track accepted sockets:

~~~java
private final Set<Socket> activeSockets =
    ConcurrentHashMap.newKeySet();
~~~

The handler registers the socket when starting and removes it from the registry when finishing:

~~~java
void handleOwned(Socket socket) {
    activeSockets.add(socket);
    try (Socket owned = socket) {
        handleClient(owned);
    } catch (IOException e) {
        recordClientFailure(e);
    } finally {
        activeSockets.remove(socket);
    }
}
~~~

When shutdown exceeds the grace period, the lifecycle owner can close remaining sockets to wake up blocked handlers. Synchronize with closing the listener and avoid leaving newly accepted sockets unclosed after the registry transitions to stopping state.

This example only illustrates ownership; production implementations must guard against races between accept, socket registration, and shutdown. One approach is a lifecycle lock or stopping flag combined with atomic registration: if shutdown has started, newly accepted sockets must be closed immediately.

## 13. Connection Pools: Borrower Owns Lease, Pool Owns Socket

In a connection pool, callers typically borrow a connection or lease from the pool. The caller does not necessarily own the physical TCP socket.

Distinguish:

- The pool creates, stores, validates, and closes physical connections.
- The borrower owns the lease for the duration of the borrow.
- The borrower must return the lease according to the pool API.
- The pool decides whether to reuse or discard the physical connection.

Do not directly close the raw Socket or underlying stream of a pool-managed connection unless the pool API explicitly specifies it. Doing so can cause the pool to believe the connection is still valid and hand it out to the next borrower.

~~~text
Connection Pool
  owns physical socket
       |
       | borrow
       v
Borrower owns lease
       |
       | use / return
       v
Pool validates and reuses or closes socket
~~~

### Lease APIs May Be AutoCloseable

Some clients or pools use close() on a logical connection to return the lease to the pool rather than closing the physical socket. This is specific to the library's contract; do not infer behavior solely from the method name close().

Read the API documentation to learn:

- Does close() return the lease or close the physical socket?
- Can streams obtained from the connection be closed independently?
- How do I/O errors mark a connection invalid?
- Who is responsible for validating and evicting broken connections?
- Is the borrower allowed to hold the connection across multiple requests?

## 14. Do Not Let Streams Escape Connection Scope

An API returning an InputStream can inadvertently extend a Socket's lifecycle:

~~~java
public InputStream openResponse() throws IOException {
    Socket socket = connect();
    return socket.getInputStream();
}
~~~

The caller receives only a stream and has no explicit handle to close the Socket or know that closing the stream closes the entire connection. If the caller forgets close, the socket can leak.

A better design returns a session with explicit ownership:

~~~java
try (SocketSession session = openSession()) {
    session.writeRequest(request);
    return session.readResponse();
}
~~~

SocketSession implements AutoCloseable and holds the Socket internally. It can provide read/write methods instead of returning raw streams to multiple callers. The session's close() closes the Socket in a single place.

If returning a stream is necessary, the API must explicitly state that the caller owns the stream and that the stream is bound to the connection lifecycle; the caller must close it before the session is released.

## 15. Can InputStream and OutputStream Be Used Concurrently?

TCP supports simultaneous bidirectional transfer. One thread can read while another thread writes on the same Socket, provided the protocol and stream usage are properly synchronized.

However:

- Do not have two threads read the same InputStream concurrently unless the protocol has clear frame separation.
- Multiple threads writing to the same OutputStream can interleave message bytes; use a single writer thread or per-frame locking.
- One thread closing a stream closes the Socket and affects the other thread.
- Socket.close() from the owner can terminate pending read/write operations.

Example:

~~~java
ExecutorService ioWorkers = Executors.newFixedThreadPool(2);

Future<?> reader = ioWorkers.submit(() -> readLoop(socket));
Future<?> writer = ioWorkers.submit(() -> writeLoop(socket));
~~~

When using two workers like this, the owner must coordinate shutdown: request the writer to stop, close the socket when needed to wake the reader, wait for both workers to finish, and only then report that session cleanup is complete.

## 16. Closing Sockets on Error and Preserving the Root Cause

Try-with-resources ensures the Socket closes even if reading or writing throws IOException:

~~~java
try (Socket socket = connect()) {
    exchange(socket);
} catch (IOException e) {
    reportNetworkFailure(e);
}
~~~

If close() also fails while handling another exception, Java records the close error as a suppressed exception. It can be inspected via getSuppressed() during investigation.

Do not overwrite the original error with a close error if the root cause was a read or write failure. Log both the root cause and suppressed exceptions for complete context.

### Do Not Ignore Errors in PrintWriter

PrintWriter generally does not throw IOException from print/println/write methods; it stores an internal error flag. If using PrintWriter over a Socket, call checkError() or prefer writers/streams with explicit error-reporting contracts.

Closing PrintWriter still closes the underlying writer and stream, which can close the Socket. Do not let a helper create a PrintWriter and close it while the session still needs the connection.

## 17. SocketChannel and Stream Adapters

Java NIO has SocketChannel, a channel representing a socket connection. Closing SocketChannel closes the channel and its associated socket.

Channels.newInputStream(channel) and Channels.newOutputStream(channel) create stream adapters for the channel. These adapters are bound to the channel and can close the channel when closed.

If the same channel is wrapped into input and output adapters, do not treat the two adapters as independent resources. Closing one adapter can close the channel and render the other adapter unusable.

Choose one owner for the SocketChannel; the adapters are views or wrappers borrowing that channel. The owner closes the channel when the session ends.

## 18. Network Resources Beyond File Descriptors

Closing a Socket releases process resources, but TCP state in the kernel may persist for a period of time:

- A normally closed connection can enter TIME_WAIT at one end per the TCP state machine.
- TIME_WAIT does not mean the application's Socket object or file descriptor is still open.
- Many short-lived connections can increase pressure on ephemeral ports and network state tables.
- Unclosed or long-held connections can increase descriptor count, kernel memory, and connection state.

Do not address TIME_WAIT by omitting close or arbitrarily tweaking TCP settings. First determine whether the application is unintentionally holding Sockets, opening too many short-lived connections, or lacking connection reuse.

Connection pools or keep-alive can reduce connection creation overhead, but make ownership and connection limits even more important.

## 19. Common Ownership Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Helper closes borrowed InputStream | Socket closes before response is read | Define borrowed stream and do not close in helper |
| Closing OutputStream to flush | Socket closes, losing ability to read further | Call flush() |
| Using close() when only signaling end of send | Closes both directions | Use shutdownOutput() after flush |
| Creating wrappers and forgetting to close Socket owner | Holds file descriptor and connection | Place Socket in try-with-resources |
| Submitting accepted Socket without handling rejection | Socket leaks when executor rejects | Close socket in rejection branch |
| Closing ServerSocket thinking accepted sockets close automatically | Handlers keep holding connections | Track and stop each accepted Socket |
| Borrower closes physical socket in pool | Pool hands out broken connection | Return lease per pool API |
| Returning raw stream from a method | Ambiguous ownership and easy leaks | Return AutoCloseable session or document transfer |
| Two writers writing to the same stream unsynchronized | Message bytes can interleave | Single writer or per-frame lock |
| Catching IOException and continuing to use socket | Uses potentially broken connection | Mark invalid and close via owner |

## 20. Testing Socket Lifecycle

Ownership tests should verify both protocol behavior and resource release:

1. On request success, the socket is closed at the right time.
2. On connect timeout, the created socket is closed.
3. On read timeout, retry or close policy is executed.
4. When a helper throws IOException, the owner still closes the socket.
5. When an accepted socket is submitted successfully, the handler closes it.
6. When the executor rejects, the accept loop closes the accepted socket.
7. On server shutdown, accept() is woken up and the listener closes.
8. When a handler is blocked, the owner can close the socket to cancel I/O.
9. When using half-close, the remaining direction continues working per protocol.
10. When using a pool, the lease is returned even on exceptions.

Use a loopback server on a dynamic port in tests to avoid external service dependencies. Synchronize tests with latches or barriers instead of arbitrary sleeps. Verify socket closure with Socket.isClosed() on test-managed handles, while verifying the server observes EOF or connection termination per protocol.

Socket.isClosed() reflects the local state of the Socket object; it does not prove the peer received all data or that the peer application processed the request. Use application-protocol acknowledgements if that confirmation is required.

## 21. Socket and Stream Ownership Checklist

- [ ] Every Socket has a single owner responsible for closing it.
- [ ] InputStream and OutputStream are treated as two directions of the same Socket.
- [ ] Never close a borrowed stream while the owner still needs the connection.
- [ ] Stream wrappers are not treated as independent resources from the underlying Socket.
- [ ] Use flush() to push buffers without closing the connection.
- [ ] Use shutdownInput()/shutdownOutput() only when the protocol requires half-close.
- [ ] Socket is inside try-with-resources or an equivalent lifecycle handle.
- [ ] Connect timeout and read timeout match the deadline.
- [ ] Accepted Socket ownership is explicitly transferred to the handler.
- [ ] Executor rejection closes unhanded accepted Sockets.
- [ ] Server shutdown closes the listener and manages accepted sockets separately.
- [ ] Borrowers return leases instead of closing pool physical sockets.
- [ ] SocketChannel and stream adapters share a single owner.
- [ ] Cleanup runs on success, error, timeout, and cancellation.
- [ ] Tests verify local close, peer EOF, and cleanup per contract.

A Socket owns both InputStream and OutputStream; closing either stream obtained from a Socket closes the entire connection. Therefore, assign ownership to a single component, have helpers only borrow streams, use flush when pushing buffers, and use shutdownOutput or shutdownInput when the protocol requires half-close. On servers, accepted sockets must be handed off to handlers or closed if submission fails; with connection pools, borrowers return leases while the pool manages physical sockets. Clear ownership prevents accidentally closing active connections and prevents leaking file descriptors, sockets, or connection ports.
