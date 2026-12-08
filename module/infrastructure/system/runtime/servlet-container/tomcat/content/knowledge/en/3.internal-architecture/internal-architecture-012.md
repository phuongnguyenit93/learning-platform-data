# Component Graph and Request Path

Apache Tomcat can be understood as a graph consisting of two tightly linked views: the **container configuration graph**, which defines the server, services, connectors, and web applications; and the **runtime path**, which describes how a request travels from a network connection through Coyote, gets mapped into the Catalina tree, passes through Valves, Filters, and Servlets, and returns as a response to the client.

Distinguishing these two views helps when reading Tomcat configurations and tracing a request during troubleshooting. Components do not operate in isolation: Coyote handles communication and protocols, Catalina coordinates the Servlet model, and Jasper participates when requests are routed to JSPs.

## 1. Two Perspectives on Tomcat Architecture

### 1.1. Configuration graph

At the configuration level, core components have the following hierarchical relationships:

~~~mermaid
flowchart TB
    Server["Server<br/>Tomcat Process"]
    ServiceA["Service"]
    ConnectorA["Connector HTTP"]
    ConnectorB["Connector HTTPS"]
    Engine["Engine"]
    HostA["Host: shop.example.com"]
    HostB["Host: admin.example.com"]
    ContextA["Context: /shop"]
    ContextB["Context: /admin"]
    WrapperA["Wrapper: OrderServlet"]
    WrapperB["Wrapper: AdminServlet"]

    Server --> ServiceA
    ServiceA --> ConnectorA
    ServiceA --> ConnectorB
    ServiceA --> Engine
    Engine --> HostA
    Engine --> HostB
    HostA --> ContextA
    HostB --> ContextB
    ContextA --> WrapperA
    ContextB --> WrapperB
~~~

Key relationships:

- **Server** is the top-level object of a Tomcat instance. It contains one or more Services and coordinates server lifecycle.
- **Service** groups one Engine with one or more Connectors. A Service is the unit linking network inputs to the servlet engine.
- **Connector** opens ports, handles protocols, and accepts requests. A Service can have multiple Connectors, such as HTTP and HTTPS.
- **Engine** receives requests from the Service's Connectors and routes according to the virtual host model.
- **Host** represents a virtual host, typically corresponding to a hostname.
- **Context** represents a deployed web application.
- **Wrapper** represents a specific servlet inside the application.

This is the container tree managed by Catalina. Connectors belong to the Coyote communication side and are attached to Service; a Connector is not a child of Engine in the container tree.

### 1.2. Runtime path

When a client sends a request, the high-level processing flow is:

~~~mermaid
flowchart LR
    Client["HTTP client"] --> Socket["TCP socket / TLS"]
    Socket --> Endpoint["Coyote Endpoint"]
    Endpoint --> Processor["Protocol Processor"]
    Processor --> Adapter["CoyoteAdapter"]
    Adapter --> Mapper["Catalina Mapper"]
    Mapper --> Engine["Engine Pipeline"]
    Engine --> Host["Host Pipeline"]
    Host --> Context["Context Pipeline"]
    Context --> Wrapper["Wrapper Pipeline"]
    Wrapper --> Filter["Servlet Filter Chain"]
    Filter --> Servlet["Servlet"]
    Servlet --> Filter
    Filter --> Wrapper
    Wrapper --> Context
    Context --> Host
    Host --> Engine
    Engine --> Adapter
    Adapter --> Processor
    Processor --> Socket
    Socket --> Client
~~~

This diagram omits branches such as error requests, static assets, JSPs, internal dispatches, and asynchronous processing. It illustrates the two directions of an exchange: the request moves from the network into the application; the response returns back through the participating layers.

## 2. Components in the Graph

