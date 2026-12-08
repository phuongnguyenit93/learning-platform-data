# Application and Resource Initialization Order

When Apache Tomcat starts, it does not open the HTTP port and immediately run every Servlet all at once. Tomcat initializes the Server, Service, Engine, Host, and Context hierarchy; prepares resources, classloaders, and the naming environment; then the Servlet container builds the web configuration, invokes application initializers, and finally serves requests.

This ordering determines when an application can safely use a DataSource, JNDI, configuration, listeners, or framework components. If a Servlet needs a Spring-created bean, a listener needs a JNDI lookup, or a resource must close on undeploy, understanding this lifecycle prevents implicit initialization dependencies and errors that only surface on the first request.

## 1. Two Lifecycle Layers to Distinguish

Tomcat has its own container lifecycle and a web application lifecycle defined by the Servlet specification. They are linked, but they are not the same mechanism.

| Layer | Representative Components | Responsibilities |
|---|---|---|
| Tomcat container | Server, Service, Engine, Host, Context, Connector | Starts the server, organizes Hosts/applications, opens connection endpoints, and manages container resources |
| Web application | ServletContext, ServletContextListener, Filter, Servlet, Session | Initializes application components, processes requests, manages sessions, and cleans up on undeploy |
| Application integration | JNDI Resource, DataSource, Spring ApplicationContext, JDBC driver | Provides dependencies and resources used by the application |

Tomcat uses its internal Lifecycle system for container components. A component can pass through states such as NEW, INITIALIZING, INITIALIZED, STARTING, STARTED, STOPPING, STOPPED, and DESTROYED. The FAILED state may appear if initialization or startup encounters an error. These are Tomcat component states, not callback names in the Servlet API.

At the application layer, callbacks like ServletContextListener.contextInitialized, Servlet.init, and Filter.init belong to the Servlet lifecycle. Do not confuse a Tomcat LifecycleListener with a ServletContextListener: the former observes container lifecycle events, while the latter is invoked during a web application's lifecycle.

## 2. Startup Order at the Tomcat Level

The diagram below illustrates the high-level order:

~~~mermaid
flowchart TD
    S[Server] --> SV[Service]
    SV --> E[Engine]
    E --> H[Host]
    H --> C[Context / Web application]
    SV --> X[Executor]
    SV --> K[Connector]
    C --> R[Application ready]
    R --> K
    K --> L[Accept client connections]
~~~

Main steps:

1. **Server** reads server-level configuration and initializes Services.
2. **Service** manages the Engine, Connectors, and Executors configured for that Service.
3. **Engine** starts the container-level routing pipeline and child Hosts.
4. **Host** prepares virtual host configuration and deploys Contexts belonging to the Host.
5. **Context** initializes the web application, resources, classloader, naming environment, and Servlet components.
6. **Connector** opens network endpoints to accept connections as configured.

This is a model for understanding dependency relationships. Exact init/start call ordering among Executor, MapperListener, Engine, and Connector may vary by version and configuration. The key operational point is that the container hierarchy and applications must be prepared before Connectors begin accepting production traffic.

A Service can have multiple Connectors pointing to one Engine. Connectors can serve HTTP, HTTPS, or configured protocols. Multiple Hosts reside under one Engine, and each Host can deploy multiple Contexts.

## 3. Initialization Phases of a Context

A Context represents a web application. When deploying or restarting an application, Tomcat performs several phases to create the runtime environment.

~~~mermaid
flowchart TD
    A[Deploy WAR or application directory] --> B[Create Context]
    B --> C[Prepare WebResourceRoot]
    C --> D[Create and start WebappLoader]
    D --> E[Prepare naming resources]
    E --> F[Read web.xml and web fragments]
    F --> G[Scan annotations and discover initializers]
    G --> H[ServletContainerInitializer callbacks]
    H --> I[Register and initialize application listeners]
    I --> J[Initialize filters and eager servlets]
    J --> K[Context STARTED]
    K --> L[Connector can route requests]
~~~

The sequence in the diagram shows a conceptual ordering by work group; some internal steps may interleave or be driven by Tomcat configuration listeners. Specific configuration, Tomcat version, and Servlet API dictate exact implementation details.

### 3.1. Creating Context and Preparing Application Resources

Tomcat identifies the application from a WAR or deployment directory, creates the Context, and prepares WebResourceRoot to access application contents. Resources may come from the application directory, WAR, or configured resource sets.

Tomcat checks application location, access permissions, and Context configuration. If docBase is missing, the archive is unreadable, or configuration is invalid, Context may fail to start.

### 3.2. Creating the Application Classloader

