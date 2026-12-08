# Distinguishing Tomcat from Apache HTTP Server, Jetty, and Netty

In the **Tomcat Overview** chapter, it is important to distinguish four technologies that frequently appear in Java web architectures: Apache Tomcat, Apache HTTP Server, Eclipse Jetty, and Netty. They can participate together in handling an HTTP request, yet they perform different roles. Tomcat and Jetty provide runtime environments for applications under the Servlet API; Apache HTTP Server is a general-purpose web server that usually sits at the edge; Netty is an asynchronous networking framework for building protocol services.

The most important distinction is **whether the application needs a servlet container, a front-end web server, or a framework to build the network layer directly**. Sharing the name "server" or the ability to accept HTTP is not enough to conclude two products directly replace each other.

## 1. Quick overview of the four technologies

| Technology | Primary role | Runs Servlet/Jakarta Servlet apps? | Common usage |
|---|---|---|---|
| **Apache Tomcat** | HTTP server and servlet container for Java web applications | Yes | Deploying WAR applications, running Spring MVC apps or Servlet API apps |
| **Apache HTTP Server (httpd)** | General-purpose web server, reverse proxy, and TLS termination point | Not directly | Serving static content, routing, and forwarding requests to Tomcat or downstream services |
| **Eclipse Jetty** | HTTP server and servlet container written in Java | Yes | Running Servlet applications, deploying WARs, or embedding a server in Java apps |
| **Netty** | Asynchronous, event-driven networking framework | Not by default | Building specialized HTTP servers, TCP/UDP services, gateways, or custom protocols |

The table describes core roles. A product can add extra features or be integrated with other libraries, but that does not change the architectural layer it was designed to address.

## 2. Apache Tomcat: runtime environment for Servlet applications

Tomcat is a servlet container for Java web applications. It accepts HTTP connections through connectors, passes requests to Servlet handlers, and manages servlet lifecycles and related objects such as request, response, session, filters, and listeners. Tomcat can also serve static content and provides an HTTP connector for direct application access.

When deploying a WAR application, Tomcat loads the application into a web context, creates the execution environment, and maps URLs to matching servlets. Applications can use the Servlet API directly or build on frameworks such as Spring MVC. The framework handles application structure; Tomcat provides the Servlet environment the framework needs.

Several components commonly mentioned in Tomcat's architecture:

- **Catalina** manages the servlet container, engine, host, context, and application lifecycle.
- **Coyote** provides connectors and handles network communication for configured protocols.
- **Jasper** processes JavaServer Pages when the application uses JSP.

Tomcat fits when an application needs a standard Servlet environment, familiar WAR deployment, session management, and integration with the Java web ecosystem. Tomcat is not a full implementation of the entire Jakarta EE platform; check the APIs the application requires before choosing a runtime.

## 3. Apache HTTP Server: web server and reverse proxy

Apache HTTP Server, commonly known as **httpd**, is a general-purpose web server from the Apache Software Foundation. It is used to accept browser connections, serve static files, configure virtual hosts, handle TLS, and forward requests to backend services through modules.

httpd does not provide a servlet container and does not execute the Servlet lifecycle directly. Therefore, dropping a WAR file into httpd's directory will not run a Java web application. If the application requires the Servlet API, a runtime such as Tomcat or Jetty is still needed for that part.

A common deployment pattern places httpd in front of Tomcat:

1. The browser connects to httpd over HTTPS.
2. httpd selects the virtual host and enforces edge policies.
3. A proxy module forwards the request to Tomcat's internal HTTP connector.
4. Tomcat routes the request to the web application and returns a response.
5. httpd forwards the response back to the browser.

This pattern is useful when you want to centralize TLS configuration, serve part of the static content, enforce routing rules, or combine multiple backends. It also adds a network hop and an extra component to configure, monitor, and patch. If Tomcat already satisfies connection, TLS, and operational requirements, a system can allow clients to connect directly to Tomcat.

Example of a minimal HTTP reverse proxy configuration (assuming required proxy modules are loaded):

~~~apache
<VirtualHost *:443>
    ServerName app.example.com

    ProxyPreserveHost On
    ProxyPass        / http://127.0.0.1:8080/
    ProxyPassReverse / http://127.0.0.1:8080/
</VirtualHost>
~~~

This example illustrates forwarding flow and is not a complete HTTPS configuration: real deployments still need certificates, keys, TLS versions, access controls, timeouts, request size limits, and logging policies. Backend access should also be appropriately restricted so users cannot bypass the proxy layer if the architecture requires all requests to go through httpd.

## 4. Eclipse Jetty: a Java servlet container alternative to Tomcat

