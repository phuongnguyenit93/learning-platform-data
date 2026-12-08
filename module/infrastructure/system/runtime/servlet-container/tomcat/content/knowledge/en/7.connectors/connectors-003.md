# Acceptor, Poller, and Protocol Processing Flow

When Tomcat receives an HTTP connection, the work is not performed by a single thread from start to finish. The Connector separates connection acceptance, I/O state monitoring, and protocol processing into distinct parts. With an NIO Connector, the three commonly referenced components are the **Acceptor**, the **Poller**, and the request-processing thread pool. This organization lets Tomcat manage many concurrent connections without dedicating a processing thread to every socket waiting for data.

Key points to master:

- **Acceptor** accepts new TCP connections from the listening socket.
- **Poller** monitors I/O events on registered connections, such as when a socket has data to read or can write more data.
- **Worker/SocketProcessor** handles socket events, invokes the protocol processor, and hands the request off to the rest of Tomcat.
- **Protocol Processor** parses bytes according to a specific protocol, such as HTTP/1.1, creates the Coyote request/response, and passes the request into Catalina.

The Acceptor handles connection acceptance, the Poller tracks read/write readiness, and the processor handles protocol content. These three roles are closely linked but do not replace each other. In particular, one TCP connection does not equate to one HTTP request: HTTP/1.1 can reuse a connection for many requests, and HTTP/2 can carry many streams/requests over a single connection.

## 1. Where Acceptor and Poller sit in the Connector

Tomcat uses the Coyote architecture to accept and process connection protocols. A Connector typically consists of a ProtocolHandler and an Endpoint:

- **Connector** is the connection configuration point in `server.xml`, such as HTTP port 8080.
- **ProtocolHandler** implements the protocol on the Coyote side, manages processors, and coordinates with the Endpoint.
- **Endpoint** manages network resources and the specific I/O mechanism.
- **Acceptor, Poller, and SocketProcessor** are key components in how the NIO Endpoint manages connections.
- **Processor** parses and processes data according to the protocol, then passes the request to an Adapter to connect with Catalina.

High-level diagram:

~~~text
Client
  |
  | TCP connection
  v
ServerSocketChannel / listening socket
  |
  v
Acceptor
  |
  | accept() -> new socket
  v
NioChannel / SocketWrapper
  |
  | register I/O events
  v
Poller + Selector
  |
  | OP_READ / OP_WRITE
  v
SocketProcessor -> Executor / worker thread
  |
  v
ProtocolHandler -> HTTP Processor
  |
  | parse request line, headers, body
  v
Coyote Request / Response
  |
  v
Adapter -> Catalina Container -> Servlet / Application
~~~

This is a conceptual diagram for the NIO Endpoint. Internal class names, how `SocketProcessor` is dispatched, and certain implementation details can vary across Tomcat versions. When investigating a specific Tomcat release, consult the source and documentation for that exact version.

## 2. Acceptor: accepting new TCP connections

The Acceptor is a dedicated thread waiting for new connections on the Connector's listening socket. When a client initiates a TCP connection to the Tomcat port, the operating system completes the TCP handshake and places the connection into a queue waiting for the application to accept it. The Acceptor calls `accept` to retrieve the new socket from that queue.

Main responsibilities of the Acceptor:

1. Wait for incoming connections on the listening socket.
2. Accept a TCP connection when one is ready.
3. Apply required socket options according to the Endpoint configuration.
4. Create or wrap the socket in Tomcat's internal structures.
5. Register the new socket with the Poller to track subsequent I/O events.

The Acceptor does not parse URLs, run servlets, or process business logic. At accept time, it only knows a TCP connection has been established; HTTP data may not have arrived yet or may be incomplete.

### A TCP connection is different from an HTTP request

A client may establish a TCP connection and send a request later. With HTTP/1.1 keep-alive, after the first response finishes, the client can send the next request over the same socket. The Acceptor only picks up the socket when the connection is established; it does not run again for every request on that connection.

Therefore:

- One connection accepted by the Acceptor can carry many HTTP requests over time.
- An HTTP request may arrive over an already established connection.
- Only when the connection closes and the client reconnects does the Acceptor receive a new socket.
- With HTTP/2, many streams can coexist over a single TCP connection; the number of requests does not equal the number of accepts.

### What happens if the Acceptor becomes a bottleneck?

