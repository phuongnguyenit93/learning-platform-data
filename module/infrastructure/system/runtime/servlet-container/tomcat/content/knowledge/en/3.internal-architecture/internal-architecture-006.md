# Wrapper and Representing a Servlet

In Apache Tomcat, **Wrapper** is the lowest-level container in the Catalina tree, representing a servlet declared inside a web application. Wrapper holds the configuration and manages the lifecycle of the servlet: loading the class, creating the instance, invoking initialization, providing the servlet for requests, tracking status, and releasing the instance when the application stops or reloads.

Understanding Wrapper explains why a URL maps to a specific servlet, why a servlet is usually initialized only once yet handles many concurrent requests, and how Tomcat isolates the configuration of individual servlets within the same Context.

## 1. Where Does Wrapper Sit in Tomcat's Architecture?

The Catalina container tree has the following high-level structure:

~~~text
Server
└── Service
    ├── Connector
    └── Engine
        └── Host
            └── Context
                ├── Wrapper: HealthServlet
                ├── Wrapper: OrderServlet
                └── Wrapper: AdminServlet
~~~

Each tier has a defined scope of responsibility:

| Component | Represents | Responsibility |
|---|---|---|
| Server | A Tomcat instance | Manages the lifecycle of the entire instance and its Services |
| Service | A group of Connectors with one Engine | Connects network inputs to the processing container |
| Engine | Request-processing engine | Selects the appropriate Host |
| Host | A virtual host | Selects the web application by context path |
| Context | A web application | Manages configuration, classloader, sessions, resources, and servlets of the application |
| Wrapper | A servlet definition | Manages the configuration and lifecycle of the corresponding servlet |

A Context can contain multiple Wrappers. Each Wrapper represents a servlet definition, typically identified by a servlet name in a deployment descriptor or annotation. A Wrapper can be linked to one or more URL patterns via servlet mappings.

### 1.1. Wrapper, Servlet, and ServletContext are three distinct concepts

These three objects are often conflated when reading logs or debugging:

- **Wrapper** is Tomcat's internal management object. It belongs to the Catalina tree, holds container configuration, and controls loading, initializing, serving, and stopping the servlet.
- **Servlet** is an instance of an application class implementing the `Servlet` interface, such as a class extending `HttpServlet`. This is the object that receives requests via `service()`.
- **ServletContext** is the Servlet API interface representing the environment of the entire web application. Servlets within the same Context share the `ServletContext` to read resources, application-level init parameters, and shared application attributes.

In addition, **ServletConfig** is configuration specific to a single servlet. It provides the servlet name, the servlet's init parameters, and a reference to `ServletContext`.

You can visualize the relationship as follows:

~~~text
Tomcat Catalina
└── Context
    ├── ServletContext (API view of the application)
    ├── Wrapper: "HealthServlet"
    │   ├── ServletConfig
    │   └── Servlet instance: HealthServlet
    └── Wrapper: "OrderServlet"
        ├── ServletConfig
        └── Servlet instance: OrderServlet
~~~

Wrapper is neither a request nor an instance created fresh for every request. In the standard servlet case, one Wrapper manages one servlet instance for as long as that instance remains loaded. Many requests can pass through the Wrapper concurrently and invoke that same instance.

### 1.2. StandardWrapper is the standard implementation in Tomcat

In the Catalina source code, the `org.apache.catalina.Wrapper` interface describes the container representing a servlet. The standard implementation commonly encountered is `org.apache.catalina.core.StandardWrapper`.

`StandardWrapper` manages details such as:

- The servlet name and servlet class to load.
- Init parameters and initialization configuration.
- `load-on-startup`, availability status, and when the servlet is loaded.
- The servlet instance and invoking lifecycle methods.
- Information related to async support, multipart configuration, and JSP file if applicable.
- Operational statistics and serving status at the Wrapper level.

These are Catalina internal details. Typical web applications work with the Servlet API such as `HttpServlet`, `ServletConfig`, and `ServletContext`, without needing to instantiate or interact with `StandardWrapper` directly. Class names and certain implementation details may change between Tomcat versions.

