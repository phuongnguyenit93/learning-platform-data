# Servlet Initialization, load-on-startup, and the init Method

Tomcat creates and initializes Servlets according to each web application's lifecycle. When a Servlet is created, the container invokes `init()` so the Servlet can receive configuration, prepare dependencies, and become ready to serve requests. Initialization timing can occur during application startup or be deferred until the first request, depending on the `load-on-startup` configuration.

Choosing the right initialization timing directly affects startup time, first-request latency, early error detection, and how the application manages resources. This lesson explains the Servlet creation process, the role of `ServletConfig`, how to configure `load-on-startup` via annotations and `web.xml`, initialization ordering rules, error handling in `init()`, and principles for keeping Servlets safe when multiple requests run concurrently.

## 1. Servlets in the web application lifecycle

A Servlet is not recreated for every request. For a standard Servlet declaration within a web application, Tomcat creates an instance on demand or per startup configuration, calls `init()` once for that instance, and reuses the instance to handle multiple requests. When the Context is undeployed, reloaded, or stopped, the container calls `destroy()` so the Servlet can release resources.

~~~mermaid
flowchart TD
    A["Tomcat deploys Web Application"] --> B["Read deployment metadata"]
    B --> C["Create ServletContext and application config"]
    C --> D{"load-on-startup?"}
    D -->|Value >= 0| E["Create instance during startup"]
    D -->|Negative or undeclared| F["Wait for first request"]
    E --> G["Call init(ServletConfig)"]
    F --> H["First request hits mapping"]
    H --> E
    G --> I["Servlet ready"]
    I --> J["service() handles multiple requests"]
    J --> K["Context reload / undeploy / shutdown"]
    K --> L["Call destroy()"]
~~~

The diagram focuses on the Servlet lifecycle. The deployment process also includes creating classloaders, reading descriptors, and initializing listeners and filters; the exact ordering of these components is governed by the Servlet specification and application configuration.

### 1.1. Main stages

| Stage | Performed by | Purpose |
|---|---|---|
| Load class | Tomcat classloader | Load Servlet class and dependencies |
| Instantiate | Servlet container | Create Servlet object |
| `init(ServletConfig)` | Called by container, executed by Servlet | Receive configuration and prepare instance |
| `service()` | Called by container per request | Process request and produce response |
| `destroy()` | Servlet container | Release resources on unload |

`init()` is not a request-handling method. It does not receive `HttpServletRequest` or `HttpServletResponse`, and it is not called again for each request.

### 1.2. One instance can serve multiple requests

In the standard Servlet model, the container reuses a single Servlet instance across multiple requests. Once `init()` completes, multiple threads can invoke `service()` on the same instance nearly simultaneously.

Therefore:

- Do not store request-specific or user-specific data in mutable Servlet fields.
- Objects created in `init()` and shared afterward must be immutable or thread-safe.
- Do not equate "initialized once" with "one request at a time."

Servlets must be designed for concurrent execution from the start.

## 2. How does the container create and call init?

The Servlet API defines `init(ServletConfig config)` in the `Servlet` interface. For Servlets extending `GenericServlet` or `HttpServlet`, the superclass provides a standard implementation:

1. The container creates the Servlet instance.
2. The container creates a `ServletConfig` holding the Servlet name, init parameters, and a reference to `ServletContext`.
3. The container calls `init(ServletConfig)`.
4. `GenericServlet` stores `ServletConfig`, then calls the no-argument `init()` method.
5. Application code reads configuration via `getServletConfig()`, `getServletContext()`, and helper methods.

For Servlets extending `HttpServlet`, the common practice is to override the no-argument `init()`:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;

public class CatalogServlet extends HttpServlet {
    @Override
    public void init() throws ServletException {
        // Read configuration and prepare dependencies.
    }
}
~~~

### 2.1. If overriding init(ServletConfig), you must call super

You can override `init(ServletConfig)` directly, but if you extend `GenericServlet` and omit `super.init(config)`, the configuration may not be saved in the Servlet. Calls like `getServletConfig()`, `getServletContext()`, or `getInitParameter()` may then fail to work as expected.

~~~java
@Override
public void init(ServletConfig config) throws ServletException {
    super.init(config);
    String mode = getInitParameter("mode");
}
~~~

Unless there is a specific reason, overriding the no-argument `init()` is usually simpler and less error-prone.

### 2.2. Constructors do not replace init()

A constructor runs when Java instantiates the object. At that moment, `ServletConfig` and `ServletContext` have not yet been passed in by the container via lifecycle callbacks.

