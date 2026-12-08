# Context ClassLoader and Libraries Discovering Implementations Dynamically

In Apache Tomcat, libraries can reside in the container's classloader or inside individual web applications. When a shared framework needs to discover implementations provided by a specific WAR, the framework's own classloader may be unable to locate classes residing inside the WAR. The **Thread Context ClassLoader (TCCL)** and the **Service Provider Interface (SPI)** mechanism—commonly via Java ServiceLoader—solve this problem.

This lesson focuses on how Tomcat sets the TCCL for application code, how libraries locate providers via META-INF/services, the difference between defining loader and context loader, errors when placing APIs/implementations in the wrong tier, and thread pool and redeploy considerations in production.

## 1. Why do libraries need to discover implementations dynamically?

A framework may know only an interface without knowing concrete implementation class names ahead of time. For instance, ReportExporter is a report-export contract, while each WAR can provide CsvExporter, JsonExporter, or another implementation. The framework invokes SPI to discover providers rather than hardcoding each class.

Similar cases:

- Java ServiceLoader locating interface implementations.
- JDBC discovering drivers automatically via service providers.
- XML/JAXP libraries locating parser or transformer implementations.
- SLF4J 2.x locating logging providers.
- Frameworks discovering codecs, plugins, formatters, or adapters via SPI or custom scanning.

Tomcat's challenge is that each WAR has its own classloader. A library in the Common loader cannot automatically see implementations inside a child WAR's classloader.

## 2. Relevant classloaders in Tomcat

```mermaid
flowchart TB
    PLATFORM["Bootstrap / Java platform"]
    SYSTEM["System loader<br/>Tomcat bootstrap"]
    COMMON["Common loader<br/>CATALINA_BASE/lib and CATALINA_HOME/lib"]
    WEB_A["Webapp loader /orders<br/>WEB-INF/classes, WEB-INF/lib"]
    WEB_B["Webapp loader /reports<br/>WEB-INF/classes, WEB-INF/lib"]
    PLATFORM --> SYSTEM --> COMMON
    COMMON --> WEB_A
    COMMON --> WEB_B
```

- **Bootstrap** loads Java platform classes.
- **System** serves the process startup classpath.
- **Common** loads container libraries and shared libraries per configuration.
- **Webapp** loads code and private dependencies of a single web application.
- **Server** and **Shared** can be additionally configured to separate internal server libraries from libraries shared only among web applications.

Parent–child relationships allow a webapp to use APIs visible from parent loaders. However, a parent loader does not automatically search inside every child loader. That is why a framework in Common cannot rely solely on its own loader to discover providers in WEB-INF/lib.

## 3. How does Defining ClassLoader differ from Thread Context ClassLoader?

A Java class is identified by the JVM using its binary name and **defining ClassLoader**. The TCCL is a loader reference stored on a Thread, used when code explicitly needs to locate classes or resources according to the execution context.

Example:

```java
ClassLoader definingLoader = MyFramework.class.getClassLoader();
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();

System.out.println("Defining loader: " + definingLoader);
System.out.println("TCCL: " + contextLoader);
```

The two values can differ: MyFramework was defined by the Common loader, while the thread calling it to serve an /orders request has its TCCL pointing to the /orders Webapp loader.

| Concept | Function |
|---|---|
| Defining loader | Determines class identity together with the class name |
| Parent/child delegation | Determines where a loader searches for classes/resources |
| TCCL | Per-thread loader that libraries may use during discovery |
| ServiceLoader | Java mechanism using the chosen loader to locate service descriptors and providers |

**Changing the TCCL does not change the defining loader of an already-loaded class.** The TCCL only affects code that explicitly performs lookups with that loader, such as Java ServiceLoader.

## 4. Tomcat sets the TCCL to the web application context

During callbacks and dispatches performed by Tomcat for a web application, Tomcat normally sets an appropriate TCCL so application code can locate classes and resources of the WAR. Once processing completes, the container manages restoring thread context.

```mermaid
sequenceDiagram
    participant T as Tomcat worker
    participant W as Webapp /orders
    participant F as Framework
    participant P as SPI Provider
    T->>T: Save previous context
    T->>T: Set TCCL = /orders loader
    T->>W: Invoke Servlet / Filter
    W->>F: Request exporter
    F->>P: ServiceLoader uses TCCL
    P-->>F: Implementation in WAR
    F-->>W: Result
    W-->>T: Finish dispatch
    T->>T: Restore context
```

