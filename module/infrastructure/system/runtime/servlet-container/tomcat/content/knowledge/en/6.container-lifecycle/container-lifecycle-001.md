# Initialization, Start, Stop, and Destroy of Tomcat Components

Apache Tomcat manages the lifecycle of many components from the server level down to individual web applications. The **init**, **start**, **stop**, and **destroy** operations transition a component through defined states: initializing resources, starting service, stopping service, and releasing resources. Tomcat coordinates the lifecycles of Server, Service, Engine, Host, Context, Wrapper, Connector, and related components so that a request is only accepted once the required infrastructure is ready.

The container's internal lifecycle is related to the Servlet lifecycle, but the two concepts are not identical. Tomcat starts the Connector and container; when a web application is started, the container then initializes the application's listeners, filters, and servlets according to their respective rules. Understanding this boundary helps you analyze startup, deployment, reload, and shutdown errors without confusing server logs with application callbacks.

## Learning Objectives

After this lesson, you can:

- Explain the meaning of init, start, stop, and destroy in Tomcat.
- Read the main states of `Lifecycle` and recognize the `FAILED` state.
- Describe how the lifecycle is coordinated from Server/Service down to Engine/Host/Context/Wrapper and Connector.
- Distinguish the container lifecycle from the Servlet, Filter, and ServletContext listener lifecycles.
- Understand the role of `LifecycleListener`, lifecycle events, and background processing.
- Analyze startup/shutdown logs, handle initialization errors, and design an orderly shutdown.

## 1. What Is Lifecycle?

In Tomcat, many internal components implement the `org.apache.catalina.Lifecycle` interface. This interface provides common lifecycle operations and states, allowing a parent component to control child components through a consistent process.

Common operations:

| Operation | Meaning | Expected Result |
|---|---|---|
| `init()` | Initialize required resources and internal structures | The component is ready to start, though not necessarily accepting requests yet |
| `start()` | Activate the component and runtime operations | The component transitions to a serving state or becomes ready to perform its tasks |
| `stop()` | Stop runtime operations in an orderly manner | The component stops accepting new work and releases active resources |
| `destroy()` | Release remaining resources and end the object lifecycle | The component is removed from the lifecycle; not reused as an active instance |

A component may retain its structure after `stop()` so that it can be `start()`ed again, depending on the component type and state. `destroy()` is the step that ends the object's lifecycle; to recreate it after destroy, the container must create a new instance.

### 1.1. The Four Operations Do Not Share the Same Purpose

For example, a Connector can be `init()`ed to create and configure the ProtocolHandler/Endpoint, then `start()`ed to open the port and begin accepting connections. On stop, the Connector stops accepting connections and releases active resources. On destroy, it finishes releasing resources tied to the Connector object.

Similarly, a Context can be initialized and started to deploy an application; stopped to make the application stop serving and release runtime resources; destroyed when the Context is completely removed. You should not treat `init()` as synonymous with `start()`, or treat `stop()` as deleting all configuration of the application.

In many implementations based on `LifecycleBase`, if `start()` is called while the object is still in the `NEW` state, the base class executes `init()` first before starting. This saves callers from always having to invoke both methods separately, though the two phases still carry distinct meanings and can emit separate lifecycle events.

## 2. Lifecycle States

Tomcat represents lifecycle progression using `org.apache.catalina.LifecycleState`. Common states in a successful cycle:

```text
NEW
  |
  v
INITIALIZING -> INITIALIZED
                   |
                   v
              STARTING_PREP
                   |
                   v
                STARTING
                   |
                   v
                 STARTED
                   |
                   v
              STOPPING_PREP
                   |
                   v
                STOPPING
                   |
                   v
                 STOPPED
                   |
                   v
               DESTROYING
                   |
                   v
                DESTROYED
```

If a lifecycle operation encounters a critical error, the component can transition to `FAILED`. Subsequent handling depends on the current state and implementation; logs must be checked to see which component failed and which cleanup steps ran.

| State | Interpretation |
|---|---|
| `NEW` | Object was just created, not yet initialized |
| `INITIALIZING` | Running initialization logic |
| `INITIALIZED` | Initialized successfully |
| `STARTING_PREP` | Preparing to start and firing pre-start events |
| `STARTING` | Executing start logic |
| `STARTED` | Started successfully |
| `STOPPING_PREP` | Preparing to stop |
| `STOPPING` | Executing stop logic |
| `STOPPED` | Stopped; some components can be started again |
| `DESTROYING` | Releasing final resources |
| `DESTROYED` | Destroyed |
| `FAILED` | A lifecycle operation failed; check logs and component state |

