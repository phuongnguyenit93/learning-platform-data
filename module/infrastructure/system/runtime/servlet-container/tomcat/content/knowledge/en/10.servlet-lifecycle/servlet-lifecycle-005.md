# ServletConfig and ServletContext

In a web application running on Apache Tomcat, `ServletConfig` and `ServletContext` are two objects that provide configuration and runtime environment at two different scopes. `ServletConfig` is bound to a specific Servlet, holding the Servlet name, its private init parameters, and a reference to `ServletContext`. `ServletContext` represents the entire web application within a JVM, providing context parameters, resources, dispatchers, logging, and a shared attribute store across application components.

Properly distinguishing these two scopes helps configure individual Servlets without duplication, share application services safely, and avoid concurrency errors when multiple requests access data inside `ServletContext` simultaneously.

## 1. Where ServletConfig and ServletContext sit in the lifecycle

When Tomcat deploys a web application, the container creates a `ServletContext` for that application. During Context startup, application components are discovered and initialized according to the deployment configuration. Each Servlet instance created by the container receives its own `ServletConfig` when `init(ServletConfig)` is called.

Conceptual diagram:

```mermaid
flowchart TB
    HOST["Tomcat Host"]
    CONTEXT["Web application<br/>ServletContext"]
    PARAMS["Context init parameters<br/>context-param"]
    ATTRS["Context attributes<br/>shared application state"]
    S1["Servlet A"]
    C1["ServletConfig A<br/>servlet init parameters"]
    S2["Servlet B"]
    C2["ServletConfig B<br/>servlet init parameters"]
    HOST --> CONTEXT
    CONTEXT --> PARAMS
    CONTEXT --> ATTRS
    CONTEXT --> S1
    S1 --> C1
    CONTEXT --> S2
    S2 --> C2
    C1 -. "getServletContext()" .-> CONTEXT
    C2 -. "getServletContext()" .-> CONTEXT
```

A Context has one `ServletContext` within the scope of that application. Each Servlet instance has its own `ServletConfig`, yet all `ServletConfig` objects reference the same `ServletContext` for the web application. Therefore:

- Configuration specific to Servlet A does not automatically become an init parameter of Servlet B.
- Context parameters can be read by Servlets in the same web application via `ServletContext`.
- Context attributes form a shared data region within the application, accessible by Servlets, Filters, and Listeners.
- A different web application has a separate `ServletContext`, even when running inside the same Tomcat instance.

## 2. What is ServletConfig?

`ServletConfig` is the configuration object supplied by the container to a Servlet instance. It contains information identifying the Servlet and the init parameters dedicated to that Servlet.

Common methods:

| Method | Purpose |
|---|---|
| `getServletName()` | Retrieves the Servlet name declared in deployment metadata |
| `getInitParameter(name)` | Retrieves the value of an init parameter by name |
| `getInitParameterNames()` | Enumerates the names of init parameters |
| `getServletContext()` | Retrieves the web application's `ServletContext` |

Servlet init parameters suit values relevant to only one Servlet, such as a template name, maximum record limit for an endpoint, or a dedicated processing mode. These values are typically declared in `web.xml` or via `@WebServlet` with `@WebInitParam`.

### Declaring init parameters in web.xml

```xml
<servlet>
    <servlet-name>reportServlet</servlet-name>
    <servlet-class>com.example.ReportServlet</servlet-class>

    <init-param>
        <param-name>report-format</param-name>
        <param-value>csv</param-value>
    </init-param>

    <init-param>
        <param-name>max-rows</param-name>
        <param-value>5000</param-value>
    </init-param>

    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>reportServlet</servlet-name>
    <url-pattern>/reports</url-pattern>
</servlet-mapping>
```

Init parameter values are represented as `String`. If an integer, boolean, or another type is needed, the Servlet must parse and validate the value during initialization. Never assume configuration values are always valid.

### Declaring via annotations

```java
@WebServlet(
    name = "reportServlet",
    urlPatterns = "/reports",
    loadOnStartup = 1,
    initParams = {
        @WebInitParam(name = "report-format", value = "csv"),
        @WebInitParam(name = "max-rows", value = "5000")
    }
)
public class ReportServlet extends HttpServlet {
    // ...
}
```

When using annotations and `web.xml` together, understand `metadata-complete` rules and how the container merges configurations. Avoid duplicating Servlet names or mappings across multiple sources unintentionally.

## 3. Reading ServletConfig in init()

The container calls `init(ServletConfig)` when initializing the Servlet. You can read configuration at this point, convert types, and validate conditions before the Servlet starts accepting requests.