## 2. From URL to Wrapper: Servlet Mapping

When a request arrives at Tomcat, the container must determine which Host, Context, and servlet will handle that URL. After selecting the Context, Tomcat uses servlet mappings to locate the corresponding Wrapper.

Example application deployed with context path `/shop`:

| URL | Context path | Servlet mapping | Selected Wrapper |
|---|---|---|---|
| `/shop/health` | `/shop` | `/health` | HealthServlet |
| `/shop/api/orders/42` | `/shop` | `/api/*` | OrderApiServlet |
| `/shop/report/monthly.jsp` | `/shop` | `*.jsp` | JspServlet |
| `/shop/assets/site.css` | `/shop` | `/` | DefaultServlet |

High-level flow:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Connector / Coyote"]
    B --> C["Engine selects Host"]
    C --> D["Host selects Context"]
    D --> E["Mapper looks up servlet mapping"]
    E --> F["Select Wrapper"]
    F --> G["Wrapper pipeline / Valve"]
    G --> H["StandardWrapperValve"]
    H --> I["Application Filter chain"]
    I --> J["Servlet.service()"]
    J --> K["HTTP response"]
~~~

Mapper is Tomcat's internal routing component. Once a target Wrapper is determined, the container-level pipeline continues processing the request; the Wrapper's Valves, including `StandardWrapperValve`, coordinate invoking the Filter chain and the servlet.

### 2.1. URL pattern types

The Servlet API supports common mapping types:

| Mapping Type | Example | Matching Requests |
|---|---|---|
| Exact match | `/health` | Only the `/health` path |
| Path mapping | `/api/*` | `/api`, `/api/orders`, `/api/orders/42` |
| Extension mapping | `*.jsp` | Paths ending in `.jsp` |
| Default mapping | `/` | Requests not matching any more specific mapping, usually serving static resources |

Priority order when selecting a mapping per the Servlet specification:

1. Exact match.
2. Most specific path mapping, i.e., longest prefix.
3. Extension mapping.
4. Default mapping.

Do not confuse `/` with `/*`:

- `/` is the default servlet mapping, typically used by Tomcat for `DefaultServlet` to serve static resources.
- `/*` is a path mapping covering every path within the Context scope and can intercept URLs intended for other servlets if configured that way.

An overly broad mapping can divert requests for endpoints or static resources to an unintended servlet.

### 2.2. One Wrapper can receive multiple URLs

Example of one servlet serving both `/health` and `/ready`:

~~~xml
<servlet>
    <servlet-name>StatusServlet</servlet-name>
    <servlet-class>com.example.web.StatusServlet</servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>StatusServlet</servlet-name>
    <url-pattern>/health</url-pattern>
</servlet-mapping>

<servlet-mapping>
    <servlet-name>StatusServlet</servlet-name>
    <url-pattern>/ready</url-pattern>
</servlet-mapping>
~~~

Both URLs point to the same servlet name and therefore share the corresponding Wrapper. If two servlet definitions are declared with different names but point to the same Java class, Tomcat manages them as two separate servlet definitions with separate configurations and lifecycles.

This is why it is important to distinguish **servlet class** from **servlet name**. The class is the Java type; the servlet name is the identifier of a servlet definition inside the application.

### 2.3. Context path, servlet path, and path info

Tomcat selects the Context first, and only then applies mappings inside the application. The Servlet API exposes the parsed URL segments:

Given the request:

~~~text
https://example.com/shop/api/orders/42?detail=true
~~~

Suppose:

- Context path: `/shop`
- Servlet mapping: `/api/*`
- Servlet path: `/api`
- Path info: `/orders/42`
- Query string: `detail=true`

Inside the servlet you can inspect:

~~~java
String contextPath = request.getContextPath();
String servletPath = request.getServletPath();
String pathInfo = request.getPathInfo();
String query = request.getQueryString();
~~~

These values are useful for building routing, logging requests, and debugging 404 errors. Avoid slicing URL strings manually by assuming a fixed context path; the application may be deployed under different context paths across development, staging, and production.

## 3. Declaring a Servlet for Tomcat to Create a Wrapper

