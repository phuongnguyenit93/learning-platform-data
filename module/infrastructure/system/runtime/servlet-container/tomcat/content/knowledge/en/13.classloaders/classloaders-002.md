# Bootstrap, System, Common, and Webapp Classloaders

Tomcat uses multiple ClassLoaders to load Java platform classes, server startup classes, shared libraries, and classes belonging to each individual web application. This organization enables the container to isolate applications, allow each WAR to carry its own library versions, and control which APIs applications are permitted to use.

When a class cannot be found, the wrong version of a library is loaded, or two objects with the same class name cannot be cast to each other, the cause usually lies in the classpath and ClassLoader relationships. Understanding Bootstrap, System, Common, and Webapp classloaders helps determine where JARs should be placed, why the Servlet API should not be packaged in a WAR, and how to resolve errors during reload or redeploy.

## 1. What does a ClassLoader do in the JVM?

The JVM does not load every class as soon as the process starts. When a program needs a class, a ClassLoader locates the bytecode from an appropriate source, defines the class in the JVM, and returns a Class<?> object. The bytecode source can be a classes directory, a JAR, a module, or a custom source.

This process generally involves three concepts:

- **Loading:** locating and reading bytecode, then creating the class representation in the JVM.
- **Linking:** verifying bytecode, preparing memory areas, and resolving symbolic references as needed.
- **Initialization:** executing static initializers and assigning initial values to static fields according to JVM rules.

The ClassLoader is responsible for locating and defining the class; the JVM is responsible for verifying, linking, and initializing the class as specified. Do not treat finding a JAR file as proof that a class has been successfully loaded or initialized.

### A ClassLoader can load many classes

A single ClassLoader can load thousands of classes from multiple directories and JARs. Classes loaded by the same loader can reference each other according to visibility and module rules.

Conversely, two different ClassLoaders can load two classes with the same fully qualified name from two identical JARs. The JVM can still treat them as two distinct types because class identity is not based on name alone.

## 2. Default Tomcat ClassLoader hierarchy

In a typical configuration, Tomcat uses a main loader hierarchy:

```mermaid
flowchart TB
    BOOT["Bootstrap ClassLoader<br/>Java platform classes"]
    SYSTEM["System ClassLoader<br/>Tomcat startup classpath"]
    COMMON["Common ClassLoader<br/>Shared libraries"]
    WEB_A["Webapp ClassLoader A<br/>WEB-INF/classes + WEB-INF/lib"]
    WEB_B["Webapp ClassLoader B<br/>WEB-INF/classes + WEB-INF/lib"]
    BOOT --> SYSTEM --> COMMON
    COMMON --> WEB_A
    COMMON --> WEB_B
```

Meaning:

- **Bootstrap ClassLoader:** loads Java platform classes belonging to the runtime.
- **System ClassLoader:** loads classes located on the startup classpath of the Tomcat process.
- **Common ClassLoader:** loads libraries usable by both Tomcat and web applications.
- **Webapp ClassLoader:** each web application has its own loader to load classes and libraries belonging to that WAR.

Tomcat also supports Server ClassLoader and Shared ClassLoader via configuration. These two loaders are not necessarily created in the default configuration; if server.loader or shared.loader is left empty, their respective roles are merged into the Common ClassLoader by default.

The actual tree can vary depending on catalina.properties, environment variables, Tomcat version, and how Tomcat is launched. The diagram above describes the typical relationship, not an exhaustive list of every loader that may exist in an instance.

## 3. Bootstrap ClassLoader

The Bootstrap ClassLoader is the JVM's foundational loader. It loads Java platform classes needed for the JVM and applications to operate, such as core classes in java.lang, java.util, and modules in the Java runtime.

Key characteristics:

- It is a special loader managed by the JVM.
- It sits at the root of the delegation hierarchy.
- Java platform classes are protected from being arbitrarily replaced by classes of the same name in a WAR.
- In some JVMs, Class.getClassLoader() for platform classes may return null to represent the Bootstrap loader.

Example:

```java
ClassLoader loader = String.class.getClassLoader();
System.out.println(loader); // Usually null for the Bootstrap loader
```

Do not interpret null as meaning the class has no loader or has not been loaded. This is how the JVM represents the Bootstrap ClassLoader through standard Java APIs.

The Bootstrap ClassLoader is not a place for application JARs. Do not place business libraries into the Java runtime directory or try to replace platform classes by adding JARs to Tomcat.

## 4. System ClassLoader

The System ClassLoader (also called Application ClassLoader in many JVMs) loads classes located on the Java process classpath. When starting Tomcat via its scripts, this classpath contains the components needed to launch Bootstrap and JULI.

