# What is Apache Tomcat and its role in Java web applications

## 1. Learning objectives

After this lesson, you will be able to:

- Explain what Apache Tomcat is, what work Tomcat handles in a Java web application, and how Tomcat differs from a web server or a full application server.
- Describe the path of an HTTP request through the Connector and the components inside Catalina.
- Understand the Servlet lifecycle, how Tomcat deploys a WAR application, how classloader isolation works, and how HTTP sessions are managed.
- Recognize common configuration points when connecting to a database, enabling TLS, logging, monitoring, and troubleshooting.

## 2. What is Apache Tomcat?

**Apache Tomcat** is open-source software from the Apache Software Foundation that provides a runtime environment for Java web applications based on the Servlet specifications and related web technologies. Tomcat receives requests from clients, creates request and response objects according to the Servlet API, invokes application code, and then sends the HTTP result back to the client.

A Java web application typically contains components such as Servlets, Filters, Listeners, JSP pages, static resources, and dependent libraries. Tomcat provides the runtime to load those components, manage their lifecycle, and connect them to the HTTP protocol.

Tomcat is commonly referred to as a **servlet container** or **web container**. The word "container" here denotes the environment that manages web applications: the container creates and manages Servlets, applies URL mapping configurations, invokes Filters, manages sessions, and provides the services defined by the Servlet API.

Tomcat also has an HTTP Connector, so it can receive HTTP requests directly and serve static resources. In production systems, it typically sits behind a reverse proxy or load balancer such as Apache HTTP Server, Nginx, or a load-balancing appliance. The front layer can handle TLS termination, load balancing, caching, or routing; Tomcat focuses on running the Java application.

### 2.1. What does Tomcat provide?

Depending on the Tomcat version, the feature set typically includes:

| Component or specification | Role |
|---|---|
| Servlet | Model for processing HTTP requests and responses in Java web applications |
| Jakarta Server Pages (JSP) | Compiles and executes JSP pages into Servlets |
| Expression Language (EL) | Accesses data and evaluates expressions in web pages |
| WebSocket | Maintains bidirectional connections between client and server |
| HTTP Connector | Accepts HTTP/HTTPS connections and passes requests into the container |
| JNDI and Resource | Provides a way to look up resources such as a DataSource |
| Session Manager | Creates, stores, expires, and manages HTTP sessions |

The Tomcat version determines which specification versions it implements. When choosing Tomcat, you need to match the Servlet/Jakarta Servlet version with the application's frameworks and libraries. An important compatibility point is the API namespace: Tomcat 9 belongs to the generation that uses the **javax.servlet** package, while Tomcat 10 onward uses **jakarta.servlet**. An application compiled for the old namespace typically needs to be converted or recompiled before running on the new generation.

### 2.2. What is Tomcat not?

Tomcat is not a full Jakarta EE application server. It focuses on web technologies such as Servlet, JSP, and WebSocket; it does not provide the full set of enterprise services such as an EJB container or a complete implementation of all Jakarta EE specifications. If an application requires those services, you need to choose an appropriate application server or add the corresponding components.

Tomcat also does not replace the JVM. The JVM executes Java bytecode; Tomcat runs inside the JVM and provides the web environment for applications. A single Tomcat process can run multiple web applications, but the applications still share process resources such as CPU, heap memory, and part of the JVM configuration.

## 3. Where does Tomcat sit in a Java web application architecture?

A common deployment flow looks like this:

~~~mermaid
flowchart LR
    C[Browser or API client] --> P[Reverse proxy / Load balancer]
    P --> T[Tomcat Connector]
    T --> A[Java web application]
    A --> D[(Database or other services)]
    A --> T
    T --> P
    P --> C
~~~

In this model:

- **Client** sends an HTTP request, such as opening a web page or calling a REST API.
- **Reverse proxy/load balancer** can route requests to one of several Tomcat nodes, terminate TLS, and enforce network policies.
- **Tomcat** receives the protocol traffic, maps the request to a web application, and dispatches to the Servlet.
- **Java application** executes business logic and may call a database or external services.
- **Response** travels back through the layers to return to the client.

Tomcat can run standalone without a reverse proxy. However, in production deployments, placing a proxy layer in front typically makes it easier to manage certificates, rate limiting, and load distribution centrally. If the proxy forwards host, scheme, or client address information, Tomcat must be configured to trust only proxies within a defined network boundary.

### 3.1. Tomcat and traditional web servers