Jetty is an HTTP server and servlet container written in Java. Architecturally, Jetty is closer to Tomcat than to Apache HTTP Server or Netty: both Jetty and Tomcat can provide the Servlet API to run Java web applications.

Jetty can run standalone or be embedded inside a Java application. Embedding lets the application instantiate the server and configure connectors, contexts, and handlers via code or bundled configuration. Jetty also supports deploying web applications in a standalone server model; exact capabilities depend on the version and enabled modules.

Points that often lead teams to consider Jetty:

- **Modular design:** enable only the components needed, helping tailor the runtime to application needs.
- **Embeddability:** convenient when an application needs to package and control the HTTP server lifecycle within the same process.
- **Servlet ecosystem:** fits applications using the Servlet API, provided the chosen Jetty version matches the API version the application requires.
- **Web protocol integration:** HTTP and WebSocket features can be configured according to modules, versions, and deployment needs.

Tomcat and Jetty should not be distinguished by sweeping claims such as "one is faster" or "one is lighter." Performance and resource consumption depend on version, configuration, libraries, workload patterns, I/O handling, application code, and execution environment. Benchmark on a representative workload if performance is a deciding criterion.

When migrating an application from Tomcat to Jetty, check Servlet/Jakarta Servlet versions, packaging and deployment methods, JSP if used, WebSocket, security configuration, sessions, JNDI, classloaders, logging, and extensions tied specifically to Tomcat. Supporting the same Servlet API does not mean every configuration or runtime-specific behavior is identical.

## 5. Netty: asynchronous networking framework

Netty is an event-driven networking framework for Java. It provides abstractions for managing connections, byte buffers, processing pipelines, and event-loop-based asynchronous I/O. Developers can build servers or clients for TCP, UDP, HTTP, and custom protocols.

Netty is not a servlet container. A typical Netty application does not automatically have `ServletContext`, `HttpServletRequest`, `HttpServletResponse`, WAR deployment, or Servlet lifecycles. To expose an HTTP endpoint with Netty, developers must build an HTTP processing pipeline or use a higher-level framework designed on top of Netty.

For example, a Netty pipeline might consist of these steps:

1. Decode incoming bytes into protocol messages.
2. Process messages through handlers in the pipeline.
3. Invoke business logic or forward to another service.
4. Encode the result into bytes and write it asynchronously back to the connection.

Netty fits when a system needs fine-grained control over I/O flows, high concurrency across connections, or custom gateways, proxies, messaging services, or protocols. In return, the development team must explicitly decide many concerns a servlet container typically provides out of the box, such as routing, request-scoped management, web sessions, filter/interceptor integration, endpoint security, and deployment conventions.

A Spring WebFlux application can use Reactor Netty as its network runtime. In that case, distinguish the web framework, network runtime, and Servlet API: a reactive application running on Netty does not thereby become a Servlet application running on Tomcat.

## 6. Comparison by architectural layer

| Criterion | Tomcat | Apache HTTP Server | Jetty | Netty |
|---|---|---|---|---|
| Primary layer | Servlet container | Web server / reverse proxy | Servlet container / HTTP server | Network framework |
| Core implementation language | Java | C | Java | Java |
| Accepts HTTP | Yes, via connector | Yes | Yes | Can be built via pipeline/handlers |
| Servlet API | Yes | No | Yes | Not by default |
| Runs WARs | Yes | No | Yes, depending on config and modules | Not via servlet container mechanism |
| Manages Servlet lifecycle | Yes | No | Yes | No |
| Serves static files | Yes | Yes, a common function | Configurable | Implemented by application/handlers |
| Reverse proxy | Can participate in proxy setups via config or add-ons; not its most common role | A common role | Can be built via appropriate modules/handlers | Can be programmed as a proxy |
| Embeddable in Java apps | Embeddable | Not a Java embedding model | A common strength | A framework embedded in Java apps |
| Abstraction level | High for Servlet applications | High for web servers and proxies | High for Servlet/HTTP applications | Lower; fine-grained network pipeline control |

Do not read a "Yes" column as a guarantee that every feature is enabled by default. Actual behavior still depends on version, modules, connectors, libraries, and deployment configuration.

## 7. Common deployment patterns

### 7.1. Client connects directly to Tomcat

~~~mermaid
flowchart LR
    C[Browser / API client] -->|HTTP or HTTPS| T[Tomcat connector]
    T --> A[Java web application]
~~~

This pattern is simple, has few components, and suits small systems or environments where Tomcat can directly handle network requirements. Configure connectors, TLS, connection limits, logging, and access exposure appropriately for the deployment environment.

### 7.2. Apache HTTP Server in front of Tomcat

