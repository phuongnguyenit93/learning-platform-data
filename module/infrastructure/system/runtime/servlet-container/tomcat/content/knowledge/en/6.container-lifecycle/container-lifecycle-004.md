# LifecycleListener and Extending Lifecycle Behavior

Apache Tomcat manages the lifecycle of many components from Server, Service, Connector, Engine, Host, and Context down to Wrapper. Each component is initialized, started, stopped, and destroyed through ordered phases. Tomcat provides the **Lifecycle** mechanism to represent those phases and emit events when state changes.

LifecycleListener is an extension point that allows another component to observe lifecycle events. Using listeners, administrators or developers can record startup times, prepare auxiliary resources, monitor application shutdown, or integrate management behaviors suited to each phase.

It is important to understand the scope of this mechanism accurately: LifecycleListener belongs to Tomcat's own API, operates at the container component level, and does not replace standard Jakarta Servlet listeners used within web applications.

## 1. Lifecycle of a Tomcat Component

### 1.1. What Is Lifecycle?

In Tomcat, components that manage lifecycles implement the org.apache.catalina.Lifecycle interface. This interface defines basic operations and contracts such as:

- init(): initializes the component and required resources before running.
- start(): transitions the component into an active state.
- stop(): stops operation and releases runtime resources.
- destroy(): destroys the component after it has stopped.
- getState() and getStateName(): read the current state.
- addLifecycleListener(): registers a listener to receive events.
- removeLifecycleListener(): unregisters a registered listener.
- findLifecycleListeners(): lists currently registered listeners.

Lifecycle is a Tomcat mechanism. It is not part of the Jakarta Servlet API, and not every Java class in an application automatically participates in the Tomcat lifecycle.

### 1.2. Components with Lifecycles

Many components in the Catalina tree implement Lifecycle. For example:

| Component | Scope | Example Activity |
|---|---|---|
| Server | Entire Tomcat process | Initializes and stops Services |
| Service | Group of Connectors and Engine | Manages components belonging to the Service |
| Connector | Connection acceptance point | Opens and closes network endpoints |
| Engine | Host-level request processor | Routes requests to Hosts |
| Host | Virtual host | Manages Contexts belonging to the Host |
| Context | A single web application | Deploys and stops a WAR |
| Wrapper | A servlet within an application | Manages servlet configuration and instance |

Not every component type emits the exact same set of events or transitions states at the exact same timing. Exact behavior depends on the implementation and Tomcat version.

### 1.3. Common States

A component typically goes through the following main states:

| State | Meaning |
|---|---|
| NEW | Object was just created, not yet initialized |
| INITIALIZING | Currently performing initialization |
| INITIALIZED | Initialized |
| STARTING_PREP | Preparing to start |
| STARTING | Starting up |
| STARTED | Started and ready within the component's scope |
| STOPPING_PREP | Preparing to stop |
| STOPPING | Stopping |
| STOPPED | Stopped |
| DESTROYING | Destroying |
| DESTROYED | Destroyed |
| FAILED | Lifecycle process encountered an error and component is in error state |

Conceptual diagram:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> INITIALIZING
    INITIALIZING --> INITIALIZED
    INITIALIZED --> STARTING_PREP
    STARTING_PREP --> STARTING
    STARTING --> STARTED
    STARTED --> STOPPING_PREP
    STOPPING_PREP --> STOPPING
    STOPPING --> STOPPED
    STOPPED --> DESTROYING
    DESTROYING --> DESTROYED
    STARTING --> FAILED
    STOPPING --> FAILED
~~~

This is an educational diagram of the common flow. Some components may have intermediate states or different transitions; do not assume every component passes through the exact same sequence identically.

### 1.4. Why Distinguish start and initialized?

Initialization and starting are two distinct phases.

- init typically prepares structures, reads configuration, and creates required objects.
- start activates runtime operations, such as opening endpoints or beginning request processing.
- stop halts runtime operations, though the component may still exist in the STOPPED state.
- destroy releases remaining resources and terminates the object's lifecycle.

