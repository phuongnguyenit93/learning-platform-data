# connectionTimeout and Data Wait Durations

In Tomcat, an HTTP connection can pass through several distinct waiting periods: waiting for the client to send the initial request, waiting for the request body to upload, waiting for the next request on a keep-alive connection, or waiting for asynchronous processing to complete. Each of these wait periods has its own purpose and mechanism.

The Connector's **`connectionTimeout`** attribute is often misunderstood as the maximum time allowed to process an entire request. In reality, it primarily governs how long Tomcat waits for initial data from the client after accepting a connection. Upload duration, waiting for the next request, and application processing time can be governed by other settings.

This article focuses on how to read and configure timeouts related to waiting for data in the Connector, how they interact with keep-alive and asynchronous processing, and how to isolate timeout issues in production.

## 1. Distinguishing waiting stages in a connection

An HTTP request does not have just one single wait duration. With HTTP/1.1, a connection lifecycle can be divided into stages:

1. The operating system accepts the TCP connection and the Connector receives the socket.
2. Tomcat waits for the request line and header data from the client.
3. Tomcat reads the request body if the request has a body and the application/container needs to read it.
4. The Servlet processes business logic and generates the response.
5. If the connection is kept open, Tomcat waits for the next request.
6. The connection is reused or closed.

High-level diagram:

~~~mermaid
flowchart TD
    Accept["TCP connection accepted"] --> Initial["Wait for request line / headers<br/>connectionTimeout"]
    Initial --> Body{"Request body to read?"}
    Body -->|"Yes"| Upload["Read body / upload<br/>connectionTimeout or<br/>connectionUploadTimeout"]
    Body -->|"No"| App["Servlet / application processing"]
    Upload --> App
    App --> Response["Send HTTP response"]
    Response --> Keep{"Keep connection open?"}
    Keep -->|"Yes"| Idle["Wait for next request<br/>keepAliveTimeout"]
    Idle --> Next{"New request arrives in time?"}
    Next -->|"Yes"| Initial
    Next -->|"No"| Close["Close connection"]
    Keep -->|"No"| Close
~~~

The timeouts in the diagram apply at different boundaries. They do not sum into a single total budget for the entire request. A request can take several minutes in business processing even if the socket data wait timeout is set to only a few seconds.

## 2. What is connectionTimeout?

**`connectionTimeout`** is a Connector attribute, measured in milliseconds. It defines how long Tomcat waits for initial request data after accepting a connection, especially the request line. During request reading, the timeout is also involved in waiting for subsequent data from the socket per the Connector's mechanism.

Example:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

A value of **20000** equals 20 seconds.

If a client opens a TCP connection without sending a request line within the allowed interval, Tomcat can close the connection. This mechanism prevents sockets from being held open too long by clients sending no data.

Points to remember:

- The unit is milliseconds.
- The Connector attribute's default is typically 60,000 ms (60 seconds), while the sample `server.xml` shipped with Tomcat commonly configures 20,000 ms (20 seconds). Check the active configuration of your running instance and the documentation for your exact version.
- This attribute applies on the server side after the connection has been accepted.
- It is not the time the client is given to complete the TCP handshake.
- It is not a cap on total servlet execution time or response generation time.
- If a client trickles data slowly, understand the timeout as a socket read wait duration; it is not necessarily an overall deadline for the entire request.

### 2.1. connectionTimeout is not TCP connect timeout

Two sides can configure connection wait durations:

| Timeout | Where configured | What is limited? |
|---|---|---|
| TCP connect timeout | HTTP client, SDK, or client OS | How long the client waits to establish a TCP connection to the server |
| Connector connectionTimeout | Tomcat `server.xml` | How long Tomcat waits for initial request data after accepting the socket |

For instance, a client may time out trying to connect to port 8080 because a firewall blocks traffic or the server does not respond to SYN. In that case, the request never reaches the stage where Tomcat's `connectionTimeout` applies.

Conversely, TCP connects successfully, yet the client sends no HTTP request line. That is the scenario where Tomcat's `connectionTimeout` applies directly.