~~~mermaid
flowchart LR
    C[Browser / API client] -->|HTTPS| H[Apache HTTP Server]
    H -->|HTTP reverse proxy| T[Tomcat]
    T --> A[Java web application]
~~~

httpd handles connections at the edge and forwards requests to Tomcat. This helps when an organization wants to centralize TLS, virtual hosts, access policies, static content, or routing in one shared web server. Synchronize timeouts, headers, request limits, and log correlation across the two layers.

### 7.3. Servlet application running on Jetty

~~~mermaid
flowchart LR
    C[Browser / API client] --> J[Jetty connector]
    J --> S[Servlet container]
    S --> A[Java web application]
~~~

Jetty plays a role similar to Tomcat in this flow. Choosing between the two runtimes depends on API compatibility, deployment approach, embedding needs, required modules, operational experience, and application test results.

### 7.4. Network service built with Netty

~~~mermaid
flowchart LR
    C[Client] --> N[Netty event loop]
    N --> P[Channel pipeline]
    P --> H[Application handlers]
    H --> D[Database / downstream services]
~~~

Netty provides the I/O foundation and pipeline; protocol handling and business logic belong to the application or framework built on Netty. This approach suits specialized services, though resource management, backpressure, timeouts, error handling, and observability must be explicitly designed.

## 8. Choosing technology by requirement

| Need | Usually appropriate choice | Reason |
|---|---|---|
| Running Java web apps using Servlet API and WARs | Tomcat or Jetty | Both provide a servlet container |
| Needing a general web server for static files, virtual hosts, and reverse proxying | Apache HTTP Server | Designed for general-purpose web server roles |
| Wanting to embed a servlet container in a Java app | Jetty or embedded Tomcat | Lets the application process control the server; evaluate operational model |
| Building a gateway or TCP/UDP/custom protocol service | Netty | Provides network-layer pipelines and asynchronous I/O |
| Traditional Spring MVC application | Tomcat or Jetty | Application runs on the Servlet API |
| Spring WebFlux application using Reactor Netty | Netty via Reactor Netty | Network runtime serving reactive model, not a Servlet container |
| Wanting a proxy layer in front of multiple Java apps | Apache HTTP Server or another suitable reverse proxy | Separates request reception from application runtimes |

Before choosing, answer these questions:

1. Does the application depend on the Servlet API, JSP, WAR packaging, or libraries requiring a specific servlet container?
2. Is a standalone edge web server needed for static files, TLS termination, virtual hosts, or reverse proxying?
3. Should the application run standalone or embed the HTTP server inside the Java process?
4. Does the team need direct control over event loops, channels, and network pipelines?
5. Is the runtime version compatible with Java, Servlet/Jakarta Servlet, frameworks, and application libraries?
6. Who is responsible for security updates, TLS configuration, certificate management, logs, metrics, tracing, and troubleshooting for each component?

## 9. Common misconceptions

**"Apache Tomcat and Apache HTTP Server are the same product."** Both belong to the Apache ecosystem, yet they have different goals. Tomcat runs Servlet applications; httpd is a general-purpose web server. They can work together in one architecture.

**"Apache HTTP Server can run WAR files because it is a web server."** Accepting and serving HTTP does not mean executing Servlets. A WAR requires a servlet container such as Tomcat or Jetty.

**"Jetty is only an embedded library, whereas Tomcat is a server."** Jetty can run standalone and deploy web applications; embedding is simply an important usage option for Jetty.

**"Netty is a servlet container that is faster than Tomcat."** Netty and Tomcat sit at different abstraction layers. Netty is a networking framework; Tomcat provides a Servlet environment. Any comparison must define the exact same workload and application functionality.

**"Putting Apache HTTP Server in front of Tomcat always makes a system better."** Adding a proxy can solve TLS, routing, or edge-policy needs, but it also adds components, latency, and operational work. Add it only when the architecture has a clear need.

**"Anything supporting HTTP can replace anything else."** HTTP is only the transport protocol. Running Servlets, deploying WARs, managing sessions, routing, handling I/O, and operating applications are distinct capabilities.

## 10. Architectural takeaway in Java web systems

Keep the layered relationship in mind:

- **Tomcat and Jetty** are two servlet container choices for running Java web applications built on the Servlet API.
- **Apache HTTP Server** typically sits at the web server or reverse proxy layer and can forward requests to Tomcat or Jetty.
- **Netty** provides an asynchronous I/O foundation for building network services; the application defines the pipeline and protocol handling itself.

When reading an architecture diagram, identify which component accepts client connections, which executes Servlets, and which implements low-level protocol logic. Separating those three responsibilities helps choose the right runtime, avoid duplicating functionality, and narrow down incidents faster.
