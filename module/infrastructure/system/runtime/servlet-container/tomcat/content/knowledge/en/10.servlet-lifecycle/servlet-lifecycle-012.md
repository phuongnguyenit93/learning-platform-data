# Boundaries Between Standard Servlet Responsibilities and Tomcat-Specific Mechanisms

Servlet is a Java web platform standard, whereas Apache Tomcat is an implementation of that standard. The Servlet Specification defines the APIs and behaviors web applications can rely upon—such as Servlet, Filter, and Listener lifecycles, request/response handling, sessions, dispatching, async processing, declarative security, and multipart uploads. Tomcat supplies the runtime that fulfills these contracts while adding its own mechanisms for configuring connectors, classloaders, Realms, Valves, application deployment, administration, and monitoring.

Distinguishing these two boundaries keeps applications portable across Servlet containers and clarifies for operations teams which configurations belong to the application versus which belong to Tomcat. `web.xml`, `@WebServlet`, `HttpServletRequest`, and `HttpSession` belong to the Servlet API/standard; `server.xml`, `Catalina`, Coyote Connectors, Valves, and `UserDatabaseRealm` are Tomcat-specific concepts or implementation mechanisms.

## 1. The Servlet standard and Apache Tomcat are two distinct layers

The Servlet Specification describes the contract between a web application and a Servlet container. It governs interfaces, annotations, deployment descriptors, request-handling behavior, component lifecycles, and baseline security rules. Applications built against standard APIs can run on any compliant Servlet container, provided they avoid vendor-specific extensions.

Apache Tomcat implements that contract using internal components. Tomcat accepts connections, parses HTTP, selects target applications, instantiates and manages Servlets, invokes Filters, manages sessions, provisions JNDI resources per configuration, and orchestrates lifecycles. Tomcat also exposes extension APIs and configurations for instance administration.

Think of the two layers as follows:

```mermaid
flowchart TB
    APP[Java Web Application]
    API[Servlet API / Servlet Specification]
    CONTAINER[Servlet Container: Apache Tomcat]
    IMPL[Implementation mechanisms: Catalina, Coyote, Realm, Valve, Manager]
    OS[JVM and Operating System]

    APP --> API
    API --> CONTAINER
    CONTAINER --> IMPL
    IMPL --> OS
```

Applications should depend on container-provided Servlet APIs and standard contracts. Tomcat runs the implementation underneath. When an application calls `org.apache.catalina.*` classes directly or reads `server.xml`-specific settings, it becomes coupled to Tomcat and may require changes when migrating to another container.

## 2. Scope of the Servlet Specification

The Servlet standard governs many capabilities that web applications consume directly:

| Area | Standard API or configuration | Core responsibility |
|---|---|---|
| Servlet | `Servlet`, `GenericServlet`, `HttpServlet` | Receive and process requests, generate responses |
| Request/response | `ServletRequest`, `ServletResponse`, `HttpServletRequest`, `HttpServletResponse` | Access request data and construct responses |
| Filter | `Filter`, `FilterConfig`, `FilterChain` | Intercept, augment, or transform request/response processing |
| Listener | `ServletContextListener`, `HttpSessionListener`, request listeners | Receive web application and lifecycle events |
| Context | `ServletContext` | Share information and resources scoped to a web application |
| Session | `HttpSession`, session listeners, and cookie/session tracking | Maintain state across requests |
| Dispatch | `RequestDispatcher`, forward, include, error dispatch | Route processing to other web resources |
| Async | `AsyncContext`, `AsyncListener`, `async-supported` | Process requests asynchronously |
| Security | `security-constraint`, `login-config`, roles, and security APIs | Declare authentication/authorization requirements |
| Multipart | `Part`, `@MultipartConfig`, `<multipart-config>` | Receive and process multipart requests |
| Deployment | `web.xml`, annotations, and WAR packaging rules | Declare components and application configuration |

These APIs belong to `javax.servlet.*` in older Java EE/Servlet generations and `jakarta.servlet.*` in modern Jakarta EE generations. When building an application, API packages and versions must match the target Servlet container.

The specification defines behavior and contracts, without forcing every container to share identical thread models, HTTP connectors, internal classloading algorithms, or on-disk session storage formats. Those details belong to each container's implementation or configuration.

