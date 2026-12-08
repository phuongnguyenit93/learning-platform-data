# ClassCastException Caused by Same-Named Classes Loaded by Different Loaders

In web applications running on Apache Tomcat, a message like the following looks absurd at first glance:

~~~text
java.lang.ClassCastException:
  class com.example.contract.OrderEvent cannot be cast to
  class com.example.contract.OrderEvent
~~~

The class names on both sides are identical, yet the JVM still rejects the cast. This error can happen when two copies of a class carrying the **same binary name** are defined by **two different classloaders**. One copy sits in the WAR, another in Tomcat's shared libraries, or another belongs to the classloader of a previous application deployment. To the JVM, they are two separate types.

Understanding this error requires distinguishing class names, runtime `Class` objects, and the classloader that **defined** the class. In this module on Apache Tomcat architecture and operations, this is essential knowledge for organizing `WEB-INF/lib`, shared libraries, plugins, JNDI, Context lifecycles, and safe redeploy workflows. It also lets you resolve production incidents without randomly shuffling JAR order.

## 1. How does the JVM determine a class's identity?

In Java, **matching package and class names alone is not enough to be the same type**. A class is identified at runtime by the pair:

~~~text
(binary name, defining classloader)
~~~

For example:

~~~text
(com.example.contract.OrderEvent, WebappClassLoader@A)
(com.example.contract.OrderEvent, WebappClassLoader@B)
~~~

These two pairs are not equal because their defining classloaders differ. Consequently:

- Two classes can have identical bytecode and the same name yet be distinct `Class<?>` objects.
- An instance created from a class defined by loader A is not automatically an instance of the same-named class defined by loader B.
- `instanceof` and casting evaluate actual JVM type relationships, not string name equality.
- Method parameters, fields, interfaces, and generic runtime boundaries can also be affected when the two sides see different types.

Verification example:

~~~java
Class<?> typeA = objectFromA.getClass();
Class<?> typeB = objectFromB.getClass();

System.out.println(typeA.getName().equals(typeB.getName())); // May be true
System.out.println(typeA == typeB);                         // May be false
System.out.println(typeA.getClassLoader());
System.out.println(typeB.getClassLoader());
~~~

`getName()` returns the name. `==` between two `Class` objects checks whether both references point to the exact same runtime class. When loaders differ, the two classes lack the same identity even if built from the exact same `.java` file.

### 1.1. Defining loader and initiating loader

The JVM distinguishes the *defining classloader* (the loader that actually defines the class, typically via `defineClass`) from the *initiating classloader* (the loader that initiates a class load request and may delegate to another loader).

Suppose webapp A requests loading `java.lang.String`. The webapp loader may initiate the request, yet the bootstrap loader defines the class. Therefore, you cannot conclude two classes differ merely because code in two webapps called `loadClass` on different loaders. **You must identify the actual defining loader of each `Class`.**

The JVM allows loaders to delegate along parent relationships, but parents are only a lookup organization mechanism. Class identity remains anchored to the defining loader, not file paths or when `loadClass` was called.

### 1.2. Package, module, and filename do not determine identity

Two classes sharing `com.example.OrderEvent`, the same JAR checksum, the same Maven version, and the same `package` can still be distinct types if each loader defines its own copy. Conversely, if two webapps both reference a class defined by the Common loader, they share that exact single runtime type.

Java 9 and later include the Java Platform Module System (JPMS); exception messages may include module names. Modules affect access rules and code organization, but do not replace the fundamental class identity rule of binary name plus defining classloader.

## 2. Example error message and how to read it

On modern JVMs, the error can include classloader details such as:

~~~text
java.lang.ClassCastException:
  class com.example.contract.OrderEvent cannot be cast to
  class com.example.contract.OrderEvent
  (com.example.contract.OrderEvent is in unnamed module of loader
   org.apache.catalina.loader.ParallelWebappClassLoader @2a4f...;
   com.example.contract.OrderEvent is in unnamed module of loader
   java.net.URLClassLoader @7c93...)
~~~

This is an illustrative message; loader classes, exact formatting, and identifiers vary by JVM/Tomcat. Key details to inspect:

| Clue | Meaning |
|---|---|
| Same type name on both sides | Two runtime classes likely share the same binary name |
| `ParallelWebappClassLoader` | Typically associated with a Tomcat web application's classloader |
| `URLClassLoader` or framework-created loader | Could be a plugin loader, library loader, or custom loader |
| Two different loader identifiers | Crucial evidence of a class-loading boundary |
| `unnamed module` | Runtime module metadata; not the root cause by itself |
| Stack trace pointing at a cast or library call | Where the type mismatch surfaced, not necessarily where the duplicate class originated |

On older JVMs, the message may say only "X cannot be cast to X" without printing classloader details. In that case, add logging from code or inspect artifacts to confirm the two runtime type copies.

