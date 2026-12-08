# WAR and Scope of Use in a Servlet Environment

WAR (Web Application Archive) is a packaging format for a Java web application designed to deploy into a Servlet-capable environment, typically a servlet container or application server. A WAR holds compiled classes, web resources, application libraries, and metadata needed for the container to load the application, create a web context, and handle HTTP requests.

A WAR is not simply a JAR with a different file extension. A standard JAR normally packages a library or Java application. A WAR defines a layout and deployment contract tailored to web applications: the container manages application lifecycle, Servlets, filters, listeners, sessions, URL mappings, and other web services according to the platform version it supports.

When choosing WAR packaging, clearly identify which Servlet environment the application will run in, which APIs the container supplies, which libraries must be bundled, and which Servlet/Jakarta EE version is compatible. These factors determine whether the WAR can deploy and run properly.

## 1. What Is a WAR Used For?

A WAR is typically created when a web application is deployed to a server capable of running Servlets. Examples include Apache Tomcat, Eclipse Jetty, Eclipse GlassFish, Payara, or a compatible Jakarta EE application server.

A web application may consist of:

- Servlets handling HTTP requests.
- Filters performing authentication, logging, CORS, or request/response processing.
- Listeners observing web application or session lifecycle events.
- Controllers and framework components such as Spring MVC.
- HTML, CSS, JavaScript, images, and other web resources.
- Templates or view technologies such as JSP when supported by the container and configuration.
- Application libraries required at runtime.
- Deployment configuration and metadata.

The container receives the WAR, deploys it as a web application, initializes the context, and supplies Servlet services. When a request arrives at a URL belonging to that context, the container selects the matching servlet/filter mapping and dispatches handling.

### 1.1. A WAR Is a Contract Between the Application and the Container

The application is packaged as a WAR so the container can understand its structure and initialize it. The container is typically responsible for:

- Loading the web application and creating the `ServletContext`.
- Managing the lifecycle of Servlets, Filters, and Listeners.
- Routing requests to servlets or framework dispatchers.
- Managing HTTP sessions and related components.
- Supplying the Servlet API and foundational services.
- Applying security and web configuration within the container's capabilities.
- Stopping the application and releasing resources on undeploy or shutdown.

The application remains responsible for business logic, application configuration, error handling, and managing resources it creates itself. A WAR does not carry an independent HTTP server; it requires a deployment environment supporting Servlets.

### 1.2. How Does a WAR Differ from a JAR?

| Characteristic | Standard JAR | WAR |
|---|---|---|
| Common purpose | Java library or application archive | Web application deployed to a Servlet environment |
| Characteristic structure | Package classes, resources, `META-INF` | `WEB-INF`, `classes`, `lib`, and web resources |
| Runtime components | Depends on JAR type and launch mode | Servlet container provides the Servlet runtime |
| Deployment method | Placed on classpath, module path, or run as executable JAR | Deployed into a servlet container/application server |
| URL mapping, Servlet lifecycle | Not part of standard JAR contract | Core part of the WAR environment |
| Servlet API library | Depends on usage | Normally provided by the container |

A JAR can be a library placed inside a WAR's `WEB-INF/lib`. A WAR can contain an application JAR or multiple libraries, yet the WAR itself is a web application bundle with its own distinct structure.

## 2. Internal Structure of a WAR

A WAR is a ZIP-based archive. A common structure:

~~~text
orders-web.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── images/
│   └── logo.svg
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/web/OrderServlet.class
    │   └── application.properties
    └── lib/
        ├── orders-domain.jar
        ├── spring-webmvc.jar
        └── json-library.jar
~~~

Not every WAR contains all of these files. For example, `web.xml` may be unnecessary if the application uses annotations or another supported configuration mechanism. `WEB-INF/lib` may have no dependencies if the application relies on container-provided libraries or uses a specialized deployment setup.

### 2.1. Web Resources at the WAR Root

Files outside `WEB-INF` can usually be served as public web resources depending on container and application configuration.

Example:

~~~text
orders-web.war
├── index.html
├── css/
│   └── site.css
├── js/
│   └── site.js
└── images/
    └── logo.png
~~~

If the application's context path is `/orders`, `index.html` may be accessible at the corresponding URL `/orders/index.html`, subject to welcome-file and routing rules.