Example:

```java
public class ReportServlet extends HttpServlet {

    private String reportFormat;
    private int maxRows;

    @Override
    public void init() throws ServletException {
        ServletConfig config = getServletConfig();

        reportFormat = config.getInitParameter("report-format");
        String rows = config.getInitParameter("max-rows");

        if (reportFormat == null || reportFormat.isBlank()) {
            throw new ServletException("Missing report-format");
        }

        try {
            maxRows = Integer.parseInt(rows);
        } catch (NumberFormatException ex) {
            throw new ServletException("Invalid max-rows", ex);
        }
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("text/plain");
        response.getWriter().println(
            "format=" + reportFormat + ", maxRows=" + maxRows
        );
    }
}
```

`HttpServlet` provides a no-argument `init()` method. In the superclass's default implementation, `init(ServletConfig)` saves `ServletConfig` and then calls `init()`. Therefore, the example above can call `getServletConfig()` inside `init()`.

If you override `init(ServletConfig)` directly, call `super.init(config)` to preserve the superclass's behavior of storing `ServletConfig`, unless you have a clear reason to manage this contract yourself. If omitted, calls to `getServletConfig()` and configuration-dependent methods may fail to behave as expected.

Direct override example:

```java
@Override
public void init(ServletConfig config) throws ServletException {
    super.init(config);

    String mode = config.getInitParameter("mode");
    // Validate and initialize Servlet resources.
}
```

## 4. What is ServletContext?

`ServletContext` represents the runtime environment of a deployed web application. Servlets, Filters, Listeners, and other web components within the same Context can access it to read application configuration, load resources, dispatch requests, or share attributes.

Several important methods:

| Method | Purpose |
|---|---|
| `getContextPath()` | Retrieves the context path of the web application |
| `getInitParameter(name)` | Reads a context init parameter |
| `getAttribute(name)` | Retrieves a context attribute |
| `setAttribute(name, value)` | Sets or replaces a context attribute |
| `removeAttribute(name)` | Removes a context attribute |
| `getResource(path)` | Gets the URL of a resource inside the web application |
| `getResourceAsStream(path)` | Opens a resource as an `InputStream` |
| `getRequestDispatcher(path)` | Creates a `RequestDispatcher` for a path |
| `log(message)` | Writes a message to the container's logging facility |
| `getServerInfo()` | Retrieves container information per the API |
| `getMimeType(file)` | Looks up the MIME type for a filename |

`ServletContext` is not a global object across the entire JVM. It belongs to a single web application. Two applications `/orders` and `/admin` have two independent `ServletContext` instances unless they communicate through another mechanism such as HTTP, messaging, a database, or explicitly configured shared resources.

## 5. Context init parameters and context-param

Context init parameters are application-wide configurations. They suit values needed by multiple Servlets, such as a service name, application-level feature flags, or default limits.

Declared in `web.xml`:

```xml
<context-param>
    <param-name>application-name</param-name>
    <param-value>Orders Portal</param-value>
</context-param>

<context-param>
    <param-name>default-page-size</param-name>
    <param-value>50</param-value>
</context-param>
```

Read via `ServletContext`:

```java
ServletContext context = getServletContext();

String applicationName =
        context.getInitParameter("application-name");

String pageSizeValue =
        context.getInitParameter("default-page-size");

int pageSize = Integer.parseInt(pageSizeValue);
```

Unlike `ServletConfig` init parameters, context init parameters are not tied to a specific Servlet. Every component within the same Context can read them via `ServletContext`.

Context init parameters are startup configuration, not a runtime state store. The API reads values via `getInitParameter()`; runtime state changes should be designed using a suitable configuration service or context attribute rather than treating init parameters as mutable variables.

## 6. Context attributes: sharing objects across the application

`ServletContext` provides an attribute store for sharing objects. Attributes are typically populated when the application initializes and retrieved by Servlets and Filters during request processing.

Example registering a service:

```java
public class ApplicationStartupListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        OrderService orderService = new OrderService();
        context.setAttribute("orderService", orderService);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        Object service = context.getAttribute("orderService");
        if (service instanceof OrderService) {
            ((OrderService) service).close();
        }

        context.removeAttribute("orderService");
    }
}
```

A Servlet can retrieve the service:

```java
OrderService orderService =
        (OrderService) getServletContext()
                .getAttribute("orderService");
```

Context attributes can hold any object. However, objects are shared across multiple requests and threads. Placing a mutable `HashMap` in a context attribute and having multiple Servlets update it without synchronization can cause race conditions or inconsistent data.

