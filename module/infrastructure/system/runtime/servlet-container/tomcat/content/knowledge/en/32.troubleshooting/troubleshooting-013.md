# Classloader Errors and Library Conflicts in Apache Tomcat

When a Java application runs on a developer workstation but fails after deployment to Apache Tomcat, the root cause often lies in classpath differences, library versions, or how classloaders resolve classes. Errors such as `ClassNotFoundException`, `NoSuchMethodError`, `ClassCastException`, or `LinkageError` can occur even when the JAR file is visibly present in the deployment directory.

This lesson explains how Tomcat loads classes for each web application, how to identify library conflicts, and how to trace the exact JAR used by the JVM at runtime. Examples apply to WAR-packaged Java applications; when practicing, always check against your actual Tomcat, JDK, and Servlet API versions.

## Objectives

After this lesson, you will be able to:

- Explain class identity and class visibility scopes across Tomcat's classloaders.
- Distinguish missing-class errors, API version mismatches, and duplicate class loading.
- Identify which JAR and classloader provided a class at runtime.
- Inspect build dependency trees, find classes duplicated across JARs, and fix dependency scopes.
- Resolve post-redeploy errors caused by classloader leaks or stale deployment caches.

## 1. Why Classloaders Cause Errors on Tomcat

The JVM does not identify a class solely by its fully qualified name. A class's runtime identity is defined by **its class name plus the classloader that defined it**. Therefore, two classes both named `com.example.User` loaded by two different classloaders are treated as two distinct types. An instance of the first cannot be cast directly to the second.

Tomcat uses multiple classloaders to isolate container code from individual web applications. Each web application typically receives its own classloader. This design allows two applications to use different library versions without necessarily interfering with one another. However, if the same library appears across multiple layers, or if objects cross classloader boundaries with mismatched types, the application can hit linkage errors at runtime.

### 1.1. Common Classloader Hierarchy

At a high level, classloading relationships can be visualized as:

```mermaid
flowchart TD
    B[Bootstrap ClassLoader]
    S[System ClassLoader]
    C[Common ClassLoader]
    W1[Webapp ClassLoader: app A]
    W2[Webapp ClassLoader: app B]
    B --> S --> C
    C --> W1
    C --> W2
```

- **Bootstrap ClassLoader** loads core JVM platform classes.
- **System ClassLoader** loads classes from the Tomcat process's system classpath.
- **Common ClassLoader** provides libraries shared with Tomcat and acts as parent to webapp classloaders in standard configurations. Libraries in Tomcat's `lib` directory typically belong here.
- **Webapp ClassLoader** loads an individual application's classes from `WEB-INF/classes` and JARs inside `WEB-INF/lib`.

Tomcat can also configure server or shared loaders in `conf/catalina.properties`. When these optional loaders are enabled, the actual hierarchy differs. Always inspect the running instance's configuration before concluding which layer owns a JAR.

### 1.2. Webapp ClassLoader Delegation Rules

Tomcat's Webapp ClassLoader defaults to preferring classes inside the web application for most application classes. Before loading locally, it still delegates platform and container-provided API classes according to Tomcat's rules. This prevents applications from arbitrarily overriding container APIs such as the Servlet API.

Delegation order can be changed via the `delegate` attribute on the `Loader` element inside Context configuration. For example:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

When `delegate="true"`, the Webapp ClassLoader asks the parent classloader first. This can be necessary when an application relies on container-shared libraries, but it can also cause an application to pick up an unintended library version from the parent loader. Do not enable this attribute as a generic fix; use it only after confirming which classes must come from the parent loader and thoroughly testing the entire application.

### 1.3. Class ClassLoader vs. Thread Context ClassLoader

`SomeType.class.getClassLoader()` reveals the classloader that defined a specific class. Meanwhile, `Thread.currentThread().getContextClassLoader()` returns the current thread's context classloader (TCCL). Many frameworks and SPI mechanisms rely on the TCCL to discover providers or resources. Consequently, a library may load its own classes fine yet fail to find a provider if the TCCL points to an inappropriate loader.

Avoid changing the TCCL globally across the application. If a framework requires a temporary switch, save the previous value, set the needed loader for a tightly bounded scope, and restore the original value in a `finally` block.

## 2. Recognizing Errors from JVM Messages

