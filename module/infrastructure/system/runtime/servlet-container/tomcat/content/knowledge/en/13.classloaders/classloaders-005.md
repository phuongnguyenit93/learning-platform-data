# delegate and Its Effect on Class Lookup Order

When a Java application runs inside Apache Tomcat, finding a class is not as simple as searching every JAR for a class name and picking the first file. The JVM relies on a **class loader** to determine which class gets loaded and from which source. Tomcat organizes multiple class loaders in a hierarchy to separate container code from application code and allow web applications to use different dependencies.

The `delegate` attribute of Tomcat's Webapp Loader determines whether, when an application requests a class load, Tomcat prioritizes asking the parent class loader first or searching `WEB-INF/classes` and `WEB-INF/lib` first. A small choice in this configuration can cause an application to use **two different versions of the same library**, resulting in `NoSuchMethodError`, `ClassCastException`, or a subtle behavioral change.

This lesson explains class loading and parent delegation in Tomcat, how `delegate=true` or `false` changes class lookup order, mandatory exceptions for platform classes and APIs implemented by Tomcat, how to diagnose the actual JAR source, and when this setting should or should not be modified.

## 1. What does a class loader determine?

### 1.1. A class loader does more than find files

A Java `ClassLoader` loads class definitions from sources such as JARs, class directories, modules, or other locations. The JVM uses the class loader to identify and link classes at runtime.

Two definitions with the **same fully qualified name** (`com.example.model.User`) loaded by two different class loaders are **two distinct types** to the JVM:

~~~text
Webapp A loader -> com.example.model.User
Webapp B loader -> com.example.model.User

The class names are identical,
but the Java type identities are not.
~~~

Therefore, in a Tomcat server hosting multiple WARs, classes from application A's `WEB-INF/lib` are generally invisible to application B. This lets each WAR use its own dependencies while preventing arbitrary sharing of class objects across two loaders.

### 1.2. What is parent delegation?

In Java's standard delegation model, a class loader asked to load a class **consults its parent loader first**. If the parent finds the class, the parent's result is used; the child loader searches its own sources only when the parent cannot find it.

Conceptual example:

~~~text
Request to load com.example.Util
           |
           v
      Child Loader
           |
           v
     Ask Parent first
       /         \
  Found          Not found
      |              |
  Use parent's   Search Child's
  class          sources
~~~

The benefit of parent-first is that platform classes or shared libraries can be shared consistently. However, if both container and application include different versions of a JAR, parent-first can cause the container's version to win over the version bundled in the WAR.

### 1.3. Class identity and visibility

Three key principles apply:

- **Class identity** consists of the class name and the defining class loader.
- A child loader can generally access classes provided by its parent through delegation; a parent does not automatically see classes present only in a child.
- Two webapp loaders can each load a class of the same name from their own JARs without sharing the same Class object.

Loader visibility boundaries do not replace security controls. Applications must still protect access to files, secrets, databases, and networks with appropriate policies.

## 2. Tomcat's class loader hierarchy

### 2.1. Default diagram

Tomcat 11 describes the common class loader hierarchy as follows:

~~~mermaid
flowchart TD
    B["Bootstrap / JVM platform"] --> S["System"]
    S --> C["Common"]
    C --> W1["Webapp A"]
    C --> W2["Webapp B"]
    C --> W3["Webapp C"]
~~~

This is a parent–child relationship diagram, **not** the class loading order for every situation. The lookup order inside a webapp loader also depends on `delegate` and protected exceptions.

| Loader | Primary role | Typical classes or resources |
|---|---|---|
| Bootstrap / JVM platform | Java platform classes | `java.lang.*`, Java runtime APIs, and platform modules |
| System | Tomcat bootstrap code when run via standard scripts | `bootstrap.jar`, JULI, and startup components |
| Common | Tomcat libraries and shared libraries available to the container and webapps | `$CATALINA_BASE/lib`, `$CATALINA_HOME/lib` per configuration |
| Webapp A | Classes belonging to WAR A | `WEB-INF/classes` and `WEB-INF/lib/*.jar` of A |
| Webapp B | Classes belonging to WAR B | `WEB-INF/classes` and `WEB-INF/lib/*.jar` of B |

On modern Java, the JVM platform may use multiple loaders/modules and not every Java class is defined by a single loader named Bootstrap. This diagram helps illustrate Tomcat's documented structure; do not deduce all JPMS internals from this figure alone.

### 2.2. System loader

When launched using `catalina.sh` or `catalina.bat`, Tomcat constructs the classpath for bootstrap components itself rather than simply using the shell's `CLASSPATH` variable directly.

Components involved may include:

- `$CATALINA_HOME/bin/bootstrap.jar`.
- `$CATALINA_BASE/bin/tomcat-juli.jar` or `$CATALINA_HOME/bin/tomcat-juli.jar`.
- Startup library code referenced via manifests.

