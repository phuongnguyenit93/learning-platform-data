# Library Scope in Container lib vs. WEB-INF/lib

When deploying a Java application to Apache Tomcat, where a JAR is placed determines **who can load its classes, who manages its version, and what happens on redeploy**. The two most commonly confused locations are Tomcat's `lib` directory and `WEB-INF/lib` inside a WAR application. Libraries placed in container `lib` generally belong to the shared scope; libraries in `WEB-INF/lib` belong to the web application scope and are loaded by that application's private classloader.

A wrong packaging decision can tie multiple WARs to a single library version, trigger `NoSuchMethodError` or `ClassCastException`, or retain a classloader after redeploy. This lesson focuses on how Tomcat separates these two scopes, the class and resource lookup order, when to share libraries, how to handle the Servlet API and JDBC drivers, and a workflow for verifying artifacts before production.

## 1. Two JAR locations and the questions to answer

Suppose a machine runs two applications, `/orders` and `/reports`. Both need a JSON library. We have two choices:

- **Place the JAR in each WAR's `WEB-INF/lib`:** each application can use a different version and upgrade independently.
- **Place the JAR in Tomcat's `lib`:** both applications can see the shared library copy, but upgrades must account for impact on running applications.

Quick orientation table:

| Question | Tomcat `lib` | `WEB-INF/lib` |
|---|---|---|
| Who manages it? | Tomcat/instance operators | WAR development team and pipeline |
| Primary scope | Container and multiple web applications | Single web application |
| Upgrades | Usually requires restarting the instance to recreate the shared loader | Redeploying the application can load the new version |
| Can multiple independent versions coexist? | Difficult when sharing class names in a single shared loader | Yes, across separate webapp classloaders |
| Included inside the WAR file? | No | Yes |
| Suitable cases | Components the container needs directly; intentionally shared libraries | Business libraries, JSON, HTTP clients, private ORMs |
| Major risk | Shared coupling and changes affecting multiple apps | JARs duplicating container APIs or loader leaks on redeploy |

This describes class-loading scope **within a single Tomcat JVM**. Another Tomcat instance or another node behind a load balancer does not automatically see JARs or in-memory objects from this instance.

## 2. Position in Tomcat's classloader hierarchy

A standard Tomcat configuration uses loaders arranged as follows:

```mermaid
flowchart TB
    BOOT["Bootstrap loader<br/>Java platform classes"]
    SYS["System loader<br/>Tomcat bootstrap/JULI"]
    COMMON["Common loader<br/>CATALINA_BASE/lib<br/>CATALINA_HOME/lib"]
    WEB1["Webapp loader: /orders<br/>WEB-INF/classes + WEB-INF/lib"]
    WEB2["Webapp loader: /reports<br/>WEB-INF/classes + WEB-INF/lib"]
    BOOT --> SYS --> COMMON
    COMMON --> WEB1
    COMMON --> WEB2
```

Tomcat also supports optional **Server** and **Shared** classloaders. If `server.loader` or `shared.loader` is configured, they create additional branches to separate internal server classes from libraries shared only among web applications. In the default configuration, these roles are typically handled by the Common loader.

Distinguish among:

- **Bootstrap:** core Java classes, such as `java.lang.String`.
- **System:** classes on the startup classpath of the Tomcat process, such as bootstrap and JULI.
- **Common:** Tomcat libraries and shared libraries configured via `common.loader`.
- **Webapp:** a single application's classes in `WEB-INF/classes` and JARs in `WEB-INF/lib`.

Arrows represent parent/child loader relationships, not that every class lookup always searches the parent first. Tomcat's Webapp loader has its own delegation policy explained later.

## 3. Scope of CATALINA_HOME/lib and CATALINA_BASE/lib

Tomcat distinguishes two locations:

- `CATALINA_HOME`: the directory containing the Tomcat installation, binaries, and distributed libraries.
- `CATALINA_BASE`: the directory holding configuration, logs, webapps, work, and instance-specific libraries.

In `conf/catalina.properties`, the Common loader configuration usually looks like:

```properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar"
```