Do not read init parameters, access `ServletContext`, or initialize resources dependent on container configuration inside the constructor. Use `init()`, as this is the point where the container has supplied configuration to the Servlet.

Constructors should be lightweight and avoid I/O or work that might fail due to external dependencies. If a constructor throws an error, the container cannot finish instantiating the object, and the error is harder to handle through standard Servlet initialization mechanisms.

## 3. ServletConfig and ServletContext

These two objects have different scopes.

| Object | Scope | Used for |
|---|---|---|
| `ServletConfig` | One Servlet declaration | Servlet name, Servlet-specific init parameters, and `ServletContext` |
| `ServletContext` | One web application in a JVM | Application-wide info, resources, attributes, and logging |

### 3.1. Reading configuration from ServletConfig

`ServletConfig` provides:

- `getServletName()`: Servlet name.
- `getInitParameter(name)`: reads an init parameter.
- `getInitParameterNames()`: enumerates parameter names.
- `getServletContext()`: retrieves the web application's `ServletContext`.

`GenericServlet` provides helpers such as `getServletName()`, `getInitParameter()`, and `getServletContext()`, so Servlets extending `HttpServlet` rarely need to call `getServletConfig()` directly for basic operations.

### 3.2. Reading shared data from ServletContext

`ServletContext` represents the current web application. A Servlet can read attributes placed in the context by listeners or application bootstrap components.

~~~java
@Override
public void init() throws ServletException {
    Object value = getServletContext().getAttribute("catalogService");

    if (!(value instanceof CatalogService)) {
        throw new ServletException(
            "catalogService has not been initialized"
        );
    }

    this.catalogService = (CatalogService) value;
}
~~~

In this example, the Servlet retrieves a service created by an application bootstrap component. The Servlet should not close a shared service inside `destroy()` if that service is owned by a listener or another application context.

`ServletContext` is not the right place to store per-request state. Context-level attributes can be accessed by multiple Servlets and threads; if an object is mutable, proper synchronization must be designed.

## 4. Configuring init parameters

Init parameters are configurations bound to a specific Servlet. They can be declared in `web.xml` or via annotations.

### 4.1. Declaring via web.xml

The example below uses Jakarta Servlet 6.0, suitable for Tomcat 10.1:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <servlet>
        <servlet-name>CatalogServlet</servlet-name>
        <servlet-class>com.example.web.CatalogServlet</servlet-class>
        <init-param>
            <param-name>pageSize</param-name>
            <param-value>50</param-value>
        </init-param>
        <init-param>
            <param-name>mode</param-name>
            <param-value>read-only</param-value>
        </init-param>
        <load-on-startup>1</load-on-startup>
    </servlet>
    <servlet-mapping>
        <servlet-name>CatalogServlet</servlet-name>
        <url-pattern>/catalog</url-pattern>
    </servlet-mapping>
</web-app>
~~~

In `init()`, read and validate the values:

~~~java
@Override
public void init() throws ServletException {
    String rawPageSize = getInitParameter("pageSize");
    String mode = getInitParameter("mode");

    if (rawPageSize == null) {
        throw new ServletException("Missing init parameter: pageSize");
    }

    try {
        this.pageSize = Integer.parseInt(rawPageSize);
    } catch (NumberFormatException ex) {
        throw new ServletException("pageSize must be an integer", ex);
    }

    if (pageSize <= 0 || pageSize > 500) {
        throw new ServletException("pageSize must be between 1 and 500");
    }

    this.readOnly = "read-only".equals(mode);
}
~~~

Do not silently fall back to default values on invalid configuration if those values affect security or business logic. Distinguish between required parameters, optional parameters, and valid defaults.

### 4.2. Declaring via annotations

You can declare the Servlet and init parameters directly on the class:

~~~java
import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(
    name = "CatalogServlet",
    urlPatterns = "/catalog",
    loadOnStartup = 1,
    initParams = {
        @WebInitParam(name = "pageSize", value = "50"),
        @WebInitParam(name = "mode", value = "read-only")
    }
)
public class CatalogServlet extends HttpServlet {
    // ...
}
~~~

The `loadOnStartup` attribute in the annotation accepts an integer. The default value is `-1`, meaning the Servlet is not required to initialize eagerly under this configuration.

### 4.3. Choosing between web.xml and annotations

`web.xml` is suitable when you want centralized deployment metadata or need to change configurations without editing source classes. Annotations are suitable when you want mappings and configurations placed close to the Servlet.