Tomcat creates Wrappers from the servlet definitions declared by the application. There are two common ways: the `WEB-INF/web.xml` deployment descriptor and annotations on the Java class.

### 3.1. Declaring via web.xml

Example declaring a servlet with an init parameter and `load-on-startup`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <servlet>
        <servlet-name>HealthServlet</servlet-name>
        <servlet-class>com.example.web.HealthServlet</servlet-class>

        <init-param>
            <param-name>mode</param-name>
            <param-value>basic</param-value>
        </init-param>

        <load-on-startup>1</load-on-startup>
        <async-supported>true</async-supported>
    </servlet>

    <servlet-mapping>
        <servlet-name>HealthServlet</servlet-name>
        <url-pattern>/health</url-pattern>
    </servlet-mapping>

</web-app>
~~~

Key elements:

- `servlet-name`: identifying name of the servlet definition.
- `servlet-class`: the class the container must load.
- `init-param`: servlet-specific configuration read during initialization.
- `load-on-startup`: requests loading the servlet during application startup.
- `async-supported`: indicates the servlet supports asynchronous processing; Filters in the associated chain must also be configured accordingly.
- `servlet-mapping`: binds a URL pattern to a servlet name.

When using `web.xml`, verify that the namespace and version match the Servlet API supported by your Tomcat version. The example above uses Jakarta Servlet 6.0 and suits Tomcat 10.1 and above. Tomcat 10.0 supports Jakarta Servlet 5.0; Tomcat 9 and earlier generations use the `javax` namespace with corresponding descriptor versions.

### 3.2. Declaring via annotation

An equivalent declaration can be placed directly on the class:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(
    name = "HealthServlet",
    urlPatterns = {"/health"},
    loadOnStartup = 1,
    initParams = {
        @WebInitParam(name = "mode", value = "basic")
    }
)
public class HealthServlet extends HttpServlet {

    private String mode;

    @Override
    public void init() {
        mode = getServletConfig().getInitParameter("mode");
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("health mode: " + mode);
    }
}
~~~

This example uses the `jakarta.servlet` namespace, suitable for Tomcat 10 and above. For Tomcat 9 and earlier, applications typically use the `javax.servlet` namespace.

Avoid declaring the same servlet redundantly via both annotations and `web.xml` without understanding metadata merging rules. When centralized configuration is needed, a descriptor can be used; when keeping metadata alongside the class is preferred, annotations are often more convenient.

## 4. Servlet Lifecycle Managed by Wrapper

Wrapper coordinates the servlet lifecycle. The basic lifecycle of a servlet instance includes:

~~~mermaid
stateDiagram-v2
    [*] --> Unloaded
    Unloaded --> ClassLoaded: Tomcat needs servlet
    ClassLoaded --> Instantiated: Create object
    Instantiated --> Initialized: invoke init()
    Initialized --> Ready: initialization succeeded
    Ready --> HandlingRequest: service()
    HandlingRequest --> Ready: request completed
    Ready --> Destroyed: app stops / reloads
    Destroyed --> [*]
~~~

### 4.1. Class loading and instantiation

When a servlet is needed, Wrapper uses the application's classloader to load the class declared in `servlet-class`, then creates an instance. Class loading can fail if:

- The class does not exist in `WEB-INF/classes` or libraries in `WEB-INF/lib`.
- A required dependency is missing or has the wrong version.
- The class references an API incompatible with the Servlet API provided by Tomcat.
- The class's constructor or static initializer throws an exception.

Failures at this step prevent the servlet from initializing. Read the root cause in the stack trace, because outer messages may only state that the servlet failed to load.

### 4.2. Calling init() once per instance

After creating the instance, the container calls `init()` and passes configuration via `ServletConfig`. This is where the servlet prepares resources needed for its lifecycle.

Example:

~~~java
@Override
public void init() throws ServletException {
    String mode = getServletConfig().getInitParameter("mode");

    if (mode == null || mode.isBlank()) {
        throw new ServletException("Missing servlet init parameter: mode");
    }

    // Initialize shared configuration or resources for the servlet.
}
~~~

