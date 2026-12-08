# Listeners Tracking Application, Request, and Session Lifecycles

In a Java web application, many key events occur outside the moment a Servlet processes a specific request: the web application starts or stops, requests enter or leave application scope, sessions are created or expire, and attributes in context/request/session scopes are added, replaced, or removed. The Servlet API provides listener interfaces so applications can observe these events and act accordingly.

Listeners are part of the web application lifecycle managed by the servlet container. In Apache Tomcat, listeners are declared via annotations or the deployment descriptor, instantiated, and invoked at container-defined points. Using listeners properly helps manage resources, record activity, prepare application state, and clean up on shutdown. Misusing them can cause startup failures, increase request latency, leak threads, or introduce concurrency bugs in sessions.

This lesson belongs to the Servlet Lifecycle chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. It focuses on listeners tracking application, request, and session lifecycles—distinguishing event types, callback timing, registration methods, implementation examples, and production caveats.

## 1. What is a Listener?

A Listener is an object implementing one or more Servlet API event interfaces. The container invokes the listener's callback methods when corresponding events occur. Applications do not call listener callbacks manually like regular utility functions; Tomcat manages listener lifecycles and passes event objects containing relevant context.

Primary event categories:

- **Application lifecycle:** web application is initialized or about to stop.
- **Application attributes:** attributes in `ServletContext` are added, replaced, or removed.
- **Request lifecycle:** a request enters or exits the scope of a web application.
- **Request attributes:** attributes attached to a request change.
- **Session lifecycle:** an HTTP session is created or destroyed.
- **Session attributes:** attributes inside a session change.
- **Session object binding/activation:** an object is bound to or unbound from a session, or a session is passivated/activated in supported environments.
- **Session ID change:** a session identifier is rotated/changed.

Listeners vs. Filters and Servlets:

| Component | Role | How invoked |
|---|---|---|
| Listener | Observe lifecycle events or state changes | Container calls callback when event occurs |
| Filter | Inspect or transform requests/responses in a processing chain | Container invokes around requests matching URL/servlet mappings |
| Servlet | Handle endpoints and generate responses | Container calls `service`/`doGet`/`doPost` per request |

For example: a Filter can check authorization before a request reaches a Servlet; a `ServletContextListener` can initialize a shared component when the application deploys; an `HttpSessionListener` can track when sessions are created or destroyed.

## 2. Map of Listeners in the Servlet API

Common interfaces are summarized below. Package names depend on the API generation: Tomcat 9 uses `javax.servlet`; Tomcat 10 and later use `jakarta.servlet`.

| Listener interface | Event scope | Typical callbacks |
|---|---|---|
| `ServletContextListener` | Web application initialization and destruction | `contextInitialized`, `contextDestroyed` |
| `ServletContextAttributeListener` | `ServletContext` attribute changes | `attributeAdded`, `attributeReplaced`, `attributeRemoved` |
| `ServletRequestListener` | Request entering/leaving web application scope | `requestInitialized`, `requestDestroyed` |
| `ServletRequestAttributeListener` | Request attribute changes | `attributeAdded`, `attributeReplaced`, `attributeRemoved` |
| `HttpSessionListener` | HTTP session creation and destruction | `sessionCreated`, `sessionDestroyed` |
| `HttpSessionAttributeListener` | Session attribute changes | `attributeAdded`, `attributeReplaced`, `attributeRemoved` |
| `HttpSessionIdListener` | Session ID rotation/change | `sessionIdChanged` |
| `HttpSessionBindingListener` | Object bound/unbound from session | `valueBound`, `valueUnbound` |
| `HttpSessionActivationListener` | Session passivated/activated | `sessionWillPassivate`, `sessionDidActivate` |

The first three groups are commonly referred to as application, request, and session lifecycle listeners. Attribute listeners add state-change observation. Binding and activation listeners are callbacks implemented directly by objects stored in a session, rather than registered like application-level listeners.

## 3. ServletContextListener: web application lifecycle

`ServletContext` represents the shared environment of a web application inside a Tomcat Context. Each web application has its own `ServletContext`. A listener implementing `ServletContextListener` receives two callbacks:

