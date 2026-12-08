# Connector and the Coyote Protocol Handler

In Apache Tomcat, the **Connector** is the entry point that accepts client connections and converts protocol data into requests/responses that the container can process. Most of the networking and HTTP work is performed by the **Coyote** layer. Coyote manages endpoints, sockets, protocol handlers, and connects to Catalina through an adapter. Catalina then routes the request through Engine, Host, Context, and the web application's pipeline.

Understanding the boundary between Connector, Coyote, and Catalina helps you read `server.xml` configurations accurately, explain how a request traverses Tomcat, and isolate issues at the network, protocol, thread pool, or application layer.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the roles of Connector, ProtocolHandler, Endpoint, Processor, Adapter, and Catalina.
- Describe the path of a TCP connection and an HTTP request inside Tomcat.
- Explain how the NIO Endpoint uses Acceptor, Poller, and Executor to serve many connections.
- Read key attributes such as `maxThreads`, `maxConnections`, `acceptCount`, `connectionTimeout`, and `keepAliveTimeout`.
- Recognize the differences between HTTP/1.1, HTTP/2, and upgraded protocols on the same connector.
- Use logs, JMX, and operating system metrics to locate connector bottlenecks.

## 1. What Roles Do Connector, Coyote, and Catalina Play?

Tomcat can be viewed as two major areas: the connection/protocol layer in front and the servlet container behind. Connector is the configuration component sitting at the boundary between these two areas.

| Component | Role | Example or Class Name |
|---|---|---|
| Connector | Configures a connection entry point and links the protocol layer to the container | `org.apache.catalina.connector.Connector` |
| ProtocolHandler | Coordinates how a protocol is initialized, started, and stopped | `org.apache.coyote.ProtocolHandler` |
| Endpoint | Manages sockets and transport I/O mechanisms | NIO Endpoint, NIO2 Endpoint |
| Processor | Parses and processes data according to a specific protocol | `Http11Processor` |
| Coyote Request/Response | Internal protocol-layer representation of request and response | `org.apache.coyote.Request`, `Response` |
| Adapter | Converts Coyote request/response to objects used by Catalina | `CoyoteAdapter` |
| Catalina | Routes and executes container pipelines, filters, and servlets | Engine, Host, Context, Wrapper |

A Connector normally has one ProtocolHandler. The ProtocolHandler uses an Endpoint to accept and monitor connections; when data is ready, a Processor handles bytes according to the protocol. After constructing a request, Coyote invokes the Adapter to pass the request into Catalina.

```text
Client
  |
  | TCP socket (and TLS if present)
  v
Connector (configures port, protocol, limits)
  |
  v
ProtocolHandler
  |
  +--> Endpoint: accepts socket, monitors I/O
          |
          | socket event dispatched
          v
       Processor: parses HTTP / handles stream
          |
          v
       Coyote Request / Response
  |
  v
Adapter (CoyoteAdapter)
  |
  v
Catalina: Engine -> Host -> Context -> Wrapper
  |
  v
Filter -> Servlet -> application
  |
  v
Response returns through Adapter and Coyote to socket
```

The diagram illustrates the main boundaries. Details of socket dispatch, Processor counts, and internal object reuse depend on the Tomcat version and ProtocolHandler type.

### 1.1. A Connector is not a thread or a socket

A Connector is a configuration and coordination object. It is neither equivalent to a request-serving thread nor equivalent to a single TCP connection. A single Connector can manage many concurrent connections through its Endpoint and Executor.

A Tomcat Service can have multiple Connectors, for example an internal HTTP connector and a public HTTPS connector. These connectors can share the Engine/Host/Context tree on the Catalina side while having different ports, TLS settings, timeouts, and resource limits.

## 2. Lifecycle of Connector and ProtocolHandler

When Tomcat starts up, `server.xml` is parsed and components within Server/Service are created. The Connector creates or obtains the ProtocolHandler corresponding to the `protocol` attribute. During the container lifecycle, Connector invokes initialization and startup operations on the ProtocolHandler; when Tomcat stops, the connector stops accepting new connections and releases resources.

High-level steps:

1. **Configuration initialization:** Tomcat creates the Connector and attaches the Adapter linking Coyote with Catalina.
2. **Protocol initialization:** ProtocolHandler creates or configures the Endpoint, connection handler, processor cache, and related components.
3. **Opening the endpoint:** Endpoint opens the server socket on the configured address and port.
4. **Accepting connections:** Acceptor accepts new connections; Endpoint registers or feeds the socket into the I/O processing mechanism.
5. **Processing requests:** Processor reads data, parses the protocol, builds Coyote Request/Response, and invokes the Adapter.
6. **Stopping:** ProtocolHandler stops the acceptor/poller or corresponding I/O mechanism, closes connections per the shutdown procedure, and releases threads/resources.

Real lifecycle operations also include error states. For example, if the port is already used by another process or the bind address is invalid, the Endpoint may fail to start and the Connector cannot serve requests. Therefore, startup logs are the first place to check when a connector fails to open its port.

## 3. ProtocolHandler and Endpoint

### 3.1. ProtocolHandler selects the protocol

ProtocolHandler determines how Tomcat handles a protocol on an endpoint. For HTTP/1.1, a common implementation is `org.apache.coyote.http11.Http11NioProtocol`. ProtocolHandler works with the connection handler to associate processing state with a socket and pick the appropriate Processor.

The `protocol` attribute on Connector can use a shorthand protocol name like `HTTP/1.1` or an explicit ProtocolHandler class name. Shorthand names are mapped to defaults based on the Tomcat version and active runtime. When you need certainty about which implementation is used, inspect the effective configuration, startup logs, and documentation for that exact version; do not infer the implementation solely from the shorthand name.

Implementations commonly seen in Tomcat documentation include:

- **NIO:** uses Java NIO and selectors to monitor multiple sockets.
- **NIO2:** uses Java NIO.2 with asynchronous I/O and completion handlers.
- **Native/APR:** native options historically provided via the Tomcat Native library; availability, implementation names, and support levels depend on the Tomcat version, OS, and native library.

Do not pick a connector based on the assumption that one implementation name is always faster than another. Verify support in your target version and benchmark against real workloads.

### 3.2. Endpoint manages sockets

Endpoint is the transport layer. With the NIO Endpoint, commonly referenced components are:

- **Acceptor:** accepts new TCP connections on the server socket.
- **Poller:** uses selectors to track read/write readiness on registered sockets.
- **SocketProcessor:** wraps the work of handling a socket event and hands it off to the appropriate executor.
- **Executor:** provides threads to execute connection/request processing work.

Acceptor does not parse HTTP. It accepts connections at the socket layer. Poller does not execute servlets either; it watches I/O events to know when a socket is readable or writable. The protocol's Processor is what understands request lines, headers, frames, and HTTP rules.

With NIO, a single Poller thread can monitor many sockets waiting on I/O. This differs from dedicating a separate thread to every connection. When data is ready, processing work is dispatched to the executor; a worker thread performs the CPU work or container interaction. NIO2 uses a different completion model, so internal component names and details are not identical to NIO.

### 3.3. Where does TLS live?

For HTTPS, TLS is handled at the connection/socket layer before decrypted HTTP bytes reach the protocol parser. The Connector configures certificates, TLS protocols, and SSL parameters through Tomcat's SSL configuration. Once the TLS handshake succeeds, HTTP data passes to the corresponding Processor.

In HTTPS, ALPN can be used to negotiate the application protocol, such as `h2` or `http/1.1`. If TLS terminates at a reverse proxy, this negotiation happens at the proxy; Tomcat's connector behind it may simply receive another internal HTTP connection. When investigating, always confirm where TLS terminates and which protocol is spoken on each hop.

## 4. How Does Processor Handle HTTP?

Processor is the component that handles data for a specific protocol. For HTTP/1.1, `Http11Processor` is responsible for interpreting bytes into a request and generating response data according to HTTP/1.1 rules.

An HTTP/1.1 processing pass can be described as follows:

1. Processor reads the request line, e.g., `GET /orders/42 HTTP/1.1`.
2. Processor parses headers, validates syntax, and determines how to read the body if the request has content.
3. Coyote Request is populated with fields such as method, URI, protocol, headers, and body information.
4. Processor calls Adapter to hand the request over to Catalina.
5. Catalina selects Host/Context/Wrapper and runs the application pipeline.
6. When the application completes, the response state is transferred back to Coyote Response.
7. Processor encodes the status line, headers, and body, then writes bytes out through the Endpoint.

Coyote Request/Response objects are internal protocol-layer representations. Catalina Request/Response are the layer that Servlet applications see via the Servlet API. Adapter is the conversion boundary between these two models.

### 4.1. Keep-Alive and connection reuse

HTTP/1.1 supports persistent connections. After a response finishes, if the message and configuration permit keeping the connection open, the socket can be reused for the next request. The Connector does not need to establish a new TCP connection for every request. The connection handler tracks connection state, and Processors can be reused according to Tomcat's internal mechanisms.

Keeping connections open reduces TCP/TLS handshake overhead, yet idle sockets still consume resources. Tune `keepAliveTimeout`, `maxKeepAliveRequests`, and connection limits to match client patterns and actual traffic.

### 4.2. HTTP/2 has a different Processor model

HTTP/2 does not process a connection as a sequential series of HTTP/1.1 request/response pairs. One HTTP/2 connection carries multiple streams; frames from different streams can interleave. Tomcat needs an HTTP/2 processor to decode frames, manage streams, and construct corresponding requests for the Adapter/container once headers are parsed.

HTTP/2 is typically registered on a connector using `UpgradeProtocol` and can be selected via ALPN when using TLS. Because HTTP/2 and HTTP/1.1 use different framing, you cannot assume `Http11Processor` parses HTTP/2 frames directly. Once a stream's headers suffice to create a request, the HTTP/2 handler can dispatch the request via Adapter; the body continues to be read in streaming fashion as the application consumes it. Concurrent stream counts also do not equate to a fixed number of worker threads: each stream consumes resources while actively processed, while dispatch depends on implementation and application state.

### 4.3. Upgrade and WebSocket

HTTP provides an Upgrade mechanism for switching protocols over an existing connection. WebSocket is a familiar example: the client sends an HTTP/1.1 handshake request with an Upgrade header; when the handshake succeeds, the connection switches to the WebSocket protocol and is no longer processed as ordinary HTTP requests.

Tomcat provides mechanisms to register protocol handlers/upgrade protocols to switch how data on the connection is interpreted. After upgrading, traffic follows the new protocol and connection lifetimes can be much longer than typical HTTP requests. When operating WebSocket, monitor open connections, timeouts, resource limits, and connection-closing behavior.

## 5. Connector Configuration in server.xml

An HTTP/1.1 configuration using NIO can look like this:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="10000"
    acceptCount="100"
    redirectPort="8443" />
```

This is an example illustrating attribute groups. Values must be tested and tuned for your Tomcat version, client counts, workload, and application capacity.

| Attribute | Operational Meaning |
|---|---|
| `port` | TCP port the connector binds to accept connections |
| `protocol` | ProtocolHandler or shorthand protocol name mapped to a default implementation |
| `connectionTimeout` | Wait time during initial request reception according to connector rules |
| `keepAliveTimeout` | Wait time for the next request on a persistent connection |
| `maxKeepAliveRequests` | Limit on requests served over a single keep-alive connection |
| `maxConnections` | Limit on connections the endpoint manages simultaneously |
| `acceptCount` | Backlog size for connection requests waiting to be accepted; when the backlog is full, refusal or timeout behavior depends on OS and endpoint state |
| `redirectPort` | HTTPS port used when the application requests redirection to a secure connection per container security settings |

Not every attribute controls the same resource. `maxConnections` caps sockets/connections; `maxThreads` caps executor worker threads; `acceptCount` relates to the connection acceptance queue. Setting a high value for one attribute does not automatically increase the capacity of the other two.

### 5.1. Using a shared Executor

When multiple connectors or components need to share a thread pool, an Executor can be declared in Service and referenced by Connectors:

```xml
<Service name="Catalina">
    <Executor
        name="tomcatExecutor"
        namePrefix="catalina-exec-"
        maxThreads="200"
        minSpareThreads="20" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatExecutor"
        maxConnections="10000"
        acceptCount="100" />

    <!-- Engine and other Service components -->
