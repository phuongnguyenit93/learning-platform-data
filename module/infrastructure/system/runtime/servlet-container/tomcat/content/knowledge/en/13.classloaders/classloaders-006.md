# Class Isolation Across Applications on the Same Tomcat Instance

A single Apache Tomcat instance can deploy multiple Java web applications, such as `orders.war`, `inventory.war`, and `portal.war`, inside the same JVM. Each application typically receives its own **Webapp ClassLoader** to load classes and libraries packaged inside its own WAR. Consequently, two applications can use different library versions and maintain separate `static` state when the corresponding classes are loaded by two distinct classloaders.

However, classloader isolation does not mean the applications run in completely separate processes or security boundaries. They still share the JVM, CPU, heap, certain threads, and Tomcat-level libraries/resources. Understanding this boundary helps prevent dependency conflicts, state leakage between applications, puzzling `ClassCastException` errors, and memory leaks after each reload or redeploy.

## 1. Why does Tomcat need classloader isolation?

Suppose a Tomcat instance serves two Contexts:

```text
http://localhost:8080/orders/     -> orders.war
http://localhost:8080/inventory/  -> inventory.war
```

The `orders` application requires `com.example:rules:1.4`, whereas `inventory` has upgraded to `com.example:rules:2.1`. If all application libraries sat on a single flat classpath, whichever library copy loaded first or appeared earlier on the classpath could force the other application to use the wrong API.

With a separate classloader per web application, Tomcat loads the two library copies into two separate class namespaces:

```text
orders.war
  WEB-INF/classes/             orders classes
  WEB-INF/lib/rules-1.4.jar     orders library

inventory.war
  WEB-INF/classes/             inventory classes
  WEB-INF/lib/rules-2.1.jar     inventory library
```

Both applications still run inside the same JVM. This isolation reduces conflicts among dependencies scoped to individual WARs, but does not automatically isolate them from shared JVM failures, server-level resource exhaustion, or libraries placed in the Common ClassLoader.

## 2. Tomcat's classloader hierarchy diagram

At a high level, standalone Tomcat uses JVM classloaders alongside a Common tier and per-application Webapp tiers:

```mermaid
flowchart TD
    BOOT[Bootstrap ClassLoader / JVM]
    SYS[System ClassLoader]
    COMMON[Common ClassLoader / Tomcat shared libraries]
    APP_A[Webapp ClassLoader: /orders]
    APP_B[Webapp ClassLoader: /inventory]
    APP_C[Webapp ClassLoader: /portal]

    BOOT --> SYS
    SYS --> COMMON
    COMMON --> APP_A
    COMMON --> APP_B
    COMMON --> APP_C
```

The diagram depicts **parent–child relationships and visibility scope**, not a fixed class lookup order for all cases. Tomcat's Webapp ClassLoader has its own delegation rules; lookup order also depends on `delegate`, package names, and container-protected APIs.

| Classloader tier | Primary scope | Examples |
|---|---|---|
| JVM Bootstrap / platform / system | Core Java classes and startup components | `java.lang.String`, Java runtime, Tomcat bootstrap |
| Tomcat Common | Libraries usable by both Tomcat and web applications | Drivers or supporting APIs placed in `CATALINA_BASE/lib`, `CATALINA_HOME/lib` |
| `/orders` Webapp | Classes and JARs packaged privately in `orders.war` | `WEB-INF/classes`, `WEB-INF/lib` of orders |
| `/inventory` Webapp | Classes and JARs private to `inventory.war` | `WEB-INF/classes`, `WEB-INF/lib` of inventory |

Some configurations also include server/shared loaders or classloaders added by embedding tools, frameworks, and agents. When working with embedded Tomcat, the actual structure may differ from standalone Tomcat's `CATALINA_HOME`/`CATALINA_BASE` model.

## 3. Webapp ClassLoader as the boundary of a Context

Each web application is deployed under a Tomcat `Context`. Tomcat typically creates a Webapp ClassLoader for that Context and uses it to load application code in:

- `WEB-INF/classes`: `.class` files, resources, and configuration packaged according to WAR structure.
- `WEB-INF/lib/*.jar`: the application's private libraries.
- Resources accessible to the web application's classloader via Tomcat mechanisms.

Example directory layout after both WARs are deployed:

```text
CATALINA_BASE/webapps/
├── orders/
│   └── WEB-INF/
│       ├── classes/com/example/orders/OrderService.class
│       └── lib/
│           ├── rules-1.4.jar
│           └── jackson-databind-2.x.jar
└── inventory/
    └── WEB-INF/
        ├── classes/com/example/inventory/StockService.class
        └── lib/
            ├── rules-2.1.jar
            └── jackson-databind-2.y.jar
```

`OrderService` loads orders' `rules-1.4` copy. `StockService` loads inventory's `rules-2.1` copy. By default, orders' Webapp ClassLoader does not look up classes in inventory's `WEB-INF/lib`, and vice versa.

This does not prevent two applications from communicating over HTTP, a database, a message broker, or an external service. It only defines **the class and resource loading scope inside the JVM**. Design inter-application communication via explicit contracts instead of relying on accessing Java objects from another Context.

## 4. In Java, class name alone is not enough to identify a type

A core principle of Java class loading: the runtime identity of a class is determined by **the binary class name and the classloader that defined that class**.

Thus, two classes both named `com.example.model.User` remain two distinct types if defined by two independent Webapp ClassLoaders:

```text
(/orders classloader, com.example.model.User)
    !=
(/inventory classloader, com.example.model.User)
```

Consequences:

- `static` fields belong to the `Class` object defined by that classloader.
- The `User` type in Context A does not automatically become the `User` type in Context B even with identical bytecode.
- Passing objects across classloader boundaries without a shared contract can cause `ClassCastException` or `LinkageError`.
- When a Context reloads, a new classloader defines a new class of the same name; objects still retained from the old classloader do not automatically convert to the new copy's type.

Example of a class with `static` state:

```java
package com.example.shared;

public final class SequenceCounter {
    private static int value;

    private SequenceCounter() {
    }

    public static synchronized int next() {
        return ++value;
    }
}
```

If each WAR packages `SequenceCounter.class` in `WEB-INF/classes` or a private JAR and both are loaded by their respective Webapp ClassLoaders, `orders` has its own counter and `inventory` has its own counter. Both can start from `1` without affecting each other.

However, if this class is loaded from the shared Common ClassLoader, the applications share **one** `static` state. The difference lies in which classloader defined the class, not in the package name or the author's intention.

## 5. What is actually isolated?

| Object / resource | Typical scope | Shared by default between two WARs? |
|---|---|---|
| Classes in `WEB-INF/classes` | Single Webapp ClassLoader | No |
| JARs in `WEB-INF/lib` | Single Webapp ClassLoader | No |
| `static` fields of classes loaded by Webapp ClassLoader | Single Context/classloader | No |
| `ServletContext` and its attributes | Single web application | No |
| Application `HttpSession` | Single Context per active Session Manager | Not automatically shared across two Contexts |
| Classes in Common loader | Entire Common scope of the instance | Can be used jointly |
| `static` fields of classes loaded by Common loader | Per class in Common loader | Can be shared |
| JVM heap, GC, and process memory limits | Whole JVM | Yes |
| CPU, OS, network endpoints, file descriptors | Whole process/host per config | Can contend |
| Databases or external services | Per connection config, permissions, and app | Can be shared |

**Classloader isolation is not a security sandbox.** A buggy application can exhaust the heap, spawn too many threads, consume excessive CPU, or affect resources accessible to the JVM service account. If strong isolation of resources, security, or deployment lifecycles is required, run separate instances/processes/containers and enforce permissions at the OS or orchestration platform level.

## 6. Common ClassLoader and shared libraries

Standalone Tomcat typically uses the Common ClassLoader to load libraries residing in paths declared by `common.loader` in `conf/catalina.properties`. Common locations are:

```text
CATALINA_BASE/lib/
CATALINA_HOME/lib/
```