- `contextInitialized(ServletContextEvent)`: invoked by the container when the web application is initialized.
- `contextDestroyed(ServletContextEvent)`: invoked when the web application is about to be destroyed, such as on undeploy or Tomcat shutdown.

High-level flow:

~~~mermaid
flowchart TD
    A[Tomcat deploys web application] --> B[Create ServletContext]
    B --> C[Initialize ServletContextListener]
    C --> D[contextInitialized]
    D --> E[Initialize filters and servlets]
    E --> F[Application ready for requests]
    F --> G[Undeploy, reload, or shutdown]
    G --> H[Destroy filters and servlets]
    H --> I[contextDestroyed]
    I --> J[Release application resources]
~~~

This diagram illustrates the conceptual order. Specific servlet initialization timing can depend on `load-on-startup`, configuration, and lazy initialization; context listeners execute during Context initialization before the application finishes startup.

### 3.1. ServletContextListener example

~~~java
package com.example.web;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationLifecycleListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        String environment =
                context.getInitParameter("app.environment");

        context.log("Starting application; environment=" + environment);

        // Initialize shared components scoped to the web application lifecycle.
        // Store objects in ServletContext if other components need them.
        context.setAttribute("applicationStarted", Boolean.TRUE);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        context.log("Stopping application");

        // Close executors, schedulers, or clients created by the application.
        // Ensure running tasks are stopped cleanly.
    }
}
~~~

This example shows accessing `ServletContext` and logging. In real applications, only instantiate resources the listener owns; if a library or framework already manages a resource's lifecycle, do not create duplicate copies and do not close container-managed resources.

### 3.2. Suitable work in contextInitialized

Use this callback to:

- Read context initialization parameters.
- Create shared registries or objects tied to the application lifecycle.
- Register internal management components.
- Validate required configuration before accepting traffic.
- Start a dedicated scheduler or executor if genuinely needed and paired with a shutdown mechanism.

Avoid turning `contextInitialized` into a place for long migrations, unbounded waits on external services, or loading massive datasets that prolong deploy times. If mandatory initialization fails, raise a clear error so the Context is not marked ready.

### 3.3. Suitable work in contextDestroyed

This callback is meant for releasing resources created by the web application:

- Shut down schedulers and executors.
- Close application-owned HTTP clients, connections, or file handles.
- Unsubscribe listeners/subscriptions registered with external systems.
- Remove global hooks or callbacks registered by the application.
- Wait for background tasks to finish within a bounded timeout.

Never wait indefinitely inside `contextDestroyed`. Shutdowns and undeploys have time limits; hung background tasks can stall stopping and pin the old classloader in memory.

## 4. ServletContextAttributeListener: tracking shared attributes

`ServletContext` can store attributes shared among Servlets, Filters, and Listeners in the same web application. `ServletContextAttributeListener` receives notifications when attributes are added, replaced, or removed:

- `attributeAdded(ServletContextAttributeEvent)`
- `attributeReplaced(ServletContextAttributeEvent)`
- `attributeRemoved(ServletContextAttributeEvent)`

Example:

~~~java
@WebListener
public class ContextAttributeAuditListener
        implements ServletContextAttributeListener {

    @Override
    public void attributeAdded(ServletContextAttributeEvent event) {
        event.getServletContext().log(
            "Context attribute added: " + event.getName()
        );
    }

    @Override
    public void attributeReplaced(ServletContextAttributeEvent event) {
        event.getServletContext().log(
            "Context attribute replaced: " + event.getName()
        );
    }

    @Override
    public void attributeRemoved(ServletContextAttributeEvent event) {
        event.getServletContext().log(
            "Context attribute removed: " + event.getName()
        );
    }
}
~~~

When an attribute is replaced, the event may return the old value via `getValue()`; do not assume the event's value is the newly assigned object. Check the API contract for your Servlet version.

Attribute listeners are useful for auditing state changes or integrating a simple registry. Do not log attribute values indiscriminately, as objects may contain personal data, tokens, or sensitive payloads. Log attribute names, event types, and permitted metadata.

`ServletContext` is shared within one web application, not across multiple applications or JVMs. To share state across Tomcat nodes, use an external system such as a database, cache, or message broker.

## 5. ServletRequestListener: request lifecycle

`ServletRequestListener` observes when a request enters and exits the scope of a web application:

- `requestInitialized(ServletRequestEvent)`: the request is about to enter application scope.
- `requestDestroyed(ServletRequestEvent)`: the request is about to exit application scope.

Request listeners are commonly used to:

- Generate or attach correlation IDs if none exist yet.
- Start/close a request timing context.
- Establish per-request diagnostic metadata.
- Collect high-level metrics on request counts or request scope lifetimes.

Example:

~~~java
@WebListener
public class RequestLifecycleListener
        implements ServletRequestListener {

    private static final String START_TIME =
            RequestLifecycleListener.class.getName() + ".start";

    @Override
    public void requestInitialized(ServletRequestEvent event) {
        long start = System.nanoTime();
        event.getServletRequest().setAttribute(START_TIME, start);
    }

    @Override
    public void requestDestroyed(ServletRequestEvent event) {
        Object value =
                event.getServletRequest().getAttribute(START_TIME);

        if (value instanceof Long start) {
            long elapsedNanos = System.nanoTime() - start;
            event.getServletContext().log(
                "Request scope duration ns=" + elapsedNanos
            );
        }
    }
}
~~~

This snippet uses Java 16+ pattern matching for `instanceof`. On older JDKs, use a standard check and cast. The duration measured here spans the entire time the request resides inside application scope per lifecycle callbacks; with asynchronous processing, understand repeated scope entries/exits and do not interpret this duration as single-thread CPU time.

### 5.1. Request listeners do not replace Filters

A request listener has no mechanism to halt a chain, return a response, or bypass a Servlet. If you need authentication, authorization, CORS, detailed request/response logging, or header modification, a Filter is usually the better tool.

Listeners only receive lifecycle notifications. They are not request-wrapping middleware like Filters.

### 5.2. Request scope and asynchronous processing

With Servlet asynchronous processing, a request can leave initial processing scope and re-enter application scope upon dispatch. Therefore, do not assume every HTTP request strictly produces a single `requestInitialized`/`requestDestroyed` pair across all async paths.

To observe async cycles, also use `AsyncListener`:

- `onComplete`: async cycle completed.
- `onTimeout`: async timeout occurred.
- `onError`: error during async processing.
- `onStartAsync`: request started a new async cycle.

Request listeners observe web application request scope; `AsyncListener` observes the dedicated lifecycle of `AsyncContext`. Both listener types complement each other.

## 6. ServletRequestAttributeListener: tracking request attributes

`ServletRequestAttributeListener` provides three callbacks:

- `attributeAdded(ServletRequestAttributeEvent)`
- `attributeReplaced(ServletRequestAttributeEvent)`
- `attributeRemoved(ServletRequestAttributeEvent)`

Example:

~~~java
@WebListener
public class RequestAttributeAuditListener
        implements ServletRequestAttributeListener {

    @Override
    public void attributeAdded(ServletRequestAttributeEvent event) {
        event.getServletContext().log(
            "Request attribute added: " + event.getName()
        );
    }

    @Override
    public void attributeReplaced(ServletRequestAttributeEvent event) {
        event.getServletContext().log(
            "Request attribute replaced: " + event.getName()
        );
    }

    @Override
    public void attributeRemoved(ServletRequestAttributeEvent event) {
        event.getServletContext().log(
            "Request attribute removed: " + event.getName()
        );
    }
}
~~~

This listener helps observe how frameworks or other components attach data to request scope. However, it can fire many times per request and generate heavy log volume. Avoid logging every attribute in production unless targeting a specific diagnostic goal.

## 7. HttpSessionListener: HTTP session lifecycle

`HttpSession` represents a client's working session in an application. A session is typically created when the application calls `request.getSession()` or `request.getSession(true)` and no valid session exists yet. Calling `request.getSession(false)` only retrieves an existing session without creating a new one.

`HttpSessionListener` has two callbacks:

- `sessionCreated(HttpSessionEvent)`: a new session was created.
- `sessionDestroyed(HttpSessionEvent)`: a session was destroyed, e.g., due to invalidation or timeout.

Example:

~~~java
@WebListener
public class SessionLifecycleListener
        implements HttpSessionListener {

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        HttpSession session = event.getSession();
        session.getServletContext().log(
            "Session created; id=" + session.getId()
        );
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        HttpSession session = event.getSession();
        session.getServletContext().log(
            "Session destroyed"
        );
    }
}
~~~