</Service>
```

When a Connector references an Executor, the Executor's thread pool attributes are where worker counts are tuned. Do not simultaneously assume `maxThreads` on the Connector will govern a shared Executor. Check configuration logs and Tomcat version documentation to see which attributes take effect in your configuration.

### 5.2. Reading three commonly confused limits correctly

| Limit | What Is Being Limited? | When the Limit Is Reached |
|---|---|---|
| `maxThreads` | Number of worker threads processing tasks concurrently in the connector's executor | New work must wait for a free worker or wait in the appropriate internal queue |
| `maxConnections` | Number of concurrent connections managed by the endpoint | New connections may wait in the accept backlog or be refused depending on endpoint/OS state |
| `acceptCount` | Maximum connection requests allowed to wait in the listening socket's backlog | When the backlog is full, clients may hit timeouts or connection errors depending on OS |

With NIO, an idle keep-alive connection does not necessarily hold a worker thread throughout its wait. Therefore, open connections can exceed the number of actively executing requests. Conversely, an application with long-running or synchronous I/O-bound requests can exhaust workers even before connections reach `maxConnections`.

## 6. From Request to Thread: Synchronous and Asynchronous

With synchronous Servlet processing, a single worker thread executes the request pipeline until the response completes. If the servlet queries a database or external service and blocks waiting for the result, the worker thread remains occupied for that wait duration.

With asynchronous Servlets, the application calls `request.startAsync()` to end the initial synchronous dispatch early. The container can return the worker thread to the pool while the application awaits an asynchronous event or result. When the application calls `complete()` or dispatches again, the container finishes the response per the async lifecycle. Async avoids tying up workers during waits, but it does not magically convert blocking code into non-blocking code or eliminate the need to manage timeouts, callbacks, and errors.

HTTP/2 can multiplex many streams on one connection, yet each request still traverses the container's dispatch and pipeline mechanisms. Do not set extremely high stream limits if the thread pool, database pool, or downstream services cannot handle that volume of work.

## 7. Example Tracing a Real Request

Suppose a browser sends `GET /catalog/items/42` to Tomcat on port 8080:

1. The OS completes the TCP connection handshake with the connector's server socket.
2. Acceptor accepts the new socket. Endpoint registers the socket in its I/O monitoring mechanism.
3. When data becomes readable, the NIO Poller detects the event and dispatches socket processing work to the executor.
4. ProtocolHandler selects an appropriate HTTP/1.1 Processor. Processor reads the request line and headers, then builds Coyote Request.
5. Processor calls CoyoteAdapter. Adapter creates/populates Catalina request/response objects and invokes the container pipeline.
6. Engine selects Host by server name; Host selects Context by application; Context selects the Wrapper holding the target servlet.
7. The Filter chain and servlet process the request. The servlet writes status, headers, and body to the response.
8. Adapter passes the result back to Coyote. Processor encodes the HTTP response and Endpoint writes bytes to the socket.
9. If the response allows keep-alive, the connection can wait for the next request; otherwise, the connection closes per protocol rules.

```text
Socket accepted
      |
      v
Endpoint monitors I/O
      |
      v
ProtocolHandler / Processor
      |
      v
Coyote Request
      |
      v
CoyoteAdapter
      |
      v
Engine -> Host -> Context -> Wrapper
      |
      v
Filter chain -> Servlet
      |
      v
