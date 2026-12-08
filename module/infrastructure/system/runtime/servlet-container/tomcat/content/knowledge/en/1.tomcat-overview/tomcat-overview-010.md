# Core terminology and Tomcat learning roadmap

Apache Tomcat is an open-source servlet container used to run Java web applications based on Servlet standards and related web technologies. Operating Tomcat well requires understanding how an HTTP request passes through connectors and containers, and how Tomcat loads applications, manages servlets, classloaders, sessions, and shared resources. These concepts also form the foundation for configuring TLS, logging, performance monitoring, and production troubleshooting.

This lesson situates Tomcat within a Java web application architecture, explains common terms found in configurations and logs, and proposes a hands-on roadmap from a simple WAR application to operating real-world systems.

## 1. Where does Tomcat sit in Java web architecture?

### 1.1. Distinguishing web server, servlet container, and application server

These terms are related but not synonymous:

| Component | Primary responsibility | Examples or scope |
|---|---|---|
| **Web server** | Accepts HTTP connections, serves static content, and can act as a reverse proxy or forward requests | Apache HTTP Server, Nginx |
| **Servlet container** | Manages servlet lifecycles, maps URLs, creates request/response objects, runs filters and listeners under Servlet standards | Apache Tomcat |
| **Application server** | Provides a broader execution environment, often including Jakarta EE services such as transactions, messaging, or EJB | Full Jakarta EE application servers |

Tomcat is a servlet container. It can accept HTTP directly, serve static files, and run Java web applications, so small deployments may need only Tomcat. In larger systems, Tomcat typically sits behind a reverse proxy or load balancer to handle edge TLS termination, load balancing, rate limiting, and network policies.

Tomcat is not a full Jakarta EE application server. An application requiring EJB or enterprise services not provided out of the box by Tomcat needs another platform or explicit service additions. Conversely, Servlet, JSP, Jakarta WebSocket, and many Spring applications can run on Tomcat.

Two deployment approaches are common:

- **Standalone Tomcat:** install Tomcat as a separate process, then deploy WARs onto that instance.
- **Embedded Tomcat:** the application starts and manages Tomcat inside the application's own Java process, commonly seen in Spring Boot applications.

When reading operational documentation, clarify whether you are working with standalone or embedded Tomcat. Configuration management, process lifecycles, and deployment differ between them.

### 1.2. Core architectural layers

In Tomcat configuration, the container hierarchy is typically represented as a tree:

~~~text
Server
└── Service
    ├── Connector (one or more)
    └── Engine
        └── Host
            └── Context (each web application)
                └── Wrapper (each servlet)
~~~

Meaning of each layer:

- **Server:** root object representing the entire Tomcat instance. It manages Services and instance startup/shutdown lifecycles.
- **Service:** groups one or more Connectors with one Engine. Connectors accept requests and pass them to that Service's Engine.
- **Connector:** entry point accepting client connections. Connectors configure ports, protocols, TLS, and connection limits.
- **Engine:** top-level container processing requests passed from Connectors. The Engine selects the matching Host from request details.
- **Host:** represents a virtual host, typically tied to a DNS hostname such as **app.example.com**.
- **Context:** represents a deployed web application. A Context has its own context path, configuration, classloader, and session manager.
- **Wrapper:** container representing a specific servlet within an application.

A Service has one Engine and can have multiple Connectors. For example, the same application can be accessed through an internal HTTP connector and an HTTPS connector, depending on deployment design.

### 1.3. Catalina, Coyote, and Jasper

These three names appear regularly in documentation and logs:

| Name | Role |
|---|---|
| **Catalina** | Tomcat's servlet container implementation; manages the tree of Server, Service, Engine, Host, Context, and Wrapper |
| **Coyote** | Connector and protocol-handling framework; accepts connections, handles HTTP/AJP, and passes requests into the container |
| **Jasper** | JSP processor; translates JSP into Java code, compiles it, and executes the generated servlet |

To remember: Coyote handles the protocol layer, Catalina manages containers, and Jasper handles JSPs. This distinction helps when locating root causes in logs.

### 1.4. Processing flow of an HTTP request