With this configuration, JARs in `CATALINA_BASE/lib` or `CATALINA_HOME/lib` are both used by the Common loader. That does **not** mean the two directories are independent namespaces: if the same class appears in multiple JARs of the same loader, search order can determine which copy gets loaded and produce unpredictable behavior.

Example of two instances sharing one installation:

```text
/opt/tomcat/                   CATALINA_HOME
  lib/                        Libraries from the Tomcat installation
/srv/tomcat-orders/            CATALINA_BASE for instance A
  conf/catalina.properties
  lib/postgresql-driver.jar
  webapps/orders.war
/srv/tomcat-reports/           CATALINA_BASE for instance B
  conf/catalina.properties
  lib/mysql-driver.jar
  webapps/reports.war
```

Each instance can manage its own drivers if launched with a different `CATALINA_BASE`. Do not modify or replace core JARs distributed by Tomcat in `CATALINA_HOME/lib` solely to suit a single application.

**Note:** Adding a JAR to Common `lib` while Tomcat is running does not mean the Common loader automatically picks it up. Changing the library set of a shared loader typically requires restarting the Tomcat instance.

## 4. Scope of WEB-INF/classes and WEB-INF/lib inside a WAR

A WAR has a typical layout:

```text
orders.war
├── index.html
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/orders/OrderServlet.class
    │   └── application.properties
    └── lib/
        ├── jackson-core-2.x.jar
        ├── jackson-databind-2.x.jar
        └── orders-domain.jar
```

In the `/orders` application, the Webapp ClassLoader finds application code in `WEB-INF/classes` and runtime dependencies in `WEB-INF/lib`. These JARs do not automatically become part of `/reports`'s classpath.

Two WARs can both contain `com.fasterxml.jackson.databind.ObjectMapper` at two different versions. If Tomcat loads them via two separate Webapp ClassLoaders, the two applications can upgrade independently. One web application cannot automatically load classes from another application's `WEB-INF/lib` using standard loaders.

This is useful for:

- JSON/HTTP client/ORM libraries managed by the application itself.
- Business libraries and domain modules.
- Libraries needing different versions across WARs.
- Libraries used only within a single web application's code.

However, even when JARs are private to an application, code must close threads, connection pools, and static registries when the Context stops so the old Webapp ClassLoader can be reclaimed after redeploy.

## 5. Class lookup order: local-first and parent-first

For **most regular classes**, Tomcat's Webapp ClassLoader defaults to searching the application's own classes and JARs before delegating to the parent loader. This is commonly called *webapp-first* or *local-first*.

A high-level view:

```mermaid
flowchart TD
    REQ["Webapp requests class load"]
    PLATFORM{"Java platform class<br/>or protected container API?"}
    PARENT["Prioritize loading from parent loader"]
    LOCAL["Search WEB-INF/classes<br/>then WEB-INF/lib"]
    FOUND{"Found?"}
    FALLBACK["Continue searching parent<br/>per Tomcat rules"]
    DONE["Return class or error"]
    REQ --> PLATFORM
    PLATFORM -->|"Yes"| PARENT --> DONE
    PLATFORM -->|"No"| LOCAL --> FOUND
    FOUND -->|"Yes"| DONE
    FOUND -->|"No"| FALLBACK --> DONE
```

Java platform classes and Jakarta EE APIs implemented by Tomcat have special delegation rules. You cannot place a different copy of `jakarta.servlet.Servlet` into a WAR to force Tomcat to swap the container's API.

You can configure a Context's loader to prioritize the parent for standard class lookups:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

When `delegate="true"`, classes from the parent loader can be selected before identically named classes in the WAR. This decision affects the entire application; dependencies must be tested before using it.

For example, both `CATALINA_BASE/lib` and `WEB-INF/lib` contain two copies of `org.example.util.Parser`. Under the default order, the webapp selects its own copy. When parent-first is enabled, the copy from Common may be chosen. Such a change can lead to `NoSuchMethodError` if code was compiled against a method only present in the other copy.

**Do not use delegation changes as a guesswork fix for classpath errors.** Identify the defining loader and actual JAR first.

## 6. Class visibility matrix