Intermediate states such as `STARTING_PREP` and `STOPPING_PREP` help listeners observe the moment right before main logic runs. Some components may skip or not display every intermediate state in normal logs.

### 2.1. LifecycleBase and Internal Methods

Many Tomcat implementations inherit from `LifecycleBase`. This base class provides state coordination, validation of valid lifecycle calls, and event emission. Child components typically implement hooks such as:

- `initInternal()` to initialize resources.
- `startInternal()` to begin operation.
- `stopInternal()` to cease operation.
- `destroyInternal()` to release resources.

These hook methods are internal implementation details; ordinary web applications should not call them directly. Operators interact through Tomcat configuration, administrative commands, JMX, or a service manager. When writing Tomcat extension components, adhere to the Lifecycle contract and documentation for the version in use.

## 3. Lifecycle at the Server and Service Levels

Tomcat organizes its core components as a tree:

```text
Server
└── Service
    ├── Executor (if configured)
    ├── Connector (one or more)
    └── Engine
        └── Host
            └── Context (web application)
                └── Wrapper (Servlet)
```

Server is the root object of a Tomcat process. Server contains one or more Services. A Service combines one Engine with Connectors to connect the protocol layer with the container. Engine manages routing to Hosts; Host manages Contexts; Context represents a web application; Wrapper represents a servlet within the application.

### 3.1. Initializing and Starting Server

When Tomcat starts via a bootstrap script or service manager, configuration is read and the Server object along with its child components are created. The init process prepares resources and internal structures. The start process activates the components needed for the server to serve traffic.

Conceptually, this process consists of:

1. Bootstrap creates and configures Server from the effective configuration.
2. Server initializes Services and components belonging to each Service.
3. Service prepares Engine, Connector, Executor, and related components.
4. Engine/Host/Context start the container and deployed applications.
5. Connector begins accepting connections when required components are ready according to the implementation's sequence.
6. Server enters the active state and the await mechanism waits for a shutdown signal.

This is a logical model for understanding dependency relationships. The exact order among Executor, MapperListener, container, Connector, and listeners can vary by Tomcat version and configuration. When investigating a specific step, cross-check startup logs and documentation for the exact version.

### 3.2. Service Coordinates Connector and Engine

Service binds Connectors to an Engine. Connectors accept protocols from clients; Engine routes requests to the corresponding Host/Context. A Service can have multiple Connectors, such as HTTP and HTTPS, serving the same Engine.

When Service stops, Tomcat must coordinate stopping Connectors and the container. The operational goal is to prevent new requests from entering while in-flight components are stopped according to the container's mechanism. Connectors may be paused before stopping to limit acceptance of new requests. How in-flight requests are drained and wait timeouts behave depends on the connector, version, configuration, and shutdown implementation.

## 4. Lifecycle of Engine, Host, Context, and Wrapper

Catalina container objects also have their own lifecycles. Parent components manage child components and coordinate start/stop so the routing structure remains consistent.

### 4.1. Engine and Host

Engine is the top-level container processing requests after the Connector/Adapter. Engine selects a Host based on the request's host information and virtual host configuration. Host manages the web applications (Contexts) belonging to that virtual host.

When Engine or Host starts, child components are started according to the container structure. When stopping, they coordinate stopping Contexts and related resources. An error at the Host level can affect multiple applications within that Host; an error in a single Context is usually isolated to that application, though it can still affect shared instance resources.

### 4.2. Context Represents a Web Application

Context manages a web application, including its application class loader, resources, session manager, pipeline, listeners, filters, and Wrappers. When Context starts, Tomcat deploys the application and prepares the components needed to receive requests.

When Context stops or reloads, the application stops accepting new requests according to container mechanisms; application components are notified and released. The application's class loader is stopped/discarded to allow classes and resources belonging to the application to be freed. If the application holds onto threads, ThreadLocals, globally registered JDBC drivers, or static resources without releasing them, repeated reloads can cause memory leaks or retain references to the old class loader.

### 4.3. Wrapper Represents a Servlet

Wrapper manages a specific servlet inside a Context. Wrapper coordinates instantiating the servlet, calling `init()`, dispatching requests to `service()`, and calling `destroy()` when the servlet is unloaded during the application lifecycle.

Not every servlet is created immediately when Context starts. Servlets with `load-on-startup` can be initialized when the application starts; lazy-load servlets may only be created when the first request arrives for their mapping. Therefore, an application can deploy successfully while a servlet initialization error only surfaces on the first request.

## 5. Servlet Lifecycle Differs from Container Lifecycle

