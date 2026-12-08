# Library Version Conflicts and Binary Linkage Errors

A Java application may compile cleanly, produce a valid WAR, and be detected by Apache Tomcat, yet still fail when initializing a listener, a servlet, or when handling the first request. The stack trace may contain NoSuchMethodError, NoClassDefFoundError, AbstractMethodError, IncompatibleClassChangeError, or a loader constraint violation message. These errors typically arise when classes were compiled against one set of APIs while the JVM actually loads a different set of bytecode at runtime, or when the same data type is defined by incompatible classloaders.

In Tomcat, diagnosing errors is more complex than in a standalone Java program because each web application has its own classloader while the container holds shared libraries. Two applications can use independent library versions; conversely, a library placed mistakenly in the shared scope can affect multiple Contexts. Therefore, diagnosis must answer three questions: **which class is being loaded**, **which classloader defined that class**, and **which JAR file or directory contains the actual bytecode**.

This lesson belongs to the Classloader chapter of the RUNTIME_SERVLET_CONTAINER_TOMCAT module. In the journey of learning Java servlet container architecture and operations—covering connectors, servlet lifecycle, classloaders, WARs, JNDI, sessions, TLS, logging, and production incident troubleshooting—controlling runtime dependencies is essential for stable deployments and safe rollbacks.

## 1. Understanding three easily confused concepts

### 1.1. Library version conflicts

Version conflicts happen when components require incompatible versions or API contracts of the same library. For example, an application is compiled against library A version 2, yet at runtime the JVM loads A version 1. The new API the application calls does not exist in the old version's bytecode.

Another form occurs when two transitive dependencies pull in different versions of a library. The build tool applies its dependency resolution rules, yet the chosen version may be incompatible with one of the consuming libraries.

### 1.2. Binary compatibility

Java compiles method calls and field accesses into references carrying names, types, descriptors, and class/interface requirements. When the JVM links running bytecode against classes loaded at runtime, those references must remain valid.

A change may allow recompiling source code against a new API yet be **binary-incompatible** with previously compiled applications. For instance, deleting a method that old bytecode still calls triggers NoSuchMethodError. Changing a method from instance to static or vice versa can lead to IncompatibleClassChangeError.

Do not equate source compatibility, binary compatibility, and behavioral compatibility. An API that causes no LinkageError can still change behavior, introduce business bugs, or throw different exceptions.

### 1.3. Class identity

In the JVM, a class's fully qualified name alone does not define its type. The runtime identity of a class is tied to **(binary name and defining classloader)**. Two classes with the same name and bytecode defined by two different classloaders can be two distinct types.

For example, two WARs both contain com.example.model.Order in WEB-INF/classes. Each WAR has its own WebappClassLoader, so an Order object from WAR A cannot automatically cast to Order from WAR B. Even two libraries of the exact same version can fail if objects cross incompatible classloader boundaries.

This is why comparing JAR names or versions alone is sometimes insufficient to explain ClassCastException and loader constraint violations.

## 2. Tomcat's classloader structure

The default model is typically illustrated as:

~~~text
                   JVM Bootstrap
                        |
                     System
                        |
                      Common
                     /      \
              Webapp A     Webapp B
              /WEB-INF     /WEB-INF
~~~

| Classloader | Primary class source | Visibility scope |
|---|---|---|
| Bootstrap / Java runtime | Classes provided by the JDK and runtime | JVM and all applications per module/class-loading rules |
| System | Classpath configured by Tomcat startup scripts | Tomcat and child classloaders |
| Common | `common.loader` configuration, typically CATALINA_BASE/lib and CATALINA_HOME/lib | Tomcat and all web applications |
| Webapp A | WEB-INF/classes and WEB-INF/lib of WAR A | Web application A |
| Webapp B | WEB-INF/classes and WEB-INF/lib of WAR B | Web application B |

By default, Tomcat creates a separate classloader for each Context. Classes placed in WAR A's WEB-INF/lib do not automatically appear in WAR B. This isolation supports deploying independent applications with private library versions.

Tomcat can additionally be configured with Server and Shared classloaders via server.loader and shared.loader in conf/catalina.properties. This is an advanced configuration, **not enabled by default**, and should only be used with a clear organizational requirement.

### 2.1. WEB-INF/classes, WEB-INF/lib, and Common lib

A WAR typically contains:

~~~text
inventory.war
└── WEB-INF/
    ├── classes/
    │   └── com/example/inventory/OrderService.class
    └── lib/
        ├── inventory-core-2.3.jar
        ├── jackson-databind-2.x.jar
        └── postgres-driver.jar
~~~

Application classes and dependencies tied solely to the application usually live in WEB-INF/classes or WEB-INF/lib. Libraries supporting the entire container, when sharing is truly needed, belong in the Common scope:

~~~text
$CATALINA_BASE/lib/
$CATALINA_HOME/lib/
~~~