Note: `ClassCastException` also happens with differently named types lacking an inheritance relationship; not every cast error involves classloaders. Only conclude duplicate loaders when backed by class identity evidence.

## 3. Tomcat's classloader structure

Tomcat structures classloaders to isolate applications from one another and separate container code from application code:

~~~mermaid
flowchart TD
    B[Bootstrap loader: Java runtime]
    B --> P[Platform / system loader chain]
    P --> SYS[Tomcat System loader]
    SYS --> COM[Tomcat Common loader]
    COM --> WA[Webapp classloader: /orders]
    COM --> WB[Webapp classloader: /admin]
    WA --> CA[WEB-INF/classes and WEB-INF/lib of orders]
    WB --> CB[WEB-INF/classes and WEB-INF/lib of admin]
~~~

This diagram simplifies JVM classloaders to highlight Tomcat relationships. Platform/system loader names and details vary with JDK and how Tomcat is started.

| Loader / scope | Typically visible code | What to remember |
|---|---|---|
| Bootstrap / platform | Java platform APIs and classes | Do not package replacement `java.*` copies in a WAR |
| System | Bootstrap classes and Tomcat startup code | Do not use as an arbitrary holding area for app dependencies |
| Common | Container libraries shared via `common.loader` | Typically includes `$CATALINA_BASE/lib` and `$CATALINA_HOME/lib` |
| Webapp A | `WEB-INF/classes` and `WEB-INF/lib/*.jar` of app A | Can define classes with the same names as webapp B |
| Webapp B | Classes and JARs of app B | Separate classloader, independent of A |

Normally each Context has its own WebappClassLoader. When a Context reloads/redeploys, Tomcat creates a **new** classloader; same-named classes from the old and new versions are therefore distinct types as well.

### 3.1. WebappClassLoader class-loading strategy

Tomcat's WebappClassLoader generally **prioritizes application code** (`WEB-INF/classes`, then JARs in `WEB-INF/lib`) ahead of Common libraries for many application classes. This is *webapp-first* (or `delegate=false` in standard Loader configuration), unlike the parent-first behavior of many regular Java loaders.

However, important exceptions exist: Java platform classes and specification APIs the container must provide—such as Servlet/JSP/EL/WebSocket—are loaded under appropriate protective rules. Do not interpret webapp-first as permission to replace every Tomcat class.

For example, the same name `com.example.contract.OrderEvent` exists in:

~~~text
$CATALINA_BASE/lib/contracts.jar
$CATALINA_BASE/webapps/orders/WEB-INF/lib/contracts.jar
~~~

The Common loader can define one copy from `lib/contracts.jar`. Orders' webapp loader can define another copy from the webapp's own JAR. **Both copies of the same-named class can coexist.**

### 3.2. Should you enable delegate=true?

Tomcat supports `<Loader delegate="true" />` in Context configuration to change WebappClassLoader delegation rules, causing the loader to prioritize the parent first for more classes.

Do not enable `delegate=true` as your first fix for a ClassCastException. It can simply make the application pick up a different library copy, mask duplicate JARs, and introduce `NoSuchMethodError`, `LinkageError`, or version incompatibilities. The sustainable fix is identifying **a single owner for the shared API/type** and packaging dependencies along that boundary.

## 4. Three typical scenarios in Tomcat

### 4.1. Duplicate contract JAR between Common and WEB-INF/lib

Suppose `contracts.jar` defines:

~~~java
package com.example.contract;

public class OrderEvent {
    private final String orderId;

    public OrderEvent(String orderId) {
        this.orderId = orderId;
    }

    public String orderId() {
        return orderId;
    }
}
~~~

A `shared-service.jar` library in the Common loader creates an `OrderEvent` using Common's `contracts.jar`. Simultaneously, the orders application packages `contracts.jar` in `WEB-INF/lib` and loads `OrderEvent` via the webapp loader.

~~~mermaid
flowchart LR
    COM[Common loader] --> C1[OrderEvent in common contracts.jar]
    COM --> S[Shared service]
    WEB[Orders webapp loader] --> C2[OrderEvent in WEB-INF/lib/contracts.jar]
    S -->|returns Object created as C1| CAST[Webapp cast to C2]
    C2 --> CAST
    CAST --> EX[ClassCastException]
~~~

Object exchange is the trigger: if both loaders keep two separate copies without exchanging objects, the error may not surface. When the application tries to cast an object created under the Common loader to the class defined by the webapp loader, the cast fails.

**How to fix:** Place the contract API that crosses the boundary in a single shared loader, remove the duplicate copy from the scope that should not own it, and ensure both producer and consumer reference the exact same `Class`. Do not mechanically move all application dependencies into Common.

### 4.2. Two web applications exchanging objects directly

Suppose both `orders.war` and `reports.war` contain:

~~~text
WEB-INF/lib/contracts.jar
~~~