Tomcat initializes WebappLoader and the application's classloader. This classloader isolates most classes and libraries per web application while allowing the application to see container-provided APIs and libraries according to Tomcat's delegation rules.

The classloader must be ready before the container loads listener, filter, servlet, and framework classes. Consequently, missing classes or dependency conflicts typically appear during deployment or component initialization, before any business request is processed.

### 3.3. Preparing the Naming Environment and Context Resources

Tomcat creates the application's naming context and prepares resource declarations belonging to the Context, such as Environment Entries, Resources, and ResourceLinks. JNDI lookups from the application typically use names under java:comp/env.

Having a resource declared and bound in the naming context does not necessarily mean all underlying physical connections are already open. For instance, a DataSource may create the pool object when Context starts while only opening database connections when a request borrows a connection, depending on the pool factory and initialSize setting.

### 3.4. Reading Deployment Descriptors and Discovering Components

The Servlet container reads WEB-INF/web.xml, web-fragment.xml in libraries, and annotation metadata according to Servlet rules. From these sources, the container determines servlets, filters, listeners, mappings, context parameters, and other settings.

Attributes such as metadata-complete, absolute-ordering, and web fragment ordering can affect annotation scanning or fragment inclusion. When an application fails to detect an expected listener or filter, inspect descriptors, fragment ordering, and scanning settings instead of checking only whether the class exists in the WAR.

## 4. ServletContainerInitializer and Listener Ordering

### 4.1. ServletContainerInitializer Runs Before Application Listeners

ServletContainerInitializer (SCI) is an extension point introduced in Servlet 3.0+. The container discovers SCIs via the service provider mechanism in libraries and invokes onStartup before application ServletContextListeners are called.

SCIs are commonly used by frameworks to discover classes via @HandlesTypes and programmatically register Servlets, Filters, or Listeners via ServletContext. These dynamic registrations must complete during the allowed initialization phase of ServletContext; components cannot be added arbitrarily after application startup finishes.

Example SCI skeleton:

~~~java
import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import java.util.Set;

public class ExampleInitializer implements ServletContainerInitializer {
    @Override
    public void onStartup(Set<Class<?>> classes, ServletContext context)
            throws ServletException {
        context.setInitParameter("feature.source", "initializer");
    }
}
~~~

For the container to discover this class, a library typically provides a service provider file at META-INF/services/jakarta.servlet.ServletContainerInitializer containing the implementation class name. For applications targeting older Servlet APIs, the package and service provider filename differ accordingly.

### 4.2. ServletContextListener

ServletContextListener receives callbacks when the web application starts and ends:

- contextInitialized is called when ServletContext has been created and application configuration is completing.
- contextDestroyed is called when the application is about to stop; Servlets and Filters have already been destroyed before this callback under the Servlet lifecycle.

Listeners are suited for initializing application-scoped resources, registering context attributes, validating configuration, or bootstrapping frameworks. For Tomcat-managed resources such as a JNDI DataSource, the application should look up and use the container-provided object rather than creating a redundant pool unnecessarily.

Example:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationStartupListener implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        String mode = event.getServletContext()
                .getInitParameter("app.mode");
        event.getServletContext().log("Application starting; mode=" + mode);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().log("Application stopping");
    }
}
~~~

Listeners declared in web.xml are invoked in their effective declaration order. When the application stops, ServletContextListeners are invoked in reverse order. For listeners coming from web fragments, fragment ordering and Servlet specification rules also affect the effective order.

Do not rely on arbitrary annotation or classpath scanning order to establish dependencies between two listeners. If listener B depends on a result produced by listener A, declare explicit ordering in the descriptor or use a centralized initialization mechanism.

### 4.3. Other Listener Types

The Servlet API also provides listeners for requests, sessions, and attributes:

| Listener | Event |
|---|---|
| ServletContextListener | Context is initialized or destroyed |
| ServletContextAttributeListener | ServletContext attribute is added, modified, or removed |
| ServletRequestListener | Request begins or ends its lifecycle |
| ServletRequestAttributeListener | Request attribute changes |
| HttpSessionListener | Session is created or destroyed |
| HttpSessionAttributeListener | Session attribute changes |
| HttpSessionActivationListener | Session is activated/passivated when distribution or persistence triggers |
| HttpSessionBindingListener | Object is bound to or unbound from a session |

These listeners fire at different times. Do not use HttpSessionListener to initialize application-wide shared resources; that callback only fires when a session is created or destroyed.

## 5. Filter and Servlet Initialization Order

### 5.1. Filter

