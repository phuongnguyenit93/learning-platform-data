# Registering Servlets with Descriptors, Annotations, and APIs

Tomcat needs to know which Servlets belong to a web application, their identifying names, which URL patterns route to each Servlet, and which initialization parameters to pass when a Servlet is created. This information can be declared in the `web.xml` deployment descriptor, placed directly on the Java class using annotations, or registered dynamically via the Servlet API during the application initialization phase.

All three registration methods lead to the same goal: creating Servlet configurations within a Web Application Context so the container can manage their lifecycle and route requests to the appropriate Servlet. Choosing the right approach keeps configuration readable, avoids conflicting mappings, and controls initialization timing.

## 1. What is Servlet registration?

Servlet registration is the process of providing metadata to the container. A registration typically specifies:

- The Servlet name within the scope of the web application.
- The Java class implementing the Servlet.
- One or more URL patterns.
- Init parameters.
- Initialization timing via `load-on-startup`.
- Whether the Servlet supports asynchronous processing.
- Multipart configuration if the Servlet receives file uploads.
- Security attributes and execution roles.

For example, an application with endpoints:

| URL | Servlet |
|---|---|
| `/health` | `HealthServlet` |
| `/orders/*` | `OrderServlet` |
| `/reports/*` | `ReportServlet` |

Tomcat must load this metadata when initializing the Context, create the corresponding Wrappers, and register the URL mappings. When a request arrives, the Mapper uses the registered mappings to select the Wrapper to execute.

Servlet registration is scoped to a single web application. Two different applications can both have a Servlet named `HealthServlet` or both declare the URL pattern `/health` because they reside in two independent Contexts.

## 2. Three main registration methods

| Registration method | Where declared | Best suited when |
|---|---|---|
| Deployment descriptor | `WEB-INF/web.xml` | You want centralized, explicit configuration that is easy to inspect at deployment time |
| Annotation | On the Java class such as `@WebServlet` | Configuration is simple and metadata stays directly attached to the Servlet class |
| Servlet API | `ServletContext.addServlet()` during startup | A framework or application needs to create registrations conditionally at startup |

Multiple approaches can be used within the same application. However, you should choose one primary configuration source per Servlet and URL pattern to avoid ambiguity in determining the final effective configuration.

## 3. Method 1: registering via the web.xml deployment descriptor

`web.xml` resides in the `WEB-INF` directory of the web application. The descriptor describes deployment components such as Servlets, Filters, Listeners, URL mappings, security constraints, and configuration parameters.