## 3. What does Tomcat handle beyond the standard API?

Tomcat provides numerous components to implement the Servlet Specification and support operations:

- **Catalina:** container architecture and lifecycle for `Server`, `Service`, `Engine`, `Host`, `Context`, and `Wrapper`.
- **Coyote:** protocol framework and Connectors accepting HTTP/AJP per supported versions and configurations.
- **Tomcat Webapp ClassLoader:** loads web application classes and resources per Tomcat rules.
- **Realm:** integrates user/role stores so the container can authenticate users and provide principals.
- **Valve:** processing components in Tomcat's pipeline at the Engine, Host, or Context level.
- **Manager:** deploys, stops, reloads, and manages web application states via management interfaces.
- **JNDI Resource:** declares DataSources or other container-managed resources.
- **JMX and JULI:** provides management metrics and runtime logging for Tomcat.

These mechanisms can vary across Tomcat versions and setups. Applications must never assume Tomcat-specific classes, attributes, or MBeans exist on other Servlet containers.

## 4. Distinguishing standard APIs from deployment configuration

A practical way to draw the line is inspecting configuration locations and packages used by the application:

| Component | Scope | Portable? |
|---|---|---|
| `web.xml` with Servlets, Filters, Listeners, security constraints | Standard deployment descriptor | Yes, if compliant with target Servlet version |
| `@WebServlet`, `@WebFilter`, `@WebListener` | Standard annotations | Yes, if container supports that Servlet version and scans annotations |
| `HttpServlet`, `HttpSession`, `ServletContext` | Servlet API | Yes |
| `server.xml` | Tomcat instance configuration | No; Tomcat-specific configuration |
| `conf/context.xml` and Tomcat context descriptors | Context/container configuration | No; Tomcat-specific mechanism |
| `org.apache.catalina.*` | Tomcat internal/extension APIs | Should not be treated as portable Servlet API |
| `org.apache.coyote.*` | Tomcat protocol/Connector implementation | No |
| `<Valve>` and `RemoteIpValve` | Tomcat pipeline extension | No |
| `<Realm>` and `UserDatabaseRealm` | Tomcat-specific authentication implementation | No |
| `<Resource>` in Tomcat configuration | Provisioning Tomcat-supplied resources | Configuration is non-portable; app JNDI lookup can use standard APIs |

Not every XML file is a "Servlet standard." `web.xml` is the application's Servlet-schema deployment descriptor; `server.xml` configures the Tomcat instance. Sharing the XML format does not give them the same scope or portability.

## 5. Servlet lifecycle: standard contract vs. Tomcat execution

The Servlet Specification defines the logical Servlet lifecycle:

1. Container loads the Servlet class and instantiates it per configuration.
2. Container calls `init(ServletConfig)` to initialize the Servlet.
3. Container calls `service()` for requests; in `HttpServlet`, `service()` dispatches to `doGet()`, `doPost()`, and matching HTTP methods.
4. When taking the Servlet out of service, the container calls `destroy()` to release resources.

Tomcat implements this lifecycle using Catalina internals, where a `Wrapper` manages a Servlet declaration/instance and its lifecycle state. `Wrapper`, `StandardWrapper`, and Catalina `Lifecycle` events are Tomcat details; portable applications rely solely on the Servlet API contract.

