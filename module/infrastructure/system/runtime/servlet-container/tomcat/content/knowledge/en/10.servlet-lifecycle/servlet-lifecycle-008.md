# ServletContainerInitializer and Component Discovery

**ServletContainerInitializer (SCI)** is a web application initialization mechanism standardized since Servlet 3.0. It allows a library or framework to participate in a web application's startup process, discover application-provided classes, and register Servlets, Filters, Listeners, or other configurations through the `ServletContext` API.

In Tomcat, SCI is part of Context initialization. Tomcat locates implementations declared via the Java Service Provider mechanism, processes class discovery if the SCI uses **@HandlesTypes**, and invokes **onStartup** before the application starts accepting requests.

This mechanism underpins many Java web frameworks. Instead of requiring developers to manually declare every component in `web.xml`, libraries can automatically detect extensions and register necessary components when the application deploys.

## 1. What problem does SCI solve?

Prior to Servlet 3.0, applications commonly declared Servlets, Filters, and Listeners directly in **WEB-INF/web.xml**. While easy to understand and centrally inspect, integrating libraries often forced users to paste numerous XML snippets.

When an application used multiple frameworks, the descriptor grew long and tightly coupled to each library:

~~~xml
<servlet>
    <servlet-name>frameworkServlet</servlet-name>
    <servlet-class>
        com.example.framework.FrameworkServlet
    </servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>frameworkServlet</servlet-name>
    <url-pattern>/app/*</url-pattern>
</servlet-mapping>

<listener>
    <listener-class>
        com.example.framework.FrameworkContextListener
    </listener-class>
</listener>
~~~

SCI lets libraries self-register required components during startup. Applications simply place the library on the classpath and let the container discover providers per Servlet rules.

Key benefits:

- Reduces repetitive XML configuration across applications.
- Allows frameworks to integrate with servlet containers without exposing every bootstrap detail to users.
- Supports discovering extension classes by interface, superclass, or annotation.
- Registers Servlets, Filters, and Listeners with strongly typed APIs.
- Enables libraries to package bootstrap logic inside the library itself.

SCI does not completely replace `web.xml`. Descriptors remain valuable when explicit, auditable, application-level configuration is desired. An application can combine `web.xml`, annotations, web fragments, and SCI.

## 2. Where does SCI sit in Tomcat's startup architecture?

Tomcat manages each web application with its own Context and classloader. Upon deployment, the container prepares the classpath, reads deployment metadata, discovers components, and finishes initialization before accepting requests.

High-level flow:

~~~mermaid
flowchart TD
    Deploy["Deploy WAR / web application"]
    Context["Create Context and Webapp ClassLoader"]
    Scan["Scan metadata and JARs per configuration"]
    Discover["Discover SCI via Service Provider"]
    Types["Find classes matching @HandlesTypes"]
    Startup["Invoke ServletContainerInitializer.onStartup"]
    Register["Register Servlet / Filter / Listener"]
    Listeners["Initialize ServletContextListener"]
    Components["Initialize Filters and Servlets per lifecycle"]
    Ready["Context ready to accept requests"]

    Deploy --> Context
    Context --> Scan
    Scan --> Discover
    Discover --> Types
    Types --> Startup
    Startup --> Register
    Register --> Listeners
    Listeners --> Components
    Components --> Ready
~~~

This is a conceptual model of initialization. Internal details, JAR scanning mechanics, and step ordering may vary across Tomcat versions and deployment setups.

Crucially, **onStartup is called during application initialization, before `ServletContextListener` instances are invoked**. Therefore, an SCI can register Listeners and other components for the container to invoke in subsequent startup steps.

SCIs are invoked according to container discovery mechanics. Never assume a stable execution order across multiple SCI implementations unless the application provides explicit coordination.

## 3. Service Provider mechanism for locating SCIs

SCIs are discovered via the Java Service Provider mechanism. A library providing an SCI requires:

1. A class implementing **ServletContainerInitializer**.
2. A provider file inside **META-INF/services**.
3. The fully qualified class name inside the provider file.
4. Any dependencies needed to load and instantiate the SCI class.

### 3.1. Declaring the provider file

For applications using the Jakarta Servlet API, the filename is:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

The file content contains the fully qualified name of the implementation class:

~~~text
com.example.bootstrap.HealthCheckInitializer
~~~

This is a plain text file listing each provider by class name. Never put XML or unqualified class names missing their package inside this file.

A library can package the provider file directly inside its JAR:

~~~text
health-bootstrap.jar
├── com/
│   └── example/
│       └── bootstrap/
│           └── HealthCheckInitializer.class
└── META-INF/
    └── services/
        └── jakarta.servlet.ServletContainerInitializer
~~~

When the JAR resides on the web application's classpath, the container can discover the SCI through Servlet pluggability rules.

### 3.2. Differences between Tomcat 9 and Tomcat 10+

Tomcat 9 uses the Servlet API under the **javax.servlet** namespace. Tomcat 10 and later use the **jakarta.servlet** namespace.

| Tomcat line | SCI Interface | Provider file |
|---|---|---|
| Tomcat 9 | `javax.servlet.ServletContainerInitializer` | `META-INF/services/javax.servlet.ServletContainerInitializer` |
| Tomcat 10.1 | `jakarta.servlet.ServletContainerInitializer` | `META-INF/services/jakarta.servlet.ServletContainerInitializer` |
| Tomcat 11 | `jakarta.servlet.ServletContainerInitializer` | `META-INF/services/jakarta.servlet.ServletContainerInitializer` |

An SCI compiled against **javax.servlet.ServletContainerInitializer** is not automatically compatible with a container expecting **jakarta.servlet.ServletContainerInitializer**. When migrating applications or libraries from Tomcat 9 to Tomcat 10+, use dependency versions migrated to the Jakarta namespace or rebuild libraries accordingly.

The provider filename must also match the namespace. A mismatched filename prevents the container from finding the implementation even though the class exists in the JAR.

## 4. The ServletContainerInitializer interface

SCI is an interface in the Servlet API:

~~~java
public interface ServletContainerInitializer {
    void onStartup(
            Set<Class<?>> classes,
            ServletContext ctx
    ) throws ServletException;
}
~~~

The two parameters serve distinct roles:

- **classes** is the set of classes matching the **@HandlesTypes** declaration on the SCI implementation. If no matching classes are found, the value may be `null`.
- **ctx** is the `ServletContext` of the web application being initialized. The SCI uses this object to register components and configure the application.

The container instantiates and calls the SCI during initialization. Implementations must be loadable and instantiable by the Service Provider mechanism; the provider class should be `public` with a no-argument constructor as required by service providers.

One SCI class can be used across multiple web applications. Each application has its own `ServletContext` and classloader, so never store Context-specific data in static mutable fields on the SCI.

### 4.1. A minimal implementation

~~~java
package com.example.bootstrap;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;

import java.util.Set;

public class HealthCheckInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> classes,
            ServletContext context
    ) throws ServletException {

        context.log("HealthCheckInitializer started");

        if (classes == null || classes.isEmpty()) {
            context.log("No matching extension classes found");
            return;
        }

        for (Class<?> type : classes) {
            context.log("Discovered type: " + type.getName());
        }
    }
}
~~~

The implementation above only logs discovered classes; it does not register a Servlet or Filter yet.

If the SCI needs to bootstrap application components, it can use `ServletContext` to register them during this phase.

## 5. @HandlesTypes and class discovery

**@HandlesTypes** tells the container which classes interest the SCI. This annotation is placed on the SCI implementation class.

Two common discovery patterns:

- Finding classes that extend or implement a specified type.
- Finding classes annotated with a specified annotation.

### 5.1. Discovering interface implementations

Suppose a library defines an extension interface:

~~~java
package com.example.health;

public interface HealthCheck {
    String name();
    boolean isHealthy();
}
~~~

Application modules can supply implementations:

~~~java
package com.example.orders;

import com.example.health.HealthCheck;

public class DatabaseHealthCheck implements HealthCheck {

    @Override
    public String name() {
        return "database";
    }

    @Override
    public boolean isHealthy() {
        return true;
    }
}
~~~

The SCI declares interest in classes implementing `HealthCheck`:

~~~java
@HandlesTypes(HealthCheck.class)
public class HealthCheckInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> classes,
            ServletContext context
    ) throws ServletException {

        if (classes == null) {
            context.log("No HealthCheck implementations found");
            return;
        }

        for (Class<?> type : classes) {
            context.log("HealthCheck candidate: " + type.getName());
        }
    }
}
~~~

The container scans the application's classpath per pluggability rules and supplies matching classes to the SCI.

Do not assume every element in the `Set` is a concrete class ready for direct instantiation. The result set may include interfaces or abstract classes matching the type hierarchy. Before instantiating, the SCI must inspect modifiers, constructors, dependencies, and framework instantiation rules.

### 5.2. Discovering classes by annotation

A library can define an annotation:

~~~java
package com.example.health;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface AutoHealthCheck {
}
~~~

The application marks classes with it:

~~~java
@AutoHealthCheck
public class DatabaseHealthCheck {
    // Implementation
}
~~~

The SCI declares:

~~~java
@HandlesTypes(AutoHealthCheck.class)
public class HealthCheckInitializer
        implements ServletContainerInitializer {
    // onStartup(...)
}
~~~

The container locates classes annotated with the specified annotation and passes them to the SCI.

For annotations to be discovered at runtime, configure appropriate retention. Here, **RetentionPolicy.RUNTIME** ensures metadata remains present when the container performs discovery.

### 5.3. Handling Set<Class<?>> safely

Guidelines when processing discovered classes:

- Check for `null` before iterating.
- Do not assume deterministic iteration order in the `Set`.
- Check for interfaces and abstract classes before instantiating.
- Verify class accessibility and required dependencies.
- Avoid instantiating extensions arbitrarily if a framework manages its own lifecycle.
- When deterministic ordering is needed, sort classes by name or application-specific priority metadata.
- Never retain references to the application's classloader in static fields shared across Contexts.

Example sorting class names for stable logging:

~~~java
List<String> names = new ArrayList<>();

if (classes != null) {
    for (Class<?> type : classes) {
        names.add(type.getName());
    }
}

Collections.sort(names);

for (String name : names) {
    context.log("Discovered: " + name);
}
~~~

Sorting only stabilizes processing or logging order; it does not alter the order in which the container invokes different SCI implementations.

## 6. Registering Servlets via ServletContext

An SCI can register Servlets programmatically using **ServletContext.addServlet**.

Example:

~~~java
ServletRegistration.Dynamic registration =
        context.addServlet(
                "healthServlet",
                HealthServlet.class
        );

if (registration == null) {
    context.log("healthServlet already exists");
} else {
    registration.setLoadOnStartup(1);
    registration.addMapping("/internal/health");
}
~~~

Common configuration APIs:

| API | Purpose |
|---|---|
| `addServlet(name, class)` | Registers a Servlet by class |
| `addServlet(name, instance)` | Registers a Servlet instance |
| `addServlet(name, className)` | Registers by class name |
| `setLoadOnStartup(value)` | Sets eager initialization order |
| `setInitParameter(name, value)` | Configures an init parameter |
| `setAsyncSupported(true)` | Enables async support on the Servlet |
| `addMapping(patterns...)` | Maps URL patterns |
| `setMultipartConfig(config)` | Configures multipart uploads |
| `setServletSecurity(element)` | Configures security constraints for mappings |

### 6.1. Handling duplicate Servlet names

If the Servlet name already exists, **addServlet** may return `null`. The SCI must inspect the return value instead of assuming registration always succeeds.

Avoid overwriting Servlets already declared by the application in `web.xml` without an explicit integration contract.

### 6.2. Handling mapping conflicts

**addMapping** returns the set of URL patterns conflicting with existing mappings:

~~~java
Set<String> conflicts =
        registration.addMapping("/internal/health");

if (!conflicts.isEmpty()) {
    throw new ServletException(
            "Health servlet mapping conflicts: " + conflicts
    );
}
~~~

When conflicts occur, decide clearly which component owns the URL pattern. Never ignore the returned conflict set, as the Servlet may fail to receive its intended mapping.

## 7. Registering Filters and Listeners

SCIs can also add Filters and Listeners to the application.

### 7.1. Registering Filters

~~~java
FilterRegistration.Dynamic filter =
        context.addFilter(
                "requestIdFilter",
                RequestIdFilter.class
        );

if (filter != null) {
    filter.setAsyncSupported(true);
    filter.addMappingForUrlPatterns(
            EnumSet.of(DispatcherType.REQUEST),
            false,
            "/*"
    );
}
~~~

Filters can apply to URL patterns or servlet names. Dispatcher types such as `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, and `ASYNC` control which dispatches trigger the Filter.

The **isMatchAfter** parameter in `addMappingForUrlPatterns` determines where the new mapping sits relative to descriptor-declared mappings. Consult the API and establish the intended Filter order, especially when authentication, authorization, and logging Filters coexist.

### 7.2. Registering Listeners

Example:

~~~java
context.addListener(
        ApplicationLifecycleListener.class
);
~~~

Listeners can receive events such as `ServletContext` initialization/destruction, session creation/destruction, or request lifecycle events depending on implemented interfaces.

SCIs run before `ServletContextListener` instances. Thus, an SCI can register listeners for the container to invoke as Context initialization finishes.

### 7.3. Timing restrictions on registration

Component registration APIs may only be called during the application configuration phase allowed by the Servlet specification. Once `ServletContext` has finished initializing, adding Servlets, Filters, or Listeners is invalid and throws `IllegalStateException`.

Never retain `ServletContext` and call `addServlet` from an active request. SCIs must finish registrations inside `onStartup`.

## 8. SCI, web.xml, annotations, and web-fragment.xml

These are distinct metadata mechanisms that can collaborate when configuring an application.

| Mechanism | Location | How it works |
|---|---|---|
| `web.xml` | `WEB-INF/web.xml` | Explicit deployment metadata declarations |
| Annotations | On application classes | Container discovers annotations per Servlet specification |
| `web-fragment.xml` | `META-INF/web-fragment.xml` in libraries | Libraries contribute metadata to the web application |
| SCI | `META-INF/services/...` | Container discovers providers and invokes `onStartup` |
| `@HandlesTypes` | On SCI implementations | Requests container to find matching classes |

### 8.1. SCI is not web-fragment.xml

A JAR can contain `web-fragment.xml` without an SCI. Another JAR can include an SCI provider file without `web-fragment.xml`.

Both mechanisms solve different needs:

- `web-fragment.xml` contributes declarative deployment metadata.
- SCI executes programmatic bootstrap logic in Java code.

Frameworks can use both to supply default configurations and register required components.

### 8.2. SCI is not synonymous with annotation scanning

Annotations such as **@WebServlet**, **@WebFilter**, and **@WebListener** are discovered by the container per Servlet rules.

SCI is discovered via the Service Provider mechanism. If an SCI uses `@HandlesTypes`, the container also scans for classes matching the specified type or annotation.

Consequently, `@WebServlet` having no effect and an SCI failing to run can stem from two distinct issues. Inspect the corresponding mechanism.

### 8.3. metadata-complete and ordering

The **metadata-complete** attribute in `web.xml` and **absolute-ordering** affect how metadata, annotations, and web fragments are processed per Servlet specification rules.

Do not treat these attributes as a universal switch that disables all bootstrap mechanisms. SCI provider discovery is a separate mechanism; when configuring ordering or optimizing JAR scanning, consult Tomcat and Servlet documentation for your exact version to determine which JARs get processed.

## 9. How does Tomcat discover SCIs and scan JARs?

In Tomcat, component discovery involves the web application classloader and JAR scanning mechanisms.

Key sources:

- **WEB-INF/classes**: application's own classes and resources.
- **WEB-INF/lib**: JARs packaged inside the WAR.
- **Container classpath**: libraries and components provided by Tomcat.
- **META-INF/services**: provider resources for the Java Service Provider mechanism.
- **META-INF/web-fragment.xml**: deployment fragments inside web libraries.
- Class metadata required for `@HandlesTypes` and annotation discovery.

Tomcat uses `JarScanner` and `JarScanFilter` to manage JAR scanning for purposes such as pluggability and TLD scanning.

### 9.1. Pluggability scan

Pluggability scanning handles finding Servlet integration metadata and components, including SCIs and web fragments.

If a library supplies an SCI but its JAR is excluded from scanning, the initializer may not be discovered as expected. Check the scan/skip JAR lists and startup logs.

### 9.2. TLD scan

JSP tag libraries rely on TLD metadata. TLD scanning serves a different purpose than pluggability scanning.

Do not disable all JAR scanning solely to speed up startup if the application still depends on JSP tag libraries, SCIs, or web fragments.

### 9.3. JarScanFilter and startup optimization

Tomcat allows configuring JAR scan filters. Depending on the version, properties control which JARs are skipped or forced to scan per scan type.

Before modifying scan lists:

1. Identify which JARs provide SCIs or web fragments.
2. Identify which JARs contain TLDs needed by JSPs.
3. Inspect the Context's `JarScanner`/`JarScanFilter` configuration.
4. Review scan properties in Tomcat configuration.
5. Test deployment and check logs to verify components are still discovered.
6. Compare startup times before and after changes.

Never copy a broad skip list from another environment without auditing your application's dependencies. Excluding the wrong JAR can silently prevent frameworks from registering Servlets or Filters.

## 10. Complete example: auto-registering a Health Servlet

The following example uses the Jakarta Servlet API and targets Tomcat 10.1.

### 10.1. Library structure

~~~text
health-bootstrap.jar
├── com/
│   └── example/
│       └── bootstrap/
│           ├── HealthCheckInitializer.class
│           └── HealthServlet.class
└── META-INF/
    └── services/
        └── jakarta.servlet.ServletContainerInitializer
~~~

### 10.2. Provider file

~~~text
com.example.bootstrap.HealthCheckInitializer
~~~

### 10.3. SCI implementation

~~~java
package com.example.bootstrap;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRegistration;
import jakarta.servlet.annotation.HandlesTypes;
import com.example.health.HealthCheck;

import java.util.Collections;
import java.util.Set;
import java.util.TreeSet;

@HandlesTypes(HealthCheck.class)
public class HealthCheckInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> classes,
            ServletContext context
    ) throws ServletException {

        Set<String> discovered = new TreeSet<>();

        if (classes != null) {
            for (Class<?> type : classes) {
                discovered.add(type.getName());
            }
        }

        context.setAttribute(
                "com.example.health.discovered",
                Collections.unmodifiableSet(discovered)
        );

        ServletRegistration.Dynamic registration =
                context.addServlet(
                        "healthServlet",
                        HealthServlet.class
                );

        if (registration == null) {
            context.log("healthServlet is already registered");
            return;
        }

        registration.setLoadOnStartup(1);
        registration.setAsyncSupported(false);

        Set<String> conflicts =
                registration.addMapping("/internal/health");

        if (!conflicts.isEmpty()) {
            throw new ServletException(
                    "Health mapping conflicts: " + conflicts
            );
        }

        context.log(
                "Health servlet registered; discovered "
                + discovered.size()
                + " extension types"
        );
    }
}
~~~

### 10.4. Servlet consuming the extension list

~~~java
package com.example.bootstrap;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.Set;

public class HealthServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {

        @SuppressWarnings("unchecked")
        Set<String> discovered = (Set<String>)
                getServletContext().getAttribute(
                        "com.example.health.discovered"
                );

        response.setContentType("text/plain;charset=UTF-8");
        response.setStatus(HttpServletResponse.SC_OK);
        response.getWriter().println("Tomcat application is running");

        if (discovered != null) {
            response.getWriter().println(
                    "Discovered extensions: " + discovered.size()
            );
        }
    }
}
~~~

### 10.5. Packaging and deployment

Place the JAR on the application's classpath, for example:

~~~text
orders.war
└── WEB-INF
    └── lib
        └── health-bootstrap.jar
~~~

When Tomcat deploys the application, the container discovers the provider file, loads `HealthCheckInitializer`, finds classes matching `@HandlesTypes`, and calls `onStartup`.

The SCI registers `HealthServlet` mapped to **/internal/health**. Once the Context finishes initialization, requests to this endpoint are served by the registered Servlet.