### 2.2. Data read timeouts and slow clients

A client may connect successfully and send the request line or headers very slowly. If the gap between data chunks exceeds the read timeout, Tomcat can terminate the connection.

This scenario relates to connection-holding attacks via slow header transmission, commonly known as slow HTTP requests or Slowloris. A finite `connectionTimeout` helps cap initial data wait time. However, full protection also requires connection limits, header size/count limits, a reverse proxy, and appropriate rate limiting.

## 3. Wait durations when reading request bodies and uploads

After the request line and headers, a request may contain a body. Examples:

- POST JSON sending business payloads.
- PUT sending resource content.
- `multipart/form-data` file uploads.
- Large request bodies transmitted in chunks over the network.

When Tomcat reads the request body, the data read wait can continue to be affected by `connectionTimeout`. If you need to allow uploads to be slower than the request-line/header stage, the Connector can configure **`connectionUploadTimeout`** together with **`disableUploadTimeout`**.

Example:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    disableUploadTimeout="false"
    connectionUploadTimeout="300000" />
~~~

In this example:

- **`connectionTimeout="20000"`** sets the initial data read wait to 20 seconds.
- **`disableUploadTimeout="false"`** enables using a separate timeout during uploads.
- **`connectionUploadTimeout="300000"`** sets the upload data read timeout to 5 minutes.

The **`disableUploadTimeout`** attribute defaults to **`true`**, so a dedicated upload timeout only takes effect when set to **`false`**. The default described in Tomcat documentation for **`connectionUploadTimeout`** is 300,000 ms; before applying in production, still verify the documentation for your exact version and active protocol handler.

### 3.1. Why do uploads need a separate timeout?

A small JSON request is usually transmitted very quickly. Large file uploads can take longer because:

- Client bandwidth is low.
- Clients upload over mobile networks or VPNs.
- File sizes are large.
- A reverse proxy must receive and forward the body.
- The application reads the body incrementally rather than buffering everything immediately.

Using a single short timeout for both the request line and uploads can disconnect valid clients mid-transfer. A longer upload timeout lets you tune the two scenarios independently.

### 3.2. connectionUploadTimeout is not a file size limit

A timeout controls how long to wait for data. It does not specify the maximum bytes the application is permitted to receive.

Size limits must be enforced at other layers, such as:

- Application-level request body or multipart limits.
- Servlet multipart configuration, such as `max-file-size` and `max-request-size`.
- Body limits at the reverse proxy or API gateway.
- Connector attributes related to form parsing or body handling, each used according to its intended purpose.

Do not use a timeout as a substitute for a size limit. A tiny but very slow upload and a huge but fast upload are two distinct cases.

### 3.3. Body reading can happen while the Servlet is running

An application can read the request body during Servlet execution, such as by calling `getInputStream()` or `getReader()`. From an observability standpoint, the request-processing thread may therefore appear busy waiting for the client to send the rest of the body.

If uploads are slow, watch both body-read duration and worker thread usage. A large volume of slow upload requests can exhaust processing threads even when CPU utilization is low.

## 4. keepAliveTimeout: waiting for the next request

HTTP/1.1 commonly uses persistent connections (keep-alive) so a client can send multiple requests over one TCP connection. After Tomcat finishes sending a response, the connection can remain open waiting for the next request.

**`keepAliveTimeout`** determines how long Tomcat waits for the next request on a connection whose previous response has completed.

Example:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
~~~

In this example, Tomcat waits up to 15 seconds for the next request on the keep-alive connection. If no new request arrives within that window, the connection may be closed.

If `keepAliveTimeout` is omitted, its default typically inherits from `connectionTimeout`. Check the documentation for your running Tomcat version to confirm the exact default.

### 4.1. keepAliveTimeout differs from connectionTimeout

| Attribute | When it applies | Goal |
|---|---|---|
| `connectionTimeout` | After accepting a connection, waiting for the initial request | Avoid holding sockets open too long when a client has not started sending a request |
| `keepAliveTimeout` | After a response completes, waiting for the next request | Balance connection reuse against freeing idle sockets |
| `connectionUploadTimeout` | During upload data reading when enabled | Allow uploads a longer wait window |
| `asyncTimeout` | When a request is in Servlet async mode | Cap asynchronous processing duration |