Read the exception or error type and the first `Caused by` line. The outermost message is sometimes only a consequence of an earlier failure.

| Message | Typical meaning | First check |
|---|---|---|
| `ClassNotFoundException` | Dynamic or explicit class lookup by name failed to find the class. | Verify package name, runtime JARs, dependency scope, and the classloader performing the lookup. |
| `NoClassDefFoundError` | The JVM needs a class definition but cannot use it at runtime. | Check for missing dependencies; also check for earlier static initialization errors like `ExceptionInInitializerError`. |
| `NoSuchMethodError` | Class loaded, but lacks the method signature invoked by compiled code. | Compare the compile-time JAR version against the actual runtime JAR. |
| `NoSuchFieldError` | Runtime class lacks a field referenced by compiled code. | Check for older JARs, duplicate JARs, and overridden dependencies. |
| `AbstractMethodError` | Implementation class fails to provide a method expected at runtime. | Check compatibility between interface/superclass and implementation. |
| `ClassCastException` with identical class name on both sides | Two copies of the same class defined by different classloaders. | Print the classloader and JAR source for both types. |
| `LinkageError` or `loader constraint violation` | JVM detected incompatible definitions or type constraints across loaders. | Check for duplicate classes and types crossing container-app boundaries. |
| `UnsupportedClassVersionError` | Bytecode compiled with a newer JDK than the running JDK. | Compare target bytecode version against `java -version` of the Tomcat process. |
| `ServiceConfigurationError` | Failed to load a provider declared via SPI. | Inspect `META-INF/services`, provider classes, and TCCL. |

A `NoClassDefFoundError` does not always mean a missing JAR. If a class failed during its static initializer on first load, subsequent uses can throw `NoClassDefFoundError`. Locate the earliest error in the logs so you do not fix the wrong dependency.

## 3. Repeatable Diagnostic Workflow

### Step 1: Record the Exact Running Environment

Before changing dependencies, record:

- The Tomcat and JDK versions of the exact process serving requests.
- The instance's `CATALINA_HOME` and `CATALINA_BASE` values.
- Context name, WAR path, and deployment timestamp.
- Full stack trace, especially the earliest `Caused by` entry.
- Built artifact version and the commit or release that produced it.

Do not rely solely on the JDK in your interactive terminal. A Tomcat service running under Windows Service, systemd, or a dedicated account may use a different JDK and `CATALINA_BASE`.

On Windows, check version info using `version.bat` in Tomcat's `bin` directory. On Linux or Unix, use `version.sh`. Cross-check with the startup logs of that exact instance.

### Step 2: Identify the Failing Class and Where It Is Requested

Record the full class name from the stack trace, e.g. `org.example.client.ApiClient`. Determine which component triggered the class load: application code, framework, JDBC driver, plugin loader, or container. This narrows down which classloader to inspect.

Add a temporary diagnostic helper to an executable point in the application:

```java
import java.io.IOException;
import java.net.URL;
import java.security.CodeSource;
import java.util.Enumeration;

public final class ClasspathDiagnostics {
    private ClasspathDiagnostics() {
    }

    public static void printClass(Class<?> type) {
        ClassLoader definingLoader = type.getClassLoader();
        CodeSource codeSource = type.getProtectionDomain() == null
                ? null
                : type.getProtectionDomain().getCodeSource();

        System.out.println("Class: " + type.getName());
        System.out.println("Defining loader: " + definingLoader);
        System.out.println("Code source: "
                + (codeSource == null ? "unknown" : codeSource.getLocation()));

        for (ClassLoader loader = definingLoader;
                loader != null;
                loader = loader.getParent()) {
            System.out.println("Parent chain: " + loader);
        }
        System.out.println("Parent chain: bootstrap");
    }

    public static void printResources(String resourceName) throws IOException {
        ClassLoader loader = Thread.currentThread().getContextClassLoader();
        Enumeration<URL> resources = loader == null
                ? ClassLoader.getSystemResources(resourceName)
                : loader.getResources(resourceName);

        while (resources.hasMoreElements()) {
            System.out.println("Resource: " + resources.nextElement());
        }
    }
}
```

Call `printClass(ApiClient.class)` to see the defining loader and JAR location supplying the class. Call `printResources("META-INF/services/com.example.spi.ClientProvider")` to list service descriptors visible through the TCCL. `CodeSource` locations may be unavailable for certain platform classes or restricted environments; in those cases, combine with JVM class-loading logs.