If the rate of new connections exceeds accept capacity or the Acceptor is blocked too long, the OS-level connection queue can grow. Clients may experience slow connects, timeouts, or connection refusals depending on the listen backlog state, OS limits, and network configuration.

Possible causes include:

- A sudden spike in new connections.
- Insufficient OS or file descriptor limits.
- The Endpoint reaching its connection limit.
- Saturated CPU or system resources.
- Socket or network configuration slowing connection establishment.

Do not conclude the Acceptor lacks threads solely from a high connection count. Cross-check connection rate, open connections, backlog, CPU, bind/accept errors, and Connector metrics.

## 3. Poller: monitoring socket I/O events

After the Acceptor accepts a socket, the NIO Endpoint registers that socket with the Poller. The Poller uses Java NIO's `Selector` mechanism to monitor I/O events sockets can perform without blocking on each individual socket.

Common events:

- **OP_READ:** the socket has data ready to read or a read state needing attention.
- **OP_WRITE:** the socket can write more data without blocking at that moment.
- **OP_CONNECT:** connection-completion event used in non-blocking connect scenarios; for accepted server sockets, this is not part of normal request handling.
- **OP_ACCEPT:** accept event on a listening channel; in Tomcat, the Acceptor usually handles accepting new connections while the Poller monitors registered sockets.

The Poller waits for the Selector to report ready keys. When an event fires, it triggers processing for the corresponding socket, usually by submitting a `SocketProcessor` to the Executor. A worker thread then performs reads/writes and protocol processing according to the socket's state.

The Poller is not the thread running controllers. Nor does it parse full HTTP requests or query databases. Its primary responsibility is coordinating I/O events so workers are only woken up when a socket has work to do.

### Why does NIO need a Poller?

If every socket required a dedicated thread sitting idle waiting for data, a system with thousands of keep-alive connections would need a huge number of threads even while most connections are idle. Each thread also consumes stack memory and adds scheduling overhead.

NIO uses a Selector to monitor many sockets on one or a few Poller threads. Request-processing threads are only used when there is actual work to read, parse, process, or write data. This enables concurrent connections to substantially exceed worker threads within the system's resource and configuration limits.

This does not mean the Poller can handle unlimited load. The Poller still uses CPU, memory, and selectors; workers can still be exhausted; sockets still occupy resources; and large payloads and TLS still consume CPU. NIO reduces threads spent waiting on I/O, not the cost of processing requests.

## 4. Worker, SocketProcessor, and Protocol Processor

When the Poller detects a socket with an event to handle, Tomcat hands the work to the socket-processing layer. In the NIO Endpoint, `SocketProcessor` represents the task of handling a socket event. The task is typically executed by the Endpoint's Executor or a configured shared Executor.

Worker threads perform tasks such as:

1. Retrieving the socket state and I/O event.
2. Reading bytes from the socket when data is ready.
3. Invoking the corresponding Protocol Processor.
4. Continuing to parse the request and invoking the adapter once the request is complete and dispatchable.
5. Preparing the response, writing data to the socket, or registering a write-interest event if the socket cannot write everything immediately.
6. Returning the socket to I/O wait state if the connection remains open.

For HTTP/1.1, the processor is typically `Http11Processor`. It parses the request line, headers, and body per HTTP/1.1; checks limits, method, URI, and connection state; then creates the Coyote Request/Response and forwards the request through the Coyote Adapter to Catalina.

At the Catalina layer, the request continues through Engine, Host, Context, Wrapper, Filter, and Servlet. The servlet or framework executes business logic and generates the response. The response travels back through the adapter, protocol processor, and Endpoint to be written to the socket.

### Not every request needs a new connection

With HTTP/1.1 keep-alive, after a request finishes, if the connection is allowed to persist, the processor resets state for the next request and the socket returns to the Poller to wait for data. When the client sends the next request, the Poller raises a read event and a worker processes it. The Acceptor does not need to run again.

With HTTP/1.1 pipelining, multiple requests can be sent back-to-back without waiting for prior responses; however, server implementation support and response ordering must obey the protocol. Modern applications typically rely on keep-alive with multiple connections or HTTP/2 rather than actively depending on pipelining.

## 5. Processing flow from accept to response

Example client request:

~~~http
GET /shop/products/42 HTTP/1.1
Host: app.example.com
Connection: keep-alive
Accept: application/json
~~~

High-level path:

1. The client opens a TCP connection to the Connector's address and port.
2. The Acceptor receives the new socket.
3. The NIO Endpoint creates a wrapper/channel and registers the socket with the Poller.
4. The client sends the HTTP request bytes.
5. The Selector signals the socket is readable; the Poller receives the event and triggers `SocketProcessor`.
6. A worker thread invokes `Http11Processor` to read and parse the request line, headers, and body.
7. Coyote creates the Request/Response and the Adapter passes the request into Catalina.
8. Catalina selects the Engine, Host, Context, and Wrapper; Filters/Servlets process the request.
9. The application produces a response; the Coyote processor encodes HTTP bytes and the Endpoint writes them to the socket.
10. If the response completes and keep-alive remains active, the socket is re-registered with the Poller for the next request; otherwise, the socket is closed.

Sequence diagram:

~~~mermaid
sequenceDiagram
    participant Client
    participant Acceptor
    participant Poller
    participant Worker as Worker / SocketProcessor
    participant Protocol as Http11Processor
    participant Catalina
    Client->>Acceptor: TCP connect
    Acceptor->>Poller: Register socket
    Client->>Poller: Send HTTP bytes
    Poller->>Worker: Read-ready event
    Worker->>Protocol: Process socket
    Protocol->>Catalina: Coyote Request via Adapter
    Catalina-->>Protocol: Application response
    Protocol-->>Worker: Encode HTTP response
    Worker-->>Client: Write response
    Worker->>Poller: Re-register for next read (keep-alive)
~~~

The diagram shows a simple HTTP/1.1 request. TLS handshakes, large request body handling, asynchronous I/O, HTTP/2, and error paths make the actual flow more complex.

## 6. Keep-alive and connection limits

Keep-alive allows reusing a TCP connection across multiple HTTP/1.1 requests. This avoids repeated TCP and TLS setup costs, though idle sockets still occupy a connection slot and kernel/Tomcat resources.

Commonly related Connector attributes:

| Attribute | Operational meaning |
|---|---|
| `maxConnections` | Limit on concurrent connections managed by the Endpoint; not HTTP requests per second |
| `acceptCount` | Backlog length of pending connections when the connection limit is reached; final behavior also depends on the OS |
| `maxThreads` | Maximum worker threads in the internal Executor when the Connector uses its default pool; if an external Executor is used, that external pool manages threads |
| `connectionTimeout` | Wait time during initial connection setup/request reception per Connector semantics |
| `keepAliveTimeout` | Wait time for the next request on a keep-alive connection |
| `maxKeepAliveRequests` | Maximum requests on a keep-alive connection before closing; special values and defaults depend on version |
| `maxHeaderCount` | Limit on the number of headers accepted |
| `maxHttpRequestHeaderSize` | Limit on request line and header size per version/configuration |

You must distinguish three limits:

- **`maxConnections`** limits concurrent sockets/connections.
- **`maxThreads`** limits concurrent processing capacity via worker threads in the corresponding pool.
- **`acceptCount`** controls the accept backlog when the system has reached its connection limit.

For example, many keep-alive sockets may be open with most having no active request to process. In that case, a high connection count does not necessarily mean worker threads are busy. Conversely, a low connection count with slow database requests can tie up all worker threads for extended periods.

## 7. Illustrative NIO Connector configuration

An HTTP/1.1 Connector can be declared as follows:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxConnections="8192"
    acceptCount="100"
    maxThreads="200"
    maxKeepAliveRequests="100"
    maxHeaderCount="100"
    maxHttpRequestHeaderSize="16384" />
~~~

The numbers above are examples to explain attributes, not a universal production configuration. Suitable values depend on CPU, RAM, idle connections, request rate, application processing time, database pool, file descriptor limits, proxy, and Tomcat version.

If using a dedicated Executor:

~~~xml
<Service name="Catalina">
    <Executor
        name="tomcatWorkerPool"
        namePrefix="tomcat-worker-"
        maxThreads="200"
        minSpareThreads="25" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatWorkerPool"
        maxConnections="8192"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

When a Connector uses a declared Executor, the external pool is responsible for providing worker threads. Do not assume a `maxThreads` attribute placed directly on the Connector still controls the thread count of an external Executor. Check the configuration and documentation for your exact version.

## 8. HTTP/2: multiple streams on one connection

HTTP/2 changes how requests are organized at the protocol layer. A single TCP connection can contain multiple independent streams, each carrying one request/response. Frames from multiple streams are multiplexed over the same connection.