Each Context has its own classloader. `com.example.contract.OrderEvent` in orders and the same-named class in reports are two distinct runtime types. An object passing from orders to reports through an API bridge, global registry, or container-level code will not automatically cast to reports' class.

This is why Tomcat intentionally isolates webapps. If communication between applications is needed, prefer HTTP APIs, messaging, or neutral data formats (JSON, Protocol Buffers, Avro, etc.) with an explicit contract. The receiver deserializes data into types **defined by its own loader**.

Only share Java objects directly when architecture truly requires it and a contract type is defined in a shared loader. Enabling `crossContext` in Tomcat does not merge two Contexts' classloaders.

### 4.3. Reload/redeploy changes class identity

A subtle case occurs after deploying a new version:

~~~text
Before redeploy:
  com.example.contract.OrderEvent @ WebappClassLoader#old

After redeploy:
  com.example.contract.OrderEvent @ WebappClassLoader#new
~~~

Even when both point to the exact same JAR path and bytecode, `#old` differs from `#new`. An object still alive from the previous deployment cannot be cast to the new deployment's type.

Why would old objects still exist?

- Threads created by the application were not stopped, retaining references to old classes or callbacks.
- ThreadLocal/MDC entries on worker threads were not cleaned up.
- Globally registered MBeans, timers, schedulers, logging appenders, or listeners were not unregistered.
- `static` caches/registries in a library loaded by the Common loader retained webapp objects.
- A plugin manager or background executor retained instances from the old classloader.

Besides ClassCastException, this kind of leak also causes heap growth across redeploys. Restarting Tomcat may make symptoms vanish temporarily, but does not fix lifecycle management root causes.

## 5. Java experiment: same name, same bytecode, different types

The following experiment uses plain Java to reproduce the mechanism before examining Tomcat. It creates two independent URLClassLoaders, both loading the same `Payload.class` file.

### 5.1. Shared class

Create `src/com/example/dto/Payload.java`:

~~~java
package com.example.dto;

public class Payload {
    public Payload() {
    }

    public String value() {
        return "hello";
    }
}
~~~

### 5.2. Program using two classloaders

Create `ClassIdentityDemo.java`:

~~~java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class ClassIdentityDemo {
    public static void main(String[] args) throws Exception {
        URL classes = Path.of("classes").toAbsolutePath().toUri().toURL();
        URL[] classpath = { classes };

        try (URLClassLoader loaderA = new URLClassLoader(classpath, null);
             URLClassLoader loaderB = new URLClassLoader(classpath, null)) {

            Class<?> typeA = Class.forName(
                    "com.example.dto.Payload", true, loaderA);
            Class<?> typeB = Class.forName(
                    "com.example.dto.Payload", true, loaderB);

            Object valueFromA = typeA.getDeclaredConstructor().newInstance();

            System.out.println("Same name: " +
                    typeA.getName().equals(typeB.getName()));
            System.out.println("Same Class object: " + (typeA == typeB));
            System.out.println("B accepts A: " + typeB.isInstance(valueFromA));
            System.out.println("Defining A: " + typeA.getClassLoader());
            System.out.println("Defining B: " + typeB.getClassLoader());

            try {
                typeB.cast(valueFromA);
            } catch (ClassCastException exception) {
                System.out.println("Expected ClassCastException:");
                exception.printStackTrace(System.out);
            }
        }
    }
}
~~~

Note: `null` is passed as the parent to URLClassLoader in this example so both loaders share only platform classes via bootstrap rather than delegating to the application classloader running the demo. This setup is for experimentation, not a recommendation for parent loader configuration in production applications.

### 5.3. Compile and run

From the directory containing `src` and `ClassIdentityDemo.java`:

~~~bash
mkdir -p classes
javac -d classes src/com/example/dto/Payload.java
javac ClassIdentityDemo.java
java ClassIdentityDemo
~~~

Expected core output:

~~~text
Same name: true
Same Class object: false
B accepts A: false
Defining A: java.net.URLClassLoader@...
Defining B: java.net.URLClassLoader@...
Expected ClassCastException:
java.lang.ClassCastException: ...
~~~

Hash codes and message formatting vary by JVM. `typeB.cast(valueFromA)` fails even though both loaders read the **exact same** `Payload.class` file. The experiment proves the issue lies in classloader identity, not necessarily differences between two JAR versions.

### 5.4. Try varying and predicting

If both `typeA` and `typeB` are loaded via the same `loaderA`, they reference the same `Class` and `typeB.isInstance(valueFromA)` is true. If `loaderB` is a child of `loaderA` and delegates the `Payload` load request to its parent, it also receives the exact `Class` defined by `loaderA`. However, if the child redefines the class locally instead of delegating, you again get two different types.

This also explains why changing delegation can change symptoms, yet **eliminating duplicate definitions and unifying ownership** is the true design goal.

## 6. API/implementation boundaries: designing properly to share objects

