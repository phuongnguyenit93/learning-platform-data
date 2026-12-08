# HTTP/1.1 NIO and NIO2: Processing Models and Support Scope

Apache Tomcat can serve HTTP/1.1 using multiple I/O layer implementations. Two common options are **NIO** and **NIO2**. Both implement the same HTTP/1.1 semantics, but they differ in how Java detects socket read/write readiness and how Tomcat receives I/O results.

NIO relies on non-blocking `SocketChannel` and a `Selector` to monitor multiple sockets. NIO2 relies on Java NIO.2's asynchronous channel API, using completion handlers to receive notifications when an I/O operation finishes. Both allow Tomcat to manage many concurrent connections without keeping a dedicated worker thread for every idle socket.

Choosing NIO or NIO2 is a connector/transport-layer decision. It does not change the Servlet API used by the application, nor does it automatically make application code non-blocking. Actual performance depends on the JDK, operating system, TLS, thread pool configuration, workload, and how the application uses resources.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish Java NIO from NIO2 and describe how Tomcat implements HTTP/1.1 on each.
- Explain the roles of Acceptor, Poller, Selector, completion handlers, and Executor.
- Explicitly configure `Http11NioProtocol` or `Http11Nio2Protocol` in `server.xml`.
- Distinguish connection limits, worker threads, and the accept queue.
- Identify attributes specific to NIO or NIO2 and verify version-specific support.
- Measure, compare, and diagnose both connectors in a production-like environment.

## 1. HTTP/1.1 Connector and ProtocolHandler

A Connector is the entry point that accepts TCP connections and bridges the protocol layer with the servlet container. The `protocol` attribute selects the ProtocolHandler responsible for HTTP processing. For the two implementations covered here, the class names are:

| Implementation | ProtocolHandler |
|---|---|
| HTTP/1.1 NIO | `org.apache.coyote.http11.Http11NioProtocol` |
| HTTP/1.1 NIO2 | `org.apache.coyote.http11.Http11Nio2Protocol` |

The ProtocolHandler coordinates with the Endpoint to accept connections and perform I/O. Once HTTP bytes are ready, the protocol processor parses the request, creates a Coyote Request/Response, and passes the request through the Adapter to Catalina. Application execution still follows the Engine, Host, Context, Wrapper, Filter, and Servlet pipeline.

```text
Client
  |
  | TCP (TLS if using HTTPS)
  v
Connector
  |
  v
HTTP/1.1 ProtocolHandler
  |
  v
NIO or NIO2 Endpoint
  |
  v
HTTP/1.1 Processor
  |
  v
Coyote Request/Response
  |
  v
CoyoteAdapter -> Catalina -> Servlet
```

The differences between NIO and NIO2 lie mainly in the Endpoint and I/O mechanism. HTTP methods, status codes, headers, bodies, keep-alive, and HTTP/1.1 rules still follow the same protocol.

## 2. NIO: non-blocking I/O with Selector and Poller

Java NIO provides `SocketChannel` and `Selector`. A socket channel can be placed in non-blocking mode; a single selector monitors many channels and signals when a channel is ready for a read or write operation.

In Tomcat, the NIO Endpoint typically organizes work across these components:

- **Acceptor:** accepts new TCP connections from the server socket.
- **Poller:** runs a selector loop to monitor I/O events across registered sockets.
- **SocketProcessor:** wraps the processing of a socket when an event occurs and dispatches the task to the appropriate executor.
- **Executor:** provides worker threads to run protocol and request processing.

High-level processing flow:

```text
Client opens TCP connection
          |
          v
       Acceptor
          |
          v
SocketChannel in non-blocking mode
          |
          v
        Poller
   (Selector monitors)
          |
          | READ / WRITE ready
          v
    SocketProcessor
          |
          v
       Executor
          |
          v
HTTP/1.1 Processor -> Coyote -> Catalina
```

