# How Network Connections, HTTP Requests, and Processing Tasks Differ

In a Java application running on Apache Tomcat, three concepts—**network connections**, **HTTP requests**, and **processing tasks**—frequently appear together yet represent three distinct layers:

- A network connection creates the transport channel for two endpoints to exchange data.
- An HTTP request is an application-layer message sent over that transport channel.
- A processing task is the unit of work the server executes to produce a response or complete another operation.

Treating these three concepts as the same leads to misconfigured Tomcat settings, misread monitoring metrics, and difficulty finding the root cause when the system slows down.

## 1. Network connection: the channel between client and Tomcat

A network connection is the communication state between two endpoints. For a typical web application, a browser or client opens a TCP connection to the address and port Tomcat is listening on, such as port `8080`. If HTTPS is used, TLS is established over that TCP connection to encrypt the data.

A TCP connection provides an ordered byte stream. It has no understanding of concepts such as URLs, the `GET` method, servlets, or JSON payloads. Those meanings belong to higher-layer protocols.

In Tomcat, the **Connector** is responsible for accepting connections and exchanging data over sockets. Connectors can use different I/O mechanisms. In the common NIO configuration, Tomcat uses an Acceptor to accept new sockets and a Poller to monitor socket read/write readiness. Detailed internal organization can vary across connector types and Tomcat versions.

A connection can outlive the processing time of a single request. For example, HTTP/1.1 supports persistent connections (*keep-alive*). After Tomcat finishes sending a response, the socket can remain open so the client can send the next request. During that idle wait, the connection still exists even though no servlet is processing a request on it.

Therefore:

- One connection is not synonymous with one request.
- An open connection does not mean a thread is busy processing it.
- A connection can be closed by the client, a timeout, a network error, or the server's keep-alive policy.

## 2. HTTP request: an application-layer message

An HTTP request is the message a client sends to ask the server to perform an operation. An HTTP/1.1 request typically has:

1. A request line containing the method, path, and HTTP version.
2. Headers describing the request's content and context.
3. An optional body, such as JSON data in a `POST` request.

Example:

```http
POST /api/orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json
Accept: application/json

{"productId": 42, "quantity": 2}
```

Tomcat reads the bytes from the socket, parses them according to the HTTP protocol, and builds request/response structures to pass into the servlet container. Catalina routes the request through web application components such as Engine, Host, Context, Wrapper, Filter, and Servlet. The Servlet processes the data, potentially calling a database or other service, and creates an HTTP response.

A response is the outcome of one HTTP exchange. It has a status code, headers, and optionally a body. For example, an order creation request might receive a `201 Created` response.

### One connection can carry multiple requests

With HTTP/1.1, clients typically send subsequent requests over a keep-alive connection after receiving the previous response. This spares the client from re-establishing TCP and TLS for every request. HTTP/1.1 includes pipelining in its specification, but sequential request-response remains the common behavior in most clients.

HTTP/2 multiplexes streams differently: multiple streams can coexist over a single TCP connection. Each stream carries its own request/response exchange, and frames from different streams can be interleaved. Consequently, a single HTTP/2 connection can serve multiple concurrent requests at the protocol layer.

Illustrative examples:

| Scenario | Connections | HTTP requests |
|---|---:|---:|
| HTTP/1.1 keep-alive sending three requests sequentially | 1 | 3 |
| HTTP/2 using three streams on one connection | 1 | 3 |
| Three independent connections, each sending one request | 3 | 3 |

Connection count therefore does not tell you the exact number of requests the application has processed.

## 3. Processing task: the unit of work executed

A processing task (*task* or *work item*) is a unit of work the program needs to execute. A task may be handling an HTTP request, sending an email, generating a report, reading data from a database, or processing a message from a queue.

It is important to distinguish a **task** from a **thread**:

- A task describes the work to be done.
- A thread is the execution thread used to run the task.
- An Executor manages a pool of threads and dispatches tasks to those threads.