When plugins or services in different loaders must interact with an application, determine where to place the **contract** before deciding where to place implementations.

One pattern:

~~~text
Tomcat Common loader
  ├── plugin-api.jar             (interfaces/DTOs truly needing sharing)
  └── plugin-manager.jar         (manages plugin lifecycle)

Orders WebappClassLoader
  ├── WEB-INF/classes           (application)
  └── WEB-INF/lib/orders-impl.jar

Reports WebappClassLoader
  ├── WEB-INF/classes           (another application)
  └── WEB-INF/lib/reports-impl.jar
~~~

In this model, if an interface like `com.example.spi.TaskHandler` lives in Common and is **not defined redundantly** inside webapps, implementations inside webapps can implement that exact interface. The interface defined by the Common loader becomes the single type contract when interacting with Common-tier code.

Even so, webapp implementation classes must not be retained indefinitely in Common-level singletons. Registries must unregister and remove references when the Context stops, otherwise the application's classloader will not be garbage collected on redeploy.

When direct Java object interaction is unnecessary, a less classloader-coupled approach is using plain DTOs at service boundaries: one side serializes to JSON or a contract format, and the other parses into objects of its own loader. Do not treat serialization as a way to bypass type safety arbitrarily; always validate data and apply proper schemas/versioning.

## 7. Diagnosing right at the cast site

When encountering an error in practice, capture **both `Class<?>` objects on either side of the cast**, rather than looking solely at the class name in the exception.

Suppose a service returns `Object value`, and a Servlet expects `OrderEvent`:

~~~java
Object value = sharedService.loadEvent();
Class<?> actualType = value.getClass();
Class<?> expectedType = OrderEvent.class;

System.out.println("Actual name: " + actualType.getName());
System.out.println("Expected name: " + expectedType.getName());
System.out.println("Same runtime type: " + (actualType == expectedType));
System.out.println("Assignable: " +
        expectedType.isAssignableFrom(actualType));
System.out.println("Instance: " + expectedType.isInstance(value));

System.out.println("Actual loader: " + actualType.getClassLoader());
System.out.println("Expected loader: " + expectedType.getClassLoader());
~~~

If the names match yet `actualType == expectedType` is false, trace their defining origins next. `isAssignableFrom` and `isInstance` reflect real type assignability: a subclass is accepted without being the identical `Class` object, whereas two same-named classes defined by two independent loaders lack that assignability relationship.

### 7.1. Recording bytecode origin with CodeSource

The JVM generally lets you trace the URL of the class or JAR that defined a class via its protection domain:

~~~java
import java.security.CodeSource;
import java.security.ProtectionDomain;

public final class ClassOrigin {
    private ClassOrigin() {
    }

    public static void print(String label, Class<?> type) {
        ClassLoader loader = type.getClassLoader();
        ProtectionDomain domain = type.getProtectionDomain();
        CodeSource source = domain == null ? null : domain.getCodeSource();

        System.out.println("== " + label + " ==");
        System.out.println("name: " + type.getName());
        System.out.println("class identity: " +
                System.identityHashCode(type));
        System.out.println("defining loader: " + loader);
        System.out.println("loader identity: " +
                (loader == null ? "bootstrap" :
                        System.identityHashCode(loader)));
        System.out.println("code source: " +
                (source == null ? "unknown" : source.getLocation()));
    }
}
~~~

Use on both sides:

~~~java
ClassOrigin.print("actual", value.getClass());
ClassOrigin.print("expected", OrderEvent.class);
~~~

Output may resemble:

~~~text
== actual ==
name: com.example.contract.OrderEvent
defining loader: java.net.URLClassLoader@9a3b...
code source: file:/opt/tomcat/lib/contracts.jar

== expected ==
name: com.example.contract.OrderEvent
defining loader: ParallelWebappClassLoader
code source: file:/opt/tomcat/webapps/orders/WEB-INF/lib/contracts.jar
~~~

This is example output only. `CodeSource` can be null; dynamically generated classes, bootstrap classes, or special classloading modes do not always expose a convenient source URL. Under restrictive security policies, querying protection domains may also be restricted. Handle missing origins gracefully and never let diagnostic code break requests.

When logging in production, use a logger with a request ID rather than `System.out`. Never return internal paths, secret paths, or detailed deployment internals in HTTP responses to clients.

### 7.2. Compare loaders from the types themselves, not only TCCL

You can inspect the thread context classloader (TCCL):

~~~java
ClassLoader tccl = Thread.currentThread().getContextClassLoader();
System.out.println("TCCL: " + tccl);
~~~

The TCCL is the loader frameworks/SPIs may use to find classes and resources in the current thread's context. It is **not necessarily** the defining loader of `value.getClass()` or `OrderEvent.class`. Thus, logging TCCL helps investigate discovery causes, but does not replace checking the two actual runtime types.