This distinction is useful when writing listeners. An action that only needs to run once when creating a component may fit the init phase. An action that should only happen when the component is truly active fits better in the start phase. Similarly, resources used only while running should be stopped before or during stop.

## 2. Lifecycle Events and LifecycleListener

### 2.1. What Is a Lifecycle Event?

When a component transitions through lifecycle phases, Tomcat can emit a LifecycleEvent. The event contains information about:

- The component emitting the event, retrievable via getLifecycle().
- The event type, retrievable via getType().
- Additional event-specific data, retrievable via getData().

LifecycleEvent is the object carrying the information. LifecycleListener is the interface that receives and processes that information.

### 2.2. The LifecycleListener Interface

A custom listener implements org.apache.catalina.LifecycleListener and implements the lifecycleEvent() method:

~~~java
public interface LifecycleListener {
    void lifecycleEvent(LifecycleEvent event);
}
~~~

Tomcat invokes this method when the component to which the listener is registered fires an event. The listener can inspect the event type, identify the source component, and perform the corresponding action.

For example, the same listener attached at the Server level receives events from Server. If configured at the Context level, the listener observes that Context's lifecycle. Observation scope depends on where the listener is registered.

### 2.3. Common Events

Event names are defined by constants in Lifecycle. Some common types:

| Event | General Timing | What an Extension Can Do |
|---|---|---|
| BEFORE_INIT_EVENT | Before init | Record start of initialization |
| AFTER_INIT_EVENT | After init | Record component initialized |
| BEFORE_START_EVENT | Before start | Check preconditions or prepare auxiliary setup |
| START_EVENT | During start phase | Record start activity |
| AFTER_START_EVENT | After start | Record component started |
| BEFORE_STOP_EVENT | Before stop | Prepare to stop auxiliary tasks |
| STOP_EVENT | During stop phase | Record stop activity |
| AFTER_STOP_EVENT | After stop | Confirm component stopped |
| BEFORE_DESTROY_EVENT | Before destroy | Record start of resource release |
| AFTER_DESTROY_EVENT | After destroy | Record end of lifecycle |
| PERIODIC_EVENT | When component emits periodic event | Perform lightweight periodic checks |

Some versions or components also use events such as CONFIGURE_START_EVENT, CONFIGURE_STOP_EVENT, STARTING_EVENT, STOPPING_PREP_EVENT, and STOPPING_EVENT. Consult the API of the exact Tomcat version running before relying on a specific event.

Not all events appear for every component. Listeners should handle only the event types they actually need and ignore others.

### 2.4. What Information Can an Event Contain?

For example, upon receiving an event, a listener can read:

~~~java
Lifecycle component = event.getLifecycle();
String eventType = event.getType();
Object eventData = event.getData();

String componentName = component.getClass().getName();
~~~

eventData may be null or contain data depending on the event. Do not cast eventData based on a blanket assumption across all events. Read the data only when the specific event's documentation defines its type and meaning.

## 3. Where Does LifecycleListener Live in Tomcat?

### 3.1. Attaching Listeners to Container Components

Tomcat allows declaring listeners using the Listener element in container configuration. For example, attaching a listener to Server in server.xml:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">

    <Listener
        className="com.example.tomcat.StartupAuditListener" />

    <Service name="Catalina">
        <!-- Connector and Engine -->
    </Service>

</Server>
~~~

This example registers the listener at the Server level. The listener observes the lifecycle of the Server to which it is attached.

Depending on component type and configuration, listeners can also be declared at scopes such as Engine, Host, or Context. Choosing the right scope is important:

- Server: observes the overall lifecycle of the Tomcat instance.
- Engine: observes a single Engine.
- Host: observes a single virtual host.
- Context: observes a specific web application.

Do not place a listener at a broader scope than needed. A listener attached to Server observes Server's lifecycle; it does not automatically receive events emitted by Engine, Host, or Context. To observe those components, register listeners at each corresponding scope.

### 3.2. Listener Classes Must Be on Tomcat's Classpath

Listeners declared in server.xml are loaded by Tomcat during container configuration. Therefore, the listener class must be available to the class loader used to load container components.

A common deployment method is packaging the listener as a JAR and placing it in:

~~~text
$CATALINA_BASE/lib/
~~~

Tomcat can also load libraries from CATALINA_HOME/lib, but libraries placed under HOME may be shared by multiple instances using the same installation. If a listener is intended for only one instance, BASE/lib is usually the more appropriate scope.

Do not place the listener JAR solely inside a WAR's WEB-INF/lib and expect a Listener element in server.xml to find that class. WEB-INF/lib belongs to the web application's class loader; container-level listeners are loaded earlier or outside the application's class loader scope.

When compiling a custom listener, you can declare the Tomcat Catalina dependency with provided scope to use the API at compile time without bundling container libraries into the listener JAR:

~~~xml
<dependency>
    <groupId>org.apache.tomcat</groupId>
    <artifactId>tomcat-catalina</artifactId>
    <version>11.0.x</version>
    <scope>provided</scope>
</dependency>
~~~

Replace the illustrative version with your target Tomcat version. Because LifecycleListener is a Tomcat-specific API, compile and test against a compatible version; do not treat it as a portable API across all servlet containers.

### 3.3. Configuration Listeners vs. Application Listeners

A listener configured in server.xml can execute before web applications are deployed. That listener serves container-level behavior.

By contrast, ServletContextListener is registered within a web application and only receives callbacks during the web application's lifecycle. It belongs to the Jakarta Servlet API and is usually declared via annotation or web.xml.

The two listener types serve two distinct scopes. Choosing the right type avoids coupling ordinary application source code to Tomcat-specific APIs.

## 4. Writing a Custom LifecycleListener

### 4.1. Example Objective

Suppose an operations team wants to record when a Tomcat component starts and stops. The listener will log the component's class name along with the event type to Java Util Logging.

The listener only observes and logs. It does not alter Connector configuration, intercept requests, or spawn background threads.

### 4.2. Listener Source Code

~~~java
package com.example.tomcat;

import java.util.logging.Logger;

import org.apache.catalina.Lifecycle;
import org.apache.catalina.LifecycleEvent;
import org.apache.catalina.LifecycleListener;

public final class StartupAuditListener implements LifecycleListener {

    private static final Logger LOGGER =
            Logger.getLogger(StartupAuditListener.class.getName());

    public StartupAuditListener() {
        // Constructor performs no heavy work.
    }

    @Override
    public void lifecycleEvent(LifecycleEvent event) {
        String type = event.getType();
        Lifecycle component = event.getLifecycle();

        if (Lifecycle.BEFORE_START_EVENT.equals(type)
                || Lifecycle.AFTER_START_EVENT.equals(type)
                || Lifecycle.BEFORE_STOP_EVENT.equals(type)
                || Lifecycle.AFTER_STOP_EVENT.equals(type)) {

            LOGGER.info(() ->
                    "component=" + component.getClass().getName()
                    + ", lifecycleEvent=" + type);
        }
    }
}
~~~

Key points in the example:

- The class implements Tomcat's LifecycleListener.
- lifecycleEvent is the callback invoked by Tomcat.
- getType() indicates the event type.
- getLifecycle() identifies the object emitting the event.
- The listener only handles the four events it cares about.
- Logger records events without relying on System.out.

In real environments, you can include an instance identifier or component name if the extension has a reliable way to obtain it. Avoid logging sensitive data or entire configurations containing secrets.

### 4.3. Packaging and Deployment

Basic deployment workflow:

1. Create a small Java project containing the listener class.
2. Declare the tomcat-catalina dependency matching the target version with provided scope.
3. Compile and package the class into a JAR.
4. Place the JAR into CATALINA_BASE/lib of the target instance.
5. Add a Listener element with className matching the fully qualified class name in server.xml.
6. Start or restart the instance according to operational procedures.
7. Check logs to confirm the class loaded and events fired.

If Tomcat reports class not found, check the package, class name, JAR location, and file permissions. If class or method linkage errors occur, check which Tomcat version the JAR was compiled against and whether multiple API versions are inadvertently loaded.

### 4.4. Illustrative Log Output

When Server starts, the listener may log entries like:

~~~text
INFO: component=org.apache.catalina.core.StandardServer,
lifecycleEvent=before_start

INFO: component=org.apache.catalina.core.StandardServer,
lifecycleEvent=after_start
~~~

When stopping:

~~~text
INFO: component=org.apache.catalina.core.StandardServer,
lifecycleEvent=before_stop

INFO: component=org.apache.catalina.core.StandardServer,
lifecycleEvent=after_stop
~~~

Actual class names and event counts depend on the component, configuration, and version. If the same listener class is declared at multiple scopes, each listener instance logs events for the component to which it is attached; the example above only illustrates StandardServer events.

## 5. Using LifecycleListener to Extend Behavior

### 5.1. Lifecycle Observation and Auditing

A common use case is recording milestones:

- Instance begins initializing.
- Server or Context starts.
- Connector starts accepting connections.
- Application stops for redeployment.
- Component is destroyed.

This information aids startup incident investigation, deployment timestamp correlation, and component shutdown sequence analysis.

Log both the component type and event type clearly. Logging only a single "Tomcat started" line may be insufficient when an instance hosts multiple Hosts and Contexts.

### 5.2. Preparing Auxiliary Resources

A listener can initialize auxiliary resources when a component is about to operate, provided those resources genuinely belong to the listener's responsibility.

Examples:

- Checking the presence of an external configuration file.
- Initializing a lightweight internal adapter.
- Registering instance status with a local management component.
- Preparing a resource used only while the component is active.

Distinguish precondition checks from executing business work. A listener should not become the place that initializes every dependency for every application.

### 5.3. Cleanup on Stop

When a component stops, the listener can release resources it created—for example, closing a handle, unregistering locally, or shutting down an executor it owns.

The golden rule is to release only resources managed by the listener. Never close connection pools, executors, or resources owned by applications or other parts of the container.

If resources must be cleaned up even when startup fails mid-way, design cleanup logic to be safely idempotent and handle partially initialized state.

### 5.4. Periodic Tasks

Some Lifecycle components can emit PERIODIC_EVENT during background operations. A listener can use this event for lightweight checks such as updating a metric or verifying local state.

Do not treat PERIODIC_EVENT as a precise scheduler. The firing interval depends on background processing mechanisms and component configuration. Do not use it for deadlines, business schedules, or tasks requiring guaranteed single execution.

If a dedicated scheduler is needed, manage the full executor lifecycle: creation, stopping new submissions, awaiting or canceling running tasks, and releasing threads when the component stops.

### 5.5. Limitations of Listeners

LifecycleListener observes events and executes callbacks. It does not automatically:

- Replace internal logic of StandardServer, StandardContext, or Connector.
- Inject processing into individual HTTP requests.
- Replace Filters or Valves.
- Manage servlet lifecycles under the Jakarta Servlet API.
- Create a new application deployment mechanism.
- Guarantee an external task succeeded solely because a callback was invoked.

To intercept requests, consider Filter or Valve at the appropriate scope. To implement authentication, consider Realm or an appropriate security mechanism. To integrate application logic, use application or framework APIs instead of placing all business logic into a lifecycle listener.

## 6. Distinguishing Listener Types in the Tomcat Ecosystem

The word "listener" appears across multiple layers. They do not share the same interface and do not receive the same event types.

| Type | API | Scope | Purpose |
|---|---|---|---|
| LifecycleListener | org.apache.catalina.LifecycleListener | Tomcat components | Observe init/start/stop/destroy |
| ContainerListener | org.apache.catalina.ContainerListener | Catalina Container tree | Receive events about containers or children added/removed |
| ServletContextListener | jakarta.servlet.ServletContextListener | A web application | Receive callbacks when ServletContext initializes and is destroyed |
| ServletRequestListener | jakarta.servlet.ServletRequestListener | An HTTP request | Receive callbacks when requests start and end in a web application |
| HttpSessionListener | jakarta.servlet.http.HttpSessionListener | An HTTP session | Receive callbacks when sessions are created and destroyed |
| ServletContextAttributeListener | jakarta.servlet.ServletContextAttributeListener | ServletContext attributes | Track attribute additions, changes, and removals |