| Component | Location | Primary Responsibility |
|---|---|---|
| Server | Server level | Manages lifecycle of the Tomcat instance and Services |
| Service | Inside Server | Pairs one Engine with Connectors |
| Connector | Network entry of Service | Ports, protocols, TLS, connections, and Coyote-level requests/responses |
| ProtocolHandler | Inside Connector | Coordinates handling of a protocol such as HTTP/1.1 |
| Endpoint | Inside ProtocolHandler | Accepts connections and performs I/O |
| Processor | Coyote layer | Parses requests and builds responses per protocol |
| CoyoteAdapter | Coyote/Catalina boundary | Converts requests/responses to Catalina's Servlet model |
| Mapper | Catalina routing mechanism | Selects Host, Context, and Wrapper based on request info |
| Engine, Host, Context, Wrapper | Catalina container tree | Organizes routing, pipelines, and app/servlet lifecycle |
| Valve | Container pipeline | Processes requests/responses at Engine, Host, Context, or Wrapper scope |
| Filter | Web application | Processes requests/responses per filter mappings |
| Servlet | Application execution point | Executes business logic or serves resources |

### 2.1. Server and Service

A minimal configuration can have one Server, one Service, two Connectors, and one Engine:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="8080"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="8443" />

        <Connector
            port="8443"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            SSLEnabled="true">
            <!-- SSL/TLS configuration appropriate for the Tomcat version -->
        </Connector>

        <Engine name="Catalina" defaultHost="localhost">
            <Host
                name="localhost"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="true" />
        </Engine>
    </Service>
</Server>
~~~

The XML snippet only illustrates configuration relationships; an HTTPS connector requires certificate settings and TLS attributes appropriate for your Tomcat version. Do not copy this abbreviated TLS snippet into production configurations.

**Server** manages Services. **Service** links Connectors to an Engine. When a Connector accepts a request, the request is forwarded to the Engine belonging to that Service. To serve multiple hostnames, an Engine can contain multiple Hosts.

### 2.2. Connector, Coyote, and I/O

Connector is the network entry configuration point. For HTTP/1.1, the protocol handler is typically **Http11NioProtocol** or a corresponding variant. The protocol handler uses an Endpoint to manage sockets and the I/O mechanism.

With NIO, several roles can be pictured as follows:

- **Acceptor** accepts new TCP connections.
- **Poller** monitors I/O events on registered sockets.
- **SocketProcessor** feeds socket-processing work into the appropriate execution mechanism.
- **Processor** parses HTTP data and manages protocol exchange state.
- **CoyoteAdapter** translates Coyote requests/responses to Catalina objects.

Class names and exact coordination details vary by protocol handler, I/O mechanism, and Tomcat version. Remember that a TCP connection does not equate to a single servlet or a single thread. With keep-alive, one HTTP/1.1 connection can carry multiple requests over time; with HTTP/2, multiple streams can be multiplexed on one connection.

### 2.3. CoyoteAdapter as the boundary between protocol and Servlet

Coyote works with protocol-layer request/response structures. Servlet applications work with **HttpServletRequest** and **HttpServletResponse**. `CoyoteAdapter` bridges those two models.

Conceptually, the adapter performs these tasks:

1. Receives the request/response parsed by the protocol processor.
2. Creates or prepares the request/response objects used by Catalina.
3. Normalizes and validates information needed for routing.
4. Invokes the Mapper mechanism to find target containers.
5. Passes the request into the Engine's pipeline.
6. Receives the processing result and coordinates returning the response to Coyote.

Thus, HTTP parsing errors and URL mapping errors belong to different segments of the path, even though both occur within the same request.

## 3. Mapper Selects Host, Context, and Wrapper

Mapper is Catalina's routing mechanism. It uses server info and request path to determine which containers must process the request. In normal flow, mapping runs before the request traverses the Engine pipeline.

### 3.1. Selecting Host

Tomcat usually uses the hostname in the HTTP **Host** header to select a virtual host. For HTTP/2, the corresponding authority info is carried in the **:authority** pseudo-header.

Example:

~~~http
GET /shop/api/orders/42 HTTP/1.1
Host: shop.example.com
~~~

