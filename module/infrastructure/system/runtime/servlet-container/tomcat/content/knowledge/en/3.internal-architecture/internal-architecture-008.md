# Endpoint, Socket, and Connection Processor

When a client sends an HTTP request to Apache Tomcat, the request must traverse several layers before reaching a Servlet. Tomcat needs a network connection entry point, a socket representing the TCP connection, a mechanism to monitor read/write readiness, and a processor that understands the HTTP protocol. In the Coyote architecture, these responsibilities are divided among **Endpoint**, **socket wrapper/connection handler**, and **Processor**.

These three concepts are often lumped together as "the server handling requests," yet they do different jobs:

- **Endpoint** manages the Connector's network endpoint: binding an address/port, accepting connections, and coordinating I/O operations.
- **Socket** is the bidirectional communication channel between client and server at the transport layer. A socket accepted from the listening socket carries data for one specific connection.
- **Processor** handles application-protocol state and data over the connection, such as parsing HTTP requests, generating responses, and handing requests off to Catalina.

Understanding this boundary explains why Tomcat can maintain more open connections than worker threads, why a listening port does not prove the application is handling requests successfully, and which layer to inspect when encountering timeouts, resets, or overload.

## 1. Position of Endpoint and Processor in Tomcat's Architecture

Tomcat separates protocol acceptance from application processing into two major areas:

- **Coyote** handles the Connector, network communication, and protocols such as HTTP/1.1.
- **Catalina** provides the servlet container, Engine/Host/Context/Wrapper, Filters, Servlets, and application lifecycle components.

Between the two sits an Adapter, typically `CoyoteAdapter`, converting Coyote requests/responses into objects Catalina processes.

~~~mermaid
flowchart TD
    C[Client] -->|TCP connection| E[Endpoint]
    E --> S[Socket wrapper]
    S --> H[Connection Handler]
    H --> P[Protocol Processor]
    P --> A[Coyote Adapter]
    A --> CA[Catalina Engine / Host / Context]
    CA --> SV[Servlet and Filter]
    SV --> R[Response]
    R --> P
    P --> S
    S --> E
    E --> C
~~~

The diagram shows the high-level path for HTTP/1.1. Class names, dispatch methods, and thread counts can vary by Connector implementation, Tomcat version, Executor configuration, and enabled protocols. HTTP/2 also maintains separate connection and stream state, so not every flow can be reduced to one HTTP/1.1 Processor per request.

In Tomcat, Connector is a server-level configuration component. `ProtocolHandler` implements a specific protocol and combines an Endpoint with protocol-processing logic. Endpoint is not a URL route like `/orders` or `/users`; it is the abstraction of the network connection entry point.

## 2. Endpoint: Acceptance and I/O Coordination Point

Endpoint is the transport-side abstraction layer. It manages the server socket and connection-acceptance mechanism while coordinating reads and writes on accepted sockets. For an HTTP Connector, the Endpoint binds to the IP address and port configured on the Connector.

Core responsibilities of Endpoint include:

1. **Bind:** opening a server socket on the configured address and port.
2. **Accept:** accepting new TCP connections from the operating system's queue.
3. **I/O monitoring:** detecting sockets ready for reading or writing, depending on the I/O model.
4. **Dispatch:** forwarding socket events to the appropriate processing mechanism, usually via `SocketProcessor` and Executor.
5. **Resource limits:** enforcing connection limits, queue sizes, timeouts, and related thread management.
6. **Shutdown:** ceasing to accept new connections, closing resources, and releasing sockets when the Connector stops.

Endpoint does not parse HTTP syntax and knows nothing about application business routes. It focuses on moving bytes over connections and forwarding I/O events to the protocol layer.

### 2.1. ProtocolHandler and Endpoint

Each Connector has a corresponding `ProtocolHandler`. For example, an HTTP/1.1 configuration may use the NIO or NIO2 implementation. `ProtocolHandler` manages protocol lifecycle and links the Endpoint with `ConnectionHandler`. `ConnectionHandler` finds or creates an appropriate Processor for the socket and manages returning the Processor to a cache when reusable.