Do not duplicate declarations arbitrarily. When annotations and deployment descriptors participate in configuration together, application metadata may merge or be controlled by attributes such as `metadata-complete`. Identify the authoritative configuration source and verify the effective configuration after deployment.

For Tomcat 9 and older Servlet versions using the legacy namespace, the API package is `javax.servlet`. Tomcat 10 and later use the `jakarta.servlet` namespace; do not mix `javax` and `jakarta` classes within the same application.

## 5. load-on-startup: eager loading and lazy loading

`load-on-startup` determines whether the container must instantiate and invoke `init()` for a Servlet during web application startup or may wait until the Servlet is first used.

### 5.1. Non-negative values: initialize at startup

When `load-on-startup` has a non-negative integer value (`0` or greater), the container must load and initialize the Servlet while the web application is starting.

~~~xml
<load-on-startup>1</load-on-startup>
~~~

Result:

- The class is loaded and the instance is created during startup.
- `init()` is called during application startup.
- Initialization errors are detected before the first request arrives.
- The first request does not incur the full Servlet initialization cost.

### 5.2. Negative or undeclared values: lazy loading

If the value is negative or the `load-on-startup` element is absent, the container is permitted to initialize the Servlet on demand, typically when the first request maps to that Servlet.

~~~xml
<load-on-startup>-1</load-on-startup>
~~~

Benefits:

- Reduces startup time if the Servlet is rarely used.
- Avoids immediately creating unnecessary dependencies or caches.
- Can reduce initial resource footprint in large applications.

In return, the first request may be slow because it must load classes, instantiate the object, connect dependencies, and execute `init()`. Configuration or dependency errors also only surface when the Servlet is first called.

### 5.3. Comparing the two approaches

| Criterion | Eager (`>= 0`) | Lazy (negative or omitted) |
|---|---|---|
| Init timing | During web application startup | When the container needs the Servlet |
| Startup time | May increase | Usually lower |
| First-request latency | Usually lower | May be high due to init |
| Error detection | Earlier during startup | Potentially late, on the first request |
| Initial resources | Initializes eager Servlets even if unused | Created only when needed |
| Best for | Critical Servlets needing warm-up or fail-fast behavior | Rarely used or resource-heavy Servlets |

There is no single right choice for every application. Decide based on the Servlet's criticality, init duration, startup load, and readiness requirements.

## 6. Initialization order with multiple Servlets

If multiple Servlets are configured with non-negative `load-on-startup` values, the container must initialize Servlets with lower values before Servlets with higher values.

~~~xml
<servlet>
    <servlet-name>HealthServlet</servlet-name>
    <servlet-class>com.example.HealthServlet</servlet-class>
    <load-on-startup>0</load-on-startup>
</servlet>
<servlet>
    <servlet-name>CatalogServlet</servlet-name>
    <servlet-class>com.example.CatalogServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
<servlet>
    <servlet-name>AdminServlet</servlet-name>
    <servlet-class>com.example.AdminServlet</servlet-class>
    <load-on-startup>2</load-on-startup>
</servlet>
~~~

The order is `HealthServlet`, `CatalogServlet`, then `AdminServlet`.

If two Servlets share the same value, the container is free to choose the initialization order between them. Do not rely on file declaration order to create implicit dependencies between Servlets with identical values.

### 6.1. Do not use load-on-startup to replace application bootstrap

Suppose `CatalogServlet.init()` requires a cache created by `AdminServlet.init()`. If both Servlets have the same `load-on-startup` value, the order is not guaranteed. Even if different numbers are assigned, the dependency remains tightly coupled between two Servlets and hard to test.

Better design:

- Create shared services in an explicit bootstrap component.
- Use a `ServletContextListener` or a framework's dependency injection mechanism to manage application-level resources.
- Place the service in `ServletContext` or container-managed dependency injection.
- Servlets simply retrieve the prepared dependency during `init()`.

`ServletContextListener.contextInitialized()` is called before the web application's filters and Servlets are initialized. This is the right place to prepare shared resources; the listener should perform corresponding cleanup in `contextDestroyed()`.

## 7. What should init() do?

`init()` is where a Servlet instance prepares before serving requests. Work performed here should be bounded, verifiable, and have clear resource ownership.

Appropriate tasks:

- Reading and validating init parameters.
- Retrieving dependencies already created by application bootstrap.
- Creating helper objects or caches specific to the Servlet.
- Preparing shared serializers, validators, or parsers.
- Opening resources owned solely by the Servlet that can be closed in `destroy()`.
- Performing small, bounded, measurable warm-ups.