In production, avoid logging full session IDs, as they act as bearer credentials in many systems. If correlation in logs is required, use masked or hashed identifiers per security policy.

### 7.1. When is a session created?

Several operations can create sessions unexpectedly:

- Calling `request.getSession()` inside a Servlet or Filter.
- Frameworks creating sessions automatically to store security contexts or flash attributes.
- JSP pages creating sessions by default.
- Analytics or utility components calling `getSession()` merely to inspect state.

When you only want to check for an existing session, use `getSession(false)`. This prevents creating sessions for static requests or stateless endpoints, reducing unnecessary cookies and session state.

### 7.2. When is a session destroyed?

Sessions can be destroyed when:

- The application calls `HttpSession.invalidate()`.
- The session exceeds its configured inactivity timeout.
- The web application is undeployed/reloaded or the container shuts down per session management policy.
- A session manager or distributed store evicts the session.

Never assume `sessionDestroyed` triggers immediately when a user closes their browser. Closing a browser does not automatically send an invalidate command; sessions typically remain until timeout or explicit destruction.

### 7.3. Configuring session timeout

Timeout can be configured in `WEB-INF/web.xml` in minutes:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
~~~

A value of `30` means 30 minutes of inactivity per container session management rules. Zero or negative values carry special specification semantics; check your Servlet version and Tomcat configuration before using them. Avoid excessively long timeouts unless accompanied by session cleanup policies and risk controls.

## 8. HttpSessionAttributeListener: tracking state inside sessions

This listener receives three callbacks:

- `attributeAdded(HttpSessionBindingEvent)`
- `attributeReplaced(HttpSessionBindingEvent)`
- `attributeRemoved(HttpSessionBindingEvent)`

Example:

~~~java
@WebListener
public class SessionAttributeAuditListener
        implements HttpSessionAttributeListener {

    @Override
    public void attributeAdded(HttpSessionBindingEvent event) {
        event.getSession().getServletContext().log(
            "Session attribute added: " + event.getName()
        );
    }

    @Override
    public void attributeReplaced(HttpSessionBindingEvent event) {
        event.getSession().getServletContext().log(
            "Session attribute replaced: " + event.getName()
        );
    }

    @Override
    public void attributeRemoved(HttpSessionBindingEvent event) {
        event.getSession().getServletContext().log(
            "Session attribute removed: " + event.getName()
        );
    }
}
~~~

When an attribute is replaced, the `attributeReplaced` event may expose the previous value. Do not log session object contents by default; sessions frequently hold authentication info, user details, or private business data.

### 8.1. Session attributes are not automatically thread-safe

Multiple requests from the same client can execute concurrently and read/write the same session—for instance, when a user opens multiple tabs or a browser dispatches parallel requests. Attribute listeners observing changes do not make objects stored inside the session thread-safe.

Use immutable objects where suitable, synchronize complex state updates, or design atomic operations. Avoid placing a shared mutable `HashMap` in a session and assuming only one request touches it at a time.

## 9. HttpSessionBindingListener: objects aware of session binding

`HttpSessionBindingListener` differs from `HttpSessionAttributeListener`. It is implemented by the object stored inside the session itself. When the object is bound to or unbound from a session, the container invokes:

- `valueBound(HttpSessionBindingEvent)`
- `valueUnbound(HttpSessionBindingEvent)`

Example:

~~~java
import jakarta.servlet.http.HttpSessionBindingEvent;
import jakarta.servlet.http.HttpSessionBindingListener;

public class SessionResource
        implements HttpSessionBindingListener {

    @Override
    public void valueBound(HttpSessionBindingEvent event) {
        // Object was just bound to the session.
    }

    @Override
    public void valueUnbound(HttpSessionBindingEvent event) {
        // Object was unbound from the session or the session was destroyed.
        // Only release resources if this object truly owns them.
    }
}
~~~

Usage example:

~~~java
request.getSession().setAttribute(
    "sessionResource",
    new SessionResource()
);
~~~

Binding callbacks are useful when an object needs to react to entering or leaving a session. However, do not use session binding to hold an exclusive database connection per user. Sessions can be serialized, replicated, timed out, or outlive expectations; network resources belong in dedicated pools or services.