Filters process requests/responses before or after a Servlet. The container must invoke Filter.init before the first doFilter call. The order of filter mappings in the deployment descriptor determines Filter ordering along the request chain; as the response returns back through the chain, execution order is reversed.

Do not rely on whether a Filter initializes before or after a specific Servlet to share state. If a Filter needs dependencies, provide them via DI, JNDI, or an explicitly managed initialization mechanism.

### 5.2. Servlet load-on-startup

A Servlet can be eagerly initialized at Context startup or lazily initialized when the first request arrives at that servlet.

Example:

~~~xml
<servlet>
    <servlet-name>cacheWarmupServlet</servlet-name>
    <servlet-class>com.example.CacheWarmupServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
~~~

General rules:

- A non-negative load-on-startup value tells the container to initialize the Servlet during startup.
- Lower values are initialized before higher values.
- If two Servlets share the same value, initialization order between them is not guaranteed.
- If the element is omitted or has a negative value, the container may initialize the Servlet when the first request needs it.

Therefore, do not assign the same value and assume Servlet A always initializes before Servlet B. If B depends on A, move shared logic into a framework-managed service or initialize it inside a component with explicit ordering.

### 5.3. Servlet init and service

When a Servlet is initialized, the container creates ServletConfig and invokes init. After init succeeds, the Servlet can accept requests via service; for HttpServlet, service dispatches to doGet, doPost, and matching methods.

Servlets with load-on-startup are initialized during Context startup. Lazy Servlets are initialized only when needed. In both cases, the container must complete init before calling service on that instance.

The init method should not perform unbounded long-running work. If it must connect to multiple services or warm caches, set timeouts, log durations, define criticality, and fail clearly. Slow startup delays deployment and overall application readiness.

## 6. When Are Resources Created?

Not every resource is created at the same time. Distinguish between configuration objects, wrappers/pools, physical connections, and per-request resources.

| Resource | Typical Preparation Time | Usage Time |
|---|---|---|
| WebResourceRoot and WAR contents | When Tomcat prepares Context | Throughout application lifecycle |
| Webapp classloader | When Context starts | When loading classes and running the app |
| JNDI naming context | During Context initialization | When listeners, frameworks, or Servlets look up resources |
| JNDI DataSource object | When resource is created/bound per config | When the application looks up and borrows connections |
| Physical JDBC connections | Possibly at pool start or on first borrow | When executing database queries |
| Spring ApplicationContext | Usually in ContextLoaderListener or framework initializer | When Servlets/Controllers retrieve beans |
| Servlet load-on-startup | During Context startup | When handling requests |
| Lazy Servlet | When first request needs the Servlet | Subsequent requests |
| HTTP client pool | When bean/client initializes or on first use | When calling external services |
| Application cache | Per warmup or lazy strategy | When reading/writing data |

### 6.1. JNDI DataSource

Example Context descriptor declaring a DataSource:

~~~xml
<Context>
    <Resource
        name="jdbc/Orders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="com.mysql.cj.jdbc.Driver"
        url="jdbc:mysql://db.internal:3306/orders"
        username="orders_app"
        password="CHANGE_ME"
        initialSize="5"
        maxActive="40"
        maxIdle="10"
        maxWait="10000"
        validationQuery="SELECT 1" />
</Context>
~~~

The Resource is created by Tomcat in the Context's naming environment. initialSize can instruct the pool to pre-create a number of connections at initialization, whereas if unconfigured or if the pool supports lazy creation, physical connections may only be opened when the application borrows a connection. Exact behavior depends on the factory/pool and version.

Application looking up the DataSource:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource dataSource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Orders");
~~~

When using connections, the application must close Connection, Statement, and ResultSet using try-with-resources. Closing a pooled Connection normally returns it to the pool; do not close or destroy a container-managed DataSource on individual requests.

### 6.2. Spring ApplicationContext

A traditional Spring MVC application may initialize a root ApplicationContext via ContextLoaderListener, then create a separate WebApplicationContext for DispatcherServlet. The root context typically holds services, repositories, and datasources; the servlet context holds controllers and web components.

Example web.xml configuration:

~~~xml
<listener>
    <listener-class>
        org.springframework.web.context.ContextLoaderListener
    </listener-class>
</listener>

<servlet>
    <servlet-name>dispatcher</servlet-name>
    <servlet-class>
        org.springframework.web.servlet.DispatcherServlet
    </servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
~~~

Spring's listener creates the root context during ServletContext initialization. DispatcherServlet is initialized early thanks to load-on-startup and can create its child context. Real-world configurations also depend on Spring version, Java config, initializers, and how the application bootstraps.