The Poller does not need to block waiting on a single socket to have data. It can monitor many sockets and only dispatch work when the selector reports an event. As a result, a small number of I/O threads can manage many open or idle keep-alive connections.

### 2.1. The Poller does not execute business logic

The Poller monitors socket readiness. It does not run servlets, query databases, or decide business logic. When a request needs processing, Tomcat dispatches the task to the executor. If a servlet calls a blocking API and waits on a database, the request-processing worker thread can still be occupied during that wait.

This is why NIO does not mean the entire application runs non-blocking. NIO optimizes socket I/O management at the connector layer; end-to-end efficiency still depends on application code and backend services.

### 2.2. What to observe in NIO

When diagnosing NIO, check connection count, active workers, executor queue, CPU, and I/O state. If the Poller continually receives events while the executor has no free workers, requests can stall at dispatch. If workers are tied up by blocking calls, raising the maximum connection limit will not resolve the bottleneck.

Some attributes such as `pollerThreadCount` and `selectorTimeout` relate to the NIO/selector model. Their meaning, default values, and configurability must be verified in the documentation for your exact Tomcat version; do not copy NIO-specific attributes to NIO2 expecting them to take effect.

## 3. NIO2: asynchronous channel and completion handler

NIO2 extends Java NIO with asynchronous channel APIs such as `AsynchronousServerSocketChannel` and `AsynchronousSocketChannel`. Instead of an application repeatedly polling a selector for channel readiness, code submits an asynchronous I/O operation and receives a callback when the operation completes or fails.

In Tomcat, the NIO2 Endpoint uses asynchronous channels and completion handlers to handle accept, read, and write operations. High-level structure:

```text
Client opens TCP connection
          |
          v
AsynchronousServerSocketChannel
          |
          | accept completes
          v
AsynchronousSocketChannel
          |
          | read/write registered
          v
CompletionHandler
          |
          | completes or errors
          v
Dispatch processing task
          |
          v
HTTP/1.1 Processor -> Coyote -> Catalina
```

With asynchronous channels, an I/O call returns control before the operation finishes; the completion handler is invoked later with the outcome. Underneath, the asynchronous channel implementation may use thread groups and JDK/OS mechanisms. Thus, NIO2 does not mean zero threads are needed or that operations are free.

### 3.1. What does the completion handler handle?

A completion handler receives the result of an I/O operation, such as the number of bytes read/written or an exception if the operation failed. Tomcat uses this result to advance socket processing state, read more data, write remaining data, or dispatch protocol handling.

Servlet applications do not interact directly with the Connector's completion handlers. They continue to receive `HttpServletRequest` and `HttpServletResponse`. If an application wants to process requests asynchronously at the Servlet layer, it uses the Servlet Async API; that is a separate mechanism, independent of whether the connector uses NIO or NIO2.

### 3.2. What to observe in NIO2

When diagnosing NIO2, inspect connection count, workers/executor, CPU usage, and threads associated with the asynchronous channel group. Thread names and how the JDK dispatches callbacks can vary across JDKs and operating systems. Do not assume a fixed thread count solely from the name NIO2.

NIO2 is not guaranteed to outperform NIO on every machine. On workloads with many idle connections, both can perform well; on workloads with many short requests, TLS, or large response writes, results depend on implementation details and configuration. Benchmark instead of inferring from the word asynchronous.

## 4. Comparing NIO and NIO2

| Aspect | NIO | NIO2 |
|---|---|---|
| Primary Java API | `SocketChannel`, `Selector` | `AsynchronousSocketChannel`, `AsynchronousServerSocketChannel` |
| I/O notification model | Selector signals channel read/write readiness | Completion handler signals I/O operation completion |
| Easily recognizable Tomcat components | Acceptor, Poller, Selector, SocketProcessor | Acceptor/asynchronous channel, completion handler, and task dispatch |
| How multiple sockets are managed | Poller monitors multiple channels in a selector | Registers asynchronous I/O operations and handles completion callbacks |
| Threads | Poller threads and executor workers | Asynchronous channel group/callback threads and executor workers depending on implementation |
| Specific attributes | Has Poller/Selector-related attributes | Does not use NIO-style Poller config; has implementation-specific config |
| HTTP semantics | HTTP/1.1 | HTTP/1.1 |
| Servlet API | Unchanged | Unchanged |