Libraries here can be used by Tomcat and seen by web applications via the classloader hierarchy. This is appropriate for libraries truly belonging to the container, such as a JDBC driver that a Tomcat-level resource factory needs to load at the server tier.

Do not place all application dependencies into `CATALINA_HOME/lib` just to "save JAR disk space." Doing so creates extra coupling:

1. Every application can be affected when a shared library is upgraded.
2. Classes and `static` singletons of shared libraries may be shared across Contexts.
3. Common-level classes cannot assume they can load private classes existing only inside a WAR.
4. Version or API format conflicts can cause errors at Tomcat startup or when an application calls shared classes.
5. Upgrading Common-level libraries usually requires planning an instance restart rather than just redeploying a single WAR.

Examples to avoid:

```text
CATALINA_HOME/lib/
  orders-business.jar       # logic belonging only to /orders
  inventory-business.jar    # logic belonging only to /inventory
  jackson-very-old.jar      # forces every app onto a single shared copy
```

The favorable approach for most applications is packaging business and framework dependencies into each WAR's `WEB-INF/lib`. Place in Common only libraries with a clear operational rationale that have been compatibility-tested across all applications using them.

## 7. Webapp ClassLoader delegation rules

Standard Java classloaders use **parent-first**: before loading a class itself, the loader asks its parent to find it. Tomcat's Webapp ClassLoader defaults to **local-first** for many application classes so WARs can use private dependencies, with exceptions protecting platform classes and container APIs.

High-level lookup order when `delegate="false"` (common default):

1. Prioritize Java platform classes and APIs protected by Tomcat from replacement by WAR copies.
2. Search in the web application's `WEB-INF/classes`.
3. Search in JARs of `WEB-INF/lib`.
4. Search parent loaders according to Tomcat and JVM runtime rules.

With `delegate="true"`, the Webapp ClassLoader generally prioritizes the parent before searching inside the application. Illustrative Context configuration:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

Some versions or configuration examples also express delegation via Webapp Loader attributes; verify the exact syntax for your Tomcat version before applying. Changing delegation can cause the application to pick an unintended JAR and trigger compatibility errors, so do not use it as a blanket fix for all library conflicts.

**Important exception:** Tomcat does not allow an application to arbitrarily replace core Java classes or the Servlet/JSP/EL/WebSocket/Jakarta APIs that the container is responsible for providing. Do not package a copy of `servlet-api.jar` or `jakarta.servlet-api.jar` into `WEB-INF/lib` expecting the WAR to override Tomcat's implementation.

In practice, class/resource lookup order is also influenced by the Java module system, JAR scanning, protected APIs, and custom classloaders. When errors occur, verify where the class is actually loaded from rather than making absolute assumptions from a single configuration line.

## 8. Two WARs using different library versions

For example, `orders.war` needs `library-A:1.x`, while `inventory.war` uses `library-A:2.x` with a different API:

```text
orders.war                    inventory.war
    |                               |
    v                               v
WebappClassLoader Orders      WebappClassLoader Inventory
    |                               |
    +-- library-A-1.x.jar           +-- library-A-2.x.jar
    +-- OrderServlet                +-- InventoryServlet
```

These versions can coexist if the corresponding classes are loaded from each separate WAR and are not constrained to the same version by a Common library or shared API.

Points to check when an application upgrades a library:

- Is the new dependency actually packaged inside the WAR?
- Is there a same-named JAR or overlapping package in `CATALINA_BASE/lib`?
- Do any frameworks use `ServiceLoader` or the thread context classloader to locate providers?
- Does the application pass objects across the classloader boundary to Common-level code?
- Does the change require a different Java or Jakarta Servlet version unsupported by the current Tomcat?

Do not treat having two separate WARs as an absolute guarantee for every library. Libraries using native code, global resources, MBean names, system properties, or thread/context singletons can still collide outside webapp class-loading scope.

## 9. Hands-on: observing classloaders at runtime

You can create a Servlet to print the class name and the classloader defining that class. The example below is for a development environment:

```java
package com.example.diagnostics;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/classloader")
public class ClassLoaderServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");

        ClassLoader appLoader = getClass().getClassLoader();
        ClassLoader threadLoader =
                Thread.currentThread().getContextClassLoader();

        response.getWriter().println("servletClass=" + getClass().getName());
        response.getWriter().println("appLoader=" + appLoader);
        response.getWriter().println("threadContextLoader=" + threadLoader);
        response.getWriter().println("parent=" +
                (appLoader == null ? null : appLoader.getParent()));
    }
}
```

Deploy this Servlet in both WARs and access `/orders/internal/classloader` and `/inventory/internal/classloader` in a test environment. Normally, the two applications print two different Webapp ClassLoaders. `Thread.currentThread().getContextClassLoader()` may match the application loader while Tomcat executes a request, but should not be treated as invariant across callbacks, Executors, or manually spawned threads.

**Do not expose this diagnostic endpoint publicly in production.** Classloader details, classpath paths, and runtime internals can aid attackers. If needed for investigation, restrict access and remove it once finished.

## 10. Verifying whether static state is isolated

Example using `AtomicInteger` to avoid race conditions across concurrent requests:

```java
package com.example.diagnostics;

import java.util.concurrent.atomic.AtomicInteger;

public final class AppCounter {
    private static final AtomicInteger VALUE = new AtomicInteger();

    private AppCounter() {
    }

    public static int incrementAndGet() {
        return VALUE.incrementAndGet();
    }

    public static ClassLoader definingLoader() {
        return AppCounter.class.getClassLoader();
    }
}
```

When each WAR has its own `AppCounter.class` in `WEB-INF/classes`, the counters are independent. If the first call to each application returns `1`, that is consistent with isolation. Also check the actual classloader to verify, as counter values alone are not conclusive proof.

If you move this class into a JAR in the Common loader and ensure no separate copy remains in either WAR, both applications share the same `AppCounter` and counter. This is why shared libraries should not store per-tenant or per-application business state in `static` mutable fields.

A way to inspect where a class was loaded from in a test environment:

```java
Class<?> type = AppCounter.class;
System.out.println("loader=" + type.getClassLoader());
System.out.println("source=" + type.getProtectionDomain()
                                 .getCodeSource());
```

`CodeSource` can be `null` for some classes and security setups, so handle null if embedding this in diagnostic tooling. Do not assume every class exposes a JAR path.

## 11. Why do identical class names still cause `ClassCastException`?

Suppose a Common-level library defines a `Plugin` interface, while an application passes an object created from a class and interface of the same name repackaged inside the WAR. If parent and child loaders define two different copies of `com.example.spi.Plugin`, the runtime treats them as two separate interfaces.

The symptom may look like:

```text
java.lang.ClassCastException:
  com.example.spi.PluginImpl cannot be cast to com.example.spi.Plugin
```

Or more confusingly, the same class name appears on both sides of the cast:

```text
com.example.model.User cannot be cast to com.example.model.User
```

What matters is **which classloader defined each class**. The fix is usually identifying which contract truly needs to be shared in Common, removing duplicate JARs, or using a stable communication API such as JSON/HTTP/messages instead of passing objects across Contexts.

Do not assume classes with the same package name or matching bytecode checksums are compatible when runtime classloaders differ. Source/binary compatibility does not replace JVM type identity.

## 12. Thread Context ClassLoader and SPI-based libraries

Some libraries use the **Thread Context ClassLoader** (TCCL) to load providers instead of relying solely on the calling class's defining classloader. Examples include JNDI providers, SPI, `ServiceLoader`, logging, or frameworks with discovery mechanisms.

The TCCL can be read via:

```java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
```

Tomcat generally sets an appropriate context classloader while executing application code. However, background threads, thread pools, timers, or callbacks created outside a request may hold a different TCCL, or retain the TCCL of an already undeployed application.