Standard application example:

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class HealthServlet extends HttpServlet {

    @Override
    public void init() throws ServletException {
        // Initialize resources tied to the Servlet lifecycle.
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("OK");
    }

    @Override
    public void destroy() {
        // Release resources owned by the Servlet.
    }
}
```

This code depends exclusively on the Servlet API. Applications never need to invoke `StandardWrapper` or Catalina APIs for Tomcat to instantiate and run Servlets.

## 6. Filters and Listeners: Servlet standard, not Valves

Filters and Listeners are standard Servlet APIs. They are declared in `web.xml`, via annotations, or through programmatic registration and are scoped to a web application.

Tomcat also offers Valves inside Catalina's pipeline. Valves can run at the Engine, Host, or Context level, before/after corresponding container processing steps. A Valve is not a Servlet Filter and is not part of the Servlet API.

| Criterion | Servlet Filter | Tomcat Valve |
|---|---|---|
| Origin | Servlet Specification | Tomcat extension |
| Scope | Web application and its mappings | Engine, Host, or Context pipeline depending on placement |
| Configuration | `web.xml`, `@WebFilter`, `ServletContext.addFilter()` | `server.xml`, Context descriptor, or Tomcat configuration |
| API | `jakarta.servlet.Filter` or `javax.servlet.Filter` | `org.apache.catalina.Valve` and related classes |
| Portability | High when using standard APIs only | Coupled to Tomcat |

For instance, `RemoteIpValve`, which handles proxy-forwarded client/protocol headers, is a Tomcat Valve. A custom Filter can inspect headers, yet does not automatically replicate a Valve's full behavior or pipeline position.

Use Filters when logic belongs to the web application and needs portability. Choose Valves when operational requirements tie directly to Tomcat, need container-level pipeline placement, or leverage supported Tomcat extensions.

## 7. Standard deployment descriptors vs. Tomcat configuration

`web.xml` describes a web application's components and policies: Servlets, Filters, Listeners, mappings, welcome files, error pages, security constraints, session configuration, and resource references.

Tomcat uses additional files to configure instances and Contexts:

| File/configuration | Role |
|---|---|
| `conf/server.xml` | Server, Service, Connector, Engine, Host, and container-level Realms/Valves/Listeners |
| `conf/context.xml` | Default Context configuration for Tomcat |
| `conf/Catalina/localhost/<app>.xml` | App/Host-specific Context descriptor per Tomcat rules |
| `META-INF/context.xml` inside app | Context descriptor Tomcat may apply per deployment policy |
| `conf/web.xml` | Tomcat's default deployment descriptor providing baseline defaults for web apps |
| `WEB-INF/web.xml` | Application's own standard Servlet deployment descriptor |

Standard example in `web.xml`:

```xml
<servlet>
    <servlet-name>health</servlet-name>
    <servlet-class>com.example.HealthServlet</servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>health</servlet-name>
    <url-pattern>/health</url-pattern>
</servlet-mapping>
```

Tomcat-specific example in `server.xml`:

```xml
<Service name="Catalina">
    <Connector port="8080" protocol="HTTP/1.1" />
    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

The first snippet describes the application's Servlet mapping. The second configures how the Tomcat instance accepts traffic and organizes virtual hosts. Never place a Connector or Host definition inside `web.xml`, as they do not belong to Servlet deployment descriptors.

## 8. Connectors and protocol handlers are Tomcat mechanisms

The Servlet Specification does not dictate a specific HTTP connector structure, nor does it define `maxThreads`, `maxConnections`, `acceptCount`, or NIO/NIO2 protocol handlers. These are implementation details of Tomcat and the OS.

In Tomcat, Connectors typically belong to a Service and pass accepted requests to the Engine. Coyote handles protocol processing while Catalina manages containers and applications. Servlets observe requests through `HttpServletRequest` without knowing whether traffic arrived over NIO or NIO2.

Connector example:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="200"
           maxConnections="8192"
           acceptCount="100" />
```

These attributes and classes belong to Tomcat. Moving the application to another Servlet container requires configuring network listeners and thread pools via the new container's mechanisms; Servlet code needs no changes simply because Connector implementations differ.

## 9. Classloaders: application requirements vs. Tomcat strategy

Web applications can access container classpath APIs as well as private libraries packaged in `WEB-INF/classes` or `WEB-INF/lib`. The Servlet Specification states requirements on visibility of APIs and application classes; the exact classloader hierarchy is an implementation detail.

Tomcat builds its own classloader hierarchy. At a high level, it includes the JVM's bootstrap/platform/system loaders, Tomcat's Common loader, and a Webapp classloader per application, plus optional server/shared loaders depending on configuration. Container libraries and per-WAR libraries have distinct visibility scopes.

A notable detail is delegation order. Tomcat's Webapp classloader normally searches inside the web application first, while protecting core platform/container classes so applications cannot override them. The Context `delegate` attribute flips to parent-first behavior via Tomcat configuration—this is not a standard Servlet Specification knob.

Tomcat configuration example:

```xml
<Context delegate="false">
    <!-- Web application-specific configuration -->
