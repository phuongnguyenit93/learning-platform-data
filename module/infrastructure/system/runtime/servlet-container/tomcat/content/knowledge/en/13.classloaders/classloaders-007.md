# ClassNotFoundException, NoClassDefFoundError, and Their Different Causes

In Java web applications running on Apache Tomcat, missing-class errors often appear when deploying a WAR, when a Servlet processes its first request, or after upgrading dependencies. The two most frequently confused messages are `ClassNotFoundException` and `NoClassDefFoundError`. Both indicate that the JVM cannot use a class, yet they represent **different situations in class loading, linking, and initialization**. The fix also depends on whether the class is missing from runtime, invisible to the classloader, or failed during initialization.

This lesson focuses on Tomcat's classloader mechanism, WAR/JAR layout, runtime dependencies, and a workflow for tracing root causes from stack traces. The goal is to determine **which class needs to be found**, **which classloader is searching**, **which phase failed**, and **what change caused runtime to differ from the build environment**.

## 1. Quick comparison of the two errors

| Criterion | `ClassNotFoundException` | `NoClassDefFoundError` |
|---|---|---|
| Java type | Checked exception; extends `ReflectiveOperationException` | `Error`; extends `LinkageError` |
| Typical situation | An API was asked to look up a class by name and could not find it | The JVM lacks a required class definition during linking/usage, or the class previously failed initialization |
| Common locations | `Class.forName()`, `ClassLoader.loadClass()`, plugin/reflection mechanisms | `new`, accessing a class/field/method, dependency linking, or subsequent usage after a `<clinit>` failure |
| Message format | `java.lang.ClassNotFoundException: com.acme.feature.ReportPlugin` | `java.lang.NoClassDefFoundError: com/acme/pdf/PdfRenderer` or `Could not initialize class ...` |
| First troubleshooting step | Check class name, invoked loader, and JAR placement | Check whether the class/dependency actually exists at runtime and read `Caused by` and the first error |
| Can it be caused by classloader isolation? | Yes | Yes |

**There is no rule saying "exceptions happen at compile time and errors happen at runtime."** Both can occur at runtime. A `ClassNotFoundException` can also appear inside the cause chain of a `NoClassDefFoundError` or a deploy error wrapped by the container/framework. Always read the entire stack trace, including `Caused by`.

One particularly important case: **`NoClassDefFoundError: Could not initialize class ...` does not necessarily mean a missing `.class` file.** The class may have been found and loaded successfully, yet its static initializer threw an exception on a prior use.

## 2. What does the JVM do when encountering a class?

Using a class involves several high-level steps:

```mermaid
flowchart LR
    A[Code requests class] --> B[Loading: locate bytecode and create Class]
    B --> C[Linking: verify, prepare, resolve]
    C --> D[Initialization: run static initializer]
    D --> E[Use class]
    B --> F[ClassNotFoundException from name-based load API]
    C --> G[LinkageError such as NoClassDefFoundError]
    D --> H[ExceptionInInitializerError or original error]
    H --> I[Later use may throw NoClassDefFoundError]
```

- **Loading:** the classloader finds the class definition by binary name, e.g., `com.acme.pdf.PdfRenderer`, reads bytecode, and creates the `Class` object.
- **Linking:** the JVM verifies bytecode, allocates static structures, and resolves references to related classes, interfaces, fields, or methods. Resolution can occur lazily rather than resolving all references immediately upon load.
- **Initialization:** the JVM runs `<clinit>` generated from static field initializers and static blocks when the class first needs initialization. A failure in this step can mark the class as failed initialization within that classloader.

`ClassLoader.loadClass(name)` in its standard call only requests loading the class; it **does not run static initializers by default**. Conversely, the single-argument `Class.forName(name)` typically requests class initialization. The `Class.forName(name, false, loader)` overload allows locating a class without actively initializing it. This distinction is very useful when diagnosing errors that occur only inside static initializers.

## 3. ClassNotFoundException: failing to find a class by name