The Servlet API defines the lifecycle of a servlet instance. A servlet is typically instantiated once per corresponding mapping/configuration in the application, then handles many requests; it is not created anew for each request.

```text
Context starts
      |
      v
Wrapper prepares Servlet
      |
      v
Create Servlet instance
      |
      v
init(ServletConfig)       called once per instance
      |
      v
service(request,response) called per request
      |
      v
destroy()                 called before instance is discarded
      |
      v
Servlet instance ends
```

### 5.1. `init()`

The container creates the servlet instance and then calls `init(ServletConfig)`. This is where the servlet reads initialization parameters and prepares necessary resources. If init fails—for example, by throwing `ServletException` or reporting `UnavailableException`—the servlet may not be ready to serve requests. Errors typically appear in Context/Wrapper logs or application logs.

### 5.2. `service()`

The container calls `service()` for each request. For `HttpServlet`, this method dispatches to `doGet`, `doPost`, `doPut`, `doDelete`, and corresponding HTTP methods. Multiple requests can be processed concurrently on the same servlet instance by multiple worker threads.

Therefore, servlets must be designed to be thread-safe under concurrent access. Do not store request-specific data in shared mutable fields without proper synchronization. Request data should reside in local variables or request-scoped objects; shared resources require appropriate synchronization or pooling.

### 5.3. `destroy()`

When a servlet is unloaded due to Context stop, reload, or shutdown, the container calls `destroy()` so the servlet can release resources it owns. For example, a servlet may shut down an executor it created, stop a scheduler, close file handles, or release external client connections.

`destroy()` should not wait indefinitely. An application needs timeouts for background tasks and a cooperative shutdown mechanism. The container cannot guarantee releasing every resource created by the application if the application does not manage their lifecycles.

### 5.4. Filters and ServletContext Listeners

Filters also have an initialization, processing, and destruction lifecycle: `init(FilterConfig)`, `doFilter()`, and `destroy()`. Application listeners receive callbacks for Servlet events, for example:

- `ServletContextListener.contextInitialized()` when the web application is initialized.
- `ServletContextListener.contextDestroyed()` when the web application is about to shut down.
- `ServletRequestListener` receives request start/end events if registered.
- `HttpSessionListener` receives session creation/destruction events.

These callbacks belong to the Servlet API and application lifecycle. They are not Tomcat's `LifecycleListener`.

## 6. LifecycleListener and Lifecycle Events

Tomcat provides `LifecycleListener` so extensions or configured listeners receive notifications when a Lifecycle object changes state. The listener receives a `LifecycleEvent` containing the source object and event type.

Some common event types:

| Event | Timing |
|---|---|
| `before_init` | Before the component initializes |
| `after_init` | After initialization completes |
| `before_start` | Before start logic |
| `start` | During start, when the component fires the start event |
| `after_start` | After start completes |
| `before_stop` | Before stop logic |
| `stop` | During stop |
| `after_stop` | After stop completes |
| `before_destroy` | Before destroy |
| `after_destroy` | After destroy completes |
| `periodic` | Periodic event from a component that supports it |

Event names are represented by constants in `Lifecycle`; when writing listeners, use the corresponding constants instead of typing raw strings to avoid typos. Not every component type emits every event in every version.

Illustrative Java listener example:

```java
import org.apache.catalina.Lifecycle;
import org.apache.catalina.LifecycleEvent;
import org.apache.catalina.LifecycleListener;

public final class AuditLifecycleListener implements LifecycleListener {
    @Override
    public void lifecycleEvent(LifecycleEvent event) {
        Lifecycle source = event.getLifecycle();
        String component = source.getClass().getSimpleName();
        String state = source.getStateName();
        String eventType = event.getType();

        // Log lifecycle metadata; avoid logging secrets or sensitive data.
        System.out.printf("component=%s event=%s state=%s%n",
                component, eventType, state);
    }
}
```

A listener configured at the Server level can be declared in `server.xml`:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <Listener className="org.apache.catalina.startup.VersionLoggerListener" />
    <!-- Other Services and components -->