### 7.3. Listing duplicate resources

A class can exist at multiple URLs. To find class resources visible from a loader:

~~~java
import java.net.URL;
import java.util.Enumeration;

ClassLoader loader = Thread.currentThread().getContextClassLoader();
String resource = "com/example/contract/OrderEvent.class";
Enumeration<URL> locations = loader.getResources(resource);

while (locations.hasMoreElements()) {
    System.out.println(locations.nextElement());
}
~~~

Multiple URLs signal that duplicate classes/JARs must be investigated. However, `getResources` only lists resources visible to the current loader according to its search algorithm; it **does not prove** which URL defined a particular object. To confirm an object's origin, use `value.getClass()` and `CodeSource` as shown above.

## 8. Inspecting WAR contents and shared libraries

In standalone Tomcat, inspect at least three locations:

~~~text
$CATALINA_BASE/lib/
$CATALINA_HOME/lib/
<deployed-app>/WEB-INF/lib/
~~~

Actual paths depend on `catalina.properties`, `common.loader`, CATALINA_BASE/CATALINA_HOME, and Host configuration. Some applications use `WEB-INF/classes` or JARs provided via custom resource sets; include those sources in your inventory if they appear in logs.

### 8.1. Checking JARs in the WAR

List files in the WAR:

~~~bash
jar tf orders.war
~~~

Look for duplicate dependency clues:

~~~bash
jar tf orders.war | grep 'WEB-INF/lib/.*contracts.*\.jar'
~~~

On Windows PowerShell:

~~~powershell
jar tf orders.war | Select-String 'WEB-INF/lib/.*contracts.*\.jar'
~~~

`jar tf` only lists archive entries, without checking classes inside each nested JAR. If needed, extract the WAR into a separate inspection directory and inspect the JAR contents:

~~~bash
mkdir -p inspect-war
cd inspect-war
jar xf ../orders.war
jar tf WEB-INF/lib/contracts.jar | grep 'com/example/contract/OrderEvent.class'
~~~

Use only a separate inspection directory; never unpack on top of a running Context directory. With Spring Boot executable JARs, classes and dependencies typically live under `BOOT-INF/classes` and `BOOT-INF/lib`, so inspection paths differ from traditional WARs.

### 8.2. Checking Tomcat-level libraries

Linux example:

~~~bash
find "$CATALINA_BASE/lib" "$CATALINA_HOME/lib" \
  -type f -name '*.jar' -print
~~~

If both variables point to the same location, results may contain duplicates; deduplicate when summarizing. Do not search only for the filename `contracts.jar`: differently named JARs can still contain the exact same `com/example/contract/OrderEvent.class` file.

Locating the class origin via `CodeSource` is the fastest step when reproducible. Then investigate why that JAR exists within that loader's scope.

### 8.3. Checking Maven and Gradle dependency trees

With Maven:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=com.example:contracts
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency contracts --configuration runtimeClasspath
~~~

These are illustrative commands for real projects; runtime configurations and dependency coordinates must match your build tool. Dependency trees uncover transitive paths, yet **do not list** JARs placed manually by administrators in Tomcat's Common loader. Always compare both build artifacts and the runtime environment.

If a runtime dependency is provided by Tomcat, Maven's `provided` scope or Gradle's equivalent prevents redundant packaging into the WAR. Only mark a dependency `provided` once you confirm the target container actually supplies a compatible copy; otherwise the application will hit `ClassNotFoundException`.

## 9. Distinguishing classloader errors from API version errors

The following errors can involve classpaths/classloaders, yet manifest differently:

| Exception or symptom | Typical cause | First check |
|---|---|---|
| `ClassCastException: X cannot be cast to X` | Two runtime classes share a binary name but have different defining loaders | Log `actual.getClassLoader()` and `expected.getClassLoader()` |
| `ClassCastException: X cannot be cast to Y` | Incompatible types; may be unrelated to duplicate loaders | Check inheritance/interfaces, and loaders if suspected |
| `NoClassDefFoundError` / `ClassNotFoundException` | Class cannot be found or properly initialized/linked | Class origin, missing dependencies, and root-cause error |
| `NoSuchMethodError` | Runtime code differs from the binary API used at compile time | Dependency versions and actual bytecode |
| `LinkageError: loader constraint violation` | Types loaded across loader boundaries violate linkage constraints | Types in method signatures and each side's defining loader |
| `ServiceConfigurationError: ... not a subtype` | SPI provider does not implement the exact runtime interface expected by consumer | Provider/consumer APIs and service descriptor file |
| `IllegalArgumentException: argument type mismatch` during reflection | Runtime argument incompatible with method parameter; may involve loaders | `Method.getParameterTypes()` and `arg.getClass()` |
| Error appears only after redeploy | Old classloader retained by threads/caches/registries | Classloader identities before/after deploy and lingering references |