Prefer:

- Placing application-lifecycle services designed to be thread-safe.
- Using concurrent collections or synchronization when state genuinely needs mutation.
- Initializing objects completely before publishing them to the context.
- Never storing request-specific data, individual user info, or session data in context attributes.
- Removing attributes and closing resources when the Context stops.

`setAttribute()` replaces any existing value if the attribute name already exists. The container can fire `ServletContextAttributeListener` events when attributes are added, replaced, or removed. This listener helps observe changes but does not replace proper data synchronization.

## 7. Distinguishing init parameters from attributes

These two data types are often confused because both can be read from `ServletConfig` or `ServletContext`.

| Criterion | Init parameter | Attribute |
|---|---|---|
| Purpose | Startup configuration | Store runtime objects/state |
| Value type | `String` | `Object` |
| `ServletConfig` scope | Single Servlet | No attribute store in `ServletConfig` |
| `ServletContext` scope | Entire web application | Entire web application |
| How set | Deployment descriptor or annotation; `context-param` in `web.xml` | API `setAttribute`/`removeAttribute` |
| Runtime mutation | Not used as mutable runtime configuration | Can be added, replaced, removed |
| Example | `max-rows=5000` | `orderService` |

How to choose:

- Use a Servlet init parameter if only one Servlet needs that configuration.
- Use a context init parameter if multiple components in the same application need to read the same startup configuration.
- Use a context attribute if you need to share a runtime object with an application-level lifecycle.
- Use a session attribute for data tied to a user's session.
- Use a request attribute for data existing only during a single request execution.

Do not place passwords, tokens, or private keys into init parameters simply because they are convenient to declare in XML. Secrets should be supplied from a secret manager, environment variables, or the platform's security mechanism with appropriate access policies.

## 8. Web application resources and paths

`ServletContext` can access resources packaged inside a web application without needing to know the physical directory where the application was unpacked.

Example structure:

```text
orders.war
├── index.html
├── images/
│   └── logo.png
└── WEB-INF/
    ├── web.xml
    └── classes/
        └── application.properties
```

Use `getResourceAsStream()` to read resources:

```java
try (InputStream input =
        getServletContext().getResourceAsStream(
                "/WEB-INF/classes/application.properties")) {

    if (input == null) {
        throw new ServletException("Configuration resource not found");
    }

    Properties properties = new Properties();
    properties.load(input);
}
```

`ServletContext` paths begin with `/` and are resolved relative to the web application root. `WEB-INF` cannot be accessed directly by clients over HTTP, yet server-side code can read resources located inside it.

`getRealPath()` may return a filesystem path if the container has unpacked the resources. When an application runs directly from a WAR or in an environment without a corresponding physical path, the method can return `null`. Therefore, use `getResourceAsStream()` or `getResource()` when you only need to read packaged resources.

Do not write uploaded files or runtime data inside the WAR or the application deployment directory. Those files can be lost during redeploy, overwritten, or fail to be shared across nodes. Use external storage with proper permissions and backup policies.

## 9. RequestDispatcher and internal navigation

`ServletContext` provides `getRequestDispatcher(path)` to create a dispatcher targeting a resource within the same web application. Dispatchers can be used to forward or include requests.

Example:

```java
RequestDispatcher dispatcher =
        getServletContext().getRequestDispatcher(
                "/WEB-INF/views/orders.jsp");

dispatcher.forward(request, response);
```

Paths starting with `/` are interpreted relative to the context root. A path to `/WEB-INF/views/orders.jsp` can be invoked by a server-side dispatcher even though clients cannot directly access the `WEB-INF` directory.

`forward()` transfers processing control to the target resource; the response must not have been committed prior to forwarding. If the response is already committed, forwarding can fail. `include()` inserts the output of the target resource into the current response; an included resource cannot arbitrarily change the status or headers already set by the caller.