~~~mermaid
flowchart TB
    CO[Connector] --> PH[ProtocolHandler]
    PH --> EP[Endpoint]
    PH --> CH[ConnectionHandler]
    EP --> AC[Acceptor]
    EP --> IO[Poller or async I/O mechanism]
    IO --> SP[SocketProcessor]
    SP --> CH
    CH --> PR[Processor]
~~~

This represents the architectural division of responsibilities. Not every implementation has a separate Poller or identical internal class names. For instance, NIO relies on selector/poller; NIO2 uses asynchronous I/O APIs with completion callbacks.

### 2.2. Acceptor

Acceptor is the component waiting for new connections on the server socket. When a client initiates a TCP handshake and the connection is established, Acceptor performs the accept operation to obtain a server-side socket. This new socket represents one specific client connection.

Acceptor does not read the full HTTP request and does not run Servlets. Its job is to accept connections and hand the socket off to the I/O monitoring layer. Acceptor counts and startup details depend on implementation, though typically this is a dedicated group of connection-accepting threads.

### 2.3. Poller and the NIO model

With NIO, Tomcat uses a Java NIO `Selector` to monitor multiple `SocketChannel`s. Poller registers sockets with the Selector and waits for events such as read or write readiness. When an event fires, Poller creates or dispatches a socket-processing task to the Executor.

A key point is that one Poller thread can monitor many sockets. Tomcat does not need to tie up a separate worker thread merely waiting for data on each idle connection. Only when data is ready is a processing task dispatched to a worker to handle CPU work or read/write operations.

NIO2 uses asynchronous channel APIs and completion handlers. How I/O completion notifications arrive differs from NIO Selectors, yet the architectural boundary remains similar: Endpoint manages sockets and I/O; the protocol layer handles protocol content.

## 3. Socket: A Concrete Connection Between Client and Tomcat

A socket is the operating system's abstraction for network communication. With TCP, a socket provides a reliable, ordered, bidirectional byte stream between two endpoints. HTTP requests and responses travel over this byte stream.

Inside a Tomcat server, two types of sockets must be distinguished:

- **Listening socket:** the server socket bound to an address/port waiting for new connections.
- **Accepted socket:** the socket created after an accept operation, representing a specific client connection.

The listening socket normally exists for as long as the Connector is running. Each successful accept gives the server an additional accepted socket to exchange data with a client. When a connection closes or fails, the accepted socket is released; the listening socket continues accepting new connections.

A TCP connection is identified by the 4-tuple of source address/port and destination address/port, along with the transport protocol. Consequently, many clients can connect concurrently to a single server IP address and port; each connection gets its own socket on the server side.

### 3.1. Socket wrapper in Tomcat

Tomcat does not let every protocol class interact directly with OS socket details. Endpoint implementations usually wrap the socket in an abstraction such as `SocketWrapper` to hold state and provide unified read/write operations.

A socket wrapper may hold or reference:

- The underlying socket/channel of the implementation.
- Remote and local addresses of the connection.
- Read and write buffers.
- Read/write event registration state.
- Timeouts and activity timestamps.
- Attributes needed to associate the socket with a Processor.

Exact wrapper names and structures can vary across versions. The goal is to decouple I/O details from HTTP logic, allowing the Processor to work with a connection abstraction rather than managing Selectors or native sockets itself.

### 3.2. One socket can carry multiple requests

With HTTP/1.1 persistent connections, a single TCP socket can carry multiple sequential requests. After returning a response, the server can keep the connection open so the client can send the next request. This mechanism is commonly called keep-alive.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat socket
    B->>T: TCP connect
    B->>T: HTTP request 1
    T-->>B: HTTP response 1
    Note over B,T: Connection stays open
    B->>T: HTTP request 2
    T-->>B: HTTP response 2
    B->>T: Close connection
~~~

Therefore, the request count in access logs does not necessarily equal the TCP connection count. One connection can serve many requests; conversely, a web page can open multiple parallel connections to the same server.

HTTP/2 changes this model through multiplexing: multiple logical streams can coexist on a single connection. Thus, TCP socket counts also do not equal the number of HTTP requests being processed or active streams.

## 4. Processor: Handling Protocol Over a Connection