Do not try to fix everything by bumping a library version. A `NoSuchMethodError` may be solved by version alignment, whereas `X cannot be cast to X` requires identifying who defines the type and which boundary the object crosses.

### 9.1. Why can the error surface late?

Tomcat can deploy successfully even when duplicate classes exist. The JVM only checks certain type relationships when code performs a cast, invokes a method, links a signature, or when a framework loads a provider. Consequently, the same WAR can run for hours before failing when a rarely executed path invokes a plugin or cache returning an object from another loader.

Trace **the object's path to the cast site**, not just duplicate JARs. Ask: who creates the object, who holds it, who invokes the method, and who selects the loader for the expected type? Saying "same class name" and "same JAR file" is not enough to explain how an object crossed a boundary.

## 10. TCCL, SPI, and framework discovery

Many frameworks use the thread context classloader to locate providers and resources. Example `ServiceLoader`:

~~~java
import java.util.ServiceLoader;

ServiceLoader<TaskHandler> providers =
        ServiceLoader.load(TaskHandler.class);

for (TaskHandler provider : providers) {
    provider.handle();
}
~~~

In this example, `TaskHandler.class` is the **type contract** expected by the consumer. `ServiceLoader` may use the TCCL to discover providers, yet the implementing class must still implement the **exact runtime interface** of `TaskHandler.class`. If a plugin loader loads another copy of `TaskHandler`, the provider will be judged not a subtype.

Some plugin systems explicitly set the TCCL when executing plugin code:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(pluginLoader);
    // Run discovery/callback operations per plugin contract.
} finally {
    thread.setContextClassLoader(previous);
}
~~~

Changing the TCCL can change how providers/resources are **found**; it does not turn same-named classes from two loaders into the same type. Always restore the TCCL in `finally` because Tomcat reuses worker threads. Never leave a TCCL pointing to an old loader after undeploy, as that can block garbage collection.

### 10.1. Dynamic proxies and reflection

A Java dynamic proxy is created against specific interface `Class` objects and a classloader. If a consumer expects an interface of the same name defined by a different loader, `instanceof` or casting can fail. Similarly, reflection may find a method with the right name whose parameter expects a `Class` with a different identity than the actual argument.

When debugging proxies, log:

- Interfaces from `proxy.getClass().getInterfaces()`.
- Defining loaders of the proxy class and each interface.
- Runtime class of the passed object/argument.
- Actual method parameter signatures from `Method.getParameterTypes()`.

Do not try to work around it with `Class.forName` in an arbitrary loader and keep casting; define the contract type that both sides must share.

## 11. Reload, undeploy, and memory leaks

Tomcat creates a new WebappClassLoader for each new deployment. The old classloader can only be garbage collected when no objects, threads, or registries hold references to that classloader or to the classes/objects it defined.

Risk example:

~~~java
// Application code called at Context startup:
GlobalRegistry.register(new OrderEventListener());
~~~

If `GlobalRegistry` is defined by the Common loader and stores listeners in a `static List`, the registry outlives the Context. On redeploy, the old listener remains retained in the Common registry and the old classloader is never freed.

Lifecycle management pattern:

~~~java
public class AppLifecycleListener implements ServletContextListener {
    private OrderEventListener listener;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        listener = new OrderEventListener();
        GlobalRegistry.register(listener);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (listener != null) {
            GlobalRegistry.unregister(listener);
            listener = null;
        }
    }
}
~~~

This example assumes the registry offers a thread-safe `unregister` API. In real applications, ensure the registry holds no references after removal and no callbacks are still in flight. Other resources such as executors, timers, MBeans, shutdown hooks, manually registered JDBC drivers, ThreadLocals, and logging listeners must also be cleaned up by their owners.

Tomcat can detect or warn about certain webapp classloader leaks, yet cannot fix every case where an application registers callbacks into external systems. If an error occurs only after several redeploys and disappears when restarting the whole JVM, inspect old classloaders and surviving references in particular.

### 11.1. Do not store HttpServletRequest or webapp objects in global statics

A `static` field belonging to a class defined by a **webapp loader** lives only within that loader's scope; after redeploy, a fresh static field exists. However, a `static` field belonging to a class defined by the **Common loader** lives for the lifetime of the Tomcat process and can retain objects from any webapp. This is a critical distinction when analyzing memory leaks.

Do not register requests, responses, session objects, or webapp beans into JVM-wide caches/registries without explicit lifecycle bounds. If metadata must be stored, prefer identifiers or immutable data that hold no references to application objects/classloaders.

## 12. Fix strategies by root cause