If DispatcherServlet initializes before the root context is ready due to misconfiguration or an unregistered listener, dependency injection may fail. Check listener registration and context initialization logs instead of merely adjusting load-on-startup.

### 6.3. Background Resources and Application-Created Threads

An application may create schedulers, executors, consumers, or background threads in listeners or framework startup. These resources must be stopped when the Context is undeployed:

- Stop accepting new work.
- Cancel or finish running work within a timeout.
- Close application-owned clients, pools, and file handles.
- Clear callbacks, ThreadLocals, and static references holding the classloader.
- Never leave application-created threads running after the Context stops.

Background threads still alive after undeploy can retain the WebappClassLoader and cause memory leaks across repeated redeploys. Prefer Executors or schedulers with explicit lifecycles closed in contextDestroyed or framework shutdown callbacks.

## 7. Declaration Order and Dependency Handling

An important principle is **initialize a dependency before the component that uses it**. However, not everything is ordered automatically just from file position.

| Dependency | How to Guarantee Ordering |
|---|---|
| Servlet needs JNDI DataSource | Declare Resource in Context; verify resource binding before application lookup |
| Servlet needs Spring service | Initialize root ApplicationContext via listener/initializer before DispatcherServlet |
| Servlet B needs data produced by Servlet A | Do not rely on identical load-on-startup; move data to a service or explicitly ordered initializer |
| Filter needs application config | Read ServletContext parameters or use DI integration |
| Listener B needs Listener A | Declare explicit ordering in web.xml/fragment ordering or consolidate init into one component |
| Cache needs database | Initialize DataSource first, then warm cache with clear timeout and failure policy |
| Background worker needs ServletContext | Create after context is ready and shut down cleanly in contextDestroyed |

Do not use static initializers to connect to databases or call external services. Static initializers execute when a class is loaded, which can happen at unpredictable times and makes resource release difficult on redeploy.

If a dependency is mandatory for serving requests, validate it during startup and fail the Context cleanly if unavailable. If a dependency can be temporarily disrupted while the application still serves partial functionality, model a degraded state and corresponding health check.

## 8. Shutdown and Resource Release Order

When undeploying or stopping Tomcat, the lifecycle generally proceeds in reverse order:

~~~mermaid
flowchart TD
    A[Stop accepting new requests] --> B[Stop Context / web application]
    B --> C[Destroy filters and servlets]
    C --> D[ServletContextListener.contextDestroyed]
    D --> E[Close application-owned resources]
    E --> F[Stop Context resources and classloader]
    F --> G[Stop Host / Engine / Service]
    G --> H[Close Connector and server resources]
~~~

Exact ordering among container components depends on version and configuration. At the Servlet layer, the container invokes destroy on Filters and Servlets before notifying ServletContextListeners via contextDestroyed. ServletContextListeners are invoked in the reverse order of contextInitialized.

Inside contextDestroyed, the application should stop schedulers, executors, message consumers, and resources created by the application itself. For Tomcat-managed DataSources, the application closes borrowed connections; Tomcat is responsible for stopping resources/pools when the Context or server stops.

Do not hold JDBC connections open across multiple requests or store them in static fields. Doing so prevents resources from returning to the pool and can cause errors when Context reloads.

## 9. When Initialization Fails

Failures at different stages have different scopes of impact:

| Phase | Example Error | Typical Consequence |
|---|---|---|
| Context creation | Wrong docBase, corrupt WAR, invalid Context descriptor | Application does not deploy |
| Classloader | Missing class, conflicting library | Listener, filter, or servlet fails to load |
| Naming/JNDI | Wrong resource factory, missing JDBC driver | Lookup fails or DataSource cannot be created |
| SCI/listener | Exception in onStartup or contextInitialized | Context startup fails |
| Filter/Servlet init | Exception in init | Component unavailable; fail-on-startup setting may fail Context startup |
| Lazy Servlet | Exception during init on first request | First request fails even though Context is STARTED |
| Downstream | Database or external API unavailable | Startup may succeed, but business requests fail or degrade |

Servlets declared with load-on-startup usually surface init errors during deployment. Lazy servlets may only expose errors when the first request arrives. Hence, a health check hitting only a simple endpoint might miss errors in uninitialized servlets.

Tomcat has configuration options determining whether a load-on-startup Servlet initialization failure causes the Context to fail; attributes and defaults depend on version. Check documentation for your exact version before altering fail-on-startup behavior. For mandatory dependencies, fail startup proactively so orchestration does not route traffic to an unready application.

## 10. Diagnosing Initialization Order in Practice

### 10.1. Reading Logs by Timestamp