Do not place secrets, internal config files, or non-client data at the root of a WAR. Resources in public locations may be served directly over HTTP by the container.

### 2.2. `WEB-INF/classes`

`WEB-INF/classes` normally holds the application's compiled classes and classpath resources.

Example:

~~~text
WEB-INF/classes/
├── com/example/orders/OrderController.class
├── com/example/orders/OrderService.class
└── application.properties
~~~

The container and application load these classes through the web application's classloader. Resources such as properties, XML, or templates can be read from the classpath depending on the framework.

Do not edit class files directly inside a WAR to patch bugs. Update source code or build configuration and rebuild the artifact.

### 2.3. `WEB-INF/lib`

`WEB-INF/lib` holds JAR libraries packaged with the web application.

Example:

~~~text
WEB-INF/lib/
├── orders-domain-1.4.0.jar
├── spring-context-....jar
└── jackson-databind-....jar
~~~

These libraries are usually added to the web application's classloader by the container's loading mechanism to serve the application at runtime.

Container-provided APIs, especially the Servlet API, generally should not be packaged inside `WEB-INF/lib`. Bundling an API version different from the one supported by the container can cause classloading conflicts or compatibility errors.

### 2.4. `WEB-INF/web.xml`

`web.xml` is the web application's deployment descriptor. It can declare:

- Servlets and servlet mappings.
- Filters and filter mappings.
- Listeners.
- Welcome files.
- Session configuration.
- Error pages.
- Security constraints.
- Context parameters and other web settings.