</Context>
```

Do not tweak `delegate` merely to mask dependency conflicts. Audit the dependency tree, library placement, accidentally bundled Servlet APIs, and compatible library versions. Never package `servlet-api.jar` or `jakarta.servlet-api` inside `WEB-INF/lib` as a normal app dependency when the container already supplies that API.

## 10. Sessions: standard API vs. Tomcat storage

`HttpSession` is the standard API for per-user state across multiple HTTP requests. Applications can create sessions, read/write attributes, set timeouts, and react to events via `HttpSessionListener`.

Standard example:

```java
HttpSession session = request.getSession(true);
session.setAttribute("cartId", cartId);

String currentCart = (String) session.getAttribute("cartId");
```

The Servlet Specification does not mandate storing sessions in RAM, files, databases, or distributed caches. It specifies `HttpSession`'s contract and observable application behavior.

Tomcat supplies its own `Manager`/`Session` implementations. `StandardManager` manages Context sessions and can persist them across restarts per configuration; `PersistentManager` paired with a `Store` is a Tomcat-specific mechanism in supported versions. Tomcat also offers its own clustering/replication mechanisms for sharing sessions across nodes.

When deploying multiple Tomcat instances behind a load balancer, in-memory sessions on one JVM do not automatically sync to another instance. Choose sticky sessions, session replication, or an external session store based on availability and consistency requirements. These belong to deployment architecture and are not guaranteed merely by using `HttpSession`.

## 11. Security: standard security constraints vs. Tomcat Realms

The Servlet Specification supports declarative security in `web.xml`: protected URL patterns, required roles, login mechanisms, and transport guarantees. Applications can call `HttpServletRequest.isUserInRole()` or `getUserPrincipal()` to inspect container-provided identities.

Standard declaration example:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin API</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>APP_ADMIN</role-name>
    </auth-constraint>
</security-constraint>

<security-role>
    <role-name>APP_ADMIN</role-name>
</security-role>
```

A `Realm` is Tomcat's mechanism for authenticating users and loading roles from identity stores. Implementations such as `UserDatabaseRealm`, `JDBCRealm`, `JNDIRealm`, and `DataSourceRealm` are Tomcat-specific. Realm declarations in `server.xml` or Context files are outside the Servlet Specification.

You can swap a Realm for another container's identity provider when migrating, mapping equivalent configuration in the target container. Applications relying on standard security APIs retain most logic unchanged; applications calling Tomcat Realm classes directly become implementation-coupled.

## 12. JNDI: standard lookup API vs. resource implementation

JNDI is the Java API for looking up resources by name. Web applications can declare resource references in `web.xml` and look them up under `java:comp/env`.

Standard reference declaration:

```xml
<resource-ref>
    <res-ref-name>jdbc/Orders</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

With matching Servlet/Jakarta versions and namespaces, declaring resource references is part of the standard deployment descriptor. Actually instantiating the datasource, pool implementation, driver, and credentials is the container or deployment platform's responsibility.

In Tomcat, resources can be declared via `<Resource>` in `server.xml`, `context.xml`, or Context descriptors at the desired scope. This is Tomcat-specific configuration. Applications using JNDI lookups stay more portable when relying only on the resource name and standard interfaces like `javax.sql.DataSource`, though resource provisioning must be re-mapped on a new container.

Application lookup example using Jakarta/Java naming APIs:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

InitialContext context = new InitialContext();
DataSource dataSource = (DataSource) context.lookup("java:comp/env/jdbc/Orders");
```

Tomcat-side resource example:

```xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="com.example.jdbc.Driver"
              url="jdbc:example://db.internal/orders"
              username="${DB_USER}"
              password="${DB_PASSWORD}"
              maxActive="50" />
</Context>
```

Factory and pool attributes vary by Tomcat version, pool library, and configuration. Never commit real credentials directly into configuration files; inject them via secret/configuration management with strict read permissions.

## 13. Async processing and implementation limits

The Servlet API defines `AsyncContext`, `AsyncListener`, `startAsync()`, and dispatch/complete mechanics. Applications can handle requests without pinning the initial worker thread during wait periods.