Dispatchers can route requests through Filters mapped to the corresponding dispatcher type (`REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, `ASYNC`). When investigating why a Filter runs multiple times, check dispatcher mappings.

## 10. Registering Servlets and Filters via ServletContext

During application initialization, `ServletContext` allows programmatic component registration. This approach is commonly used by a `ServletContainerInitializer` or `ServletContextListener` to integrate frameworks and modules.

Conceptual example:

```java
public class ApiRegistrationListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        ServletRegistration.Dynamic registration =
                context.addServlet("healthServlet", HealthServlet.class);

        if (registration != null) {
            registration.addMapping("/health");
            registration.setLoadOnStartup(1);
        }
    }
}
```

Dynamic registration must happen during the phase while the application is still permitted to configure components. Once the Context finishes initialization, registration APIs such as `addServlet()` or `addFilter()` can no longer be used to arbitrarily alter application structure. If the Servlet name already exists, `addServlet()` may return `null`; verify the return value before configuring mappings.

Other dynamic configuration APIs include:

- `addFilter()` to register a Filter.
- `addListener()` to register a Listener.
- `setInitParameter()` to set context init parameters during configuration.
- Methods on registration objects to configure mappings, async support, and component init parameters.

Do not attempt to re-register Servlets/Filters on every incoming request. Dynamic configuration belongs to startup, whereas request processing simply uses the structure initialized by the container.

## 11. Listeners and application initialization order

`ServletContext` is the attachment point for web application lifecycle events. Key Listeners:

| Listener | Role |
|---|---|
| `ServletContextListener` | Receives Context initialization and destruction events |
| `ServletContextAttributeListener` | Tracks attributes being added, replaced, or removed |
| `ServletRequestListener` | Tracks request lifecycle |
| `HttpSessionListener` | Tracks session creation and destruction |

Example registering a listener in `web.xml`:

```xml
<listener>
    <listener-class>
        com.example.ApplicationStartupListener
    </listener-class>
</listener>
```

`contextInitialized()` is invoked when the Context begins initializing. This is the right moment to create shared services, read context parameters, and store dependencies in context attributes. `contextDestroyed()` is where executors, schedulers, connections, or resources created by the application are released.

Tomcat also initializes Servlets according to `load-on-startup` settings. Servlets with `load-on-startup` are initialized during startup in configured order; non-eager Servlets may initialize on the first request. Consequently, a Context can finish deploying while a lazy Servlet's initialization failure only appears when its endpoint is invoked.

If a Listener creates a service that a Servlet uses in `init()`, ensure component registration and ordering follow the Servlet specification. Avoid relying on unspecified initialization order across annotations or components with no explicit ordering relationship.

## 12. Sharing scope, thread safety, and multiple instances

`ServletContext` attributes are shared across requests and threads within the same web application in the same JVM. This does not mean stored objects are automatically thread-safe.

Unsafe example:

```java
// Unsafe if multiple requests modify this map concurrently.
Map<String, Integer> counters = new HashMap<>();
context.setAttribute("counters", counters);
```

If multiple requests update it simultaneously, `HashMap` provides no concurrency protection. Use an appropriate structure:

```java
Map<String, AtomicInteger> counters = new ConcurrentHashMap<>();
context.setAttribute("counters", counters);
```

Even with `ConcurrentHashMap`, evaluate the thread safety of objects stored inside the map. The container only manages attribute operations; it does not synchronize the internal state of application-supplied objects.

`ServletContext` scope is also confined to a single JVM and a single web application. When running multiple Tomcat nodes behind a load balancer, each node maintains its own `ServletContext`. Updating a context attribute on Node A does not propagate to Node B. Data needing cross-node sharing must reside in a database, distributed cache, or appropriate coordination system.

When an application reloads or redeploys, the old Context is destroyed and a new Context is created. Attributes and objects in the old Context are not persistent storage. Listeners must stop threads and schedulers and release classloader references to prevent resource leaks upon reload.

## 13. Comprehensive example: private vs. shared configuration

Suppose the `Orders` web application has two Servlets:

- `OrderServlet` needs its own `max-rows` configuration.
- `HealthServlet` needs to read the application name.
- Both share an `OrderService` created when the Context starts.

`web.xml`:

```xml
<web-app>
    <context-param>
        <param-name>application-name</param-name>
        <param-value>Orders Portal</param-value>
    </context-param>

    <listener>
        <listener-class>
            com.example.ApplicationStartupListener
        </listener-class>
    </listener>

    <servlet>
        <servlet-name>orderServlet</servlet-name>
        <servlet-class>com.example.OrderServlet</servlet-class>
        <init-param>
            <param-name>max-rows</param-name>
            <param-value>5000</param-value>
        </init-param>
        <load-on-startup>1</load-on-startup>
    </servlet>

    <servlet-mapping>
        <servlet-name>orderServlet</servlet-name>
        <url-pattern>/orders</url-pattern>
    </servlet-mapping>

    <servlet>
        <servlet-name>healthServlet</servlet-name>
        <servlet-class>com.example.HealthServlet</servlet-class>
    </servlet>

    <servlet-mapping>
        <servlet-name>healthServlet</servlet-name>
        <url-pattern>/health</url-pattern>
    </servlet-mapping>