This introduces several differences:

- The Acceptor still accepts the TCP connection, not individual HTTP/2 requests.
- The Poller still monitors socket I/O events per the Endpoint mechanism.
- The HTTP/2 protocol handler parses frames and manages connection/stream states.
- Multiple requests can be active simultaneously on the same connection.
- Connection limits cannot simply be treated as concurrent request limits.

HTTP/2 is typically enabled via TLS ALPN or an upgrade mechanism matching the Connector config and Tomcat version. Each stream has its own state, flow control, and concurrency limits. When diagnosing, distinguish the number of TCP connections from the number of open HTTP/2 streams.

HTTP/2 multiplexing eliminates HTTP/1.1-style head-of-line blocking where one slow response blocks subsequent responses on the same connection, though it remains subject to TCP-level packet loss and other resource limits. HTTP/3 uses QUIC over UDP and does not pass through the Tomcat TCP NIO Connector under this same model.

## 9. NIO, NIO2, and Native/APR

Acceptor/Poller is the familiar description for an NIO Endpoint using a Java NIO Selector. Tomcat can also run with other I/O mechanisms depending on version and environment:

| Mechanism | High-level characteristics | Notes |
|---|---|---|
| NIO | Non-blocking I/O based on Selector; Poller monitors socket readiness | This is the Acceptor/Poller model commonly used in explanations |
| NIO2 | Based on asynchronous channels and completion handlers | Callback/completion model differs from the Selector/Poller loop; do not apply every NIO detail verbatim |
| Native/APR | Based on native libraries supported by Tomcat in corresponding versions/environments | Availability, protocol names, and usage recommendations depend on Tomcat version and native libraries |

The protocol name is typically selected in the Connector, such as `Http11NioProtocol` or `Http11Nio2Protocol` in supported versions. The shorthand `HTTP/1.1` value lets Tomcat pick the default implementation based on version and available libraries. When you need to know the actual Endpoint, inspect the startup logs and configuration of the running Tomcat instance.

Do not replace NIO with NIO2 or Native just because the name sounds faster. Measure latency, throughput, CPU, memory, TLS cost, connection count, thread usage, and stability under representative workloads.

## 10. Relationship to Servlet asynchronous processing

The Servlet API supports asynchronous processing via `AsyncContext`. When a servlet calls `startAsync`, the container can return the initial worker thread to the pool while the application waits for an asynchronous task to complete. Afterward, the application can call `dispatch` or `complete` per the Servlet contract.

`AsyncContext` and the Poller solve two different problems:

- The Poller is a Connector NIO mechanism for monitoring socket read/write readiness.
- `AsyncContext` is a Servlet API for applications to control the asynchronous request-processing lifecycle.

A request using `AsyncContext` still passes through the Connector and protocol handler. Applications can use a dedicated executor for background work; when ready to send the response, the container resumes handling according to request state. Do not treat the Poller as a business thread pool or spawn unbounded threads inside servlets.

## 11. Layer-by-layer tuning and diagnosis

When the system is slow, determine whether time is being spent in accept, I/O wait, workers, protocol parsing, or the application.

### Signs at the Acceptor / connection layer

- Clients time out while opening TCP connections.
- Connection reset/refused rate increases.
- New connection rate surges or listen backlog is frequently full.
- Connector port fails to bind or process is not listening.

Check:

- Port, bind address, firewall, and network routing.
- OS file descriptor and socket limits.
- Connection rate, current connections, `maxConnections`, and accept backlog.
- CPU and Tomcat process state.

### Signs at the Poller / I/O layer

- Many open connections with slow read/write progress.
- Socket writes stall because clients read responses slowly.
- CPU spikes in I/O or TLS layers.
- Large number of keep-alive connections holding resources for a long time.

Check:

- Poller/Endpoint metrics if exposed by your version and monitoring setup.
- Network throughput, retransmissions, packet loss, and socket states.
- Timeouts, `keepAliveTimeout`, response size, and client read speed.
- TLS handshakes, ciphers, and encryption overhead if the Connector handles HTTPS.

### Signs at the worker / protocol processor layer

- Busy worker threads consistently approach the limit.
- Request queues grow or p95/p99 latency is high.
- CPU increases while parsing headers/bodies or handling protocol logic.
- Large requests, abnormal headers, or slow-sending clients.

Check:

- `maxThreads` or active Executor.
- Thread dumps to see whether workers are executing code, waiting on locks, or waiting on dependencies.
- Request/header/body sizes and protective limits.
- HTTP/1.1 keep-alive or HTTP/2 stream concurrency.

### Signs at the application layer

- Worker threads are mostly waiting on databases, HTTP clients, or locks.
- One endpoint has markedly higher latency than others.
- Tomcat receives requests quickly, but responses take a long time to finish.

Check application traces, SQL latency, connection pools, external API timeouts, retries, and transaction durations. Raising `maxThreads` when the database is already saturated can increase the number of requests waiting on the database and make the system worse.

## 12. Useful commands and metrics

On Linux, inspect listening sockets:

~~~bash
ss -lntp
~~~

Count connections by state for a specific port:

~~~bash
ss -ant | grep ':8080'
~~~

Send a request showing connection details:

~~~bash
curl -v -i http://127.0.0.1:8080/
~~~

Take a thread dump when you have JVM access:

~~~bash
jcmd <pid> Thread.print
~~~

Replace `<pid>` with the Tomcat process ID. Protect thread dumps and logs because they may contain paths, class names, URLs, or internal data.

Metrics to monitor:

| Group | Metrics |
|---|---|
| Connections | `current connections`, `max connections`, `connection rate`, `connection errors` |
| Endpoint | `accept count`/backlog if exposed by OS, socket read/write, poller/endpoint activity if available |
| Workers | `current threads`, `busy threads`, `max threads`, queue length or rejected tasks |
| HTTP | request rate, status distribution, request size, keep-alive reuse, latency p50/p95/p99 |
| JVM | CPU, heap, GC pauses, thread count, file descriptors |
| Dependencies | database pool wait, query latency, external API latency and timeouts |

Not all Tomcat versions expose the exact same metric names or sets for Acceptor and Poller. You may need JMX, Micrometer, a Prometheus exporter, or platform monitoring tools to collect them. Do not assume a metric exists just from an internal component name.

## 13. Scenario: connections increase while requests remain slow

Suppose a system has 7,000 TCP connections to Tomcat. Dashboards show only about 80 busy worker threads out of a 200 limit, yet some API requests experience high p99 latency.

Looking only at connection count, one might think Tomcat lacks workers. However:

1. Many connections are in keep-alive state with no active request running.
2. The Acceptor accepted the new sockets and the Poller is monitoring them.
3. Workers are only used when an I/O event arrives and a request needs processing.
4. Traces for the slow requests show most of the time is spent in database queries.
5. The database connection pool frequently runs out of free connections.

In this case, raising `maxThreads` does not address the root cause. It may allow even more requests to wait on the database simultaneously, placing heavier load on the pool and database. Investigation should focus on queries, transactions, pool sizing, concurrency limits, and dependency response times.

Another scenario: a sudden spike in new connections fills the backlog and clients fail to establish TCP connections. Here you should investigate the Acceptor, `maxConnections`, `acceptCount`, socket limits, and OS capacity. Both symptoms are loosely called "Tomcat is slow", yet they sit at completely different layers.

## 14. Connector operations checklist

1. Confirm whether the Connector uses NIO, NIO2, or another implementation from config and startup logs.
2. Confirm the Acceptor can accept new connections and the port is bound to the right address.
3. Check `current connections` against `maxConnections`.
4. Cross-check backlog/`acceptCount` and client-side connection errors.
5. Monitor Poller/Endpoint and network I/O metrics if available.
6. Check worker busy threads, queues, and the actual Executor.
7. Distinguish HTTP/1.1 connections from requests; if using HTTP/2, check stream concurrency.
8. Measure protocol, servlet, and dependency timings via access logs/traces.
9. Tune timeouts, keep-alive, `maxConnections`, `acceptCount`, and worker pools based on data.
10. Test under representative load, monitoring latency, throughput, error rate, CPU, and memory before broad rollout.

## Conclusion

In Tomcat's NIO Connector, the Acceptor accepts new TCP connections, the Poller uses a Selector to monitor read/write events, and the SocketProcessor and workers coordinate with the Protocol Processor to parse the protocol and pass requests into Catalina. Keep-alive lets multiple HTTP/1.1 requests reuse a single socket; HTTP/2 allows multiple streams over a single TCP connection. Therefore, you must separate connection counts, request counts, and active workers. In operations, measure each layer—accept, I/O, workers, application, and dependencies—before changing thread pools or connection limits.