Common startup JARs found in a Tomcat distribution:

- bootstrap.jar.
- tomcat-juli.jar.

These libraries support Tomcat's startup and logging. They are not libraries that web applications should copy into WEB-INF/lib.

You can inspect the System ClassLoader from code:

```java
ClassLoader systemLoader = ClassLoader.getSystemClassLoader();
System.out.println(systemLoader);
```

Do not confuse the System ClassLoader with the Common ClassLoader. The System loader belongs to the Java process classpath; the Common loader is the Tomcat loader used to share configured libraries across the container and web applications. A library present in WEB-INF/lib does not automatically appear in the System ClassLoader.

## 5. Common ClassLoader and shared libraries

The Common ClassLoader is where libraries that need to be visible to multiple web applications or Tomcat components are placed. Tomcat's default configuration typically looks for JARs in the lib directories under CATALINA_BASE and CATALINA_HOME.

Typical configuration example in conf/catalina.properties:

```properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar"
```

Roles:

- Libraries in Common can be shared across multiple web applications.
- Several foundational Tomcat libraries are loaded through this loader.
- Applications can see classes provided by the Common loader according to delegation rules.
- Upgrading a JAR in Common can affect multiple applications simultaneously.

For example, if all WARs share one JDBC driver and the operations team wants to manage a single copy, the driver can be placed in the shared library area. However, you must check how the driver registers, the pool's classloader, and each application's requirements before choosing this approach.

### CATALINA_HOME and CATALINA_BASE

| Directory | Meaning |
|---|---|
| CATALINA_HOME | Tomcat installation, containing binaries and distributed libraries |
| CATALINA_BASE | Configuration and data of a specific Tomcat instance |

When running multiple instances from the same installation, each instance can have its own CATALINA_BASE. In that case, libraries in CATALINA_BASE/lib can differ between instances, while libraries in CATALINA_HOME/lib are shared across the installation.

Do not drop a JAR into an arbitrary lib directory and assume Tomcat will see it. Verify the exact loader property and actual path.

## 6. Server ClassLoader and Shared ClassLoader

Tomcat allows separating internal server libraries from libraries intended to be shared with web applications.

| Loader | Purpose |
|---|---|
| Server ClassLoader | Used for Tomcat's internal classes; not directly exposed to web applications |
| Shared ClassLoader | Provides shared libraries to web applications |
| Common ClassLoader | Default shared loader; can serve as parent for the remaining loaders |

Corresponding properties in catalina.properties:

```properties
server.loader=
shared.loader=
```

If left empty, Tomcat uses the Common loader according to the default configuration. If paths are declared for server.loader, Tomcat can create a separate loader for server classes. If shared.loader is declared, web applications can see libraries in the Shared area.

Only split loaders when there is a clear operational requirement. Each additional loader layer increases the complexity of class visibility, resource lookup, and troubleshooting.

For example, an internal administration library used only by server components should not be placed in Shared if web applications do not need access to it. Conversely, a library that multiple WARs must share may belong in Shared or Common depending on the architecture.

## 7. Webapp ClassLoader: each WAR's private class space

Every web application deployed by Tomcat has its own Webapp ClassLoader. This loader loads the application's classes and libraries from the deployed WAR structure.

Key locations:

```text
orders.war
└── WEB-INF/
    ├── classes/
    │   └── com/example/orders/OrderServlet.class
    └── lib/
        ├── jackson-databind.jar
        ├── orders-service.jar
        └── database-client.jar
```

- WEB-INF/classes contains application classes and resources.
- WEB-INF/lib contains the application's runtime JARs.
- These classes belong solely to the corresponding web application scope, per classloader rules.
- The /orders and /admin applications can use two different versions of the same library if there is no sharing constraint from a parent loader.

This is an important isolation mechanism. For example, /orders uses Jackson version A while /admin uses version B; two separate webapp loaders help avoid direct conflicts provided the classes are not shared via Common or another shared loader.

Do not put every library into Common just to avoid copying JARs across WARs. Sharing a single copy of a library can force applications onto the same version and reduce independent upgradability.

## 8. Delegation: parent-first and webapp-first

A ClassLoader must decide whether to look for a class in its parent loader first or in its own area first. Tomcat's Webapp ClassLoader has special rules compared to the default parent-first model of many Java ClassLoaders.

In the default Webapp ClassLoader configuration:

- For Java platform classes and APIs implemented by Tomcat, the loader prioritizes delegating to the parent so the application uses the container's proper APIs.
- For most other classes, the Webapp loader searches WEB-INF/classes and WEB-INF/lib first.
- If not found in the web application area, the loader then searches the parent according to Tomcat's rules.

The delegate attribute on Context can switch behavior to parent-first for standard class loading.

Example:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

With delegate=true, the Webapp ClassLoader prioritizes the parent before searching the application's own area, except for API groups with special protection rules. Check the documentation for your exact Tomcat version and scope before enabling it.

### Why shouldn't you arbitrarily enable delegate?

Enabling parent-first can cause a library in WEB-INF/lib to be ignored if the Common loader already has a class with the same name. As a result, the application uses the library version provided by the container, which may differ from the tested version.

Conversely, the default webapp-first behavior also does not allow applications to arbitrarily replace the Servlet API or platform classes. Tomcat protects the APIs that the container must control.

Do not use delegate=true as a blanket fix for ClassNotFoundException. First determine where the class resides, which loader is searching, and which API is being provided.

## 9. Class identity: the same name can still be two different types

In the JVM, a class's identity is determined by its binary name and its defining ClassLoader. Thus, two classes with the same fully qualified name defined by two loaders can be type-incompatible.

Example:

```java
Class<?> fromLoaderA = loaderA.loadClass("com.example.Plugin");
Class<?> fromLoaderB = loaderB.loadClass("com.example.Plugin");

System.out.println(fromLoaderA.getName());
System.out.println(fromLoaderB.getName());
System.out.println(fromLoaderA == fromLoaderB);
```

If loaderA and loaderB indeed define two separate class copies, the final comparison can return false.

This explains the error:

```text
ClassCastException:
com.example.Plugin cannot be cast to com.example.Plugin
```

Both sides share the same name, but their class identities differ. Common causes:

- The JAR is placed simultaneously in Common and WEB-INF/lib.
- A plugin is loaded by a separate loader, yet an object is passed into the application through an API using a class from another loader.
- A framework creates a child ClassLoader to load modules.
- The application uses multiple library versions sharing the same package/class.
- A shared API is packaged or reloaded in another loader.

The fix is usually to unify where the communicating class is defined, place the shared interface in an appropriate parent loader, and avoid passing implementation classes across loader boundaries unless necessary.

## 10. Class visibility and JAR placement

JAR placement determines which components can see a class and who is responsible for upgrading it.

| Location | Visibility scope | Example usage |
|---|---|---|
| Java runtime | Whole process per module/runtime rules | Java platform classes |
| Tomcat startup classpath | Startup components | Bootstrap/JULI |
| CATALINA_BASE/lib or CATALINA_HOME/lib | Common loader per configuration | Server libraries or shared libraries |
| Shared loader path | Web applications per Shared configuration | Intentionally shared libraries |
| WEB-INF/classes | Single web application | Application classes |
| WEB-INF/lib | Single web application | Private runtime dependencies |

Decision examples:

- Servlet API: let Tomcat provide it; do not package it into WEB-INF/lib.
- JSON library used by only one application: package in the WAR.
- JDBC driver used by only one application: can be packaged in the WAR if the pool and application architecture manage the driver there.
- JDBC driver shared across multiple applications: can be placed in Common/Shared, but lifecycle and driver registration must be managed carefully.
- Tomcat internal JARs: do not copy into the WAR to create a second Tomcat implementation.

Do not place a JAR in both Common and WEB-INF/lib to "make sure the class is found." This can create two class identities or cause the loader to pick an unintended copy.

## 11. Resource loading and ServiceLoader

A ClassLoader does not only load classes; it also provides APIs to look up resources. Example:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();

URL resource = loader.getResource("application.properties");
Enumeration<URL> all =
        loader.getResources("META-INF/services/com.example.Plugin");