</Server>
```

`VersionLoggerListener` is a built-in listener used to log version/runtime information at startup. If you write a custom listener, the class must reside in a class loader scope that Tomcat can use to load listeners; packaging depends on configuration scope. Listeners should execute quickly, not block startup/shutdown, and not throw unhandled exceptions in callbacks.

### 6.1. Distinguishing the Two Types of Listeners

| Listener Type | API | Scope |
|---|---|---|
| Lifecycle listener | `org.apache.catalina.LifecycleListener` | Tomcat internal components such as Server, Connector, or containers |
| Servlet context listener | `jakarta.servlet.ServletContextListener` (or `javax.servlet` in older versions) | A single web application |
| Servlet request listener | `jakarta.servlet.ServletRequestListener` | Request lifecycle within a web application |
| Session listener | `jakarta.servlet.http.HttpSessionListener` | Session creation/destruction within a web application |

A `LifecycleListener` can observe Context start/stop, whereas `ServletContextListener` runs along the web application lifecycle. Choose the right API for your goal: observing the container or initializing application resources.

### 6.2. Background Processing and Periodic Events

Some containers have a mechanism to run periodic background work via `backgroundProcess()`. This mechanism is used for maintenance tasks that do not need to run on every request, such as health checks or periodic tasks of resource management components. On supporting containers, `backgroundProcessorDelay` controls the interval between background processor runs; exact values and inheritance scopes should be verified for the container type and Tomcat version.

During background processing, the component may emit `PERIODIC_EVENT` for LifecycleListeners to observe. Periodic callbacks should not be used for heavy or blocking tasks because they can impact container maintenance operations. Long-running business tasks should be managed by an application-owned scheduler with a clear shutdown mechanism tied to the Context lifecycle.

## 7. Starting, Stopping, and Reloading an Application

A Context can be started when Tomcat starts, when auto-deployment detects a new application, or when an application is deployed via administrative tools. A Context can also be stopped/reloaded independently without stopping the entire Server, depending on administration methods and configuration.

Reloading usually means stopping the current Context and recreating or restarting the application from the existing configuration/artifact. This can create a new class loader. Reloading is useful when changing an application in suitable environments, but it does not replace a controlled release process for production; reloading can lose in-memory sessions, interrupt requests, and create downtime while the application is unavailable.

Before reloading, consider:

- Are there long-running requests or background tasks executing?
- Are sessions stored in memory, a persistent manager, or an external system?
- Does the application close pools, schedulers, threads, and resources in destruction callbacks?
- Has the new artifact been tested and is a rollback artifact available?
- Do health checks and the load balancer remove the instance from traffic during reload?

## 8. Orderly Tomcat Shutdown

Shutting down properly helps prevent requests from being cut off mid-flight, reduces data write errors, and allows applications to release resources. Tomcat can be stopped via scripts, a service manager, or an appropriate management mechanism.

In a standard installation, `shutdown.sh`/`shutdown.bat` sends a command to the shutdown port configured in the `Server` element. This mechanism is separate from the Connector's HTTP/HTTPS ports. If the shutdown port is disabled or unreachable, the shutdown script may not work; in that case, use the service manager or appropriate process management procedure. Do not send arbitrary shutdown strings to open ports on untrusted networks.

A logical shutdown procedure typically consists of:

1. Receiving the stop command from an administrator or service manager.
2. Stopping acceptance of new requests or pausing Connectors via the appropriate mechanism.
3. Allowing in-flight requests to complete within the timeout configured at the proxy/container/orchestrator.
4. Stopping Connectors and runtime components according to the Service/Server lifecycle.
5. Stopping Contexts, invoking application destruction callbacks, closing resources, and stopping child components.
6. Releasing final resources and terminating the JVM process.

The exact internal sequence can differ by version and shutdown method. In particular, an OS signal that forces process termination (e.g., forceful kill) is not equivalent to an orderly `stop()`/`destroy()`. In production deployments, configure appropriate shutdown timeouts and only force-terminate after evaluating the impact.

### 8.1. Graceful Shutdown and In-Flight Requests

Graceful shutdown is usually a coordination between the load balancer/orchestrator and Tomcat: first remove the instance from receiving new traffic; then instruct Tomcat to stop; wait for in-flight requests to finish within a time window; finally terminate the JVM. Tomcat cannot guarantee draining every request indefinitely on its own, especially when clients hold long connections, WebSockets remain open, or the application runs tasks without timeouts.

For WebSockets, SSE, streaming responses, or long requests, a dedicated policy is needed: notify clients, bound drain time, migrate connections, or allow clients to reconnect. `stop()` does not replace an application protocol for handing off active sessions.

## 9. Lifecycle Errors and Diagnosis

### 9.1. Connector Fails to Start

Symptoms: Tomcat starts but the expected port is not listening, or startup reports a ProtocolHandler error.

Checks:

- Startup logs for port bind errors, bind addresses, or ports already in use.
- `server.xml` configuration, TLS keystore, certificates, and Connector attributes.
- Java runtime, native libraries, and ProtocolHandler compatibility.
- Connector/ProtocolHandler state via logs or JMX if enabled.

### 9.2. Context or Application Fails to Start

Symptoms: Tomcat process is running and Connector accepts connections, yet an application returns 404/503 or does not appear in the application list.

Checks:

- Host/Context deployment logs and application stack traces.
- Whether the WAR has a valid structure, compatible Servlet/Jakarta version, and complete dependencies.
- `web.xml`, Context descriptor, listeners, filters, servlet init, and JNDI Resources.
- Permissions to read the artifact, write to `work`/`temp`, and connect to databases/dependent services.

### 9.3. Stop Hangs or JVM Does Not Exit

Symptoms: The stop script sent the request, but the process still exists.

Checks:

- The last log entries indicating which component is stopping.
- Thread dumps to find live application threads, schedulers, executors, or third-party library threads.
- Whether `contextDestroyed()`, `destroy()`, and listener callbacks block indefinitely.
- Whether background tasks have cancellation, interrupt handling, and timeouts.
- Whether JDBC drivers, logging appenders, HTTP clients, and resource pools are closed.

Do not delete PID files or kill the process just to hide symptoms. First determine why the JVM is still running and which resources keep it alive; if forced termination is unavoidable, record the cause and verify data integrity afterward.

### 9.4. Repeated Reloads Cause Memory Leaks

Symptoms: With each reload, heap usage or class loader count grows, and memory leak warnings appear.

Checks:

- Whether application-created threads are stopped.
- Whether ThreadLocals are removed.
- Whether globally registered JDBC drivers are deregistered when the application stops.
- Whether logging frameworks, timers, caches, and native libraries hold references to the old class loader.
- Whether listeners and destroy callbacks actually release resources.

Tomcat can detect and warn about some common leak scenarios, but it cannot fix every reference leak caused by an application or library.

## 10. Monitoring Lifecycle in Operations

Several sources of information help observe lifecycle state:

| Source | Used to Verify |
|---|---|
| Catalina logs | Timestamps of Server/Service/Connector start/stop, initialization errors, and deploy errors |
| Host/Context logs | Which applications started/stopped/reloaded and failure reasons |
| JMX | MBean state and attributes when Tomcat has JMX enabled; scope depends on MBeans and version |
| Service manager | Whether the process is running, stopped, restarted, or timed out on shutdown |
| Health check/load balancer | Whether the instance receives traffic and the application is actually ready |
| Thread dump/JVM metrics | Which threads keep the JVM alive, deadlocks, exhausted pools, or unstopped background tasks |

Do not rely solely on the Java process still existing to conclude an application is ready. Server may be running while a Context is failed; conversely, an application may appear active while an auxiliary component has not yet been exercised. Health checks should verify meaningful business endpoints and critical dependencies at an appropriate level.

## 11. Example Safe Deployment and Stop Procedure

Suppose a `catalog` application is running behind a load balancer and needs a new WAR version deployed:

1. Build and test the new WAR; retain the current artifact for rollback.
2. Put the instance into a state that receives no new traffic at the load balancer.
3. Wait for short requests to finish; apply drain limits for long requests and streaming connections.
4. Perform the deploy/reload using the chosen mechanism, or stop the instance per the release procedure.
5. Monitor Context logs: class loader, listeners, filters, and servlets must initialize successfully.
6. Verify the health endpoint, database connectivity, sessions, and a critical business flow.
7. Only bring the instance back into the load balancer after the application is ready.
8. If startup fails, keep the instance out of traffic, collect logs, and roll back the artifact/configuration as planned.

This workflow shows that lifecycle is part of release operations. Successful start at the Server level is not enough; Context and application functionality must be verified. Successful stop at the JVM level also needs to be checked alongside the data and external connections the application uses.

## 12. Key Takeaways

- `init()` prepares resources; `start()` activates operations; `stop()` halts operations in an orderly way; `destroy()` ends the object lifecycle.
- `LifecycleState` helps identify which stage a component is in; `FAILED` requires investigation via logs and specific component state.
- Server/Service/Engine/Host/Context/Wrapper and Connector have coordinated lifecycles based on ownership/dependency relationships.
- Servlet lifecycle (`init`, `service`, `destroy`) and ServletContext callbacks belong to the application lifecycle, distinct from Tomcat's internal Lifecycle.
- Graceful shutdown requires coordinating stopping new traffic, draining requests, stopping applications, and releasing resources; forceful kill does not replace an orderly shutdown.
- Applications must manage the threads, timers, pools, and resources they create so that stop/reload does not leak memory or keep the JVM alive.

By understanding lifecycles at both the container level and the application level, you can read logs at the right point in time, pinpoint components causing startup/shutdown failures, and design safer Tomcat deployments in production.
