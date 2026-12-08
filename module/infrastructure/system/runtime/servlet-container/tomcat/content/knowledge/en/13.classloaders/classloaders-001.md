# JVM and Tomcat Classloader Hierarchy

A classloader is the mechanism the JVM uses to load Java class definitions when a program needs to use them. In a simple Java application, the classpath and the system classloader are usually sufficient to explain how classes are found. When running web applications on Apache Tomcat, the model is more complex: Tomcat has classloaders dedicated to the container itself, while each web application typically has its own classloader.

The classloader hierarchy determines which classes can see which other classes, which libraries are shared across applications, which dependency version takes precedence, and what happens when an application is redeployed. Understanding this hierarchy properly helps resolve errors such as ClassNotFoundException, NoClassDefFoundError, ClassCastException, NoSuchMethodError, and classloader leaks.

## 1. What problem does a classloader solve?

The JVM does not necessarily load all classes right at startup. When bytecode references a type that has not yet been loaded, the JVM asks a classloader to locate the bytecode, define the class, and return the corresponding Class object.

A classloader is typically responsible for:

- Finding bytecode from directories, JARs, modules, or other sources.
- Defining the class in the JVM using its binary name and bytecode.
- Applying delegation rules to decide whether to ask the parent loader or look up the class itself.
- Loading accompanying resources via the resource lookup mechanism.
- Determining class visibility for components running in the application.

For example, when code references `java.util.ArrayList` in the `java.base` module, the JVM usually uses the Bootstrap ClassLoader to find the class. When code references `com.example.orders.OrderService`, the application's classloader needs to locate the class in the classes directory or JAR containing the application.

### A class is its class name plus its defining classloader

An important point about the JVM is that the runtime identity of a class is not based solely on its fully qualified name. You can think of it as:

~~~text
Runtime type identity = binary class name + defining classloader
~~~

If two independent classloaders both define the class com.example.shared.Message, the JVM treats them as two distinct types even though the class name and bytecode are identical. Therefore, an object created by loader A cannot necessarily be cast to the same class name defined by loader B.

This explains some puzzling errors in server applications: two libraries share the same class name but come from different classloaders, leading to a ClassCastException or type compatibility errors across module boundaries.

## 2. Standard JVM classloader hierarchy

On modern JVMs, you will encounter the following three foundational loaders:

| Classloader | Role |
|---|---|
| Bootstrap ClassLoader | Loads the core classes of the Java runtime |
| Platform ClassLoader | Loads the JDK platform classes |
| Application/System ClassLoader | Loads classes from the application classpath and application paths |

High-level relationship:

~~~text
Bootstrap ClassLoader
        |
        v
Platform ClassLoader
        |
        v
Application / System ClassLoader
        |
        v
Classloaders created by applications or frameworks
~~~

The Bootstrap ClassLoader is implemented at the JVM level. When calling Class.getClassLoader() for certain classes loaded by the bootstrap loader, the result may be null; this does not mean the class has no classloader, but rather indicates that this loader is not represented as a regular Java ClassLoader object.

The Platform ClassLoader replaces the Extension ClassLoader concept from older Java versions. Libraries previously installed in the extension directory are no longer loaded via the extension loader mechanism in modern Java.

The Application ClassLoader is usually the default loader for classes on the application classpath. The actual implementation class name may be an internal JDK class; application logic should not depend on that implementation name.

### Parent delegation in the JVM

The standard classloader model uses parent delegation: before searching for a class itself, a loader asks its parent whether it can load that class. This ensures core classes are defined consistently and prevents applications from arbitrarily replacing foundational types.

High-level algorithm:

1. Check whether the class has already been loaded by this loader.
2. If a parent exists, ask the parent to load the class.
3. If the parent cannot find the class, the current loader tries to locate the bytecode within its own scope.
4. If found, the loader defines the class and returns the Class object.
5. If not found anywhere, throw ClassNotFoundException from the corresponding class-loading API.

The details of the algorithm can vary depending on the specific loader. Tomcat has a web application classloader with its own rules, so the parent-first model cannot be mechanically applied to every class in a web application.

## 3. Why does Tomcat need multiple classloaders?

Tomcat is a servlet container that serves multiple web applications within the same JVM. Each application may carry different versions of libraries. For example:

- Application A needs JSON library version 2.x.
- Application B still uses version 1.x.
- Tomcat needs to use internal classes and Servlet/Jakarta Servlet APIs compatible with its own container version.

If every class from all applications were loaded by a single classloader, libraries with the same name would easily conflict, and one application could see another application's private dependencies. Separate classloaders per web application establish class-loading boundaries and support deploying, stopping, or reloading individual applications.