The diagram below outlines the general flow. Valves can be attached at multiple container levels, while filters belong to the web application's processing chain.

~~~mermaid
flowchart TD
    A["Client / Browser"] --> B["Connector - Coyote"]
    B --> C["Service"]
    C --> D["Engine - Catalina"]
    D --> E["Select Host"]
    E --> F["Select Context"]
    F --> G["Pipeline and Valves"]
    G --> H["Map Wrapper / Servlet"]
    H --> I["Filter chain"]
    I --> J["Servlet processes request"]
    J --> K["HTTP response"]
~~~

Key steps:

1. The client opens a connection to the Connector's address and port. With HTTPS, the TLS handshake occurs according to the Connector or front proxy configuration.
2. The Connector reads protocol data, parses HTTP, and creates internal request/response objects.
3. The Engine selects the Host based on host details in the request.
4. The Host selects the Context by context path, and then the container maps the URL to the Wrapper corresponding to the servlet.
5. The container pipeline runs Valves configured at relevant levels. The application continues running the Filter chain before invoking the servlet.
6. The servlet processes the request and writes data to the response. The response flows back out to the Connector and is sent to the client.

Mapping can become more complex when applications use forward, include, async processing, or reverse proxies. When debugging, identify which layer stopped the request: connection, virtual host, context, servlet mapping, filter, or application logic.

## 2. Terms to recognize when reading configurations and logs

| Term | Practical meaning |
|---|---|
| **Connector** | Configuration of port and protocol accepting connections; e.g., HTTP/1.1, HTTPS, or AJP |
| **Protocol handler** | Component implementing the protocol behind a Connector; e.g., HTTP NIO |
| **Engine** | Container selecting the Host and coordinating top-level request processing |
| **Host** | Virtual host, typically matching a domain name |
| **Context** | A deployed web application |
| **Context path** | URL prefix of an application; e.g., an application with path **/orders** |
| **Wrapper** | Container representing a single servlet |
| **Servlet mapping** | Rule mapping URL patterns to a servlet |
| **Filter** | Component wrapping request/response to handle auth, logging, CORS, or data transformation |
| **Listener** | Component receiving lifecycle events for application, request, or session |
| **Pipeline** | Processing chain of a container inside Tomcat |
| **Valve** | Component intercepting requests at the container level, such as access logging or IP restrictions |
| **Executor** | Thread pool that can be shared across Connectors |
| **Realm** | Authentication and authorization source usable by the container |
| **JMX** | Mechanism for managing and observing MBeans, including many Tomcat metrics |
| **JULI** | Logging system based on Java Util Logging adapted and integrated by Tomcat |

Do not confuse Filters with Valves. Filters belong to the Servlet API and are configured inside a web application; Valves are a Tomcat mechanism operating at the Engine, Host, Context, or Wrapper level depending on configuration. Filters fit portable web logic across servlet containers; Valves fit Tomcat-specific behavior.

## 3. Servlets and the request processing lifecycle

### 3.1. Servlet, Filter, and Listener

- **Servlet** receives requests and generates responses. For HTTP, applications usually use **HttpServlet** and methods such as **doGet**, **doPost**, **doPut**, or **doDelete**.
- **Filter** can inspect or transform requests before the servlet runs, and inspect or augment responses after the servlet returns. Applications commonly use Filters for authentication, logging, encoding, CORS, and correlation IDs.
- **Listener** receives events such as application startup/shutdown, session creation/destruction, or attribute changes in context/session.

A request typically passes through the Filter chain in mapped order before reaching the servlet. If a Filter does not invoke **chain.doFilter**, the request can stop right there. Check this when a URL is correct yet the servlet is never invoked.

### 3.2. Servlet lifecycle

For a servlet instance, the basic lifecycle comprises:

1. **Loading and instantiation:** the container creates an instance when needed or when configuration requests early initialization.
2. **init():** called once by the container after creating the instance so the servlet can prepare resources.
3. **service():** called to handle requests. For **HttpServlet**, this method dispatches to **doGet**, **doPost**, and corresponding HTTP handlers.
4. **destroy():** called by the container when the servlet is removed or the application stops, to release resources.