Processor is the protocol-aware component on the Coyote side. For HTTP/1.1, a common implementation is `Http11Processor`. It works with the socket wrapper, manages parsing state, and constructs request/response structures to pass through the Adapter.

Key tasks of Processor include:

- Reading bytes from the connection and parsing the request line, headers, and body per HTTP rules.
- Checking message framing, such as `Content-Length` or chunked transfer coding.
- Applying protocol input/output filters when required.
- Populating request metadata such as method, URI, protocol, headers, and content.
- Calling Adapter to pass the request into Catalina.
- Receiving the response from the application layer and writing response data back to the socket.
- Handling keep-alive, closing the connection, or transitioning state according to the protocol.

Processor is neither a Servlet nor a worker thread. It is an object that manages protocol state. A worker thread is a thread executing a task at a point in time; a Processor may be invoked by different threads across I/O events, depending on the implementation and processing state.

### 4.1. Processor and Adapter

Processor understands the network protocol, but does not directly implement the full Servlet model. Adapter is the bridge between Coyote and Catalina.

High-level flow:

1. Processor parses HTTP bytes into a request/response in the Coyote model.
2. Processor invokes Adapter to service the request.
3. `CoyoteAdapter` maps the request into Catalina's structure and invokes the Engine pipeline.
4. Catalina selects the matching Host, Context, Wrapper, Filters, and Servlet.
5. Servlet generates the response content; Catalina returns the result through Adapter.
6. Processor encodes the response according to HTTP and writes it to the socket.

Accordingly, HTTP parsing errors, malformed headers, or invalid framing usually point to Connector/protocol logs and configuration. URL mapping, Filter, or Servlet errors usually reside deeper inside Catalina and the application.

### 4.2. Processor lifecycle and reuse

For HTTP/1.1, a Processor is typically bound to the state of a connection while that connection is being serviced. When a request completes and keep-alive remains active, the Processor can continue handling the next request on the same socket.

When the connection closes, the Processor can be reset and returned to a cache for reuse by another connection. Caching reduces object allocation overhead under heavy load. If the cache is full or the Processor's state cannot be reused, the object can be discarded.

Do not assume a Processor has a lifecycle pinned to one thread or strictly equal to a single request's lifetime. Processor manages protocol state; the thread pool and dispatch mechanism execute the tasks.

### 4.3. Differences when using HTTP/2

HTTP/2 still runs over a TCP connection in the standard model, but splits data into frames and multiplexes multiple streams. Tomcat must manage connection state, stream state, flow control, and frame dispatching. HTTP/2 processing has its own dedicated components; you cannot infer that each stream is a TCP socket or an independent HTTP/1.1 Processor.

When analyzing connection, request, and thread counts, always verify whether the Connector is serving HTTP/1.1, HTTP/2, or another protocol.

## 5. Processing Flow of an HTTP/1.1 Connection Over NIO

This section describes a typical flow with HTTP/1.1 NIO. Internal class names and certain steps may vary by Tomcat version, yet the order of responsibilities forms the foundation for reading logs and analyzing performance.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Acceptor
    participant E as Endpoint / Poller
    participant X as Executor
    participant H as ConnectionHandler
    participant P as Http11Processor
    participant CA as CoyoteAdapter
    participant S as Servlet
    C->>A: TCP connection request
    A->>E: accept SocketChannel
    E->>E: Register channel with Selector
    C->>E: Send HTTP bytes
    E->>X: Dispatch readable socket event
    X->>H: Process socket event
    H->>P: Find or create Processor
    P->>P: Parse HTTP request
    P->>CA: Service request
    CA->>S: Invoke Catalina pipeline
    S-->>CA: Application response
    CA-->>P: Coyote response
    P->>X: Write response data
    X->>E: Register/perform write
    E-->>C: HTTP response bytes
~~~

This can be explained stage by stage:

1. **Connector startup:** ProtocolHandler initializes Endpoint. Endpoint binds the server socket to address/port and starts accepting.
2. **Connection acceptance:** Acceptor accepts a new connection, creates an accepted socket, and hands it to the I/O monitoring mechanism.
3. **I/O registration:** With NIO, the socket is registered with Selector/Poller to watch for read or write readiness.
4. **Data arrives:** When the client sends a request, Poller detects a read event and dispatches a socket-processing task.
5. **Selecting Processor:** ConnectionHandler finds the Processor attached to the connection or acquires/creates an appropriate Processor.
6. **HTTP parsing:** Processor reads bytes, parses the request, and manages protocol state.
7. **Entering Catalina:** Adapter passes the request into the pipeline of Engine, Host, Context, Wrapper, Filters, and Servlet.
8. **Generating response:** The application generates the response; data returns to Processor to be packaged according to HTTP.
9. **Writing data:** Endpoint/SocketWrapper performs or registers the write operation; once written, the connection waits for the next request, transitions state, or closes.

Some read/write operations may complete immediately; others must wait for the next I/O event. Thus, the diagram does not imply every request occupies a single worker thread continuously from accept until socket close.

## 6. Relationship Between Socket, Processor, and Worker Thread

These three counts measure three different things:

| Concept | Represents | Can It Exist When No Request Is Running? |
|---|---|---|
| Socket connection | An open TCP connection | Yes; e.g., an idle keep-alive connection |
| Processor | Protocol processing state attached to a connection or protocol task | Possibly; depending on state and caching mechanism |
| Worker thread | A thread executing a task | Threads in the pool can be idle waiting for work |

With NIO, a large number of idle connections can be monitored by a group of Pollers without dedicating a blocking thread to each connection. When an event occurs, a worker thread executes the required work. This is one reason the NIO model can manage many concurrent connections with fewer threads than connections.

However, NIO does not mean applications are free from thread limits. When a Servlet executes synchronous business logic, the request can occupy a worker thread for the duration of processing. If the Servlet calls a slow external service, executes a long database query, or performs blocking operations, the worker thread stays held during that time.

Concepts to keep distinct:

- **maxConnections:** limits concurrent connections that the Connector/Endpoint accepts to manage according to the implementation.
- **acceptCount:** size of the connection queue waiting to be accepted when the connection limit is reached or the server temporarily cannot accept fast enough; details also depend on the OS.
- **maxThreads:** limits worker threads in the Executor used by the Connector when the Connector manages its own pool. If a shared Executor is configured, limits are declared on the Executor and thread attributes on the Connector may not take effect as with a dedicated pool.
- **maxKeepAliveRequests / keepAliveTimeout:** affects the number of requests or duration a keep-alive connection is maintained, depending on protocol and version.

Do not set `maxThreads` equal to `maxConnections` out of habit. A system can hold many more idle sockets than actively running requests. Conversely, if most requests block for long durations, a small thread pool can become the bottleneck even while the Endpoint can still accept or monitor many sockets.

## 7. Connector Settings Related to Endpoint and Processor

The example below illustrates an HTTP/1.1 NIO Connector. Values are solely to explain attribute meanings, not a universal production tuning configuration:

~~~xml
<Connector
    address="10.0.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="8192"
    maxThreads="200"
    acceptCount="100"
    connectionTimeout="20000"
    keepAliveTimeout="20000"
    maxKeepAliveRequests="1000" />
~~~

Operational meaning:

| Attribute | Related Component/Function | Meaning |
|---|---|---|
| `address` | Endpoint | Local address used for binding |
| `port` | Endpoint | Listening port |
| `protocol` | ProtocolHandler | Selects protocol/transport implementation |
| `maxConnections` | Endpoint | Concurrent connection limit |
| `maxThreads` | Executor | Worker thread limit when Connector uses its own pool |
| `acceptCount` | Server socket / OS | Queue of connections waiting to be accepted |
| `connectionTimeout` | Socket/Protocol | Wait time during connection read phases per Connector semantics |
| `keepAliveTimeout` | HTTP keep-alive | Wait time for next request on persistent connection |
| `maxKeepAliveRequests` | HTTP Processor | Request limit on one keep-alive connection |

Attribute names and supported scopes can vary across Tomcat versions and protocol implementations. Consult documentation for the exact running version before applying settings. If using a shared Executor, check the Executor configuration to determine actual thread limits.