Coyote Response -> Processor -> Endpoint -> Client
```

If a request hangs, identify which stage it stopped at. A connection failing to enter the endpoint, an accepted socket without a worker, a worker parsing the request, the application waiting on a database, or the response stalling while writing to the client are different failure modes requiring different metrics.

## 8. Monitoring Connector and Diagnosing Issues

### 8.1. Startup logs and access logs

When a connector fails to start, read the Catalina log from Tomcat startup. Look for port bind errors, ProtocolHandler initialization errors, keystore/certificate loading errors, or attribute configuration errors. A log line confirming the connector started is also helpful to verify the actual port and implementation.

Access Log Valve records requests that reached the container's access-processing layer. It is useful for checking URI, status, processing time, and client address as configured. However, requests rejected before entering the pipeline or connections that fail to establish may not appear in the access log. In those cases, inspect connector, proxy, and OS logs.

### 8.2. JMX and connector metrics

Tomcat exposes MBeans related to thread pools and `GlobalRequestProcessor`. Depending on the version and connector name, you can observe metrics such as:

- Requests processed and error counts.
- Total bytes received/sent.
- Cumulative processing time, max processing time, and request timing details.
- Active worker count, max workers, and current connection count if exposed by the corresponding MBean.

Exact `ObjectName` strings and attributes depend on version, connector type, and JMX configuration. Inspect actual MBeans rather than hard-copying an `ObjectName` from another environment.

### 8.3. Common symptoms

**Tomcat reports unable to bind port:** check whether another process already occupies the port, IP bind address, service account permissions, and duplicate port configurations across connectors.

**Active threads constantly near the limit:** check Servlet execution times, slow database queries, downstream HTTP calls, deadlocks, and blocking code. Thread dumps help pinpoint where workers are waiting. Raising `maxThreads` helps only if CPU, heap, and dependent pools still have spare capacity.

**New connections time out under rising load:** check current connections, `maxConnections`, `acceptCount`, file descriptor limits, OS backlog, and reverse proxy limits. Also inspect TLS handshake times and client connection reuse.

**Many keep-alive connections but few active requests:** check `keepAliveTimeout`, `maxKeepAliveRequests`, and client behavior. Idle connections can consume connection slots without holding worker threads continuously.

**Large or slow-sending requests tie up resources for long periods:** check request read timeouts, header/body limits, upload limits, and proxy settings. Overly long timeouts retain connections unnecessarily; overly short timeouts can break legitimate clients on slow networks.

**HTTPS works but HTTP/2 is not used:** verify the TLS endpoint, ALPN, the protocol negotiated by the client, and `UpgradeProtocol` configuration. If TLS terminates at a proxy, check frontend and backend protocols separately.

**Application is slow despite free connector threads:** inspect CPU, GC, locks, database pools, caches, and dependent services. The Connector is just the doorway accepting and forwarding requests; adding threads cannot fix a slow SQL query or a congested downstream service.

## 9. Verification Process When Tuning a Connector

When changing connector settings in production, follow a measurable sequence:

1. **Map the path:** determine whether clients connect directly to Tomcat or through a load balancer/reverse proxy; where TLS terminates; and which protocol runs on each hop.
2. **Measure baseline state:** collect throughput, p95/p99 latency, error rate, active threads, connection count, CPU, heap/GC, and database pool utilization.
3. **Locate the saturated resource:** identify whether the bottleneck is workers, connection count, backlog, file descriptors, CPU, or downstream services.
4. **Adjust one related group of parameters:** e.g., timeout/keep-alive, thread pool, or connection limit; record old values and rationale.
5. **Run load and failure tests:** test normal load, peak load, slow requests, client disconnects, and downstream failures.
6. **Compare and roll back if needed:** compare equivalent workloads, monitor p95/p99 and error rates, and retain only verified configurations.

Never apply a single magic number to every system. For example, `maxThreads=500` can raise concurrent request execution, yet also increase pressure on heap, CPU, and the database. If the database can only handle 50 concurrent queries, a larger thread pool may simply build up queues at the database layer.

## 10. Key Takeaways

- Connector is the configuration point accepting connections; Coyote handles transport and protocols; Catalina processes the servlet container pipeline.
- Endpoint manages sockets. ProtocolHandler coordinates the protocol. Processor parses protocol data. Adapter translates requests/responses between Coyote and Catalina.
- With NIO, Acceptor accepts connections, Poller monitors I/O, and Executor executes processing work. An idle connection does not necessarily hold a dedicated worker thread.
- `maxConnections`, `maxThreads`, and `acceptCount` govern three distinct limits; inspect metrics before changing them.
- HTTP/2, TLS ALPN, and WebSocket change how a connection is handled after acceptance. Always verify the actual protocol used on each hop.

Understanding these boundaries enables you to trace a request from socket to servlet, read connector configurations with solid grounding, and distinguish issues in transport, protocol processor, executor, or the web application itself.