This example illustrates the bootstrap flow. In production systems, health endpoints must be protected by access policies, avoid exposing internal details, and distinguish liveness from readiness if required by the deployment architecture.

## 11. SCI lifecycle and limitations

SCI is a bootstrap mechanism, not a regular request-handling component.

| Phase | What can SCI do? |
|---|---|
| Container initializing Context | `onStartup` is invoked |
| Configuring application | Register Servlets, Filters, Listeners, and metadata supported by `ServletContext` |
| `ServletContext` initialized | Dynamic component registration is no longer permitted |
| Application serving requests | SCI is not invoked again per request |
| Context stopping or redeploying | SCI has no destroy callback; Listeners and other lifecycle mechanisms handle cleanup |

There is no `onShutdown` method in `ServletContainerInitializer`. If a framework needs to release resources when the Context stops, register a `ServletContextListener` or use an appropriate lifecycle callback.

Do not spawn background threads inside an SCI and abandon them across redeploys. If creating executors, schedulers, or custom resources, assign a lifecycle owner to shut them down cleanly.

## 12. Common errors when SCI is not invoked

| Symptom | Possible cause | What to check |
|---|---|---|
| SCI does not run | Missing provider file | Inspect `META-INF/services` inside JAR |
| SCI does not run on Tomcat 10+ | Provider file still uses `javax` namespace | Check filename `jakarta.servlet.ServletContainerInitializer` |
| `ClassNotFoundException` | Missing class or dependency | Check `WEB-INF/lib`, `WEB-INF/classes`, and classloader |
| `NoClassDefFoundError` or `LinkageError` | Library built against incompatible Servlet API | Check `javax`/`jakarta` and dependency versions |
| `onStartup` receives `null` | No classes found matching `@HandlesTypes` | Check target type, annotation, retention, and scan scope |
| Some extension classes missing | JAR skipped or class outside application scope | Inspect `JarScanner` and classpath |
| Application fails startup | Exception thrown in `onStartup` | Read stack trace in Context logs |
| Servlet does not appear | `addServlet` returned `null` or registration incomplete | Check servlet name and logs |
| URL returns 404 | Mapping not added or conflicted | Check `addMapping` result and context path |
| Filter does not run | Incorrect Filter mapping or dispatcher type | Check `addMappingForUrlPatterns` |
| Slow startup | Scanning too many JARs or overly broad `@HandlesTypes` | Review scan configuration and deploy timing |
| App breaks after redeploy | SCI retains static references or uncleaned resources | Check for classloader leaks and lifecycle cleanup |

