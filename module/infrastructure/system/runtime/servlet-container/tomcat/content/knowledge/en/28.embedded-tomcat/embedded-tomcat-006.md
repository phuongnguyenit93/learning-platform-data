# Application Classpath and Library Discovery

When embedding **Apache Tomcat** directly inside a Java program, a common question arises: **why is a JAR already listed in the application's dependencies yet Tomcat fails to find its servlets, filters, listeners, `ServletContainerInitializer`, JSP tag libraries, or static resources?** Conversely, sometimes a class loads cleanly from the launcher classpath, yet when the webapp runs it hits `ClassCastException`, `NoClassDefFoundError`, or conflicts between two library versions.

The cause usually does not lie in a missing Maven dependency line. An embedded Tomcat deployment involves at least two distinct perspectives:

- **Launch process classpath:** where the JVM loads the `Main` class, bootstrap code, and Tomcat embedding libraries.
- **Web application class/resource space:** where Tomcat sees content equivalent to `WEB-INF/classes`, `WEB-INF/lib`, and resource sets, orchestrated by the webapp classloader and Servlet discovery pipeline.

This lesson belongs to the **Embedded Tomcat** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, covering servlet container architecture and operations for Java applications: Connectors, lifecycles, classloaders, WARs, sessions, JNDI, TLS, logging, monitoring, and production troubleshooting. The focus here is **application classpath and library discovery**, without assuming Spring Boot or a single packaging format.

After this lesson, you will be able to distinguish the JVM/application classpath from `WEB-INF/classes` and `WEB-INF/lib`; explain why a class can be loadable yet its annotations or service providers go undiscovered; use `Tomcat.addWebapp`, `Tomcat.addContext`, and `WebResourceRoot` properly; configure `JarScanner` safely; handle executable JAR/nested JAR layouts; and verify behavior on the real running artifact.

## 1. Layer Model: JVM, Embedded Tomcat, and Web Application

A program launching Tomcat can have this structure:

~~~mermaid
flowchart TD
    Main["Main class / bootstrap"]
    AppCP["Application launch classpath"]
    Embed["Tomcat embedded libraries"]
    Tomcat["Tomcat lifecycle / Connector"]
    Context["Web application Context"]
    WebLoader["Webapp classloader"]
    Classes["WEB-INF/classes"]
    Lib["WEB-INF/lib/*.jar"]
    JarScan["JarScanner + deployment processing"]
    Discover["Servlet / Filter / SCI / TLD / resources"]

    Main --> AppCP
    AppCP --> Embed
    Main --> Tomcat
    Embed --> Tomcat
    Tomcat --> Context
    Context --> WebLoader
    WebLoader --> Classes
    WebLoader --> Lib
    Context --> JarScan
    JarScan --> Discover
    Classes --> Discover
    Lib --> Discover
~~~

These conceptual arrows do not mean every embedded application has a webapp classloader isolated from the launcher. Context configuration, parent classloader, resource layout, and launcher implementation can alter how classes are resolved.

### 1.1. Two Completely Different Questions

**Question A:** Can the JVM load this class?

~~~java
Class<?> type = Class.forName("com.example.feature.MyServlet");
~~~

**Question B:** Does Tomcat automatically discover that class as a servlet, SCI, web fragment, or JSP tag library of the webapp?

You cannot answer B solely from A's result.

- `Class.forName` tests one specific class-loading path.
- Servlet annotation scanning follows deployment rules.
- SCI discovery relies on service provider metadata and sources scanned by the scanner.
- JSP TLD lookup reads directories/JARs recognized as web resources.
- A library's `META-INF/resources` must sit inside a supported web resource scope.

**Class loadable** does not always equal **webapp component discoverable**.

### 1.2. The Triad Governing Behavior

When diagnosing, always ask three questions:

1. **Which ClassLoader?** Launcher/application loader, Tomcat common loader, webapp loader, or a framework-created loader?
2. **Which resource location?** `WEB-INF/classes`, `WEB-INF/lib`, classpath URL, nested JAR URL, module path, or an API-added `ResourceSet`?
3. **Discovered by which mechanism?** Standard class loading, `ServiceLoader`, `JarScanner`, annotation processing, `web-fragment`, TLD scanning, or programmatic registration?

Do not lump every issue under a vague label like "Tomcat cannot see the JAR".

## 2. What Is the Java Classpath?

The classpath is the set of paths/sources where a classloader searches for classes and resources. In applications not using the module system, the JVM can receive the classpath from command-line flags, a JAR manifest, or a launcher mechanism.

Example:

~~~bash
java -cp "target/classes;target/dependency/*" com.example.Main
~~~

The path above uses a semicolon for Windows; Linux/macOS normally use a colon. This is an example of an **exploded dependency layout**, not a universal way to launch executable JARs.

### 2.1. Maven Dependencies Do Not Guarantee the Runtime Classpath

A dependency carries a scope:

| Scope | Typical effect |
|---|---|
| `compile` | Used at compile time and usually at runtime |
| `runtime` | Needed at runtime, not necessarily for compiling source |
| `provided` | Available at compile time, yet usually **not packaged** into deployable artifacts; another runtime must supply it |
| `test` | Only for test classpath |
| `system` | Avoid using; depends on machine-specific paths, making builds non-portable |

If a library is placed in `test` scope, IDE tests might pass while the packaged application lacks that library.

With embedded Tomcat, verify **who provides the Servlet/Tomcat APIs at runtime**. Do not assume dependencies marked `provided` remain available when actually packaging a self-contained executable JAR.

### 2.2. Module Path Differs from Classpath

Modern Java applications may use the JPMS module path. Module boundaries, readability, and reflection access introduce extra rules, and not all URLs behave like legacy classpath entries.

If a library sits on the module path while Tomcat/`JarScanner` expects classpath/JAR URLs, discovery must be verified for the specific launcher and version; never assume successful compilation guarantees the scanner sees that module.

## 3. Common Packaging Layouts

### 3.1. External Tomcat and WAR

~~~text
CATALINA_BASE/
  lib/
  webapps/
    orders/
      index.html
      WEB-INF/
        classes/
          com/example/orders/OrderServlet.class
        lib/
          orders-service.jar
          json-library.jar
        web.xml
~~~

In the classic layout, `WEB-INF/classes` and `WEB-INF/lib` belong to the webapp, while libraries in Tomcat's `lib` have common/container scope depending on config.

### 3.2. Bare Embedded Tomcat in a Java Project

~~~text
project/
  target/
    classes/
      com/example/Main.class
      com/example/OrdersServlet.class
    dependency/
      tomcat-embed-core.jar
      orders-service.jar
      third-party.jar
  src/
    main/
      webapp/
        index.html
        WEB-INF/web.xml
~~~

Here **`target/classes` and `target/dependency`** form part of the launch classpath if launched that way. That does not automatically place every JAR into the webapp's **`WEB-INF/lib`**.

### 3.3. Executable Shaded/Uber JAR

~~~text
orders-app-all.jar
  com/example/Main.class
  com/example/OrdersServlet.class
  org/apache/catalina/...
  META-INF/services/...
  META-INF/resources/...
~~~

Multiple JARs are flattened into a single ZIP/JAR. Paths and service provider files can collide, overwrite, or fail to merge properly. Shading can affect `ServletContainerInitializer` or SPI discovery.

### 3.4. Nested-JAR Executable Layout

~~~text
orders-app.jar
  BOOT-INF/classes/
  BOOT-INF/lib/library-a.jar
  BOOT-INF/lib/library-b.jar
  org/springframework/boot/loader/...
~~~

This is typical of Spring Boot executable archives, using a specialized launcher and classloader. A nested JAR is not identical to a standalone JAR on a traditional filesystem classpath.

**Do not assume bare `Tomcat.addWebapp` directly understands every nested-JAR URL.** Frameworks often supply adapters and custom scan/resource mechanisms to bridge this difference.

## 4. Distinguishing Launcher Classloader and Webapp Classloader

Tomcat uses a dedicated class-loading model for web applications. Conceptual overview:

~~~text
Bootstrap / Java SE classes
          |
System / Application classloader
          |
Common/container classloader (depends on launcher/Tomcat layout)
          |
Web application classloader
    |                 |