If `init()` fails, the servlet is not ready to serve requests. For an eagerly initialized servlet, the failure may prevent the application from starting depending on the case and configuration. For a lazily initialized servlet, the failure may surface only when the first request touches the servlet.

### 4.3. load-on-startup and lazy initialization

`load-on-startup` determines when the servlet is initialized:

- A non-negative value instructs the container to load the servlet during application startup. Numeric values determine initialization priority order.
- If omitted or given a negative value, the servlet is normally loaded when the first request needs it.

Eager initialization helps catch configuration and dependency errors before receiving traffic, while avoiding latency on the first request. However, if many servlets perform expensive initialization, application startup can take longer.

Lazy initialization shortens startup when many servlets are rarely used, though errors only appear when the corresponding endpoint is called. Choose the approach that fits readiness requirements, startup time, and servlet criticality.

### 4.4. service() handles requests

When a request is mapped to a Wrapper, Tomcat retrieves the ready servlet instance and calls `service()`. With `HttpServlet`, `service()` dispatches the request by HTTP method to methods such as `doGet()`, `doPost()`, `doPut()`, or `doDelete()`.

One critical point: **Wrapper does not create a new servlet instance for each request**. For standard servlets, multiple requests can invoke the same instance concurrently. Therefore:

- Do not store request-specific data in mutable instance fields.
- Use local variables for data that only lives for a single execution.
- If shared state exists, use thread-safe structures and proper synchronization.
- Do not hold JDBC Connections or request resources longer than necessary.
- With async processing, clearly manage when the request completes and the lifecycle of related resources.

Unsafe example:

~~~java
public class UnsafeServlet extends HttpServlet {
    private String currentUser;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        currentUser = request.getParameter("user");
        response.getWriter().println(currentUser);
    }
}
~~~

Two concurrent requests can overwrite each other's `currentUser`, causing corrupted data or leaking information between users.

Safer approach:

~~~java
public class SafeServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        String currentUser = request.getParameter("user");
        response.getWriter().println(currentUser);
    }
}
~~~

### 4.5. destroy() and resource cleanup

When the application stops, reloads, or the Wrapper unloads the servlet, the container calls `destroy()` so the servlet can release resources. This is the place to close resources managed by the servlet itself, such as dedicated executors, long-lived client connections, or caches tied to the servlet's lifecycle.

`destroy()` should not wait indefinitely or perform unbounded long-running work. For resources managed at the application level, `ServletContextListener` can be used to organize initialization and shutdown of resources shared across the entire Context.

## 5. ServletConfig, Init Parameters, and ServletContext

Wrapper manages servlet-specific configuration. The application accesses that configuration through `ServletConfig`:

~~~java
ServletConfig config = getServletConfig();

String servletName = config.getServletName();
String mode = config.getInitParameter("mode");
ServletContext context = config.getServletContext();
~~~

Scopes of various configuration types:

| Type | Scope | Access Method |
|---|---|---|
| Servlet init parameter | Single servlet definition | `ServletConfig.getInitParameter()` |
| Context init parameter | Entire web application | `ServletContext.getInitParameter()` |
| ServletContext attribute | Entire web application at runtime | `ServletContext.getAttribute()` / `setAttribute()` |
| Request attribute | Single request or related dispatch flow | `HttpServletRequest.getAttribute()` / `setAttribute()` |
| Session attribute | Single user session | `HttpSession.getAttribute()` / `setAttribute()` |

Example of two servlets in the same Context:

- `HealthServlet` reads init parameter `mode=basic`.
- `OrderServlet` reads init parameter `pageSize=50`.
- Both can read context parameter `environment=staging` if declared by the application.
- Both can access the same `ServletContext` attribute if the application explicitly shares it.

Do not use `ServletContext` attributes as an unbounded data store. Shared values need clear synchronization rules, lifecycle management, and eviction policies.

## 6. Special Wrappers: DefaultServlet and JspServlet

Not every Wrapper represents a servlet written by the application team. Tomcat typically provides built-in default servlets inside each web application:

- **DefaultServlet:** serves static resources such as HTML, CSS, JavaScript, images, and public files. It is usually bound to the default mapping `/`.
- **JspServlet:** handles JSP requests and collaborates with Jasper to translate JSPs into Java servlets, compile them, and execute the generated code.

This explains why a request for a CSS file does not necessarily pass through a business servlet, and why JSPs have a different processing mechanism from static resources.

Avoid deleting or altering default servlet configurations just to fix a mapping error before understanding the impact on the entire application. If customizing `DefaultServlet` or JSP handling is necessary, check the configuration against your running Tomcat version.

## 7. Filter, Valve, and Wrapper's Position in the Pipeline

Wrapper manages the servlet, but the servlet is not the only component processing a request.

- **Valve** belongs to Tomcat's pipeline and can be attached at Engine, Host, Context, or Wrapper. Valves intercept requests at the container level.
- **Filter** belongs to the Servlet API and is declared in the web application. Filters form a chain before and after the servlet is called.
- **Servlet** executes business logic or returns content.

A simplified flow:

1. Tomcat selects the Context and Wrapper according to request mappings.
2. The container pipeline runs Valves at the corresponding levels.
3. `StandardWrapperValve` prepares the Filter chain.
4. Matching Filters run in mapping order.
5. The final Filter invokes the servlet via `chain.doFilter()`.
6. The servlet processes the request and generates the response.
7. The response returns back through the Filter chain and container layers to be sent to the client.

If a Filter does not call `chain.doFilter()`, the servlet may never be invoked. If Wrapper cannot load the servlet, the error occurs before business processing. If the servlet runs and returns status 500, inspect application logic and dependencies.

## 8. Monitoring Wrapper and Diagnosing Issues

Wrapper is a useful observation point when analyzing requests and servlets. Depending on the Tomcat version, management settings, and exposed MBeans, Wrapper-level metrics can report servlet status, load time, request count, processing time, error count, or related indicators.

Combine data across multiple layers:

| Symptom | Layers to Check | Diagnostic Questions |
|---|---|---|
| 404 | Host, Context, Mapper, Wrapper mapping | Did the URL reach the right application and match a URL pattern? |
| Servlet fails to initialize | Wrapper, classloader, dependencies | Does the class exist, and did the constructor and `init()` succeed? |
| First request is very slow | Lazy initialization, JSP compilation, dependencies | Is there first-time initialization or compilation work happening? |
| 500 when calling endpoint | Filter, Servlet, application logs | Which exception occurred in the processing chain? |
| 503 or servlet unavailable | Wrapper status and init errors | Has the servlet been marked unavailable? |
| Data mixed across requests | Servlet instance and shared state | Is there an unsafe mutable field or shared object? |
| Persistently slow requests | Thread pool, servlet, downstream | Is the servlet executing, waiting on a database, or waiting on another service? |
| Memory grows on reload | Classloader, static references, threads, ThreadLocal | Are old threads or resources still holding references to the webapp? |

### 8.1. Common root causes

**ClassNotFoundException or NoClassDefFoundError**

Check `servlet-class`, package names, WAR contents, and JARs in `WEB-INF/lib`. Identify which classloader is loading the class and whether dependencies are compatible with Java/Tomcat.

**Servlet init failure**

Check init parameters, configuration files, database connections, file read permissions, and exceptions inside `init()`. If `load-on-startup` is used, errors may show up directly in deployment logs.

**404 even though servlet class exists**

A class existing does not mean its URL is mapped. Check the servlet name, URL pattern, context path, mapping precedence, and the actual request forwarded by any proxy to Tomcat.

**503 after servlet reports unavailable**

A servlet may explicitly throw `UnavailableException` or be marked unavailable by the container after an initialization failure. Check logs and the unavailable duration; fix the root cause rather than increasing timeouts or restarting repeatedly.

**Application errors after reload**

An old classloader may still be referenced by threads, `ThreadLocal`s, static registries, JDBC drivers, or unclosed executors. Check Tomcat's memory leak warning logs and ensure the application stops resources cleanly during lifecycle shutdown.