In typical synchronous HTTP processing, Tomcat assigns socket/request processing to a thread from the connector's thread pool or a configured Executor. That thread may run through Filters and invoke the servlet's `service`/`doGet`/`doPost` method. Once complete, the thread is returned to the pool to handle other work.

A thread is not permanently owned by a connection or a user. One thread can process many requests at different times; a keep-alive connection can wait for the next request while the previous thread has already returned to the pool.

Nor does one request necessarily produce exactly one task. A Servlet may call multiple services, submit work to another Executor, or trigger asynchronous processing. Conversely, a background task can run without originating from any HTTP request, such as a scheduled job cleaning up old data.

### Synchronous and asynchronous processing in a Servlet

In synchronous processing, the request-serving thread typically remains occupied while the servlet waits for I/O operations such as database queries or external service calls. If those operations take a long time, fewer threads remain available to accept new requests.

The Servlet API supports asynchronous processing via `AsyncContext`. A Servlet can call `request.startAsync()`, finish initial processing, and return the request-serving thread to the container while the I/O work is still pending. Once a result arrives, the application can complete or dispatch the request again so the container continues processing and sends the response.

Conceptual example:

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();

        reportService.loadAsync(result -> {
            try {
                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();
                asyncResponse.setContentType("application/json");
                asyncResponse.getWriter().write(result.toJson());
            } catch (IOException ex) {
                // Log and handle the error appropriately for the application.
            } finally {
                async.complete();
            }
        });
    }
}
```

This example illustrates an asynchronous flow; in real applications, you must manage timeouts, errors, access permissions, and safe response writing. Using `AsyncContext` does not automatically make all code non-blocking. If the callback still waits on a blocking operation, the thread running the callback can still be tied up.

## 4. How the three concepts relate in Tomcat

With an NIO connector, a single processing cycle can be visualized as passing through these steps:

```mermaid
sequenceDiagram
    participant Client
    participant Socket as TCP/TLS socket
    participant Connector as Tomcat Connector
    participant Pool as Executor / worker threads
    participant Container as Catalina
    participant App as Filter and Servlet

    Client->>Socket: Establish connection
    Socket->>Connector: New socket accepted
    Connector->>Connector: Monitor socket and incoming data
    Client->>Socket: Send HTTP request
    Connector->>Pool: Dispatch socket/request processing task
    Pool->>Container: Parse and route request
    Container->>App: Invoke Filter and Servlet
    App-->>Container: Processing result
    Container-->>Pool: Build HTTP response
    Pool-->>Socket: Write response
    Socket-->>Client: Return response
    Note over Client,Socket: Connection may remain open for subsequent requests
```

The diagram shows the high-level flow of an NIO connector. Internal steps and task dispatch timing can differ with other connectors or protocols, yet three layers must still be distinguished:

1. **Connection layer:** manages sockets and connection state.
2. **HTTP layer:** reads, parses, and builds requests/responses.
3. **Execution layer:** dispatches and runs container or application work.

One connection can span multiple HTTP exchanges. Each request creates its own HTTP processing cycle. Tasks may run on Tomcat threads, application Executor threads, or another execution mechanism.

## 5. Tomcat configuration: what does each parameter affect?

Common connector attributes serve different purposes:

| Attribute | Primary effect | Should not be misunderstood as |
|---|---|---|
| `maxConnections` | Limits the number of concurrent connections managed by the endpoint | Maximum requests per second |
| `maxThreads` | Limits the connector's request-processing threads when using its internal pool | Maximum open connections allowed |
| `acceptCount` | Limits the incoming connection queue when the server cannot accept more immediately | Number of currently running requests |
| `keepAliveTimeout` | Time to wait for the next request on a keep-alive connection | Maximum servlet processing time |
| `maxKeepAliveRequests` | Limits how many requests are served over a single keep-alive connection | Server-wide total request limit |

Illustrative HTTP/1.1 NIO configuration:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="10000"
    maxThreads="200"
    acceptCount="100"
    keepAliveTimeout="20000"
    maxKeepAliveRequests="100" />
```