### 7.1. Choosing a protocol implementation

Tomcat provides Connector implementations built on different I/O models. Two common choices in modern versions are:

- **NIO:** uses Java NIO and Selectors to monitor socket readiness.
- **NIO2:** uses Java asynchronous channels and completion handlers.

When configuring `protocol` with a specific class name, verify that class exists in your deployed Tomcat version. Default protocol settings or aliases like `HTTP/1.1` can auto-select an implementation depending on environment and version. Do not assume an alias always maps to the same implementation on every machine.

## 8. Connection Closing, Timeouts, and Resource Limits

A connection can end because the client closes it, the server closes it, a timeout expires, a network error occurs, a protocol error occurs, or a keep-alive limit is reached. When the connection ends, Endpoint releases the socket and ConnectionHandler handles the corresponding Processor state.

Situations to distinguish:

- **Keep-alive idle:** socket remains open with no new request yet. This is normal within timeout limits.
- **Read timeout:** server waited for data longer than allowed during a read phase.
- **Write timeout or slow-reading client:** response data is not consumed quickly by the client; buffers and connections may stay occupied longer than expected.
- **Connection reset:** one side or a network device resets the connection; logs may record socket read/write errors.
- **Protocol error:** incoming data violates the protocol or configured limits; Processor may return an error and close the connection.
- **Shutdown:** Connector stops accepting new connections and cleans up existing connections per shutdown policy.

Do not assume every "Connection reset" error is a Servlet bug. The error can occur before the request enters Catalina, while reading the request body, while writing the response, or because the client/proxy closed the connection.

## 9. Layer-by-Layer Observation and Diagnosis

When a request does not reach the application, inspect from the outside in instead of checking only Servlet logs.

| Layer | Question to Answer | Symptoms or Where to Check |
|---|---|---|
| DNS / network | Does the client reach the right host and port? | DNS, routes, firewalls, load balancers |
| Endpoint bind | Did Tomcat open the socket on the right address/port? | Startup logs, listening sockets, Connector config |
| Acceptor | Are new connections being accepted? | Connection counts, accept errors, backlog, connection limits |
| Poller / I/O | Are sockets monitored and events detected? | Thread dumps, I/O logs, selector state, and socket errors |
| Executor | Are tasks executed promptly by workers? | Busy threads, current thread count, queue, rejected execution |
| Processor | Is HTTP parsed and handled properly? | Protocol errors, request parsing, timeouts, access logs |
| Adapter / Catalina | Is the request routed to the application? | Host, context path, mappings, Filter and Servlet logs |
| Application / downstream | Is the Servlet slow in business logic or external dependencies? | Application metrics, database, HTTP client, tracing |

### 9.1. Checking listening sockets

On Linux:

~~~bash
ss -ltnp
~~~

Filter by HTTP port, for example:

~~~bash
ss -ltnp 'sport = :8080'
~~~

On Windows:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen
~~~

The output confirms the bind address and port. A LISTEN socket does not mean requests reach the Processor or Servlet; it only proves a socket is waiting for connections at that endpoint.

### 9.2. Checking thread counts and pool state

Tomcat JMX and monitoring tools can report Connector/Executor metrics such as current thread count, busy thread count, thread limits, and connection count. MBean names, attributes, and granularity depend on version, JMX configuration, and Connector type.

If busy threads hover near `maxThreads` continuously, find why requests are holding threads: slow database queries, synchronous HTTP calls, lock contention, heavy CPU work, or blocking operations. Increasing `maxThreads` will not fix an overloaded downstream service; it may increase concurrency and pressure on the database.

### 9.3. Using thread dumps

Thread dumps show what worker threads are doing. Common patterns:

- Many threads waiting on the same JDBC call: investigate the connection pool or database.
- Many threads waiting on socket read/write to an external service: investigate timeouts and HTTP client pools.
- Many threads `BLOCKED` on the same monitor: investigate lock contention.
- Many `RUNNABLE` threads with high CPU: inspect CPU-bound processing or loops.
- Idle worker threads while clients still cannot connect: re-check DNS, network, Endpoint bind, backlog, and connection limits.