| Where the class lives | Tomcat internals | WAR A | WAR B |
|---|---|---|---|
| Java platform classes | Yes | Yes | Yes |
| Startup/System classpath | Yes | Usually yes via parent | Usually yes via parent |
| Common `lib` | Yes | Yes per delegation | Yes per delegation |
| Separate Shared loader (if configured) | Not by default for server-only code | Yes | Yes |
| `WAR A/WEB-INF/classes` | Not via normal parent lookup | Yes | No |
| `WAR A/WEB-INF/lib` | Not via normal parent lookup | Yes | No |
| `WAR B/WEB-INF/lib` | Not via normal parent lookup | No | Yes |

This matrix describes default scope, not a security ACL. Within the same JVM, code may reach objects through references or special APIs; classloader isolation **is not a security sandbox**. Do not deploy untrusted code relying solely on WAR separation and assume complete isolation.

A fundamental rule of delegation is that a parent loader does not automatically see classes residing only in a child loader. A Tomcat component in the Common/Server loader cannot arbitrarily call `Class.forName()` on a WAR-private class using its own loader. Mechanisms requiring application plugins must use an appropriate loader, typically via the Thread Context ClassLoader or an explicitly designed container integration.

## 7. Same class name does not mean same Java type

The JVM determines class identity by **binary name and defining classloader**. Consequently, two classes both named `com.example.api.Report` defined separately by two loaders are treated as two different types.

Diagnostic example:

```java
Class<?> first = loaderA.loadClass("com.example.api.Report");
Class<?> second = loaderB.loadClass("com.example.api.Report");

System.out.println(first.getName());
System.out.println(second.getName());
System.out.println(first == second);
System.out.println(first.getClassLoader());
System.out.println(second.getClassLoader());
```

If the two loaders define the class independently, `first == second` evaluates to `false`. However, two different loaders can also **delegate to the same parent loader**; in that case the result can be `true`. Looking only at the name of the loader requesting the class is not enough—you must look at the defining loader.

Common error when passing objects across classloader boundaries:

```text
java.lang.ClassCastException:
  com.example.api.Report cannot be cast to com.example.api.Report
```

Common scenarios causing this error:

- A JAR containing a shared API is loaded independently by a plugin loader and a webapp loader.
- A class with the same name appears in Common and in a WAR, and objects from the two loaders are exchanged.
- A framework creates child loaders for modules or plugins.
- A library uses a static registry in a parent loader that holds concrete objects from a child loader.

Good practice is to place **truly shared contract interfaces** in a loader where both sender and receiver see the exact same identity. Concrete implementations can reside in separate loaders if the plugin API allows. Do not move WAR-private implementation classes into Common just to dodge cast errors.

## 8. Servlet API, JSP, EL, and WebSocket: container-provided dependencies

Tomcat provides the Servlet API and the web APIs implemented by that Tomcat version. A WAR deployed to **standalone Tomcat** needs the API at compile time, but should not carry copies of container APIs/implementations into `WEB-INF/lib`.

Important namespaces:

| Tomcat | Servlet specification | Namespace |
|---|---|---|
| Tomcat 9.0 | Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.0 | Servlet 5.0 | `jakarta.servlet.*` |
| Tomcat 10.1 | Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11.0 | Servlet 6.1 | `jakarta.servlet.*` |

For a WAR targeting Tomcat 10.1, Maven example:

```xml
<packaging>war</packaging>

<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>
</dependencies>
```

Gradle equivalent:

```groovy
plugins {
    id 'java'
    id 'war'
}

dependencies {
    compileOnly 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    testImplementation 'jakarta.servlet:jakarta.servlet-api:6.0.0'
}
```

Maven's `provided` scope and Gradle's `compileOnly` make the API available at compile time while excluding it from the WAR's runtime libraries in standard builds. For Tomcat 9, the dependency must match `javax.servlet` and Servlet 4.0.

Java SE packages such as `javax.sql`, `javax.crypto`, or `javax.net` do not change to `jakarta.*` simply because the application runs on Tomcat 10+. Do not blindly replace every `javax.` string with `jakarta.` across a project.

## 9. When to place a JDBC driver in Tomcat lib?

JDBC clearly illustrates the difference between **code managed by Tomcat** and **code managed by the WAR**.

### Scenario A: DataSource managed by Tomcat/JNDI