If specialized code must change the TCCL, restore the previous value inside `finally`:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(myApplicationLoader);
    // Perform the library call requiring a specific context loader.
} finally {
    thread.setContextClassLoader(previous);
}
```

Changing the TCCL is a technical decision with wide effects on discovery and serialization libraries. Do so only when a library's requirements are verified; never leave a thread pool holding an old TCCL after a task finishes.

## 13. JNDI resources and JDBC drivers across classloader boundaries

A datasource declared in a Tomcat `<Resource>` may be created by a factory or connection pool loaded from Common-level libraries. Conversely, an application may declare private resources or dependencies inside its Context.

Example Tomcat JNDI datasource configuration:

```xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="${DB_USER}"
              password="${DB_PASSWORD}" />
</Context>
```

If the pool/factory runs under a container-level classloader and must load the JDBC driver itself, the driver must reside where that loader can see it under the active configuration. Placing the driver solely in one WAR's `WEB-INF/lib` is not always sufficient for a resource initialized at the Tomcat level.

Applications can look up the datasource via the Java Naming API:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource datasource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Orders");
```

In design, distinguish **where the resource factory is loaded**, **where the driver is loaded**, and **where the application invokes the DataSource interface**. `javax.sql.DataSource` is a standard Java API unaffected by the `javax.servlet` to `jakarta.servlet` package transition.

Some libraries also register JDBC drivers with `DriverManager` or hold threads in pools. On reload/undeploy, applications must close resources they own; Tomcat may emit leak warnings if drivers/threads from a Webapp ClassLoader remain retained.

## 14. Reload and redeploy create a new classloader boundary

When a Context reloads or is redeployed, Tomcat stops the old application lifecycle and normally creates a new Webapp ClassLoader to load application code. The old loader is reclaimed by the garbage collector only if no strong references keep it alive.

```mermaid
flowchart LR
    OLD[Context /orders version A]
    LOADER_OLD[Webapp ClassLoader A]
    NEW[Context /orders version B]
    LOADER_NEW[Webapp ClassLoader B]

    OLD --> LOADER_OLD
    NEW --> LOADER_NEW
```

This explains why:

- `static` singletons in a WAR are normally reinitialized after a reload.
- An object created by the old loader does not automatically become an object of the new classloader.
- Session attributes may require serialization or compatible persistence if preserved across redeploys.
- Threads, callbacks, or classes in shared libraries retaining objects from the old Context can prevent the old loader from being reclaimed.

Session management, clustering, and persistence tools have their own rules; do not guarantee that `HttpSession` will always survive reloads or redeploys. Verify your actual Session Manager and compatibility of serialized objects.

## 15. Why do classloader leaks appear after multiple redeploys?

A typical leak occurs when an object outliving the Context holds references to objects/classes/classloaders of the old application:

```text
Surviving Tomcat worker thread
    -> ThreadLocal value belonging to old WAR
        -> Objects and Classes of old WAR
            -> Old Webapp ClassLoader cannot be GC'd
```

Common reference retainers:

- `ThreadLocal` or logging MDC entries where `remove()` was not called.
- `ExecutorService`, schedulers, `Timer` instances, or private threads not stopped during lifecycle shutdown.
- TCCLs of long-lived threads still pointing to the old Webapp ClassLoader.
- Globally registered JDBC drivers, MBeans, listeners, or callbacks not unregistered.
- `static` caches/collections in Common-level classes holding instances of WAR classes.
- Resources or native libraries not released with proper lifecycle handling.

Tomcat has mechanisms to detect many forms of memory leaks when a web application stops and can log warnings. Some cleanup features depend on version and configuration. Treat warnings as signals to fix application lifecycle code; do not rely on Tomcat to clear every reference on behalf of your code.