For example, an application allows enabling an optional plugin by class name:

```java
String pluginClassName = "com.example.plugins.AuditExporter";

try {
    Class<?> pluginClass = Class.forName(pluginClassName);
    Object plugin = pluginClass.getDeclaredConstructor().newInstance();
} catch (ClassNotFoundException e) {
    // Class name or JAR location does not match the active classloader.
    throw new IllegalStateException("Failed to load plugin: " + pluginClassName, e);
}
```

If `AuditExporter.class` is not within the scope visible to this classloader, the API throws `ClassNotFoundException`.

Common causes:

1. The class name in configuration or `web.xml` has a wrong package, wrong casing, or was renamed during refactoring.
2. The JAR containing the class was not packaged into the WAR or is absent from the runtime classpath.
3. The JAR resides in another classloader invisible to the classloader performing the lookup.
4. A plugin library uses its own classloader without adding the plugin path to that loader.
5. Differences between developer machines and Linux production: filenames or resources are case-sensitive.

Example log:

```text
java.lang.ClassNotFoundException: com.example.plugins.AuditExporter
    at org.apache.catalina.loader.WebappClassLoaderBase.loadClass(...)
    at java.lang.Class.forName(...)
    at com.example.plugins.PluginRegistry.load(...)
```

Here, the first line states the class looked up by name; the stack trace shows `WebappClassLoaderBase` and plugin logic participated in the lookup. Inspect the WAR of the **exact application** receiving the request, along with the location of plugin JARs.

`ClassNotFoundException` is a checked exception, so when calling an API declared to throw it, source code must handle it or declare `throws`. This differs from `NoClassDefFoundError`, which is an `Error` and should not normally be caught to keep running the application as if nothing failed.

## 4. NoClassDefFoundError: required class is unavailable

Suppose `ReportService` was compiled against `pdf-engine.jar`:

```java
import com.acme.pdf.PdfRenderer;

public class ReportService {
    public byte[] generate(Report report) {
        PdfRenderer renderer = new PdfRenderer();
        return renderer.render(report);
    }
}
```

During the build, the compiler sees `PdfRenderer`. However, if the WAR running on Tomcat omits that library and the class is also absent from the appropriate parent classloader, when the JVM needs to resolve the reference you may see:

```text
java.lang.NoClassDefFoundError: com/acme/pdf/PdfRenderer
    at com.example.ReportService.generate(ReportService.java:...)
Caused by: java.lang.ClassNotFoundException: com.acme.pdf.PdfRenderer
    at org.apache.catalina.loader.WebappClassLoaderBase.loadClass(...)
```

The slash-separated name in `NoClassDefFoundError` is the JVM internal name representation, corresponding to `com.acme.pdf.PdfRenderer`. The dot-separated name in `ClassNotFoundException` is the standard Java binary name.

In this situation, **the directly calling class `ReportService` may exist intact**. The truly missing class is `PdfRenderer` or another dependency referenced by `ReportService`. Fix it by ensuring runtime dependencies are packaged and visible to the appropriate classloader; copying `ReportService.class` again will not resolve the root cause.

A `NoClassDefFoundError` can also appear when the JAR containing the class exists yet a class it depends on is missing, when binary compatibility is broken, or after a class was found but its initialization failed. Do not infer solely "file not found" from the error name.

## 5. Tricky case: the class exists, yet static initialization failed

Consider the following class:

```java
package com.example.config;

public final class Settings {
    static {
        if (Boolean.getBoolean("demo.failInit")) {
            throw new IllegalStateException("Invalid configuration");
        }
    }

    public static String mode() {
        return "ready";
    }
}
```

If run with `-Ddemo.failInit=true`, when the class is initialized for the first time, the JVM runs the static block and hits `IllegalStateException`. The initial failure may be wrapped in:

```text
java.lang.ExceptionInInitializerError
Caused by: java.lang.IllegalStateException: Invalid configuration
```