Apache HTTP Server or Nginx is commonly used to serve static content, act as a reverse proxy, and handle edge connections. Tomcat can serve static files, but its strength is running Java code according to the Servlet model.

The two types of servers can be combined:

| Need | Typically handled by |
|---|---|
| Running Servlets, Filters, JSP, and WebSocket | Tomcat |
| TLS termination at the edge | Reverse proxy or Tomcat |
| Load balancing across multiple instances | Load balancer or reverse proxy |
| Processing Java business logic | Application running inside Tomcat |
| Persistent data storage | Database or external storage system |

This is a common division of responsibilities, not a strict restriction. A small system can still let Tomcat accept connections directly.

## 4. Internal architecture of Tomcat

Tomcat has two architectural parts that are frequently mentioned:

- **Coyote** handles connection protocols, especially HTTP. The Connector accepts connections and passes parsed requests into the container.
- **Catalina** is the servlet container. It manages application structure, URL mapping, component lifecycles, and Servlet invocation.

### 4.1. Structure of Server, Service, Engine, Host, Context, and Wrapper

Catalina's container objects are organized in a tree:

~~~mermaid
flowchart TD
    S[Server] --> SV[Service]
    SV --> C1[Connector HTTP]
    SV --> C2[Connector HTTPS]
    SV --> E[Engine]
    E --> H1[Host: example.com]
    E --> H2[Host: api.example.com]
    H1 --> CT1[Context: /shop]
    H1 --> CT2[Context: /admin]
    CT1 --> W1[Wrapper: Servlet A]
    CT1 --> W2[Wrapper: Servlet B]
~~~

| Component | Responsibility |
|---|---|
| Server | Root object representing a Tomcat server within the process |
| Service | Groups one or more Connectors with one Engine |
| Connector | Listens on a port, accepts connections, and handles the protocol |
| Engine | Receives requests from Connectors and selects the matching Host |
| Host | Represents a virtual host, typically tied to a domain name |
| Context | Represents a web application, typically corresponding to a context path |
| Wrapper | Manages a specific Servlet inside an application |

For example, a single Tomcat instance can receive requests for shop.example.com and api.example.com. The Engine selects the Host based on the request's host information; the Host selects the Context based on the application path; the Context then maps the URL to the appropriate Servlet.

### 4.2. Connector and request processing flow

The Connector is the boundary between the network protocol and the servlet container. The Connector configures the port, protocol, I/O handling mechanism, timeouts, and connection limits. For HTTP/1.1, Tomcat typically uses the NIO Connector to handle sockets with non-blocking I/O.

Example of a simple HTTP Connector configuration in the `conf/server.xml` file:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

This is an illustrative example, not a universal production configuration for all systems. Port, timeout, request limit, and I/O mechanism values need to be chosen according to the environment, Tomcat version, and load characteristics.

A request typically goes through the following steps:

1. The client opens a TCP connection to the Connector's address and port.
2. The Connector reads protocol data and parses the HTTP request line, headers, and body.
3. The Engine selects the Host, and then the Host selects the Context based on the host name and context path.
4. The Context applies security, authentication, and URL mapping configurations.
5. Tomcat builds the Filter chain according to the mappings; Filters can check permissions, log, handle encoding, or add headers.
6. The Wrapper selects the target Servlet. If the Servlet has not been initialized yet, the container initializes it before serving the request.
7. The Servlet processes the request and writes the response.
8. The response is committed, the status code and headers are sent back to the client, and resources attached to the request are released.

~~~mermaid
sequenceDiagram
    participant Client
    participant Connector
    participant Catalina
    participant Filter
    participant Servlet
    participant Service as Database / Service
    Client->>Connector: HTTP request
    Connector->>Catalina: Parsed request
    Catalina->>Filter: Match URL and run chain
    Filter->>Servlet: Continue chain
    Servlet->>Service: Execute business operation
    Service-->>Servlet: Return data
    Servlet-->>Filter: HTTP response
    Filter-->>Catalina: Final response
    Catalina-->>Connector: Response
    Connector-->>Client: HTTP response
~~~

A Filter can terminate a request early, such as returning 401 when the user is not authenticated. Therefore, not every request reaches the final Servlet.

## 5. Servlet lifecycle and concurrency

Servlets have a lifecycle managed by the container:

1. **Loading and instantiation:** Tomcat loads the class and creates a Servlet instance when needed or according to the `load-on-startup` configuration.
2. **Initialization:** Tomcat calls `init()` once for the instance so the application can prepare resources.
3. **Request processing:** For each matching request, the container calls `service()`. For `HttpServlet`, this method dispatches to `doGet()`, `doPost()`, `doPut()`, `doDelete()`, and the corresponding HTTP methods.
4. **Destruction:** When the application stops or the Servlet is removed from the container, Tomcat calls `destroy()` so the application can release resources.

An important point is that a single Servlet instance typically serves multiple concurrent requests across multiple threads. Therefore, per-request data should not be stored in fields that can be modified simultaneously by multiple threads. Temporary data should be placed in method-local variables; shared data must have proper synchronization or thread-safe mechanisms.

Minimal Servlet example:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/hello")
public class HelloServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Hello from Tomcat");
    }
}
~~~

The example above uses the `jakarta.servlet` namespace, suitable for Tomcat generations that use Jakarta Servlet. For applications targeting the older API generation, the corresponding imports and libraries may use `javax.servlet`.

## 6. Deploying web applications

### 6.1. WAR and web application structure

Java web applications are commonly packaged as a WAR (Web Application Archive) file. A WAR typically has the following structure:

~~~text
shop.war
├── index.jsp
├── assets/
│   ├── app.css
│   └── app.js
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/...
    └── lib/
        ├── application-library.jar
        └── ...
~~~

- `WEB-INF/classes` contains the application's classes and resources.
- `WEB-INF/lib` contains the application's own JAR libraries.
- `WEB-INF/web.xml` is the deployment descriptor; applications can also use annotations to declare Servlets, Filters, and Listeners.
- Contents inside `WEB-INF` cannot be accessed directly as public resources via URL.

Tomcat typically deploys WARs in the application directory, such as `webapps`. With appropriate auto-deployment configuration, Tomcat can automatically detect WAR files or application directories at startup or while watching the deployment directory. Actual deployment practices need to be controlled to avoid unintended overwrites or automatic deployments.

### 6.2. Context path

The WAR filename usually determines the default context path. For example, `shop.war` is typically accessed under `/shop`; `ROOT.war` is deployed at the root context `/`. The context path is part of the URL and must match the reverse proxy configuration, callback URLs, cookie paths, and application configuration.

Application configuration information can be placed in the deployment descriptor, a Context file, or server configuration depending on needs. Environment-specific information such as database passwords should not be embedded in the WAR if the same artifact is deployed across multiple environments.

### 6.3. HOME and BASE configuration

Tomcat distinguishes between:

- `CATALINA_HOME`: the installation directory containing Tomcat binaries and libraries.
- `CATALINA_BASE`: the configuration and runtime data directory of a specific instance, typically containing `conf`, `logs`, `webapps`, `temp`, and `work`.

A single installation can be shared by multiple instances if each instance has its own `CATALINA_BASE`. This organization separates configurations, logs, and applications between instances, though ports, JVM resources, and access permissions still need to be managed individually.

## 7. Classloaders and boundaries between applications

Tomcat uses classloaders to load classes for the platform, the container, and each web application. Each web application has its own classloader, allowing applications to use different library versions in many cases without direct conflicts.

Common library locations:

| Location | Scope of use |
|---|---|
| Java platform libraries | Provided by the JVM |
| `CATALINA_HOME/lib` or equivalent shared libraries | Shared across the Tomcat instance |
| `WEB-INF/classes` | Classes specific to one web application |
| `WEB-INF/lib` | JARs specific to one web application |

The web application classloader has specific class-loading rules; certain classes belonging to the Java platform and container APIs must be resolved from the parent classloader to ensure the application uses the exact API provided by the container. Therefore, you should not package a copy of the Servlet API inside `WEB-INF/lib`.

A confusing error can occur when two classes have the same fully qualified name but are loaded by two different classloaders: the JVM treats them as two distinct types. This often leads to `ClassCastException`, `LinkageError`, or class-loading errors when a library is placed simultaneously in both the shared directory and the application's own library directory.

During redeployment, the old classloader needs to be garbage-collected. Application-created threads, `ThreadLocal` variables, globally registered JDBC drivers, timers, or static references holding application classes can prevent the classloader from being released and cause memory leaks across repeated redeployments. Applications need to stop background tasks and release resources in the appropriate lifecycle hooks.

## 8. HTTP sessions and user state

HTTP is a stateless protocol between requests. When an application needs to remember a logged-in user or retain data for a working session, it typically uses `HttpSession`.

Basic flow:

1. The application calls `request.getSession()` to retrieve or create a session.
2. Tomcat assigns a session ID and usually sends it to the client via the `JSESSIONID` cookie.
3. The browser sends the cookie back on subsequent requests.
4. Tomcat uses the session ID to look up the corresponding session data.
5. The session expires according to its timeout or is explicitly invalidated by the application.

By common default, sessions are stored in the memory of the Tomcat instance. If a system has multiple nodes, you need to design how routing and session storage work: sticky sessions can keep a user on the same node; replication mechanisms or an external session store can support switching nodes. Each option carries different operational overhead and latency.

Security considerations:

- Enable the `Secure` attribute on cookies when the application is accessed only over HTTPS.
- Use `HttpOnly` so client-side JavaScript cannot read the session cookie directly.
- Choose a `SameSite` policy suited to login flows and external integrations.
- Rotate the session ID after authentication or privilege changes to reduce session fixation risk.
- Do not write session IDs, tokens, or sensitive data into logs.
- Set appropriate timeouts and invalidate the session when the user logs out.

## 9. Connecting to resources via JNDI

Applications often need to connect to a database. Instead of having each application create connections with hard-coded connection details, Tomcat can provide a `DataSource` via JNDI.

The application looks up the resource by a logical name, usually under `java:comp/env`, for example `java:comp/env/jdbc/ShopDB`. The actual configuration can declare a `Resource` at the Context scope or declare a shared resource and link it into the Context using `ResourceLink`.

This model separates connection configuration from business code and allows the container to manage the connection pool. When configuring the pool, pay attention to connection limits, wait time to acquire a connection, validation of broken connections, and proper connection closing when returning to the pool. The maximum number of connections must align with the database's limits and the number of application instances.

Database credentials must be managed as deployment environment secrets. Restrict database privileges to what the application needs and avoid putting passwords into repositories or release artifacts.

## 10. TLS, logging, and monitoring

### 10.1. TLS/HTTPS

Tomcat can terminate TLS directly using an HTTPS Connector with an appropriate certificate/keystore configuration. In architectures with a reverse proxy, TLS is typically terminated at the proxy; the connection from the proxy to Tomcat can use a private internal network or continue using TLS depending on security requirements.

When running behind a proxy, the application may need to know that the original scheme is HTTPS, the public host, and the client's address. Tomcat can be configured to process forwarded headers or use a mechanism such as `RemoteIpValve`. Trust these headers only from trusted proxies; accepting them directly from arbitrary clients allows host and IP address spoofing.

### 10.2. Logging

Tomcat integrates a logging mechanism based on JULI. Common logs reside in the `logs` directory and, depending on configuration, may include Catalina logs, Host logs, and access logs. Access logs record request details such as timestamp, method, URI, HTTP status, and duration.

When operating:

- Choose an appropriate log level; avoid leaving debug enabled for extended periods in production without assessing impact.
- Configure log rotation and retention periods to prevent disk exhaustion.
- Synchronize clocks across nodes to correlate events.
- Do not log passwords, access tokens, cookies, or unnecessary personal data.
- Use a request ID or trace ID to correlate logs across the proxy, Tomcat, and downstream services.

### 10.3. Monitoring

JMX can expose information about Connectors, thread pools, sessions, and runtime components. In addition, the system should monitor the JVM and application:

| Metric group | Signals to observe |
|---|---|
| Connector and thread pool | Busy thread count, connection count, queue depth, and wait time |
| HTTP | Traffic volume, latency, 4xx/5xx rates, and response size |
| JVM | Heap, non-heap, garbage collection, threads, and class loading |
| Session | Active session count, lifetime, and creation rate |
| Database pool | Active connections, waiting connections, timeouts, and connection errors |
| Host | CPU, memory, file descriptors, network, and disk space |

Do not look only at CPU or heap to conclude that Tomcat is healthy. For example, CPU may be low while requests are still slow because threads are blocked waiting for the database or because the connection pool is exhausted.

## 11. Performance and resource limits

Tomcat's performance depends simultaneously on the Connector, thread pool, application, JVM, database, and external services. Increasing `maxThreads` does not automatically make the system faster: if the database can handle only a fixed number of connections, adding threads may cause more requests to wait on the database concurrently and increase latency.

Parameters to understand before tuning:

- `maxThreads`: limits the number of concurrent request-processing threads for the Connector or associated Executor.
- `maxConnections`: limits the number of connections the Connector can manage at one time.
- `acceptCount`: length of the queue for incoming connections waiting when processing limits are reached.
- `connectionTimeout` and `keepAliveTimeout`: wait timeouts at various stages of a connection.
- Request/header size limits and parameter count limits: help control resource usage when receiving data from clients.