If Engine has a Host named **shop.example.com**, the request can be routed to that Host. If no matching Host is found, Engine can use the configured **defaultHost**. Host selection is affected by Host/Alias settings and how requests arrive at Tomcat, especially when a reverse proxy sits in front.

DNS and TLS SNI play roles at other stages:

- DNS helps the client find the IP address to connect to.
- TLS SNI helps the server pick the matching TLS/certificate configuration during the TLS handshake.
- HTTP Host or HTTP/2 **:authority** helps the application server select the virtual host at the HTTP layer.

These three pieces of info relate to domain names but do not replace each other.

### 3.2. Selecting Context

After selecting Host, Mapper determines Context based on the context path. For instance, Host **shop.example.com** has an application with context path **/shop**.

For request **/shop/api/orders/42**, the **/shop** portion identifies the application. The remaining path segment is used to map a servlet inside the Context.

An empty context path normally represents the root application of the Host. The context path must match how the application is deployed; WARs or Context descriptors can affect the Context name Tomcat creates.

### 3.3. Selecting Wrapper

Wrapper represents the target servlet. Catalina applies servlet mapping rules according to the Servlet specification. Common mapping forms include:

| Mapping Form | Example | Meaning |
|---|---|---|
| Exact match | **/health** | Matches the path exactly |
| Path mapping | '/api/*' | Matches a path branch |
| Extension mapping | '*.jsp' | Matches an extension |
| Default mapping | **/** | Default servlet of the application |

When multiple mappings could match, the Servlet specification's precedence rules decide which mapping wins. Normally, exact match takes priority first, followed by the most specific path mapping, extension mapping, and finally default mapping.

### 3.4. Complete mapping example

Suppose Tomcat has:

- Host: **shop.example.com**
- Context path: **/shop**
- Servlet mapping: '/api/*'
- Servlet: **OrderServlet**

Request:

~~~http
GET /shop/api/orders/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
~~~

Mapper resolves:

| Field | Value |
|---|---|
| Host | **shop.example.com** |
| Context | **/shop** |
| Wrapper | **OrderServlet** |
| Servlet mapping | '/api/*' |
| Context-relative path | **/api/orders/42** |
| Servlet path | **/api** |
| Path info | **/orders/42** |

When the servlet runs, the application can read values via **getContextPath()**, **getServletPath()**, and **getPathInfo()**. These values help controllers or servlets determine which path segment they must process.

## 4. Pipeline and Valve in the Catalina Tree

Once Mapper identifies the target containers, the request enters the Engine's pipeline. Each container tier can have its own Pipeline with Valves linked in sequence.

High-level flow:

~~~mermaid
flowchart TB
    Engine["Engine Pipeline"]
    EngineBasic["Engine basic Valve"]
    Host["Host Pipeline"]
    HostBasic["Host basic Valve"]
    Context["Context Pipeline"]
    ContextBasic["Context basic Valve"]
    Wrapper["Wrapper Pipeline"]
    WrapperBasic["Wrapper basic Valve"]
    Filters["Application Filter Chain"]
    Servlet["Target Servlet"]

    Engine --> EngineBasic
    EngineBasic --> Host
    Host --> HostBasic
    HostBasic --> Context
    Context --> ContextBasic
    ContextBasic --> Wrapper
    Wrapper --> WrapperBasic
    WrapperBasic --> Filters
    Filters --> Servlet
~~~

A Pipeline contains custom Valves and a basic Valve at the end. The basic Valve handles forwarding to the child container or the next execution component. Custom Valves can inspect, augment, or record info before and after invoking the next Valve.

Examples of common scopes:

- Engine Valve applies to requests passing through the entire Engine.
- Host Valve applies to a single virtual host.
- Context Valve applies to a single web application.
- Wrapper Valve applies to the corresponding servlet.

**AccessLogValve** is an example of a Valve commonly used to log requests. Valves like **RemoteIpValve** can interpret headers sent by a reverse proxy to adjust client IP, scheme, or secure state according to trusted configuration.