Tasks to avoid:

- Running database migrations or large batch jobs inside init.
- Waiting indefinitely on external services.
- Creating threads or executors without a shutdown mechanism.
- Storing requests, responses, sessions, or user data in fields.
- Making long chains of external API calls that leave startup unbounded.
- Re-initializing a service already managed by the application context.

### 7.1. Example of a safe Servlet init

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet(
    name = "CatalogServlet",
    urlPatterns = "/catalog",
    loadOnStartup = 1,
    initParams = {
        @WebInitParam(name = "pageSize", value = "50")
    }
)
public class CatalogServlet extends HttpServlet {

    private int pageSize;
    private CatalogService catalogService;

    @Override
    public void init() throws ServletException {
        String rawPageSize = getInitParameter("pageSize");

        try {
            pageSize = Integer.parseInt(rawPageSize);
        } catch (RuntimeException ex) {
            throw new ServletException(
                "Invalid pageSize init parameter",
                ex
            );
        }

        if (pageSize < 1 || pageSize > 500) {
            throw new ServletException(
                "pageSize must be between 1 and 500"
            );
        }

        Object service =
            getServletContext().getAttribute("catalogService");

        if (!(service instanceof CatalogService)) {
            throw new ServletException(
                "catalogService is not available"
            );
        }

        catalogService = (CatalogService) service;
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        String category = request.getParameter("category");
        catalogService.writePage(category, pageSize, response);
    }
}
~~~

In this example, `catalogService` is a field shared across requests. The service must be thread-safe or manage concurrency itself. `pageSize` is assigned in init and never mutated afterward, so it can be treated as immutable instance configuration.

The Servlet does not close `catalogService` in `destroy()` because the service was retrieved from `ServletContext` and is assumed to be owned by application bootstrap. If a Servlet creates a resource itself, it must close that resource in `destroy()`.

## 8. Errors in init() and application state

If `init()` throws a `ServletException` or an unrecoverable initialization error, the Servlet does not reach a ready state to process requests. Tomcat logs the error and cannot serve requests using the failed instance.

Do not catch exceptions and swallow them:

~~~java
@Override
public void init() {
    try {
        connectToRequiredService();
    } catch (Exception ex) {
        // Wrong: ignoring the error means the Servlet may still be considered initialized.
    }
}
~~~

If a required dependency is unavailable, throw `ServletException` to report initialization failure:

~~~java
@Override
public void init() throws ServletException {
    try {
        initializeRequiredClient();
    } catch (Exception ex) {
        throw new ServletException(
            "Cannot initialize required client",
            ex
        );
    }
}
~~~

### 8.1. UnavailableException

The Servlet API provides `UnavailableException` to indicate that a Servlet is temporarily or permanently unable to serve requests. The container can use this information to handle incoming requests for the Servlet during the unavailable period.

Use it when a Servlet has a clearly defined unavailability condition. Do not use it to mask configuration errors or broken required dependencies at startup.

### 8.2. Does a failed init stop all of Tomcat?

Do not assume a single Servlet init failure will always stop the entire Tomcat JVM. The scope of failure depends on the Context lifecycle, deployment method, and application management mechanism. Verify:

- Whether startup logs recorded Servlet initialization errors.
- Whether the Context reached the ready state.
- Which Servlets are unavailable.
- Whether the health endpoint detects that essential functionality is down.
- Whether node readiness prevents the load balancer from sending traffic.

For production applications, application-level health/readiness checks are necessary. Merely seeing the Tomcat process running does not prove every critical Servlet initialized successfully.

## 9. init(), destroy(), and resource ownership

If a Servlet creates a resource in `init()`, it needs to close that resource in `destroy()`. Ownership must be clear to prevent double-closing or leaking resources.

~~~java
public class InventoryServlet extends HttpServlet {

    private InventoryClient client;

    @Override
    public void init() throws ServletException {
        try {
            this.client = InventoryClient.connect(
                getInitParameter("endpoint")
            );
        } catch (Exception ex) {
            throw new ServletException(
                "Cannot create inventory client",
                ex
            );
        }
    }

    @Override
    public void destroy() {
        if (client != null) {
            client.close();
        }
    }
}
~~~

This example assumes the client is exclusively owned by the Servlet. If the client is shared across the whole application, closing it should be handled by the component that created it.

`destroy()` is called by the container when the Servlet is unloaded during a normal lifecycle. If the JVM is forcefully killed or the server loses power, you cannot rely on this callback to guarantee cleanup.