Actual paths depend on common.loader and instance configuration. Do not dump all application JARs into Tomcat's lib directory to "fix" ClassNotFoundException. That expands the blast radius, creates hard-to-manage coupling across WARs, and forces full Tomcat restarts when updating shared libraries.

### 2.2. Webapp-first and its exceptions

In Tomcat, WebappClassLoader defaults to searching the application's own class repository before delegating to parent classloaders, unlike the standard parent-first rule:

~~~text
JVM Bootstrap
    ↓
WEB-INF/classes
    ↓
WEB-INF/lib/*.jar
    ↓
System / Common
~~~

This is the high-level order for most application classes. Important exceptions apply:

- Java runtime platform classes cannot be overridden by JARs in a WAR.
- Jakarta EE APIs implemented by Tomcat, such as Servlet, JSP, EL, and WebSocket, follow container-first rules to prevent applications from overriding Tomcat's APIs.
- Certain components like XML parsers follow specific rules tied to the JDK module mechanism.

Therefore, you cannot claim "every JAR in WEB-INF/lib always takes priority over Tomcat." You must identify which category a specific class belongs to.

### 2.3. The delegate attribute

Tomcat allows declaring Loader inside a Context:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

By default, delegate is false. When set to true, the webapp classloader uses parent-first behavior for classes governed by this attribute: checking parent sources first before WEB-INF/classes and WEB-INF/lib.

Changing delegate can cause a library version in Common to be chosen over the version in the WAR, or vice versa. Change this attribute only after pinpointing a concrete conflict and testing the entire application. It is not a trick to fix every LinkageError.

## 3. Why does the build succeed yet deploy or requests fail?

Build tools resolve dependencies based on project configuration. When Tomcat runs, the JVM loads classes from the runtime structure it actually sees. These two sets are not guaranteed to match.

~~~mermaid
flowchart TD
    A[Application source code] --> B[Compile against API version X]
    B --> C[Package WAR and runtime dependencies]
    C --> D[Tomcat creates WebappClassLoader]
    D --> E{Runtime class matches API X?}
    E -->|Yes| F[Method and field linkage succeeds]
    E -->|No| G[NoSuchMethodError or linkage error]
    D --> H{Class crosses loader boundary?}
    H -->|Yes and different identity| I[ClassCastException or loader constraint violation]
~~~

Reasons compile-time and runtime can diverge:

- Maven or Gradle resolved a transitive dependency to a different version than expected.
- The WAR omits a JAR needed by the application, or packages multiple redundant copies of the same library.
- An older library resides in CATALINA_BASE/lib or CATALINA_HOME/lib.
- A framework loads classes dynamically via reflection, SPI, or ServiceLoader at runtime.
- Build and deploy used different artifacts; an old WAR or stale exploded directory is still running.
- One part of the application was upgraded while a plugin, extension, or internal library remained compiled against an older ABI.
- A Servlet/Jakarta API belongs to a different generation than the running Tomcat version.

Because classes can be loaded or initialized lazily, a linkage error may appear only when the first request reaches an endpoint using that class. The Tomcat process stays alive and other Contexts keep serving normally.

## 4. Identifying common errors

| Error or symptom | Typical meaning | First check |
|---|---|---|
| NoSuchMethodError | Bytecode calls a method/constructor no longer matching the expected descriptor | JAR version and runtime method signature |
| NoSuchFieldError | Bytecode references a field absent in the runtime class | JAR containing the class, field name, and type |
| AbstractMethodError | Call to an interface/abstract method lacking a valid runtime implementation | Interface and implementation versions |
| IncompatibleClassChangeError | Incompatible binary change such as static/instance, class/interface, or method dispatch | Compile-time ABI vs. runtime class |
| IllegalAccessError | Bytecode accesses a class/member without valid access rights | Visibility, module boundaries, and versions |
| VerifyError | JVM verifier detects bytecode violating type/structural constraints | Modified JARs, bytecode instrumentation, hierarchy changes |
| UnsupportedClassVersionError | Bytecode has a class-file version unsupported by the current JVM | Build JDK vs. Tomcat runtime JDK |
| NoClassDefFoundError | JVM cannot define/use a required class; could be missing dependency or failed class init | Original error log, classpath, and static initializer |
| ClassNotFoundException | Name-based class load call failed to locate class; checked exception, not LinkageError | Used ClassLoader, class name, and JARs |
| ClassCastException | Object cannot cast to expected type; possibly identical class name from two loaders | Defining loaders of both sides and object crossing path |
| ServiceConfigurationError | ServiceLoader/SPI error; provider missing or incompatible with API | META-INF/services, API/provider loaders, TCCL |

NoSuchMethodError, NoSuchFieldError, AbstractMethodError, and several of the above belong to the LinkageError family. ClassNotFoundException and ClassCastException do not belong to that family, yet in Tomcat can stem from the same root cause of wrong dependencies or runtime classloaders.

### 4.1. NoSuchMethodError

A library was compiled to call:

~~~java
String text = formatter.format("hello");
~~~

If Formatter's runtime bytecode only has a zero-argument format() method, format(String) cannot be found during linking:

~~~text
java.lang.NoSuchMethodError:
  'java.lang.String com.example.text.Formatter.format(java.lang.String)'
~~~

This is not a "missing import" error; it indicates actual runtime bytecode mismatches the compiled reference. Identify which Formatter class the JVM is actually loading, rather than inspecting only the version declared in pom.xml or build.gradle.

### 4.2. NoClassDefFoundError

Example:

~~~text
java.lang.NoClassDefFoundError: com/example/sdk/Client
~~~

Either the JAR containing Client is absent at runtime, or this class depends on another missing class. However, there is also:

~~~text
java.lang.NoClassDefFoundError: Could not initialize class
  com.example.sdk.ClientHolder
~~~

The second case occurs after ClientHolder's static initializer failed during an earlier initialization attempt, typically with an initial ExceptionInInitializerError. Find the **first exception** within the same run; simply adding a JAR is unlikely to fix it.

### 4.3. ClassCastException with the same class name

Two same-named classes can have different identities because they were defined by two loaders:

~~~text
com.example.shared.Event loaded by WebappClassLoader A
com.example.shared.Event loaded by WebappClassLoader B
~~~

An Event object from A is not of type Event from B. If an API communicating between applications or plugins crosses a classloader boundary, ensure shared types are defined in an intentionally shared loader or exchange data via a neutral format like JSON with an explicit contract.

### 4.4. LinkageError: loader constraint violation

When the JVM verifies types appearing in method calls across classloader boundaries, identity constraints are established. If two loaders have defined classes with the same binary name whose identities violate call constraints, the JVM throws a loader constraint violation.

Do not try to fix this by casting, catching LinkageError and continuing, or toggling the delegate attribute at random. Inspect the exact constrained class name, the two loaders involved, and the interface boundary between shared APIs and application implementations.

## 5. Library conflict scenarios in Tomcat

### 5.1. Two transitive dependencies require different versions

Suppose Inventory API depends on:

~~~text
inventory-app
├── reporting-client
│   └── format-core 1.x
└── document-exporter
    └── format-core 2.x
~~~

Build tools typically choose one version of format-core for a given runtime configuration. If reporting-client was compiled against a method present in 1.x that was removed in 2.x, it can trigger NoSuchMethodError when a request invokes reporting functionality. The reverse also happens if the chosen version is too old.

Things to verify:

1. The **resolved** dependency tree, not only directly declared dependencies.
2. The version actually packaged inside the WAR.
3. The API/ABI that reporting-client and document-exporter were compiled against.
4. The class actually loaded by the JVM when requests run.

Do not assume picking the highest version always works: newer libraries can remove old APIs or break binary contracts.

### 5.2. Shared library in Tomcat/lib differs from WAR version

Suppose Tomcat has:

~~~text
$CATALINA_BASE/lib/example-codec-1.0.jar
~~~

While the WAR has:

~~~text
WEB-INF/lib/example-codec-2.0.jar
~~~

For regular application classes, Tomcat's WebappClassLoader defaults to searching WEB-INF/lib first, so the WAR loads version 2.0. However, code loaded by the Common loader cannot automatically see classes present only in a child Webapp loader, and APIs or objects exchanged across these two scopes can cause identity or linkage errors.

If Loader delegate=true is configured, priority changes and version 1.0 from Common can be selected first. This can cause an application that worked fine on 2.0 to start throwing NoSuchMethodError.

**Principle:** application-private libraries belong inside the WAR. Place a JAR in Common scope only when the container or multiple applications genuinely need to share that class under a controlled version contract.

### 5.3. Packaging Servlet API or using the wrong namespace

Tomcat provides Servlet/JSP APIs corresponding to its release branch. For example, Tomcat 9 implements APIs under javax.servlet, whereas Tomcat 10.1 uses jakarta.servlet.

If a WAR written for javax.servlet is deployed directly to Tomcat 10.1 without migration, Servlet or Listener classes are incompatible. These packages are completely different types; merely adding an old API JAR to WEB-INF/lib does not turn javax.servlet.Servlet into jakarta.servlet.Servlet.

An application targeting Tomcat 10.1 typically declares the Servlet API for **compilation** without packaging Tomcat-provided APIs/implementations into the WAR. Maven example:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

With Gradle, use compileOnly so this dependency is omitted from the runtime WAR under standard packaging:

~~~groovy
dependencies {
    compileOnly 'jakarta.servlet:jakarta.servlet-api:6.0.0'
}
~~~

API versions must match the Tomcat branch and supported specification level. The example illustrates Tomcat 10.1 only; do not apply it mechanically to Tomcat 9 or 11.

### 5.4. JDBC drivers and JNDI DataSource

Classloader scope matters greatly when Tomcat creates a DataSource from a Context Resource. Container-loaded pools and factories need to see the JDBC driver in the Common loader. A driver present only in WEB-INF/lib may be invisible to the container's factory.

Conversely, if the application creates the DataSource/pool inside its Webapp classloader, keeping the driver in WEB-INF/lib can be appropriate. Know **who creates the pool** and **which classloader loads the factory**.

Tomcat also has JDBC driver scanning at startup and memory-leak prevention logic. A JDBC driver registered by a webapp with DriverManager must be managed and deregistered properly when the Context stops. Never add or move drivers between directories without checking lifecycle and all sharing applications.

### 5.5. SPI, ServiceLoader, logging, and Thread Context ClassLoader

Many libraries discover implementations via META-INF/services, ServiceLoader, annotation scanning, or reflection. They may use the Thread Context ClassLoader (TCCL) to locate providers.

For example, the API resides in Common while the provider is packaged in the WAR. If a library uses the wrong classloader when looking up providers, you can hit ServiceConfigurationError, ClassNotFoundException, or providers not assignable to the service type.

Verification steps:

- Where is the JAR containing the API/service interface located?
- Where is the provider implementation located?
- Does META-INF/services have the exact interface and implementation names?
- Which classloader is the executing thread's TCCL?
- Are there multiple copies of the service interface API in Common and WEB-INF/lib?

Logging systems can encounter similar trouble if APIs, bindings/providers, and bridges are spread across different loaders. Do not copy batches of logging JARs into Tomcat/lib without a centralized logging design.

### 5.6. Shaded/fat JARs and twice-packaged libraries

A dependency may be "shaded" inside another JAR. Thus, even if WEB-INF/lib shows only one JAR filename, duplicate classes can still hide inside two artifacts. Shading without package relocation creates subtle conflicts.

Relocation renames the packaged library's packages, yet META-INF/services, resources, reflection configurations, and dynamically generated class names must also be updated or merged accurately. A shaded JAR is not automatically safe with respect to classloaders.

### 5.7. Bytecode version exceeds runtime JDK

For example, the application was compiled for a newer JDK while Tomcat runs on an older JVM:

~~~text
java.lang.UnsupportedClassVersionError:
  com/example/inventory/OrderService has been compiled
  by a more recent version of the Java Runtime
~~~

This is a class-file version compatibility issue. Check the JDK running the **Tomcat process** rather than only the IDE/CI JDK. When supporting an older runtime, set the appropriate build release target and confirm all dependencies support that Java baseline.

## 6. Lab exercise reproducing NoSuchMethodError

The following example demonstrates compile-time vs. runtime mismatch using plain Java, then applies the same principle to WARs. Tomcat is not required to reproduce the core mechanism.

### 6.1. Compile-time library version

Suppose src/v1/com/example/text/Formatter.java contains:

~~~java
package com.example.text;

public class Formatter {
    public static String format(String input) {
        return input.trim();
    }
}
~~~

Application App.java:

~~~java
import com.example.text.Formatter;

public class App {
    public static void main(String[] args) {
        System.out.println(Formatter.format(" Tomcat "));
    }
}
~~~

Output when App is compiled and run against Formatter v1 is Tomcat (trimmed).

### 6.2. Swapping the library at runtime

In src/v2/com/example/text/Formatter.java, suppose the new version removed format(String):

~~~java
package com.example.text;

public class Formatter {
    public static String format() {
        return "new-api";
    }
}
~~~

Compile App against v1, then run against v2. Example commands on Linux/macOS inside a directory holding both source trees as described:

~~~bash
mkdir -p out/v1 out/v2 out/client dist

javac -d out/v1 src/v1/com/example/text/Formatter.java
jar --create --file dist/formatter-v1.jar -C out/v1 .

javac -cp dist/formatter-v1.jar -d out/client src/client/App.java

javac -d out/v2 src/v2/com/example/text/Formatter.java
jar --create --file dist/formatter-v2.jar -C out/v2 .

# Intentionally swap v1 for v2 on the runtime classpath.
java -cp dist/formatter-v2.jar:out/client App
~~~

On Windows, the classpath separator is a semicolon, for example:

~~~powershell
java -cp "dist/formatter-v2.jar;out/client" App
~~~

The expected result is NoSuchMethodError for Formatter.format(String), because App.class still embeds a reference to the v1 method. To prove the difference, compare method signatures with javap:

~~~bash
javap -classpath dist/formatter-v1.jar -p com.example.text.Formatter
javap -classpath dist/formatter-v2.jar -p com.example.text.Formatter
~~~

Relate this to Tomcat: replace the classpath with the sources visible to WebappClassLoader. If a WAR was built against formatter-v1.jar yet the file actually picked by the classloader is formatter-v2.jar, the failure principle is identical to this example.

### 6.3. How to fix it

There are two principled choices:

- Use a runtime library preserving the ABI the application was compiled against.
- Migrate application code to the new API, recompile, and retest the entire artifact alongside the new runtime version.

Do not fix by catching NoSuchMethodError, arbitrarily using reflection to call whatever method remains, or putting both JARs on the classpath for the JVM to choose. Establish a canonical version and ensure only one matching class source exists in the relevant classloader scope.

## 7. Observing where classes are loaded from

When hitting a LinkageError, the most valuable data is which class is **actually** loaded at runtime. Checking filenames in a repository is only the first step.

### 7.1. Printing defining classloader and code source

Example Java diagnostic method to place temporarily in application code:

~~~java
import java.security.CodeSource;
import java.security.ProtectionDomain;

public final class ClassOrigin {
    public static void log(Class<?> type) {
        ClassLoader loader = type.getClassLoader();
        ProtectionDomain domain = type.getProtectionDomain();
        CodeSource source = domain == null
                ? null
                : domain.getCodeSource();

        System.out.printf(
                "class=%s loader=%s source=%s%n",
                type.getName(),
                loader,
                source == null ? "(unknown or runtime module)"
                        : source.getLocation()
        );
    }
}
~~~

Usage example:

~~~java
ClassOrigin.log(com.example.text.Formatter.class);
System.out.println("TCCL=" +
        Thread.currentThread().getContextClassLoader());
~~~

For JDK-provided classes, getClassLoader() can return null. CodeSource can also be null; do not infer "missing file" or "broken" from that value alone. In some cases the origin is represented as a JAR URL or container-generated location.

Source path details are useful in internal logs during investigation, but never return server paths, sensitive file paths, or classloader configs in public responses.

### 7.2. Finding duplicate resources with the same name

If multiple copies of a class are suspected, list resources from the appropriate classloader:

~~~java
import java.net.URL;
import java.util.Enumeration;

ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

Enumeration<URL> urls = loader.getResources(
        "com/example/text/Formatter.class");

while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
~~~

The TCCL does not always match the defining classloader of the failing class. The snippet above lists sources visible through the current TCCL; compare against the failing class's origin and the loader calling it. Finding a resource does not prove the JVM selected it to define the class. Use CodeSource to confirm the origin of the loaded class.

### 7.3. Observing JVM class loading

On modern JDKs, unified logging can be used when starting a test instance:

~~~text
-Xlog:class+load=info
~~~

The JVM logs loaded classes along with their sources. Depending on JDK version and log level, output can be massive. Enable it only for controlled test windows; if logging to a file, plan disk capacity and log rotation. You can also use Java Flight Recorder or equivalent class-loading observability tools if already deployed by operations.

When suspecting Tomcat uses a different JDK or startup options than expected, inspect the exact process command line:

~~~bash
jcmd <PID> VM.command_line
~~~

Replace `<PID>` with the actual PID. The command requires JDK tools and appropriate attach permissions. Calling it in restricted containers or services may not be permitted.

## 8. Inspecting dependencies at three stages

Do not inspect only pom.xml or build.gradle. To reach accurate conclusions, compare build-resolved dependencies, the packaged artifact, and the actual classes loaded at runtime.

### 8.1. Maven dependency tree

In a Maven project, run in the project directory:

~~~bash
mvn dependency:tree

# Filter to the dependency group under investigation.
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

In Maven, transitive dependency versions can be affected by dependency mediation and dependencyManagement/BOMs. Inspect the final selected version and the path that pulled it into the project. When upgrading a foundational library, verify dependent components still support the new ABI.

### 8.2. Gradle dependency graph

In a Gradle project:

~~~bash
./gradlew dependencies --configuration runtimeClasspath

# Inspect why a dependency/version was selected.
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath
~~~

On Windows, use gradlew.bat instead of ./gradlew if appropriate. Build variants, source sets, or plugins may use other configurations; choose the configuration matching the WAR runtime under investigation.

Dependency tree output does not prove libraries were packaged properly; verify the final artifact.

### 8.3. Inspecting the released WAR

Assuming the output artifact is target/inventory.war:

~~~bash
# List WAR contents.
jar tf target/inventory.war

# Confirm dependencies inside WEB-INF/lib.
jar tf target/inventory.war | grep '^WEB-INF/lib/'
~~~

On PowerShell:

~~~powershell
jar tf target\inventory.war | Select-String '^WEB-INF/lib/'
~~~

Check whether the WAR has the exact JAR versions, stale files, or unwanted dependencies, and whether servlet-api was packaged into the WAR. When suspecting duplicate classes, inspect **inside each relevant JAR**, because running jar tf on a WAR lists only nested JAR names, not all classes inside those nested JARs.

Best practice is saving checksums of tested WARs and comparing them against the artifact actually deployed. This avoids investigating one build while production runs another.

### 8.4. Comparing method signatures with javap

Example:

~~~bash
javap -classpath example-lib-v1.jar -p com.example.api.Client
javap -classpath example-lib-v2.jar -p com.example.api.Client
~~~

For hard-to-read errors, `-s` prints JVM type descriptors, and `-c` prints bytecode instructions calling methods:

~~~bash
javap -classpath example-lib-v1.jar -p -s com.example.api.Client
javap -classpath app-classes -c com.example.inventory.OrderService
~~~

Pay close attention to method names, parameters, return types, static/instance modifiers, and visibility. When comparing bytecode across releases, remember that multi-release JARs may contain classes targeting specific Java versions; javap offers `--multi-release` to select a version when needed.

### 8.5. jdeps assists but does not replace the JVM

jdeps analyzes dependencies at the bytecode level and helps detect package or module references. It is useful for inspecting static library relationships, yet does not fully detect classes loaded via reflection, ServiceLoader, or runtime configuration. For LinkageError, always combine it with runtime logs and actual class origins.

## 9. Step-by-step production diagnostic workflow

When Tomcat reports class-related errors, isolate the scope before changing libraries.

### Step 1: Define the error scope

Record:

- Affected Context name and context path.
- Deploy timestamp, first failing request, and most recent change.
- Tomcat version, JDK runtime, and CATALINA_BASE.
- Whether one or multiple applications are affected.
- Whether the error occurs during Context startup, servlet/filter init, or during requests.

If only one WAR fails after a release, start with that WAR and its WEB-INF/lib. If multiple applications fail simultaneously after updating Common lib or the JDK, start with shared libraries and Tomcat configuration.

### Step 2: Capture the complete stack trace

Collect Context and application logs at the time of the error. On typical Tomcat setups, these include `catalina.<date>.log`, `localhost.<date>.log`, and application logs per JULI/framework config. Filenames depend on the instance and logging configuration.

Identify:

1. Actual error/exception type.
2. Class, method, or field name in the message.
3. Nearest caller class in the stack frames.
4. `Caused by` lines, especially the first initialization exception.
5. Context classloader and any files/JARs mentioned.

Example:

~~~text
java.lang.NoSuchMethodError:
  'java.lang.String com.example.text.Formatter.format(java.lang.String)'
    at com.example.inventory.InvoiceService.render(InvoiceService.java:81)
    at com.example.inventory.InvoiceServlet.doGet(InvoiceServlet.java:52)
~~~

What needs inspection is Formatter.format(String), not necessarily InvoiceServlet. The Servlet is simply the caller exposing the error.

### Step 3: Identify defining classloader and CodeSource

Use controlled logging or the ClassOrigin helper shown earlier to identify which Formatter version the JVM loaded. Also inspect the classloader and code source of the calling component if possible.

Do not confuse resources visible to the TCCL with the class that was actually defined. If needed, enable class-loading logs in a test environment for direct evidence.

### Step 4: Compare WAR and Common lib

Compare the current artifact with the dependency graph and libraries in:

~~~text
WEB-INF/classes/
WEB-INF/lib/
$CATALINA_BASE/lib/
$CATALINA_HOME/lib/
~~~

Those paths alone are insufficient if the instance uses custom `common.loader`, `server.loader`, or `shared.loader`. In that case, check the effective loader configuration and every directory containing the class.

### Step 5: Compare ABI

Run javap on the exact compile-time and runtime JARs. Check method descriptors, interface hierarchies, and visibility. If the class is created only via reflection or providers, verify META-INF/services resources, provider names, and the API implemented by the provider.

### Step 6: Fix the proper scope and rebuild the artifact

Choose a deliberate fix: align dependency versions, fix dependency scopes, remove duplicate JARs, move a genuinely container-level library to Common, or move an application library into the WAR. When modifying shared libs, assess impact across all Contexts.

### Step 7: Test and recover

Verify startup, failing requests, readiness, business endpoints, and other applications on the instance. If fixed by updating Common lib, plan a Tomcat restart so the shared classloader is recreated. If only replacing a WAR, redeploy that Context procedurally and assess active sessions.

~~~mermaid
flowchart TD
    A[LinkageError or class loading error] --> B[Identify Context, JDK, timestamp]
    B --> C[Read error and caller in stack trace]
    C --> D[Print classloader and CodeSource]
    D --> E{Where did the class come from?}
    E -->|WEB-INF/lib| F[Check WAR and dependency graph]
    E -->|Common or Shared| G[Check Tomcat lib and loader config]
    F --> H[Compare ABI with javap]
    G --> H
    H --> I[Align versions and library scope]
    I --> J[Build, deploy, and re-verify]
~~~

## 10. Remediation options and trade-offs

| Solution | When to use | Notes |
|---|---|---|
| Align versions via BOM or dependency management | Multiple modules use the same library with mismatched versions | Test binary and behavioral compatibility |
| Exclude conflicting transitive dependency | A transitive dependency pulls an unwanted version | Check whether other modules require that dependency |
| Place application library in WEB-INF/lib | Library belongs to a single WAR | Avoid leaving duplicate copy in Common |
| Keep container library in Common | Container-initialized resources/factories need the same library | Requires shared version governance and restart on change |
| Switch Servlet API to provided/compileOnly | API is provided by Tomcat | Use matching namespace and version |
| Rebuild plugin/integration against new API | Library changed its ABI | Test implementation and caller together |
| Shade with controlled package relocation | Forced to run two incompatible implementations in one loader | Audit SPI, resources, reflection, and licensing |
| Split applications or components into separate processes | Cannot unify shared libraries | Increases operational and communication overhead |

### 10.1. Dependency versions are a system-wide contract

When upgrading a foundational library, verify every module calling its APIs. A BOM or version constraint ensures consistent dependency resolution, yet does not automatically fix code compiled against an old ABI.

If independent versioning across applications is desired, keep dependencies in each WAR's WEB-INF/lib and minimize cross-Context APIs. If data must be shared between applications, prefer messages or stable protocols instead of passing Java objects directly across WebappClassLoaders.

### 10.2. Should delegate=true be set to fix errors?

Sometimes an error disappears when parent-first is enabled because the application picks up a Common library version. However, that only changes class selection order—it does not prove the configuration is sound. Another class may begin failing because the Common version is incompatible with application libraries.

Use delegate=true as a tested architectural decision, not as a default reaction to NoSuchMethodError. Document which classes must come from the parent and why.

### 10.3. Do not hot-swap JARs arbitrarily

Once a class is defined by a classloader, it does not change merely because a JAR file on disk was overwritten. Copying a new version into a running application's WEB-INF/lib can create inconsistent state between already-loaded and newly loaded classes. Swapping Common lib carries an even wider JVM blast radius.

In production, build immutable artifacts, deploy via controlled redeploy/rolling/canary procedures, check logs, and roll back using a known-good artifact. Do not wipe cache/work/logs or restart repeatedly before preserving evidence.

## 11. Reload, old classloaders, and memory leaks

On each Context reload or redeploy, Tomcat creates a new WebappClassLoader to reload application classes. The old classloader is reclaimed only when no strong references retain it or the objects/classes it loaded.

Common reference retainers:

- Threads or schedulers created by the application that were not stopped.
- ThreadLocals or InheritableThreadLocals on long-lived threads.
- JDBC drivers registered by the application that were not deregistered.
- Static caches or singletons in parent classloaders holding webapp objects.
- Listeners, timers, callbacks, MBeans, or JVM-wide registries.
- Providers or libraries misusing TCCL and retaining old WebappClassLoaders.

Symptoms include Metaspace/heap growth after multiple redeploys, Tomcat log warnings that a webapp started a thread but failed to stop it, or old Context classloaders remaining in heap dumps.

Tomcat has protections and warnings for certain memory leak patterns, yet applications must still manage resources they own. Shut down executors, unregister callbacks, close clients, and clean up ThreadLocals aligned with the Context lifecycle.

If Tomcat Manager is installed and secured, its leak check can detect stopped Contexts whose old classloaders still persist. These features require administrative privileges; never expose Manager publicly just for debugging.

## 12. Hands-on analysis of an error after a library upgrade

Suppose an application on Tomcat 10.1 has the layout:

~~~text
inventory.war
└── WEB-INF/lib/
    ├── report-service-3.0.jar
    └── text-format-2.0.jar
~~~

After a release, the report export endpoint returns 500 and logs record NoSuchMethodError for text-format.TextWriter.render(String). Other requests still work.

Resolution steps:

1. Confirm the JVM and Connector remain healthy; the failure is isolated to the reporting feature.
2. Read the stack trace, noting the method name, descriptor, and caller class.
3. Use CodeSource or class-load logs to identify which text-format JAR the JVM actually loaded.
4. Check which text-format version report-service-3.0.jar was compiled against.
5. Use javap to compare render(String) between the build version and runtime version.
6. Check Maven/Gradle dependency resolution and the contents of the released WAR.
7. Decide whether to upgrade report-service to a version compatible with text-format 2.0, or switch to the text-format version supported by report-service.
8. Build a new WAR, verify endpoints, error paths, and key dependencies on staging.
9. Deploy in a controlled manner, retaining the previous WAR for rollback if errors/latency spike.

If Tomcat/lib also contains text-format 1.0 at the same time, check the classloader and Loader delegate before concluding which version loaded. If the failing method belongs to a container-used library, do not inspect only WEB-INF/lib.

### 12.1. When errors appear at startup instead of on requests

If a framework eagerly initializes beans, listeners, or servlets during deployment, linkage errors can appear before serving any request. Tomcat logs may say `Error starting child` or `One or more listeners failed to start`, while the crucial details lie in the subsequent `Caused by` lines.

Tomcat may stay up because the failure belongs to only one Context. Do not rely on the `Server startup in ... milliseconds` message to conclude every WAR deployed cleanly.

## 13. Diagnostic mistakes to avoid

**Blaming the JDK before identifying the loaded class.** Many NoSuchMethodErrors involve dependency JARs rather than the JDK. Conversely, UnsupportedClassVersionError requires checking runtime Java vs. target bytecode.

**Reading only directly declared dependencies.** Transitive dependencies, WAR packaging plugins, shaded JARs, and dependency scopes can make runtime differ from expectations.

**Treating identical class names as the same type.** Inside a container, class identity also depends on the defining classloader.

**Dropping all JARs into Tomcat/lib.** This expands the conflict radius, couples applications together, and complicates rollbacks.

**Enabling delegate=true without testing the whole app.** Changing load order may simply shift the failure from one library to another.

**Catching LinkageError and continuing to serve.** Linkage errors indicate incompatible runtime bytecode; swallowing them leaves the application in an inconsistent state.

**Using reload when updating a Common library.** Webapp reload does not recreate all parent classloaders. Updating Common lib typically requires a controlled Tomcat instance restart.

**Deleting WAR/exploded directories ad hoc during investigation.** Hot-deleting can trigger autoDeploy, cause redeploys, or erase evidence of the loaded artifact. Collect logs, checksums, and class origin info first.

## 14. Pre-production dependency checklist

- [ ] Know the exact Tomcat/JDK versions of the instance and matching Servlet namespace.
- [ ] Resolved runtime dependencies verified via Maven/Gradle.
- [ ] Final WAR contains the right library versions in WEB-INF/lib.
- [ ] Container-provided Servlet/JSP/WebSocket APIs are not packaged improperly.
- [ ] Libraries in CATALINA_BASE/lib and CATALINA_HOME/lib have clear container or shared roles.
- [ ] No unintended duplicate definitions of the same binary class name within the same loader scope.
- [ ] APIs crossing classloader boundaries are governed consistently.
- [ ] SPI/ServiceLoader, META-INF/services, and TCCL tested if used by the application.
- [ ] CodeSource and defining classloader can be observed when needed for investigation.
- [ ] Method/field ABIs verified when upgrading major/minor versions of key libraries.
- [ ] Startup, lazy-loaded endpoints, and background jobs tested—not just compilation.
- [ ] Listeners, threads, JDBC drivers, and caches cleaned up on undeploy/redeploy.
- [ ] Released artifacts have checksums/versions and a rollback plan.
- [ ] Common lib changes include restart plans and impact assessments for all Contexts.
- [ ] Logs exclude secrets, cookies, tokens, or customer data during debugging.

## 15. Official references

- [Apache Tomcat 10.1 - Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): Bootstrap, System, Common, and Webapp classloader model; load order and exceptions.
- [Apache Tomcat 10.1 - The Loader Component](https://tomcat.apache.org/tomcat-10.1-doc/config/loader.html): Loader delegate and WebappLoader.
- [Apache Tomcat 10.1 - JNDI Datasource How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): JDBC drivers, classloader scope, and memory leak risks.
- [Apache Tomcat 10.1 - JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): driver and factory requirements when the container provides a DataSource.
- [Apache Tomcat 10.1 - Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): deploying, reloading, and checking webapps for memory leaks.
- [Java Language Specification, Chapter 13 - Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se21/html/jls-13.html): binary contracts for classes, methods, fields, and interfaces.
- [Java SE 21 - LinkageError](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/LinkageError.html): linkage error types in the JVM.
- [JDK 21 - javap](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javap.html): inspecting method signatures, descriptors, and bytecode.
- [JDK 21 - jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): diagnostic commands for Java processes, classloaders, and runtime options.

Examples in this lesson use the Tomcat 10.1 classloader model and modern Java as a baseline. For Tomcat 9, Servlet APIs use the javax.servlet namespace; for Tomcat 10.1 and 11, use jakarta.servlet per the respective specification version. When configuring classloaders, check the documentation for your exact Tomcat branch and active loader setup.

Library version conflicts are reliably solved only when compile-time APIs and runtime bytecode align, and types crossing classloader boundaries share compatible identities. In Tomcat, start by identifying the loaded class, defining loader, and CodeSource; then inspect the dependency tree, WAR contents, Common libraries, and method signatures via javap. This approach separates missing JARs, ABI drift, duplicate classes, and wrong namespaces, allowing accurate scoped fixes and safe production deployments.