A thread dump is a snapshot at a single instant. Take several dumps spaced briefly apart to see whether states progress or remain stuck for a long time.

### 9.4. Correlating access logs and application logs

If the request is absent from the access log, it may never have reached Tomcat's HTTP layer, been blocked at a proxy, or failed before being logged. If the access log has the request but the application has no corresponding log, check Host/context mapping, Filters, routing, and log timestamps. If both contain logs yet responses are slow, use a request ID or trace ID to check downstream services.

Access logs do not replace Endpoint metrics. They primarily record HTTP requests that progressed to the stage observed by the access valve; they do not fully reflect idle TCP connections or failures occurring before a valid HTTP request is formed.

## 10. Incident Analysis Examples

### Scenario A: Port 8080 is LISTENING yet clients time out

An engineer runs a check and sees Tomcat LISTENING on `0.0.0.0:8080`. However, clients on another network cannot connect.

Analysis steps:

1. Verify the target address and routing from the client.
2. Check host firewalls, security groups, and network ACLs to confirm TCP 8080 is allowed from the client's subnet.
3. Check whether NAT or a load balancer forwards properly to the backend.
4. Inspect packets or connection metrics to determine if SYN packets reach the server.
5. Only if the TCP handshake succeeds yet HTTP does not respond, proceed to examine Endpoint, Executor, Processor, and the application.

LISTEN only proves the socket exists. Timeouts can happen before Acceptor ever receives the connection.

### Scenario B: TCP connection succeeds but HTTP request hangs

The client completes the TCP handshake, sends the request, and receives no response.

Analysis steps:

1. Check if the Connector has reached `maxConnections`.
2. Check if the thread pool is out of workers or its queue is backed up.
3. Capture thread dumps to see whether workers are processing protocol data, waiting on I/O, or executing inside a Servlet.
4. Inspect the request body, headers, and timeouts if the request has not finished parsing.
5. Inspect the Servlet and downstream services if the request has entered Catalina.

Determine where the request stalled before altering `maxThreads` or timeouts.

### Scenario C: Many keep-alive connections yet few running requests

A dashboard shows high connection counts while busy threads remain low. This can be normal: clients keep sockets open for reuse while the NIO Poller monitors idle sockets. Inspect connection age, `keepAliveTimeout`, `maxConnections`, and actual request rate before concluding there is a thread leak.

If connections climb steadily without dropping, inspect client/proxy keep-alive settings, timeouts, client-side connection pools, and `maxConnections` limits. Do not increase `maxThreads` solely because socket counts are high.

## 11. Common Misconceptions

**Endpoint is an API URL.** In Coyote's context, Endpoint is the Connector's network-connection acceptance and coordination abstraction. URL endpoints like `/api/orders` are HTTP paths at the application layer.

**Every socket requires a dedicated worker thread.** With NIO, Poller can monitor many idle sockets; a worker thread is dispatched when there is work to perform. Actual threading behavior also depends on protocol, Executor, and application tasks.

**One TCP connection equals one HTTP request.** HTTP/1.1 keep-alive allows multiple sequential requests over a single socket; HTTP/2 allows multiple streams over a single connection.

**Processor is the Servlet.** Processor handles protocol work in Coyote. Adapter delivers the request into Catalina, after which Filters and Servlets execute web logic.

**Increasing maxThreads always increases throughput.** If the bottleneck is a database, lock, or external service, adding workers can increase contention and make the system less stable.

**A LISTENING socket proves Tomcat is healthy.** LISTEN only confirms the socket has bound and is waiting for connections. Requests can still fail in the network, accept, I/O, protocol, Adapter, or application layers.

## 12. Summary

In Tomcat, Endpoint accepts and coordinates connections; a socket represents a concrete TCP connection; Processor handles protocol execution on the socket's data; Adapter passes requests into Catalina so Filters and Servlets can execute business logic.

When troubleshooting, trace in exact order: **client and network → Endpoint/Acceptor → socket and I/O → Executor/Processor → Adapter/Catalina → Servlet and dependent services**. Each layer has its own state, limits, and failure signatures. Identifying which layer a request reached guides you to the right logs, metrics, and configurations to inspect.