There is no single optimal set of values for every application. You should measure real load, identify bottlenecks, change one group of parameters at a time, and compare latency, throughput, error rate, and resource utilization. You also need to check database connection pool limits and proxy timeouts to avoid conflicting configurations across layers.

## 12. Common troubleshooting

| Symptom | Possible causes | Investigation direction |
|---|---|---|
| Tomcat fails to start | Port already in use by another process, malformed XML configuration, missing permissions, or JVM error | Inspect startup logs, check the port and configuration file mentioned in the logs |
| 404 Not Found | Wrong context path, application not deployed, URL mapping mismatch | Check WAR filename, deployment status, context path, and Servlet mapping |
| 500 Internal Server Error | Exception in the application, configuration error, or dependency issue | Correlate access log with application log and stack trace at the same timestamp |
| `ClassNotFoundException` or `NoClassDefFoundError` | Missing JAR, wrong library version, or `javax`/`jakarta` mismatch | Check dependencies in the WAR, classloaders, and API version |
| `ClassCastException` despite identical class names | Class loaded by different classloaders | Check for duplicate JARs between shared libraries and `WEB-INF/lib` |
| 503 or request timeout | Thread pool, queue, database pool, or downstream service overloaded | Check busy threads, queued requests, database pool, and timeouts at each layer |
| Continuously growing heap or `OutOfMemoryError` | Object leak, oversized sessions, unbounded cache, or load exceeding capacity | Analyze heap dump, GC logs, and session/object counts |
| Memory grows across multiple redeployments | Background threads or static references holding onto the old classloader | Check lifecycle hooks, `ThreadLocal`, timers, drivers, and unclosed resources |

Investigation should start with the timestamp of the error and the specific request. Correlate access logs, application logs, and Tomcat and JVM metrics; then inspect dependencies or thread/heap dumps when supported by evidence. Avoid changing multiple parameters at once because it makes it hard to tell which change affected the outcome.

## 13. Combined example: a request to the Shop application

Suppose the application is packaged as `shop.war` and deployed on Tomcat. A client calls:

~~~http
GET /shop/hello HTTP/1.1
Host: shop.example.com
Accept: text/plain
~~~

Tomcat receives the request at the Connector. The Engine selects the Host `shop.example.com`; the Host selects the Context `/shop`; the Context finds the Servlet mapped to `/hello`. The Filter chain may check authentication or record a trace ID. Then the Servlet processes the request, invokes business services if needed, builds the response, and returns it to the Connector. The Connector encodes the response according to the HTTP protocol and sends it back to the client.

If the Servlet needs to access a database, it can look up a `DataSource` via JNDI. If it needs to maintain login state, the application uses `HttpSession`; Tomcat sends the session ID via a cookie to identify the session on the next request. Throughout this process, Tomcat manages the Servlet lifecycle and container resources; the application is responsible for executing business logic and releasing resources it creates itself.

## 14. Operational readiness checklist for Tomcat

- Choose a Tomcat version compatible with the Java and Servlet/Jakarta Servlet versions used by the application.
- Package and deploy the WAR properly, verifying context path and dependencies.
- Separate configuration by environment; manage secrets outside the artifact.
- Run Tomcat under an OS account with the minimum required privileges.
- Open only the necessary ports; restrict access to Manager, Host Manager, and administrative ports.
- Configure TLS at the right layer, and protect forwarded headers and session cookies.
- Set up log rotation, and monitor the JVM, Connectors, sessions, and connection pools.
- Run load tests and dependency-failure tests before finalizing thread, connection, and timeout limits.
- Have procedures for configuration backup, new version deployment, rollback, and post-deployment health checks.

## 15. Conclusion

Apache Tomcat provides a runtime for running Java web applications under the Servlet model. The Connector handles the HTTP protocol, Catalina routes requests through Engine, Host, Context, and Wrapper, and manages the Servlet lifecycle and web services such as sessions, resources, and JNDI. Understanding the boundaries between Tomcat, the JVM, the application, and the surrounding infrastructure layers is the foundation for deploying, configuring, monitoring, and troubleshooting a stable Java web system.

In real-world operations, treat Tomcat as one component along the entire request path. Latency or errors may originate from the proxy, Connector, thread pool, application code, database, or JVM; therefore, combine logs and metrics across layers to locate the true bottleneck.