## 10. HttpSessionActivationListener: passivation and activation

Under certain session manager configurations, the container can passivate a session (persisting state to storage) and later activate it (restoring state). `HttpSessionActivationListener` lets session objects receive callbacks:

- `sessionWillPassivate(HttpSessionEvent)`: just before the session is passivated.
- `sessionDidActivate(HttpSessionEvent)`: just after the session is activated.

Example:

~~~java
import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;

public class UserSessionState
        implements HttpSessionActivationListener,
                   java.io.Serializable {

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        // Prepare state for serialization/passivation.
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        // Restore auxiliary state after activation.
    }
}
~~~

If the application uses session replication or a persistent session manager, objects inside the session must satisfy that mechanism's serialization requirements. Never store raw threads, sockets, JDBC connections, file handles, or objects tied to non-serializable classloaders directly in a session.

Activation listeners do not fire on every request. They apply solely to passivation/activation workflows used by the configured session manager. Inspect your Tomcat `Manager` type and configuration.

## 11. HttpSessionIdListener: tracking session ID changes

The Servlet API provides `HttpSessionIdListener` with the callback `sessionIdChanged(HttpSessionEvent event, String oldSessionId)`. This fires when a session ID rotates, such as during session fixation mitigation.

Example:

~~~java
@WebListener
public class SessionIdAuditListener
        implements HttpSessionIdListener {

    @Override
    public void sessionIdChanged(
            HttpSessionEvent event,
            String oldSessionId) {

        event.getSession().getServletContext().log(
            "Session identifier rotated"
        );
    }
}
~~~

Never log the full `oldSessionId` or the new ID in production logs. If auditing is needed, log the rotation event, timestamp, request/correlation ID, and a masked reference identifier.

Changing a session ID does not create a new session; it alters the identifier of an existing session. Therefore, do not equate `sessionIdChanged` with `sessionCreated` or `sessionDestroyed`.

## 12. Registering listeners in an application

Two common ways to declare listeners are the `@WebListener` annotation and the `<listener>` element in `WEB-INF/web.xml`.

### 12.1. Using @WebListener

~~~java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.ServletContextEvent;

@WebListener
public class StartupListener implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        event.getServletContext().log("Application initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().log("Application destroyed");
    }
}
~~~

The class is discovered when Tomcat processes annotations for the web application. Annotations fit well when the listener should be self-describing right alongside source code.

### 12.2. Declaring in WEB-INF/web.xml

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <listener>
        <listener-class>
            com.example.web.StartupListener
        </listener-class>
    </listener>

</web-app>
~~~

Descriptor declaration suits centralized configuration management in the artifact or when listener ordering must follow descriptor declaration order.

### 12.3. Do not register the same listener twice

If a class carries `@WebListener` and is also declared in `web.xml`, the application may end up with duplicate registrations depending on configuration and metadata-merging rules. Avoid duplicate declarations unless intentional. When a listener runs twice, startup work repeats—spawning duplicate schedulers, subscriptions, or registries.

If `web.xml` specifies `metadata-complete="true"`, annotation scanning for the web application is restricted per specification rules; annotation-only listeners may go undiscovered. When using `metadata-complete`, declare all needed components explicitly in the descriptor and test deployment.

## 13. Callback ordering and dependencies between listeners

Callback order matters when one listener creates a resource required by another listener.

Key principles:

- Listeners declared in `web.xml` are initialized in the order they appear in the descriptor.
- For context listeners, `contextInitialized` runs during web application startup; `contextDestroyed` runs on shutdown.
- When the container calls `contextDestroyed`, applications should clean up in reverse order of their initialization dependencies.
- Do not rely on arbitrary ordering across classes discovered via annotations if strict initialization dependencies exist.
- When deterministic ordering is required, declare listeners in `web.xml` and model dependencies explicitly.

For example: Listener A creates a shared client, and Listener B uses that client to register a subscription. During shutdown, the subscription must be canceled before closing the client. Without controlled order, Listener B might call an already-closed client.

Do not treat listener order as a general-purpose dependency injection container. When many components have complex interdependencies, a framework lifecycle or a single application bootstrap manager is far easier to control.

## 14. Listeners can be invoked concurrently