### 9.1. Do not create executors without shutting them down

If `init()` creates an `ExecutorService`, `Timer`, scheduler, or custom thread, `destroy()` or the owning listener must request shutdown and wait with a bounded timeout. Tasks should respond to interrupts and enforce I/O timeouts.

For application-wide shared executors, managing them via a `ServletContextListener` is usually cleaner than having individual Servlets create their own pools.

## 10. Impact of eager loading on startup and operations

When many Servlets are eager-loaded, total startup time can grow significantly. If each `init()` calls a database, an HTTP service, reads large files, or warms up caches, these tasks can add up or create a burst of load on dependent systems.

Example:

| Servlet | Work in init | Measured time |
|---|---|---:|
| HealthServlet | Validate config and create helpers | 20 ms |
| CatalogServlet | Prepare small cache | 300 ms |
| SearchServlet | Connect to search backend | 1,200 ms |
| ReportServlet | Load report metadata | 800 ms |

Actual total time depends on ordering and the degree of sequential/concurrent execution in the container and dependencies. Do not mechanically sum numbers to predict startup; measure in a production-like environment.

### 10.1. Principles for reducing startup time

- Only eager-load Servlets that must be ready immediately when the application begins receiving traffic.
- Set timeouts for connections and warm-ups.
- Avoid loading large datasets upfront if they can be loaded on demand.
- Use bounded, observable cache warm-ups.
- Avoid multiple Servlets simultaneously opening connections or calling external APIs in bursts.
- Move long-running work into separate jobs or processes.
- Log the init duration of each Servlet and dependency.

### 10.2. Readiness must reflect actual state

If a critical Servlet is lazy-loaded, health checks may return OK before that Servlet has ever been initialized. When the first real request arrives, init runs and might fail.

If that functionality is mandatory before accepting traffic, consider eager-loading or proactive warm-up and readiness checks. If it is secondary functionality, lazy loading may be more appropriate.

Readiness should indicate that the application can handle critical request groups, not merely that Tomcat has opened its HTTP port.

## 11. Common errors and diagnostics

| Symptom | Possible cause | How to check |
|---|---|---|
| Very slow first request | Servlet is lazy-loaded and init is expensive | Check init logs and first-request latency |
| Slow Tomcat startup | Too many eager Servlets or init calls slow dependencies | Measure individual init times and review startup logs |
| Servlet does not receive init parameters | Wrong parameter name or declared in wrong scope | Check `servlet-name`, `init-param`, and `ServletConfig` |
| `getServletContext()` returns null or fails | Overrode `init(ServletConfig)` without calling `super.init(config)` | Inspect override and super call |
| Servlet init fails | Misconfiguration, unavailable dependency, or thrown exception | Read root cause in Catalina/application logs |
| Two Servlets initialize in unexpected order | Same `load-on-startup` value or implicit dependency | Use distinct values if order is needed, or better yet, move dependency to bootstrap |
| Concurrent requests corrupt data | Mutable Servlet field is not thread-safe | Inspect shared state and thread dumps |
| Resources created multiple times after reload | Resource not closed or bootstrap creates duplicates | Check init/destroy and ownership |
| Tomcat runs but critical API fails | Init failed or lazy Servlet not yet initialized | Check Context state, logs, and readiness |
| Startup creates a burst on database | Multiple Servlets eager-load and open pools/clients together | Limit warm-up, connections, and dependency call rate |

### 11.1. Logging init duration

You can log elapsed time in `init()` to identify which Servlet is slowing down startup:

~~~java
@Override
public void init() throws ServletException {
    long startedAt = System.nanoTime();

    try {
        initializeDependencies();
    } finally {
        long elapsedMillis =
            (System.nanoTime() - startedAt) / 1_000_000;

        getServletContext().log(
            "CatalogServlet init took " + elapsedMillis + " ms"
        );
    }
}
~~~

Even if init fails, timing logs remain useful to see how long preparation took. Do not write secrets, tokens, or sensitive data to logs.

### 11.2. Verifying effective configuration

When using both annotations and `web.xml`, verify:

- Whether the Servlet is scanned for annotations.
- Whether `metadata-complete` disables annotation scanning.
- Whether `servlet-name` in the mapping matches the declaration.
- Whether init parameters reside inside the corresponding Servlet element.
- Whether `load-on-startup` is a non-negative integer if eager loading is intended.
- Whether the application uses the right `jakarta.servlet` or `javax.servlet` namespace for the Tomcat version.

