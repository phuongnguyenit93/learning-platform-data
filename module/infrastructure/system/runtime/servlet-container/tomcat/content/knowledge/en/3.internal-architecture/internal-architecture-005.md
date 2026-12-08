# Context and a Web Application

In Apache Tomcat, a web application is deployed and operated inside a **Context**. Context is the unit Tomcat uses to bind an application to a virtual host and a context path, managing the application's lifecycle, resource configuration, sessions, and servlet components.

For example, a server might host two applications:

- `https://shop.example.com/orders/` is mapped to the orders application.
- `https://shop.example.com/catalog/` is mapped to the product catalog application.

Both applications can run within the same Tomcat instance, the same JVM, and the same Host, yet each application has its own Context. Context helps Tomcat route requests and manage the configuration, resources, classloader, and lifecycle of each individual application.

## 1. Web Applications and Context in Tomcat's Architecture

### 1.1. What is a web application?

A Java web application running on the Servlet API is typically packaged as a WAR (Web Application Archive) file or deployed as an unpacked directory. An application can contain servlets, filters, listeners, JSP pages, static resources, Java libraries, and deployment configuration.

Example structure of an application named `orders`:

```text
orders/
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/orders/OrdersServlet.class
│   └── lib/
│       ├── orders-service.jar
│       └── json-library.jar
└── META-INF/
    └── context.xml
```

Key parts:

- Resources outside `WEB-INF` such as HTML, CSS, JavaScript, and images can be served directly via the application's resource mechanism.
- `WEB-INF/web.xml` is the application's deployment descriptor, used to declare servlets, filters, listeners, initialization parameters, and security constraints according to the Servlet specification.
- `WEB-INF/classes` holds the application's own classes and resources.
- `WEB-INF/lib` holds JAR libraries specific to the application.
- `META-INF/context.xml` may hold a Tomcat-specific Context descriptor, depending on the Host's deployment policy.

Clients cannot directly access contents inside `WEB-INF` or `META-INF` via ordinary URLs. This is the internal configuration and component area of the application.

### 1.2. Where does Context sit in the Container tree?

Tomcat organizes processing components into a Container tree. In a typical configuration, the tree looks like this:

```mermaid
flowchart TD
    E[Engine] --> H1[Host: shop.example.com]
    E --> H2[Host: admin.example.com]
    H1 --> C1[Context: /orders]
    H1 --> C2[Context: /catalog]
    H2 --> C3[Context: /]
    C1 --> W1[Wrapper: OrdersServlet]
    C1 --> W2[Wrapper: HealthServlet]
    C2 --> W3[Wrapper: CatalogServlet]
```

The tiers have distinct roles:

| Component | Scope | Responsibility |
|---|---|---|
| `Engine` | A processing engine within a Service | Receives requests from connectors and selects the matching Host |
| `Host` | A virtual host | Represents a hostname, e.g., `shop.example.com`, and manages applications deployed on that host |
| `Context` | A web application within a Host | Manages the application's configuration, lifecycle, resources, sessions, and servlet components |
| `Wrapper` | A servlet declared within a Context | Manages the configuration and lifecycle of the corresponding servlet |

Thus, a web application deployed in Tomcat usually corresponds to a Context under a Host. A Context is neither the entire Tomcat server nor a separate JVM.

In Tomcat's source code, `org.apache.catalina.Context` is the container abstraction for a web application; the standard implementation is `StandardContext`. Context holds Wrappers, a pipeline, application configuration, and components supporting application startup and shutdown.

### 1.3. Distinguishing `Context` and `ServletContext`

These two names are closely related but belong to two different perspectives:

- **Catalina `Context`:** Tomcat's internal container object, participating in the Engine–Host–Context–Wrapper tree and managing the application lifecycle.
- **`jakarta.servlet.ServletContext` or `javax.servlet.ServletContext`:** the API that application code uses to access the shared environment of the web application.

`ServletContext` is the runtime interface provided to the application. Depending on the Tomcat version, the Servlet API package may be `javax.servlet` (Tomcat 9 and earlier Servlet generations) or `jakarta.servlet` (Tomcat 10 and above). This is a critical namespace difference when compiling and deploying applications.

Example of a servlet reading the context path and a configuration parameter:

```java
// Example for Jakarta Servlet API (Tomcat 10+)
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class ApplicationInfoServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws ServletException, IOException {

        jakarta.servlet.ServletContext context = getServletContext();
        String contextPath = context.getContextPath();
        String environment = context.getInitParameter("application.environment");

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().printf(
                "Context path: %s%nEnvironment: %s%n",
                contextPath,
                environment);
    }
}
```

`ServletContext` is shared among servlets and components within the same web application. For instance, an application can use context attributes to share a common object at runtime. These attributes are not automatically shared with other Contexts.

## 2. Context Path and How Tomcat Selects an Application

### 2.1. What is a context path?

The context path is the leading segment of the URL path used to route a request to a web application within a Host. A context path normally starts with `/`; the ROOT application has an empty context path (`""`).

Examples:

| URL | Context path | Remaining path inside application |
|---|---|---|
| `https://shop.example.com/orders/api/items` | `/orders` | `/api/items` |
| `https://shop.example.com/catalog/products/10` | `/catalog` | `/products/10` |
| `https://shop.example.com/` | `""` (ROOT) | `/` |

Tomcat processes routing in these main steps:

1. Connector receives the HTTP request.
2. Engine selects the Host based on the request's hostname information, typically the `Host` header in HTTP/1.1 or `:authority` in HTTP/2; if no Host matches, the default Host may be used.
3. Host selects the Context whose context path matches the URL path. When multiple context paths could match, the most specific context rule applies.
4. Context further selects the Wrapper/servlet according to servlet mapping.
5. The Filter chain executes before the matching servlet as configured; the servlet processes the request and generates the response.

SNI in TLS and HTTP Host play different roles. SNI helps TLS select the matching certificate/TLS configuration during the handshake; Host or `:authority` helps the HTTP layer route the request to a virtual host. When a proxy is misconfigured, the hostname used in TLS and the hostname sent over HTTP can diverge, resulting in choosing the right certificate yet routing to an unintended application or vice versa.

### 2.2. Context path inferred from deployment name

With common automatic deployment, Tomcat derives the context path from the WAR or directory name inside the Host's `appBase`:

| Artifact in `appBase` | Context path |
|---|---|
| `orders.war` or `orders/` directory | `/orders` |
| `catalog.war` or `catalog/` directory | `/catalog` |
| `ROOT.war` or `ROOT/` directory | `""` (ROOT) |

The name `ROOT` is a special convention for deploying an application at the root of the website. For example, `https://shop.example.com/` is served by the ROOT Context if the Host has deployed that application.

Tomcat supports representing multi-segment context paths using the `#` symbol in the artifact or context descriptor name. For example, `reports#monthly.war` corresponds to context path `/reports/monthly`. In operations, keep naming conventions consistent to avoid confusion between filenames and URLs.

Do not confuse context path with servlet mapping. For Context `/orders`, a servlet can be mapped to `/api/*`, `/health`, or another pattern. The context path selects the application; servlet mapping selects the servlet inside that application.

### 2.3. Example of routing a request

Suppose Tomcat has Host `shop.example.com` with Context `/orders`. The application declares servlet mapping `/api/*` for `OrdersServlet`. When a browser sends:

```http
GET /orders/api/items/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

The application and servlet selection flow can be visualized as follows:

```mermaid
flowchart TD
    R[HTTP request<br/>Host: shop.example.com<br/>Path: /orders/api/items/42]
    R --> E[Engine]
    E --> H[Host: shop.example.com]
    H --> C[Context: /orders]
    C --> F[Application Filter chain]
    F --> W[Wrapper: OrdersServlet<br/>Mapping /api/*]
    W --> S[OrdersServlet handles /api/items/42]
    S --> O[HTTP response]
```

Inside the application, `request.getContextPath()` returns `/orders`, while `request.getServletPath()` and `request.getPathInfo()` reflect the URL portions handled by the servlet mapping depending on the mapping type and specific request. When building internal links, use the context path rather than hard-coding `/` at the domain root so the application still works if deployed under a different context path.

## 3. Structure and Configuration of a Context

Tomcat receives configuration from multiple layers. Distinguish between server-wide configuration, default Context configuration, and per-application configuration.

### 3.1. `server.xml` and Host configuration

`server.xml` describes the server structure, Services, Engines, Hosts, Connectors, and container-level settings. A Host can specify `appBase` as the directory containing automatically deployed web applications.

Abbreviated Host configuration example:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host
        name="shop.example.com"
        appBase="webapps"
        unpackWARs="true"
        autoDeploy="true">
    </Host>
</Engine>
```

- `name`: virtual host name.
- `appBase`: application directory of the Host; relative paths are resolved against Tomcat's base directory.
- `unpackWARs`: indicates whether WAR files are unpacked into directories upon deployment.
- `autoDeploy`: allows the Host to monitor and deploy modified artifacts while Tomcat is running.

The values above are examples only. In production, use a controlled release process and avoid letting updates to a WAR or running directory trigger an unplanned redeploy. `server.xml` is a server-level configuration; modifying this file usually requires restarting Tomcat and can affect multiple applications.

### 3.2. Context descriptor

A Context descriptor is an XML file containing Tomcat-specific configuration for a Context. Common locations include:

- `META-INF/context.xml` inside the application WAR or directory.
- `$CATALINA_BASE/conf/[engine]/[host]/[context-name].xml`, for example `conf/Catalina/shop.example.com/orders.xml`.
- `conf/context.xml` to provide shared default configuration for Contexts.
- `conf/[engine]/[host]/context.xml.default` to provide default configuration for Contexts belonging to a Host.

Example external descriptor at `conf/Catalina/shop.example.com/orders.xml`:

```xml
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
</Context>
```

When the descriptor resides inside the Host's configuration directory, the filename determines the context path: `orders.xml` corresponds to `/orders`; `ROOT.xml` corresponds to ROOT. With this deployment method, you do not need to declare the `path` attribute in the `Context` element; Tomcat infers the path from the descriptor filename. This also avoids mismatches between the `path` inside the XML file and the deployment filename.

If the application is placed outside `appBase`, the descriptor can explicitly specify `docBase`:

```xml
<Context
    docBase="/srv/tomcat-apps/orders"
    reloadable="false">
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
</Context>
```

`docBase` points to the unpacked application directory or WAR file. The example above uses an absolute path outside `appBase`. Avoid deploying the same application twice via both an artifact in `appBase` and a descriptor pointing to that same artifact, as this can cause conflicts or unwanted deployment behavior.

In automatic deployment, Tomcat can read a Context descriptor packaged in `META-INF/context.xml` according to the Host's `deployXML` policy. When separating environment configuration from the artifact is desired, an external descriptor under `conf/[engine]/[host]/` is often more convenient. Check your environment's deployment policy to see whether packaged descriptors are accepted or copied.

Do not place database passwords, tokens, or private keys directly inside a WAR or commit them to Git. Supply secrets via your environment's secret management mechanism and restrict read permissions on configuration files.

### 3.3. `web.xml` is not a Context descriptor

The two XML files have different names and purposes:

| File | Belongs To | Typical Configuration |
|---|---|---|
| `WEB-INF/web.xml` | Web application per Servlet specification | Servlets, servlet mappings, filters, listeners, context-params, session-config, and security constraints |
| `META-INF/context.xml` or descriptor under `conf/...` | Tomcat Context | Container configuration such as JNDI resources, watched resources, and Context attributes |

Example `web.xml` declaring an application-wide parameter and a servlet:

```xml
<!-- Example for Tomcat 10.1+ / Jakarta Servlet 6.0 -->
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <context-param>
        <param-name>application.environment</param-name>
        <param-value>production</param-value>
    </context-param>

    <servlet>
        <servlet-name>orders</servlet-name>
        <servlet-class>com.example.orders.OrdersServlet</servlet-class>
    </servlet>

    <servlet-mapping>
        <servlet-name>orders</servlet-name>
        <url-pattern>/api/*</url-pattern>
    </servlet-mapping>
</web-app>
```

The XML example above uses Jakarta Servlet 6.0, suitable for Tomcat 10.1+. For Tomcat 10.0, use the Servlet 5.0 descriptor; for Tomcat 9, use Servlet 4.0 and the `javax` namespace. Applications targeting Tomcat 9 are typically compiled against `javax.servlet`; Tomcat 10 and above use `jakarta.servlet`, so you cannot arbitrarily swap the namespace without updating dependencies and source code.

### 3.4. Default configuration and specific configuration

Tomcat can apply a default Context configuration across multiple applications, then layer specific configuration for an individual Context. This organization lets administrators set shared policies while each application declares only what differs.

For example:

- Default configuration may declare watched resources or shared session policies.
- Context `/orders` may reference its own JNDI DataSource for the orders system.
- Context `/catalog` may use a different DataSource and different application parameters.

When overlapping configurations exist, understand the order of precedence and override rules for that configuration type. Do not assume that a file closer to the application always wins; consult documentation for the exact Tomcat version and startup logs to verify the effective values.

## 4. ServletContext and Application Resource Scope

### 4.1. Shared data within a single application

`ServletContext` represents the shared runtime environment of a web application. This API enables:

- Retrieving the context path via `getContextPath()`.
- Reading context initialization parameters via `getInitParameter()`.
- Storing and retrieving context attributes via `setAttribute()` and `getAttribute()`.
- Locating internal resources via `getResource()` or `getResourceAsStream()`.
- Creating a `RequestDispatcher` to forward or include resources.
- Writing logs via the ServletContext API.

Example listener creating a shared configuration object:

```java
// Jakarta Servlet API: Tomcat 10+
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public class ApplicationBootstrap implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        String environment = context.getInitParameter("application.environment");

        context.setAttribute("application.environment", environment);
        context.log("Orders application initialized for " + environment);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().log("Orders application is stopping");
    }
}
```

A listener can be declared in `web.xml` or registered via annotation if supported by the application and deployment configuration. In real applications, handle missing parameters and manage the lifecycle of objects the listener creates.

Do not use context attributes as persistent storage. When a Context stops or redeploys, in-memory application objects are lost along with the corresponding classloader. Data that must survive restarts needs to be stored in a database, message broker, or suitable storage system.

### 4.2. Distinguishing Context, Session, and Request Scopes

The Servlet API defines distinct data scopes. Choosing the wrong scope can leak data between users or keep data alive longer than intended.

| Scope | API Object | Lifetime | Used For |
|---|---|---|---|
| Application | `ServletContext` | From application initialization until Context stops | Configuration and objects shared across requests in the application |
| User session | `HttpSession` | According to timeout and invalidation policy | State tied to a login session or user |
| Single request | `ServletRequest` / `HttpServletRequest` | During processing of one request | Intermediate data for the current request |

Context attributes are shared across requests and sessions within the same application. Therefore, do not store private user data in `ServletContext`. If multiple threads access a mutable context attribute, the application must ensure thread safety itself.

A Context's sessions are also scoped per application. Session cookies are typically issued with a path matching the context path, so the browser sends cookies to the corresponding application. When deploying multiple applications on the same domain, design cookie names, cookie paths, and authentication policies carefully to avoid collisions or unintended session sharing.

### 4.3. Resources and JNDI per Context

Applications often need a DataSource, mail session, or container-managed resources. Tomcat can declare resources in the Context descriptor and let the application look them up via JNDI. Resource names typically live under `java:comp/env`, the application's environment naming context.

Example Java code looking up a configured DataSource:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

InitialContext initialContext = new InitialContext();
DataSource dataSource = (DataSource) initialContext.lookup(
        "java:comp/env/jdbc/OrdersDB");
```

`javax.sql.DataSource` belongs to Java SE, so it retains the `javax.sql` namespace even when an application migrates to the Jakarta Servlet API. The JNDI name must match the configured resource and the application's resource reference declaration exactly. Details on pool configuration, drivers, and credentials depend on the database type and Tomcat version; they belong in dedicated JNDI/resource guides.

Context can provide an isolated namespace and resources for each application. Two applications can both look up `java:comp/env/jdbc/OrdersDB` while being mapped to two different DataSource configurations.

## 5. Lifecycle of a Context

Context has its own lifecycle managed by Tomcat. Starting or stopping one Context does not necessarily stop the entire JVM or other Contexts on the same Host.

### 5.1. From artifact to running Context

When Tomcat starts up or detects a new application, Host deploys the artifact and creates a Context. The general process includes:

1. **Artifact discovery:** Host locates the WAR, application directory, or Context descriptor in configured locations.
2. **Identity resolution:** Tomcat determines the Host, context path, `docBase`, and Context configuration.
3. **Context creation:** the container creates the Context object and loads related configuration.
4. **Application classloader creation:** the application's classes and libraries are made available to the web application classloader.
5. **Reading web configuration:** Tomcat processes `web.xml`, annotations, web fragments, and related configuration per the Servlet specification.
6. **Component initialization:** listeners, filters, and servlets are initialized according to application rules and configuration; servlets with `load-on-startup` may be initialized during application startup.
7. **Serving requests:** once the Context starts successfully, matching requests can be routed to the application.

The internal sequence has many steps depending on version and configuration. Operationally, it is important to distinguish between Tomcat detecting an artifact and the Context having started successfully. The mere presence of a WAR file in `webapps` does not prove the application is ready to accept requests.

### 5.2. Starting and stopping an application

During startup, Tomcat initializes container components and invokes application lifecycle callbacks. `ServletContextListener.contextInitialized()` allows the application to prepare shared resources; filters and servlets are initialized as configured. If a required component fails to initialize, the Context may fail to transition to an active state.

When stopping or undeploying, Tomcat invokes application stop callbacks, stops filters/servlets, and releases container-managed resources. The application must also clean up resources it created itself, such as:

- Self-created threads or executors.
- Timers, schedulers, and background tasks.
- Manually registered JDBC drivers.
- `ThreadLocal` variables holding references to application classes.
- Static caches, callbacks, or listeners registered in shared components.
- Connections and clients to external systems.

If an application-created thread keeps running after the Context is undeployed, it can retain a reference to the old classloader and cause a classloader leak. Therefore, shut down executors, cancel tasks, close pools, and unregister listeners during lifecycle cleanup.

### 5.3. Redeploy and impact on users

Redeployment usually recreates the Context or classloader to load a new application version. This can discard in-memory objects and invalidate active sessions unless the system has an appropriate session persistence or replication mechanism. Users may have to log in again or resend requests.

Do not treat replacing a WAR file while Tomcat is running as an instantaneous, zero-risk swap. Auto deployment can trigger stopping and restarting the Context; in-flight requests, sessions, connection pools, and background tasks must all be accounted for. For critical systems, use a rollout process with readiness checks, traffic draining, and a rollback plan.

## 6. Boundaries and Isolation Between Contexts

### 6.1. Each application has its own management area

Context establishes management boundaries at the servlet container level:

- Servlet mappings, filters, listeners, and web configuration belong to the respective application.
- `ServletContext` attributes are scoped to the application.
- Session manager and cookie/session settings are tied to the application.
- The web application classloader loads the application's classes and libraries.
- JNDI resources can be declared per Context.
- A Context can be started, stopped, or redeployed independently while the Host and Engine keep running.

This allows multiple applications to run inside a single Tomcat while maintaining separate configurations and lifecycles. For example, you can update `/catalog` without redeploying `/orders`, provided the change does not affect shared components or server-level settings.

### 6.2. Context is not an OS security boundary

Contexts inside the same Tomcat still share the JVM, heap, CPU, OS process, and certain server-level libraries. Critical failures such as `OutOfMemoryError`, a JVM crash, Engine misconfiguration, or OS issues can affect all applications. Shared libraries and file permissions can also create cross-application impact if not tightly controlled.

Therefore:

- Do not treat Context as a security sandbox for running untrusted code.
- Restrict file and secret permissions for the account running Tomcat.
- Do not share mutable static state between applications via shared libraries.
- Monitor heap limits, threads, connection pools, and system resources at both the JVM level and per-application level.
- If strong fault, resource, or OS-permission isolation is required, consider running applications in separate JVMs/processes or containers.

### 6.3. Classloaders and libraries

Each web application has its own classloader to load classes in `WEB-INF/classes` and JARs in `WEB-INF/lib`. Because of this, two applications can use different library versions without necessarily conflicting. However, Java and Servlet API classes provided by the platform/container must follow delegation rules and must not be packaged arbitrarily inside `WEB-INF/lib`.

Some libraries can be placed at the Tomcat level to share via the common classloader. This reduces duplication, but upgrading a shared library can impact multiple Contexts. Only elevate a library to the shared level when version dependencies and classloader lifecycles are clearly understood. Detailed delegation mechanisms, class lookup order, and conflict resolution belong to the dedicated classloader topic.

## 7. Deploying an Application into a Context

### 7.1. Automatic deployment in `appBase`

Suppose a Host uses `appBase="webapps"`. You can deploy the `orders` application by placing its WAR in this directory:

```text
$CATALINA_BASE/
└── webapps/
    ├── ROOT.war
    ├── orders.war
    └── catalog.war
```

With Host configuration permitting corresponding deployment, Tomcat can unpack `orders.war` into an `orders/` directory and create Context `/orders`. When deploying via `appBase`, the WAR/directory name is the primary basis for determining the context path.

Basic verification procedure:

1. Verify the WAR has a valid structure and matches the Servlet API of the Tomcat version.
2. Place the artifact into the right `appBase` of the right Host.
3. Watch startup/deployment logs to detect unpacking, configuration, or application initialization errors.
4. Send requests to the right hostname and context path.
5. Check the health endpoint and access logs to confirm the Context is actually serving requests.

Do not simultaneously modify a deployed WAR or overwrite an application directory while requests are running. Use immutable artifacts and controlled replacement procedures to avoid half-old, half-new states.

### 7.2. Deploying with an external Context descriptor

When you want to separate Tomcat configuration from the artifact, you can place a descriptor at:

```text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── shop.example.com/
            └── orders.xml
```

The `orders.xml` file can point to a `docBase` in a separate deployment location. This suits keeping environment configuration outside the WAR, such as data paths or container-managed resources. Ensure the Tomcat account has access permissions for both the descriptor and `docBase`.

When using an external descriptor, the context path is determined from the filename per Tomcat conventions. Do not place another WAR with the same name in `appBase` if the descriptor already deploys the same application another way.

### 7.3. Deploy, undeploy, and administration

Tomcat can be managed via appropriate tools such as Tomcat Manager, JMX, or automated deployment pipelines. Administrative access must be tightly restricted; never expose management interfaces to the Internet without proper access controls, network restrictions, and authentication.

A successful deployment must be evaluated using multiple signals: correct artifact version, Context in running state, health check endpoint returning expected results, database/message broker connections working, and logs free of initialization errors. Merely seeing a WAR file in `webapps` or getting a default Tomcat page does not prove the right application has deployed.

## 8. Diagnosing Context-Related Issues

When requests do not reach the right application, inspect from the outside in.

### 8.1. Check Host and Context path

- Do the hostname in the URL and HTTP header point to the right virtual host?
- Does DNS resolve the client to the right IP/load balancer?
- Does the context path match the WAR, directory, or descriptor name?
- Is the application deployed under ROOT or under a specific path?
- Does the proxy preserve the right Host/`:authority` and path when forwarding?

If the TLS handshake succeeds yet requests receive content from a different application, inspect SNI, HTTP Host, and virtual host configuration. A valid TLS certificate does not guarantee the request was routed to the right Context.

### 8.2. Distinguish Context errors from servlet mapping errors

| Symptom | Points to Check |
|---|---|
| 404 for all URLs under `/orders` | Was Context `/orders` deployed and started successfully? Is the context path right? |
| Static pages work but API returns 404 | Servlet mapping, filter mapping, framework routes, and remaining path after context path |
| Request enters the wrong application | Default Host, Host header, context path, and proxy rewrite |
| 500 immediately on startup or first request | Context logs, listeners, filters, servlets, dependencies, and resource configuration |
| Old application still appears after replacing WAR | Auto deployment, redeploy timing, duplicate artifact names, and deployment logs |
| Fails only after redeploy | Classloader leak, unstopped background threads, unclosed resources, or invalidated sessions |

A `404` status code alone does not tell whether the error is at the Context level or servlet mapping level. Cross-check access logs, deployment logs, and application logs to see whether the request ever reached the intended Context.

### 8.3. Logs and information to collect

When investigating, record:

- Request Host name and context path.
- Artifact name, deployment timestamp, and application version.
- Context state in Tomcat Manager/JMX if enabled and properly secured.
- Tomcat logs around deploy/start/stop times.
- Access logs including request path, status, and processing time.
- Stack traces and correlation IDs in application logs.
- Recent changes to the Context descriptor, `web.xml`, JNDI resources, and proxy configuration.

Avoid leaving overly verbose logging enabled long-term or logging credentials, cookies, and tokens. When raising log levels for an investigation, time-box the change and revert the configuration once sufficient evidence is collected.

## 9. Hands-On: Deploying and Verifying Context `/orders`

Suppose you have an `orders.war` application compatible with the running Tomcat version and Host `shop.example.com` uses `webapps` as its `appBase`.

**Step 1 — Identify the deployment location.** Inspect the Host configuration to verify `appBase`, `unpackWARs`, and `autoDeploy`. Confirm you are operating on the right `CATALINA_BASE` and the right Tomcat instance.

**Step 2 — Inspect the artifact.** Check that the WAR has a valid `WEB-INF`, required libraries, and the matching Servlet namespace. If the application uses Jakarta Servlet API, do not package old `javax.servlet` libraries inside the application.

**Step 3 — Deploy the artifact.** Place `orders.war` in `webapps` following your release process. Tomcat derives Context path `/orders` from the artifact name if Host configuration allows automatic deployment.

**Step 4 — Check logs.** Confirm Tomcat detects the WAR, creates the Context, and reports successful deployment. If exceptions occur in listeners or resource initialization, resolve them before opening traffic.

**Step 5 — Send a request to the right Host and Context path.** For example:

```bash
curl -i -H "Host: shop.example.com" \
  http://127.0.0.1:8080/orders/health
```

This command only applies when Tomcat's HTTP connector is listening on `127.0.0.1:8080`. If testing via HTTPS or a reverse proxy, use the URL and headers corresponding to your environment. The `/health` endpoint must be implemented by the application; Tomcat does not automatically create this endpoint for every application.

**Step 6 — Verify scope.** If there is a `/catalog` application, verify `/catalog` still works after deploying or redeploying `/orders`. Also inspect sessions, JNDI resources, and logs of both applications if they share server-level libraries or services.

**Step 7 — Record rollback steps.** Keep the previous artifact and recovery instructions ready. When a new version fails to start or fails health checks, drain traffic from the failing instance, restore the known-good artifact/configuration, and verify the old Context starts cleanly.

## 10. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Misnaming WAR or descriptor | Context path differs from expected URL | Standardize artifact names and verify context path rules |
| Confusing ROOT with a path-based application | Application appears at the wrong URL | Use `ROOT.war` for root context or an appropriate name for a separate path |
| Confusing `web.xml` with `context.xml` | Declarations placed in wrong file or Tomcat does not apply them as expected | Distinguish whether config belongs to Servlet API or Tomcat container |
| Putting Context in `server.xml` for every app | Server config becomes hard to maintain and redeploy is inflexible | Prefer separate descriptors in Host config dir or standardized deploy mechanisms |
| Deploying the same `docBase` via multiple mechanisms | Conflicts or unpredictable redeploys | Pick only one deployment method per application/Context |
| Leaving `reloadable="true"` in production | Tomcat constantly scans classes/resources, impacting performance and risking unintended reloads | Disable `reloadable` in production; use a controlled release pipeline |
| Failing to clean up threads and resources on undeploy | Old classloader retained; memory or connection leaks | Stop executors, close pools, and unregister in lifecycle cleanup |
| Packaging the wrong Servlet API | `ClassNotFoundException`, `NoSuchMethodError`, or compatibility errors | Compile against the target Tomcat/Servlet API version and let the container provide the standard API |
| Assuming Context completely isolates applications | Misjudging blast radius when JVM encounters failures | Use separate processes/containers when strong isolation is required |

## 11. Key Takeaways

- Context is the unit Tomcat manages for a single web application inside a Host; it binds the application to a context path and an independent lifecycle.
- `org.apache.catalina.Context` is Tomcat's internal abstraction; `ServletContext` is the runtime API used by the application.
- Engine selects Host, Host selects Context, and Context selects Wrapper/servlet. Context path and servlet mapping are two separate routing steps.
- A WAR/directory name like `orders.war` typically determines `/orders`; `ROOT.war` determines the root-context application.
- `WEB-INF/web.xml` declares application components; the Context descriptor configures Tomcat's behavior for the application.
- Each Context can be deployed, stopped, and redeployed independently, yet applications still share the JVM and server-level resources.
- When investigating incidents, verify Host, context path, deployment status, servlet mapping, and logs in exact order.