Example of proper lifecycle cleanup using a Servlet listener:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public class BackgroundWorkerLifecycle implements ServletContextListener {

    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(2);
        event.getServletContext().setAttribute("workerExecutor", executor);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().removeAttribute("workerExecutor");
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

This is a minimal example. Production must ensure managed tasks stop accepting new work, drain within an appropriate window, and do not abort mid-transaction. If a framework already manages executor/bean lifecycles, prefer the framework's shutdown mechanism.

## 16. Code isolation does not mean configuration or secret isolation

Even though `orders` and `inventory` have separate Webapp ClassLoaders, they can still both read:

- JVM system properties, such as `System.getProperty("app.env")`.
- Environment variables of the Tomcat process.
- Files or directories readable by the Tomcat service account.
- A shared database, message broker, or JNDI Global Resource if configured as shared.
- Classes and singletons loaded by the Common ClassLoader.

Therefore, do not store application-specific secrets inside a Common-level `static` field or a shared-name JVM system property without isolation policies. Instead, provide secrets/resources per Context or via separate per-application configuration sources, enforcing read permissions and access controls at the source system.

If two applications have strongly differing security requirements or trust levels, sharing a JVM is not an appropriate security boundary. Separate Tomcat instances, containers, or hosts according to isolation requirements and threat models.

## 17. Diagnosing classloader and dependency errors

| Symptom | Possible cause | What to check |
|---|---|---|
| `ClassNotFoundException` | Class is outside visible loaders, or JAR is missing | Check WAR `WEB-INF/classes`/`WEB-INF/lib`, Common lib, and active loader |
| `NoClassDefFoundError` | Missing dependency at link/init time or prior class init failed | Read root cause in stack trace and check classpath |
| `NoSuchMethodError` | Class loaded from a different JAR version than compiled against | Verify actual version and code source location |
| `ClassCastException` with same class name | Class defined by different loaders | Print `getClassLoader()` of both types and check duplicate JARs |
| `LinkageError` or loader constraint violation | Two loaders violate type identity constraints across a boundary | Analyze classloader chain, shared APIs, and dependencies |
| App A succeeds calling API while B fails | Two WARs carry different library versions or classloader configs | Compare build dependencies and WAR contents per review process |
| Error occurs only when using JNDI/SPI | Provider/driver is not in a loader visible to the factory, or wrong TCCL | Check factory location, TCCL, and provider JAR |
| Heap grows after every reload | Threads, ThreadLocals, caches, or callbacks retain old classloader | Check Tomcat leak logs, thread dumps, and heap dumps |
| Upgrading one app's library breaks another app | Shared JAR in Common or global state | Check `CATALINA_BASE/lib`, `CATALINA_HOME/lib`, static singletons, and restart scope |

Follow an investigation sequence:

1. Identify the failing Context and WAR version.
2. Capture the first **root cause** of the exception rather than reading only the last line of the stack trace.
3. Inspect which class or interface is loaded by which loader.
4. Check JARs in the WAR and Common-level libraries; determine where the class is actually loaded from.
5. Check for duplicate packages/classes between the WAR and Common.
6. Cross-check `delegate`, Java/Jakarta APIs, and Tomcat/JDK versions.
7. If errors appear after reload, look for references retaining the old loader.
8. After fixing, deploy on staging with both applications running together to verify no cross-impact.

On compatible JDKs, you can use JVM class-loading logs, such as `-Xlog:class+load=info` on modern HotSpot/JDK builds, to observe which classes load. Do not enable overly verbose logging in production without accounting for overhead and log volume. For leaks, use heap dumps and dominator/retained-reference analysis tools to identify objects retaining the Webapp ClassLoader.

## 18. Choosing dependency structure across multiple applications

Easy-to-apply design principles:

| Need | Location or mechanism to consider | Reason |
|---|---|---|
| Business logic belonging to one application | That WAR's `WEB-INF/classes` or `WEB-INF/lib` | Isolates application versions and lifecycle |
| Frameworks like Spring, Jackson, Hibernate per WAR | Each WAR's `WEB-INF/lib` | Lets applications upgrade independently |
| Driver required by a Tomcat-managed global datasource | Common lib per resource factory guidance | Container-level factory needs to see the driver |
| Exchange contracts between two applications | HTTP/REST, messaging, schemas, serialization | Avoids passing live objects across classloaders |
| Tomcat-level operational libraries | Common lib if genuinely used at server level | Managed by ops; broad blast radius requires control |
| State shared across multiple applications | Databases, caches, or external services with access control | Clearer lifecycle and synchronization than shared statics |

When starting a project, treat **each WAR carrying its own dependencies** as the default. Move a JAR to Common only for a clear reason: a container API must load it, a shared resource factory requires it, or an administrative library genuinely belongs to server scope.

## 19. Lab exercise: verifying isolation between two WARs

A small lab can be conducted with standalone Tomcat in a test environment:

1. Create two WARs, `orders.war` and `inventory.war`, each containing an `/internal/classloader` Servlet that prints the classloader name and the result of `AppCounter.incrementAndGet()`.
2. Package the same `AppCounter` source code into each WAR in `WEB-INF/classes` or a private JAR.
3. Deploy both WARs and hit each endpoint multiple times. Verify the two applications report different classloaders and their counters do not affect each other.
4. Update a non-container-API dependency in the orders WAR to a new version. Redeploy orders alone and confirm inventory continues working on the old version.
5. Create a shared class containing no sensitive data in a JAR under Common lib in the lab environment, restart Tomcat, and observe whether both applications see the same classloader and static state for that class.
6. Reload orders; observe the new loader, new static state, and any classloader leak warning logs.
7. Remove diagnostic code, lab resources, and test shared JARs once complete.

Control lab variables: `CATALINA_BASE`, Tomcat/Java versions, JAR placement, and `delegate` mode. Never test swapping Common-level libraries on a production instance serving live user traffic.

## 20. Production checklist

- Each WAR packages its own business dependencies; avoid moving JARs into Common unnecessarily.
- Do not package container-provided `servlet-api`/`jakarta.servlet-api` into WAR runtime libraries.
- Audit duplicate packages/classes between `WEB-INF/lib` and Common lib when linkage errors occur.
- Verify Tomcat, Servlet API (`javax`/`jakarta`), and JDK versions prior to deploy.
- Do not store user, tenant, or business data inside Common-level `static` objects.
- Avoid passing Java objects across Contexts via shared singletons; use explicit communication contracts.
- Identify which classloader loads JDBC drivers, resource factories, SPI providers, and logging frameworks.
- Ensure TCCL is restored after callbacks/tasks and thread pools do not retain old WAR loaders.
- Clean up application-owned threads, executors, ThreadLocals, JDBC drivers, MBeans, and resources when the Context stops.
- Monitor leak warning logs, memory, thread counts, and long-term redeploy behavior.
- When strong security/resource isolation is needed, separate JVMs or containers rather than relying on classloaders.
- Test with at least two co-hosted applications when modifying loader settings or Common-level libraries.

## 21. Self-check questions

1. Why can two WARs on the same Tomcat run two different versions of a Java library?
2. What determines the runtime identity of a class in the JVM besides the class name?
3. Is a `static` field in a `WEB-INF/lib` class shared by default with another WAR? When does that answer change?
4. Distinguish `CATALINA_BASE/lib`/`CATALINA_HOME/lib` from `WEB-INF/lib`.
5. Why shouldn't a business library with mutable state be placed in the Common loader?
6. How does `delegate="true"` alter class lookup behavior? Should it be enabled to fix all dependency errors?
7. Why can `ClassCastException` display the same class name on both sides?
8. A global datasource factory needs a JDBC driver, yet only an application has the JAR in `WEB-INF/lib`. Which classloaders should be inspected?
9. Why can a thread or ThreadLocal keep an old classloader alive after a WAR has been undeployed?
10. If two applications require strong security and resource separation, is a Webapp ClassLoader sufficient?

## 22. Conclusion

Tomcat isolates each application's classes and libraries using a dedicated Webapp ClassLoader per Context. As a result, WARs can carry different dependency versions and separate `static` state when classes are defined by their respective loaders. That boundary does not cover the JVM, operating system resources, or classes and singletons loaded from the Common loader. Effective operations require placing dependencies in the right scope, understanding delegation rules and class identity, avoiding sharing objects across distinct loaders, and cleaning up all threads and references on reload or redeploy. For strong isolation requirements, separate processes/containers rather than relying solely on classloaders.