Listeners are not guaranteed single-threaded access. After web application startup completes, multiple requests can concurrently trigger:

- `ServletRequestListener`.
- `ServletRequestAttributeListener`.
- `HttpSessionListener` across distinct sessions.
- `HttpSessionAttributeListener` when parallel requests mutate a session.
- `ServletContextAttributeListener` if multiple threads modify context attributes simultaneously.

Therefore:

- Do not store unsynchronized request/session data in mutable listener fields.
- Use thread-safe counters like `LongAdder` or `AtomicLong` when counting events.
- Avoid slow I/O inside request callbacks.
- Never retain `ServletRequest` or `HttpSession` references in long-lived global collections.
- Never assume session callbacks fire only once or strictly in user request order.

Request counter example:

~~~java
@WebListener
public class RequestCounterListener
        implements ServletRequestListener {

    private final java.util.concurrent.atomic.LongAdder count =
            new java.util.concurrent.atomic.LongAdder();

    @Override
    public void requestInitialized(ServletRequestEvent event) {
        count.increment();
    }

    public long getCount() {
        return count.sum();
    }
}
~~~

This counter reflects a single JVM and web application lifecycle. Across multiple Tomcat nodes, each node keeps its own count. Cluster-wide aggregation requires a metrics backend or centralized observability system.

## 15. Listeners are not for unbounded background work

Common mistakes:

- Spawning manual threads in `contextInitialized` and forgetting to stop them in `contextDestroyed`.
- Calling external services without timeouts inside `requestInitialized`.
- Running heavy database queries on every `sessionCreated`.
- Retaining references to web application classes inside static threads or `ThreadLocal` variables of shared libraries.
- Logging entire session attributes, request parameters, or context attributes.

These practices slow deployments, raise latency, leak memory, and prevent old classloaders from being garbage-collected after reloads.

If a scheduler or executor is required, scope its lifecycle to the web application, configure I/O timeouts, and shut it down gracefully. Avoid JVM-global common pools or static executors unless lifecycle ownership is crystal clear.

## 16. Testing listeners in Tomcat

Test plans should verify both callback execution and resource release:

1. Deploy the WAR and confirm `contextInitialized` runs exactly once for the Context.
2. Send requests and verify `requestInitialized`/`requestDestroyed` are logged.
3. Add, replace, and remove request/context/session attributes to verify corresponding callbacks.
4. Call `getSession()` to verify `sessionCreated`; call `invalidate()` to verify `sessionDestroyed`.
5. Rotate the session ID via application mechanisms and verify `sessionIdChanged`.
6. If using passivation/activation, test with the real session manager and serialization configuration.
7. Undeploy or reload the application, confirming `contextDestroyed` runs and application-owned resources close.
8. Send concurrent requests to uncover race conditions in listeners and session attributes.
9. Verify listeners neither emit sensitive data to logs nor introduce abnormal latency.

In Tomcat, application logs typically go to Catalina/Host logs or an application-configured logger. Include timestamps and context paths to distinguish callbacks when multiple web applications share one instance.

## 17. Troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| `contextInitialized` not called | Listener unregistered, annotations not scanned, or class missing from WAR | Check `@WebListener`, `web.xml`, `metadata-complete`, and deploy logs |
| Listener runs twice | Declared in both annotation and `web.xml`, or Context deployed/reloaded twice | Check registrations, startup logs, and reload lifecycle |
| Tomcat process runs but one Context fails to start | Exception in `contextInitialized` or dependency init | Read Context logs and first stack trace |
| `contextDestroyed` leaves threads running | Missing executor handle or incomplete shutdown | Inspect thread dumps, executor lifecycle, and timeouts |
| `sessionCreated` spikes abnormally | Code calls `getSession()` on stateless requests | Locate session creation sites; use `getSession(false)` for read-only checks |
| `sessionDestroyed` does not fire on browser close | Browser sends no invalidate; session awaits timeout | Check session timeout and actual invalidation paths |
| Attribute listener floods logs | Listener logs every change under heavy load | Filter by attribute name, sample, and trim log verbosity |
| Session data suffers race conditions | Concurrent requests mutating shared session objects | Audit synchronization, immutable objects, and atomic operations |
| Activation/passivation errors | Session object is non-serializable or holds unrecoverable resources | Inspect object graphs and session manager configuration |
| Old classloader not garbage-collected | Threads, `ThreadLocal`, or callbacks retain application classes | Inspect thread dumps, cleanup logic, and shared libraries |