Critical concurrency point: the container typically reuses the same servlet instance to serve many concurrent requests. Therefore, never store per-request data in mutable instance fields. Data such as current user, request body, or temporary results should reside in local variables or appropriately scoped objects. If a servlet must share state, design synchronization and thread safety carefully.

Minimal servlet example:

~~~java
import java.io.IOException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/health")
public class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("OK");
    }
}
~~~

The example uses the **jakarta.servlet** namespace, suited for Tomcat generations supporting Jakarta Servlet. Applications on Tomcat 9 or earlier typically use the **javax.servlet** namespace; you cannot switch containers while ignoring namespace and Servlet API differences.

### 3.3. Thread pools and asynchronous processing

In standard synchronous processing, Tomcat uses worker threads to run requests. A Connector can use its own thread pool or a declared Executor shared across multiple Connectors. As concurrency rises, busy threads, wait times, and downstream resources such as database pools all affect latency.

The Servlet API also supports asynchronous processing. When an application uses async, a request can release the worker thread while waiting on I/O or asynchronous tasks. Therefore, do not assume every connection holds a worker thread for the connection's entire lifetime. Measure based on the application's actual processing model.

## 4. Web applications, WARs, and deployment

### 4.1. WAR and application structure

A **WAR (Web Application Archive)** is a Java web application deployment package. A WAR typically has this structure:

~~~text
orders.war
├── index.html
├── assets/
└── WEB-INF/
    ├── web.xml
    ├── classes/
    └── lib/
        ├── library-a.jar
        └── library-b.jar
~~~

- Public resources such as HTML, CSS, JavaScript, and images can be served by URL.
- **WEB-INF** cannot be accessed directly by clients.
- **WEB-INF/classes** contains application classes and resources.
- **WEB-INF/lib** contains JAR libraries packaged with the application.
- **WEB-INF/web.xml** is the deployment descriptor; modern applications can declare many components via annotations, while still using **web.xml** when needed.

Tomcat can deploy WARs or unpacked directories (exploded deployment). WARs work well for versioned releases; unpacked directories work well for certain development and controlled deployment workflows.

### 4.2. Context path and docBase

The **Context path** is the leading URL path segment of an application. For example:

- An application with context path **/orders** has base URL **https://example.com/orders**.
- The `ROOT` application has an empty context path and serves directly at **/**.

**docBase** indicates the location of the application's content, which can be a WAR or an unpacked directory. **appBase** is the directory a Host scans for deployed applications. WAR filenames and Context configurations can influence the context path, so when encountering 404 errors check both the URL sent by the client and how Tomcat identifies the application.

### 4.3. Common configurations and directories

| Path or name | Purpose |
|---|---|
| **conf/server.xml** | Configures Server, Service, Connector, Engine, Host, and container components |
| **conf/web.xml** | Container-level default configuration for web applications |
| **conf/context.xml** | Default Context configuration |
| **conf/Catalina/localhost/** | Common location for per-Host Context descriptors |
| **conf/catalina.properties** | Properties and certain classloader settings |
| **conf/logging.properties** | Tomcat logging configuration |
| **webapps/** | Default appBase in many installations, where applications deploy |
| **logs/** | Tomcat logs and access logs if enabled |
| **temp/** | Temporary files |
| **work/** | Runtime-generated artifacts, such as classes compiled from JSPs |

Actual locations may vary by installation method and configuration. Do not assume every instance uses **webapps** or **logs** inside the installation directory.

### 4.4. CATALINA_HOME and CATALINA_BASE

- **CATALINA_HOME** points to the installation directory holding Tomcat's binaries and base libraries.
- **CATALINA_BASE** points to the data/configuration directory of a specific instance, typically holding **conf**, **logs**, **webapps**, **temp**, and **work**.

Separating these two paths lets multiple instances share one set of binaries while keeping separate configurations, applications, and logs. When investigating an issue, verify the exact `CATALINA_BASE` of the running process; editing configs in another installation directory will not affect the target instance.

## 5. Classloaders and library compatibility

Classloaders determine where the JVM looks for classes. In Tomcat, there are classloader layers for JVM libraries, container-shared libraries, and per-web-application libraries.

- Java platform libraries are supplied by the JVM.
- **Common classloader** supplies libraries visible to both Tomcat and multiple applications, depending on configuration.
- **Web application classloader** loads classes and JARs of a single application, typically from **WEB-INF/classes** and **WEB-INF/lib**.

This structure isolates dependencies across applications. However, if the same library or API appears across multiple classloaders, applications can hit errors such as **ClassCastException**, **LinkageError**, **NoSuchMethodError**, or **ClassNotFoundException**.

Practical guidelines:

1. Do not package the container's Servlet API into the WAR as a normal runtime library; at build time, declare the API dependency with an appropriate scope so the container provides it.
2. Place application-specific libraries inside **WEB-INF/lib**.
3. Place libraries in shared areas only when sharing is genuinely required and cross-application compatibility has been verified.
4. When encountering class errors, check JAR versions, JAR locations, and which classloader loaded each class; identical class names do not guarantee two classes are interchangeable if loaded by different classloaders.

### 5.1. Differences between javax and jakarta

A major change in the Servlet ecosystem is the package namespace shift from **javax** to **jakarta**. Tomcat 9 and earlier generations use Servlet APIs in the **javax.servlet** namespace; Tomcat 10 onward uses **jakarta.servlet**.

Therefore, when upgrading Tomcat:

- Check the Servlet/Jakarta API version the application compiles against and uses.
- Check whether frameworks, libraries, and third-party filters support the new namespace.
- Recompile and retest the application on the exact target Tomcat version.
- Do not bundle both API sets into a WAR expecting automatic compatibility.

A post-upgrade deployment failure may have nothing to do with Connector settings; the cause may be an application still referencing **javax.servlet** while the container expects **jakarta.servlet**.

## 6. Sessions, JNDI, and shared resources

### 6.1. HTTP sessions

HTTP is inherently stateless between requests. Applications use **HttpSession** to attach server-side data to a user session. Browsers commonly send the session identifier via the **JSESSIONID** cookie; Tomcat uses that value to look up the matching session.

Distinguish clearly:

- The **JSESSIONID** cookie is a session identifier, not the entire session payload.
- Session data is typically held in instance memory unless another storage or clustering mechanism is configured.
- If placing multiple Tomcats behind a load balancer, design affinity/sticky sessions or an appropriate session sharing/replication mechanism.
- Do not assume sessions synchronize automatically across nodes.

For security, protect session cookies with appropriate attributes such as **Secure**, **HttpOnly**, and a **SameSite** policy. Applications should rotate the session ID after authentication or major privilege changes to mitigate session fixation risks. Avoid storing long-lived secrets or overly large data in sessions.

### 6.2. JNDI and DataSource

**JNDI (Java Naming and Directory Interface)** provides a mechanism to look up resources by name. In Tomcat, applications can look up a container-configured DataSource instead of creating database connections per request.

A DataSource typically manages a connection pool: applications borrow a connection when needed and return it afterward. Connection pooling reduces connection-creation overhead, yet it remains a finite resource. If an application fails to close connections, the pool can exhaust and requests start waiting or failing.

When configuring JNDI, verify clearly:

- The resource name the application looks up.
- Compatible JDBC driver and version.
- Pool limits, wait timeouts, and connection validation policies.
- Where credentials are stored; avoid committing production passwords to repositories.
- Resource closing lifecycle when the application or instance stops.

When database issues arise, check both Tomcat-managed pools and framework/application-managed pools. Not every application on Tomcat uses a JNDI DataSource; many manage their own pool via frameworks.

## 7. Connectors, TLS, and reverse proxies

### 7.1. Connectors and protocols

A Connector is the boundary between network connections and the container. Common concepts associated with Connectors:

- **Port:** port the Connector listens on.
- **Protocol:** handled protocol, commonly HTTP/1.1 or AJP depending on needs.
- **TLS:** encryption and server-authentication layer for HTTPS.
- **maxConnections:** maximum concurrent accepted connections per Connector configuration.
- **maxThreads:** limit on worker threads processing requests when the Connector uses a corresponding thread pool.
- **acceptCount:** connections that can wait in the queue when processing capacity is reached.
- **connectionTimeout:** wait timeout during certain connection/request-reading stages, per Connector semantics and Tomcat version.

Minimal HTTP/1.1 Connector example in **server.xml**:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

This is an example for recognizing configuration structure, not an optimal production parameter set. Ports, timeouts, and limits should be chosen according to traffic, proxy topology, host resources, and application behavior.

### 7.2. HTTPS and reverse proxies

TLS can be terminated directly at Tomcat or at a reverse proxy/load balancer in front. When TLS terminates at the proxy, proxy-to-Tomcat traffic can traverse an internal network; still protect internal traffic according to your threat model and security policy.

When running behind a proxy, Tomcat must accurately identify the original scheme, host, and client address. If proxy headers are misconfigured or headers from any source are trusted, applications may generate wrong redirects, log incorrect IPs, or make security decisions on spoofed data. Trust headers written by trusted proxies only, and restrict direct network paths to Tomcat.

AJP is a binary protocol commonly used to connect certain web servers to Tomcat. Enable it only when the architecture truly needs it; restrict it to trusted networks, configure a secret per version requirements, and never expose the AJP port to the Internet.

## 8. Logging, monitoring, and operations

### 8.1. Log types

Tomcat typically produces multiple log categories for different purposes:

- **Catalina log:** startup, shutdown, container errors, and system events.
- **Localhost log:** events tied to the Host or applications, depending on logging config.
- **Manager log:** activities of the Manager admin app if enabled.
- **Access log:** individual HTTP requests, typically containing timestamp, URL, status code, processing time, and client details per configured pattern.
- **Application log:** logs emitted by the application or frameworks.

Tomcat integrates JULI based on Java Util Logging. Applications can use their own logging frameworks, so understand where container logs and application logs are routed. Do not assume every environment has a **catalina.out** file; this file usually relates to how scripts or the OS redirect stdout and stderr.

When investigating, correlate access logs with application logs via timestamps, request IDs, or correlation IDs. An access log line with status 500 shows a failed request, while the application stack trace typically explains the root cause.

### 8.2. JMX and metrics to watch

JMX allows inspecting many Tomcat and JVM MBeans. An operational dashboard should combine metrics across multiple layers:

| Layer | Metrics to track | Signals to investigate |
|---|---|---|
| HTTP/Connector | Request rate, status codes, latency, connection count, busy threads | Rising 5xx, high latency, thread pool near saturation |
| JVM | Heap usage, garbage collection, pause time, thread count | Steadily rising heap, frequent GC, prolonged pauses |
| Application | Error rate, processing duration per endpoint, session count | A specific endpoint slowing down or error spikes |
| Database/pool | Active/idle connections, wait time, timeouts | Pool exhaustion, requests waiting for connections |
| Operating system | CPU, RAM, disk, file descriptors, network | Saturated CPU, memory exhaustion, or system resource exhaustion |

Protect administrative interfaces and remote JMX. Never expose Manager, Host Manager, or unauthenticated JMX to the Internet. Access must be restricted by network, identity, and operational role.

### 8.3. Controlled startup, shutdown, and deployment

A basic operational workflow should include:

1. Verify the exact Java version, Tomcat version, and `CATALINA_BASE`.
2. Verify required configuration and resources before starting.
3. Start via the environment's process management mechanism, such as a service manager or container runtime.
4. Inspect startup logs, application status, and health endpoints.
5. Deploy versioned artifacts, observe deployment progress, and verify real requests.
6. On stop, use graceful shutdown so in-flight requests have time to complete within configured limits.
7. Record artifact version, configuration, and timestamp of changes to support rollback.

Do not patch individual files directly inside a live deployed application without a clear release workflow. Replacing part of the libraries or classes can leave the application in an inconsistent state.

## 9. Performance and production troubleshooting

### 9.1. Commonly confused limits

- Increasing **maxThreads** does not automatically speed up the application. If the database pool has few connections, more threads may simply increase the number of requests waiting on the database.
- **maxConnections** and **maxThreads** measure two distinct dimensions: accepted connections and worker threads capable of synchronous processing.
- Increasing heap does not fix a memory leak; it may only delay the failure.
- Increasing timeouts can mask a slow downstream dependency and cause requests to hold resources longer.
- Enabling compression or caching helps only when aligned with content types, CPU headroom, and access patterns.

Measure a baseline, adjust one group of parameters at a time, run representative load, and compare latency percentiles, throughput, error rate, CPU, heap, GC, and pool saturation. Never copy parameters verbatim from another server.

### 9.2. Isolating issues by symptom

| Symptom | First place to inspect |
|---|---|
| Tomcat fails to start | Java version, startup logs, **server.xml** syntax, occupied ports, file permissions |
| 404 | Context path, Host, whether WAR deployed, servlet mapping, URL, and reverse proxy rewrites |
| 401/403 | Authentication/authorization config, Realm, security constraints, Filters, and proxy |
| 500 | Application stack trace, exception chain, dependencies, and input data |
| 502/503 from proxy | Whether Tomcat is listening, health checks, deploy state, timeouts, and proxy-to-backend connectivity |
| Slow requests | Access logs, thread dumps, database pool, downstream latency, GC pauses, and CPU |
| **ClassNotFoundException** | Missing JAR, dependency scope, library location, and classloader |
| **NoSuchMethodError** or **LinkageError** | JAR version conflict or incompatible API |
| Session lost across nodes | Sticky sessions, session replication/persistence config, and cookie domain/path |
| Memory grows over time | Heap dump, object retention, oversized sessions, unbounded caches, and unclosed resources |

An effective investigation sequence:

1. Determine the blast radius, start time, and most recent changes.
2. Use access logs to pinpoint abnormal endpoints, status codes, and latencies.
3. Correlate application logs via timestamp or request ID.
4. Check JMX/metrics to see whether the bottleneck is in the Connector, thread pool, JVM, or database pool.
5. If threads are stuck or waiting long, capture multiple thread dumps spaced apart to compare states.
6. If a memory leak is suspected, collect a heap dump safely and analyze objects retaining references.
7. Restore service with controlled actions, then document root causes and preventive measures.

JVM tools such as **jcmd** and **jstack** help inspect process state. Verify the right PID, execution permissions, and available disk space before capturing dumps; heap dumps can be large and contain sensitive data.

## 10. Phased Tomcat learning roadmap

The roadmap below progresses from explaining architecture to deploying, securing, and troubleshooting systems independently. Each stage should produce a hands-on artifact or verification to validate understanding.

| Stage | Topics to master | Hands-on lab and outcome |
|---|---|---|
| 1. Java web fundamentals | HTTP request/response, Servlet, WAR, JVM, classpath | Explain the role of a servlet container and build a small Java web application |
| 2. Installation and architecture | `CATALINA_HOME`/`BASE`, Server, Service, Connector, Engine, Host, Context | Start Tomcat, read **server.xml**, trace request flow from port to Context |
| 3. Deploying applications | WAR, exploded deployment, context path, `appBase`, `web.xml`, annotations | Build a WAR, deploy it, hit endpoints, and verify logs |
| 4. Servlet runtime | Servlet lifecycle, Filter, Listener, mapping, thread safety, async | Write a servlet and filter, verify lifecycle, simulate concurrent requests |
| 5. Classloaders and dependencies | Common loader, webapp loader, **WEB-INF/lib**, `javax`/`jakarta` namespaces | Build an app with dependencies, resolve a classpath error, check version compatibility |
| 6. State and resources | `HttpSession`, cookies, JNDI, DataSource, connection pool | Build a login/session flow and connect to a database via a pool |
| 7. Security and networking | HTTPS/TLS, reverse proxy, proxy headers, AJP, Manager permissions | Configure test HTTPS or proxy setup, inspect cookies, restrict admin ports |
| 8. Observability and tuning | JULI, access log, JMX, thread pool, JVM metrics, GC | Build a metrics dashboard, run load tests, and explain a bottleneck |
| 9. Production troubleshooting | 404/500/503, thread dumps, heap dumps, deploy rollback, graceful shutdown | Practice a controlled failure drill, isolate root cause, write an incident report |

### 10.1. First lab: running and checking Tomcat

After installing a compatible JDK and extracting Tomcat, set environment variables suitable for your OS. Example running in the foreground:

~~~bash
# Linux or macOS
$CATALINA_HOME/bin/catalina.sh run
~~~

~~~bat
REM Windows
%CATALINA_HOME%\bin\catalina.bat run
~~~

Open **http://localhost:8080** if the Connector listens on the default port with no configuration changes. You can verify the response using:

~~~bash
curl -i http://localhost:8080/
~~~

Next, deploy a WAR with a simple health endpoint into the Host's `appBase`, access the endpoint at its context path, and verify:

- The WAR deployed and the Context is active.
- The URL returns the expected status code.
- The access log records the request.
- Application logs and Catalina logs show no startup errors.
- Stop Tomcat gracefully and observe shutdown logs.

If using embedded Tomcat, perform the equivalent lab by running the application and inspecting the Connector, logs, and health endpoint inside the application process.

### 10.2. Follow-up operational labs

After the first lab, expand step by step:

1. Create a Filter logging a request ID and processing time.
2. Add sessions and observe the **JSESSIONID** cookie in the browser.
3. Configure a test DataSource and observe behavior when the pool runs out of connections.
4. Enable access logs and correlate slow requests with application logs.
5. Use JMX to observe thread pools and heap while running load.
6. Put Tomcat behind a reverse proxy in a test environment and verify recorded scheme and client IP.
7. Introduce a controlled fault such as a wrong context path or missing dependency, then practice isolating it via logs.

Never put production data, real passwords, or private certificates into shared lab environments.

## 11. Common misconceptions to avoid

- **Tomcat and Apache HTTP Server are the same:** the two products have distinct roles; they can cooperate in the same architecture.
- **One Context equals one servlet:** a Context is a web application; inside it there can be many servlets, filters, listeners, and resources.
- **Every request creates a new servlet instance:** the container normally reuses instances, so servlets must be safe under concurrent calls from multiple threads.
- **The session is the cookie:** the cookie usually holds only the session ID; session data is managed server-side.
- **Any library on the machine is visible to the application:** visibility depends on classloaders and library locations.
- **Adding threads solves every overload:** bottlenecks can lie in databases, downstreams, CPU, locks, or GC.
- **A successful deploy means the application is healthy:** check endpoints, logs, dependencies, and actual behavior after deployment.
- **HTTPS at the proxy means all forwarded headers can be trusted:** trust headers only from authenticated proxies with properly restricted access.

## 12. Self-check questions

Before moving on to advanced topics on Connectors or WAR deployment, make sure you can answer these questions on your own:

1. How do Connector, Engine, Host, and Context differ?
2. Which parts do Catalina, Coyote, and Jasper handle?
3. What are the main steps a request takes from the HTTP Connector to a servlet?
4. Why should per-request data not be stored in mutable fields of a servlet?
5. How do WAR, context path, `appBase`, and `docBase` relate to one another?
6. Why might an application using **javax.servlet** fail to run on Tomcat using **jakarta.servlet**?
7. Does **JSESSIONID** contain session data or only an identifier?
8. Why can increasing **maxThreads** overload a database pool even more?
9. When receiving 404, 500, or 503, which layer should you inspect first?
10. Which metrics should be monitored to tell whether Tomcat is bottlenecked at the Connector, JVM, or database?

If you cannot explain a question with a diagram or a concrete deployment example, revisit the corresponding section and practice on a test Tomcat instance.

## 13. Expected outcomes after this lesson

After completing this lesson, you should be able to:

- Describe Tomcat as a servlet container and distinguish it from a web server or application server.
- Read the structure of Server, Service, Connector, Engine, Host, Context, and Wrapper.
- Explain request flow, servlet lifecycle, and the roles of Filter, Listener, and Valve.
- Identify WAR, context path, classloaders, sessions, and JNDI DataSources.
- Locate key configurations, logs, and operational metrics.
- Follow a hands-on roadmap toward configuring TLS, logging, monitoring, tuning, and production troubleshooting.

This is the terminology and architectural foundation for subsequent lessons. When working on a real system, always connect every concept to observable evidence: configuration, logs, metrics, thread dumps, or request behavior.