</web-app>
```

Listener creates the service and stores it in context:

```java
public class ApplicationStartupListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.setAttribute("orderService", new OrderService());
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        OrderService service =
                (OrderService) context.getAttribute("orderService");

        if (service != null) {
            service.close();
        }
    }
}
```

`OrderServlet` reads both its private configuration and the shared service:

```java
public class OrderServlet extends HttpServlet {

    private int maxRows;
    private OrderService orderService;

    @Override
    public void init() throws ServletException {
        String value = getServletConfig()
                .getInitParameter("max-rows");

        try {
            maxRows = Integer.parseInt(value);
        } catch (RuntimeException ex) {
            throw new ServletException("Invalid max-rows", ex);
        }

        orderService = (OrderService) getServletContext()
                .getAttribute("orderService");

        if (orderService == null) {
            throw new ServletException("OrderService is unavailable");
        }
    }
}
```

`HealthServlet` reads the context parameter:

```java
public class HealthServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String appName = getServletContext()
                .getInitParameter("application-name");

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().println(appName + " is running");
    }
}
```

This example demonstrates three scopes:

- `max-rows` belongs to `OrderServlet`'s `ServletConfig`.
- `application-name` belongs to `ServletContext` configuration.
- `orderService` is a context attribute sharing a runtime object across the application.

In real applications, `OrderService` must have proper lifecycle management and be thread-safe. You also need to handle dependency creation, startup errors, and resource closing in the Listener.

## 14. Common errors and troubleshooting

| Symptom | Common cause | What to check |
|---|---|---|
| `getInitParameter()` returns null | Wrong parameter name, declared in wrong scope, or descriptor not loaded | Check `servlet-name`, `context-param`, and deployment metadata |
| Servlet cannot retrieve `ServletConfig` | Overrode `init(ServletConfig)` without calling `super.init(config)` | Inspect the `init` implementation |
| Servlet A reads parameter, Servlet B cannot | Parameter was declared only for Servlet A | Move to `context-param` if genuinely shared |
| Context attribute returns null | Listener did not run, attribute name mismatch, or different application Context | Check startup logs and where `setAttribute` is called |
| `NullPointerException` on first request | Service not yet created or incorrect init order | Check Listener and Servlet `load-on-startup` |
| Attribute value changes unexpectedly | Multiple threads updating a mutable object concurrently | Check thread safety and synchronization |
| Attributes vanish after redeploy | A new Context was created; attributes live only in memory | Use persistent storage if data must survive redeploys |
| `getRealPath()` returns null | Resource has no physical filesystem path | Use `getResource`/`getResourceAsStream` |
| Dynamic registration fails | Registered too late or component name already exists | Check startup phase and return values |
| Another app cannot see context attribute | `ServletContext` is scoped per web application | Use proper inter-app communication or shared storage |

When debugging, log the Context name, Servlet name, and lifecycle phase clearly. Never log entire attribute objects or secrets. If bugs appear after redeploy, also verify whether old resources were closed and whether old threads still hold references to the Context's classloader.

## 15. Checklist for using ServletConfig and ServletContext

- [ ] Use `ServletConfig` for init parameters belonging to a single Servlet.
- [ ] Use `context-param` for startup configuration read by multiple components in the same application.
- [ ] Use context attributes for runtime objects shared within the same web application.
- [ ] Read and validate configuration during the init/startup phase.
- [ ] If overriding `init(ServletConfig)`, ensure the superclass initialization contract is preserved.
- [ ] Create shared services in a Listener or dependency injection mechanism with an explicit lifecycle.
- [ ] Ensure objects stored in context attributes are thread-safe under concurrent access.
- [ ] Never store request/session-specific state or unprotected secrets in context attributes.
- [ ] Use `getResourceAsStream` instead of relying on `getRealPath` when reading packaged resources.
- [ ] Only register Servlets/Filters dynamically during the allowed startup phase.
- [ ] Close executors, schedulers, and resources in `contextDestroyed`.
- [ ] Do not treat `ServletContext` attributes as shared storage across multiple JVMs or nodes.
- [ ] Test startup, concurrent requests, reload, and redeploy.

`ServletConfig` provides configuration specific to one Servlet instance; `ServletContext` provides the environment and shared area for the entire web application. Init parameters describe configuration, whereas attributes hold runtime objects or state. By choosing the right scope and managing lifecycle, thread safety, and resources properly, Tomcat applications become easier to configure, test, and operate without deployment or redeploy failures.