After this failure, the JVM marks the class as failed initialization for the active defining classloader. Subsequent uses of the class within the same classloader can produce:

```text
java.lang.NoClassDefFoundError: Could not initialize class com.example.config.Settings
```

Here `Settings.class` **is present** and has already been loaded. Adding the JAR again will not fix the problem. Track down the **very first failure**, usually in startup logs or the first request, to see which database, secret, configuration, or resource caused the static initializer to fail.

In a Tomcat environment, class initialization errors often relate to static fields opening connections, reading config files, loading native libraries, or calling services from a static block. Avoid heavy I/O and unstable dependencies inside static initializers; initialize resources via the application lifecycle with clear logging, timeouts, cleanup, and error messages.

## 6. Tomcat classloader boundaries

Tomcat separates the container's classloader from web applications' classloaders. A simplified structure is:

```mermaid
flowchart TD
    J[Bootstrap / platform classes] --> S[System classloader]
    S --> C[Common classloader: Tomcat lib]
    C --> W1[WebappClassLoader: orders.war]
    C --> W2[WebappClassLoader: catalog.war]
    W1 --> L1[WEB-INF/classes and WEB-INF/lib]
    W2 --> L2[WEB-INF/classes and WEB-INF/lib]
```

Regarding class placement:

| Location | Role and visibility |
|---|---|
| `WEB-INF/classes` of a WAR | Classes defined by that application, scoped to the web application |
| `WEB-INF/lib/*.jar` of a WAR | Libraries dedicated to that web application |
| `$CATALINA_BASE/lib` | Additional libraries for the instance's Common classloader per standard config |
| `$CATALINA_HOME/lib` | Shared libraries of the Tomcat installation |
| `WEB-INF/lib` of another WAR | Not automatically visible to the current application |

Tomcat's web application classloader has specialized delegation rules. For regular application classes, Tomcat defaults to searching `WEB-INF/classes` and `WEB-INF/lib` before searching most parent libraries; Java SE classes and certain container-managed APIs follow parent-first rules. The `delegate="true"` option alters webapp delegation order, but should not be enabled casually as a cure-all for classpath errors.

**A library in the Common loader cannot arbitrarily reference classes residing only in a child webapp loader.** Conversely, a webapp can use permitted shared libraries from its parent. Two webapps containing the same JAR in `WEB-INF/lib` can load two independent class definitions, even with identical names and bytecode.

### 6.1. Example: wrong servlet-class or missing dependency

In `web.xml`:

```xml
<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.web.ReportServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
```

If `ReportServlet.class` is missing from `WEB-INF/classes` and the WAR's JARs, Tomcat fails to load the Servlet while initializing the Context. If `ReportServlet` exists yet its superclass or interface is missing, the error may instead be `NoClassDefFoundError` when the JVM links the class.

`load-on-startup` causes the issue to surface at deploy time rather than waiting for the first request, though it does not fix the error itself. Read the full deploy log to see whether the failure is in the Servlet class, a dependency, or a static initializer.

### 6.2. Example: JDBC driver and JNDI DataSource

If the application opens JDBC connections using a driver it manages itself, the driver is usually packaged in `WEB-INF/lib`. If Tomcat manages the `DataSource` via JNDI and initializes the pool at the container tier, ensure the driver is visible to the classloader creating the pool; a common deployment pattern is placing the JDBC driver in `$CATALINA_BASE/lib` or `$CATALINA_HOME/lib` per instance design.

Example resource configuration:

```xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal:5432/orders"
          username="orders_runtime" />
```

If Tomcat cannot see `org.postgresql.Driver`, you may hit `ClassNotFoundException` or a resource/pool error wrapping that cause. Note that `javax.sql.DataSource` is a Java SE API and therefore keeps the `javax.sql` namespace on Jakarta-based Tomcat versions; do not change it to `jakarta.sql.DataSource`.

Do not copy all application dependencies into Tomcat's `lib` directory: lifting application libraries into the Common loader can cause version conflicts across multiple WARs and make independent upgrades harder.