### 12.1. Inspecting the provider file inside the JAR

You can inspect JAR contents using JDK tools:

~~~bash
jar tf health-bootstrap.jar
~~~

Expected output includes:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
com/example/bootstrap/HealthCheckInitializer.class
~~~

Read the provider file contents to verify the exact class name and confirm the class resides in the JAR or an accessible classpath location.

### 12.2. Checking startup logs

If the SCI is not called:

1. Verify the application deployed the right WAR.
2. Verify the JAR sits in `WEB-INF/lib` or the appropriate classpath.
3. Verify the provider resource has the exact name and content.
4. Verify the implementation uses the right Servlet namespace.
5. Check whether the JAR was excluded from pluggability scanning.
6. Check for class loading errors and initialization exceptions.
7. Verify whether the SCI was called but received an empty/null `Set<Class<?>>`.

Distinguish two distinct cases: **SCI was not discovered** vs. **SCI was called with an empty `Set<Class<?>>`**. Both have different causes and remedies.

## 13. Performance and security when using SCI

### 13.1. Keep onStartup short

SCI runs during Context initialization. Performing database queries, HTTP calls, or loading external configuration inside `onStartup` increases deploy duration and can prevent the application from starting if dependencies fail.

Limit work to discovering metadata and registering components. Any external dependency checks or connections require timeouts, error handling, and proper lifecycle management.