You can use Tomcat Manager or JMX to observe Context and component states if the environment has secure management tooling configured. Do not enable or expose management interfaces just to check a simple bug.

## 12. Lab: comparing eager loading and lazy loading

The goal is to observe when `init()` executes, first-request latency, and startup impact.

### Step 1: Create two Servlets

Create `EagerServlet` with `loadOnStartup = 1` and `LazyServlet` with `loadOnStartup = -1`. Each Servlet logs timestamps when `init()` starts and finishes.

~~~java
@WebServlet(urlPatterns = "/eager", loadOnStartup = 1)
public class EagerServlet extends HttpServlet {
    @Override
    public void init() throws ServletException {
        getServletContext().log("EagerServlet init");
        simulateWarmup();
    }
}
~~~

~~~java
@WebServlet(urlPatterns = "/lazy", loadOnStartup = -1)
public class LazyServlet extends HttpServlet {
    @Override
    public void init() throws ServletException {
        getServletContext().log("LazyServlet init");
        simulateWarmup();
    }
}
~~~

In the lab, `simulateWarmup()` should only wait for a short, controlled duration. Never use sleep or load massive data in production applications.

### Step 2: Start Tomcat

Deploy the application and observe the logs:

- `EagerServlet init` appears during startup.
- `LazyServlet init` does not appear yet if no request has mapped to the Servlet.

Record the time it takes Tomcat and the Context to finish startup.

### Step 3: Send the first requests

Call `/eager` and `/lazy`:

- The `/eager` request does not have to initialize the Servlet if init already finished.
- The `/lazy` request triggers init before the Servlet processes the first request.
- Compare the latency of both requests.

### Step 4: Test a configuration error

Change an init parameter to an invalid value and have `init()` validate that value.

- For the eager Servlet, observe the error occurring during deploy/startup.
- For the lazy Servlet, observe the error occurring only when the first request triggers the Servlet.
- Inspect logs, application state, and actual responses.

### Step 5: Test multiple ordered Servlets

Create three eager Servlets with `load-on-startup` values of 0, 1, and 2. Log timestamps and verify the order. Then assign two Servlets the same value and make no assumptions about the order between them.

### Step 6: Record results

| Metric | Eager Servlet | Lazy Servlet |
|---|---|---|
| Init timing | Startup | First request |
| Startup impact | Yes | Usually none |
| First-request latency | Usually lower | May be higher |
| Init error detection | Early | When invoked |

## 13. Pre-production checklist for Servlets

- Does the Servlet have a lightweight constructor that does not rely on an unprovided `ServletConfig`?
- Does `init()` validate all required init parameters?
- Do configuration values have valid bounds and clear error messages?
- Was eager or lazy chosen based on startup and first-request latency requirements?
- Are `load-on-startup` values clearly ordered where needed?
- Are shared dependencies bootstrapped before Servlets need them?
- Are Servlet-owned resources closed in `destroy()`?
- Do executors and background threads have their own shutdown lifecycle?
- Are fields shared across requests thread-safe?
- Does init enforce I/O timeouts and avoid startup bursts?
- Does the readiness check reflect the ability to serve critical functionality?
- Have startup logs, init duration, and deploy/reload errors been verified?

## 14. Learning outcomes

After completing this lesson, learners should be able to:

- Describe how Tomcat instantiates a Servlet and invokes `init(ServletConfig)`.
- Distinguish between constructor, `init()`, `service()`, and `destroy()`.
- Explain the roles of `ServletConfig` and `ServletContext`.
- Declare init parameters using `web.xml` and annotations.
- Distinguish between eager loading and lazy loading.
- Apply `load-on-startup` ordering rules without relying on order when values are equal.
- Handle init errors, `UnavailableException`, and application readiness.
- Manage resources by ownership and design Servlets safely for concurrent requests.
- Measure initialization time and optimize Tomcat startup.

## References

- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): defines lifecycle, deployment descriptors, annotations, and startup behavior.
- [Jakarta Servlet API – Servlet](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servlet): `init`, `service`, and `destroy`.
- [Jakarta Servlet API – ServletConfig](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servletconfig): Servlet name, init parameters, and `ServletContext`.
- [Jakarta Servlet API – GenericServlet](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/genericservlet): default implementation of `init(ServletConfig)` and helper methods.
- [Apache Tomcat 10.1 – Application Developer's Guide](https://tomcat.apache.org/tomcat-10.1-doc/appdev/): guide to developing and deploying web applications on Tomcat.
- [Apache Tomcat 10.1 – Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context configuration and application deployment.