Valves run at Tomcat's container layer. They differ from Filters, which belong to the Servlet model and are configured at the web application level.

## 5. Filter Chain and Servlet

After the request reaches Wrapper, Tomcat prepares the target servlet and the matching Filter chain. Filters enable the application to perform shared processing before and after the servlet, such as authentication, authorization, CORS, logging, or adding correlation IDs.

Simplified flow:

~~~mermaid
flowchart LR
    Valve["Wrapper Valve"] --> F1["Authentication Filter"]
    F1 --> F2["Authorization Filter"]
    F2 --> F3["Logging Filter"]
    F3 --> Servlet["OrderServlet"]
    Servlet --> F3
    F3 --> F2
    F2 --> F1
    F1 --> Valve
~~~

Each Filter can:

- Read request information.
- Reject the request and generate a response itself.
- Set attributes for downstream components to use.
- Invoke the next Filter via **chain.doFilter**.
- Process or augment the response after the downstream component returns.

If a Filter does not call **chain.doFilter**, subsequent Filters and the target servlet will not run in that branch. This is a common cause when requests are blocked at authentication or permission-check layers.

Example of a Filter recording processing time:

~~~java
public class TimingFilter implements Filter {
    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {
        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            // Log elapsedNanos along with request ID to the logging system.
        }
    }
}
~~~

This example illustrates a Filter's position in the processing flow. In real applications, use a logging framework and unified correlation mechanism instead of logging directly with **System.out**.

The target servlet normally handles requests through its **service** method; with **HttpServlet**, this dispatches to **doGet**, **doPost**, **doPut**, **doDelete**, or the corresponding method for the HTTP verb. The servlet can invoke services, repositories, or other business components to produce results.

## 6. Special Processing Branches

Not every request goes to the same kind of business servlet. Mapper and the Servlet container can route to other branches.

### 6.1. Static resources

If a URL maps to `DefaultServlet`, Tomcat can serve static files from application resources, such as CSS, JavaScript, images, or HTML pages. The request still traverses the Connector, `CoyoteAdapter`, Mapper, and Catalina pipelines; the difference is that the final servlet is `DefaultServlet`.

### 6.2. JSP and Jasper

If a request maps to **JspServlet**, Jasper takes care of translating and compiling the JSP into a Java servlet as needed. The generated servlet still runs inside Catalina. Thus, Jasper is a request-processing branch within the servlet container rather than a separate server outside the HTTP path.

### 6.3. Forward, Include, and Error Dispatch

An application can route internally using **RequestDispatcher**:

- **forward** transfers processing control to another resource in the same application.
- **include** inserts output from another resource into the current response.
- **ERROR** dispatch is used when the container transitions to a configured error page.

These are dispatch types within the same Servlet model. They can trigger Filters depending on the dispatcher types declared in filter mappings. Internal dispatches do not require opening a new TCP connection from the browser.

### 6.4. Async Servlet

With Servlet asynchronous processing, an application can call **request.startAsync()** to extend a request's lifetime beyond the initial servlet invocation. The servlet and participating Filters must enable async; otherwise, the call can be rejected. The initial processing thread can return to the pool while background work continues. When complete, the application can write the response or request another dispatch.

Therefore, do not assume a request always holds one worker thread from start to finish. When investigating timeouts or thread pools, inspect synchronous processing time, async wait time, and background tasks.

## 7. Response Returning Through the Layers

Once the Servlet produces a result, the response travels back through the participating layers:

1. Servlet writes status, headers, and body to **HttpServletResponse**.
2. Filters that called **chain.doFilter** can continue processing the response after the servlet returns.
3. Wrapper, Context, Host, and Engine pipelines finish Valves on the unwinding call stack.
4. Catalina returns the result through `CoyoteAdapter`.
5. Coyote Processor encodes the response according to the active protocol.
6. Endpoint writes bytes onto the socket; the client receives status, headers, and body.