Do not assume every thread in the process carries the same TCCL. Threads used by Tomcat to invoke Servlets, background threads created by the application, framework thread pools, and container-shared threads can all carry different TCCLs.

With Servlet async, calling startAsync() does not automatically endow an arbitrary thread with full webapp context. When work is handed off to a custom executor, verify the context on the thread performing discovery.

## 5. Java SPI and META-INF/services layout

Java ServiceLoader supports the convention of placing a provider declaration file at:

```text
META-INF/services/<fully-qualified-interface-name>
```

For example, if the interface is named com.example.spi.ReportExporter, the exact path is:

```text
META-INF/services/com.example.spi.ReportExporter
```

The file content is a list of fully qualified provider class names:

```text
com.example.export.csv.CsvReportExporter
com.example.export.json.JsonReportExporter
```

One service descriptor can declare multiple providers; multiple JARs can also provide descriptors for the same interface. ServiceLoader reads the descriptors, loads the provider classes, and instantiates providers during iteration.

Distinguish standard SPI from frameworks that scan annotations or the classpath themselves. Not every library claiming "automatic plugin discovery" uses Java ServiceLoader.

## 6. Lab exercise: defining a service interface and provider

Suppose the application runs on Tomcat 10.1 using the Jakarta Servlet API. We create a ReportExporter interface along with a sample provider.

File src/main/java/com/example/spi/ReportExporter.java:

```java
package com.example.spi;

public interface ReportExporter {
    String id();
    String renderSample();
}
```

File src/main/java/com/example/export/csv/CsvReportExporter.java:

```java
package com.example.export.csv;

import com.example.spi.ReportExporter;

public final class CsvReportExporter implements ReportExporter {
    public CsvReportExporter() {
    }

    @Override
    public String id() {
        return "csv";
    }

    @Override
    public String renderSample() {
        return "metric,value\nrequests,42\n";
    }
}
```

Create file src/main/resources/META-INF/services/com.example.spi.ReportExporter:

```text
com.example.export.csv.CsvReportExporter
```

The descriptor filename must be the fully qualified name of the **service interface**, while the lines inside must be fully qualified names of **provider implementations**. Misspelling a package, adding a `.txt` extension, or placing the file in the wrong directory will cause discovery to fail.

## 7. Calling ServiceLoader from a Servlet

Example Servlet declaring a test endpoint:

```java
package com.example.web;

import com.example.spi.ReportExporter;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.ServiceLoader;

@WebServlet("/exporters")
public class ExporterServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        response.setContentType("text/plain; charset=UTF-8");

        ServiceLoader<ReportExporter> loader =
                ServiceLoader.load(ReportExporter.class);

        boolean found = false;
        for (ReportExporter exporter : loader) {
            found = true;
            response.getWriter().println("Provider: " + exporter.id());
            response.getWriter().print(exporter.renderSample());
        }

        if (!found) {
            response.getWriter().println("No ReportExporter provider");
        }
    }
}
```

When accessing /exporters, sample output:

```text
Provider: csv
metric,value
requests,42
```

During requests dispatched normally by Tomcat, the TCCL can see code and service descriptors inside the web application. Thus ServiceLoader locates CsvReportExporter without the Servlet having to call `new CsvReportExporter()` directly.

This fixed example is for learning discovery; real export applications must handle encoding, authorization, size limits, and user data properly.

## 8. WAR structure and where to place service descriptors

If sources and resources belong to the application, the WAR typically contains:

```text
reports.war
└── WEB-INF/
    ├── classes/
    │   ├── com/example/spi/ReportExporter.class
    │   ├── com/example/export/csv/CsvReportExporter.class
    │   ├── com/example/web/ExporterServlet.class
    │   └── META-INF/services/
    │       └── com.example.spi.ReportExporter
    └── lib/
        └── application-dependency.jar
```

If the provider is distributed in a separate JAR, the implementation class and descriptor must live in that JAR, for example:

```text
report-csv-provider.jar
├── com/example/export/csv/CsvReportExporter.class
└── META-INF/services/com.example.spi.ReportExporter
```

Inspect the packaged artifacts:

```bash
jar tf target/reports.war
jar tf path/to/report-csv-provider.jar
```

Having only the provider class without a descriptor means Java ServiceLoader will not discover the provider via SPI conventions. Having a descriptor while missing the class or required dependencies causes failures when iterating providers.

## 9. Framework in Common and implementation in WEB-INF/lib

A useful setup:

- Common loader: ReportExporter interface and the SPI-consuming framework.
- /orders: CsvReportExporter implementation in WEB-INF/lib.
- /reports: JsonReportExporter implementation in WEB-INF/lib.

Because the framework in Common cannot directly access child classes, it must use a loader matching the calling application, typically the TCCL. When handling a request for /orders, TCCL points to /orders' loader; when handling /reports, TCCL points to /reports' loader.

```mermaid
flowchart TD
    API["Common: ReportExporter + Framework"]
    A["/orders: CsvReportExporter"]
    B["/reports: JsonReportExporter"]
    T_A["Request /orders<br/>TCCL = loader A"]
    T_B["Request /reports<br/>TCCL = loader B"]
    API --> A
    API --> B
    T_A -->|"Discovery"| A
    T_B -->|"Discovery"| B
```

**Crucial requirement:** Both provider and framework must see the exact same interface definition. If one copy of the interface is packaged in Common and another in the WAR, the two same-named classes will have different defining loaders. The provider will then fail to be recognized as a subtype of the interface used by the framework.

If both API and implementation are used solely inside one WAR, keep both inside the WAR. You do not have to move the API to Common just to use ServiceLoader.

## 10. Which classloader does ServiceLoader pick?

| API | Selection rule |
|---|---|
| ServiceLoader.load(Service.class) | Uses the current thread's TCCL |
| ServiceLoader.load(Service.class, loader) | Uses the explicitly passed loader |
| Service.class.getClassLoader() | Gets the defining loader of the interface |
| SomeClass.class.getClassLoader() | Gets the defining loader of the specific class |
| Thread.currentThread().getContextClassLoader() | Gets the current TCCL |
| Class.forName(name) | Usually uses the caller class's defining loader; does not automatically use TCCL |

Example passing the loader explicitly:

```java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

ServiceLoader<ReportExporter> providers =
        ServiceLoader.load(ReportExporter.class, loader);
```

ServiceLoader does not automatically scan every web application in the JVM. It searches within the chosen loader and any classes/resources visible to that loader. A library in Common using `Class.forName` with its own loader may fail to load WAR-private providers.

## 11. Validity rules for providers and descriptors

For traditional classpath JARs:

- Descriptor name is exact and case-sensitive.
- File sits under META-INF/services at the classpath root.
- Each line holds a fully qualified provider class name; blank lines and `#` comments are supported.
- The provider must be loadable by the selected loader.
- The provider must be compatible with the service interface used by the caller.
- The provider must be instantiable under Java SPI rules, typically via a public no-arg constructor in the classpath model.
- The provider's dependencies must also be visible.

Example descriptor with comments:

```text
# Application-implemented exporters
com.example.export.csv.CsvReportExporter
com.example.export.json.JsonReportExporter
```

When building uber JARs or shaded JARs, two descriptors with the same name can overwrite each other. Use an appropriate service-descriptor merge configuration and inspect the final artifact itself rather than relying only on the dependency tree.

## 12. Discovery, lazy initialization, and ServiceConfigurationError

Calling `ServiceLoader.load()` typically creates a loader object; actual discovery and provider instantiation occur as the application iterates over elements.

```java
ServiceLoader<ReportExporter> providers =
        ServiceLoader.load(ReportExporter.class);

for (ReportExporter exporter : providers) {
    System.out.println(exporter.id());
}
```

Errors can surface only during iteration, such as:

- Provider class does not exist.
- One of the provider's dependencies is missing.
- Provider does not implement the exact interface identity.
- Provider constructor or initialization fails.
- Service descriptor has invalid content or format.

Java typically throws `ServiceConfigurationError` at the SPI layer; read the deeper cause, including `ClassNotFoundException`, `NoClassDefFoundError`, and initialization errors.

A ServiceLoader instance can cache discovered providers. `reload()` clears that instance's discovery cache, but **does not replace bytecode in the current classloader**. Updating a JAR in a WAR requires a proper redeploy; changing a Common library usually requires restarting the Tomcat instance.

## 13. Multiple implementations: choose explicitly, not by order

A service interface can have multiple providers. Do not pick the first provider and assume the classpath is always ordered identically.

Example selecting by ID:

```java
ReportExporter selected = null;

for (ReportExporter exporter :
        ServiceLoader.load(ReportExporter.class)) {
    if ("csv".equals(exporter.id())) {
        selected = exporter;
        break;
    }
}

if (selected == null) {
    throw new IllegalStateException(
            "CSV exporter is unavailable");
}
```