Tomcat builds an additional classloader hierarchy on top of the JVM's loader hierarchy. These loaders separate shared classes, container-internal classes, and classes belonging to each individual web application.

## 4. Tomcat's classloader hierarchy

Tomcat's common model can be represented as follows:

~~~text
Bootstrap ClassLoader
        |
        v
System ClassLoader
        |
        v
Common ClassLoader
        |
        +----------------------+
        |                      |
        v                      v
Server ClassLoader       Shared ClassLoader
                               |
                    +----------+----------+
                    |                     |
                    v                     v
             Webapp ClassLoader A   Webapp ClassLoader B
                    |                     |
                    v                     v
             WEB-INF/classes         WEB-INF/classes
             WEB-INF/lib/*.jar       WEB-INF/lib/*.jar
~~~

The diagram shows the common relationship when the Server and Shared loaders are configured. In the default configuration, the Server loader and Shared loader typically have no separate paths configured; the Common loader is the most important shared loader.

### Bootstrap ClassLoader

This is the JVM's foundational loader, responsible for core Java classes. Tomcat does not replace this loader.

### System ClassLoader

The System loader loads Tomcat startup classes placed on the startup classpath, such as the bootstrap and logging JARs required by Tomcat. It sits above the Common loader in the Tomcat hierarchy.

### Common ClassLoader

The Common loader is the common parent for the relevant Tomcat classloaders. Classes loaded by the Common loader are visible to both Tomcat internals and web applications.

This is where libraries that need to be shared across multiple applications or libraries used by container components are typically placed. The Common loader configuration resides in catalina.properties.

### Server ClassLoader

The Server loader is dedicated to Tomcat internal classes and is not directly visible to web applications under this separation model. It is suitable for libraries serving only server components when explicitly configured by the operator.

### Shared ClassLoader

The Shared loader is for libraries shared across multiple web applications, while remaining invisible to Tomcat internal classes as part of the Server loader separation. Webapp ClassLoaders are children of the Shared loader.

The Shared loader can help avoid packaging the same library into multiple WARs, but all sharing applications must be compatible with that exact library version.

### Webapp ClassLoader

Each web application has its own classloader, typically a specialized Tomcat implementation based on WebappClassLoaderBase. This loader loads application classes from WEB-INF/classes and JARs in WEB-INF/lib, and can also see classes from its parent according to delegation rules.

Two applications in the same Tomcat instance normally have two distinct Webapp ClassLoaders. Therefore, they can contain different library versions without directly defining each other's classes.

## 5. Understanding the two classloader diagrams properly

The JVM diagram in Section 2 shows the three loaders commonly encountered in Java 9 and later: Bootstrap, Platform, and Application/System. The Tomcat diagram in Section 4 is a **logical diagram of the container layer**, so Tomcat documentation often simplifies the portion above Common to `Bootstrap → System`. On a modern JDK, when inspecting the actual `getParent()` chain, you may see the Platform Loader sitting between System and Bootstrap. Do not interpret the two diagrams as conflicting JVM structures.

In a typical Tomcat configuration, the simplified logical structure is:

~~~text
Bootstrap (JVM; may be represented as null)
    |
Platform (JDK 9+; not always drawn in Tomcat diagrams)
    |
System (bootstrap.jar, tomcat-juli.jar, and startup components)
    |
Common (Tomcat shared libraries)
    +--------------------------+
    |                          |
Webapp A                    Webapp B
WEB-INF/classes             WEB-INF/classes
WEB-INF/lib                 WEB-INF/lib
~~~

If `server.loader` and `shared.loader` are configured in `catalina.properties`, Tomcat can create additional Server and Shared branches as shown in Section 4. By default, these two additional loaders are usually not created, so do not assume every installation has separate Server and Shared loaders. `System` in Tomcat's terminology is the classloader prepared at bootstrap; standard scripts do not simply use the entire `CLASSPATH` environment variable, but construct the startup classpath themselves.

## 6. Delegation: parent-first vs. child-first

**Delegation** is the mechanism by which a classloader asks its parent to try loading a class or resource before searching locally. With a standard Java `ClassLoader`, the default is **parent-first**: ask the parent first, and only check the local repository if the parent cannot find it. This helps prevent loading multiple different definitions of foundational classes.

**Tomcat's Webapp ClassLoader defaults to a different behavior: preferring local before parent** for most application classes and resources. This choice allows two WARs to use different dependency versions in the same JVM.

| Phase | Standard Java classloader | Default Tomcat Webapp loader (`delegate=false`) |
|---|---|---|
| Check already-loaded classes | Check cache / loaded classes | Check cache / loaded classes |
| Look up application class | Try parent then local | Try local then parent, except mandatory exceptions |
| Core Java/JDK classes | Loaded by the appropriate platform loader | Cannot be overridden via `WEB-INF/lib` |
| Servlet/JSP/EL/WebSocket APIs provided by Tomcat | Per the active classloader | Tomcat prioritizes the container's APIs; WARs cannot replace them |
| Configuration to change priority | Depends on loader implementation | `<Loader delegate="true" />` switches to parent-first |

### 6.1. Actual lookup order with `delegate=false`

For a regular class, such as `com.fasterxml.jackson.databind.ObjectMapper`, the order Tomcat describes for a default web application is:

1. JVM platform classes (protected from overriding).
2. `/WEB-INF/classes` of the WAR.
3. JARs in `/WEB-INF/lib` of the WAR.
4. Classes provided by the System or Common/Shared loaders, depending on the parent hierarchy configuration.

For Jakarta EE APIs implemented by Tomcat such as Servlet, JSP, EL, and WebSocket, Tomcat **delegates to the container first** even when `delegate=false`. A WAR containing `jakarta.servlet-api.jar` in `WEB-INF/lib` cannot use that JAR to silently replace the API executed by the container.

The order above is a clear mental model for predicting class lookup. It does not guarantee that the order between two JARs containing the same class name in `WEB-INF/lib` is stable or usable for version selection; you should not package duplicate classes and rely on file listing order.

~~~text
Tomcat Webapp loader, delegate=false (conceptual model)

             Request to load com.example.Foo
                        |
                 Already loaded? ---- yes ---> return loaded class
                        |
                       no
                        |
           Protected JDK/container API class?
               | yes                | no
               v                    v
       Prioritize parent       Search WEB-INF/classes
                                    |
                                not found
                                    v
                             Search WEB-INF/lib
                                    |
                                not found
                                    v
                              Ask parent
                                    |
                                not found
                                    v
                         ClassNotFoundException
~~~

### 6.2. When to switch to `delegate=true`?

A Context can configure its loader to follow the parent-first model:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

This snippet is illustrative content placed in the Context descriptor of that specific application, such as `conf/Catalina/localhost/catalog.xml` or whichever Context source the environment uses. When `delegate=true`, Tomcat prioritizes System/Common/Shared along the parent hierarchy before searching `WEB-INF/classes` and `WEB-INF/lib` (platform exceptions still apply). If the parent has already loaded a library version, the private version inside the WAR may never be chosen.

Only enable `delegate=true` when there is a specific compatibility reason and all dependencies have been tested. This is not a default fix for `ClassNotFoundException` or `ClassCastException`: changing the class lookup order can cause the application to pick up a different library version than intended and introduce new errors. According to Tomcat documentation, `delegate=false` is the default and suits most applications.

## 7. Classpaths of System, Common, Server, Shared, and Webapp

Classloaders receive bytecode from different repositories. Placing JARs in the right location is critical so classes are visible in the expected scope.

| Scope | Typical path/configuration | Who can see it? |
|---|---|---|
| System | Bootstrap JARs selected by Tomcat scripts | Tomcat startup components; its classes can be seen by child loaders |
| Common | `common.loader` in `$CATALINA_BASE/conf/catalina.properties`, typically BASE/lib and HOME/lib | Tomcat internals and all web applications |
| Server (optional) | `server.loader` | Tomcat internals; webapps do not see directly along this branch |
| Shared (optional) | `shared.loader` | Webapps, not the internal Server branch |
| Webapp A | `WEB-INF/classes`, `WEB-INF/lib/*.jar` in WAR A | Primarily WAR A; not automatically visible to WAR B |

Typical default values in `catalina.properties` (may vary by distribution):

```properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar"
server.loader=
shared.loader=
```

`CATALINA_HOME` holds the Tomcat installation, while `CATALINA_BASE` holds the configuration and data for a specific instance. When running multiple instances sharing a single HOME, you can place shared dependencies for one instance in BASE/lib so they do not automatically apply to other instances. Changing JARs in Common/Shared usually requires **restarting Tomcat** so the server-level loader reloads the libraries; redeploying a single WAR is not a reliable way to update classes already loaded by a parent loader.

### 7.1. Where should libraries be placed?

- Business dependencies specific to a WAR (JSON, HTTP client, validation, ORM, etc.) should usually be packaged in `WEB-INF/lib`.
- A JDBC driver can reside in `WEB-INF/lib` if the application manages connections itself, whereas a driver loaded by a container-level factory/connection pool may need to be placed in the Common loader. The right location depends on which component creates the DataSource and how JNDI is configured.
- Servlet/JSP/EL/WebSocket APIs provided by Tomcat should be declared with `provided` or `compileOnly` dependency scope to avoid packaging duplicates into the WAR.
- Do not arbitrarily place business libraries into Common just to "quick-fix" a classpath error. Software in Common becomes visible to all applications and is difficult to upgrade independently.
- If the Shared loader is genuinely used, all webapps may share a single API/library version; compatibility checks and restart planning for JAR updates are required.

### 7.2. When a library exists in both Common and Webapp

Suppose Common has `widget-api-1.x.jar` and `catalog.war` packages `widget-api-2.x.jar`. With `delegate=false`, application classes outside the protected API group can usually load version 2.x from the WAR. However, an object created by a Common-side component carries a type defined by the Common loader; passing that object directly to a WAR class can cause type errors or missing methods if the ABI differs.

A stable design is to standardize the communication API in **a single loader visible to both sides**, for example placing the shared interface in Common and placing only the private implementation in Webapp, or using intermediate data such as DTO/JSON across a clean boundary. Do not package two copies of the same interface if objects need to be cast across loader boundaries.

## 8. Class identity and isolation level between two WARs

Each web application typically has a `WebappClassLoaderBase` or a subclass implementation of it. The same name `com.example.api.Message` can be defined by loader A and loader B as two distinct runtime types:

~~~text
WAR A                    WAR B
  |                        |
  v                        v
WebappClassLoader A     WebappClassLoader B
  |                        |
  v                        v
Message.class A         Message.class B

Binary names are both com.example.api.Message
But the Class objects differ because the defining loaders differ.
~~~

The illustrative example above holds only when both loaders actually **define** the class themselves. If both WARs delegate to obtain `Message` from the same Common/Shared loader, they can see the same `Class` object.

### 8.1. Observing loader identity in Java

```java
Class<?> typeA = com.example.api.Message.class;
ClassLoader definingLoader = typeA.getClassLoader();

System.out.println("class=" + typeA.getName());
System.out.println("definingLoader=" + definingLoader);
System.out.println("identity=" + System.identityHashCode(typeA));
```

Comparing this information across two WARs reveals whether they are loaded by two different loaders or the same parent. However, do not use `System.identityHashCode()` as a stable identifier across processes; it is only useful for comparison within the same JVM during diagnostics.

### 8.2. A classloader is not a complete security sandbox

Classloader isolation separates namespaces and dependencies, but **does not isolate CPU, heap, threads, system properties, filesystem, or network** across applications in the same JVM. A WAR can exhaust resources or affect shared components if granted the corresponding permissions. Each application can also access shared services through appropriate APIs or libraries placed in Common.

If strong isolation is required for untrusted applications, consider running them in separate processes/instances/containers with separate OS permissions, resource limits, and network policies. Do not treat `WebappClassLoader` as a security boundary equivalent to an OS container or sandbox.

## 9. Class lookup differs from resource lookup

A classloader does not only read `.class` bytecode; it also locates resources such as `.properties` files, XML schemas, service configurations, or templates inside JARs. The same resource name can appear in multiple sources, so you need to know whether a lookup API takes a relative or absolute path and whether it returns multiple matches.

| API | Search argument | Result / characteristics |
|---|---|---|
| `ClassLoader.loadClass("com.example.Foo")` | Dotted binary name | Loads or finds the `Class`; does not initialize static code immediately by default |
| `Class.forName("com.example.Foo")` | Binary name | Typically loads and initializes the class with the caller's loader |
| `ClassLoader.getResource("config/app.properties")` | Resource path using `/`, **without a leading `/`** | Returns a single URL or `null` |
| `ClassLoader.getResources("META-INF/services/...")` | Resource path | Returns an enumeration to inspect multiple resources with the same name |
| `SomeClass.class.getResource("local.properties")` | Path relative to SomeClass's package | Returns a resource in the same package |
| `SomeClass.class.getResource("/config/app.properties")` | Absolute path from classpath root | Returns a resource from the classpath root |
| `ServletContext.getResourceAsStream("/WEB-INF/config.xml")` | `/` path relative to the web application root | Reads a webapp resource; does not use the same classloader lookup rules |

Example WAR:

~~~text
WEB-INF/
  classes/
    com/example/catalog/CatalogServlet.class
    com/example/catalog/local.properties
    config/app.properties
  config.xml
  lib/catalog-support.jar
~~~

Example reading resources:

```java
// Search in the current class's classpath.
try (var stream = CatalogServlet.class.getResourceAsStream("/config/app.properties")) {
    if (stream == null) {
        throw new IllegalStateException("Missing classpath config/app.properties");
    }
    // Read using Properties or an appropriate parser.
}

// Find a file in the same package as CatalogServlet.
try (var stream = CatalogServlet.class.getResourceAsStream("local.properties")) {
    // Path relative to com/example/catalog/.
}

// Search by path inside the WAR, via ServletContext.
try (var stream = getServletContext().getResourceAsStream("/WEB-INF/config.xml")) {
    // This API uses a webapp path, not a classpath path.
}
```

A file at `WEB-INF/config.xml` will not necessarily be found via `ClassLoader.getResource("config.xml")`, because it is not at the classpath root. Conversely, classpath resources in `WEB-INF/classes` may have different lookup APIs than webapp-root resources. Do not obtain a filesystem path via `getRealPath()` and assume it always exists: the application may be deployed from an unpacked WAR or run on a filesystem that does not support real paths.

### 9.1. Duplicate resource names and Service Provider Interface

If two JARs both contain `config/defaults.properties` or `META-INF/services/com.example.Plugin`, `getResource()` usually returns only one result; `getResources()` can help find multiple copies. The order across resources in different JARs **should not be treated as a stable contract**. Avoid placing configurations that require a single canonical value under the same name and relying on JAR ordering for selection.

In the Java SPI mechanism, a JAR may contain:

~~~text
META-INF/services/com.example.spi.PaymentProvider
~~~

This file lists implementation class names. `ServiceLoader` can use an appropriate loader to locate service files and instantiate implementations. If the `PaymentProvider` contract is loaded in Common while the implementation is packaged in the WAR, ensure the loader used to look up providers can see the WAR and that every implementation **actually implements the exact same `Class` object of the interface**.

## 10. Thread Context ClassLoader (TCCL)

Java allows a thread to hold a **context classloader** independent of the defining loader of the currently executing class. Retrieval API:

```java
ClassLoader current = Thread.currentThread().getContextClassLoader();
```

The TCCL is especially useful when library code in a parent loader needs to find providers/resources located in a web application's child loader. For example, a framework in Common may use SPI to load an implementation provided by a WAR. During normal request processing, Tomcat typically sets an appropriate TCCL for the Context before invoking application code and restores the corresponding state upon leaving that scope.

```java
import java.util.ServiceLoader;

ClassLoader contextLoader = Thread.currentThread().getContextClassLoader();
ServiceLoader<PaymentProvider> providers =
        ServiceLoader.load(PaymentProvider.class, contextLoader);

for (PaymentProvider provider : providers) {
    // Only use providers that are configured and verified for compatibility.
}
```

Do not set a shared thread pool's TCCL to a Webapp ClassLoader and forget to restore it. A thread surviving after undeploy can hold a reference to the old loader and prevent the WAR from being freed from the heap.

If you truly need to temporarily switch the TCCL in infrastructure code, save the previous loader, set the required loader, and restore it in a `finally` block:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(targetWebappLoader);
    // Invoke the API that needs provider lookup in the right classloader.
} finally {
    thread.setContextClassLoader(previous);
}
```

`targetWebappLoader` in the example is a known, properly scoped loader. Changing the TCCL is an advanced operation; prefer letting the container/framework manage it in most applications.

## 11. Example: diagnosing classes and JAR sources

When encountering two library versions with the same name, knowing **where the class actually comes from** is more important than guessing from dependency lists. You can create a temporary diagnostic class in a lab environment:

```java
package com.example.catalog;

import java.net.URL;
import java.security.CodeSource;

public final class ClassOrigin {
    private ClassOrigin() { }

    public static String describe(Class<?> type) {
        ClassLoader definingLoader = type.getClassLoader();
        CodeSource codeSource = type.getProtectionDomain().getCodeSource();
        URL location = codeSource == null ? null : codeSource.getLocation();

        return "type=" + type.getName()
                + ", loader=" + (definingLoader == null ? "<bootstrap>" : definingLoader)
                + ", location=" + (location == null ? "<unavailable>" : location);
    }
}
```

Invoke during diagnostics from application code:

```java
System.out.println(ClassOrigin.describe(getClass()));
System.out.println(ClassOrigin.describe(java.util.ArrayList.class));
System.out.println(ClassOrigin.describe(jakarta.servlet.Servlet.class));
System.out.println("TCCL=" + Thread.currentThread().getContextClassLoader());
```

The output typically shows application classes coming from `WEB-INF/classes` or `WEB-INF/lib`, while the Servlet API is loaded from Tomcat's library tier. `CodeSource` may be absent for certain classes/modules or when access is restricted; in that case `location=<unavailable>` is normal.

Do not expose this diagnostic endpoint to the Internet: JAR paths and classloader details reveal deployment structure. Use internal logging or run only in lab/staging, then remove the diagnostic code or protect it according to operational procedures.

### 11.1. Listing duplicate resources

```java
ClassLoader loader = getClass().getClassLoader();
var resources = loader.getResources("META-INF/services/com.example.spi.PaymentProvider");

while (resources.hasMoreElements()) {
    System.out.println(resources.nextElement());
}
```

If multiple JARs provide the same service descriptor, the output helps identify the actual URLs. Do not assume the first resource always belongs to the JAR added earlier in dependencies.

## 12. Common classloader errors

| Symptom | Causes to check | Approach |
|---|---|---|
| `ClassNotFoundException` | The calling loader cannot see the class | Check WAR, `WEB-INF/classes`, `WEB-INF/lib`, TCCL, and the loader executing `Class.forName()` |
| `NoClassDefFoundError` | Bytecode is referenced but cannot be defined/initialized, or a dependency is missing at runtime | Read the first **cause**; check missing JARs, static initializers, and related dependency errors |
| `ClassCastException` despite identical class names | Two loaders defined two different runtime types | Print `type.getClassLoader()` on both sides and unify the loader of the shared API |
| `NoSuchMethodError` / `NoSuchFieldError` | Runtime loads a library version that does not match compiled bytecode | Check `CodeSource`, binary compatibility, and duplicate dependency versions |
| `UnsupportedClassVersionError` | Class was compiled for a newer Java version than the runtime | Check `java -version`, bytecode target, and Tomcat's Java baseline |
| `ServiceConfigurationError` | Provider not found, provider does not implement the interface properly, or constructor/init error | Check `META-INF/services`, TCCL, and interface/provider identity |
| `ExceptionInInitializerError` | Static initializer or static field initialization failed | Find the root cause inside static initialization; check config/env |
| `LinkageError` | Binary linkage failure, loader constraint violation, or incompatible duplicate definitions | Inspect cause chain, classpath, and defining loaders |

An error logged later may be a consequence of an earlier failure. For example, `NoClassDefFoundError: Could not initialize class` across subsequent requests often stems from an `ExceptionInInitializerError` on the first request. Look for the **first occurrence** and deepest cause in the stack trace before deciding to copy JARs.

### 12.1. Classpath/classloader investigation workflow

1. Confirm the exact **Java, Tomcat, and WAR application** versions and runtime environment.
2. Record the first exception, full stack trace, and failing class name.
3. Verify whether the class is actually packaged in the WAR/JAR; identify the classpath where runtime will search.
4. Identify the **initiating loader** and **defining loader** of the class, checking TCCL if SPI/reflection is used.
5. Check for duplicate dependency versions in `WEB-INF/lib`, Common, or Shared.
6. Compare class version/namespace: `javax.servlet` and `jakarta.servlet` are not directly interchangeable.
7. Test on staging with the same artifact and configuration; only adjust packaging/loader scope after finding the exact cause.
8. Re-check startup logs, execute representative requests, and verify reload/redeploy behavior.

Read-only commands to inspect an archive:

```bash
jar tf catalog.war
jar tf catalog.war | grep 'WEB-INF/lib/'
jar tf catalog.war | grep 'WEB-INF/classes/com/example/catalog/'

# After extracting the target JAR into a temporary directory:
jar tf jackson-databind.jar | grep 'com/fasterxml/jackson/databind/ObjectMapper.class'
```

For Gradle/Maven, inspect the **runtime classpath** dependency graph or the dependency tree packaged into the WAR; the version declared in the build does not guarantee it is the class/JAR Tomcat actually loads. Do not modify JARs directly in `CATALINA_HOME/lib` in production for experimentation. Any container-level classpath change must be tested, with a rollback plan and a planned restart.

### 12.2. Using JVM tools when needed

The JDK provides tools and options to observe class loading. For example, on supported HotSpot/JDK builds:

```bash
# Enable class load logging on JDK 9+ startup (verbose output, use with control)
java -Xlog:class+load=info ...

# List diagnostic commands supported by the target JVM
jcmd <PID> help

# Some HotSpot versions support classloader statistics
jcmd <PID> VM.classloader_stats
```

`<PID>` is a placeholder to be replaced with the actual process ID, not typed literally. Exact support depends on the JDK version and distribution. Class-loading logs can be very large and impact overhead/I/O; enable them only intentionally, with a time limit and retention policy. When you need to check whether loaders are retaining memory after multiple redeploys, you can use JFR or a heap dump on staging and analyze GC roots; consider the cost and sensitive data inside dumps.

## 13. Reload, undeploy, and classloader leaks

When Tomcat reloads or undeploys a Context, it stops the application and removes the old Webapp ClassLoader from the active loader tree. The loader and its classes are only garbage collected when **no strong references** keep them alive. Replacing the WAR does not automatically guarantee memory is released.

Common reference retainers:

- Threads or executors created by the application that were not stopped; threads can retain the old TCCL.
- `ThreadLocal` values holding types from the Webapp loader on reused worker threads.
- Timers, schedulers, callbacks, or subscriptions still registered with long-lived objects.
- Static caches, singletons, or registries in Common holding application `Class`, objects, or callbacks.
- JDBC drivers, MBeans, logging appenders, or native libraries registered globally without deregistration.
- Hung async/streaming tasks holding application requests, classes, or instances.

~~~text
Shared thread / Common static registry / MBean
                  |
           strong reference
                  |
                  v
         Object or Class from old WAR
                  |
                  v
         Old WebappClassLoader
                  |
                  v
     Classes/metadata from previous deploy
~~~

### 13.1. Cleaning up resources when the Context stops

In a Servlet application, `ServletContextListener.contextDestroyed()` or a framework lifecycle hook is the appropriate place to stop executors, timers, connection pools, and external registrations owned by the application. Example managing an executor with timeout:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public final class BackgroundJobs implements ServletContextListener {
    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadExecutor();
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) return;
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

This is a minimal cleanup example; tasks must cooperate with interruption and timeouts. If a framework already manages its own executor/scheduler, use the framework's callbacks rather than creating redundant executors. If the application runs long-lived critical tasks, consider an independent worker service or a retry-capable queue rather than relying on threads living inside the webapp.

### 13.2. Tomcat can assist, but does not replace application cleanup

Tomcat has mechanisms to detect/warn about some common leaks when a webapp stops. Some versions include `ThreadLocalLeakPreventionListener`, which renews pool threads after a Context stops; this listener only assists in specific cases and depends on container configuration—it cannot fix every reference leak in application code.

Do not rely on Tomcat's `clearReferences...` features or automatic thread termination as a primary measure. Force-stopping threads or manipulating thread internals also risks leaving inconsistent state. Clean up resources right where they are created, test multiple deploy/reload cycles, and verify whether old classloaders are garbage collected.

## 14. Class loading, libraries, and operational security

**Libraries in Common have wide impact.** A malicious or vulnerable JAR loaded into Common can affect every webapp in the instance. Grant write permissions to `$CATALINA_BASE/lib`, `$CATALINA_HOME/lib`, and `catalina.properties` only to trusted administrators or deployment pipelines.

**Do not use child-first to replace container APIs.** Do not package a different Servlet/Jakarta API version into a WAR to "privately upgrade" a single application; the contract between the application and container must be compatible with the running Tomcat version. `WEB-INF/lib` should contain application-specific dependencies, with Servlet APIs scoped as `provided`/`compileOnly`.

**Do not manually hot-replace JARs while running.** Already-defined classes do not automatically update bytecode when a JAR file changes on disk. Modifying Common/Shared JARs mid-flight can also produce inconsistent file/resource states. Use deterministic release artifacts, restart/redeploy according to loader scope, and re-verify after changes.

**Avoid logging or exposing classpath internals.** `CodeSource` URLs, folder structures, JAR names, and classloaders are useful for diagnostics but can leak deployment details. Keep logs in appropriately restricted locations; do not provide public endpoints listing the classpath.

**Classloader isolation does not substitute for tenant isolation.** Two webapps still share a single JVM and many global resources. If applications have different trust levels, use separate processes, OS accounts, network policies, and resource limits as needed.

## 15. Java and Tomcat version notes

| Environment | Key notes |
|---|---|
| Java 8 and older | Historical loader diagram includes Extension ClassLoader; does not use the Java 9+ Platform Loader concept |
| Java 9+ | Platform Loader and module system (JPMS) replace the old extension mechanism; module access may cause reflection errors distinct from classpath issues |
| Tomcat 9 | Servlet API uses the `javax.servlet` namespace (Servlet 4.0) |
| Tomcat 10.0 | Switched to the `jakarta.servlet` namespace (Servlet 5.0) |
| Tomcat 10.1 | Jakarta Servlet 6.0; webapp classloader defaults to local-first with container-protected exceptions |
| Tomcat 11 | Jakarta Servlet 6.1; still has Common/Webapp loaders and the `delegate` mechanism per respective docs |

By default, Tomcat creates a `WebappLoader` suitable for most applications; Tomcat 10.1/11 documentation describes the default implementation class as `ParallelWebappClassLoader` (capable of loading multiple classes concurrently). Do not depend on the classloader name printed in logs, as implementations or custom configurations may vary.

On Java 9+, `InaccessibleObjectException` when reflecting into JDK modules is typically a **module encapsulation** issue; adding JARs to `WEB-INF/lib` will not solve it. Check whether the library supports the Java version before considering appropriately scoped `--add-opens` flags. Meanwhile, `UnsupportedClassVersionError` indicates a bytecode/JVM version mismatch requiring a fix to the Java compilation target or runtime.

## 16. Lab exercise: two WARs using two library versions

In a lab environment, prepare two applications `alpha.war` and `beta.war` with the same test API but different versions of a JSON/utility library:

1. Package library version A into `alpha/WEB-INF/lib` and version B into `beta/WEB-INF/lib`; do not put this library in Common.
2. Place a temporary diagnostic servlet using `ClassOrigin.describe(SomeLibraryClass.class)` in each WAR.
3. Deploy both WARs on the same Tomcat and record the loader along with the class source URL.
4. Verify each WAR uses its own JAR when `delegate=false`.
5. In an isolated staging setup, try adding a library version to Common and enabling `delegate=true` on one Context to observe lookup differences. Restore the configuration after testing.
6. Create an interface with the same private FQCN in each WAR, compare `ClassLoader` instances, and explain why objects cannot be cast across loaders when both define the interface themselves.
7. Create a resource `config/build.properties` with different content in `WEB-INF/classes` of each WAR; verify resource lookup returns the right values.
8. Redeploy multiple times and inspect thread/ThreadLocal warnings and live classloader counts in JVM tools if available.

Expected deliverables: the actual loader hierarchy, loaded JAR paths per WAR, differences between local-first/parent-first, how resources are resolved, and evidence that the applications release resources after undeploy.

## 17. Investigation and deployment checklist

- [ ] Identify the active JDK/Tomcat versions and Bootstrap/Platform/System/Common/Webapp model.
- [ ] Check `common.loader`, `server.loader`, and `shared.loader` before making assumptions about shared libraries.
- [ ] Confirm the Context's `delegate` setting; keep the default unless there is a specific tested need.
- [ ] Verify `WEB-INF/classes` and `WEB-INF/lib` contain the right application artifacts/versions.
- [ ] Do not package Servlet/JSP/EL/WebSocket APIs already provided by Tomcat into the WAR.
- [ ] Check both binary name **and defining classloader** when encountering puzzling `ClassCastException` errors.
- [ ] Inspect `CodeSource` and the dependency graph when encountering `NoSuchMethodError`.
- [ ] Choose the right classpath resource API or `ServletContext.getResource*` according to file location.
- [ ] Check TCCL and SPI when a framework fails to discover a provider.
- [ ] Do not rely on the ordering of JARs with duplicate classes/resources for version selection.
- [ ] Shut down threads, timers, pools, listeners, MBeans, and global registrations when the Context stops.
- [ ] Check for classloader leaks across reload/redeploy cycles, not only on JVM restart.
- [ ] Test on staging and have a rollback plan when changing Common/Shared classpaths.

## 18. Key takeaways

- Class identity is **binary name + defining classloader**, so identical FQCNs are not guaranteed to be the same runtime type.
- Tomcat defaults to a Common loader plus one Webapp loader per application; Server and Shared are optional branches.
- Standard Java classloaders are parent-first; Tomcat's webapp loader is typically local-first with exceptions for JDK classes and container-implemented Jakarta EE APIs.
- `WEB-INF/classes` and `WEB-INF/lib` are the primary sources of private classes and classpath resources for each WAR.
- `ClassLoader.getResource*`, `Class.getResource*`, and `ServletContext.getResource*` follow different path rules.
- TCCL helps libraries/frameworks locate providers across loader boundaries, but can cause leaks if long-lived threads hold references to old loaders.
- Safe redeploys require applications to clean up threads, pools, ThreadLocals, and global registrations; classloaders alone do not guarantee resource isolation.

## References

- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html)
- [Apache Tomcat 11 — The Loader Component](https://tomcat.apache.org/tomcat-11.0-doc/config/loader.html)
- [Apache Tomcat 11 — ThreadLocal Leak Prevention Listener](https://tomcat.apache.org/tomcat-11.0-doc/config/listeners.html)
- [Java SE 21 — ClassLoader API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ClassLoader.html)

By clearly distinguishing JVM parent delegation, Tomcat's Webapp classloader, library placement, and resource/TCCL handling, you can accurately explain why a class is loaded from a given JAR, resolve version conflicts, and deploy/redeploy applications more safely.