### 6.1. LifecycleListener vs. ContainerListener

LifecycleListener observes lifecycle state transitions of a component. ContainerListener observes events of the Container tree, such as a child container being added or removed.

Examples:

- Server begins operating: LifecycleListener is appropriate.
- A Context is added to a Host: ContainerListener may be appropriate.
- A web application initializes its ServletContext: ServletContextListener is appropriate.

Do not use LifecycleListener to infer every structural change in the container tree if the specific event belongs to ContainerListener.

### 6.2. LifecycleListener vs. ServletContextListener

ServletContextListener is the standard Jakarta Servlet listener:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationStartupListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        // Prepare resources scoped to the web application.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // Release resources managed by the application.
    }
}
~~~

This listener is registered inside the application—for example, using @WebListener or declaring it in WEB-INF/web.xml. It is suited for initializing or cleaning up resources belonging specifically to the web application.

There is no need to use org.apache.catalina.LifecycleListener merely to know when an application initializes its ServletContext. ServletContextListener provides a standard callback and reduces coupling to Tomcat-specific APIs.

### 6.3. Choosing the Right Extension Point

Use this decision table:

| Need | Suitable Extension Point |
|---|---|
| Track Server/Context start and stop | LifecycleListener |
| Track child Containers added or removed | ContainerListener |
| Initialize resources for a web application | ServletContextListener |
| Inspect or transform HTTP request/response at the app layer | Servlet Filter |
| Intercept requests at the Catalina/container layer | Valve |
| Authenticate identity via a Realm | Realm and security configuration |
| Manage shared resources via JNDI | Naming Resources and appropriate resource management |

Choose the extension point based on where the event occurs and who owns the resources. This reduces coupling and avoids using Tomcat-specific APIs in business logic.

## 7. Built-in LifecycleListeners in Tomcat

Tomcat ships several listeners for operations. Common examples in configuration documentation:

| Listener | General Role |
|---|---|
| VersionLoggerListener | Logs Tomcat version and environment information at startup |
| JreMemoryLeakPreventionListener | Performs safeguards to prevent JRE-related memory leaks |
| GlobalResourcesLifecycleListener | Initializes or integrates global JNDI resources |
| ThreadLocalLeakPreventionListener | Helps mitigate ThreadLocal leak risks when applications stop and restart |

Example configuration of built-in listeners:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">

    <Listener
        className="org.apache.catalina.startup.VersionLoggerListener" />

    <Listener
        className="org.apache.catalina.core.JreMemoryLeakPreventionListener" />

    <Service name="Catalina">
        <!-- Other components -->
    </Service>

</Server>
~~~

The example illustrates declaration syntax. Before enabling a built-in listener, read the documentation for your exact version to understand configuration placement, supported attributes, and side effects. Do not add every built-in listener to every environment just because they exist.

## 8. Event Ordering and Operational Considerations

### 8.1. Registration Timing Determines Which Events Can Be Received

If a listener is declared in configuration before the component initializes, it can receive early events for that component.

If a listener is registered via addLifecycleListener() after the component has already initialized or started, past events are not replayed. It will only receive subsequent events after registration.

Therefore, to observe BEFORE_INIT_EVENT or BEFORE_START_EVENT, register the listener early enough. For listeners declared in server.xml, choose the right component and configuration placement.

### 8.2. Callbacks Run Synchronously on the Event-Emitting Thread

Lifecycle callbacks are typically invoked while the component executes state transitions. Thus, listeners can directly affect startup or shutdown duration.

Avoid doing the following inside callbacks:

- Calling network services with long timeouts.
- Waiting indefinitely on a database or message broker response.
- Running large queries or batch jobs.
- Waiting on another thread that may itself be waiting for lifecycle progress.
- Spawning background threads without a shutdown mechanism.
- Synchronously logging to a slow remote system.

If a callback takes too long, Tomcat startup or shutdown can be delayed. If a listener throws an unhandled exception, the state transition may be impacted depending on the emission point and implementation. Handle expected errors inside the listener, log sufficient context, and keep callbacks brief.