If you suspect two identical type names come from different loaders, print both:

```java
System.out.println(left.getClass().getName());
System.out.println(left.getClass().getClassLoader());
System.out.println(right.getClass().getName());
System.out.println(right.getClass().getClassLoader());
```

Identical class names with different classloaders provide clear proof of a type-identity mismatch. After finishing diagnosis, remove any temporary diagnostic endpoints or logs that could expose internal application structure.

### Step 3: Inspect JARs Across Deployment Locations

Check every location capable of supplying libraries:

| Location | Role to inspect |
|---|---|
| `WEB-INF/classes` | Classes and resources packaged directly in the application. |
| `WEB-INF/lib` | WAR-specific dependencies. |
| `${CATALINA_BASE}/lib` | Instance-shared libraries, depending on loader config. |
| `${CATALINA_HOME}/lib` | Tomcat installation libraries, depending on loader config and deployment layout. |
| System classpath or optional loaders | Additional locations configured for the process. |

Read `conf/catalina.properties` from the exact `CATALINA_BASE` to verify `common.loader`, `shared.loader`, and `server.loader`. Never assume every `lib` directory on the machine belongs to the failing instance.

To check whether a JAR contains the class in question:

```powershell
jar tf .\WEB-INF\lib\example-client.jar | Select-String 'org/example/client/ApiClient.class'
```

To find classes present in multiple JARs inside `WEB-INF/lib`, you can use PowerShell:

```powershell
$libDir = '.\WEB-INF\lib'
$owners = @{}

Get-ChildItem -LiteralPath $libDir -Filter '*.jar' -File | ForEach-Object {
    $jar = $_
    & jar tf $jar.FullName | ForEach-Object {
        $entry = $_.Trim()
        if ($entry.EndsWith('.class')) {
            if (-not $owners.ContainsKey($entry)) {
                $owners[$entry] = [System.Collections.Generic.List[string]]::new()
            }
            $owners[$entry].Add($jar.Name)
        }
    }
}

$owners.GetEnumerator() |
    Where-Object { $_.Value.Count -gt 1 } |
    Sort-Object Key |
    ForEach-Object {
        '{0} <- {1}' -f $_.Key, ($_.Value -join ', ')
    }
```

This script only compares `.class` entries among JARs in the specified directory. Run it separately for other library locations if needed, then compare outputs. A duplicate class is not automatically an error: what matters is which copy gets loaded and whether instances from both copies cross the same API boundary.

### Step 4: Inspect the Build Dependency Tree

With Maven:

```bash
mvn dependency:tree -Dverbose
mvn dependency:tree -Dincludes=org.example:example-client
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency example-client --configuration runtimeClasspath
```

Look for transitive dependencies pulled in unexpectedly, multiple versions of the same artifact, dependencies marked `provided` or `compileOnly` that are actually needed at runtime, and libraries packaged in both the WAR and Tomcat's `lib`. The dependency tree describes build resolution; it does not prove which JAR Tomcat's classloader chooses. Always cross-check against runtime JAR locations and `CodeSource`.

### Step 5: Verify API and Version Compatibility

Check three version layers: the JDK used to compile, the JDK running Tomcat, and the actual library version. For `NoSuchMethodError`, inspect the method signature expected by compiled code and compare it with the class in the runtime JAR using `javap`:

```bash
javap -classpath path/to/library.jar -public org.example.client.ApiClient
```

A particularly common case is the transition from `javax.*` to `jakarta.*`. Tomcat 9 uses the `javax.servlet` Servlet API namespace; Tomcat 10 and later use `jakarta.servlet`. An application compiled for one namespace cannot run unmodified on a container providing the other. Build or migrate the application for the target Servlet API generation, and verify all transitive libraries are compatible as well.

## 4. Resolving Conflicts by Library Ownership

Before making changes, determine who owns each library: the JVM, Tomcat, or the application. Each category should have a single clear provider.