The numbers above only illustrate the declaration syntax, not a universal recommendation for every system. Choose values based on actual load, resource limits, and the running Tomcat version.

If the connector is attached to a shared Executor, thread counts must be examined on that Executor; internal thread pool attributes such as `maxThreads` on the connector may no longer determine the actual limit. When using HTTP/2, also inspect concurrent stream limits and the corresponding HTTP/2 configuration.

Do not raise `maxThreads` in isolation when the database pool or a dependent service has already hit its limit. More threads may only increase database wait queues, memory usage, and resource contention.

## 6. Reading monitoring metrics at the right layer

When investigating incidents, inspect metrics across all three layers:

| Layer | Metrics to monitor | Questions to answer |
|---|---|---|
| Connections | Open connections, new connections, timeouts, TLS errors | Are there too many connections or connections living too long? |
| HTTP requests | Requests/second, response time, status codes, payload sizes | Which requests are slow or failing? |
| Tasks and threads | Busy threads, total threads, queue depth, rejected tasks, task duration | Is the server short on threads, or where are tasks stalling? |

Common scenarios:

- **High connection count but low busy threads:** many clients may be holding keep-alive connections or connections waiting for data. Check connection lifetimes and actual traffic before concluding the thread pool is undersized.
- **Busy threads near maximum and slow requests:** check whether servlets are waiting on databases, external HTTP calls, synchronization locks, or long blocking I/O.
- **Continuously growing Executor queue:** tasks are arriving faster than the pool can process them. Look for slow tasks, downstream resource limits, and backpressure policies.
- **HTTP responses complete quickly, yet background task queue keeps growing:** the bottleneck may lie in an application-specific Executor or background processing system rather than the HTTP connector.

Access logs usually record individual HTTP requests. Because one connection can carry many requests, the number of access log lines is not the connection count. Likewise, the number of busy threads is not the number of requests received over a time window. Using JMX, you can correlate `GlobalRequestProcessor` metrics (such as request counts, errors, and processing time) with `ThreadPool` metrics (such as current and busy thread counts), while also observing database pools and dependent services.

## 7. Combined example: one connection, multiple requests, and a background task

Suppose a user opens a product listing page and places an order:

1. The browser opens an HTTPS connection to Tomcat.
2. Over that HTTP/1.1 keep-alive connection, the browser sequentially sends `GET /products`, `GET /cart`, and `POST /orders`.
3. Tomcat processes each request and sends the corresponding response. Each processing cycle may use different threads from the pool; there is no guarantee that one thread is pinned to that connection.
4. Once `POST /orders` finishes creating the order, the application can offload sending the confirmation email to an Executor or work queue.
5. The order creation response can be returned to the browser before the email-sending task finishes, if the business design allows it.

In this example, there is one TCP connection, three HTTP requests, and at least one background task. If the site uses HTTP/2, the three requests can be transmitted on streams of the same connection and may be processed with overlap.

The email-sending task can continue after the HTTP response has been sent. If this task is business-critical, the application should consider a durable queue and retry mechanism; simply submitting a `Runnable` to an in-memory thread pool does not guarantee the task will survive if the Tomcat process stops abruptly.

## 8. How to keep this clear during design and operations

Ask questions at the right layer:

- When you need to know how many clients are holding sockets, look at **connections**.
- When you need to know which endpoints are called, what statuses are returned, and how long they take, look at **HTTP requests**.
- When you need to know which threads are busy, which queues are backed up, and which work runs long, look at **processing tasks**.

In Apache Tomcat, the Connector manages network communication and the HTTP protocol, Catalina manages component lifecycles and routes requests to web components, and the thread pool/Executor provides execution threads for work. Understanding these boundaries helps you choose the right metrics, tune the right limits, and isolate incidents faster.