Responses can be buffered. Once the buffer fills, the application flushes, or the response commits, status and headers can typically no longer be modified. Consequently, **response already committed** errors usually occur when application code tries to change headers or redirect after body bytes have already been sent.

Bidirectional diagram:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as Coyote Connector
    participant A as CoyoteAdapter
    participant M as Catalina Mapper
    participant P as Engine/Host/Context/Wrapper Pipeline
    participant F as Filter Chain
    participant S as Servlet

    B->>C: TCP/TLS + HTTP request
    C->>A: Parsed Coyote request
    A->>M: Map host, context, wrapper
    M-->>A: Mapping result
    A->>P: Invoke Engine pipeline
    P->>F: Invoke application filters
    F->>S: Invoke target servlet
    S-->>F: Status, headers, body
    F-->>P: Filter post-processing
    P-->>A: Catalina response
    A-->>C: Coyote response
    C-->>B: HTTP response bytes
~~~

The order in the diagram reflects the conceptual flow for a typical request. Async, error dispatches, include/forward, and streaming can make lifecycle or callback ordering more complex.

## 8. Thread, Connection, and Request Are Not the Same Concept

When operating Tomcat, distinguish three entities:

- **Connection** is the network connection between client and connector. A connection can outlive a single request.
- **Request** is a logical HTTP exchange. HTTP/1.1 keep-alive allows reusing a connection; HTTP/2 can carry multiple request streams on the same connection.
- **Thread** is an execution unit. Tomcat uses I/O mechanisms and executors to process connections/requests; a request does not necessarily own a thread for its entire lifetime.

With an NIO connector, Poller can monitor socket events without dedicating a waiting thread per connection. When data is ready, processing work is handed to the executor or matching execution mechanism. **maxThreads**, **maxConnections**, **acceptCount**, and connector limits affect different points of acceptance and processing capacity.

| Parameter/Concept | Impact |
|---|---|
| **maxConnections** | Number of concurrent connections managed by the connector per configuration |
| **maxThreads** | Maximum processing threads in the associated executor/pool |
| **acceptCount** | Length of the waiting connection queue when request-processing threads are all busy; new connections can be refused when full |
| Keep-alive | Reuses a connection for multiple HTTP/1.1 requests |
| HTTP/2 streams | Multiple logical request streams share one connection |
| Servlet async | Decouples wait time/background work from the initial processing thread |

These parameters relate to one another but cannot substitute for each other. Increasing **maxThreads** does not automatically solve database pool limits, CPU limits, locks, or latency from dependent services. Correlate thread usage, connection count, request latency, and downstream resources.

## 9. Session and Request Metadata Along the Path

A session is server-side state tied to a web application. Browsers usually send a session ID via a cookie like **JSESSIONID**; the cookie travels with the HTTP request, while looking up or creating the session happens at the Catalina layer via the Context's session Manager.

In the processing flow:

1. Coyote receives the HTTP request and headers, including the `Cookie` header.
2. Catalina constructs the request for the application and accesses the session per container mechanisms.
3. The application reads or updates data in **HttpSession**.
4. The response may send back cookies or necessary session attributes.
5. Coyote transmits headers and body via the HTTP protocol.

When requests pass through a reverse proxy, client address, scheme, and host information can be altered or passed in headers such as **Forwarded** or 'X-Forwarded-*'. Tomcat should only trust these headers when proxies and forwarded-header Valves are properly configured, explicitly restricting trusted proxies. Misconfiguration can cause logs to record wrong IPs, redirects to HTTP instead of HTTPS, or malformed absolute URLs.

## 10. Example Tracing a Request in Production

Suppose a user accesses:

~~~http
GET /shop/api/orders/42 HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=abc123
Accept: application/json
~~~

Tomcat has a Service named **Catalina**, an HTTPS Connector on port 8443, and an Engine named **Catalina**. Engine has Host **shop.example.com**; this Host contains application **/shop**, in which servlet **OrderServlet** is mapped to '/api/*'.