### 8.3. Idempotent Design

A listener may receive multiple event types within a single lifecycle and may be used across multiple components. Do not assume a callback is invoked only once for the entire process.

If a listener creates resources, manage state explicitly:

- Create the resource only if it does not already exist.
- Close only resources owned by the listener.
- Allow cleanup to run safely even if resources were only partially created.
- Handle scenarios where a component stops and starts again if the architecture permits.
- Never use a single global static variable to represent multiple Tomcat instances.

Idempotency prevents listeners from creating duplicate schedulers, registering twice, or closing resources multiple times.

### 8.4. Avoiding References That Cause Memory Leaks

A listener can outlive a web application if registered at the Server or Engine level. If the listener holds references to a stopped Context's class loader, ServletContext, application classes, or objects, it can prevent the garbage collector from reclaiming the class loader.

Do not store application references in static fields of a Server-level listener without clear justification. When an application stops, remove listeners or clear reference data if the listener dynamically registered callbacks for child objects.

### 8.5. Separating Logs by Responsibility

Listeners can use Java Util Logging or the configured logging system. Log:

- Event type.
- Component class name.
- Instance or context name if safely determinable.
- Timestamp.
- Processing outcome or error.

Do not log passwords, tokens, private keys, or full configurations containing secrets. Avoid logging every event at overly verbose levels in production if it generates excessive log volume.

## 9. Testing LifecycleListener

A custom listener should be tested from both angles: receiving the right events and not breaking the container lifecycle.

### 9.1. Configuration Checks

- Is the JAR in CATALINA_BASE/lib or an appropriate classpath location?
- Does the class have a public no-argument constructor?
- Does className in server.xml match the exact package and class?
- Is the Tomcat version used for compilation compatible with runtime?
- Are Tomcat API JARs accidentally bundled inside the listener JAR?

### 9.2. Behavior Checks

1. Start Tomcat and check startup event logs.
2. Confirm the listener logs the expected source component.
3. Stop Tomcat normally and check stop events.
4. If the listener is attached to Context, redeploy the application and observe Context events.
5. Restart the application to verify the listener does not create duplicate resources.
6. Confirm start/stop times do not increase abnormally.
7. Check logs for class loading errors and callback exceptions.

Do not intentionally make a listener throw exceptions in production to test resilience. If error testing is needed, perform it in a test environment and clearly measure its impact on component state.

### 9.3. Diagnosing Missing Events

| Symptom | Likely Cause | How to Check |
|---|---|---|
| ClassNotFoundException | JAR not on container classpath | Check BASE/lib and class name |
| NoClassDefFoundError | Missing dependency or incompatible API version | Check dependencies and runtime version |
| No event logs | Listener not configured or attached to wrong scope | Check server.xml and source component |
| Only stop events seen, no start events | Listener registered after component started | Register earlier |
| Tomcat starts slowly | Callback performs blocking work | Measure time and trim callback |
| Context reload increases memory | Listener retains reference to class loader or app resources | Check static references and cleanup |
| Events appear multiple times | Listener receives events from multiple components or repeated starts/stops | Log component class and event type |

## 10. Example Design of a Resource-Managing Listener

Suppose a listener needs to create a lightweight adapter when Server starts and close that adapter when Server stops. This example illustrates resource ownership principles; in production, the adapter must have timeouts and well-defined error behavior.

~~~java
package com.example.tomcat;

import java.util.logging.Level;
import java.util.logging.Logger;

import org.apache.catalina.Lifecycle;
import org.apache.catalina.LifecycleEvent;
import org.apache.catalina.LifecycleListener;