When a listener causes Context startup failure, inspect log exceptions to locate which callback threw. If inside `contextInitialized`, verify configuration and required dependencies. If inside a request listener, evaluate request impact and remove heavy logic from the callback.

## 18. Comprehensive example: managing a shared resource

Suppose a web application needs a shared HTTP client to call an internal service. Client lifecycle can be managed in a context listener:

~~~java
@WebListener
public class ClientLifecycleListener
        implements ServletContextListener {

    private static final String CLIENT_KEY =
            ClientLifecycleListener.class.getName() + ".client";

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        InternalApiClient client = InternalApiClient.create(
            context.getInitParameter("internal.api.base-url")
        );

        context.setAttribute(CLIENT_KEY, client);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        Object value = context.getAttribute(CLIENT_KEY);

        if (value instanceof InternalApiClient client) {
            client.close();
            context.removeAttribute(CLIENT_KEY);
        }
    }
}
~~~

This is an illustrative example; `InternalApiClient` is a hypothetical application class. Configure connect/read timeouts, connection pool limits, and shutdown behavior. If client initialization fails, treat it as an explicit startup failure rather than swallowing exceptions and letting the first request fail mysteriously.

A Servlet can retrieve the client from `ServletContext`:

~~~java
InternalApiClient client = (InternalApiClient)
        getServletContext().getAttribute(
            ClientLifecycleListener.class.getName() + ".client"
        );
~~~

If the client is managed by Spring or another framework, let that framework manage the bean lifecycle instead of creating a duplicate client in a listener. Every resource should have one clear owner.

## 19. Production checklist

Before shipping listeners to production, verify:

- [ ] The right listener interface is selected for application, request, session, or attribute events.
- [ ] Each listener is registered exactly once via `@WebListener` or `web.xml`.
- [ ] `metadata-complete` and annotation scanning are verified when using `web.xml`.
- [ ] Listener ordering is explicitly declared where startup dependencies exist.
- [ ] `contextInitialized` performs only essential startup tasks with I/O timeouts.
- [ ] `contextDestroyed` stops application-owned executors, schedulers, clients, and subscriptions.
- [ ] Request/session/context attribute listeners never log sensitive data.
- [ ] Listeners are safe under concurrent request or session callbacks.
- [ ] `getSession(false)` is used whenever creating a new session is unintended.
- [ ] Clear policies exist for session timeout, invalidation, and session ID rotation.
- [ ] Session objects meet serialization requirements if using replication/passivation.
- [ ] `AsyncListener` is used when tracking `AsyncContext` lifecycles.
- [ ] Deploy, reload, undeploy, shutdown, and concurrent request scenarios have been tested.
- [ ] No threads or callbacks retain the application classloader after undeploy.

## 20. Official references

- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): rules for listeners, events, sessions, and web application lifecycle.
- [Jakarta Servlet 6.0 API - ServletContextListener](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/servletcontextlistener): callbacks for initializing and destroying `ServletContext`.
- [Jakarta Servlet 6.0 API - ServletRequestListener](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/servletrequestlistener): callbacks when requests enter and leave application scope.
- [Jakarta Servlet 6.0 API - HttpSessionListener](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpsessionlistener): callbacks for session creation and destruction.
- [Apache Tomcat 10.1 - Application Developer's Guide](https://tomcat.apache.org/tomcat-10.1-doc/appdev/index.html): web application structure, deployment, and operating apps in Tomcat.

Java examples use the `jakarta.servlet` namespace targeting Tomcat 10.1/Servlet 6.0. If running Tomcat 9, replace `jakarta.servlet` packages with `javax.servlet` and verify matching APIs. Tomcat 10 and above use `jakarta.servlet`; do not mix the two namespaces in one application.

Listeners help applications react at the right moment to Context, request, and session lifecycles. Select listeners matching the exact event scope, keep callbacks brief and thread-safe, and release all application-owned resources when the Context stops. On Tomcat, verifying registration order, annotation scanning, session lifecycle, and reload cleanup prevents startup errors, session anomalies, and classloader leaks in production.