WEB-INF/classes    WEB-INF/lib/*.jar
~~~

This is a **conceptual model**, not a guarantee that every embedded deployment constructs the exact same loader hierarchy as external `CATALINA_HOME`. With an executable launcher, classloaders created by the packaging tool can alter the hierarchy.

### 4.1. Webapps Typically Prefer Local Sources

In many Tomcat setups, the webapp classloader uses a local-first strategy for webapp classes, with major exceptions for Java SE and container-protected APIs.

Thus, the same class name can exist in both parent and `WEB-INF/lib`, causing one component to receive the type from parent and another from child. In Java, **class identity consists of both the class name and the `ClassLoader` that defined it**.

### 4.2. Java SE and Servlet API Are Important Exceptions

Core Java SE classes cannot be arbitrarily overridden by a webapp. Servlet/JSP/EL/WebSocket specification APIs provided by Tomcat within supported scope also carry delegation/ownership rules.

With Tomcat 10.1+, Servlet types use **`jakarta.servlet`**; with Tomcat 9, **`javax.servlet`**. However, Java SE APIs like **`javax.sql.DataSource`** and **`javax.naming.InitialContext`** retain the `javax` namespace.

Never drop another version of `servlet-api` JAR into `WEB-INF/lib` to "fix" `ClassNotFoundException`; doing so causes conflicts and will not turn Tomcat 9 into a Jakarta Servlet runtime.

### 4.3. Classloaders and Isolation in Embedded Tomcat

With only a single webapp, having app classes together on the launcher classpath may make the system **appear to work**. Yet with multiple Contexts, differing library versions, or redeploys/hot reloads, lacking clear isolation readily causes conflicts or leaks.

A sound embedded Tomcat design intentionally decides which dependencies belong to:

- The **launcher/container**.
- A **specific Context/webapp**.
- Safe shared usage.
- No duplicate loading.

## 5. Where Do addContext and addWebapp Differ?

The embedded Tomcat API provides two common ways to register a Context:

- **`Tomcat.addContext(path, docBase)`** creates a minimal Context suitable for registering servlets/filters and mappings **in code**.
- **`Tomcat.addWebapp(path, docBase)`** deploys a web application following the directory/WAR model, with standard webapp configuration processing.

These two methods are not overloads differing only in name.

### 5.1. Runnable Example with addContext and Programmatic Servlet

Example for embedded Tomcat **10.1+**, assuming the project has a matching `tomcat-embed-core` dependency:

~~~java
package com.example.embedded;

import java.io.File;
import java.io.IOException;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;

public class EmbeddedMain {
    public static void main(String[] args) throws Exception {
        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir("target/embedded-work");
        tomcat.setPort(8080);

        File documentRoot = new File("src/main/webapp");

        Context context = tomcat.addContext(
                "/orders", documentRoot.getAbsolutePath());

        Tomcat.addServlet(context, "hello", new HttpServlet() {
            @Override
            protected void doGet(
                    HttpServletRequest request,
                    HttpServletResponse response) throws IOException {
                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().write("Hello from embedded Tomcat");
            }
        });

        context.addServletMappingDecoded("/hello", "hello");

        tomcat.getConnector();
        tomcat.start();
        tomcat.getServer().await();
    }
}
~~~

Visit **`http://localhost:8080/orders/hello`** in the test environment.

Assumption: **`src/main/webapp`** exists. The example registers only a specific servlet; no annotation auto-discovery is needed. In production builds, use a valid `docBase` path inside the artifact/deployment rather than relying on the IDE's working directory.

### 5.2. Why Isn't @WebServlet Seen in addContext?

A common misconception:

~~~java
@WebServlet("/auto")
public class AutoServlet extends HttpServlet {
    // ...
}
~~~

Followed by calling **`tomcat.addContext(...)`** expecting the annotation to be processed automatically.

In minimal mode, **`addContext` does not mean the full webapp deployment/annotation scanning pipeline is enabled**. You must use `addWebapp` or configure appropriate Context processing, or register the servlet programmatically.

Do not conclude annotations are broken due to a Tomcat bug based solely on this symptom.

### 5.3. When Should You Use addWebapp?

When relying on deployment conventions such as `WEB-INF/web.xml`, `WEB-INF/classes`, `WEB-INF/lib`, annotation discovery, and `ServletContainerInitializer` under standard webapp rules, **`addWebapp`** is usually the closest starting point to external Tomcat.

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.setBaseDir("target/tomcat-work");

String webappPath =
        new java.io.File("target/orders-webapp").getAbsolutePath();

tomcat.addWebapp("/orders", webappPath);

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

Here **`target/orders-webapp`** must be a valid exploded webapp produced by your build/deploy pipeline. An empty folder alone does not supply servlet code and dependencies.

### 5.4. Do Not Equate addWebapp with spring-boot

Spring Boot manages embedded Tomcat via web server factories, auto-configuration, `ServletContextInitializer`, and executable packaging. Bare `addWebapp` and Spring Boot bootstrapping have distinct lifecycles/scanning/discovery even though both run Tomcat in the same JVM.

## 6. What Roles Do WEB-INF/classes and WEB-INF/lib Play?

In the standard web application layout:

~~~text
/orders/
  WEB-INF/
    classes/
      com/example/orders/OrdersServlet.class
      application.properties
    lib/
      orders-domain.jar
      some-library.jar
    web.xml
~~~

- **`WEB-INF/classes`**: holds classes and resources belonging to the webapp itself.
- **`WEB-INF/lib/*.jar`**: JAR libraries belonging to the webapp, processed by the webapp classloader and matching scan routines.
- **`WEB-INF/web.xml`**: deployment descriptor capable of configuring servlets/filters/listeners, scan metadata, and fragment ordering.

A JAR on the **launcher classpath** is not necessarily a JAR inside **`WEB-INF/lib`**. Conversely, a JAR in `WEB-INF/lib` will not be visible to the launcher's `Main` class under parent-first class lookup.

### 6.1. Non-.class Resources

`WEB-INF/classes` can contain resources such as:

~~~text
WEB-INF/classes/
  com/example/messages.properties
  META-INF/services/com.example.Plugin
  log-config.xml
~~~

A `ClassLoader` can locate resources with **`getResource`/`getResources`** when the path and loader match. Still, metadata for Servlet discovery obeys Servlet scanning rules, not simply whether any arbitrary file is readable.

### 6.2. Multiple Versions of the Same Library

Example:

~~~text
launcher classpath:
  json-library-v1.jar

webapp WEB-INF/lib:
  json-library-v2.jar
~~~

A class with the same fully qualified name loaded from two different loaders is not automatically type-compatible. Results can include:

- `NoSuchMethodError` when code invokes a method from a different version.
- `LinkageError` from classloader constraints.
- `ClassCastException` even though class names look identical in logs.
- `ServiceLoader` failing to find or cast providers because the SPI type was loaded twice.

To avoid this, unify dependency ownership and exclude unintended duplicates.

## 7. WebResourceRoot and WebResourceSet in Embedded Tomcat

Without a complete exploded WAR, you may need to mount a directory containing class files into **`/WEB-INF/classes`** of the Context.

Tomcat provides `WebResourceRoot` and `WebResourceSet` for adding resource sources, such as **`StandardRoot`** and **`DirResourceSet`**.

~~~java
import java.io.File;

import org.apache.catalina.Context;
import org.apache.catalina.WebResourceRoot;
import org.apache.catalina.startup.Tomcat;
import org.apache.catalina.webresources.DirResourceSet;
import org.apache.catalina.webresources.StandardRoot;

Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("target/tomcat-work");
tomcat.setPort(8080);

Context context = tomcat.addWebapp(
        "/orders",
        new File("src/main/webapp").getAbsolutePath()
);

WebResourceRoot resources = new StandardRoot(context);

resources.addPreResources(
        new DirResourceSet(
                resources,
                "/WEB-INF/classes",
                new File("target/classes").getAbsolutePath(),
                "/"
        )
);

context.setResources(resources);

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

This example shows how to **expose `target/classes` as webapp resource classes** during development with a layout that is not a complete exploded WAR.

### 7.1. Understanding webAppMount, base, and internalPath

For `DirResourceSet`:

| Component | Meaning in example |
|---|---|
| `webAppMount` | **`/WEB-INF/classes`**: mount point in the webapp namespace |
| `base` | Directory on filesystem, e.g., `target/classes` |
| `internalPath` | **`/`**: starts from the root of that directory |
| `PreResource` | Resource lookup order can be prioritized per resource set type |

Mounting at the wrong path leaves classes/resources sitting on disk yet unreachable by the webapp classloader at the expected location.

### 7.2. PreResource Does Not Turn Every JAR into WEB-INF/lib

Mounting a classes directory to `WEB-INF/classes` does not create a complete `WEB-INF/lib` layout. If the webapp needs JARs, package them in `WEB-INF/lib` or use appropriate resource-set APIs and scan rules.

### 7.3. Never Blindly Use Source Directories as Production docBase

In production containers, the source tree usually does not exist. The `src/main/webapp` path in the example only fits development/test setups with that layout.

An app running from the IDE is not guaranteed to run from an executable JAR or container image. Inspect the real post-build layout.

## 8. Why Can a Class Load Yet Fail Tomcat Auto-Discovery?

There are several distinct mechanisms:

| Mechanism | Primary input | Output |
|---|---|---|
| `ClassLoader.loadClass` | Class name and loader | A `Class` object |
| `JarScanner`/`ContextConfig` | Webapp JARs, permitted classpath, metadata | Candidates for web fragments, SCI, TLD, or annotation processing |
| `ServiceLoader` | `META-INF/services` and loader | Provider implementations of an SPI |
| Servlet annotation processing | `@WebServlet`, `@WebFilter`, `@WebListener`, and Servlet metadata | Component registration |
| JSP TLD scanning | TLD files and supported JAR/resource sources | Usable JSP tag libraries |
| Programmatic registration | `ServletContext` or Tomcat APIs | Directly registered servlet/filter/listener |

A class loading via **`Class.forName`** proves only that the current loader found the class; it does not ensure `ContextConfig`/`JarScanner` inspected that JAR's metadata.

### 8.1. Factors Controlling Discovery

- Context creation method: `addContext` vs. `addWebapp`.
- Whether `WEB-INF/classes` and `WEB-INF/lib` are properly formed.
- Webapp resource hierarchy and parent classloader.
- `JarScanner` options: `scanClassPath`, skip/scan patterns.
- `metadata-complete` and `web.xml` ordering.
- Whether `META-INF/services` remains intact.
- Whether nested JAR URLs are understood by the scanner.
- Whether Tomcat/Servlet API namespaces match.
- Whether a library contains real **implementations** or merely API stubs.

## 9. JarScanner: Discovering JARs and Directories

Tomcat uses **`JarScanner`** to inspect required sources for scan types such as:

- **`PLUGGABILITY`**: `ServletContainerInitializer`, web fragments, and Servlet pluggability rules.
- **`TLD`**: JSP Tag Library Descriptors.
- Processing steps for annotations/container startup per deployment logic.

A common implementation is **`StandardJarScanner`**; the JAR name filter is **`StandardJarScanFilter`**.

~~~mermaid
flowchart TD
    Context["Webapp Context"]
    Scanner["StandardJarScanner"]
    Classes["WEB-INF/classes"]
    Lib["WEB-INF/lib JARs"]
    Parent["Additional classpath locations<br/>if enabled/supported"]
    Plug["PLUGGABILITY processing"]
    TLD["TLD processing"]
    SCI["ServletContainerInitializer"]
    Frags["web-fragment.xml / annotations"]
    JSP["JSP tag libraries"]

    Context --> Scanner
    Scanner --> Classes
    Scanner --> Lib
    Scanner --> Parent
    Scanner --> Plug
    Scanner --> TLD
    Plug --> SCI
    Plug --> Frags
    TLD --> JSP
~~~

The diagram shows the groups of **sources that may be inspected**; exact scanning behavior depends on scan type, Tomcat version, config, and resource layout.

### 9.1. scanClassPath Does Not Solve Everything

Some `JarScanner` configurations allow scanning URLs on the webapp/parent classpath. However:

- URLs must be in a format supported by the scanner.
- JARs skipped by filters may still go unprocessed.
- `metadata-complete`/web fragments ordering can affect discovery.
- Dependencies inside nested archives may not look like regular `file:` JARs.
- Class visibility and registration rules remain two separate steps.

Therefore, enabling `scanClassPath` is not a universal fix for `ClassNotFoundException` or missing `@WebServlet`.

### 9.2. Scanning Has a Cost

At boot, Tomcat must enumerate JARs/resources and potentially read metadata/class entries. With many dependencies and large JARs, startup slows down.

Scan tuning should rely on startup profiling and verified whitelist/skip patterns; never disable all scanning merely to speed up startup.

## 10. What Is ServletContainerInitializer?

**`ServletContainerInitializer` (SCI)** lets a library participate in initializing a web application at container startup. An SCI can register Servlets, Filters, Listeners, or configure the app per the Servlet specification contract.

For Tomcat 10.1+/Jakarta Servlet:

~~~java
package com.example.bootstrap;

import java.util.Set;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;

public final class ExampleInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> discovered,
            ServletContext context) throws ServletException {
        context.log("ExampleInitializer was called");
    }
}
~~~

To be discovered as a service provider, the JAR needs the matching metadata file:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

File contents hold the **fully qualified name** of the implementation:

~~~text
com.example.bootstrap.ExampleInitializer
~~~

### 10.1. Class Present Yet META-INF/services Missing

A shaded JAR may still contain `ExampleInitializer.class` while merging service descriptors incorrectly during the build. Result:

- `Class.forName` finds the implementation.
- Tomcat lacks the proper provider declaration.
- `onStartup` is never called.

Inspect **JAR entries** and how packaging tools merge service files, rather than merely grepping for class names.

### 10.2. SCI Is Not Identical to Every Arbitrary Java ServiceLoader Call

SCI uses Java SPI-style metadata, yet its lifecycle is orchestrated by the **Servlet container** with its own classloader/scan rules. Code calling `ServiceLoader.load(Plugin.class)` directly may use a different loader than SCI scanning.

Sharing the `META-INF/services` convention does not make the two discovery paths behave identically.

## 11. @HandlesTypes and Class Discovery Overhead

An SCI can use **`@HandlesTypes`**:

~~~java
package com.example.bootstrap;

import java.util.Set;
import jakarta.servlet.HandlesTypes;
import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;

@HandlesTypes(MyPlugin.class)
public final class PluginInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> types,
            ServletContext context) throws ServletException {
        if (types == null) {
            return;
        }

        for (Class<?> type : types) {
            context.log("Plugin candidate: " + type.getName());
        }
    }
}
~~~

Here **`MyPlugin`** is an application-defined interface or type. The snippet is illustrative only; it is not a standalone compilable Java file.

### 11.1. @HandlesTypes Is Not an Absolute Classpath Enumeration

The container must inspect classes within scan scope per spec/config, and may hit type-loading/annotation errors if dependencies are missing.

The set passed to `onStartup` may be `null`/empty if no candidates are found. Do not assume every class on the launcher classpath is passed in regardless of packaging.

### 11.2. Scanning Classes Can Slow Startup

An SCI requesting broad annotation/interface matches can force Tomcat to inspect many class definitions. With heavy libraries or huge classpaths, startup time grows.

Do not arbitrarily exclude an SCI's JAR from pluggability scanning to optimize startup, as that can prevent frameworks from initializing.

## 12. @WebServlet, @WebFilter, and @WebListener

Example annotated servlet:

~~~java
package com.example.web;

import java.io.IOException;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet(urlPatterns = "/api/hello")
public class HelloServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.getWriter().write("Hello");
    }
}
~~~

For Tomcat to register `HelloServlet` automatically, the class must reside inside an appropriate deployment scanning scope. Simply because the app's `Main` loader can load `HelloServlet` does not mean every Context will auto-register it.

### 12.1. web.xml Can Affect Annotation Processing

Attributes and elements such as **`metadata-complete`**, **`absolute-ordering`**, and web fragment ordering influence how the container processes annotations, fragments, and SCI discovery.

Example:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0"
         metadata-complete="true">
    <!-- Servlet/filter/listener mappings may be declared here -->
</web-app>
~~~

In a webapp with `metadata-complete="true"`, do not expect Servlet component annotations to be processed as in default mode. Exact scope depends on the Servlet spec and how fragments/SCIs are applied.

### 12.2. Another Strategy: Explicit Registration

For small embedded apps, registering Servlets programmatically is often clearer and avoids scanning every JAR:

~~~java
Tomcat.addServlet(context, "hello", new HelloServlet());
context.addServletMappingDecoded("/api/hello", "hello");
~~~

This registers only the specified component; it does not automatically initialize `ServletContainerInitializer`s or web fragments from other libraries.

**Programmatic registration and discovery are not mutually exclusive**, but you must know which mechanism each library/framework depends on.

## 13. web-fragment.xml and Libraries Participating in Deployment

A web library can package **`META-INF/web-fragment.xml`**, describing part of a Servlet web application configuration. Example fragment:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-fragment
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    version="6.0">
    <name>audit-feature</name>

    <listener>
        <listener-class>
            com.example.audit.AuditStartupListener
        </listener-class>
    </listener>
</web-fragment>
~~~

With Tomcat 10.1/Servlet 6.0, a fragment inside a valid application JAR is typically processed during webapp deployment. Not every JAR on the `Main` classpath automatically becomes a `web-fragment` of the Context.

### 13.1. Fragments and Main web.xml

The main `web.xml` can use **`absolute-ordering`** to select or order fragments. When a webapp restricts which JAR fragments are considered, a library may contain a valid `META-INF/web-fragment.xml` yet go unprocessed due to ordering policy.

Illustrative structural example:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">
    <absolute-ordering>
        <name>audit-feature</name>
        <others/>
    </absolute-ordering>
</web-app>
~~~

Do not assume adding **`others`** is always equivalent to scanning everything as before; consider precedence, excluded fragments, and SCI rules per the Servlet specification.

### 13.2. Duplicate Fragment Names and Mapping Collisions

If two JARs contain fragments with the same name or conflicting servlet/filter mappings, deployment may fail or behave per spec precedence rules.

When startup fails after adding a dependency, inspect:

- Tomcat `ContextConfig`/deployment logs.
- Actual `META-INF/web-fragment.xml` files present.
- `absolute-ordering` and ordering policies.
- Duplicate servlet/filter/listener names.
- Classloading/serialization exceptions from dependency mismatches.

Never suppress failures by disabling all scanning without identifying which mechanisms must remain active.

## 14. JSP, TLD, and JSP Tag Libraries in Embedded Tomcat

Running a **Servlet** successfully does not mean JSPs can compile/render. JSP requires an appropriate **JSP engine** beyond basic HTTP handling.

In common embedded Tomcat setups, JSP support is supplied via an artifact like **`tomcat-embed-jasper`**, matching `tomcat-embed-core`'s version compatibly. If using WebSocket, an artifact like **`tomcat-embed-websocket`** may be needed. Always verify the dependency graph for your chosen Tomcat version.

### 14.1. JSP Taglibs Require TLD Scanning

A tag library JAR can contain:

~~~text
custom-tags.jar
  META-INF/
    mytags.tld
  com/example/tags/FormatPriceTag.class
~~~

When a JSP references a taglib URI/prefix, the container must locate the TLD per JSP resource scanning rules. If the JAR sits properly in `WEB-INF/lib`, the TLD usually falls within supported scan scope. If it sits only on the launcher classpath or inside an unsupported nested JAR, the TLD may not be found.

### 14.2. Distinguishing JSP Errors

| Symptom | Causes to check |
|---|---|
| JSP is not compiled | Missing or uninitialized JSP engine |
| `ClassNotFoundException` for tag handler | Class/JAR not in the right loader |
| Taglib URI not found | TLD scan, jar layout, resource path |
| JSP compile fails with `javax`/`jakarta` error | Incompatible API/JSP tag library version |
| JSP works in IDE yet fails in executable JAR | Nested resource URLs, `docBase`, or packaging |
| Slow startup scanning many JARs | `JarScanner` TLD scope too broad |

Do not randomly pack multiple versions of `servlet-api`/`jsp-api` JARs into the executable artifact. Choose consistent Tomcat/Jakarta artifacts.

### 14.3. Packaging JSPs in the Right Location

In a traditional WAR:

~~~text
webapp/
  views/
    index.jsp
  WEB-INF/
    lib/
      custom-tags.jar
~~~

If JSPs exist only under **`src/main/webapp`** in the source tree yet the production executable JAR excludes that directory, JSPs will return 404 or miss resources.

Inspect the **post-build artifact**, rather than concluding from IDE runs.

## 15. META-INF/resources and Static Resources in JARs

The Servlet specification allows web resources inside library JARs at standard locations, typically:

~~~text
ui-widgets.jar
  META-INF/
    resources/
      widgets/
        widget.css
        widget.js
~~~

When the JAR is recognized as a valid webapp library (e.g., `WEB-INF/lib`), the container can serve those resources under the application's resource namespace.

### 15.1. Static Resource Presence Does Not Mean It Is Served

If the JAR resides only on `Main`'s launch classpath, or a nested-JAR layout is not understood by the web resource provider, the resource may be readable via:

~~~java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

java.net.URL url =
        loader.getResource("META-INF/resources/widgets/widget.css");
~~~

yet remain unreachable at **`/orders/widgets/widget.css`**.

This is the difference between **classpath resource lookup** and **web resource publication**.

### 15.2. Verifying Static Resources Over HTTP

When running embedded Tomcat:

1. Verify the JAR contains the exact `META-INF/resources` path.
2. Verify the JAR sits in the Context's web resources scope or is validly mounted.
3. Verify `DefaultServlet` or appropriate resource handling is active.
4. Send a GET to the URL through the exact Context path.
5. Check status, content type, caching headers, and response body.
6. Check proxy rewrites/`Host` if direct backend calls succeed while public URLs return 404.

Never use `classloader.getResource()` as final proof that a resource is publicly exposed at the expected URL.

## 16. Jakarta vs. javax: Discovery Compatibility Across Libraries

Easily confused contexts:

| Runtime | Servlet API package | SCI service file |
|---|---|---|
| Tomcat 9 / Servlet 4 | `javax.servlet` | `META-INF/services/javax.servlet.ServletContainerInitializer` |
| Tomcat 10.1 / Servlet 6 | `jakarta.servlet` | `META-INF/services/jakarta.servlet.ServletContainerInitializer` |
| Tomcat 11 / Servlet 6.1 | `jakarta.servlet` | `META-INF/services/jakarta.servlet.ServletContainerInitializer` |

Even though Tomcat 10.1 and 11 both use `jakarta.servlet`, specification/API versions still differ. Do not assume sharing a package name guarantees full feature compatibility.

### 16.1. Mismatch Between API and Implementation

Suppose a library compiled for Tomcat 9 ships:

~~~text
META-INF/services/javax.servlet.ServletContainerInitializer
~~~

When the app runs on Tomcat 10.1, the container looks for the Jakarta Servlet mechanism; the old service file is **not** a compatible Jakarta provider declaration. Its implementation will also likely import `javax.servlet`, causing `ClassNotFoundException` or linkage errors.

Upgrade the library to a Jakarta-compatible release or migrate code and metadata properly. Never just rename the service file without recompiling the implementation against the matching API.

### 16.2. Java SE Remains javax

The following remain part of Java SE:

- `javax.sql.DataSource`.
- `javax.naming.InitialContext`.
- `javax.crypto`.
- `javax.net.ssl`.

Do not automatically replace every `javax` prefix with `jakarta` in code when upgrading Tomcat.

### 16.3. Tomcat Does Not Provide Full Jakarta EE

Tomcat is primarily a Servlet container supporting related web specifications. Do not assume a library depending on CDI, JPA, JAX-RS, or full application server services will work automatically merely because embedded Tomcat starts.

Appropriate implementations and bootstrap logic must accompany your chosen frameworks/dependencies.

## 17. Fat JAR: Problems with JAR Merging

Shaded/uber JARs merge class files and resources from multiple dependencies into a single archive. While reducing file count for deployment, they risk:

- **`META-INF/services`** from multiple JARs overwriting rather than merging.
- Duplicate resources losing intended priority order.
- `web-fragment.xml` from multiple libraries colliding in name or failing simple merges.
- TLD/resource URLs changing compared to `WEB-INF/lib`.
- JAR signatures in `META-INF` breaking once contents are modified.
- Package relocations invalidating fully qualified names in descriptors.
- Frameworks expecting lists of distinct JAR resources failing to see the original layout.

### 17.1. Checking Service Files After Shading

For example, two libraries contain:

~~~text
lib-a.jar:
  META-INF/services/com.example.spi.Plugin
  -> com.example.plugins.PluginA

lib-b.jar:
  META-INF/services/com.example.spi.Plugin
  -> com.example.plugins.PluginB
~~~

After shading, the expected service descriptor file may need to list **both** provider names. If only `PluginB` survives, `ServiceLoader` or SPI mechanisms will miss `PluginA`.

### 17.2. Merging META-INF/services Does Not Solve Everything

Build tools can offer transformers/merge utilities. For servlet web-fragments, TLDs, signed JARs, or dynamic classpath scanning, mechanical merging cannot simply be assumed valid.

Verify the artifact and run startup/functional tests matching the exact packaging mode.

### 17.3. Diagnostic Recommendations

When exploded dev layout works yet a shaded JAR fails:

1. Compare classes/resources directories before and after packaging.
2. Verify `META-INF/services` preserves every provider.
3. Verify paths to JARs/TLDs/static resources.
4. Check relocations and duplicate classes.
5. Check the launcher classloader and Context resources.
6. Compare bootstrap logs and SCI discovery.
7. Test the executable artifact independently of the IDE.

## 18. Nested JARs: Different from Regular Classpath JARs

With nested JARs:

~~~text
app.jar
  BOOT-INF/classes/
  BOOT-INF/lib/a.jar
  BOOT-INF/lib/b.jar
~~~

The inner JARs do not necessarily have **`file:/path/a.jar`** URLs. They can be accessed via framework-specific loaders and custom URL schemes/handlers.

### 18.1. Common Mistake

A library writes:

~~~java
java.net.URL resource =
        Thread.currentThread()
              .getContextClassLoader()
              .getResource("META-INF/services/com.example.Plugin");

java.io.File file = new java.io.File(resource.toURI());
~~~

Converting every resource URL into `java.io.File` works for `file:` URLs yet **breaks** on `jar:`, nested URLs, or resources served by custom `ClassLoader`s.

Instead of assuming resources are files, prefer stream APIs:

~~~java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

try (java.io.InputStream input =
        loader.getResourceAsStream("config/default.properties")) {
    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }
    java.util.Properties properties = new java.util.Properties();
    properties.load(input);
}
~~~

Stream-based reading avoids filesystem path assumptions. However, APIs genuinely needing `RandomAccessFile` or container-specific JAR scanning still require compatible resource handlers.

### 18.2. Spring Boot Has Its Own Launcher and Resources

A Spring Boot executable JAR typically uses the Boot loader with its own classloader/resource adapters; servlet components are configured by Spring Boot via factories/initializers and framework rules.

That **does not mean** you can pass `BOOT-INF/lib` directly to bare `Tomcat.addWebapp` as if it were a traditional WAR's `WEB-INF/lib`. Choose packaging/runtime integration matching your framework.

### 18.3. Do Not Rely Solely on java.class.path

Under a custom launcher, reading:

~~~java
System.getProperty("java.class.path")
~~~

may list only the outer executable JAR or launcher entries, omitting all nested dependencies provided to the application by the custom loader.

Inspect the **actual `ClassLoader` and resource URLs**, not just `java.class.path`.

## 19. Managing Embedded Tomcat Dependencies

Artifacts you may encounter in embedded Tomcat configs:

| Purpose | Typical artifact |
|---|---|
| Core Servlet container | `org.apache.tomcat.embed:tomcat-embed-core` |
| JSP compilation/runtime | `org.apache.tomcat.embed:tomcat-embed-jasper` |
| WebSocket support | `org.apache.tomcat.embed:tomcat-embed-websocket` |
| Tomcat EL implementation | `org.apache.tomcat.embed:tomcat-embed-el` when required and available |
| Additional APIs/bundles | Select per Tomcat version and actual features |

Do not add every artifact merely because it exists. Use matching dependency management/BOMs and verify which artifacts load at runtime.

### 19.1. Maven Dependency Snippet

A Maven example illustrating dependency relationships and locking identical versions:

~~~xml
<properties>
    <!-- Replace with an approved and patched Tomcat 10.1.x -->
    <tomcat.version>REPLACE_WITH_APPROVED_PATCH_VERSION</tomcat.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-core</artifactId>
        <version>&#36;{tomcat.version}</version>
    </dependency>

    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-jasper</artifactId>
        <version>&#36;{tomcat.version}</version>
    </dependency>
</dependencies>
~~~

**Note:** in the displayed example, the version uses the XML entity for the dollar sign to avoid doc syntax ambiguity; in a real POM, the property expression must be valid Maven syntax. This snippet requires inserting an approved Tomcat version rather than building verbatim with the placeholder.

When a project uses Spring Boot dependency management, prefer managing Tomcat versions via the tested framework BOM. Do not override one Tomcat artifact while leaving related ones at a different version.

### 19.2. Compile Scope and Runtime Scope Must Align

For an **external Tomcat WAR**, the Servlet API is supplied by the container so compiling with `provided` scope works.

For a **bare embedded executable**, Tomcat runtime libraries must exist on the runtime classpath or be packaged inside the artifact properly. Marking all embedded modules `provided` can leave the executable missing Tomcat classes.

Determine the **deployment target** before choosing dependency scopes.

### 19.3. Avoid Two Different Tomcat Versions in the Same JVM

Never combine:

~~~text
tomcat-embed-core version A
tomcat-embed-jasper version B
tomcat-embed-websocket version C
~~~

and assume internal APIs stay compatible. Pin the full artifact set to a matching version and inspect dependency resolution to eliminate duplicate/transitive conflicts.

## 20. JarScanner Configuration in Embedded Tomcat

Example programmatic `JarScanner` configuration for a Context:

~~~java
import org.apache.catalina.Context;
import org.apache.tomcat.util.scan.StandardJarScanner;

StandardJarScanner scanner = new StandardJarScanner();
scanner.setScanClassPath(true);

context.setJarScanner(scanner);
~~~

This must be set **before the Context starts and deployment scanning occurs**. Changing the scanner after the application has started will not retroactively discover previously skipped SCIs/annotations.

### 20.1. scanClassPath: Balancing Discovery and Startup

Enabling extra classpath scanning increases the number of libraries inspected. For executable apps with many dependencies, startup cost can grow.

If scannable libraries live in standard `WEB-INF/lib`, scanning the entire parent classpath is unnecessary. If a library exists only on the launcher classpath, verify whether it falls within valid scope for the scan type and resource loader.

### 20.2. JarScanFilter Distinguishes Pluggability and TLD

Example:

~~~java
import org.apache.tomcat.util.scan.StandardJarScanFilter;
import org.apache.tomcat.util.scan.StandardJarScanner;

StandardJarScanFilter filter = new StandardJarScanFilter();

// Illustrative pattern only: measure and verify actual JARs.
filter.setTldSkip("some-plain-utility-*.jar");
filter.setPluggabilitySkip("some-plain-utility-*.jar");

StandardJarScanner scanner = new StandardJarScanner();
scanner.setJarScanFilter(filter);
context.setJarScanner(scanner);
~~~

This illustrates **deliberate optimization** for a utility JAR confirmed to contain no needed TLDs, web fragments, or SCIs. Pattern names and matching behavior must be verified per Tomcat version.

### 20.3. TLD Skip Differs from Pluggability Skip

- **`tldSkip`** avoids searching for JSP TLDs in JARs that do not have them.
- **`pluggabilitySkip`** affects Servlet pluggability scanning steps.

A JAR without JSP TLDs can still contain a `ServletContainerInitializer` or `web-fragment`. Do not apply identical skip lists blindly to both categories.

### 20.4. Aggressive Skipping Can Cause Silent Failures

If an SCI-bearing library is skipped, the app may boot without registering framework components. If a tag library is skipped, JSPs can fail taglib compilation. If a web fragment is ignored, critical Filters/Listeners can go missing.

Maintain integration tests confirming expected components are discovered before and after tuning.

## 21. Thread Context ClassLoader and ServiceLoader

Many Java libraries use the **Thread Context ClassLoader (TCCL)** to discover implementations unknown to the API library itself.

~~~java
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();

System.out.println(
        "TCCL = " + String.valueOf(tccl)
);
~~~

On servlet request threads, Tomcat normally sets the TCCL to match the webapp Context. However, an app-spawned thread, an `ExecutorService`, or a thread running prior to Context initialization can have a different TCCL.

### 21.1. ServiceLoader Example

~~~java
import java.util.ServiceLoader;

ServiceLoader<MyPlugin> plugins =
        ServiceLoader.load(MyPlugin.class);

for (MyPlugin plugin : plugins) {
    System.out.println(plugin.getClass().getName());
}
~~~

With this overload, `ServiceLoader` uses the TCCL per API contract. When explicit source control is needed, pass the loader directly:

~~~java
ServiceLoader<MyPlugin> plugins =
        ServiceLoader.load(
                MyPlugin.class,
                MyPlugin.class.getClassLoader()
        );
~~~

**`MyPlugin`** is an application-defined interface. Ensure the provider descriptor and `MyPlugin` type are loaded by compatible classloaders.

### 21.2. Problems When Moving to Background Workers

A job:

~~~java
executor.submit(() -> {
    ServiceLoader<MyPlugin> loader =
            ServiceLoader.load(MyPlugin.class);
    // ...
});
~~~

may inherit the TCCL active when the Executor thread was created, not necessarily the current webapp loader after a redeploy. That causes missing providers or retains references to the old classloader.

Never work around this by storing a webapp `ClassLoader` in a long-lived static/global TCCL; design explicit lifecycles and shut down threads on Context shutdown.

### 21.3. SPI Type Duplicated Across Loaders

If interface `MyPlugin` exists once on the launcher classpath and again in `WEB-INF/lib`, an implementation class cannot be cast to the caller's SPI type despite sharing the exact same class name.

Designate a single owner for SPI API types; avoid loading duplicate interface definitions across parent/child loaders.

## 22. Resource Lookup Is Not a Single API

Three common lookup styles:

~~~java
// Using current class's loader:
java.net.URL a =
        MyService.class.getClassLoader()
        .getResource("config/default.properties");

// Using TCCL:
java.net.URL b =
        Thread.currentThread().getContextClassLoader()
        .getResource("config/default.properties");

// Using Class resource lookup (has relative path rules):
java.net.URL c =
        MyService.class.getResource("/config/default.properties");
~~~

These APIs can return different URLs if `MyService`'s classloader differs from TCCL and multiple resource copies exist.

### 22.1. Class.getResource Has Different Path Rules

- Path starting with **`/`**: resolved from the root of the associated resource namespace.
- Path not starting with **`/`**: resolved relative to the class's package.

A "resource missing" error can simply be a path syntax mistake unrelated to Tomcat scanning.

### 22.2. getResources Can Return Multiple Matches

~~~java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

java.util.Enumeration<java.net.URL> all =
        loader.getResources("META-INF/services/com.example.Plugin");

while (all.hasMoreElements()) {
    System.out.println(all.nextElement());
}
~~~

This is useful for spotting duplicate service descriptors and provider origins. Note that results can be nested URLs; do not assume `java.io.File` can open every returned URL directly.

### 22.3. Tomcat Web Resources Have Their Own API

Web-served resources can be accessed via `ServletContext`:

~~~java
java.net.URL webResource =
        servletContext.getResource("/assets/app.css");

java.io.InputStream input =
        servletContext.getResourceAsStream("/WEB-INF/web.xml");
~~~

This is the **webapp resource namespace**, distinct from classpath resource lookup. The distinction matters greatly when attaching `DirResourceSet`/`JarResourceSet` or packaging an executable JAR.

## 23. Observing Where a Class Actually Loaded From

When suspecting duplicate libraries or the wrong classloader, print the class's defining origin in a controlled way:

~~~java
package com.example.diagnostics;

import java.net.URL;
import java.security.CodeSource;
import java.security.ProtectionDomain;

public final class ClassOrigin {
    private ClassOrigin() { }

    public static void print(String label, Class<?> type) {
        ClassLoader owner = type.getClassLoader();
        ProtectionDomain domain = type.getProtectionDomain();
        CodeSource code = domain == null ? null : domain.getCodeSource();
        URL location = code == null ? null : code.getLocation();

        System.out.println(label + ": " + type.getName());
        System.out.println("  loader=" + owner);
        System.out.println("  location=" + location);
    }
}
~~~

Usage example:

~~~java
ClassOrigin.print("Servlet API", jakarta.servlet.http.HttpServlet.class);
ClassOrigin.print("Application", com.example.orders.OrdersServlet.class);

ClassLoader tccl = Thread.currentThread().getContextClassLoader();
System.out.println("TCCL=" + tccl);
~~~

**`CodeSource` can be `null`** for certain classes/modules or classloaders. Null alone does not prove the class is absent.

### 23.1. Same Class Name Can Have Two Class Objects

~~~java
Class<?> fromLauncher =
        Class.forName("com.example.spi.PluginApi", false,
                      EmbeddedMain.class.getClassLoader());

Class<?> fromWebapp =
        Class.forName("com.example.spi.PluginApi", false,
                      webappClassLoader);

System.out.println(fromLauncher == fromWebapp);
~~~

**`webappClassLoader`** is a placeholder variable representing the loader obtained from an initialized Context. If the comparison returns `false`, the same-named class was defined independently by two loaders. This explains `ClassCastException` and `ServiceLoader` provider type mismatches.

### 23.2. Retrieving the Loader from Context

~~~java
org.apache.catalina.Loader webappLoader = context.getLoader();

if (webappLoader != null) {
    ClassLoader loader = webappLoader.getClassLoader();
    System.out.println("Webapp loader = " + loader);
}
~~~

Before the Context starts and the loader initializes, values may not be populated yet. Inspect at the proper lifecycle stage and always check for null.

### 23.3. Diagnostic Log Security

Class locations/classpaths can reveal internal directory structures or sensitive details. Log only under controlled debug scope, avoiding dumping full system properties and secrets onto public dashboards.

## 24. Distinguishing Classloading and Discovery Failures

| Symptom | Possible cause | Investigation step |
|---|---|---|
| `ClassNotFoundException` | Current loader cannot locate class | Runtime dependencies, loader, resource layout |
| `NoClassDefFoundError` | Missing dependency at link/init or prior class init failed | Cause chain, library versions |
| `NoSuchMethodError` | Runtime API/library differs from compile-time version | `CodeSource`, dependency convergence |
| `ClassCastException` | Distinct class identity due to different loaders | Compare both `Class` objects and loaders |
| `LinkageError` | Incompatible class definitions loaded/linked | Duplicate definitions, dependency graph |
| `ServiceConfigurationError` | Invalid provider, cannot load/instantiate/cast | Service metadata, SPI API loader |
| `@WebServlet` does not appear | No deployment scan/registration | `addContext`/`addWebapp`, `WEB-INF/classes` |
| SCI `onStartup` does not run | Missing service file/wrong namespace/skipped scan | `META-INF/services` and `ContextConfig` logs |
| JSP taglib not found | Missing Jasper/TLD scan/`WEB-INF/lib` | TLD, JSP engine, classpath |
| Static asset HTTP 404 | Resource unpublished or wrong mapping | `META-INF/resources`, Context path |
| Works in IDE, fails as executable | Shaded/nested layout differs | Archive entries and launcher |
| Fails after redeploy | Old loader retained | Threads, `ThreadLocal`, registries, cleanup |

### 24.1. Distinguishing Common Java Errors

`ClassNotFoundException` usually results from reflective loading of a class not found by the requested loader.

`NoClassDefFoundError` can happen because a required dependency is missing or the JVM remembers a previous class initialization failure. `NoSuchMethodError` usually indicates a compile/runtime version mismatch.

Never solve all three by stuffing the same JAR into multiple classpaths; that often creates worse conflicts.

### 24.2. ServiceLoader Errors May Surface During Iteration

`ServiceLoader.load(...)` returns a lazy iterable. Provider loading failures may only appear when iterating/looping, not immediately when `ServiceLoader.load(...)` is called.

When debugging, log the cause chain, provider name, `ClassLoader`, and the classpath entry containing the service descriptor.

### 24.3. Module Access Is Not a Missing JAR

`InaccessibleObjectException` or `IllegalAccessError` can stem from JPMS `exports`/`opens`/reflection rules. `scanClassPath` will not open Java modules or resolve those restrictions.

## 25. Step-by-Step Diagnostic Procedure

### Step 1: Identify the Exact Discovery Type Needed

Are you trying to:

- Load a Java class?
- Discover `@WebServlet`/`@WebFilter`?
- Have an SCI invoke `onStartup`?
- Activate `web-fragment.xml`?
- Locate a JSP TLD?
- Serve static files from `META-INF/resources`?
- Discover a custom `ServiceLoader` provider?

Each has distinct inputs and lifecycles.

### Step 2: Inspect Context Creation

Record:

~~~text
Tomcat.addContext(...) or Tomcat.addWebapp(...)
Actual Context path / docBase
Mounted ResourceSets
Whether WEB-INF/classes / WEB-INF/lib are valid
Whether ContextConfig/JarScanner are active before startup
~~~

### Step 3: Inspect the Final Artifact

Entries to check as applicable:

~~~text
WEB-INF/classes/
WEB-INF/lib/
WEB-INF/web.xml
META-INF/services/
META-INF/web-fragment.xml
META-INF/resources/
META-INF/*.tld
~~~

Not every archive must contain all of these entries.

### Step 4: Check Loaders and Class Origins

Use `ClassOrigin`, TCCL, and `getResources` on service descriptors to distinguish missing classes, duplicate classes, and missing metadata.

### Step 5: Check Scan and Startup Logs

- `JarScanner` `scanClassPath`, `pluggabilitySkip`, `tldSkip`.
- `metadata-complete`/`absolute-ordering` in `web.xml`.
- `javax.servlet` vs. `jakarta.servlet`.
- `ContextConfig`/SCI lifecycle logs.
- JSP/Jasper and `DefaultServlet` if applicable.

### Step 6: Test the Artifact as in Production

Run the WAR/executable JAR via the actual launcher and working directory, then hit HTTP endpoints, confirm SCI events, JSP taglibs, and static assets. Never rely solely on IDE runs.

## 26. Inspecting JAR/WAR Contents with the JDK

The `jar` tool lists archive entries:

~~~bash
jar --list --file target/orders.war
~~~

Or a library JAR:

~~~bash
jar --list --file target/dependency/custom-library.jar
~~~

Check entries:

~~~text
WEB-INF/classes/
WEB-INF/lib/
META-INF/services/
META-INF/resources/
META-INF/web-fragment.xml
META-INF/*.tld
~~~

### 26.1. Nested JARs Must Be Inspected Separately

Listing an outer executable JAR only shows entries like `BOOT-INF/lib/custom-library.jar`; listing the outer archive does not expand contents inside nested JARs.

Inspect the original dependency artifact or use tooling that reads nested entries when verifying `META-INF/services` inside an inner JAR.

### 26.2. Seeing a .class File Does Not Prove the Servlet Is Registered

Having `HelloServlet.class` without deployment scanning or a mapping can still produce HTTP 404. Classpath visibility, discovery, and HTTP mapping must each be verified independently.

### 26.3. Never Patch Archives Directly During an Incident

Save artifact hashes/logs as evidence, reproduce in staging, and fix via the build pipeline. Manually editing running JARs/WARs leaves runtime state hard to audit.

## 27. Packaging Modes Requiring Separate Verification

What matters is not which dependencies Maven/Gradle declare, but **the final artifact and which `ClassLoader` accesses it**.

| Runtime/packaging | Verification focus |
|---|---|
| External Tomcat + WAR | `WEB-INF/classes/lib`, Servlet API `provided`, deployment scanning |
| Bare embedded + exploded directory | `addWebapp`, `docBase`, `ResourceSets`, runtime dependencies |
| Bare embedded + shaded JAR | `META-INF/services` merging, descriptor relocation, resource URLs |
| Spring Boot nested executable | Framework loader, `BOOT-INF/classes/lib`, starter configuration |
| Container image | `WORKDIR`, file permissions, mount paths, image contents |

### 27.1. Pre-Packaging Questions

1. Is the output a WAR, executable JAR, shaded JAR, or exploded directory?
2. Who provides Servlet/Tomcat APIs?
3. Are there two versions of Tomcat internals or `javax`/`jakarta` Servlet APIs?
4. Are JSP/WebSocket/EL dependencies compatible?
5. Are `META-INF/services`/`web-fragment`/TLD preserved intact?
6. Did relocation or filtering strip metadata?
7. Does code rely on resources as `java.io.File`?
8. Is any dependency stuck in `test`/`provided` scope while needed at runtime?
9. Does the launcher provide classpath URLs in a format the scanner supports?

### 27.2. Dependency Convergence

A dependency transitively pulling a different Servlet API or Tomcat internals version causes `NoSuchMethodError` and `ClassCastException`.

Select **one consistent set of runtime dependencies** compatible with your supported Tomcat/JDK/framework. Eliminate duplicates and verify the resolved graph; never fix by copying the same JAR into both launcher and `WEB-INF/lib`.

## 28. Bare Embedded Tomcat vs. Spring Boot

Spring Boot uses Tomcat as its servlet container while adding:

- Embedded web server factory and customizers.
- `ApplicationContext` with auto-configuration.
- `ServletRegistrationBean`/`ServletContextInitializer`.
- Spring-driven component scanning.
- Executable launcher with nested-JAR classpath support.
- Framework health/metrics and shutdown lifecycle.

Bare embedded Tomcat requires the application to coordinate much of that list itself.

### 28.1. Do Not Convert a Boot App with a Single addWebapp Line

A Boot executable JAR can contain:

~~~text
@SpringBootApplication
ServletRegistrationBean
ServletContextInitializer
BOOT-INF/classes/
BOOT-INF/lib/*.jar
~~~

Simply calling **`new Tomcat().addWebapp(...)`** does not start Spring's `ApplicationContext` or register Spring-managed Servlet beans.

### 28.2. Spring Annotations Differ from Servlet Annotations

- `@RestController`/`@Component` are found by **Spring component scanning**.
- `@WebServlet`/`@WebFilter`/`@WebListener` are processed by **Servlet deployment scanning** when configured.
- A `@RestController` does not automatically become a `@WebServlet`.
- Tomcat serves the Spring-registered `DispatcherServlet`, while Spring orchestrates controller discovery.

When a Spring bean is missing, do not assume `StandardJarScanner` is the place to fix it.

### 28.3. Diagnose at the Right Layer

Inspect framework bootstrap/auto-config first for Spring errors. Turn to Tomcat `JarScanner`/SCI/web fragments only when the failure genuinely belongs to Servlet container discovery.

## 29. Startup Performance and Scan Scope

Sources slowing embedded startup:

- JVM classloading/JIT.
- `JarScanner` iterating over many JARs.
- `@HandlesTypes` forcing class inspection.
- JSP TLD scanning.
- Framework component scanning.
- Nested-JAR URL handlers or filesystem I/O.
- DB/JNDI initialization.
- Cache warm-up and migrations.

### 29.1. Breaking Startup into Phases

~~~text
T0 Java main starts
T1 Tomcat instance prepared
T2 Context deployment begins
T3 JarScanner / pluggability processing
T4 Servlet/filter/listener initialization
T5 Application and dependencies ready
T6 HTTP readiness PASS
~~~

These milestones are a proposed measurement structure; not all Tomcat versions log identically.

### 29.2. Optimizing Without Breaking Discovery

1. Measure startup time of the packaged artifact first.
2. Identify JARs needing SCI/TLD/fragments vs. those that do not.
3. Remove unused/duplicate dependencies.
4. Narrow scan filters based on evidence.
5. Never skip libraries supplying security filters or framework initializers.
6. Run integration tests covering startup/endpoints/JSP/SPI.
7. Compare results in a production-like packaged environment.

**Faster startup is not a win if security filters or `ServletInitializer`s stop running.**

## 30. Security and ClassLoader Lifecycle

### 30.1. A Broad Classpath Increases Risk

Unnecessary JARs introduce vulnerabilities, duplicate definitions, unwanted service providers, and extra scan costs. Pin dependencies under control and accept artifacts only from trusted sources.

### 30.2. Never Mount Untrusted JARs into WEB-INF/lib

SCIs or SPI providers can be instantiated/executed at Tomcat startup. Never turn `WEB-INF/lib` or the launcher classpath into a drop zone for untrusted user plugins without a strict trust model and isolation.

### 30.3. Redeploy ClassLoader Leaks

Common sources retaining old classloaders:

- Unshut-down `ExecutorService`, `Timer`, or background threads.
- `ThreadLocal` holding application objects.
- Application-registered JDBC drivers/connection pools.
- Static registries in parent loaders holding listeners/providers.
- Stale TCCL on long-lived threads.
- Caches or observability agents holding `Class` references.

An embedded launcher may outlive individual Contexts; release resources cleanly on stop/redeploy.

### 30.4. Restarts Do Not Fix Configuration Errors

Restarting clears loader state temporarily, yet duplicate APIs and broken packaging remain. Fix root causes at dependency ownership, `ResourceSets`, or bootstrap logic.

## 31. Regression Tests by Discovery Mechanism

| Feature | PASS condition |
|---|---|
| Programmatic Servlet | Servlet mapping/response works |
| Annotation servlet | `@WebServlet` registered when scan is valid |
| SCI | `onStartup` invoked on the expected Context |
| `@HandlesTypes` | Candidate types discovered in scope |
| `web-fragment.xml` | Fragment listeners/filters take effect |
| `ServiceLoader` | All providers present with proper loader |
| JSP/TLD | JSP using taglib renders successfully |
| `META-INF/resources` | HTTP serves static resource cleanly |
| `ClassLoader` resource | `getResource`/`getResources` locate right source |
| `ServletContext` resource | `getResourceAsStream` locates right webapp path |
| Packaged artifact | Launches under production layout/working directory |
| Redeploy | Retains no old loaders or leaked threads |
| Namespace migration | No mixing of `javax.servlet` and `jakarta.servlet` |

### 31.1. Health Checks Are Not Enough

`/health/live` can return 200 even if an SCI never ran, JSP fails to render, or a security filter went unregistered. Each critical mechanism needs its own assertion.

### 31.2. Running from Another Working Directory

If `Main` uses:

~~~java
new java.io.File("src/main/webapp")
~~~

another working directory breaks the relative `docBase`. Run the executable artifact standalone outside the source tree to catch hardcoded paths.

### 31.3. Testing the First Request

A lazily initialized Servlet may fail only upon its first request. After startup, invoke real endpoints/JSPs/assets and check logs.

## 32. Lab A: addContext vs. addWebapp

Goal: understand why `@WebServlet` may go undiscovered in a minimally constructed Context.

### 32.1. Preparation

- An embedded Tomcat project compatible with the Servlet API.
- `HelloServlet` annotated with `@WebServlet("/hello")`.
- `src/main/webapp` directory as `docBase` for testing.
- One `addContext` launcher, one `addWebapp` launcher.
- Do not run both Tomcat instances on the same port simultaneously.

### 32.2. addContext Launcher

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.setBaseDir("target/tomcat-a");

Context context = tomcat.addContext(
        "/demo",
        new java.io.File("src/main/webapp").getAbsolutePath()
);

Tomcat.addServlet(context, "hello", new HelloServlet());
context.addServletMappingDecoded("/hello", "hello");

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

**Expectation:** `GET /demo/hello` succeeds via **programmatic registration**.

If you remove those two registration lines, do not assume `@WebServlet` will be scanned automatically in the minimal Context. Record experimental findings and logs.

### 32.3. addWebapp Launcher

Create a valid exploded webapp:

~~~text
target/demo-webapp/
  WEB-INF/
    classes/
      com/example/web/HelloServlet.class
    web.xml
~~~

Then:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.setBaseDir("target/tomcat-b");

tomcat.addWebapp(
        "/demo",
        new java.io.File("target/demo-webapp").getAbsolutePath()
);

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

**Expectation:** when annotation scanning is enabled and the class sits properly in `WEB-INF/classes`, Tomcat discovers `@WebServlet` and maps `/hello`.

If `web.xml` sets `metadata-complete="true"` or scan rules restrict it, results differ. Record the exact configuration in your report.

### 32.4. Recording Evidence

| Check | `addContext` | `addWebapp` |
|---|---|---|
| Class on launcher classpath | Record | Record |
| Class in `WEB-INF/classes` | Per `ResourceSets` | Standard layout |
| Deployment annotation scanning | Off by default | Per `ContextConfig`/rules |
| Programmatic Servlet | Yes | Optional |
| HTTP `/demo/hello` | Observed | Observed |
| Logs | Context startup | `ContextConfig`/scan + HTTP |

## 33. Lab B: Verifying SCI and ServiceLoader After Packaging

Goal: distinguish a **class-loadable** library from a **discoverable** library.

### 33.1. Create a Library with an SCI

Example JAR:

~~~text
demo-initializer.jar
  com/example/bootstrap/ExampleInitializer.class
  META-INF/services/
    jakarta.servlet.ServletContainerInitializer
~~~

Service descriptor contents:

~~~text
com.example.bootstrap.ExampleInitializer
~~~

The SCI writes a startup marker inside `onStartup` for tests to verify.

### 33.2. Repeat Across Three Packaging Modes

1. Place the JAR in `WEB-INF/lib` of an exploded webapp.
2. Place the JAR only on the launcher classpath, outside `WEB-INF/lib`.
3. Place the JAR inside a shaded/nested executable layout.

In each mode, keep the Context setup consistent where possible and record:

- Can the SCI implementation class be loaded?
- Does the service descriptor exist at the exact path?
- Does `JarScanner` visit that resource source?
- Does the `onStartup` marker appear?
- Is the app Context started/ready?
- What are the actual loader and resource URLs?

### 33.3. Controlled Failure Injection in Staging

**Case 1: drop the service descriptor during packaging.**

The implementation class remains, yet the SCI is undeclared. This demonstrates **missing SPI metadata**, not a missing `.class`.

**Case 2: mismatch the namespace.**

Only `META-INF/services/javax.servlet.ServletContainerInitializer` exists in a Tomcat 10.1 app using Jakarta Servlet. The Jakarta SCI will not be discovered from legacy metadata.

**Case 3: misconfigure `pluggabilitySkip`.**

An SCI-bearing JAR is excluded from scan scope. Startup may show no `ClassNotFoundException`, yet the component remains unregistered.

### 33.4. PASS Criteria

- Identify the exact mechanism that causes the SCI to be found.
- Collect evidence from archive entries, `ClassLoader` URLs, and startup markers.
- Never confuse manual class loading with Servlet container initialization.
- Across packaging changes, pinpoint differences and fixes without unconditionally scanning every library.

## 34. Lab C: JSP, Static Resources, and Nested JARs

### 34.1. Test Dataset

Prepare a webapp containing:

~~~text
WEB-INF/
  classes/
    com/example/web/HelloServlet.class
  lib/
    custom-tags.jar

views/
  catalog.jsp

assets/
  common.css
~~~

`custom-tags.jar` contains `META-INF` with a TLD and tag handler classes; another JAR holds `META-INF/resources/widgets/widget.css` if testing static resource conventions.

### 34.2. Checks

1. Request `/demo/views/catalog.jsp`: does the JSP engine render?
2. JSP imports a taglib URI: does Tomcat locate the TLD?
3. `GET /demo/assets/common.css`: are filesystem web resources served?
4. `GET /demo/widgets/widget.css`: are JAR static resources published?
5. Print `ClassLoader.getResource` for a resource: which loader reads it?
6. Print `ServletContext.getResource` for a web URL: is the resource visible?
7. Package as an executable JAR: do the same results hold?
8. If not, is the cause `docBase`, nested JARs, JSP engine, or `JarScanner` filter?

### 34.3. Interpreting Results via Matrix

| Symptom | Classpath lookup | `ServletContext` lookup | Remediation |
|---|---|---|---|
| Classpath finds CSS, HTTP 404 | Yes | No | Publish via web resource namespace |
| JSP file exists yet returns 500 | Not directly related | Possibly yes | Check Jasper and JSP compile error |
| TLD in JAR yet URI missing | Possibly yes | Depends on layout | Check TLD scanning and `WEB-INF/lib` |
| Resource breaks only in shaded JAR | Possibly yes | Possibly lost | Check merge/resource layout |
| Resource breaks only under Boot nested JAR | Depends on Boot loader | Depends on framework mapping | Use Boot-supported resource handling |

No single `JarScanner` tweak fixes every row in this table.

## 35. Library Integration Selection Matrix

| Requirement | Preferred approach | What to avoid |
|---|---|---|
| Very few Servlets, manual mapping control | `addContext` + programmatic registration | Expecting `@WebServlet` auto-scan unconditionally |
| Standard WAR webapp | `addWebapp` + exploded WAR/`WEB-INF` | Forgetting `docBase` and `WEB-INF/lib` |
| Library supplying SCI | `META-INF/services` + valid scan scope | Checking only `.class` existence |
| Library supplying web fragment | `META-INF/web-fragment.xml` in valid scope | Skipping that JAR from pluggability |
| JSP/taglib | Jasper and TLD resources in proper layout | Adding only `tomcat-embed-core` expecting JSP to run |
| Static assets inside library | `META-INF/resources` as webapp resource | Using `getResource` as HTTP proof |
| Pure Java SPI | `ServiceLoader` with appropriate loader | Duplicating SPI interface in parent/child |
| Spring Boot app | Boot-supported web server bootstrap | Replacing entirely with bare `addWebapp` |
| Executable nested JAR | Matching launcher/resource handlers | Converting every URL to `File` |
| Multi-context isolation | Define webapp `ClassLoader` ownership | Putting every dependency in both parent and webapp |
| Startup optimization | Scan filters based on measurements | Disabling all SCI/TLD processing |
| Hot redeploy | Lifecycle management and thread cleanup | Retaining TCCL/Context references in static caches |

### 35.1. Key Decision Criteria

1. **Application packaging** and launcher type.
2. **Where libraries actually live** at runtime.
3. **Which discovery mechanism** each library relies on.
4. **`ClassLoader` ownership** of APIs and implementations.
5. **Version/spec compatibility**.
6. **Startup/security budgets**.
7. **Level of control permitted** when Context stops/redeploys.

## 36. Production Verification Checklist

- [ ] Distinguished Java launch classpath from webapp resource/classloader scope.
- [ ] Identified exact Tomcat/JDK/Servlet specification versions.
- [ ] No mixing of `javax.servlet` and `jakarta.servlet`.
- [ ] No duplicate Servlet/Tomcat API JARs in `WEB-INF/lib`.
- [ ] Explicitly know whether the Context is built via `addContext` or `addWebapp`.
- [ ] With `addContext`, required Servlets/Filters/Listeners are registered explicitly.
- [ ] With `addWebapp`, `docBase` is a valid directory/WAR layout.
- [ ] `WEB-INF/classes` holds the right classes/resources.
- [ ] `WEB-INF/lib` holds the right webapp libraries and versions.
- [ ] Parent/child `ClassLoader`s have clear dependency ownership.
- [ ] Checked `ClassLoader`, `CodeSource`, and TCCL when classloading conflicts appear.
- [ ] Never infer scan outcomes from `Class.forName` success.
- [ ] SCIs have `META-INF/services` descriptors with the exact namespace.
- [ ] `@HandlesTypes` used only inside valid scan scopes.
- [ ] `web-fragment.xml` and `absolute-ordering` verified.
- [ ] `metadata-complete` does not unintentionally disable needed annotations.
- [ ] TLD scanning works when the app uses JSP/taglibs.
- [ ] Jasper/JSP artifacts match the selected Tomcat version.
- [ ] `META-INF/resources` served at expected URLs via `ServletContext`.
- [ ] `ResourceSet` `webAppMount`/`base`/`internalPath` verified.
- [ ] `scanClassPath` and `JarScanFilter` justified, measured, and tested.
- [ ] No JAR carrying security SCIs/filters/listeners is skipped.
- [ ] Shaded JARs merge `META-INF/services` properly.
- [ ] Nested-JAR resource URLs are not unconditionally coerced to `java.io.File`.
- [ ] Dependency scopes match embedded/external runtime needs.
- [ ] Spring Boot bootstrap is not confused with Servlet auto-discovery.
- [ ] Tests run against the real packaged artifact from an independent working directory.
- [ ] Tested SCI, annotations, JSP/TLD, static resources, and `ServiceLoader`.
- [ ] Startup/scan markers and Context readiness logged.
- [ ] Never log `JSESSIONID`, secrets, or full system properties while debugging.
- [ ] Libraries originate from trusted sources with controlled versions.
- [ ] Executors/`ThreadLocal`/JDBC resources cleaned up on Context stop.
- [ ] Regression tests run after packaging, Tomcat version, or scan filter changes.

## 37. Summary

**Application classpath and library discovery in embedded Tomcat** must be understood as a system of distinct boundaries:

~~~text
JVM launcher classpath
    |
    +-- Tomcat embedded libraries
    |
    +-- Web application Context
          |
          +-- Webapp ClassLoader
          |     +-- WEB-INF/classes
          |     +-- WEB-INF/lib
          |
          +-- WebResourceRoot / ResourceSets
          |
          +-- ContextConfig + JarScanner
                +-- Servlet annotations
                +-- ServletContainerInitializer
                +-- web-fragment.xml
                +-- JSP TLD metadata
~~~

Seven key takeaways:

1. **Class loadable does not equal discoverable.** Tomcat registers components only when the matching deployment/scanning mechanism runs.
2. **`addContext` and `addWebapp` serve different purposes.** Bare programmatic registration does not default to full webapp deployment.
3. **`WEB-INF/classes` and `WEB-INF/lib` are critical boundaries.** A dependency on the `Main` classpath does not automatically become a webapp library.
4. **SCI, web fragments, Servlet annotations, TLDs, and `ServiceLoader` are distinct mechanisms.** Diagnosis must pinpoint the real mechanism involved.
5. **Shaded and nested JARs change resource layouts.** Classpath URLs, metadata merging, and custom launchers can make discovery behave differently than in an IDE.
6. **Optimizing `JarScanner` requires evidence.** Overly broad skip filters can break security, JSP, or framework initialization.
7. **Testing the packaged artifact is the final proof.** Rely on startup logs, `ClassLoader`/resource diagnostics, and HTTP/JSP/SPI integration tests.

A properly configured embedded Tomcat does more than start cleanly: it **loads the right classes from the right places, discovers required libraries, avoids duplicating critical APIs, and preserves consistent behavior between development and packaged production artifacts**.