Do not set all values equal merely because they share millisecond units. Each attribute protects a different stage.

### 4.2. maxKeepAliveRequests

**`maxKeepAliveRequests`** limits how many requests are served over a single persistent connection. Once the limit is reached, Tomcat closes the connection after the corresponding response.

Example:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
~~~

A finite cap enables connection reuse within a reasonable boundary. Too low a value increases TCP/TLS handshakes; too high or unlimited values should be evaluated alongside load, proxies, socket resources, and operational policy.

HTTP/2 uses stream multiplexing over a single connection, so do not extrapolate all HTTP/2 behavior solely from this HTTP/1.1 keep-alive example.

## 5. asyncTimeout and asynchronous processing duration

Servlet asynchronous processing allows an application to temporarily release the initial processing thread while waiting for another task or event to finish. Examples include calling an external service, awaiting a callback, or performing long polling.

Tomcat provides the **`asyncTimeout`** attribute on the Connector to set the default timeout for asynchronous requests.

Example:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    asyncTimeout="60000" />
~~~

A value of 60,000 ms equals 60 seconds.

The default `asyncTimeout` in Tomcat is typically 30,000 ms (30 seconds). An application can adjust the effective timeout of a specific `AsyncContext` individually.

In the Servlet API, an application can also set the timeout for a specific `AsyncContext`:

~~~java
AsyncContext asyncContext = request.startAsync();
asyncContext.setTimeout(60000);
~~~

To use async, the Servlet and any Filters in the processing chain must support asynchronous processing. This can be declared via `web.xml` or the appropriate annotation.

Key points:

- `asyncTimeout` applies to the lifecycle of an asynchronous request.
- It does not replace `connectionTimeout`.
- It is not the time waited for a client to establish TCP.
- It does not automatically bound the duration of every database or HTTP client call made by the application.
- The application still needs explicit timeouts for dependencies such as JDBC, HTTP clients, message brokers, and background tasks.

If a synchronous request hangs inside a Servlet, `asyncTimeout` does not automatically abort that running code.

## 6. Timeouts belong to different layers

A request passes through multiple components, each of which can have its own timeouts:

~~~mermaid
flowchart LR
    Client["Client / SDK"] --> Proxy["Reverse proxy / LB"]
    Proxy --> Tomcat["Tomcat Connector"]
    Tomcat --> Servlet["Servlet / Application"]
    Servlet --> DB["Database / downstream service"]

    Client -. "connect / response timeout" .-> Client
    Proxy -. "idle / upstream timeout" .-> Proxy
    Tomcat -. "connection / keep-alive / upload" .-> Tomcat
    Servlet -. "async / app deadline" .-> Servlet
    DB -. "query / socket timeout" .-> DB
~~~

| Layer | Timeout examples | Scope |
|---|---|---|
| Client | Connect timeout, response/read timeout, overall call deadline | How long the client waits for connection or result |
| Load balancer / reverse proxy | Idle timeout, upstream read timeout, request body timeout | Connections and traffic between proxy and client/Tomcat |
| Tomcat Connector | `connectionTimeout`, `keepAliveTimeout`, `connectionUploadTimeout` | Waiting for data on connections and socket reuse |
| Servlet async | `asyncTimeout` or `AsyncContext.setTimeout` | Asynchronous request lifecycle |
| Application | Business deadline, processing timeout | Logic in Servlet/controller/service |
| Database | Query timeout, socket timeout, pool acquisition timeout | Database queries and connection acquisition |
| Downstream HTTP client | Connect/read/response timeout | Calling external services |

One layer can close a connection before another layer times out. For example, a proxy has a 30-second upstream read timeout while the application takes 45 seconds to return a response. The proxy can close the connection before Tomcat or the application finishes.

Therefore, align timeouts across clients, proxies, Tomcat, and dependencies. Outer-layer timeouts usually must be long enough to let inner layers finish expected work, while still remaining bounded to avoid holding resources indefinitely.