Define a policy when multiple providers share the same ID: treat it as a configuration error or establish a documented precedence rule. Load provider JARs only from trusted sources, because provider constructors and methods execute code inside the application process.

## 14. JDBC, JAXP, SLF4J, and real-world examples

| Component | Related mechanism | What to watch out for |
|---|---|---|
| JDBC driver | Java SPI with java.sql.Driver | Who owns the connection pool, and which loader loads the driver |
| Tomcat-created JNDI DataSource | Factory/container loader | Driver generally must reside in a loader visible to the container's factory |
| JAXP XML | Provider discovery for parsers/transformers | Properties, classpath, and TCCL can affect selection |
| SLF4J 2.x | SPI locating logging providers | Avoid duplicate providers; pick compatible versions |
| Framework plugins | ServiceLoader or custom registry/scanning | Verify which loader the library actually selects |

JDBC example: if the application creates HikariCP itself and the driver sits in WEB-INF/lib, the Webapp loader can load them. However, if Tomcat creates a JNDI DataSource, the pool factory usually lives on the container side and the driver usually belongs in CATALINA_BASE/lib or the matching classloader area.

Do not force every driver into the WAR or into Common under a single blanket rule. Check who initializes the pool. The `java.sql` and `javax.sql` packages belong to Java SE; they do not change to `jakarta.sql` when upgrading from Tomcat 9 to 10+.

## 15. TCCL with executors, schedulers, and Servlet async

The TCCL is bound to a thread, not directly to an HTTP request or `CompletableFuture`. When a task runs in a custom executor, the worker's TCCL depends on thread origin and `ThreadFactory`.

Practical check:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

executor.submit(() -> {
    ClassLoader tccl =
            Thread.currentThread().getContextClassLoader();
    System.out.println("Worker TCCL: " + tccl);
});
```

A thread created while the TCCL points to a Webapp loader can inherit that reference and hold it long after the request ends. If the executor is not shut down on undeploy, the old classloader can be retained in memory.

If a task truly needs the caller thread's TCCL, set and restore it at the task boundary:

```java
ClassLoader callerLoader =
        Thread.currentThread().getContextClassLoader();

executor.submit(() -> {
    Thread worker = Thread.currentThread();
    ClassLoader previous = worker.getContextClassLoader();

    try {
        worker.setContextClassLoader(callerLoader);
        for (ReportExporter exporter :
                ServiceLoader.load(ReportExporter.class)) {
            System.out.println(exporter.id());
        }
    } finally {
        worker.setContextClassLoader(previous);
    }
});
```

This pattern must be paired with executor lifecycle management, timeouts, cancellation, and error handling. Restoring in `finally` is necessary yet insufficient if long-lived queues or callbacks still retain references to WAR classes.

With Servlet async, `startAsync()` lets a request outlive the initial dispatch. It does not guarantee every custom executor has the right classloader context.

## 16. Safely changing TCCL

Minimal pattern:

```java
Thread thread = Thread.currentThread();
ClassLoader original = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(desiredLoader);
    // Call library needing implementation discovery.
} finally {
    thread.setContextClassLoader(original);
}
```

Rules to apply:

1. Change the TCCL only when there is a clear requirement.
2. Save the old loader before changing it.
3. Always restore in `finally`, even if the provider throws an exception.
4. Never store a Webapp loader in a global static registry in Common.
5. Never let tasks or threads outlive the Context lifecycle if they hold a WAR loader.
6. Prefer overloads accepting an explicit loader if the API supports them and passing the loader is clearer.
7. Never treat TCCL as a security sandbox or access-control mechanism.

Some frameworks set the TCCL themselves when invoking application code. Modifying it manually without understanding the framework's lifecycle can make other callbacks execute with the wrong context.

## 17. Diagnosing provider discovery on Tomcat

When ServiceLoader fails to find a provider, check in order: descriptor, TCCL, provider class, and class identity.

Example printing interface loader and TCCL:

```java
Class<?> service = ReportExporter.class;
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();

System.out.println(
        "Service loader: " + service.getClassLoader());
System.out.println("TCCL: " + tccl);

String descriptor =
        "META-INF/services/" + service.getName();

if (tccl != null) {
    Enumeration<URL> urls = tccl.getResources(descriptor);
    while (urls.hasMoreElements()) {
        System.out.println("Descriptor: " + urls.nextElement());
    }
}
```

If the descriptor is present, check the provider:

```java
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();

Class<?> provider = Class.forName(
        "com.example.export.csv.CsvReportExporter",
        false,
        tccl);

System.out.println("Provider loader: " +
        provider.getClassLoader());