Standard API example:

```java
AsyncContext async = request.startAsync();
async.start(() -> {
    try {
        // Perform I/O or long-running work.
        async.getResponse().getWriter().write("done");
    } catch (IOException ex) {
        // Record error per application policy.
    } finally {
        async.complete();
    }
});
```

This is an abbreviated example; real code must handle exceptions, timeouts, response thread safety, and prevent duplicate `complete()` calls. While the Servlet API specifies the async contract, how the container manages thread pools, executors, timeouts, and connections remains an implementation detail.

Tomcat has its own Connector/Executor settings. Do not assume async processing automatically raises throughput if code still blocks synchronously on the same dependency or spawns unbounded threads. Design backpressure, concurrency bounds, and timeouts at the application layer.

## 14. Multipart uploads: standard API vs. container limits

The Servlet API defines `Part`, `@MultipartConfig`, and `<multipart-config>` for handling multipart requests. Applications read parts via `getPart()` or `getParts()`.

Tomcat runs the parser and manages temporary storage. Connector attributes such as `maxPostSize`, `maxSwallowSize`, or version-specific part limits are Tomcat-specific settings; they do not replace `maxFileSize` and `maxRequestSize` in Servlet multipart configuration.

Standard example:

```java
@WebServlet("/upload")
@MultipartConfig(
    location = "/var/lib/app/upload-tmp",
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 25L * 1024 * 1024,
    fileSizeThreshold = 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // getPart("file") and process contents
}
```

Configured limits must align with reverse proxies, filesystem capacity, concurrent uploads, and business needs. Actual temporary directory management and cleanup behavior depend on the container and deployment configuration.

## 15. Logging, JMX, and administration

The Servlet Specification does not define a container-wide logging system or standard JMX MBeans. Applications choose their own logging frameworks; Tomcat provides JULI for runtime logging. Access logs are typically configured with Tomcat-specific Valves and patterns.

Tomcat also exposes management telemetry via JMX—such as Connector status, thread pools, session managers, and runtime components. MBean names, attributes, and remote JMX setup depend on Tomcat version and configuration. These are operational tools, not portable Servlet APIs an application should depend upon.

When designing monitoring:

- Use application logs for business events and code errors.
- Use access logs to trace HTTP requests at the container/proxy layer.
- Use JVM and JMX metrics to monitor heap, GC, threads, connections, and sessions.
- Correlate layers using correlation IDs / trace IDs.
- Never expose remote JMX or management consoles without authentication, encryption, and network restrictions.

## 16. Signs an application is coupled to Tomcat

The following indicators show that code or configuration is no longer pure portable Servlet:

- Directly importing `org.apache.catalina.*`, `org.apache.coyote.*`, or `org.apache.tomcat.*`.
- Reading or modifying `server.xml`, `context.xml`, or `catalina.properties` from application logic.
- Relying on `Valve`, `Realm`, Tomcat Manager, or Tomcat-specific Session Managers.
- Depending on Tomcat's classloader implementation or the `delegate` attribute.
- Querying JMX MBeans using Tomcat-specific names/attributes.
- Depending on custom Connector behaviors or attributes outside the Servlet API.

Implementation coupling is not inherently wrong. Systems standardized exclusively on Tomcat may intentionally use Valves, Realms, or Tomcat JMX to satisfy operational requirements. What matters is documenting dependency boundaries clearly and never mistaking vendor extensions for the Servlet standard.

## 17. Process for evaluating portability when migrating containers

When migrating an application to another Servlet container, audit layer by layer:

1. **API dependencies:** confirm the app only uses compatible Servlet/Jakarta APIs and does not bundle container APIs inside the WAR.
2. **Deployment metadata:** review `web.xml`, annotations, fragments, and schema versions.
3. **Tomcat-specific classes:** search for imports of `org.apache.catalina`, `org.apache.coyote`, and `org.apache.tomcat`.
4. **Configuration:** locate `server.xml`, `context.xml`, Valves, Realms, Connectors, and vendor-specific attributes.
5. **Sessions:** check whether Tomcat Managers, persistence, or clustering extensions are in use.
6. **JNDI:** keep lookup interfaces standard while re-mapping resource/pool provisioning to the new container.
7. **Security:** retain standard roles and security constraints; replace Realms with an equivalent identity provider.
8. **Observability:** replace Tomcat-specific JMX MBeans, access logs, and metrics with target container equivalents.
9. **Load testing:** compare thread, connection, latency, timeout, session, and shutdown behavior.
10. **Integration testing:** test deployment, authentication, multipart, async, error dispatches, and sessions on the target container.