If you declare a DataSource in Tomcat and the container is responsible for creating the connection pool, the driver generally needs to reside in a classloader visible to the component creating the pool. A common deployment approach is placing the JDBC driver in `CATALINA_BASE/lib` and then restarting Tomcat.

Example resource in a Context descriptor:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDb"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        maxTotal="30"
        maxIdle="10" />
</Context>
```

Passwords and connection secrets must be supplied through an appropriate environment security mechanism, not stored directly in examples or source control. The example above illustrates declaration syntax, not a complete production configuration.

In the application:

```java
Context initial = new InitialContext();
DataSource source = (DataSource) initial.lookup(
    "java:comp/env/jdbc/OrdersDb"
);

try (Connection connection = source.getConnection()) {
    // Query data.
}
```

`javax.sql.DataSource` and `java.sql.Connection` belong to Java SE. The application does not need to package the JDBC API; it only needs the driver in the right classloader for the component initializing the pool. Confirm the `factory`, driver, Resource declaration, and corresponding provider for your actual Tomcat version.

### Scenario B: Pool managed by the application

If the WAR initializes HikariCP or a similar pool itself, the driver can usually be placed in `WEB-INF/lib` alongside the pool and business code. On redeploy, the application must close the pool and release resources.

Do not place the driver in both Common `lib` and the WAR out of habit. Determine **who creates the DataSource/pool** and which loader needs to see the driver. Driver discovery by `DriverManager` via `ServiceLoader` is also affected by the TCCL and how the library registers the driver.

## 10. Libraries that should stay private in WEB-INF/lib

Libraries should generally remain in the WAR when they are used directly by the application and do not need container access:

- JSON serializers/deserializers such as Jackson.
- Application HTTP clients.
- Application-managed ORM and persistence integration.
- Application-specific validation or mapping libraries.
- Domain modules and internal business libraries.
- Application logging facades/providers, per the chosen logging architecture.

For example, `/orders` uses Jackson version A while `/reports` uses version B. When the two WARs package their own copies and use separate webapp loaders, they can be deployed independently, provided those shared Jackson classes are not exposed in an interface between the two loaders.

Not every JAR with `jakarta` or `javax` in its name is provided by Tomcat. Know precisely which specifications Tomcat implements. For instance, Tomcat is not a full Jakarta EE server and does not automatically provide every library applications commonly use.

## 11. When should you intentionally share a library in Common/Shared?

Sharing may make sense when:

- A Tomcat component must load the class directly, such as a driver for a container-managed pool.
- Multiple applications must use the same library copy with a well-defined compatibility contract.
- The operations team wants to control library versions through per-Tomcat-instance configuration.
- A container extension must be present before applications are deployed.

However, consider the costs:

| Criterion | Shared in Common/Shared | Packaged per WAR |
|---|---|---|
| Version control | Centralized | Per application release |
| Upgrade blast radius | Potentially multiple applications | Usually a single application |
| Restart requirement | Usually instance restart | Usually WAR redeploy |
| Ability to run multiple versions | Limited within the same loader | Good via separate webapp loaders |
| Dependency tracking | Must manage both server image and WARs | Primarily via the WAR's SBOM/dependency tree |
| Classloader leak risk | Shared static registries can retain webapp objects | Application threads/resources can retain old loaders |

If you want to **share only across WARs without exposing libraries to internal server components**, you can configure `shared.loader` per your Tomcat version's documentation. In the default configuration, Shared and Server loaders are usually not split; Common handles the shared role.

Once a JAR is in a shared loader, updating it must be tested against **all dependent applications**. Manage it as part of the Tomcat instance release, with versioning and its own rollback plan.

## 12. Checking for duplicate JARs and transitive dependencies

Unintended JARs in a WAR are usually caused by transitive dependencies pulling in container APIs or libraries ops already placed in Common.

With Maven:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=jakarta.servlet:jakarta.servlet-api
mvn package
jar tf target/orders.war
```

With Gradle and the `war` plugin:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.servlet-api --configuration runtimeClasspath
./gradlew war
jar tf build/libs/orders.war
```

Checking for container API JARs in a WAR on Linux:

```bash
jar tf target/orders.war | grep -Ei \
  'WEB-INF/lib/.*(servlet-api|jakarta.servlet|catalina|coyote)'