### 6.3. Thread Context ClassLoader (TCCL)

Some frameworks and SPI mechanisms use the current thread's classloader:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
Class<?> type = Class.forName("com.example.spi.PluginImpl", false, loader);
```

The TCCL allows library code at the shared tier to locate web application providers when properly configured. However, if a manually spawned thread, a shared Executor thread, or a callback does not hold the right TCCL, the class may not be found even though the JAR resides in the WAR. Mechanisms such as `ServiceLoader`, driver SPIs, logging providers, and framework plugins are particularly sensitive to which loader is active.

Do not change the TCCL on shared threads and forget to restore its previous value; doing so can cause cross-application failures or retain references to an old webapp classloader after redeploy.

## 7. Wrong Servlet API namespace: javax vs. jakarta

A practical cause when migrating from Tomcat 9 to Tomcat 10 and later is that the Servlet API namespace changed from `javax.servlet.*` to `jakarta.servlet.*`.

Example legacy application declaration:

```java
import javax.servlet.http.HttpServlet;

public class LegacyServlet extends HttpServlet {
}
```

If an old WAR is dropped unchanged onto Tomcat 10+ without migration, the JVM cannot find the superclass `javax.servlet.http.HttpServlet` in the Jakarta runtime and reports:

```text
java.lang.NoClassDefFoundError: javax/servlet/http/HttpServlet
```

This is not merely a missing-JAR issue. The application and all related libraries must be compatible with the Servlet API provided by the container. Do not try to fix it by stuffing multiple versions of `javax.servlet-api` and `jakarta.servlet-api` into the same WAR; that invites type/API conflicts and incompatible behavior.

With Maven, the Tomcat-provided Servlet API is usually declared with `provided` scope. The following example targets **Tomcat 10.1 (Jakarta Servlet 6.0)**:

```xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
```

This is an example of **dependency scope**, not a complete `pom.xml`. For Tomcat 10.0, Tomcat 11, or another branch, select the Servlet API version matching your target container and update dependencies accordingly.

## 8. WAR packaging and dependency scope

Standard WAR layout typically includes:

```text
orders.war
├── index.jsp
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/web/ReportServlet.class
    └── lib/
        ├── pdf-engine-2.1.jar
        └── jackson-databind-....jar
```

Errors often occur when a dependency is present on the compile classpath yet excluded from the runtime artifact:

- Maven uses `provided` for a library that Tomcat does **not** provide, such as an application-specific parser/driver.
- Gradle uses `compileOnly` instead of `implementation` for a library needed at runtime.
- A packaging plugin accidentally omits a required transitive dependency or has overly broad exclusions.
- An outdated WAR, a WAR missing libraries, or an artifact built from a different profile was copied to the server.
- A dependency was shaded/relocated while reflection configs or `META-INF/services` still reference pre-relocation class names.
- A JAR sits in an arbitrary directory outside `WEB-INF/lib` without any classloader loading it.

Inspect the deployed WAR directly rather than checking only the dependency tree on the build machine:

```bash
jar tf orders.war | grep '^WEB-INF/'

# Check whether the expected JAR is inside the WAR:
jar tf orders.war | grep 'WEB-INF/lib/pdf-engine'

# If the WAR has been exploded into the application directory:
jar tf /srv/tomcat/orders/webapps/orders/WEB-INF/lib/pdf-engine-2.1.jar \
    | grep 'com/acme/pdf/PdfRenderer.class'
```

The first command only lists entries in the WAR; it does not automatically list classes *inside* JARs nested under `WEB-INF/lib`. To inspect a specific class inside a nested JAR, open/extract that JAR or inspect the exploded WAR directory as shown above.

Inspect dependency resolution:

```bash
# Maven: identify version, scope, and included or excluded dependencies
mvn dependency:tree