### 8.2. How to inspect an endpoint end-to-end

When the `/shop/health` endpoint returns an error:

1. Verify the request reaches the right Connector and Host.
2. Verify Context `/shop` is deployed and in an active state.
3. Check which servlet name the `/health` mapping points to.
4. Check whether Wrapper loaded the right class and called `init()` successfully.
5. Check whether the Filter chain is blocking or modifying the request.
6. Read application logs and stack traces around the request timestamp.
7. Cross-check access logs, status codes, and processing times.

This approach determines whether the fault lies in routing, servlet configuration, lifecycle, or application logic.

## 9. Lab Exercise: Observing Wrapper via a Servlet

The goal of this lab is to create a servlet, attach a URL mapping, and observe when the servlet is initialized.

### Step 1: Create the servlet

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(
    name = "HealthServlet",
    urlPatterns = {"/health"},
    loadOnStartup = 1
)
public class HealthServlet extends HttpServlet {

    @Override
    public void init() throws ServletException {
        super.init();
        getServletContext().log("HealthServlet initialized");
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("application/json;charset=UTF-8");
        response.getWriter().println("{\"status\":\"UP\"}");
    }

    @Override
    public void destroy() {
        getServletContext().log("HealthServlet destroyed");
    }
}
~~~

This example uses the Jakarta Servlet API. When building the WAR, the Servlet API is provided by the container and should normally be declared with an appropriate provided/compile-only scope rather than packaging the API runtime JAR into `WEB-INF/lib`.

### Step 2: Deploy the application

Suppose the WAR is named `monitor.war` and is deployed into the Host's `appBase`. The default context path is typically `/monitor`, so the endpoint URL is:

~~~text
http://localhost:8080/monitor/health
~~~

The WAR name, Context descriptor, or Host configuration can change the actual context path. Verify the deployed path rather than assuming the filename is always the final URL.

### Step 3: Verify behavior

Call the endpoint:

~~~bash
curl -i http://localhost:8080/monitor/health
~~~

Observe:

- The log `HealthServlet initialized` appears at application startup because `loadOnStartup=1`.
- The `/monitor/health` request is mapped to the Wrapper for `HealthServlet`.
- The servlet returns a successful status and JSON body.
- When the application stops or reloads, the log `HealthServlet destroyed` appears if shutdown completes normally.

### Step 4: Try lazy initialization

Remove `loadOnStartup=1`, redeploy the application, and start Tomcat. Compare when the `HealthServlet initialized` log appears before and after the first request.

Record the differences in application startup time, first-request latency, and when configuration errors are detected. This forms the basis for deciding which servlets should initialize eagerly.

### Step 5: Test mapping and concurrency

- Add the `/ready` mapping to the same servlet and verify both URLs share the same servlet configuration.
- Send multiple concurrent requests to observe the same servlet instance handling requests.
- Test a mutable instance field in a lab environment to see a race condition, then move the request data back into a local variable.
- Intentionally change `servlet-class` to a nonexistent class name, inspect the Wrapper log, and identify the initialization error.

Do not use these error-inducing examples or test payloads in production.

## 10. Key Takeaways When Designing Servlets

1. Each servlet definition is managed by Tomcat through a Wrapper.
2. Wrapper manages the configuration and lifecycle of the servlet; the Servlet instance executes request processing.
3. Multiple URL patterns can point to the same servlet name and Wrapper.
4. A servlet instance is typically reused across many concurrent requests; it must be designed to be thread-safe.
5. `load-on-startup` affects initialization timing and the ability to detect errors before receiving traffic.
6. `ServletConfig` holds servlet-specific configuration; `ServletContext` represents the web application scope.
7. Filter, Valve, and servlet take on different roles in the pipeline.
8. When investigating failures, check mappings, Wrapper lifecycle, classloader, Filter chain, and servlet logic.

After this lesson, learners should be able to explain the path from URL to Wrapper, identify the configuration creating a servlet definition, describe the instance lifecycle, and diagnose initialization or request-processing errors. This provides the foundation for diving deeper into Filters, Listeners, classloaders, and how Tomcat operates web applications in production.