| Confirmed root cause | Preferred fix | What to avoid |
|---|---|---|
| Contract JAR packaged in both Common and WAR | Choose one owner loader for the contract, remove the unnecessary copy, and test both sides | Merely renaming JARs or flipping delegate arbitrarily |
| Two WARs exchanging Java objects directly | Use schema-backed APIs/messaging or a contract placed in a controlled shared loader | Treating crossContext as a classloader merger |
| SPI provider carries its own copy of the interface | Place contract interface in a shareable loader and avoid duplicating API in provider | Only changing TCCL without checking `provider instanceof interface` |
| Plugin loader reloads parent APIs locally | Configure plugin loader to delegate APIs to parent; isolate only implementation | Setting parent=null for all classes without an allowlist |
| Old webapp loader lingers after redeploy | Unregister callbacks, registries, threads, MBeans, and ThreadLocals on stop | Using JVM restart as the sole fix |
| Transitive dependency pulls in an old API | Exclude the duplicate dependency and align version with the owner | Relying on lucky JAR file ordering |
| `javax.servlet` and `jakarta.servlet` mixed | Match the Tomcat/Servlet generation and rebuild dependencies | Manually casting or renaming packages at runtime |

### 12.1. Choosing where to place contract types

In standalone applications that do not exchange Java objects with container plugins or other webapps, keeping domain classes **inside the WAR** is usually simplest and safest. There is no reason to push all domain classes/libraries into Common.

In container-managed plugin systems, contract APIs crossing boundaries can live in Common. Webapps then consume the Common-provided contract while keeping implementations and internal dependencies inside the webapp. This requires strict version governance: upgrading a contract in Common can affect multiple applications.

In multi-service architectures, prefer network contracts and versioned schemas; that provides better version and lifecycle isolation across JVMs/Contexts.

### 12.2. Aligning code and deployment config

The real fix often requires both build changes and infrastructure updates:

1. Update POM/Gradle so dependency scopes and exclusions are accurate.
2. Verify post-build artifacts contain no unintended duplicate copies.
3. Check Common lib of the exact running CATALINA_BASE/CATALINA_HOME.
4. If updating JARs in the Common loader, plan a Tomcat restart because classes already loaded in the JVM are not replaced merely by overwriting files on disk.
5. If replacing only the WAR, redeploy the Context procedurally and ensure proper cleanup.
6. Re-verify `ClassOrigin` or equivalent logs on the new runtime.

Do not overwrite a JAR while the JVM is using it and conclude the new classes are active. Runtime state depends on loaded classes, loader lifetimes, and deployment policies.

## 13. Production incident response workflow

When a same-named `ClassCastException` appears in Tomcat:

1. **Capture context:** timestamp, Context path, artifact version, request ID, stack trace, and whether a recent redeploy/restart occurred.
2. **Identify the cast boundary:** the line of code/framework performing the cast and where the object entered from (plugin, JNDI, callback, cache, another Webapp, or shared layer).
3. **Log both runtime types:** `actual.getClass()`, expected `Class`, defining loaders, and CodeSources of both.
4. **Inventory JARs:** compare `WEB-INF/classes`, `WEB-INF/lib`, Common lib, and custom classloaders; check paths and versions.
5. **Inspect dependency trees:** look for transitive inclusions, inconsistent shading, exclusions, or wrong scopes.
6. **Check lifecycle:** if the error occurs only after redeploy, look for worker threads/callbacks/registries retaining objects from old classloaders.
7. **Fix ownership:** give the contract a single runtime owner or switch communication to neutral data; do not merely reorder the classpath.
8. **Test:** rebuild, deploy to staging, exercise the exact failing flow, and run multiple reload/redeploy cycles if leaks are possible.
9. **Verify in production:** verify new loader identities, error rates, post-redeploy heap behavior, and artifact versions across all nodes.

Do not leave verbose class-loading debug logs enabled in production long-term. If JVM class-loading logs are needed, depending on JDK you can use `-verbose:class` or unified logging such as `-Xlog:class+load=info`; apply in staging or a controlled diagnostic window because logs can be huge.

### 13.1. Example investigation scenario

An `/orders/export` API works normally after a fresh deploy. After three redeploys, the API intermittently throws:

~~~text
com.example.export.ExportJob cannot be cast to
com.example.export.ExportJob
~~~

When logs are captured, the actual type comes from `ParallelWebappClassLoader@old`, while the expected type comes from `ParallelWebappClassLoader@new`. Investigation reveals an old scheduler was never stopped and kept submitting `ExportJob` instances into a Common-level registry.

The fix is stopping the scheduler in `contextDestroyed`, unregistering listeners/registries, draining queues holding old objects, and ensuring the new deployment never receives Java objects from the old loader. Replacing a JAR with an identical copy would not fix this because bytecode is not why the identities differed.

### 13.2. When are thread dumps or heap analysis needed?

If a classloader leak after redeploy is suspected, thread dumps help locate threads created by the old application that are still running or waiting. Heap analysis (when authorized and after assessing impact) reveals reference paths retaining the old WebappClassLoader, such as static registries, timers, executors, or ThreadLocals. A heap dump can contain sensitive data, so protect it under operational policies and never collect it casually.