## 7. Sample configurations by scenario

The values below are illustrative examples showing how settings work together, not universal defaults suitable for every system.

### 7.1. Typical API

For an API receiving small requests and responding quickly:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
~~~

The goal is to bound initial request waiting and release idle keep-alive connections after a reasonable period.

### 7.2. File upload API

For an endpoint receiving large files from clients with unstable bandwidth:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    disableUploadTimeout="false"
    connectionUploadTimeout="300000"
    keepAliveTimeout="15000" />
~~~

Pair this with application multipart limits and proxy body limits. Do not just raise the timeout while ignoring maximum sizes, temp directory write permissions, disk space, and cleanup policies.

### 7.3. Asynchronous or long-polling endpoint

For an endpoint with asynchronous processing:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    asyncTimeout="60000" />
~~~

The application must define business deadlines, handle completion callbacks, and handle timeout/cancel paths. Upstream proxies must also have timeouts compatible with the wait time advertised by the endpoint.

### 7.4. Notes when configuring HTTPS

An HTTPS Connector can use the same HTTP-related timeout attributes, while also involving TLS handshake stages and TLS/socket-layer timeout policies depending on the protocol handler.

Example:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    connectionTimeout="20000"
    keepAliveTimeout="15000">
    <!-- Configure SSLHostConfig and appropriate certificate -->
</Connector>
~~~

Do not treat `connectionTimeout` as a complete configuration for all TLS timeouts. When encountering handshake errors, inspect SSL configuration, certificates, SNI, proxies, and relevant TLS attributes for your exact Tomcat version.

## 8. Choosing timeouts based on traffic behavior

No single value fits every Connector. Base settings on request types and client characteristics:

| Traffic type | Characteristics | Approach |
|---|---|---|
| Small JSON API | Small bodies, fast processing | Finite `connectionTimeout`; moderate `keepAliveTimeout` |
| Browser page loads | Many small requests, connection reuse | Balance `keepAliveTimeout` with proxy and client |
| File uploads | Large bodies, variable transfer speeds | Longer `connectionUploadTimeout`; separate size limits |
| Streaming responses | Response written over time | Check proxy/client timeouts and flush behavior; do not confuse with upload timeout |
| Long polling | Async request awaiting events | Align `asyncTimeout` and proxy timeouts |
| WebSocket | Long-lived connections, bidirectional data | Check WebSocket idle timeout and proxy config; do not use HTTP `keepAliveTimeout` as a substitute |
| Stable internal clients | Low latency, controlled environment | Shorter timeouts possible, while still accounting for retries and traffic peaks |

Timeouts that are too short can cut off valid requests. Timeouts that are too long can hold sockets, threads, or request state longer than necessary. Observe latency percentiles, actual upload durations, and concurrent connection counts before tuning.

## 9. Impact on resources and Connector protection

Timeouts affect not only client experience but also server resource consumption.

### 9.1. Idle connections

If `keepAliveTimeout` is too long, many idle connections continue occupying sockets and connection-tracking structures. If too short, clients reopen connections frequently, raising TCP/TLS handshake overhead.

### 9.2. Slow-sending clients

If `connectionTimeout` is too long and the server permits too many connections, clients can tie up resources by sending request lines/headers very slowly. Combine:

- Finite `connectionTimeout`.
- `maxConnections` aligned with server capacity.
- Header size and count limits.
- Reverse proxy protections against slow clients.
- Rate limiting or connection caps at the edge where appropriate.

### 9.3. Slow uploads

An overly long upload timeout lets slow upload connections persist for a long time. Under high load, monitor requests actively reading bodies, temporary file sizes, disk I/O, and busy worker threads.

### 9.4. Do not raise timeouts to mask dependency errors

If requests slow down because the database pool is exhausted or a downstream service hangs, raising `connectionTimeout` usually does not address the cause. Locate the true timeout at the database, HTTP client, queue, or application logic layer.

## 10. Reading logs and metrics to locate timeouts

When Tomcat closes a connection, the client may only observe a reset, EOF, or timeout. Correlate logs and metrics across multiple layers:

- Access log: did the request reach Tomcat, what was the status code, and how was processing duration recorded?
- Catalina log: are there request parsing, socket, connector, or deployment errors?
- Application log: did the request enter Filters/Servlets, is there a request ID, and which dependency is it waiting on?
- Connector metrics/JMX: current connections, busy threads, request count, processing time, bytes received/sent.
- Reverse proxy log: upstream connect time, header time, response time, and connection close reason.
- Client telemetry: connect time, time to first byte, and overall request duration.

Several `GlobalRequestProcessor` attributes useful when inspecting via JMX include `requestCount`, `errorCount`, `processingTime`, `maxTime`, `bytesReceived`, `bytesSent`, `currentThreadCount`, and `currentThreadsBusy`. MBean and attribute names can differ by version, connector, or JMX configuration.

When analyzing, propagate the same request ID across the proxy and application if possible. That helps pinpoint whether a request stalled before the Connector, while reading the body, inside the Servlet, or while returning the response.

## 11. Symptom-based isolation table

| Symptom | Potentially involved stage | What to check |
|---|---|---|
| Client fails to establish TCP | Before Tomcat accepts the socket | DNS, firewall, listener, routing, and client connect timeout |
| TCP connected but client sends no request | Waiting for initial request | `connectionTimeout`, client, and proxy |
| Request headers sent slowly | Reading request line/headers | `connectionTimeout`, header limits, proxy slow-client protection |
| Upload interrupted mid-transfer | Reading request body | `connectionUploadTimeout`, `disableUploadTimeout`, proxy body timeout, and upload limits |
| Client sends several requests on one connection then closes | Keep-alive | `keepAliveTimeout`, `maxKeepAliveRequests`, and proxy timeouts |
| Async API finishes prematurely | Async request | `asyncTimeout`, `AsyncContext` timeout, and proxy read timeout |
| Servlet runs long and client times out | Application processing | Application deadline, DB/downstream timeouts, and proxy response timeout |
| Low CPU yet many requests hang | Waiting threads or I/O | `currentThreadsBusy`, thread dumps, slow uploads, and dependencies |
| Upload returns 413 or is rejected for size | Body limits | Proxy body limit, multipart `max-file-size`/`max-request-size`, and app config |
| WebSocket closes when idle | WebSocket connection | WebSocket idle timeout, ping/pong, and proxy idle timeout |

## 12. Post-change verification process

When changing Connector timeouts, proceed in order:

1. Identify the exact Connector and protocol handler serving traffic.
2. Record current values and determine which stage the timeout affects.
3. Check timeouts at clients, reverse proxies, load balancers, and dependencies.
4. Change one directly related group of values, such as `connectionTimeout` and `connectionUploadTimeout`.
5. Validate XML configuration syntax and start/reload per the instance's operational procedure.
6. Send normal requests to verify no new errors appear.
7. Test clients sending no request line, slow uploads, large uploads, and idle keep-alive in a test environment.
8. Monitor access logs, connector metrics, thread usage, and proxy logs.
9. Compare timeout rates, connection counts, latency, and errors before/after the change.
10. Document the new values along with rationale, scope of impact, and rollback steps.

Do not test slow clients or heavy loads in production without a plan to control traffic and resource impact.

## 13. Summary

Tie each timeout to its exact stage:

- **`connectionTimeout`:** waiting for initial request data after Tomcat accepts the connection.
- **`connectionUploadTimeout`:** upload data read wait window when configuration enables a separate upload timeout.
- **`keepAliveTimeout`:** waiting for the next request after the previous response finishes.
- **`maxKeepAliveRequests`:** limit on requests over a single persistent connection.
- **`asyncTimeout`:** default wait time for Servlet asynchronous requests.
- **Application, proxy, and client timeouts:** limits at other layers along the path.

`connectionTimeout` is neither an overall request deadline nor a client-side TCP connect timeout. By distinguishing data wait times from application processing times, operators can pick suitable values for APIs, uploads, keep-alive, and asynchronous requests while isolating timeout errors to the exact component responsible.