# Gradle: view runtime dependencies of the module producing the WAR
./gradlew dependencies --configuration runtimeClasspath
```

In production, Maven/Gradle may not be installed. Use artifact manifests/checksums and the actual WAR structure to compare against the expected build.

## 9. Related errors requiring different handling

Not every classloading error is `ClassNotFoundException` or `NoClassDefFoundError`.

| Error | Likely cause clue | Verification step |
|---|---|---|
| `NoSuchMethodError` | Class exists, but runtime method/signature differs from compile time | Compare JAR version containing the class against the dependency tree |
| `NoSuchFieldError` | Field was changed or is missing at runtime | Check binary compatibility and actual JARs |
| `UnsupportedClassVersionError` | Bytecode was compiled for a newer Java than the running JVM | Verify `java.version` of the exact Tomcat process and build Java target |
| `ClassCastException` | Two incompatible types; sometimes identical FQCN defined by two classloaders | Log defining classloaders of both objects/types |
| `LinkageError: loader constraint violation` | Same type name resolved inconsistently across loaders | Inspect duplicate JARs and Common/webapp boundaries |
| `ExceptionInInitializerError` | Static initializer threw an exception during initialization | Find `Caused by` of the first failure |
| `ServiceConfigurationError` | SPI provider missing, unloadable, or not a valid subtype | Check `META-INF/services`, TCCL, and SPI version |
| `UnsatisfiedLinkError` | Native library missing, wrong architecture, or failed to load | Check `java.library.path` and library/OS architecture |
| `InaccessibleObjectException` | Reflection restricted by the Java module system | Identify module/package and fix library or controlled module-open flags |

For example, `NoSuchMethodError` can occur when Tomcat loads an older copy of a library from the Common loader while application code was compiled against a newer copy. Adding that same JAR to the WAR may not resolve it if the loader prioritizes another copy. Determine **where the class is actually loaded from** and remove the conflict.

## 10. Diagnostic workflow from stack traces

A repeatable workflow prevents misguided classpath edits:

1. **Capture the first failure:** identify whether it occurred at deploy, startup, or first request; locate the initial exception before retries. For `Could not initialize class`, prioritize finding the earlier `ExceptionInInitializerError` or preceding exception.
2. **Identify the missing or failing-init class:** extract the binary name from the message; inspect `Caused by` sections and dependent classes appearing in the trace.
3. **Identify the loader:** WebappClassLoader, Common loader, TCCL, custom plugin loader, or bootstrap/platform. A class present on the machine still cannot be loaded by the wrong loader.
4. **Identify the artifact and environment:** which WAR, Context, Tomcat instance, and Java version; verify the build ID and checksum of the running WAR.
5. **Inspect packaging:** check `WEB-INF/classes`, `WEB-INF/lib`, and Tomcat's `lib` directories; compare dependency scopes with the runtime artifact.
6. **Check version/API compatibility:** spot JAR version conflicts, Java bytecode levels, `javax`/`jakarta` mismatches, and SPI providers.
7. **Apply minimal fix:** move the dependency to the appropriate classloader or fix configuration/initializers; build and deploy a clearly versioned artifact.
8. **Verify:** restart/redeploy procedurally, confirm successful application startup, smoke-test relevant endpoints, and monitor post-release logs and metrics.

```mermaid
flowchart TD
    A[Receive classloading stack trace] --> B{Primary message?}
    B -->|ClassNotFoundException| C[Check class name, loader, runtime JARs]
    B -->|NoClassDefFoundError| D{Could not initialize class?}
    D -->|Yes| E[Find first static initializer failure]
    D -->|No| F[Check missing dependencies and linkage]
    C --> G[Compare WAR and Tomcat classloaders]
    E --> H[Fix initializer config/I-O/dependencies]
    F --> G
    G --> I[Check versions, scopes, and Java/API compatibility]
    H --> J[Controlled build + deploy]
    I --> J
    J --> K[Readiness, smoke tests, and log verification]