System.out.println(resource);
while (all.hasMoreElements()) {
    System.out.println(all.nextElement());
}
```

Commonly used APIs:

| API | Purpose |
|---|---|
| ClassLoader.loadClass(name) | Loads a class using the loader |
| Class.forName(name) | Loads and initializes a class using the calling class's defining loader |
| Class.forName(name, initialize, loader) | Specifies the loader and whether to initialize |
| getResource(name) | Finds the first matching resource |
| getResources(name) | Finds all resources with the same name |
| ServiceLoader.load(service) | Discovers providers via the ServiceLoader mechanism |

Resources with the same name can exist in multiple JARs. If the application only calls getResource(), the result depends on the loader's search order. When debugging configuration that is not loading as expected, list all URLs with getResources() instead of checking only one file.

Unlike Class.forName(name), ClassLoader.loadClass(name) normally only loads the class without actively initializing it. If you need to control initialization, you can use Class.forName(name, false, loader) to load without running static initializers, or Class.forName(name, true, loader) to request initialization.

ServiceLoader commonly uses the Thread Context ClassLoader to locate providers in standard scenarios. If code runs on a manually created thread or an executor with an inappropriate TCCL, providers inside the web application may not be discovered. Check the TCCL and the location of META-INF/services files.

## 12. Thread Context ClassLoader (TCCL)

Beyond parent/child relationships, a Java thread also has a Thread Context ClassLoader. This is a loader stored per thread and accessible via:

```java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
```

The TCCL is useful when an intermediate library needs to load application classes or resources while the library itself lives in a parent loader. Frameworks, JDBC providers, logging plugins, and ServiceLoader may rely on the TCCL.

During web request processing, Tomcat sets an appropriate context so application code can locate classes/resources of the web application. However, application-created threads or long-lived thread pools can retain a TCCL referencing an old Webapp ClassLoader after a redeploy.

When explicitly changing the TCCL, save and restore the previous value:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(applicationLoader);
    // Call the library that needs the application's TCCL.
} finally {
    thread.setContextClassLoader(previous);
}
```

Do not change the TCCL globally or store a Webapp ClassLoader in a static field of a shared library. A single surviving reference can keep all classes and resources of the web application alive after undeploy.

## 13. Configuring classloaders in Tomcat

Loaders are configured primarily in conf/catalina.properties. Common properties:

| Property | Role |
|---|---|
| common.loader | Paths for the Common ClassLoader |
| server.loader | Paths for a separate Server ClassLoader |
| shared.loader | Paths for the Shared ClassLoader |
| delegate on Context Loader | Controls parent-first/webapp-first order as supported by Tomcat |

Example adding a shared JAR directory:

```properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar","${catalina.base}/shared/*.jar"
```

Changing common.loader affects class visibility across many components. Keep the required default entries if replacing the entire value; adding a path while accidentally dropping Tomcat's default directories can prevent the server from starting.

After editing catalina.properties, restart the instance so the loaders are recreated. Do not assume modifying the configuration file while Tomcat is running will make the current classloader automatically pick up new JARs.

Before placing a library in Common, answer:

1. Which components need to see the class?
2. How many web applications use the library?
3. Do those applications need the exact same version?
4. Does the library spawn threads, register drivers, or hold static references?
5. Can all dependent applications be upgraded/restarted together?

If only one WAR needs the JAR, WEB-INF/lib is usually the easier option to manage.

## 14. Diagnosing classloading on Tomcat

When encountering class errors, identify the class name, JAR source, defining loader, and the loader requesting the class.

### Printing a class's loader

```java
Class<?> type = com.example.orders.OrderService.class;

System.out.println("Class: " + type.getName());
System.out.println("Loader: " + type.getClassLoader());
System.out.println("Module: " + type.getModule());
System.out.println("Source: " +
        type.getProtectionDomain().getCodeSource());
```

CodeSource can be null depending on the class source and how the JVM defined the class. Do not treat null as proof that the class does not exist.

### Finding resources across multiple locations

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();

Enumeration<URL> urls =
        loader.getResources("application.properties");