### 13.2. Avoid overly broad class scanning

`@HandlesTypes` can force the container to scan and inspect many classes. In applications with numerous JARs, this increases startup time and class-loading overhead.

Request only necessary types or annotations, keep the classpath lean, and configure `JarScanner` purposefully.

### 13.3. Control dependencies

SCIs can be bundled by third-party libraries. Place only trusted libraries in `WEB-INF/lib`, because an SCI executes code during application startup under the Tomcat process's privileges.

Audit dependency provenance, versions, security vulnerabilities, and bootstrap behavior prior to deployment.

### 13.4. Avoid pinning classloaders across redeploys

If an SCI stores `Class`, `ServletContext`, or application objects in a static field belonging to a shared classloader, that reference can pin the old classloader after redeploy.

Scope state to the Context, release listeners/executors when the Context stops, and avoid registering global callbacks without deregistration hooks.

## 14. SCI and framework bootstrap

Many frameworks rely on SCI to integrate with servlet containers. A library can use SCI to:

- Discover classes marked with annotations.
- Locate extensions implementing an interface.
- Register a `DispatcherServlet` or central front Servlet.
- Register Filters for security, encoding, or request context.
- Register Listeners managing lifecycles.
- Create initial runtime configurations for the framework.

In the Jakarta ecosystem, frameworks may combine SCI with web fragments and annotations. Tomcat operators do not need to know every internal framework detail, yet should know where to check when a framework fails to bootstrap: provider files, JAR scanning, classloaders, namespaces, and startup logs.