| Library category | Typically appropriate location | Notes |
|---|---|---|
| Java platform APIs | JDK | Never repackage core Java platform classes. |
| Servlet, JSP, and container APIs | Tomcat | Mark corresponding dependencies `provided` or `compileOnly`; keep Servlet APIs out of `WEB-INF/lib`. |
| Business libraries used only by one WAR | `WEB-INF/lib` | Manage versions via Maven or Gradle and package full runtime dependencies. |
| Libraries genuinely shared across multiple apps | Configured shared loader region | Standardize one compatible version for all dependent apps; avoid keeping duplicate copies in each WAR. |
| JDBC drivers | Depends on connection management | Drivers for Tomcat-managed pools normally must be visible to the pool's loader; app-managed pools can package drivers in the WAR. |

### 4.1. Removing Mispackaged Dependencies

If an application runs on Tomcat 10.1 using the Jakarta Servlet API, the API dependency is only for compilation and must not be packaged inside the WAR. Maven example:

```xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>${jakarta.servlet.version}</version>
    <scope>provided</scope>
</dependency>
```

Match the API version to the target Tomcat version. For Tomcat 9, use the compatible `javax.servlet` API instead of the Jakarta example above.

If a transitive dependency pulls in an unwanted library version, exclude it on the importing artifact and declare a unified version in dependency management. Maven example:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>${legacy-client.version}</version>
    <exclusions>
        <exclusion>
            <groupId>org.example.shared</groupId>
            <artifactId>shared-api</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Then declare a single tested, compatible version of `shared-api`. Do not exclude an artifact solely because it appears twice; confirm which dependency actually supplies the classes the application requires.

### 4.2. Keeping Shared Libraries in One Layer

If multiple applications need the same library in the Common ClassLoader, place one controlled version in the shared location and exclude duplicates from each WAR. This requires all applications to be compatible with that version. If app A needs a newer version while app B needs an older version, packaging them separately inside each WAR is usually safer than forcing both onto one shared version.

Never drop arbitrary dependencies into `CATALINA_HOME/lib`. Moving a library into a parent loader affects every child application, alters classloading precedence, and breaks version isolation. In particular, never add a Servlet API JAR to `lib` to work around an app error; Tomcat must supply the container API matching its own version.

### 4.3. Handling Duplicate Service Providers and Resources

Some libraries discover implementations via `ServiceLoader` and `META-INF/services/*` files. Multiple JARs can declare providers for the same SPI. In that situation, verify:

- Whether the provider class exists and matches the SPI version.
- Whether the TCCL at `ServiceLoader` invocation time can see the provider.
- Whether multiple provider or API versions reside in different classloaders.
- Whether packaging/shading tools preserved or properly merged service descriptor files.

Resources such as `META-INF/web-fragment.xml`, TLD files, and logging configs can also appear in multiple JARs. Check Tomcat's JAR-scanning logs and the relevant framework docs. Web fragment ordering rules only resolve ordering among defined fragments; they do not fix classpath conflicts.

## 5. Examples of Common Scenarios

### Scenario A: `ClassCastException` Even Though Both Types Share the Same Name

Logs show:

```text
com.example.model.User cannot be cast to com.example.model.User
```

The application receives a `User` created by a library in the Common loader and casts it to `User` packaged inside `WEB-INF/lib`. Both have the same name, but because different classloaders defined them, the JVM treats them as separate types.

Resolution:

1. Print the classloader and `CodeSource` of both types.
2. Locate the JARs containing `com/example/model/User.class` in the shared region and inside the WAR.
3. Choose a single owner for this type. If it belongs to a shared API, all sides must use the single definition visible through the shared loader.
4. If two applications require independent versions, avoid passing internal class instances directly across loader boundaries; communicate through stable APIs or DTOs/interfaces placed in an appropriate shared layer.

### Scenario B: `NoSuchMethodError` After Deployment

The application compiled against a new version of `example-client`, yet Tomcat loads an older copy from `CATALINA_BASE/lib`. The build succeeds because the compile-time dependency defines the method; runtime fails because the loaded class lacks it.

Resolution:

1. Use `CodeSource` to identify which JAR supplied the class.
2. Compare the dependency tree against the WAR contents and the instance's `lib` directory.
3. Decide whether the library belongs to the application or the container.
4. Remove the stale copy from the owning location, align versions, and redeploy the new artifact.
5. Re-verify the JAR source after startup; do not stop at seeing the error disappear right after deleting a file.

### Scenario C: `ClassNotFoundException: javax.servlet...` on Tomcat 10