To confirm a fix, verify the old loader is no longer retained after the Context stops and the system has had a chance to garbage collect. Do not check only whether the exception disappeared on a single request.

## 14. Pitfalls and misconceptions

**"Both classes have the same checksum, so they can definitely be cast."** False. Identical bytecode does not change defining loader identity.

**"The class names are the same, so ClassCastException is a JVM bug."** False. The JVM intentionally isolates classes by loader. This mechanism lets two webapps use different versions inside the same Tomcat.

**"Enabling delegate=true always fixes it."** Not necessarily. It may shift the error to incompatible versions/APIs and break application isolation.

**"The TCCL is the webapp loader, so the object must have been created by that loader."** Not necessarily. Check `object.getClass().getClassLoader()`.

**"Every classloader error comes from two JARs with different versions."** False. The exact same bytecode can yield two distinct classes; version mismatches can also cause other errors like `NoSuchMethodError`.

**"The error vanished after restarting Tomcat, so it's fixed."** False. Restarting wipes old classloaders, registries, and threads, masking leaks that surface only across redeploys.

**"Using reflection or casting through Object bypasses the cast."** False. Reflection, `Class.cast`, and method invocations still enforce runtime type compatibility. Casting through `Object` does not alter class identity.

**"Putting all JARs in Common to share them is better."** False. This couples multiple applications to a single version and heightens conflict, leak, security, and cascading upgrade risks.

**"Any objects implementing an interface with the same name can interoperate."** False. The `com.example.spi.TaskHandler` interface itself must also be the exact same runtime interface defined in the same loader.

## 15. Verification exercises

### Exercise 1: Proving class identity

Run the `ClassIdentityDemo` program from Section 5. Predict the values of `typeA.getName().equals(typeB.getName())`, `typeA == typeB`, and `typeB.isInstance(valueFromA)` beforehand, then explain why the three results do not contradict each other.

Next, modify the program to load both types using `loaderA`. Compare the results. Try configuring `loaderB` to delegate to `loaderA`, then state the condition for the class to be defined once.

### Exercise 2: Handling a duplicate contract JAR

Simulate two copies of `contracts.jar`: one in `$CATALINA_BASE/lib` and one in `orders.war/WEB-INF/lib`. Decide where the contract should live if only orders uses it; if a Common-level plugin must exchange objects with orders, how does that choice change? Explain the decision using class identity and dependency scope.

### Exercise 3: Diagnosing a post-redeploy failure

An error report appears after the third reload. The message shows two `ParallelWebappClassLoader` instances with different identities; JAR checksums on both sides match. Plan how to collect evidence from registries, threads, MBeans, and TCCL; propose lifecycle cleanup and how to verify the old loader is freed.

### Exercise 4: Distinguishing cast errors from version mismatches

Contrast two situations: (a) `ClassCastException` with identical binary names and two different loaders; (b) `NoSuchMethodError` when calling a method present only in a newer library version. For each case, identify which logs to collect, which JAR origins to inspect, and which fix is likely to work.

## 16. Prevention checklist

- Identify the proper owner scope for each contract API before packaging JARs.
- Do not arbitrarily place the same contract JAR in both Common and WEB-INF/lib when objects cross between the two loaders.
- Keep application-internal dependencies in WEB-INF/lib; share in Common only when necessary and manage versions centrally.
- Inspect Maven/Gradle dependency trees and **the actual built artifact contents**.
- For plugins/SPIs, ensure the interface on provider and consumer sides is the exact same runtime `Class`.
- Across multiple WARs, prefer HTTP/messaging and schemas instead of sharing domain objects directly.
- Do not treat TCCL or CodeSource as class identity; always compare defining loaders.
- Do not use `delegate=true` as a generic patch.
- Clean up threads, ThreadLocals, schedulers, listeners, MBeans, and registries when the Context stops.
- Test both fresh startup and multiple reload/redeploy cycles whenever callbacks or shared code exist.
- When debugging, record the stack trace, actual/expected `Class`, loader identities, CodeSources, and artifact versions.
- After fixing, confirm duplicate definitions are eliminated or intentionally isolated.

## 17. Key takeaways

**To the JVM, a class is not just the name `com.example.Type`; it is the pair `(binary name, defining classloader)`.** Therefore, two classes with identical names and identical bytecode still cannot be cast to each other if defined by two independent classloaders. Tomcat has a Common loader for shared libraries and a separate WebappClassLoader for each Context; each redeploy can also create a new webapp loader.

When encountering `ClassCastException: X cannot be cast to X`, capture `actual.getClass()` and expected `Class`, compare defining loaders and CodeSources, and trace where the object crossed a boundary. Fix it through clear contract ownership, removing unnecessary duplicate dependencies, and cleaning up resources bound to the classloader. These steps address the root cause instead of merely making symptoms vanish temporarily after a restart.