while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
```

If multiple URLs appear, the application may be seeing multiple copies of the resource. Determine which URL the library selects and check the loader order.

### JVM class loading logs

With Java 9 and later, you can enable class loading logs:

```bash
java -Xlog:class+load=info -jar application.jar
```

With Java 8, the commonly used option is:

```bash
java -verbose:class ...
```

These are example JVM arguments; when running Tomcat, add them to CATALINA_OPTS or the service's corresponding JVM configuration mechanism. Class loading logs can be huge, so enable them only during the investigation window.

If the JVM supports jcmd, you can inspect the process's classloader details:

```bash
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
```

Diagnostic command names and detail levels depend on the JDK version. Run jcmd <pid> help to confirm the commands supported on your JVM.

### Common errors

| Symptom | Possible cause | What to check |
|---|---|---|
| ClassNotFoundException | Loader cannot find the class | Check JAR, package, loader, and classpath |
| NoClassDefFoundError | Class was previously needed but missing at runtime or prior initialization failed | Read the stack trace and the first cause |
| ClassCastException with the same class name | Two different defining loaders | Print getClassLoader() on both sides |
| NoSuchMethodError | Runtime loaded an older class version or API differs from compile time | Identify actual JAR and version |
| ServiceConfigurationError | Provider missing, incompatible, or not visible via TCCL | Check META-INF/services and TCCL |
| Resource returns stale content | Multiple resources with the same name or unexpected search order | List all URLs via getResources() |
| Error appears only after redeploy | Old classloader still retained or shared library holds stale state | Check threads, executors, TCCL, static caches, and listener cleanup |

## 15. ClassLoader leaks on reload and redeploy

When a web application is undeployed, Tomcat stops the Context and removes the Webapp ClassLoader from its management structures. However, the JVM only reclaims the old loader when no live references remain to it or to the classes it defined.

Common reference retainers:

- Threads created by the application that were not stopped.
- ScheduledExecutorService instances still running.
- ThreadLocals on shared threads holding application objects.
- Thread pool TCCLs pointing to the old Webapp ClassLoader.
- Globally registered JDBC drivers not properly deregistered.
- Logging frameworks or libraries spawning background threads.
- Static registries/caches in the Common loader holding objects from the web application.
- Timers, callbacks, or shutdown hooks retaining classes of the Context.

When an old classloader is not reclaimed, each redeploy can leave behind a set of classes, metadata, and objects in the heap. After many deploys, memory usage grows even though the number of running applications remains unchanged.

### Cleanup workflow

In ServletContextListener.contextDestroyed() or an equivalent lifecycle mechanism:

1. Stop accepting new work.
2. Cancel schedulers and executors created by the application.
3. Wait for running tasks to finish within a bounded timeout.
4. Close connection pools, clients, and external resources.
5. Clear application-owned ThreadLocals on the appropriate threads.
6. Unregister listeners/registries and release static references.
7. Deregister JDBC drivers registered by the application if the application is responsible for registration.
8. Restore the TCCL on threads where the application changed it.

Do not rely on Tomcat to automatically handle every thread and resource leak. Tomcat has some detection/warning mechanisms, but the responsibility for closing application resources remains with application code and its libraries.

## 16. Practical example: choosing where to place libraries

Suppose there are three applications:

- orders.war uses Jackson 2.17.
- admin.war uses Jackson 2.15.
- reports.war uses Jackson 2.17.

If Jackson is placed in the Common loader, all three applications may be bound to the same shared library copy. This can break admin.war if it requires an API only present in another version or an incompatible version.

A better organization is:

```text
CATALINA_BASE/
└── webapps/
    ├── orders.war
    │   └── WEB-INF/lib/jackson-2.17.jar
    ├── admin.war
    │   └── WEB-INF/lib/jackson-2.15.jar
    └── reports.war
        └── WEB-INF/lib/jackson-2.17.jar
```

Each Webapp ClassLoader manages its own version. In exchange, each WAR carries its own dependencies and the release pipeline must track the corresponding library versions.

If all three applications must use the same internal API and the exact same library version, Shared/Common loaders can be considered. In that case, you need a synchronized upgrade process, compatibility testing across all applications, and appropriate restarts/redeploys.

The Servlet API does not belong to the group of libraries that should be shared by manually copying JARs. Tomcat already provides the API matching the container version.

## 17. Production ClassLoader management checklist

- [ ] Identify the running Tomcat and JDK versions.
- [ ] Distinguish Bootstrap, System, Common, and individual Webapp ClassLoaders.
- [ ] Check common.loader, server.loader, and shared.loader before adding JARs.
- [ ] Place application-specific dependencies in WEB-INF/classes or WEB-INF/lib.
- [ ] Do not package Servlet/JSP/EL/WebSocket APIs provided by the container.
- [ ] Do not place the same library in both Common and a WAR without a clear, intentional design.
- [ ] Only enable delegate=true when you understand the parent-first impact.
- [ ] Check class identity when encountering ClassCastException between two classes with the same name.
- [ ] Check TCCL and META-INF/services when ServiceLoader fails to locate a provider.
- [ ] Identify class origins using ClassLoader, CodeSource, and class-loading logs.
- [ ] Stop executors, threads, and schedulers during undeploy.
- [ ] Clean up ThreadLocals, JDBC registrations, and application static references.
- [ ] Monitor heap, classloader statistics, and redeploy counts.
- [ ] Test multiple reload/redeploy cycles in staging to detect memory leaks.

Bootstrap, System, and Common form the class-loading foundation for Tomcat; each web application has its own Webapp ClassLoader to keep its classes and libraries scoped to the application. Delegation determines which loader is searched first, while class identity depends on both the class name and the defining loader. Placing libraries in the right locations, checking the TCCL, and cleaning up resources on redeploy reduces dependency conflicts, linkage errors, and memory leaks.