Never assume a successful compile guarantees portability. A WAR can build cleanly yet fail to deploy due to Servlet version mismatches, namespaces, classloaders, resource naming, or security provider differences.

## 18. Example: choosing the right layer for a requirement

| Requirement | Prefer Servlet standard | When to use Tomcat mechanism |
|---|---|---|
| Map URLs to Servlets | `@WebServlet` or `web.xml` | Container config only if special deployment requirements apply |
| Pre-process requests before Servlets | `Filter` | `Valve` when container-pipeline or Host/Engine-wide interception is needed |
| React to application events | Servlet Listeners | Catalina Lifecycle Listeners when observing internal Tomcat lifecycles |
| Manage user session state | `HttpSession` | Manager/Store/Cluster when specific persistence or replication is required |
| Declare roles and protected URLs | `security-constraint`, Servlet security APIs | `Realm` to integrate with a concrete identity store |
| Look up a datasource | JNDI API and `resource-ref` | `<Resource>` to provision datasources inside Tomcat |
| Configure HTTP ports | No equivalent Servlet API | `Connector` in `server.xml` or Tomcat configuration |
| Track requests | Application logging | `AccessLogValve`/JMX for container-level telemetry |

Practical rule of thumb: favor standard APIs and metadata for web application behavior; configure container implementations for managing instances, networking, pools, identity stores, logging, or pipelines. Both can be combined while maintaining clean boundaries.

## 19. Common misconceptions

- **Tomcat is not a full Jakarta EE application server.** Tomcat is a Servlet container implementing related web technologies by version; do not assume it provides every service of a full Jakarta EE platform.
- **`server.xml` is not a Servlet deployment descriptor.** It configures the Tomcat instance; `web.xml` configures the web application per the standard.
- **A Valve is not a Filter.** Filters belong to the Servlet API; Valves are Tomcat pipeline extensions.
- **A Realm is not a portable Servlet authentication interface.** Realms are Tomcat's mechanism for feeding principals/roles to the container.
- **The Servlet API does not standardize Tomcat thread pools.** `maxThreads`, Executors, and protocol handlers are implementation details.
- **`HttpSession` does not dictate how sessions are stored or replicated.** Managers, persistence, and clustering are container-dependent.
- **JNDI lookups can be portable, while datasource declarations usually depend on the container.** Resource names and interfaces must be mapped per deployment environment.
- **Using standard APIs does not guarantee a WAR runs on any container version.** It must still match the Servlet version, Java version, and `javax`/`jakarta` namespace.

## 20. Self-check questions

1. What does the Servlet Specification define, and what does Tomcat decide at the implementation layer?
2. Why is `web.xml` more portable than `server.xml`?
3. Distinguish a Servlet API `Filter` from a Tomcat `Valve`.
4. Does `HttpSession` guarantee sessions replicate across two Tomcat instances? Explain.
5. Which parts of a JNDI resource declaration belong to the standard deployment descriptor, and which are provisioned by Tomcat?
6. Why does switching the protocol handler from NIO to NIO2 require no changes to Servlet code?
7. When does using a Realm or `RemoteIpValve` couple an application to Tomcat?
8. What steps should be taken when migrating a WAR from Tomcat to another Servlet container?

## 21. Conclusion

The Servlet Specification defines the portable contract between a web application and its container: Servlets, Filters, Listeners, request/response, sessions, dispatching, async, multipart, and security metadata. Apache Tomcat implements this contract using Catalina, Coyote, classloaders, Managers, and extensions such as Valves, Realms, JNDI Resources, JMX, and JULI. Applications should rely on standard APIs for web logic and depend on Tomcat extensions only when specific operational needs warrant them. Understanding this boundary lets development teams keep code portable while enabling operations teams to leverage Tomcat's specialized configuration and management capabilities.