Minimal example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <servlet>
        <servlet-name>orders</servlet-name>
        <servlet-class>com.example.orders.OrderServlet</servlet-class>
    </servlet>

    <servlet-mapping>
        <servlet-name>orders</servlet-name>
        <url-pattern>/api/orders/*</url-pattern>
    </servlet-mapping>
</web-app>
~~~

The example illustrates a descriptor for Jakarta Servlet 6.0. When using a different Servlet version, the namespace, schema, and version must match the target platform.

From Servlet 3.0 onward, annotations and programmatic registration can replace many traditional `web.xml` declarations. Whether a descriptor is present depends on how the application is configured and container requirements.

### 2.5. `META-INF` and Other Metadata

A JAR inside a WAR may contain its own `META-INF` directory. The WAR itself may also contain metadata or container-specific files. For instance, some servers support context files or vendor-specific deployment descriptors.

Distinguish standard web application metadata from container-specific configuration. Files tailored to Tomcat or a specific application server can tie the WAR to that vendor. When portability is desired, prefer standard Servlet/Jakarta EE configuration and separate environment-specific configuration from the shared bundle where possible.

## 3. What Does a Servlet Container Do When Deploying a WAR?

A Servlet container is the runtime implementing the Servlet contract. Tomcat and Jetty are commonly called servlet containers; Jakarta EE application servers may provide Servlets along with many additional platform services.

High-level flow:

~~~mermaid
flowchart TD
    A["WAR is placed into container"] --> B["Container reads archive and metadata"]
    B --> C["Create web application context"]
    C --> D["Load classes and libraries"]
    D --> E["Initialize Servlets, Filters, Listeners"]
    E --> F["Application ready to serve requests"]
    F --> G["HTTP request arrives at context"]
    G --> H["Filter chain and servlet/framework"]
    H --> I["HTTP response"]
    I --> J["Undeploy or shutdown"]
    J --> K["Destroy components and release resources"]
~~~

Actual steps depend on the container, configuration, descriptors, annotations, and frameworks. Some components initialize upon deployment; some Servlets may initialize on the first request if lazy initialization is configured.

### 3.1. Web Application Context

Each deployed WAR typically gets its own web application context. The context has a `ServletContext`, configuration, classloader, and application-scoped components.

The container may assign the context path based on the WAR filename, deploy configuration, or server rules. For example, `orders.war` might deploy at `/orders`, though this is not mandatory in every configuration.

External URLs typically look like:

~~~text
http://host:port/context-path/resource-or-endpoint
~~~

Example:

~~~text
http://localhost:8080/orders/api/orders/1001
~~~

Here `/orders` is the context path, while `/api/orders/1001` is handled by the application or framework according to configured mappings.

### 3.2. Servlet Lifecycle

A Servlet typically has a container-managed lifecycle:

1. The container instantiates the Servlet per configuration.
2. The container calls `init()` to initialize it.
3. The container calls `service()` per request; for `HttpServlet`, this dispatches to `doGet()`, `doPost()`, and matching HTTP methods.
4. When the application stops or the Servlet is removed, the container calls `destroy()`.

Example:

~~~java
package com.example.orders;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class OrderServlet extends HttpServlet {
    @Override
    public void init() throws ServletException {
        // Initialize resources tied to the Servlet lifecycle
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        response.setContentType("text/plain");
        response.getWriter().println("Orders endpoint");
    }

    @Override
    public void destroy() {
        // Release resources created in init()
    }
}
~~~

This example uses the Jakarta Servlet API. Code compiled against `jakarta.servlet` is not binary-compatible with containers supplying only `javax.servlet`.

### 3.3. Filters and Listeners

Filters can execute before/after Servlets to perform cross-cutting operations such as authentication, logging, header inspection, or encoding handling.

Listeners receive lifecycle events such as web application startup/shutdown or session creation/destruction. They are usually registered via annotations or deployment descriptors.

The WAR supplies the classes and metadata; the container discovers, instantiates, and invokes them per the Servlet contract. Thus, a Filter class present in a JAR but not properly registered may not execute as expected.

### 3.4. Web Application Classloader

Containers use classloaders to load application and library classes. Classloader models differ across servers and may enforce parent-first rules or special precedence for certain libraries.

If a WAR packages a library version conflicting with a container-provided library, errors may occur such as:

- `NoSuchMethodError`.
- `ClassCastException` between identically named classes loaded by different classloaders.
- `LinkageError`.
- Framework initialization failures caused by incompatible APIs.

Do not attempt to fix this by randomly dropping extra JARs into the server's directories. Identify which libraries the container provides, which belong to the application, and the classloading rules of the deployment environment.

## 4. Scope of Use: When Should You Choose WAR?

WAR fits when an application must be deployed into a Servlet container or application server managed by operations.

Common cases:

- The organization operates shared Tomcat/Jetty or application servers.
- Multiple web applications run together inside one container or server cluster.
- Infrastructure requires deploying web artifacts in standard WAR format.
- The application uses the Servlet API, JSP, or a Servlet-based web framework.
- Operations wants to decouple artifact building from runtime server management.
- Legacy systems already standardize on WAR deployment pipelines.

WARs can also be used in containerized environments. For instance, a Docker image can install Tomcat and copy the WAR into the deployment directory. The WAR remains the web application artifact; the container image is a higher-level deployment artifact.

### 4.1. When Is a WAR Unnecessary?

If the application is designed to self-launch with an embedded server, an executable JAR can be simpler. For example, Spring Boot applications commonly bundle an embedded server inside an executable JAR launched with `java -jar`.

If the application is a command-line tool or background worker not using Servlets, WAR is usually not suitable.

If the artifact is solely a library for other projects, publish a library JAR with dependency metadata instead of a WAR.

Choose packaging based on actual operational requirements rather than assuming every Java application must be a WAR.

### 4.2. WAR in Traditional and Containerized Environments

| Environment | How WAR Is Used |
|---|---|
| Shared Tomcat/Jetty server | Deploy WAR into the installed container |
| Jakarta EE application server | Deploy WAR per server capabilities and profile |
| Docker/Kubernetes | Package WAR inside an image containing a Servlet container, then deploy image |
| Servlet-capable PaaS | Upload WAR according to platform contract |
| Runtime supporting only executable JARs | WAR may not be directly supported; adjust packaging or use an appropriate server |

A WAR does not carry its own Servlet container. If you want a package containing the runtime server as well, you usually need a container image or another distribution format.

## 5. Servlet Versions and Container Compatibility

A WAR only runs properly when the application and container agree on the Servlet API, Jakarta EE level, Java runtime, and frameworks used.

In particular, distinguish the two namespaces:

- Legacy Java EE uses package `javax.servlet`.
- Jakarta EE 9 onward moved to package `jakarta.servlet`.

This is an API-level package change, not just an artifact rename. An application compiled against `javax.servlet.HttpServlet` cannot run unchanged on a container supplying only `jakarta.servlet.HttpServlet`.

Example:

~~~java
// Legacy namespace
import javax.servlet.http.HttpServlet;
~~~

~~~java
// Jakarta namespace
import jakarta.servlet.http.HttpServlet;
~~~

### 5.1. Common Compatibility Milestones

| Platform | Servlet API | Namespace | Example Compatible Container |
|---|---|---|---|
| Java EE 8 | Servlet 4.0 | `javax.servlet` | Tomcat 9 supports Servlet 4.0 |
| Jakarta EE 9 | Servlet 5.0 | `jakarta.servlet` | Tomcat 10.0 supports Servlet 5.0 |
| Jakarta EE 10 | Servlet 6.0 | `jakarta.servlet` | Tomcat 10.1 supports Servlet 6.0 |
| Jakarta EE 11 | Servlet 6.1 | `jakarta.servlet` | Tomcat 11 supports Servlet 6.1 |

This table serves as a general compatibility guide; when selecting a real environment, verify the container version, minimum JDK, supported Jakarta EE APIs, and framework versions in use. Supporting a specific Servlet version does not mean a container provides the entire Jakarta EE platform.

### 5.2. Tomcat Is Not a Full Jakarta EE Application Server

Tomcat primarily provides Servlet/JSP and a subset of related web technologies depending on version. It does not automatically supply every service of a full Jakarta EE application server, such as all enterprise APIs.

If an application depends on a JPA provider, Jakarta Transactions, CDI, or other services, clarify whether they are packaged inside the application or supplied by the runtime/server. Never assume any WAR can deploy to any server merely because the server supports Servlets.

### 5.3. Java Version Is Also a Compatibility Requirement

Each Servlet/container generation has its own Java runtime requirement. Frameworks and libraries inside the WAR may also require a newer JDK than the container's minimum.

When releasing a WAR, record at least:

- Java source/target or toolchain version.
- Minimum runtime JDK.
- Servlet API level.
- Supported container versions.
- Framework version and namespace.
- Any other foundational APIs the application requires.

A WAR that compiles cleanly on a developer's machine can still fail on deployment if the server runs an older JDK or provides different APIs.

## 6. Gradle Building a WAR with the War Plugin

Gradle provides the War plugin to package web applications as WARs. This plugin applies the Java plugin and adds the `war` task along with related configurations.

Basic declaration:

~~~groovy
plugins {
    id 'war'
}

group = 'com.example'
version = '1.4.0'
~~~

Then run:

~~~bash
./gradlew war
~~~

The WAR is typically written to:

~~~text
build/libs/
└── <project-name>-<version>.war
~~~

The filename can vary with archive configuration. The `war` task takes compiled outputs from the main source set, web application resources, and appropriate dependencies for packaging.

### 6.1. Web Application Resource Location

By standard War plugin convention, the default web application source directory is:

~~~text
src/main/webapp/
~~~

Example:

~~~text
orders-web/
├── build.gradle
└── src/
    └── main/
        ├── java/
        ├── resources/
        └── webapp/
            ├── index.html
            ├── css/
            └── WEB-INF/
                └── web.xml
~~~

Contents of `src/main/webapp` go into the root of the WAR under default settings. Java classes and resources from the source set go into their corresponding locations such as `WEB-INF/classes`.

You can change the web application directory or include extra contents via `war` task configuration.

### 6.2. WAR Configuration Example

~~~groovy
plugins {
    id 'war'
}

group = 'com.example'
version = '1.4.0'

tasks.named('war') {
    archiveFileName = 'orders-web-1.4.0.war'

    webInf {
        from('src/main/extra-web-inf') {
            into 'extra'
        }
    }
}
~~~

This example sets the archive filename and adds content to a directory inside `WEB-INF`. Ensure added files sit at the exact paths expected by the application or container.

You can inspect WAR contents with:

~~~bash
jar tf build/libs/orders-web-1.4.0.war
~~~

Because a WAR is a ZIP archive, archive tools can list its entries too. Using the JDK tool directly verifies the layout without needing to deploy.

## 7. Dependencies Provided by the Servlet Container

An essential step when building a WAR is deciding which libraries are packaged and which are supplied by the container.

For instance, the Servlet API is needed to compile source code, yet the container supplies it at runtime. Placing the Servlet API in `WEB-INF/lib` can conflict with the container's API implementation.

Gradle's War plugin provides dedicated configurations like `providedCompile` and `providedRuntime` to declare dependencies needed for compilation or runtime that should not be packaged into the WAR under the provided-dependency model.

Example:

~~~groovy
plugins {
    id 'war'
}

repositories {
    mavenCentral()
}

dependencies {
    providedCompile 'jakarta.servlet:jakarta.servlet-api:6.0.0'

    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.1'
}
~~~

In this example, the Servlet API is used for compilation but expected to be provided by the container at runtime. Jackson is an application dependency and is normally packaged in the WAR.

The Servlet API name/version must match the target container. If targeting Tomcat 9 and Servlet 4.0, the application needs the `javax.servlet` namespace and matching API artifact, not Jakarta Servlet 6.0.

### 7.1. `providedCompile` and `providedRuntime`

These two configurations work roughly as follows:

| Configuration | When to Use | Packaged into WAR? |
|---|---|---|
| `providedCompile` | API needed to compile, provided by deployment environment | No |
| `providedRuntime` | Dependency needed at runtime, provided by container/runtime | No |
| `implementation` | Application dependency needed at compile/runtime per config | Usually yes, per War plugin packaging |
| `runtimeOnly` | Dependency needed only when running the app | Usually yes if part of packaged runtime dependencies |

`providedRuntime` is often used for server-supplied runtime components or libraries present only in the deployment environment. Know clearly which dependencies actually exist on the server; marking something `provided` when the container lacks it causes missing-class errors at runtime.

With certain frameworks or plugins, dependency classification can differ. Check dependency configurations and inspect WAR contents after building to confirm the actual result.

### 7.2. Do Not Bundle the Servlet API into a WAR Indiscriminately

If the container already supplies the Servlet API, the WAR should reference it via a compile-time `provided` dependency. Adding another Servlet API copy into `WEB-INF/lib` can load duplicate classes under different classloaders, causing linkage errors or unsupported behavior.

For other APIs—such as JPA, CDI, or Jakarta Transactions—do not assume the container provides them automatically. Check the server's profile/capabilities and your framework's dependency requirements.

## 8. Spring Applications Packaged as a WAR

Spring Boot is commonly deployed as an executable JAR with an embedded server, but it also supports WAR packaging for deploying to an external Servlet container.

High-level configuration:

~~~groovy
plugins {
    id 'war'
    id 'org.springframework.boot' version '3.3.5'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    providedRuntime 'org.springframework.boot:spring-boot-starter-tomcat'
}
~~~

In Spring Boot, plugin and dependency versions should align with the project's dependency management. The snippet illustrates the pattern; do not copy versions without verifying your application's Spring Boot and JDK requirements.

The application class usually extends `SpringBootServletInitializer`:

~~~java
@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application
    ) {
        return application.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

This allows the application to initialize inside an external Servlet container via Spring Boot's Servlet initialization mechanism. When packaged as a WAR, the container dependency is marked `provided` so the server runtime is not redundantly packaged.

### 8.1. A WAR May Support Both `java -jar` and External Containers

Depending on Spring Boot configuration and the WAR type generated, the application may both run as an executable archive and deploy to an external Servlet container. However, this depends on task/plugin settings and dependency packaging. Not every arbitrary WAR can run with `java -jar`.

Distinguish a traditional WAR generated by the War plugin from an executable WAR packaged by Spring Boot's plugin. Inspect the manifest, archive layout, and framework documentation to verify launch modes.

### 8.2. Jakarta Namespace in Modern Spring Boot

Spring Boot 3 migrated to Jakarta EE APIs, including the `jakarta.servlet` package, and requires Java 17 or higher. A Spring Boot 3 application cannot be deployed directly to Tomcat 9, which only provides Servlet 4.0 with `javax.servlet`.

If you must remain on Tomcat 9 / Java EE 8, use a framework stack compatible with the `javax` namespace or perform a deliberate migration. You cannot simply change a dependency version without updating code, frameworks, and related libraries.

## 9. Deployment Configuration and Context Path

A WAR is usually deployed under a context path. The context path defines the root URL prefix for the web application inside the server.

Example:

~~~text
/orders
    /api/orders
    /api/customers
    /health
~~~

If the context path is `/orders` and the Servlet mapping is `/api/orders/*`, the endpoint is reachable at:

~~~text
https://example.com/orders/api/orders/1001
~~~

The context path may come from the WAR filename or container configuration. Some servers let you configure the context path independently. Therefore, the application should not hard-code assumptions that the context path is always the project name or WAR filename.

### 9.1. Servlet Mapping

Servlet mappings determine which URL patterns a Servlet handles. Mappings can be declared in `web.xml`:

~~~xml
<servlet-mapping>
    <servlet-name>orders</servlet-name>
    <url-pattern>/api/orders/*</url-pattern>
</servlet-mapping>
~~~

or via annotation:

~~~java
@WebServlet("/api/orders/*")
public class OrderServlet extends HttpServlet {
}
~~~

When using a framework like Spring MVC, the framework registers a dispatcher servlet and manages controller mappings. When debugging a 404, inspect the context path, servlet mapping, framework routes, and any reverse proxy paths.

### 9.2. Environment-Specific Configuration

A WAR may be deployed across multiple environments such as development, staging, and production. Do not embed fixed secrets or sensitive endpoints inside the WAR if the same artifact must be promoted across environments.

Supply environment configuration via environment variables, externalized configuration, a secret store, or container/platform mechanisms. This allows an immutable artifact to run across environments with tailored configuration.

Some containers support custom context parameters or resource definitions. When using them, document what is standard Servlet configuration and what is vendor-specific.

## 10. Sessions, Concurrency, and Resources in a Servlet Environment

The container can manage HTTP sessions for the web application. Sessions are usually identified via cookies or an equivalent mechanism. When running multiple instances behind a load balancer, consider session replication, sticky sessions, or external session storage.

Never assume in-memory sessions on one instance are automatically shared across server nodes. When scaling horizontally, request-spanning state must be managed according to the deployment architecture.

A Servlet container can serve many concurrent requests. Servlet instances are normally shared across requests, so do not store per-request data in mutable instance fields without proper synchronization.

Unsafe example:

~~~java
public class OrderServlet extends HttpServlet {
    private String currentOrderId;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        currentOrderId = request.getParameter("id");
        response.getWriter().println(currentOrderId);
    }
}
~~~

Concurrent requests can overwrite each other's `currentOrderId`. Request data should stay in local variables or appropriately scoped objects.

Similarly, resources such as thread pools, connection pools, schedulers, or clients must be initialized and closed following lifecycle boundaries. Use listeners, framework lifecycles, or dependency injection lifecycle hooks. On undeploy, the container needs to release classloaders and resources; application-created threads that never stop can cause memory leaks across redeployments.

## 11. Security and What Should Not Go Into a WAR

A WAR moves through build pipelines and deployments. Before release, control its contents:

- Never put passwords, tokens, private keys, or secrets in the archive.
- Do not include logs, dumps, test reports, or unnecessary temporary files in runtime packages.
- Do not place internal configuration files where they could be served directly over HTTP.
- Package only necessary dependencies at controlled versions.
- Check licenses/notices of distributed libraries.
- Restrict write permissions on application directories per runtime requirements.
- Separate environment configuration and operational data from the artifact where appropriate.
- Confirm the WAR contains no unintended source files or debug data.

Files inside `WEB-INF` are not normally served directly as public web resources, yet directory location must not be your sole protection for secrets. Secrets belong in a secure configuration system.

## 12. Inspecting a WAR Before Deployment

A passing `war` task only indicates the archive was created per build configuration. Before deploying, inspect contents and compatibility.

### 12.1. Listing Archive Contents

~~~bash
jar tf build/libs/orders-web-1.4.0.war
~~~

Confirm required parts:

- Application classes sit in `WEB-INF/classes`.
- Application dependencies sit in `WEB-INF/lib`.
- Static resources sit in the proper locations.
- `WEB-INF/web.xml` is present if required by the application.
- No Servlet API copy was accidentally packaged.
- No secrets, logs, or temporary outputs are present.

### 12.2. Checking Metadata and Libraries

Inspect the manifest if needed:

~~~bash
unzip -p build/libs/orders-web-1.4.0.war META-INF/MANIFEST.MF
~~~

List libraries in `WEB-INF/lib` to verify actual packaged versions. Cross-check Gradle's dependency graph with WAR contents, since dependencies in `provided` configurations are omitted.

### 12.3. Checking Servlet Container Compatibility

Before deploying, confirm:

- The container supports the exact Servlet API version.
- The `javax` or `jakarta` namespace matches.
- The runtime JDK meets application and container requirements.
- The framework version supports that container/JDK.
- Additional APIs required by the application are available or properly bundled.
- Context path, datasources, JNDI, or matching server resources are configured.

### 12.4. Test-Deploying to a Compatible Environment

A smoke test can include:

1. Deploying the WAR into a container of the exact target version.
2. Confirming the web application initializes cleanly.
3. Checking deployment and startup logs.
4. Calling a health endpoint or basic endpoint.
5. Verifying static resources are served.
6. Exercising a simple request flow through a Servlet/controller.
7. Checking connections to external dependencies such as databases if required.
8. Undeploying or restarting to verify clean resource release.

Smoke tests should run on a container compatible with production. Passing unit tests in Gradle does not prove a WAR deploys cleanly on every Servlet container.

## 13. Common Errors When Deploying a WAR

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| WAR fails to deploy | Invalid descriptor, missing classes, incompatible API version | Inspect deployment logs and archive |
| `ClassNotFoundException` | Missing dependency or absent from classloader | Check `WEB-INF/lib`, `provided` dependencies, and container libraries |
| `NoClassDefFoundError` for Servlet API | App compiled against API yet runtime lacks matching API | Check container and Servlet version |
| `NoSuchMethodError` | Compile-time and runtime dependency/API versions differ | Compare packaged JARs against server libraries |
| `ClassCastException` between identically named classes | Same class loaded by different classloaders | Check shared server libraries and `WEB-INF/lib` |
| 404 on all endpoints | Wrong context path, servlet mapping, or route | Check URL, context, and mappings |
| Static resource not found | Resource placed at wrong path in WAR or intercepted by filter/routing | List archive and inspect resource paths |
| Reflection blocked | Framework lacks opened packages or incompatible API | Check module/security access and framework |
| Works locally but fails on server | Different JDK, Servlet API, environment config, or classloading | Compare environments and deployment logs |
| Redeploy causes memory leak | Threads, drivers, executors, or resources not closed | Inspect lifecycle cleanup and container logs |

Do not look only at the first error message. Deployment logs often reveal the root cause deeper in the stack trace or in an earlier failure before the container marks deployment failed.

## 14. WARs in CI/CD and Release Pipelines

A WAR deployment pipeline typically separates stages:

~~~mermaid
flowchart TD
    A["Checkout source"] --> B["Resolve dependencies"]
    B --> C["Compile and test"]
    C --> D["Build WAR"]
    D --> E["Inspect contents and metadata"]
    E --> F["Test-deploy into Servlet container"]
    F --> G{"Smoke test pass?"}
    G -->|No| H["Save logs and report failure"]
    G -->|Yes| I["Store immutable artifact"]
    I --> J["Promote/deploy to next environment"]
~~~

A WAR artifact should be tied to a clear commit/source revision and version. When promoting the same WAR through staging and production, keep the artifact contents unchanged and vary environment settings via externalized configuration.

The pipeline should retain:

- The built WAR.
- Test reports and build logs.
- Dependency metadata or SBOM if required by policy.
- Checksums or signatures.
- Source revision and toolchain metadata.
- Smoke test results on the target container.

If smoke tests fail, preserve logs and reports for investigation. Only advance the artifact to release once acceptance criteria are met.

## 15. Comprehensive Example of a Gradle WAR Project

A project may have the layout:

~~~text
orders-web/
├── build.gradle
└── src/
    └── main/
        ├── java/
        │   └── com/example/orders/OrderServlet.java
        ├── resources/
        │   └── application.properties
        └── webapp/
            ├── index.html
            └── WEB-INF/
                └── web.xml
~~~

Illustrative build script for Jakarta Servlet 6.0:

~~~groovy
plugins {
    id 'war'
}

group = 'com.example'
version = '1.4.0'

repositories {
    mavenCentral()
}

dependencies {
    providedCompile 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.1'
}

tasks.named('war') {
    archiveFileName = 'orders-web-1.4.0.war'
}
~~~

You can build:

~~~bash
./gradlew clean war
~~~

Expected output:

~~~text
build/
└── libs/
    └── orders-web-1.4.0.war
~~~

Inside the WAR, project classes and resources follow web application layout; Jackson and appropriate runtime dependencies are packaged; the Servlet API is marked `provided` so the target container supplies it.

If deploying to Tomcat 10.1, the app must use Jakarta Servlet 6.0 and a JDK compatible with that Tomcat version. If targeting Tomcat 9, use a compatible `javax.servlet` / Servlet 4.0 stack. You cannot use the Jakarta Servlet 6.0 example directly on Tomcat 9.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| WAR is just a renamed JAR | A WAR has a dedicated web application layout and deployment contract |
| WAR bundles a Servlet container | The container is a separate runtime, unless a higher-level package like an image contains the server |
| Any WAR runs on any server | Requires compatibility across Servlet/Jakarta EE, JDK, frameworks, and APIs |
| `web.xml` is mandatory | Annotations or programmatic configuration can be used where supported |
| Servlet API belongs in `WEB-INF/lib` | Usually provided by the container; use `provided` dependency |
| `providedCompile` means the dependency isn't needed anywhere | It is needed for compilation and expected in the deployment environment |
| Every WAR runs via `java -jar` | Only certain executable WAR/framework bundles support that |
| Tomcat provides all of Jakarta EE | Tomcat is primarily a Servlet container, not a full Jakarta EE server |
| `javax.servlet` and `jakarta.servlet` are binary-compatible | They are two distinct API namespaces |
| Passing `war` task proves deployment will succeed | Must still inspect the archive and smoke-test on the target container |
| Files in `WEB-INF` are always safe for secrets | Secrets must be externalized and managed by a secure system |
| Every dependency in Gradle's graph goes into the WAR | `provided` dependencies and certain configurations may be excluded |

## 17. Checklist for Choosing and Releasing a WAR

Before choosing WAR:

- [ ] The application genuinely needs a Servlet environment.
- [ ] The target container is identified.
- [ ] Servlet API level and `javax`/`jakarta` namespace match.
- [ ] JDK and framework versions are compatible.
- [ ] Platform services beyond Servlets have identified providers.

When configuring the build:

- [ ] War plugin is applied to the right project.
- [ ] Web resources sit in the appropriate source directory.
- [ ] Classes and resources are packaged in the proper locations.
- [ ] Servlet API and server-provided dependencies are marked `provided` appropriately.
- [ ] Application runtime libraries are packaged.
- [ ] Archive name and version are clear.
- [ ] No secrets or temporary files enter the WAR.

Before deploying:

- [ ] WAR contents have been listed.
- [ ] No Servlet API or container library was accidentally packaged.
- [ ] Deployment descriptor or annotation mappings are valid.
- [ ] Context path and environment configuration are defined.
- [ ] Test-deployed on a container matching the target version.
- [ ] Endpoints and static resources work.
- [ ] Logs show no initialization or classloading errors.
- [ ] Artifact, checksum, and metadata are stored per release policy.

## Conclusion

WAR is the packaging format for Java web applications targeting Servlet-capable environments. Its structure includes web resources, classes in `WEB-INF/classes`, application libraries in `WEB-INF/lib`, and deployment metadata such as `WEB-INF/web.xml` when needed. The Servlet container loads the WAR, creates the web context, manages Servlets/Filters/Listeners, handles requests, and coordinates application lifecycle.

When building with Gradle, the War plugin creates the archive from source sets, web application resources, and configured dependencies. Container-provided APIs, such as the Servlet API, generally must be declared as `provided` to prevent duplicate packaging. Deployability depends tightly on the container, JDK, Servlet version, and `javax` or `jakarta` namespace. Therefore, a WAR is only ready for release when archive contents are accurate, dependencies are classified properly, and the application has been test-deployed in a compatible environment.