```

### 10.1. Seeing where a class is loaded from

When a class still loads yet duplicate JARs or the wrong loader is suspected, add controlled diagnostics:

```java
Class<?> type = Class.forName(
        "com.acme.pdf.PdfRenderer",
        false,
        Thread.currentThread().getContextClassLoader());

ClassLoader definingLoader = type.getClassLoader();
java.security.CodeSource source = type.getProtectionDomain().getCodeSource();

System.out.println("loader=" + definingLoader);
System.out.println("codeSource=" +
        (source == null ? "(not available)" : source.getLocation()));
```

`Class.getClassLoader()` can return `null` for classes defined by the bootstrap loader. `CodeSource` may also be unavailable for certain classes; never use the snippet above to print the entire classpath or production secrets. If `Class.forName` here already throws `ClassNotFoundException`, inspect the selected TCCL instead of assuming the JAR is missing everywhere.

On Java 9+, you can enable bounded class-load logging while reproducing the error:

```text
-Xlog:class+load=info
```

On Java 8, the legacy flag is `-verbose:class`. These logs can be very large; enable them only in an appropriate diagnostic environment or bounded window, then disable them once the class source is confirmed.

### 10.2. Verifying the JVM of the exact Tomcat instance

A host may have multiple JDKs installed. `java -version` in a terminal does not prove the Tomcat service uses the same version. On Linux, after finding the exact PID:

```bash
readlink -f /proc/24680/exe
jcmd 24680 VM.version
jcmd 24680 VM.command_line
```

Replace `24680` with the actual PID. Some `jcmd` commands require the permissions of the user running Tomcat. `jcmd <PID> help` lists available diagnostic commands; do not assume every JVM supports the exact same command set. Avoid dumping all system properties or environment variables to log systems because they may contain credentials.

## 11. Real-world scenarios in Tomcat

| Symptom | High-probability cause | First check |
|---|---|---|
| Deploy reports `ClassNotFoundException` for servlet class | Wrong `servlet-class`, missing `.class`, or missing JAR in WAR | Compare `web.xml`/annotations with `WEB-INF/classes` and JARs |
| First request reports `NoClassDefFoundError` for PDF/JSON library | Dependency present at compile time but missing at runtime | Check nested JARs in WAR and dependency scopes |
| Subsequent requests report `Could not initialize class` | Static initializer failed during first initialization | Find the first `ExceptionInInitializerError` and `Caused by` |
| JNDI DataSource cannot be created due to JDBC driver | Driver absent from pool's loader | Check driver in Tomcat `lib`, JNDI config, and pool logs |
| Upgrading Tomcat 9 to 10+ hits missing `javax/servlet/...` | WAR/libraries not migrated to Jakarta | Check application's target Servlet API against Tomcat |
| Same FQCN cannot be cast after redeploy | Old and new classloaders coexist | Log defining loaders; check threads/static caches holding old classloader |
| Fails on only one backend node in a cluster | WAR/JAR/config/JDK drifted on that node | Compare artifact checksums, startup logs, and Java versions across nodes |
| Plugin runs in terminal yet fails in Tomcat | Different runtime classpath/TCCL/classloader | Check plugin loader, class source, and WAR structure |

### 11.1. Classloader leaks after redeploy

Each time a web application is redeployed, Tomcat can create a new webapp classloader. If self-created threads, `ThreadLocal` values, schedulers, JDBC driver registrations, static caches in the Common loader, or callbacks retain references to classes/objects of the previous deployment, the old classloader may not be freed. Beyond Metaspace growth, this can also cause type identity errors and references to stale code.

Design cleanup inside `ServletContextListener.contextDestroyed()` or the framework's lifecycle: stop threads/Executors, close pools, unregister appropriate listeners/drivers, and release resources. Do not mix objects from two webapp generations when passing through shared components. If Tomcat logs warnings that a web application started a thread and failed to stop it, fix the cause of the leak instead of simply increasing Metaspace.

### 11.2. Why does a restart sometimes make the error vanish temporarily?

A restart creates a fresh process/JVM and resets classloaders to their initial state. It can temporarily make errors caused by failed class initialization or classloader leaks disappear; however, if the artifact or configuration remains wrong, the error will recur the next time the class is loaded or initialized. Thus, a restart is only a temporary recovery step in some incidents, not a substitute for root-cause analysis.

## 12. Fixes to avoid

- **Copying every JAR into `$CATALINA_HOME/lib`:** can cause one application's libraries to affect all other WARs and heighten version conflict risks.
- **Adding `servlet-api.jar` to the WAR just because a class is missing:** Tomcat provides the Servlet API; choose the right namespace/version, especially when upgrading to Tomcat 10+.
- **Catching `NoClassDefFoundError` and continuing to serve requests:** missing classes or initialization failures normally leave features unable to run safely; fail clearly, diagnose, and fix the artifact/config.
- **Reading only the error name and skipping `Caused by`:** makes it easy to confuse a missing dependency with a failed static initializer or an invisible loader.
- **Toggling `delegate` or global TCCL out of guesswork:** can alter JAR selection and break multiple other applications.
- **Swapping JDKs or just restarting without inspecting artifacts:** may mask the error on a test run without proving the root cause was fixed.

## 13. Self-check exercises

**Scenario A.** `Class.forName("com.example.plugins.InventoryPlugin")` throws `ClassNotFoundException`, yet the plugin JAR exists on the server. Determine which loader the API uses, which WAR's `WEB-INF/lib` contains the JAR, and whether a separate plugin classloader/TCCL is involved.

**Scenario B.** `ReportService` runs in the IDE, yet the WAR on Tomcat throws `NoClassDefFoundError: com/acme/pdf/PdfRenderer`. Compare compile/runtime dependency scopes, the deployed WAR contents, and libraries from the Common loader; check which JAR contains the actual dependent class.

**Scenario C.** Startup hits `ExceptionInInitializerError` from failing to read a config file; subsequent requests throw `Could not initialize class com.example.config.Settings`. Locate and fix the initial I/O error, avoid placing fragile config loading in a static initializer, and perform a controlled deploy/restart.

**Scenario D.** Only Tomcat 10 hits `NoClassDefFoundError: javax/servlet/Filter`, while Tomcat 9 runs fine. Confirm the application and all related Servlet libraries have migrated to the Jakarta namespace, and ensure the Servlet API dependency has the right scope.

## 14. Diagnostic checklist before closing an incident

- [ ] Clearly distinguished `ClassNotFoundException`, `NoClassDefFoundError`, and `ExceptionInInitializerError`.
- [ ] Found the very first failure and full `Caused by` chain.
- [ ] Confirmed whether the class itself is missing, a dependency is missing, or class initialization failed.
- [ ] Identified the classloader searching for or defining the class, including TCCL when SPI is used.
- [ ] Verified the right WAR, Context, Tomcat instance, and production artifact checksum.
- [ ] Checked `WEB-INF/classes`, `WEB-INF/lib`, Common `lib`, and runtime dependency scopes.
- [ ] Ruled out version conflicts, Java bytecode mismatches, and wrong `javax`/`jakarta` namespaces.
- [ ] Checked for classloader leaks/thread cleanup if the error appeared after redeploy.
- [ ] Rebuilt/redeployed a versioned artifact, smoke-tested, and monitored logs after the change.

## Conclusion

`ClassNotFoundException` generally signals that a name-based class load call could not find the class within the active loader's scope. `NoClassDefFoundError` generally occurs when the JVM requires a class definition yet cannot use it at runtime, or when the class previously failed initialization. In Tomcat, you must also consider the boundary between the Common classloader and individual webapp classloaders, dependencies packaged inside the WAR, Servlet API compatibility, and the TCCL. The reliable diagnostic approach starts from **the first failure, class name, defining/initiating loader, exact runtime classpath, and root cause in the stack trace**, then fixes the layer that failed.