The key point is that both are connector I/O models. They do not change how an application defines servlets, filters, sessions, or URL mappings.

## 5. Configuring HTTP/1.1 NIO in Tomcat

To select NIO explicitly, declare the ProtocolHandler class name in `server.xml`:

```xml
<Connector
    port="8080"
    address="0.0.0.0"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="10000"
    acceptCount="100"
    maxThreads="200" />
```

The numbers above are illustrative examples, not a universal optimal configuration. `address` determines the bind address; in production, restrict interfaces according to your network architecture. Do not expose management or internal ports to the Internet unnecessarily.

## 6. Configuring HTTP/1.1 NIO2 in Tomcat

To use NIO2, change the ProtocolHandler to the NIO2 class:

```xml
<Connector
    port="8081"
    address="127.0.0.1"
    protocol="org.apache.coyote.http11.Http11Nio2Protocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxConnections="10000"
    acceptCount="100"
    maxThreads="200" />
```

In this example the connector binds only to loopback to illustrate an internal environment. If external clients need to connect directly, configure an address compatible with your network and firewall.

Do not declare two connectors bound to the same address/port. If you want to compare NIO and NIO2 on the same Tomcat instance, use two different ports in a test environment, or deploy two equivalent instances to minimize interference from shared resources.

### 6.1. Using the shorthand protocol name

Tomcat can map `HTTP/1.1` to the distribution/version's default implementation. If you need exact control over NIO vs. NIO2, declare the full ProtocolHandler class name. When upgrading Tomcat, re-verify that the class exists, the configuration is accepted, and startup logs show which connector was actually initialized.

## 7. Connector attributes you need to understand accurately

NIO and NIO2 share many Connector-level attributes, though not every attribute controls the same resource.

| Attribute | Meaning |
|---|---|
| `maxThreads` | Maximum workers in the internal executor when the Connector does not use an external Executor |
| `executor` | Name of a shared Executor declared in the Service; when used, tune the thread pool on the Executor |
| `maxConnections` | Number of concurrent connections managed by the endpoint |
| `acceptCount` | Listening socket backlog for incoming connections waiting to be accepted |
| `connectionTimeout` | Wait time during the initial request-receiving stage per connector rules |
| `keepAliveTimeout` | Wait time for the next request on a persistent connection |
| `maxKeepAliveRequests` | Maximum number of requests on a single keep-alive connection |
| `acceptorThreadCount` | Number of connection-accepting threads; meaning and applicability depend on implementation |
| `pollerThreadCount` | Number of Poller threads in the NIO Endpoint; not a Poller parameter for tuning NIO2 |

### 7.1. Distinguishing connection, thread, and backlog

- `maxConnections` limits the number of sockets/connections the endpoint can manage.
- `maxThreads` limits the number of worker threads concurrently executing tasks.
- `acceptCount` relates to the server socket backlog when accept/connection capacity reaches its limit.

An idle keep-alive connection can occupy a connection slot without necessarily holding a worker thread during the wait. Conversely, a long blocking request can hold a worker thread even while connection count remains well below the limit. Therefore, monitor all three metrics rather than raising only one limit.

If the Connector uses an externally declared Executor, the thread pool must be configured on the Executor. Do not assume setting `maxThreads` on the Connector will change the worker count of a shared Executor.

### 7.2. Implementation-specific attributes

Parameters related to Selector/Poller belong to the NIO model. NIO2 uses asynchronous channels and therefore does not have the same Poller loop to tune. Similarly, thread names, queues, or channel group settings can depend on the Tomcat and JDK versions. Before adding attributes to `server.xml`, check the Connector/Endpoint documentation for your exact version; Tomcat may warn about invalid attributes or ignore unsupported ones.