The path:

1. **Connection:** the client establishes TCP and TLS to the Connector. TLS is negotiated before the HTTP request is processed.
2. **Protocol:** Coyote receives HTTP data and parses method, URI, and headers; Catalina exposes received cookies to the application via the request API.
3. **Conversion:** `CoyoteAdapter` creates corresponding requests/responses for Catalina.
4. **Mapping:** Mapper selects Host **shop.example.com**, Context **/shop**, and Wrapper **OrderServlet**.
5. **Pipeline:** Engine, Host, Context, and Wrapper pipelines run configured Valves in turn.
6. **Filter:** Authentication Filter reads the session or token; Authorization Filter checks order access permissions; Logging Filter records the request ID.
7. **Servlet:** **OrderServlet** reads path info **/orders/42**, calls the business layer, and builds a JSON response.
8. **Returning result:** Filters run post-processing, Valves finish, adapter passes response to Coyote, and Connector writes status/headers/body back to the client.

The table below helps isolate faults if the same request fails:

| Symptom | Component to Check First |
|---|---|
| Cannot open TCP connection | Listener, port, firewall, Endpoint, and Connector |
| TLS handshake fails | TLS config on Connector, certificates, and SNI |
| HTTP 400 from invalid request | Coyote protocol parser and header/request limits |
| Unexpected Host selected | Host/Alias, `defaultHost`, Host header, and reverse proxy |
| 404 despite running application | Context path, deployment name, and servlet mapping |
| Request stops before Servlet | Valves, Filters, authentication/authorization |
| Servlet fails to initialize | Wrapper, class loading, and application startup errors |
| Session not found | Cookies, Context Manager, session timeout, and application |
| 500 Response | Exception in Filter/Servlet, error page, and application logs |
| Slow response despite low CPU | Thread pool, database pool, downstream calls, and async tasks |

## 11. How to Observe the Request Path

No single log captures the entire graph. Combine logs at the boundaries:

- **Access log via AccessLogValve:** logs method, URI, status, processing time, and client info as configured.
- **Application log:** logs request ID, relevant user/context, servlet/controller, and business errors.
- **Metrics:** track active threads, current/max connections, request count, error rate, latency, and pool usage.
- **Thread dump:** helpful when suspecting blocked threads, deadlocks, or worker exhaustion.
- **Network/TLS diagnostics:** check listeners, handshakes, proxies, and protocols when requests never reach the application.

A request ID should be generated or accepted at a trusted boundary, propagated through Filters and downstream calls, and appear in logs. When using a reverse proxy, define clearly which request ID header is trusted and prevent clients from arbitrarily spoofing trace identities.

When investigating, trace from outside in: connection and protocol, adapter and mapping, pipeline, filters, servlet, dependencies, and then back out through the response. This pinpoints which boundary stopped the request.

## 12. Remembering the Graph and the Path

Tomcat's architecture can be remembered via two chains:

**Configuration tree:**

**Server → Service → Engine → Host → Context → Wrapper**

Connector is grouped with Engine by Service; Connector is the Service's network entry point.

**Request path:**

**Connector/Coyote → CoyoteAdapter → Mapper → Engine/Host/Context/Wrapper Pipelines → Filter Chain → Servlet → Response**

- If an error occurs before a request enters Catalina, inspect Connector, protocol handler, Endpoint, and Coyote.
- If a request enters Tomcat yet picks the wrong application or servlet, inspect Mapper, Host, Context, and servlet mappings.
- If a request reaches the container yet is blocked or mishandled, inspect Valves, Filters, Servlet, and dependencies.
- If the application generated a response yet the client receives the wrong output or nothing, inspect commit/buffering, adapter, protocol handler, connections, and reverse proxy.

Mastering both the configuration graph and the bidirectional request path forms the foundation for reading Tomcat configurations, designing logging/monitoring, and isolating production incidents to the exact responsible component.