When a Context fails to start, read Catalina and application logs chronologically:

1. Find the message starting Context deployment.
2. Find messages loading descriptors and initializing naming resources.
3. Find logs from ServletContainerInitializer and listeners.
4. Find Filter.init or Servlet.init errors.
5. Find the Context STARTED message or the error preventing Context from completing startup.

Look for the first exception rather than only the last error. Subsequent errors may be cascading consequences of a failed DataSource creation or a classloader missing a dependency.

### 10.2. Logging Initialization Timing

Timing can be measured in a listener:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public class StartupTimingListener implements ServletContextListener {
    private long startedAt;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        startedAt = System.nanoTime();
        event.getServletContext().log("Application initialization started");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        long elapsedMs = (System.nanoTime() - startedAt) / 1_000_000;
        event.getServletContext().log(
                "Application lifetime before shutdown: " + elapsedMs + " ms");
    }
}
~~~

This example measures the interval from contextInitialized to contextDestroyed—that is, the Context's lifetime rather than startup duration. To measure individual initialization steps, record timestamps around specific tasks or use framework metrics/tracing. Do not take a single start timestamp and misinterpret it as startup duration.

### 10.3. Checking the Readiness Endpoint

Readiness should succeed only when mandatory dependencies are ready. Checks may include:

- Context deployed and health-handling Servlet active.
- DataSource able to borrow a connection and run a lightweight query.
- Critical dependencies finished initializing.
- Required background workers started.

Do not include every external system in readiness if an optional dependency can degrade while the application still serves other requests. Liveness and readiness answer two distinct questions: whether the process is still alive vs. whether it can accept traffic.

## 11. End-to-End Example: Orders Application

Suppose the Orders application has the following components:

- Tomcat creates the Context and WebappClassLoader.
- Context declares JNDI DataSource jdbc/Orders.
- Spring root context creates OrderService and OrderRepository.
- ServletContextListener initializes a cache.
- DispatcherServlet is configured with load-on-startup.
- A scheduled worker synchronizes background data.

Desired dependency order:

~~~mermaid
flowchart TD
    T[Tomcat Context startup] --> N[JNDI naming and DataSource]
    N --> S[Spring root ApplicationContext]
    S --> L[Application listener and cache warmup]
    L --> D[DispatcherServlet initialization]
    D --> W[Background worker starts]
    W --> R[Readiness becomes true]
~~~

This is an illustrative design. In practice, placement of listeners, framework initializers, and workers may differ; what matters is expressing dependencies explicitly and not relying on accidental classpath ordering.

If the DataSource cannot connect to the database:

1. If the database is a mandatory dependency, startup checks the connection and fails Context cleanly.
2. If the application can serve functionality without the database, mark degraded status and set readiness per service policy.
3. Never let background workers retry endlessly without backoff, timeouts, and logging.
4. When Context stops, workers must be canceled/joined and borrowed connections must be returned to the pool.

## 12. Common Misconceptions

**Connector opening its port means the application is ready.** The port may be open while a specific Context is still deploying or has failed. Readiness must verify the application and dependencies.

**Every Servlet is initialized at startup.** Only Servlets with non-negative load-on-startup are requested to initialize early; lazy Servlets may initialize only on the first request.

**With the same load-on-startup, whichever Servlet is declared first initializes first.** Ordering between Servlets with the same value is not guaranteed. Use dependency injection or an explicitly ordered initializer.

**Declaring a DataSource means all database connections are already open.** The DataSource object may be created early, while physical connections depend on the pool and initialization settings.

**ServletContextListener is a Tomcat LifecycleListener.** The two listener types belong to different API layers and receive different events.

**contextDestroyed is where you close everything in Tomcat.** This callback is for application-owned resources. Container-managed resources must be released by the container according to its lifecycle.

**Context STARTED guarantees every business endpoint works.** Lazy Servlets or dependencies accessed only on incoming requests may not have been exercised yet. Health checks should verify mandatory capabilities.

## 13. Summary

Tomcat starts the container hierarchy before accepting traffic; each Context then prepares its resource root, classloader, naming environment, and web configuration. ServletContainerInitializers are invoked before application listeners; listeners initialize context-level dependencies; Filters and Servlets initialize under Servlet rules, where load-on-startup determines which Servlets must initialize early.

Resources also have distinct lifetimes: JNDI bindings, DataSource objects, physical JDBC connections, Spring contexts, caches, and background workers are not necessarily created simultaneously. Identify who owns each resource, who depends on it, when it becomes ready, and who is responsible for closing it. When startup fails, trace logs chronologically and verify mandatory dependency readiness before allowing production traffic.