The application was compiled for `javax.servlet` and deployed to Tomcat 10 or later, where the Servlet API uses `jakarta.servlet`. Adding a `javax.servlet-api` JAR into `WEB-INF/lib` does not convert the app to Jakarta and can introduce worse API conflicts.

The solution is to use a Jakarta-compatible version or migration process, update related dependencies, rebuild the WAR, and deploy to the matching Tomcat generation. If you must keep maintaining a `javax.servlet` application during a transition, run it on a container compatible with that namespace.

### Scenario D: Application Fails Only After Multiple Redeploys

The initial deployment works, but subsequent redeploys trigger type errors, leftover threads, or warnings that old applications were not garbage-collected. The cause is often web application code remaining referenced after its Webapp ClassLoader should have been destroyed.

Common reference holders include:

- Application-created threads not stopped on undeploy.
- `ThreadLocal` values holding objects from the old classloader.
- Static registries, callbacks, timers, or executors retaining application classes.
- JDBC drivers or logging frameworks registered globally without lifecycle cleanup.
- Frameworks holding caches or listeners referencing undeployed classes.

Place resource cleanup in the application lifecycle, typically via `ServletContextListener.contextDestroyed`. Shut down executors, cancel timers, unregister listeners, remove `ThreadLocal` values on app-managed threads, and close owned resources. Never arbitrarily stop threads managed by Tomcat or other applications.

Example for an application-created executor:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class ExecutorCleanupListener implements ServletContextListener {
    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(4);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) {
            return;
        }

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

This example uses `jakarta.servlet` for Tomcat 10 and later; for Tomcat 9, replace the two Servlet imports with `javax.servlet`. In real applications, size the pool according to load and resource limits, and register the listener per your component management model. When using Spring or another framework, prefer the framework's lifecycle hooks and task managers instead of adding duplicate listeners.

## 6. Safe Cleanup and Redeployment

After fixing dependencies, verify Tomcat actually runs the new artifact. A controlled deployment workflow:

1. Build a fresh WAR from locked dependency versions; record the artifact checksum or build ID.
2. Stop or undeploy the exact context according to operational procedures.
3. Confirm no other process or instance is still serving the same context with an older artifact.
4. Replace the WAR and its corresponding unpacked directory. Clear the `work` cache only for that specific host/context when refreshing JSPs or compiled artifacts for that context.
5. Start or redeploy, watching logs from initial startup through the first request.
6. Use an internal health/check endpoint or diagnostic logs to confirm classes now load from the expected JAR.

Never wipe the entire `CATALINA_BASE`, `CATALINA_HOME/lib`, or a shared `work` directory out of guesswork. Those directories may hold other apps' data or needed configuration. With multiple Tomcat instances, confirm the exact `CATALINA_BASE` before replacing WARs or clearing caches.

## 7. Post-Fix Verification Checklist

- [ ] Runtime Tomcat and JDK match the versions tested against the artifact.
- [ ] Container-provided Servlet/JSP APIs and Java platform classes are not packaged in the WAR.
- [ ] Every key dependency has an explicitly verified runtime version.
- [ ] No stale library in the Common ClassLoader overrides or conflicts with the application copy.
- [ ] Types crossing module or application boundaries are defined consistently.
- [ ] Service providers and config resources are discoverable from the appropriate TCCL.
- [ ] The new WAR is deployed to the right instance and context.
- [ ] The application starts, handles representative requests, and executes key integration flows.
- [ ] Undeploy/redeploy succeeds cleanly without leaving behind threads or old classloader references.

Test at least one clean startup and one redeploy cycle in a production-like environment. If errors only surface under load or after repeated redeploys, add reproduction tests under those conditions rather than signing off on a single clean boot.

## 8. Long-Term Operational Principles

Keep dependencies declared and version-locked in the build system; avoid manually copying JARs into arbitrary directories. Manage shared libraries as platform components with clear ownership, versioning, and test schedules. When upgrading Tomcat or the JDK, re-audit Servlet namespaces, bytecode targets, JDBC drivers, frameworks, and container APIs.

When facing classloading errors, follow runtime evidence: class name, defining classloader, JAR path, JAR version, and the calling thread. Once you confirm which library copy is actually loaded, deciding where dependencies belong and fixing configuration becomes straightforward—and avoids breaking other applications sharing the same Tomcat instance.