The example below uses a Servlet 6.0 descriptor, suitable for Tomcat 10.1 implementing the Jakarta Servlet 6.0 API:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/jakartaee
      https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <servlet>
        <servlet-name>ReportServlet</servlet-name>
        <servlet-class>com.example.web.ReportServlet</servlet-class>

        <init-param>
            <param-name>defaultFormat</param-name>
            <param-value>json</param-value>
        </init-param>

        <load-on-startup>1</load-on-startup>
        <async-supported>true</async-supported>
    </servlet>

    <servlet-mapping>
        <servlet-name>ReportServlet</servlet-name>
        <url-pattern>/reports/*</url-pattern>
    </servlet-mapping>

</web-app>
```

The `servlet` element declares the Servlet and its metadata. The `servlet-mapping` element binds the Servlet name to a URL pattern. Separating these two parts allows operators to read the list of Servlets and mappings centrally.

### Key elements in a servlet declaration

| Element | Meaning |
|---|---|
| `servlet-name` | Unique identifying name of the Servlet within the application |
| `servlet-class` | Fully qualified name of the Servlet implementation class |
| `init-param` | Name/value initialization parameter |
| `load-on-startup` | Instructs the container to initialize the Servlet when the Context starts |
| `async-supported` | Declares that the Servlet supports asynchronous processing |
| `multipart-config` | Size limits and temporary directory for multipart uploads |
| `run-as` | Security role used by the Servlet in an environment with container-managed security |

The Servlet name must be consistent between `servlet-name` in the declaration and `servlet-name` in `servlet-mapping`. If the two names do not match, the mapping cannot reference the intended declaration.

### Declaring multiple URL patterns

One Servlet can serve multiple URLs:

```xml
<servlet-mapping>
    <servlet-name>ReportServlet</servlet-name>
    <url-pattern>/reports/*</url-pattern>
    <url-pattern>/analytics/*</url-pattern>
</servlet-mapping>
```

Both patterns point to the same Servlet. This is useful when two URL groups share the same processing logic. If the URLs require different security policies or behavior, consider separating them into distinct Servlets or Filters for clearer configuration.

### Reading init parameters in a Servlet

Values declared via `init-param` are retrieved through `ServletConfig`:

```java
public class ReportServlet extends HttpServlet {
    private String defaultFormat;

    @Override
    public void init() throws ServletException {
        defaultFormat = getServletConfig()
            .getInitParameter("defaultFormat");

        if (defaultFormat == null) {
            throw new ServletException(
                "Missing defaultFormat configuration");
        }
    }
}
```

An init parameter belongs to a specific Servlet. If you want to share parameters across the entire web application, use `context-param` in `web.xml` and read it via `ServletContext.getInitParameter()`.

## 4. load-on-startup and Servlet creation timing

If `load-on-startup` is not declared, a Servlet is typically initialized when the first request needing it arrives. This is lazy initialization.

If a non-negative value is declared, the container initializes the Servlet during application startup. Smaller values are typically initialized before larger values. When multiple Servlets share the same value, you should not rely on a specific initialization order between them.

Example:

```xml
<servlet>
    <servlet-name>HealthServlet</servlet-name>
    <servlet-class>com.example.web.HealthServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.web.ReportServlet</servlet-class>
    <load-on-startup>2</load-on-startup>
</servlet>
```

Initializing at startup helps catch configuration errors, missing libraries, or unavailable dependencies early. In return, Context startup time may increase, and initialization failures may prevent the application from deploying successfully.

Do not use `load-on-startup` to run long background jobs or hold unnecessary connections. If you need to start shared resources, manage their lifecycle explicitly with a Listener or an appropriate initialization mechanism.

## 5. Method 2: registering Servlets with annotations

Annotations place metadata directly on the Java class. In Jakarta Servlet, the common annotation is `@WebServlet`.

Example:

```java
package com.example.web;

import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet(
    name = "ReportServlet",
    urlPatterns = {"/reports/*", "/analytics/*"},
    loadOnStartup = 1,
    asyncSupported = true,
    initParams = {
        @WebInitParam(
            name = "defaultFormat",
            value = "json"
        )
    }
)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException {

        String format = getServletConfig()
            .getInitParameter("defaultFormat");

        response.setContentType("application/json");
        response.getWriter().write(
            "{\"format\":\"" + format + "\"}");
    }
}
```

Key attributes:

| Attribute | Meaning |
|---|---|
| `name` | Servlet registration name; if omitted, the default name is typically the fully qualified class name |
| `urlPatterns` | List of URL patterns |
| `value` | Alias for `urlPatterns`; use only one of the two |
| `loadOnStartup` | Startup initialization order value |
| `asyncSupported` | Allows the Servlet to participate in async processing |
| `initParams` | Initialization parameters |
| `displayName` | Display name in administration tools |

A Servlet class can declare multiple URL patterns in a single annotation. Do not declare both `value` and `urlPatterns` in the same `@WebServlet`, as both attributes are aliases for the same information.

### javax and jakarta namespaces

The Servlet namespace depends on the Tomcat version:

| Platform | API Import |
|---|---|
| Tomcat 9 and Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.1 and Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11 and Servlet 6.1 | `jakarta.servlet.*` |

The annotation example above uses `jakarta.servlet`, which fits Tomcat 10.1 and later. If the application runs on Tomcat 9, use `javax.servlet` imports and a Servlet 4.0 descriptor. Simply changing imports is not enough if dependent libraries or the descriptor still use a different namespace.

### Related annotations

Beyond `@WebServlet`, an application can use:

- `@WebInitParam`: declares init parameters for a Servlet.
- `@MultipartConfig`: configures a Servlet to accept multipart requests.
- `@ServletSecurity`: declares security constraints for a Servlet.
- `@WebFilter`: registers a Filter.
- `@WebListener`: registers a Listener.

Upload configuration example:

```java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/uploads")
@MultipartConfig(
    location = "/var/tmp/tomcat-upload",
    maxFileSize = 10 * 1024 * 1024,
    maxRequestSize = 20 * 1024 * 1024,
    fileSizeThreshold = 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // Handle Part in doPost()
}
```

The temporary directory must exist or be created as required by the container, and the account running Tomcat must have the necessary permissions. Do not use a public upload directory as a temporary directory without controlling access permissions and file cleanup policies.

## 6. Annotation scanning and metadata-complete

Tomcat discovers annotations in application classes when processing web application metadata. This scanning allows the container to find `@WebServlet`, `@WebFilter`, `@WebListener`, and other deployment annotations.

In the descriptor, the `metadata-complete` attribute can control metadata processing:

```xml
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    version="6.0"
    metadata-complete="true">
    <!-- Explicit deployment declarations -->
</web-app>
```

When `metadata-complete="true"`, the descriptor is considered complete and the container does not process annotations or web-fragment metadata per the Servlet specification rules. Therefore, a Servlet declared only via `@WebServlet` may not be registered if the application enables this mode.

Only enable `metadata-complete` when you want to manage deployment metadata entirely through the descriptor and have explicitly declared all required components. If the application relies on annotations or libraries providing `web-fragment.xml`, verify the impact before enabling it.

Annotation scanning can also affect startup time, especially in applications with many JARs. Exclude or limit scanning via supported configurations only when there is evidence that startup scanning is a bottleneck; avoid disabling annotation scanning arbitrarily, as doing so can cause Servlets, Filters, or Listeners to be missed.

## 7. Web fragments and metadata merging order

Libraries in `WEB-INF/lib` can contain their own deployment metadata at:

```text
META-INF/web-fragment.xml
```

Web fragments allow libraries to self-declare Servlets, Filters, Listeners, or related configurations. The container merges metadata from `web.xml`, annotations, and web fragments to produce the final application configuration.

When fragment order matters, the descriptor supports `absolute-ordering`:

```xml
<absolute-ordering>
    <name>security-library</name>
    <name>metrics-library</name>
    <others/>
</absolute-ordering>
```

Relative ordering can be declared inside `web-fragment.xml` using `ordering`. Ordering fragments helps control the metadata merging sequence and which components get loaded.

When using fragments from multiple libraries, check fragment names, ordering, and whether any mappings conflict. A library may register a Filter or Servlet that the application overlooks if you only read `web.xml`.

## 8. Method 3: dynamic registration via the ServletContext API

The Servlet API provides `ServletContext.addServlet()` to add Servlets during the application initialization phase. This approach is commonly used by frameworks or libraries when Servlets need to be registered based on configuration or runtime environment conditions.

Example registration in a `ServletContextListener`:

```java
package com.example.bootstrap;

import com.example.web.ReportServlet;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.ServletRegistration;
import jakarta.servlet.annotation.WebListener;

import java.util.Set;

@WebListener
public class ServletRegistrationListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        ServletRegistration.Dynamic registration =
            context.addServlet(
                "dynamicReportServlet",
                ReportServlet.class
            );

        if (registration == null) {
            throw new IllegalStateException(
                "Servlet name is already registered");
        }

        registration.setLoadOnStartup(1);
        registration.setAsyncSupported(true);
        registration.setInitParameter("defaultFormat", "json");

        Set<String> conflicts =
            registration.addMapping("/dynamic-reports/*");

        if (!conflicts.isEmpty()) {
            throw new IllegalStateException(
                "URL patterns already mapped: " + conflicts);
        }
    }
}
```

Dynamic registration must occur during the Context initialization phase. Do not call `addServlet()` from a request-handling method or after the application has finished startup. If the Servlet name already exists, `addServlet()` returns `null`; if a URL pattern is already used by another Servlet, `addMapping()` returns the set of conflicting patterns.

Properties configurable via `ServletRegistration.Dynamic` include:

- URL mappings via `addMapping()`.
- Init parameters via `setInitParameter()` or `setInitParameters()`.
- Startup order via `setLoadOnStartup()`.
- Async support via `setAsyncSupported()`.
- Multipart config via `setMultipartConfig()`.
- Security metadata via `setServletSecurity()`.
- Run-as role via `setRunAsRole()`.

If mapping conflicts occur, handle them explicitly rather than ignoring the returned set. If some patterns were already registered by a descriptor or annotation, dynamic registration does not automatically overwrite them.

## 9. ServletContainerInitializer for libraries and frameworks

A library that needs to integrate into an application can use `ServletContainerInitializer` to register components while the container is initializing the application. The container discovers implementations via the Java Service Provider mechanism.

Example:

```java
package com.example.bootstrap;

import com.example.web.ReportServlet;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRegistration;

import java.util.Set;

public class ReportsInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> classes,
            ServletContext context)
            throws ServletException {

        ServletRegistration.Dynamic registration =
            context.addServlet(
                "reportsServlet",
                ReportServlet.class
            );

        if (registration == null) {
            throw new ServletException(
                "reportsServlet is already registered");
        }

        registration.setLoadOnStartup(1);
        registration.addMapping("/reports/*");
    }
}
```

In the JAR containing the initializer, declare the provider at:

```text
META-INF/services/jakarta.servlet.ServletContainerInitializer
```

The file content is the fully qualified name of the implementation:

```text
com.example.bootstrap.ReportsInitializer
```

For applications using older Servlet APIs, the service provider name and imports must use the `javax.servlet` namespace. Do not mix an initializer compiled for `javax.servlet` into an environment that only provides `jakarta.servlet`.

If the `@HandlesTypes` annotation is used, the container can supply a set of matching classes to the `classes` parameter in `onStartup()`. This mechanism is useful for frameworks to locate annotated classes or interface implementations without requiring the application to declare each Servlet individually.

## 10. Comparing the final configuration and resolving conflicts

An application may receive metadata from multiple sources. In that case, you need to determine the final configuration used by the container.

Practical principles:

- Descriptors can supplement or override annotation metadata according to Servlet specification rules.
- `metadata-complete="true"` changes how the container processes annotations and web fragments.
- Web fragments can contribute Servlets, Filters, and Listeners from libraries.
- Dynamic Servlet API registration adds metadata during startup; the API returns results when names or mappings conflict.
- A URL pattern should not be configured for multiple different Servlets in the same Context.
- Servlet names must be unique within the scope of the application.

Example mapping error:

```xml
<servlet-mapping>
    <servlet-name>OrderServlet</servlet-name>
    <url-pattern>/orders/*</url-pattern>
</servlet-mapping>

<servlet-mapping>
    <servlet-name>LegacyOrderServlet</servlet-name>
    <url-pattern>/orders/*</url-pattern>
</servlet-mapping>
```

Two Servlets claiming the same pattern will cause an invalid configuration or conflict at deployment. Choose one Servlet to own that pattern, or design separate mappings for each endpoint.

For easier operations, you can apply a convention:

| Component | Preferred registration source |
|---|---|
| Core business Servlets of the application | `web.xml` or `@WebServlet`, choosing one as the standard source |
| Framework-created Servlets | `ServletContainerInitializer` or startup API |
| Security and logging Filters | Descriptor or centrally managed bootstrap mechanism |
| Environment-specific parameters | Environment/configuration provider; avoid hard-coding secrets in annotations |
| Shared library mappings | Clearly documented web fragment or initializer |

There is no requirement that every application use a single method. What matters is that the team can locate declaration sources, check for conflicts, and predict the post-deployment outcome.

## 11. Verifying Servlet registration after deployment

After deploying a WAR, check both startup logs and endpoint behavior.

Basic checklist:

1. Confirm Tomcat loaded the right Context.
2. Check logs for class loading, annotation scanning, or deployment descriptor errors.
3. Confirm the Servlet initialized if using `load-on-startup`.
4. Invoke each declared URL pattern.
5. Verify init parameters are read properly.
6. Test async endpoints if `async-supported` is enabled.
7. Test multipart uploads if `@MultipartConfig` or `multipart-config` is configured.
8. Verify mappings do not conflict with Servlets registered by frameworks or libraries.
9. Confirm the API namespace matches the Tomcat version.

You can test endpoints using curl:

```bash
curl -i http://localhost:8080/myapp/health
curl -i http://localhost:8080/myapp/reports/monthly
```

If you receive 404, check the context path and servlet mapping. If you receive 405, the URL may have reached the right Servlet, but the HTTP method is not handled. If the Context fails to start, inspect the logs for descriptor, class name, dependency, or dynamic registration errors.

## 12. Common troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| Servlet annotation has no effect | `metadata-complete="true"`, annotation scanning, or incorrect class packaging | `web.xml`, WAR structure, startup logs |
| `ClassNotFoundException` on deploy | Wrong class name, missing JAR, or incompatible namespace | `WEB-INF/classes`, `WEB-INF/lib`, API imports |
| 404 even though Servlet compiled | URL pattern or Context path mismatch | `servlet-mapping`, `@WebServlet`, actual URL |
| Servlet does not initialize on startup | Missing or wrong `load-on-startup` | Descriptor, annotation, and startup logs |
| `addServlet()` returns null | Servlet name is already registered | Search declarations in descriptor, annotations, fragments, or initializers |
| `addMapping()` reports conflict | URL pattern already belongs to another Servlet | Check mappings across all metadata sources |
| Async request throws `IllegalStateException` | Servlet or a Filter in the chain does not support async | `async-supported` on both Servlet and Filters |
| Tomcat does not recognize API class | Application uses `javax.servlet` on a Jakarta container or vice versa | Tomcat version, dependencies, and namespace |
| Framework does not initialize | Missing service provider or initializer not discovered | `META-INF/services`, JAR packaging, and startup logs |

When multiple registration sources exist, check `web.xml`, annotations, `web-fragment.xml`, and initializers. Inspecting only one file can miss Servlets added by frameworks at startup.

## 13. Process for choosing a registration method

You can decide based on your needs:

- Use **web.xml** when you need centralized configuration that is easy to review and control via descriptor files.
- Use **@WebServlet** when the Servlet is simple and metadata belongs next to the Java class.
- Use **ServletContext API** when you need dynamic registration based on startup configuration or conditions.
- Use **ServletContainerInitializer** when building a library or framework that needs to integrate automatically with web applications.
- Use **web-fragment.xml** when a library needs to package deployment metadata inside its JAR.

Whichever method you choose, ensure the Servlet name, URL pattern, API namespace, registration timing, and initialization parameters are all consistent. After deployment, inspect startup logs and test each endpoint to confirm the Mapper routes requests to the right Wrapper.

Servlet registration is the declaration step enabling Tomcat to manage and invoke Servlets across the application lifecycle. Descriptors provide centralized configuration, annotations attach metadata to source code, and the Servlet API allows frameworks and applications to register dynamically at startup. Understanding the boundaries and merging order of these three approaches leads to clearer deployments, fewer mapping conflicts, and easier production troubleshooting.