## 8. TLS, HTTPS, and HTTP/2

NIO and NIO2 can both be used for HTTPS connectors when supported by Tomcat/JDK and the corresponding SSL configuration. TLS handshakes and data encryption consume CPU, memory, and I/O; therefore, HTTPS benchmarks must use the same certificate, cipher, TLS version, and connection conditions.

Illustrative TLS configuration with NIO:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="conf/server-keystore.p12"
            certificateKeystorePassword="load-from-secret-store"
            certificateKeystoreType="PKCS12" />
    </SSLHostConfig>
</Connector>
```

This is an illustrative configuration; password provisioning, keystore type, certificate, and TLS policy must match the environment. Do not put production passwords into source control or broadly readable config files.

HTTP/2 is a different application protocol from HTTP/1.1. When enabling HTTP/2, Tomcat needs a compatible `UpgradeProtocol` registered and, for HTTPS, protocol negotiation via ALPN. NIO/NIO2 describe how the endpoint handles I/O; they do not automatically enable HTTP/2 and do not replace HTTP/2 configuration.

If TLS terminates at a reverse proxy, clients may use HTTP/2 to the proxy while the proxy connects to Tomcat over HTTP/1.1. Determine the protocol on each hop before concluding that Tomcat's connector is receiving HTTP/2.

## 9. Support scope and version compatibility

Availability of NIO or NIO2 depends on the Tomcat version, Java version, and runtime packaging. The ProtocolHandler class names mentioned here are common implementation names; before deploying, check the documentation for your exact Tomcat branch and the startup logs of the instance itself.

Points to verify during an upgrade:

1. Whether the Tomcat version provides `Http11NioProtocol` and `Http11Nio2Protocol`.
2. Whether the Java version supports the required APIs and TLS levels.
3. Whether existing connector attributes remain supported, were renamed, or changed defaults.
4. Whether native libraries, TLS providers, reverse proxies, and load balancers are compatible.
5. Whether the application depends on specific timeouts, keep-alive, concurrency, or socket behaviors.

Do not infer support merely from a configuration parsing cleanly. Start the instance in a test environment, confirm logs show the desired ProtocolHandler was created, then send requests and observe the actual protocol.

## 10. Checking a running connector

### 10.1. Reading startup logs

When Tomcat starts, look for ProtocolHandler/Connector log entries. Confirm the expected port, bind address, and implementation were initialized. If the port does not open, check bind errors, port conflicts, permissions, TLS configuration, and the ProtocolHandler class.

### 10.2. Checking ports on the OS

Linux:

```bash
ss -ltnp | grep -E ':8080|:8081'
```

Windows PowerShell:

```powershell
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 8080, 8081 } |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

OS commands confirm a listening socket and owning PID; they do not prove which HTTP protocol is being negotiated.

### 10.3. Sending test requests

```bash
curl -v --http1.1 http://127.0.0.1:8080/health
curl -v --http1.1 http://127.0.0.1:8081/health
```

With HTTPS:

```bash
curl -v --http1.1 https://example.test/health
```

In a test environment, you can use `curl -k` to diagnose self-signed certificates, but do not skip certificate verification in production. A successful request confirms the HTTP path works; to verify NIO vs. NIO2, combine effective configuration with startup logs because both speak HTTP/1.1 to clients.

## 11. Measuring performance and choosing NIO vs. NIO2

Neither option wins in every scenario. NIO is the common, mature choice with extensive operational guidance. NIO2 provides Java's asynchronous channel model; it is worth testing when the JDK/OS environment supports it well and the workload fits.

A meaningful comparison should:

1. Use the same Tomcat version, JDK, application, TLS config, and resource limits.
2. Use the same machine or two equivalent environments with identical CPU, RAM, network, and filesystem.
3. Generate load across multiple request patterns: small responses, large responses, DB-waiting requests, keep-alive, and high concurrent connections.
4. Measure throughput, p50/p95/p99 latency, error rate, CPU, heap/GC, thread count, connection count, and queues.
5. Run long enough to eliminate warm-up/JIT effects and repeat multiple times.
6. Test failure modes such as clients disconnecting mid-response, slow backends, elevated TLS handshakes, and overload.

Do not look only at average throughput. If NIO2 increases throughput while worsening p99 or error rate, that configuration may be unsuitable. When both options perform similarly, prefer the implementation that is easier to operate, supported in your version, and suited to the team's skillset.

## 12. Troubleshooting common issues

**Connector fails to start:** verify the ProtocolHandler name, Tomcat version, port in use, bind address, TLS keystore, and startup logs. Ensure the NIO/NIO2 class exists in the running runtime.

**NIO has many connections but slow requests:** check whether the Poller is monitoring sockets, whether worker threads are exhausted, whether the executor queue is growing, and whether the application is waiting on databases/external services. Inspect `pollerThreadCount` only when there is evidence the Poller is the bottleneck.

**NIO2 uses high CPU or threads:** inspect the JDK, channel group, callback count, executor, and workload. Asynchronous channels still require resources to complete operations and execute callbacks; do not conclude this is a bug solely from thread names.

**Connection count hits `maxConnections`:** inspect keep-alive timeout, client connection reuse, idle connections, and proxy limits. Consider raising the limit only if file descriptors, memory, and downstream layers can handle it.

**Worker threads are always busy:** take a thread dump and look for stacks waiting on databases, HTTP clients, locks, or blocking I/O. NIO/NIO2 do not free workers executing synchronous servlets.

**HTTPS works but HTTP/2 does not:** inspect `UpgradeProtocol`, ALPN, and where TLS terminates. NIO/NIO2 do not automatically enable HTTP/2.

**Differences between dev and production:** compare JDK, Tomcat, OS, JVM flags, connector class, TLS provider, proxy, and executor configuration. Do not copy a single Poller or timeout attribute while omitting related resource limits.

## 13. Lab exercise: comparing two endpoints

In a lab environment, create two HTTP/1.1 Connectors on two different ports: one using `Http11NioProtocol` and one using `Http11Nio2Protocol`. Use the same application and a `/health` endpoint or a fixed-response endpoint.

Steps:

1. Run `configtest`, start Tomcat, and confirm both ProtocolHandlers appear in the logs.
2. Inspect both ports with `ss` or `Get-NetTCPConnection`.
3. Send HTTP/1.1 requests with `curl` to both ports.
4. Use a load generator to test small requests, large responses, and many keep-alive connections.
5. Record throughput, p95/p99, error rate, CPU, active threads, and connection count.
6. Ramp load in steps to observe when `maxThreads`, `maxConnections`, or backlog is reached.
7. Repeat measurements after warm-up and save the configuration, JDK, Tomcat version, and results.

Do not run two connectors on the same port or bind address. Do not use a single short measurement to conclude NIO2 is always faster than NIO. Once complete, you should be able to explain the difference between selector/poller and completion handler, and identify which resource actually limited throughput in your measurements.

## 14. Key takeaways

- NIO uses non-blocking channels with Selector/Poller to monitor many sockets.
- NIO2 uses asynchronous channels and completion handlers to receive I/O operation results.
- Both can serve HTTP/1.1 and pass requests into the same Servlet container; application APIs remain unchanged.
- Asynchronous I/O at the connector does not mean servlets or database queries automatically become non-blocking.
- `maxConnections`, `maxThreads`, and `acceptCount` manage different limits; `pollerThreadCount` is an NIO-specific parameter.
- Support and defaults depend on the Tomcat/JDK version; verify the ProtocolHandler class, startup logs, and real benchmarks.

When you understand both I/O models accurately, you can choose a connector based on workload, configure it within proper boundaries, and pinpoint bottlenecks across sockets, executor, or application rather than blindly swapping NIO for NIO2.