```

On Windows PowerShell:

```powershell
jar tf .\target\orders.war |
  Select-String 'WEB-INF/lib/.*(servlet-api|jakarta.servlet|catalina|coyote)'
```

These commands are filename filters for early detection. They will not catch duplicate classes when JARs are renamed or *shaded*. If in doubt, inspect the bytecode/JAR contents and dependency sources.

If `jakarta.servlet-api.jar` is found in a WAR deployed to Tomcat 10.1, fix the Maven scope/Gradle configuration or exclusions and rebuild. If library classes appear in both Common and the WAR, decide on a single version owner and then verify the actual runtime loader.

## 13. Identifying where a class was loaded from

When an application loads the wrong library version, print the defining loader and bytecode source:

```java
Class<?> type = com.example.orders.OrderService.class;

ClassLoader loader = type.getClassLoader();
CodeSource source = type.getProtectionDomain().getCodeSource();

System.out.println("Class: " + type.getName());
System.out.println("Loader: " + loader);
System.out.println(
    "Source: " + (source == null ? "<unknown>" : source.getLocation())
);
```

Note that `getClassLoader()` can return `null` for platform classes loaded by the Bootstrap loader. `CodeSource` can also be `null`, so check before accessing it.

At runtime, compare the actual URL/JAR against:

- `CATALINA_BASE/lib` and `CATALINA_HOME/lib`.
- `WEB-INF/classes` and `WEB-INF/lib` of the specific Context.
- Any `shared.loader`/`server.loader` if declared.
- The WAR contents actually deployed by the pipeline.
- Versions on the compile classpath and runtime classpath.

With a JVM supporting `jcmd`, you can inspect loaders:

```bash
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
```

Diagnostic commands depend on the JDK version. Verify with `jcmd <pid> help` before running. Enable class-loading logs only during the investigation window because output can be very large.

## 14. Which scope do resources and ServiceLoader follow?

JARs contain not only `.class` files, but also configurations, resource bundles, and service provider descriptors under `META-INF/services`. Resource lookup order is also influenced by classloaders.

Example locating all files with the same name:

```java
ClassLoader loader =
    Thread.currentThread().getContextClassLoader();

Enumeration<URL> urls = loader.getResources("application.properties");
while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
```

If both Common and the WAR contain `application.properties`, code calling `getResource()` may pick one of the copies depending on the loader and delegation order. When debugging, `getResources()` helps identify all candidate URLs.

`ServiceLoader` can use the **Thread Context ClassLoader (TCCL)** to discover implementations. Libraries in a parent loader sometimes need the TCCL pointing to the Webapp ClassLoader to see application providers.

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(appLoader);
    // Operation needing to locate application providers or resources.
} finally {
    thread.setContextClassLoader(previous);
}
```

Do not change the TCCL and forget to restore it. Long-lived thread pools can retain references to old Webapp ClassLoaders and prevent the application from being reclaimed by the garbage collector after undeploy.

## 15. Redeploy, reload, and memory leaks

When a WAR is redeployed, Tomcat creates a new Webapp ClassLoader for the new application version. The old loader is only reclaimed by GC when no live references remain.

Sources retaining old classloaders:

- Executors/threads/schedulers created by the application that were not stopped.
- Webapp `ThreadLocal` values attached to long-lived thread pools.
- TCCL pointing to the old Context's loader.
- Globally registered JDBC drivers or pools that were not closed.
- Static registries/caches in Common libraries holding application objects or callbacks.
- Logging frameworks spawning background threads or unregistered callbacks.

If a static map in a Common library holds objects from a WAR, that map can outlive the WAR and retain the entire old classloader. That is one reason to avoid storing application-specific objects in global registries without cleanup.

The resource cleanup workflow in `ServletContextListener.contextDestroyed()` or a framework lifecycle should stop accepting work, close executors/pools/clients, unregister application-owned listeners/drivers, clear ThreadLocals, and release appropriate references. Do not assume Tomcat automatically cleans up all resources or that reload clears classes in Common.

## 16. Symptom-based troubleshooting