Do not manually add a Servlet or Filter with the same name/mapping as a framework-registered component without understanding ordering and conflict rules.

## 15. Checklist for deploying SCI on Tomcat

Before shipping a library with an SCI to a deployment environment, verify:

1. Does the implementation class implement `ServletContainerInitializer` from the target namespace?
2. Does the provider file have the right path and interface name?
3. Does the provider file specify the exact fully qualified class name?
4. Are the class and its dependencies on the application-accessible classpath?
5. Does `@HandlesTypes` point to the right type or annotation?
6. Does the `Set<Class<?>>` processing logic tolerate `null`, interfaces, and abstract classes?
7. Do Servlet/Filter registrations check for `null` return values and mapping conflicts?
8. Does the SCI complete registrations before `ServletContext` is initialized?
9. Is `JarScanner` accidentally skipping a required library?
10. Are pluggability scanning and TLD scanning properly distinguished?
11. Is `javax`/`jakarta` compatibility verified against the Tomcat version?
12. Does `onStartup` avoid long I/O and handle errors explicitly?
13. Is lifecycle cleanup in place for created executors, threads, or resources?
14. Do startup logs record success and the count of discovered extensions?

## 16. Takeaways

**ServletContainerInitializer** is the bootstrap extension point of a Servlet container. The Java Service Provider mechanism enables Tomcat to locate implementations; **@HandlesTypes** requests discovery of matching classes; **onStartup** allows the SCI to register Servlets, Filters, Listeners, and application configuration via `ServletContext`.

- SCIs are discovered via provider files in `META-INF/services`.
- Provider filenames must match Tomcat's `javax` or `jakarta` namespace.
- `@HandlesTypes` supports class discovery by type or annotation.
- `Set<Class<?>>` may be `null` and must not be assumed to contain only instantiable concrete classes.
- `ServletContext` permits component registration only during the appropriate initialization phase.
- SCI differs from `web.xml`, annotations, and `web-fragment.xml`, though these mechanisms can work together.
- Tomcat `JarScanner` and scan configurations can affect component discovery.
- Errors inside `onStartup` can prevent the application from starting.
- Resources created during startup require lifecycle cleanup when the Context stops.

Understanding discovery mechanics and SCI invocation timing helps developers build cleaner Tomcat-integrating libraries and enables operators to diagnose startup, classloading, and JAR scanning issues accurately within container boundaries.