Do not add application dependencies directly to the bootstrap classpath, as it widens sharing scope and makes upgrades harder to manage.

### 2.3. Common loader

The Common loader provides classes to **Tomcat internals and all web applications**. Default search locations are specified in `$CATALINA_BASE/conf/catalina.properties` via `common.loader`.

The default configuration checks sources in order:

1. Loose classes and resources in `$CATALINA_BASE/lib`.
2. JARs in `$CATALINA_BASE/lib`.
3. Loose classes and resources in `$CATALINA_HOME/lib`.
4. JARs in `$CATALINA_HOME/lib`.

In setups with separate CATALINA_HOME and CATALINA_BASE, `BASE/lib` is the better place for libraries shared by **one instance**; `HOME/lib` belongs to the Tomcat installation and may be shared across multiple instances.

Libraries in Common have wide scope. If two WARs need different versions of a library, do not put that library in Common just to avoid packaging it into WARs.

### 2.4. Each web application has its own class loader

Tomcat creates a webapp loader for each deployed application. Classes and resources reside under:

~~~text
shop.war
├── META-INF/
├── WEB-INF/
│   ├── classes/
│   │   ├── com/example/shop/OrderService.class
│   │   └── application.properties
│   └── lib/
│       ├── jackson-databind-x.y.z.jar
│       ├── httpclient-x.y.z.jar
│       └── shop-core.jar
└── index.html
~~~

Code in a WAR's `WEB-INF/classes` and `WEB-INF/lib` is normally visible only within that application. A class in Common does not automatically see classes that exist only in a WAR's `WEB-INF/classes`.

## 3. The delegate attribute of Webapp Loader

### 3.1. delegate=false: Tomcat's default

According to Tomcat 11 Loader documentation, `delegate` defaults to `false`. The webapp loader prioritizes searching within the application first and then checks parent loaders, except for platform classes and APIs requiring mandatory delegation.

Configuration equivalent to the default option:

~~~xml
<Context>
    <Loader delegate="false" />
</Context>
~~~

In most standard WARs, you can **omit** the Loader element; Tomcat creates a default Loader.

Searching the application first allows a WAR to carry its own dependency versions, even when a library with matching class names already exists in Common.

### 3.2. Class lookup order when delegate=false

For classes **allowed to take precedence in the webapp**, the high-level order published by Tomcat is:

~~~text
1. JVM Bootstrap/platform classes
2. WEB-INF/classes
3. WEB-INF/lib/*.jar
4. System class loader
5. Common class loader
~~~

Explanation:

- Java platform classes cannot be overridden by a WAR merely by copying a same-named class into WEB-INF.
- For regular application dependencies, `WEB-INF/classes` takes precedence over JARs in `WEB-INF/lib`.
- If the class is not found in the webapp, the loader may delegate to parents to search System/Common.
- A class from Common cannot arbitrarily load a class that exists only in a child webapp.

The order above applies to general class lookup; protected namespaces are explained in the next section.

### 3.3. delegate=true: parent-first

When configured as:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

the webapp loader follows the parent-first model. The lookup order is typically:

~~~text
1. JVM Bootstrap/platform classes
2. System class loader
3. Common class loader
4. WEB-INF/classes
5. WEB-INF/lib/*.jar
~~~

If Common has `com.example.JsonHelper`, that class is chosen before a same-named copy in `WEB-INF/lib`. If the parent cannot find the class, the webapp loader can still load the application-packaged copy.

`delegate=true` **does not disable** `WEB-INF/classes` and `WEB-INF/lib`. It swaps precedence when the same class is present in both the parent and the webapp.

### 3.4. Direct comparison table

| Scenario | `delegate=false` | `delegate=true` |
|---|---|---|
| Class only in WAR | Loads WAR's class | Loads WAR's class |
| Class only in Common | Loads Common's class | Loads Common's class |
| Regular class with same name in both WAR and Common | Prioritizes WAR | Prioritizes Common |
| Duplicate class in `WEB-INF/classes` and `WEB-INF/lib`, absent in parent | Prioritizes `WEB-INF/classes` | Prioritizes `WEB-INF/classes` |
| Java platform / Tomcat-protected Jakarta API classes | Cannot be arbitrarily overridden | Still prioritizes platform/container API |
| Two WARs using different dependencies | Each WAR uses its own copy | Still independent if Common lacks that class; if Common has it, the shared copy may win |

Because changes can happen silently, verify actual class origins before and after enabling `delegate=true`.

## 4. Exceptions that delegate cannot override

### 4.1. Java platform classes

Core classes such as `java.lang.String`, `java.util.List`, or Java platform APIs cannot be replaced by a WAR bundling its own copy.

Placing a class named `java.lang.String` in `WEB-INF/classes` will not turn it into a replacement implementation for the JVM's String.

On modern Java, many APIs belong to JDK modules. Replacing platform components follows separate rules regarding modules and upgradeable modules; that is not the purpose of `delegate` on Webapp Loader.

### 4.2. Jakarta APIs implemented by Tomcat

Tomcat always prioritizes delegation for Jakarta EE APIs belonging to specifications Tomcat provides, such as:

- Jakarta Servlet: `jakarta.servlet.*`.
- Jakarta Pages / JSP.
- Jakarta Expression Language (EL).
- Jakarta WebSocket API.

For example, a WAR for Tomcat 11 should compile against a compatible Servlet API, but should not package another `jakarta.servlet-api.jar` into `WEB-INF/lib` attempting to replace the container's Servlet API classes.

This is a critical exception: setting `delegate=false` **does not** let the WAR's copy of the Servlet API beat Tomcat's copy. This ensures interfaces and container implementations share the exact same class identity.

### 4.3. Namespace does not mean all Jakarta EE APIs are provided by Tomcat

Tomcat is a servlet container, not a full Jakarta EE Platform. Do not conclude that every `jakarta.*` package is always provided by Tomcat.

For example, JPA, CDI, Jakarta REST, or Jakarta Mail only work when the application/runtime provides a suitable implementation. The scope of APIs protected by Tomcat must be checked against the specifications Tomcat actually implements.

If an application needs an API Tomcat does not provide, those dependencies may need to live in the WAR or be configured at an appropriate level per the framework's contract.

### 4.4. Different API namespaces across Tomcat versions

| Tomcat line | Typical Servlet namespace | Notes |
|---|---|---|
| Tomcat 9 | `javax.servlet.*` | Legacy Java EE Servlet applications |
| Tomcat 10 and later | `jakarta.servlet.*` | Jakarta Servlet applications |
| Tomcat 11 | `jakarta.servlet.*`, Servlet 6.1 | Requires Java 17 or later per distribution requirements |

Do not toggle `delegate` to fix a WAR built against `javax.servlet` and deployed directly onto Tomcat 11. That is an API/bytecode compatibility issue requiring migration or rebuilding the application.

## 5. Example: the same class appearing in multiple locations

### 5.1. Two versions of a library

Suppose there is a class:

~~~text
com.example.codec.JsonCodec
~~~

Library version 1 is placed in Common:

~~~text
$CATALINA_BASE/lib/codec-v1.jar
~~~

The application packages version 2 in the WAR:

~~~text
shop.war/WEB-INF/lib/codec-v2.jar
~~~

Assume both JARs define the exact class `com.example.codec.JsonCodec`. Selection outcomes:

| Configuration | Prioritized class | Risk |
|---|---|---|
| `delegate=false` | Copy in `WEB-INF/lib/codec-v2.jar` | Application runs with API version 2 as built |
| `delegate=true` | Copy in `$CATALINA_BASE/lib/codec-v1.jar` | If code calls a method only in v2, `NoSuchMethodError` may occur |
| No copy in Common | Copy in WAR | Both modes yield the same result |
| No copy in WAR | Copy in Common | Application depends on instance configuration |

Suppose the application was compiled against version 2:

~~~java
JsonCodec codec = new JsonCodec();
codec.encodeCompact(order);
~~~

If version 1 lacks `encodeCompact`, runtime linking of the call can throw:

~~~text
java.lang.NoSuchMethodError:
  'java.lang.String com.example.codec.JsonCodec.encodeCompact(...)'
~~~

`NoSuchMethodError` occurs because **compiled code and the actual runtime class are incompatible**. It does not directly tell you which JAR caused the error; you must inspect the class loader and CodeSource.

### 5.2. Duplicate class between WEB-INF/classes and WEB-INF/lib

Suppose a webapp has:

~~~text
WEB-INF/classes/com/example/Config.class
WEB-INF/lib/shop-common.jar
    -> com/example/Config.class
~~~

Under both `delegate` values, if the parent does not provide `com.example.Config`, the copy in `WEB-INF/classes` takes precedence over the copy in `WEB-INF/lib`.

This is a conflict inside the WAR itself. Changing `delegate` will not fix it automatically. Remove the duplicate class and align the build/dependencies.

### 5.3. Parent-first does not let the parent see down into children

A library in `$CATALINA_BASE/lib` may reference `com.example.shop.Order`, which exists only in `shop.war/WEB-INF/classes`. Do not expect the Common loader to automatically find Order through a webapp loader.

Delegation flows from child up to parent; parents do not scan downward across all WARs. Some frameworks use the Thread Context ClassLoader to load application classes contextually, which is a separate mechanism that must be designed explicitly.

### 5.4. Two WARs still have separate class-loading spaces

If WAR A and WAR B both package `codec-v2.jar`:

~~~text
Webapp A loader -> codec-v2.jar -> JsonCodec
Webapp B loader -> codec-v2.jar -> JsonCodec
~~~

Both classes have the same name and bytecode, yet **do not automatically become the same type**. Each webapp loader maintains its own class space.

If data must be shared between two applications, exchange DTOs over HTTP, a message broker, a database, or an API with a stable contract. Passing objects defined by webapp loader A directly into B creates tight coupling and causes issues during redeploys.

## 6. Configuring delegate for a Context

### 6.1. Default configuration

In most applications, **you do not need to add `<Loader>`**. Tomcat creates a `WebappLoader` with `delegate=false` by default.

If you want to configure it explicitly for testing:

~~~xml
<Context>
    <Loader delegate="false" />
</Context>
~~~

Switch to `true` only when there is a specific requirement for a library version from the parent or a runtime/framework requiring parent-first behavior, and it has been tested.

### 6.2. Configuring in a Context descriptor

An external Context descriptor may be located at:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/shop.xml
~~~

Content:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Loader delegate="true" />
</Context>
~~~

The name `shop.xml` corresponds to the `/shop` Context per Tomcat's deployment rules. Verify the actual Host/Engine names instead of assuming every instance uses Catalina/localhost.

You can use `META-INF/context.xml` inside the WAR if the Host's `deployXML` policy allows it and no external descriptor takes precedence. Do not set the `path` attribute inside this embedded file to override the context path.

### 6.3. Do not confuse with Connector attributes

`delegate` is an attribute of the **Loader** attached to a Context, not of `Connector`, `Executor`, or `Host`.

Semantically invalid configuration:

~~~xml
<!-- Wrong location: Connector is not responsible for changing WebappLoader -->
<Connector port="8080" delegate="true" />
~~~

Correct configuration:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

### 6.4. When does the change take effect?

Changes to Loader configuration take effect when the Context and webapp class loader are recreated. In operations, redeploy/restart the Context according to your deployment mechanism, then verify which class is actually loaded.

Do not assume editing an XML file while an application is running swaps the class loader of already-loaded classes. The JVM does not replace active Class objects simply because a config file changed.

### 6.5. Do not use delegate as a tool to fix every dependency error

When a JAR is placed in the wrong scope, the proper fix is usually:

1. Determine which copy the class actually needs.
2. Remove unnecessary duplicate JARs.
3. Move application dependencies back into `WEB-INF/lib`.
4. Keep only truly shared libraries in Common.
5. Verify the Maven/Gradle dependency tree and WAR contents.
6. Test with the default Loader.

Flipping `delegate=true` merely to silence an error temporarily can cause another dependency to silently pick up a Common copy and introduce new failures.

## 7. Packaging dependencies to match delegation

### 7.1. Categorizing by scope

| Library | Typical appropriate location | Why |
|---|---|---|
| Servlet/JSP/EL/WebSocket APIs implemented by Tomcat | Provided by Tomcat; `provided` scope at build time | Avoids packaging a different container API version |
| Jackson or JSON libraries serving a single WAR | `WEB-INF/lib` | Application controls the version |
| Internal library of a single webapp | `WEB-INF/classes` or `WEB-INF/lib` | Does not affect other webapps |
| JDBC driver used in a Tomcat-managed JNDI DataSource | Shared loader appropriate for resource config | Container-level resource factory needs to see the driver |
| JDBC driver managed by the application itself | Usually `WEB-INF/lib` | Keeps driver and pool scoped to the application |
| Container extension libraries shared per instance | `CATALINA_BASE/lib` | Loadable by Common |
| Tomcat core libraries | `CATALINA_HOME/lib` | Tied to Tomcat version |

JDBC driver placement also depends on who owns the DataSource and factory, the pool's class loader, and JNDI configuration. Do not copy every JDBC driver into both Common and the WAR without understanding the consequences.

### 7.2. Maven WAR example

An application running on Tomcat 11 may declare:

~~~xml
<project>
    <!-- Project groupId, artifactId, and version elements -->
    <packaging>war</packaging>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.1.0</version>
            <scope>provided</scope>
        </dependency>

        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.3</version>
        </dependency>
    </dependencies>
</project>
~~~

The Jackson version is illustrative and should be selected according to dependency management and current security patches. `provided` on the Servlet API means it is used for compilation without packaging that Servlet API JAR into `WEB-INF/lib`.

Maven does not use `delegate` when resolving build dependencies. Maven determines the compile classpath from project configuration; Tomcat uses Loader and the class loader hierarchy at runtime. The two outcomes can differ.

### 7.3. Inspecting the artifact

You can inspect the WAR after building:

~~~bash
jar tf target/shop.war | grep -E 'WEB-INF/(classes|lib)/'
~~~

Find duplicate dependencies in the build:

~~~bash
mvn dependency:tree
~~~

To check which JAR contains a specific class:

~~~bash
jar tf my-library.jar | grep 'com/example/codec/JsonCodec.class'
~~~

These commands inspect artifacts and the dependency graph; they do not confirm where the JVM **actually** loads the class while Tomcat is running. Runtime diagnosis is still required.

## 8. Diagnosing which class was loaded

### 8.1. Inspecting a class's ClassLoader

Java provides `Class#getClassLoader()`:

~~~java
Class<?> type = com.example.codec.JsonCodec.class;
ClassLoader loader = type.getClassLoader();

System.out.println("Class: " + type.getName());
System.out.println("Loader: " + loader);
~~~

ClassLoader can be `null` for classes supplied by the Bootstrap loader; `null` does not indicate a broken class.

Run this in a test environment or log it under controlled conditions. Class loader details can expose internal paths and JAR names.

### 8.2. Inspecting where a class was loaded from

You can inspect `ProtectionDomain` and `CodeSource`:

~~~java
import java.net.URL;
import java.security.CodeSource;
import java.security.ProtectionDomain;

public final class ClassOrigin {
    public static String describe(Class<?> type) {
        ProtectionDomain domain = type.getProtectionDomain();
        CodeSource source = domain == null
                ? null : domain.getCodeSource();
        URL location = source == null
                ? null : source.getLocation();

        return "name=" + type.getName()
                + ", loader=" + type.getClassLoader()
                + ", location=" + location;
    }
}
~~~

Usage:

~~~java
LOGGER.info(ClassOrigin.describe(
        com.example.codec.JsonCodec.class));
~~~

Logs may show the class comes from:

~~~text
.../WEB-INF/lib/codec-v2.jar
~~~

or:

~~~text
.../lib/codec-v1.jar
~~~

`CodeSource` can be null for classes loaded from the Java runtime or sources without a clear location. Do not rely on this as the sole method to prove every class's origin.

### 8.3. Inspecting the Thread Context ClassLoader (TCCL)

Some libraries and Service Provider Interfaces do not only use the defining loader of the current class, but use the thread's context class loader:

~~~java
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();

LOGGER.info("TCCL=" + tccl);
~~~

During request processing, Tomcat usually sets the TCCL to match the web application. However, self-created application threads or external thread pools may have a different TCCL.

Therefore, if `Class.forName("com.example.X")` succeeds in one code path while `ServiceLoader.load(...)` fails to find a provider in another, check both the loader used by the code and the TCCL.

### 8.4. Inspecting duplicate resources

If multiple JARs contain resources with the same name, inspect the URLs visible to the loader:

~~~java
import java.net.URL;
import java.util.Enumeration;

ClassLoader loader = Thread.currentThread()
        .getContextClassLoader();

Enumeration<URL> found = loader.getResources(
        "META-INF/services/com.example.spi.Plugin");

while (found.hasMoreElements()) {
    LOGGER.info("Service descriptor: " + found.nextElement());
}
~~~

`getResources()` returns multiple resources if the loader sees multiple copies. Resource ordering and how a library selects a resource can affect behavior even without duplicate classes.

Do not misuse `ClassLoader.getResource("...")` to draw definitive conclusions about class loading order; resource lookup also obeys the contract of the loader and API being invoked.

### 8.5. JVM class loading logs

On modern JDKs, Unified Logging can observe class loading at Tomcat startup:

~~~text
-Xlog:class+load=info
~~~

Example for diagnostic environments only:

~~~text
-Xlog:class+load=info:file=/tmp/tomcat-classes.log:time,level,tags
~~~

Class loading logs can grow very large and add overhead. Do not leave them enabled continuously in production without capacity planning, log filtering, and protection of internal paths.

You can use `jcmd <PID> VM.classloaders` on JDKs supporting that command to inspect the loader tree; exact syntax depends on the JDK version.

## 9. Common errors related to delegate

### 9.1. ClassNotFoundException

~~~text
java.lang.ClassNotFoundException:
    com.example.codec.JsonCodec
~~~

The requested ClassLoader could not find the class within its own scope or loaders it is permitted to delegate to.

Possibilities:

- The JAR is missing from the WAR.
- The JAR is in the wrong scope, e.g., a parent needs the class while the class exists only in a child.
- `META-INF/services` points to a non-existent implementation name.
- The TCCL cannot see the class to be loaded.
- Deployment did not actually pick up the new WAR.

Inspect the artifact with `jar tf`, runtime loaders, and the `CodeSource` of related classes.

### 9.2. NoClassDefFoundError

~~~text
java.lang.NoClassDefFoundError:
    com/example/codec/JsonCodec
~~~

A class was referenced in bytecode, yet runtime could not complete loading or linking it when needed. It can also occur when a static initializer failed during an earlier load attempt.

Do not confuse this simply with ClassNotFoundException: read the **cause chain** and earlier log errors to pinpoint the root cause.

### 9.3. NoSuchMethodError / NoSuchFieldError

~~~text
java.lang.NoSuchMethodError:
  com.example.codec.JsonCodec.encodeCompact(...)
~~~

The application was compiled against a class with the expected method/field, yet runtime loaded a different copy. Investigation steps:

1. Check the build version from the dependency tree.
2. Check versions in `WEB-INF/lib` and Common.
3. Log the class's runtime `CodeSource`.
4. Check whether `delegate` shifted precedence to Common.
5. Remove duplicates, align versions, and redeploy.

Changing `delegate` may alter which class is selected, but does not guarantee binary compatibility across all dependencies.

### 9.4. ClassCastException with the same class name

An error can display the same class name on both sides of a cast because they were defined by two different loaders:

~~~text
java.lang.ClassCastException:
  class com.example.User cannot be cast to class com.example.User
~~~

Hypothetical example:

~~~java
Class<?> typeFromAppA = appALoader.loadClass(
        "com.example.User");

Class<?> typeFromAppB = appBLoader.loadClass(
        "com.example.User");

System.out.println(typeFromAppA == typeFromAppB);
// false when two loaders independently define two separate classes
~~~

If applications must communicate across loader boundaries, use a shared API interface with unified class identity or exchange data via serialization/DTOs. Do not cast objects arbitrarily between two webapp class loaders.

### 9.5. LinkageError and mixed errors

`LinkageError`, `IncompatibleClassChangeError`, or `ServiceConfigurationError` can appear when classes, interfaces, or providers are loaded from incompatible versions.

A system may succeed at startup and fail only when the first request hits a specific method, because many classes are loaded or linked lazily. Thus, a startup health check alone is insufficient to catch all dependency conflicts.

## 10. How does delegate affect resources and SPI?

### 10.1. Resources can exist in multiple copies

Class loaders are also used to locate resources such as:

- `application.properties`.
- `logback.xml`.
- `META-INF/services/...`.
- Framework configuration files.
- Templates or metadata inside JARs.

When a resource with the same name exists in both Webapp and Common, lookup behavior and results can vary depending on lookup path and delegation.

Example:

~~~text
Common:
  config/defaults.properties

Webapp:
  WEB-INF/classes/config/defaults.properties
~~~

If an application needs a private resource, name it specifically enough to avoid colliding with server-wide resources and verify the actual URL:

~~~java
URL resource = Thread.currentThread()
        .getContextClassLoader()
        .getResource("config/defaults.properties");

LOGGER.info("Resource URL=" + resource);
~~~

### 10.2. ServiceLoader and TCCL

Java `ServiceLoader` can use the TCCL to locate service providers. Example:

~~~java
ServiceLoader<MyPlugin> plugins =
        ServiceLoader.load(MyPlugin.class);
~~~

If the service interface is loaded from Common while the implementation resides in the WAR, proper TCCL usage and compatible interface class identity are critical. If a different version of the interface exists in both Common and the WAR, the provider may not be recognized as a valid subtype.

The error can look like:

~~~text
java.util.ServiceConfigurationError:
  Provider ... not a subtype
~~~

Before adjusting `delegate`, inspect the class loaders of the interface, implementation, and TCCL, as well as `META-INF/services` files. Ensure the SPI interface resides in a consistent shared scope if the design requires sharing between container and application.

### 10.3. Class.getResource and ClassLoader.getResource

These two APIs accept resource names differently:

~~~java
// Relative to MyClass's package:
URL a = MyClass.class.getResource("defaults.properties");

// Absolute from classpath root:
URL b = MyClass.class.getResource(
        "/com/example/defaults.properties");

// ClassLoader expects a path relative to root,
// without a leading slash:
URL c = MyClass.class.getClassLoader()
        .getResource("com/example/defaults.properties");
~~~

Do not pass an incorrect leading `/` and conclude the loader cannot see the resource. First verify which API is being called and the resource's actual path inside the WAR/JAR.

## 11. Advanced server.loader and shared.loader

### 11.1. Extended loader hierarchy

Tomcat supports additionally configuring `server.loader` and `shared.loader` in `catalina.properties`. When configured, the conceptual diagram can look like:

~~~mermaid
flowchart TD
    B["Bootstrap"] --> S["System"]
    S --> C["Common"]
    C --> SERVER["Server"]
    C --> SHARED["Shared"]
    SHARED --> A["Webapp A"]
    SHARED --> D["Webapp B"]
~~~

In the default configuration, Server and Shared loaders are not separately defined, so the simpler Bootstrap → System → Common → Webapp hierarchy is used.

### 11.2. Server loader

The Server loader is for Tomcat internal code and is **not visible** to web applications. It is suitable when server-internal libraries need to be isolated from the application environment per a tested deployment design.

### 11.3. Shared loader

The Shared loader shares code across web applications. However, upgrading code in Shared normally requires restarting Tomcat and can affect every application sharing that library.

A change in Shared or Common can alter class-loading behavior across multiple applications at once. Therefore, manage versions, run compatibility tests, and coordinate restarts procedurally.

### 11.4. Do not arbitrarily edit catalina.properties to fix conflicts

`common.loader`, `server.loader`, and `shared.loader` alter the classpath structure at the Tomcat instance level. They carry a much broader impact than a single Context's `delegate` setting.

If the goal is simply fixing one WAR's dependencies, prioritize fixing POM/Gradle and WAR contents before modifying the entire instance's loader hierarchy.

## 12. Classloaders and the redeploy lifecycle

### 12.1. Each redeploy can create a new webapp loader

When Tomcat undeploys/redeploys a WAR, the old webapp class loader must be released so the JVM can reclaim the classes it defined. The new Context gets a new loader; objects from the old WAR are not automatically carried over to the new WAR.

If the application leaves threads, schedulers, ThreadLocals, callbacks, drivers, or static registries referencing classes of the old loader, the JVM may fail to reclaim that loader.

### 12.2. delegate does not fix classloader leaks

`delegate=true` may cause some classes to be defined by the parent rather than the webapp, but it does not stop threads, close resources, or remove references to the old class loader.

Things the application must manage itself:

- Stop executors and schedulers when `ServletContext` is destroyed.
- Close application-owned HTTP clients, datasources, or connection pools.
- Clear `ThreadLocal` values inside `finally`.
- Remove listeners, MBeans, and callbacks registered with long-lived components.
- Do not retain webapp objects inside static registries of Common libraries.

### 12.3. Signs of a memory leak

After multiple redeploys:

- Heap or Metaspace grows continuously.
- Application thread count increases.
- Tomcat logs warnings about unstopped threads.
- Heap dumps reveal multiple WebappClassLoader instances still reachable.

To investigate, capture thread dumps/heap dumps in an authorized environment and trace GC roots retaining old classloaders. Do not treat changing `delegate` as a substitute for cleanup.

## 13. Lab exercise: observing which class wins when delegate changes

### 13.1. Objective

In an isolated test environment, prepare two JARs containing the same class name returning different values:

~~~java
package com.example.demo;

public final class LibraryVersion {
    public static String value() {
        return "COMMON";
    }
}
~~~

The copy packaged in the WAR returns:

~~~java
package com.example.demo;

public final class LibraryVersion {
    public static String value() {
        return "WEBAPP";
    }
}
~~~

Both copies share the same class name and method signature. Only the return value differs, making lookup order easy to observe.

### 13.2. Library layout

In a test Tomcat instance:

~~~text
$CATALINA_BASE/
├── lib/
│   └── demo-common.jar
└── webapps/
    └── shop.war
        └── WEB-INF/lib/demo-webapp.jar
~~~

The diagram illustrates archive contents only. `shop.war` is actually a ZIP archive; do not drop subfiles directly "into" a built WAR without repackaging.

For testing, the application logs:

~~~java
LOGGER.info("Version=" + LibraryVersion.value());
LOGGER.info(ClassOrigin.describe(LibraryVersion.class));
~~~

### 13.3. Comparing two runs

Run 1: use the default `delegate=false`.

Expected:

~~~text
Version=WEBAPP
location=.../WEB-INF/lib/demo-webapp.jar
~~~

Run 2: configure `delegate=true` for the Context, then redeploy/restart the Context.

Expected:

~~~text
Version=COMMON
location=.../lib/demo-common.jar
~~~

If the output does not match expectations, check whether the class is in `WEB-INF/classes`, whether the Context picked up the right Loader descriptor, whether the Common library is actually loaded in that instance, and whether duplicate JARs exist elsewhere.

### 13.4. Checking protected cases

Do not attempt to override `jakarta.servlet.http.HttpServlet` by packaging another servlet API into a WAR to "test overriding." Instead, inspect the class origin of Tomcat-provided APIs and cross-reference parent delegation documentation.

Run this lab on a test Tomcat instance; avoid editing libraries or settings on a production instance serving multiple WARs.

## 14. Diagnostic workflow for class-loading errors

When encountering an error after replacing a WAR, upgrading Tomcat, or changing `delegate`:

1. **Record symptoms.** Save the full stack trace, cause chain, and failing request/operation.
2. **Confirm environment versions.** Java, Tomcat, CATALINA_HOME, CATALINA_BASE, Servlet namespace, and deployed application.
3. **Check Loader configuration.** Is `delegate` actually `false` or `true`? Which Context descriptor is active?
4. **Inspect the artifact.** Which JARs are inside the WAR? Are there duplicate class names in `WEB-INF/classes` and `WEB-INF/lib`?
5. **Check parent repositories.** Are there same-named JARs or packages in `BASE/lib`, `HOME/lib`, or Shared loader?
6. **Capture runtime origin.** Log `Class#getClassLoader()` and `CodeSource` for the suspect class.
7. **Check TCCL/SPI.** Especially if the error occurs only in background tasks or `ServiceLoader`.
8. **Remove duplicates by ownership.** Place libraries in their proper scopes and adjust dependency management and build scopes.
9. **Controlled redeploy/restart.** Verify a new class loader is actually created and old code holds no lingering references.
10. **Test the failing path.** A startup smoke test is not enough; execute the exact request or job hitting the previously failing method/class.

If `delegate=true` must be enabled to satisfy a container-level library, document the reason and test the entire webapp, because other regular dependencies may also change their loaded origin.

## 15. Quick troubleshooting table

| Symptom | What to check first | Resolution |
|---|---|---|
| `NoSuchMethodError` after enabling delegate=true | Is an older version in Common overriding the WAR? | Log CodeSource, remove duplicates, or align versions |
| `ClassNotFoundException` in a Common library | Does the class exist only in the WAR's WEB-INF? | Move the library along with API/provider to the appropriate loader |
| `ClassCastException` with same class name | Did two webapp loaders or parent/child define the same class? | Use a stable shared API; avoid passing objects across loader boundaries |
| `ServiceConfigurationError` | Which loaders loaded the SPI interface and provider? | Check TCCL, `META-INF/services`, and interface version |
| `NoClassDefFoundError` on deploy | Missing dependency, class init error, or bad classpath? | Read the root cause and class-loading logs |
| WAR has servlet-api yet still uses Tomcat's API | Namespace protected by Tomcat | Scope the API as provided; use matching Servlet version |
| Fails only after multiple redeploys | Threads/ThreadLocals retaining old classloader | Clean up resources, analyze heap/thread dumps |
| Same WAR works in one environment but fails in another | `BASE/lib`/`HOME/lib`, Loader, or Java/Tomcat differ | Compare runtime versions, class origins, and instance config |
| Resource with same name returns wrong config | Duplicate resource in Common and WAR | Inspect URLs via getResource/getResources; rename or deduplicate |

## 16. Production checklist

Before modifying Loader settings and releasing a WAR, confirm:

1. The WAR contains the right application dependencies and does not redundantly package Tomcat's Servlet/JSP/EL/WebSocket APIs.
2. `WEB-INF/classes` and `WEB-INF/lib` have no unintended duplicate classes.
3. Shared libraries in Common genuinely need sharing at that scope.
4. CATALINA_BASE and CATALINA_HOME are properly understood and configured.
5. You know the exact `delegate` setting effective on the Context.
6. If `delegate=true` is enabled, all dependencies that could collide with Common have been tested.
7. Class origin and class loader logging are available for previously conflicting classes.
8. TCCL and `ServiceLoader` work on both request threads and background tasks.
9. The Servlet API namespace matches the Tomcat version.
10. Smoke tests exercise critical methods, not just HTTP 200 checks.
11. A rollback path exists for both WAR and Loader config if class loading shifts unexpectedly.
12. Executors, ThreadLocals, and resources are cleaned up on redeploy.
13. Classpath diagnostic endpoints or server paths are never exposed to clients.
14. Common/Shared loader changes have been tested across all applications on the instance.
15. Post-deploy startup logs, stack traces, and class origins of suspect classes are verified.

## 17. Summary

`delegate` determines the class lookup preference of Tomcat's **Webapp Loader**. The default `delegate=false` lets a WAR prioritize `WEB-INF/classes` and then `WEB-INF/lib` for application libraries; when `delegate=true`, parent class loaders are queried first and Common versions can override versions inside the WAR.

Both modes still honor exceptions for Java platform classes and Jakarta APIs implemented by Tomcat. `delegate` does not alter library layout inside the WAR, does not let parents see down into children, does not unify classes across two WARs, and does not fix class loader memory leaks.

When conflicts occur, verify the actual class loader and `CodeSource`, audit the dependency tree, place JARs in the right scope, and retest. Only change delegation when there is a specific requirement, full awareness of its impact, and verification results on the target Tomcat version.

## References

- [Apache Tomcat 11 – Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html): default/advanced loader hierarchy, class lookup order, and exceptions.
- [Apache Tomcat 11 – Loader Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/loader.html): `delegate`, default `false`, `WebappLoader`, and `loaderClass`.
- [Apache Tomcat 11 – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): Context descriptors and where Loader is declared.
- [Apache Tomcat 11 – Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html): deploying/redeploying Contexts and artifacts.
- [Java SE 21 – ClassLoader API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ClassLoader.html): class loading, resource lookup, and parent delegation.
- [Java SE 21 – ServiceLoader API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ServiceLoader.html): service providers and class loaders.