System.out.println("Assignable: " +
        ReportExporter.class.isAssignableFrom(provider));
```

If assignable is false, either the interface was loaded by two different classloaders or the provider does not actually implement the interface. Print each class's `CodeSource` when needed to identify actual JARs, and compare against the WAR and Common libraries. Never write secrets or request data into diagnostic logs.

## 18. Symptom-based troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| No providers found | Missing descriptor, wrong path, or TCCL cannot see JAR | `jar tf` and `getResources()` |
| ServiceConfigurationError: Provider not found | Wrong FQCN or missing provider JAR | Descriptor contents and `Class.forName` |
| Provider not a subtype | Two service interface copies have different defining loaders | `isAssignableFrom` and `getClassLoader` |
| Provider constructor failed | Missing dependency or initialization exception | Stack trace and `Caused by` |
| HTTP request sees provider, scheduled job does not | TCCL differs between the two threads | Print TCCL at both entry points |
| Only one provider remains after shading | Descriptors overwrote each other | Check final JAR and merge configuration |
| Chosen provider changes unexpectedly | Application relied on discovery order | Select explicitly by ID/configuration |
| JDBC JNDI Resource cannot find driver | Driver only in WAR, factory in Common | Verify Resource factory's loader |
| Memory grows after each redeploy | Threads, caches, or providers retain old Webapp loader | Thread dump, heap dump, TCCL, and cleanup |

Read the root `Caused by` lines, verify the service interface, provider FQCN, and actual loader. Do not rely solely on the outer Servlet initialization error message.

## 19. Redeploy and classloader leak risks

When Tomcat undeploys an application, the old Webapp ClassLoader is reclaimed only when no live references remain to it or to classes/objects it defined.

Common leak sources:

- Unshut-down executors and schedulers.
- Thread pools still holding the old Context's TCCL.
- ThreadLocals on shared workers holding objects from the WAR.
- ServiceLoader or provider instances cached in a Common singleton.
- Static registries/caches in shared libraries holding WAR callbacks.
- Uncleaned JDBC drivers, logging providers, listeners, or application resources.

In particular, if a library in Common caches a ServiceLoader that used a WAR's TCCL, that cache can retain provider instances and the WAR's classloader after undeploy.

When the Context stops, close executors, connection pools, and HTTP clients; unregister application-owned listeners, callbacks, and driver registrations; clear appropriate ThreadLocal data; and release caches/references to providers. `ServiceLoader.reload()` only refreshes a single instance's cache—it does not stop threads or clear global references.

## 20. Lab exercise and production checklist

A safe practice lab on Tomcat staging:

1. Deploy a WAR containing ReportExporter, CsvReportExporter, and the service descriptor.
2. Call /exporters and confirm the provider is discovered.
3. Print the defining loaders of the interface/provider and the request thread's TCCL.
4. Call ServiceLoader inside a custom executor; compare the TCCL and discovery output.
5. Test with a loader that cannot see the provider, then switch to an appropriate loader.
6. Remove the descriptor in a test build; observe discovery finding no providers.
7. Add a second provider and confirm the application selects by ID rather than first position.
8. Redeploy multiple times and inspect threads/executors and classloader counts.

Pre-production checklist:

- [ ] Determine whether the interface belongs to the Common or Webapp loader.
- [ ] Provider class and META-INF/services are placed properly in the artifact.
- [ ] Verify descriptors after building, especially when shading.
- [ ] Use TCCL or an explicit loader matching the application scope.
- [ ] Do not duplicate the service interface in Common and the WAR when both sides need the same class identity.
- [ ] Do not rely on ServiceLoader order when choosing providers.
- [ ] Handle missing, duplicate, or failing-initialization providers.
- [ ] Check TCCL on thread pools, schedulers, and async tasks.
- [ ] Always restore changed TCCL inside `finally`.
- [ ] Shut down executors, close pools, and clear caches when the Context stops.
- [ ] Avoid caching WAR providers inside long-lived singletons in Common.
- [ ] Distinguish Tomcat-managed JDBC pools from application-managed pools.
- [ ] Test redeploys and monitor for classloader leaks.
- [ ] Keep Tomcat-provided Servlet APIs and match the javax/jakarta namespace to the target version.

**TCCL lets shared libraries discover implementations within web application scope without altering class identity.** When combined with proper loaders, service descriptors, provider initialization rules, and Tomcat-lifecycle cleanup, applications can be extended via SPI while preserving isolation and stable redeploys.