public final class ResourceLifecycleListener
        implements LifecycleListener {

    private static final Logger LOGGER =
            Logger.getLogger(ResourceLifecycleListener.class.getName());

    private ResourceAdapter adapter;

    @Override
    public synchronized void lifecycleEvent(LifecycleEvent event) {
        String type = event.getType();

        if (Lifecycle.AFTER_START_EVENT.equals(type)) {
            startAdapter();
        } else if (Lifecycle.BEFORE_STOP_EVENT.equals(type)) {
            stopAdapter();
        } else if (Lifecycle.AFTER_DESTROY_EVENT.equals(type)) {
            stopAdapter();
        }
    }

    private void startAdapter() {
        if (adapter != null) {
            return;
        }

        ResourceAdapter candidate = null;
        try {
            candidate = new ResourceAdapter();
            candidate.start();
            adapter = candidate;
            LOGGER.info("Resource adapter started");
        } catch (Exception ex) {
            if (candidate != null) {
                try {
                    candidate.close();
                } catch (Exception cleanupException) {
                    ex.addSuppressed(cleanupException);
                }
            }
            adapter = null;
            LOGGER.log(Level.SEVERE,
                    "Unable to start resource adapter", ex);
        }
    }

    private void stopAdapter() {
        if (adapter == null) {
            return;
        }

        try {
            adapter.close();
            LOGGER.info("Resource adapter stopped");
        } catch (Exception ex) {
            LOGGER.log(Level.WARNING,
                    "Unable to stop resource adapter cleanly", ex);
        } finally {
            adapter = null;
        }
    }
}
~~~

ResourceAdapter is an illustrative application-defined class, not a built-in Tomcat class. This example demonstrates several principles:

- Create the adapter only if it does not yet exist.
- Synchronize operations on internal state.
- Clean up when the component begins stopping and when destroyed.
- Do not allow expected exceptions to escape the callback unlogged.
- Do not create resources that the listener does not own.

In real systems, evaluate whether this resource should belong to Server, Service, or a single web application. If a resource serves only one application, ServletContextListener or the application framework's lifecycle is usually a more natural fit.

The example closes the temporary resource in the failure branch to prevent leaks if start fails mid-way. In real systems, ensure close() is safe after partial initialization and does not mask the original exception. All cleanup operations should be safe when called multiple times.

## 11. Process for Choosing and Deploying a LifecycleListener

Apply the following process when extending Tomcat lifecycle behavior:

1. **Identify the event to observe.** Is it Server initialization, Connector start, Context deploy, or application destroy?
2. **Choose the right extension point.** LifecycleListener for container lifecycle; ServletContextListener for application lifecycle; ContainerListener for container tree changes.
3. **Choose the registration scope.** Server, Engine, Host, or Context depending on the goal.
4. **Define resource ownership.** What is the listener responsible for creating and releasing?
5. **Keep callbacks brief.** Avoid network calls, databases, synchronous waits, and heavy tasks on the lifecycle thread.
6. **Package on the right classpath.** Place the JAR in BASE/lib and use a compatible API.
7. **Configure the Listener.** Declare className in the appropriate component's configuration.
8. **Test start/stop/reload.** Verify events, cleanup, idempotency, and response times.
9. **Monitor in production.** Watch logs, callback errors, startup times, and leftover resources after redeploy.

## 12. Conclusion

Lifecycle is the lifecycle contract for Tomcat components. It models the init, start, stop, and destroy phases while emitting events so extensions can observe those transitions.

LifecycleListener is Tomcat's container-level extension point. It is useful for auditing, observation, preparing auxiliary resources, and lifecycle-driven cleanup. Listeners must be registered at the right scope, placed on the container classpath, compatible with the Tomcat version, and implemented with short, idempotent callbacks.

When handling the lifecycle of a web application, consider ServletContextListener. When tracking changes in the Catalina tree, consider ContainerListener. When processing HTTP requests, use an appropriate Filter or Valve. Choosing the right mechanism makes extensions easier to operate and avoids unnecessary coupling to Tomcat internals.

## References

- [Apache Tomcat 11 API – Lifecycle](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Lifecycle.html): lifecycle interface, states, and event constants.
- [Apache Tomcat 11 API – LifecycleListener](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/LifecycleListener.html): listener callback contract.
- [Apache Tomcat 11 API – LifecycleEvent](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/LifecycleEvent.html): lifecycle event data and types.
- [Apache Tomcat 11 – Listeners Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/listeners.html): built-in listeners and configuration.
- [Jakarta Servlet API – ServletContextListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servletcontextlistener): standard listener for ServletContext lifecycle.