| Symptom | Possibilities to check | Action |
|---|---|---|
| `ClassNotFoundException` when container creates DataSource | Driver is only in the WAR while the pool is in the container loader | Place the driver in a loader visible to the factory; check Resource configuration |
| `NoClassDefFoundError` when calling a library | Missing runtime dependency or previous class initialization failed | Check the WAR, `Caused by`, and dependency tree |
| `NoSuchMethodError` | Compiled against one version but runtime loaded another | Print CodeSource and defining loader |
| `ClassCastException` with same class name | Two defining loaders hold two incompatible class copies | Compare Class objects and loaders on both sides |
| `ServiceConfigurationError` | Provider invisible via TCCL or invalid descriptor | Check `META-INF/services`, loaders, and API interface |
| Library replaced in Common but app still uses old copy | Common loader has not been recreated | Restart the right Tomcat instance; verify the JAR |
| One WAR works while another fails after Common update | Shared library changed the version a dependent app relies on | Revert the shared copy or move the dependency into the WAR |
| Heap grows after each redeploy | Old Webapp ClassLoader still retained | Thread dump, heap dump, TCCL, global registries, and cleanup |
| WAR contains `javax.servlet` on Tomcat 10+ | Incompatible namespace | Migrate to Jakarta and use the proper dependency scope |

Read stack traces **from the root cause**, especially `Caused by` lines. A classloader-related error may only surface when a Servlet/Listener initializes, even though the outer message is a generic startup error.

## 17. Lab exercise: two WARs using two library versions

This lab can be run on a test Tomcat instance:

1. Prepare two WARs, `orders.war` and `reports.war`; each WAR uses a different version of the same utility library.
2. Place the JAR in each WAR's `WEB-INF/lib` and deploy both simultaneously.
3. Create a test endpoint in each WAR printing the class name, defining loader, and CodeSource of the library.
4. Verify the two endpoints load the library from their respective WARs, then redeploy each WAR one by one.
5. Place a third library version into a Common directory **on the test Tomcat**, restart the instance, and re-check the output with default delegation order.
6. In the test environment, change `delegate` on one Context and observe which library version gets selected.
7. Clean up the test configuration, restore the original JAR set, and document the before/after results.

The expected outcome is that learners determine **where classes are defined** and **the impact of delegation** from actual runtime output, rather than inferring solely from JAR names on the filesystem. Do not modify Common libraries or delegation in production to experiment.

## 18. Packaging and production deployment checklist

- [ ] Clarify whether the artifact is a WAR for standalone Tomcat or an embedded Tomcat application; dependency scopes differ between the two models.
- [ ] Verify `CATALINA_HOME`, `CATALINA_BASE`, and `common.loader` of the target instance.
- [ ] Confirm which libraries the container needs to load directly and which belong only to the application.
- [ ] Place business libraries in `WEB-INF/lib` unless there is a clear sharing rationale.
- [ ] Do not package Servlet/JSP/EL/WebSocket APIs already provided by Tomcat.
- [ ] Use `provided` or `compileOnly` for the right version of the Servlet API.
- [ ] Choose the right `javax`/`jakarta` Servlet namespace for the target Tomcat.
- [ ] For container JNDI DataSources, check which classloader sees the JDBC driver.
- [ ] Do not leave duplicate libraries in Common and the WAR without evaluating version/class identity risks.
- [ ] Inspect the dependency tree, WAR contents, and JARs in server `lib`.
- [ ] Print classloader/CodeSource when linkage errors or version mismatches occur.
- [ ] Check TCCL and ServiceLoader when plugins/providers are not discovered.
- [ ] Test restarts/redeploys and close executors and resources to prevent classloader leaks.
- [ ] Document which applications depend on shared JARs before upgrading a Tomcat instance.
- [ ] Have a rollback plan covering WARs, shared libraries, and loader configuration.

JAR placement defines the blast radius of a dependency. **`WEB-INF/lib` favors independence for each web application**, while **Tomcat `lib` places libraries in the scope of the container and sharing applications**. Choosing placement based on which component actually needs to load the class, combined with proper dependency scopes, runtime classloader verification, and resource lifecycle management, reduces version conflicts, deployment failures, and memory leaks in Tomcat.
