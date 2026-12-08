# Class-Loading Delegation and Exceptions for Platform APIs

In Apache Tomcat, the **ClassLoader** determines where a Java class is found, which component defines it, and which web applications can see it. Understanding **class-loading delegation** is essential for diagnosing errors such as **ClassNotFoundException**, **NoClassDefFoundError**, **ClassCastException**, library version conflicts, or memory leaks after a redeploy.

The most common point of confusion is: traditional Java typically uses a **parent-first** model, whereas the dedicated ClassLoader for a web application in Tomcat, under the default configuration, usually prioritizes **the application's own classes first (local-first)** for many libraries. This local-first mechanism still has **mandatory exceptions**: Java platform classes and standard APIs provided by Tomcat must be protected from being replaced by an application.

This lesson belongs to the **Classloader** chapter of the Tomcat operations module. Its goal is to understand class selection, know where exceptions apply, anticipate classpath conflicts when deploying WARs, and establish a workflow for investigating class-loading errors in production.

## 1. ClassLoader, classpath, and class identity

### 1.1. What does a ClassLoader do?

Java does not load every class of an entire program upfront. When a class is referenced, the JVM uses an appropriate ClassLoader to locate the bytecode, define the class, and link it into execution.

A ClassLoader can obtain bytecode from JARs, classes directories, modules, or other sources permitted by the loader's design.

For a Tomcat application:

- Java SE classes come from the Java runtime.
- Classes serving Tomcat itself come from the server's libraries.
- Application-specific classes come from **WEB-INF/classes** and **WEB-INF/lib**.
- Shared libraries may reside in shared classpath areas configured by the administrator.

A ClassLoader differs from a filesystem. A JAR sitting on disk is not necessarily within the search scope of the active ClassLoader.

### 1.2. Class identity consists of name and ClassLoader

In the JVM, two classes with the same fully qualified name can still be **two different types** if defined by two different ClassLoaders.

You can picture class identity as:

~~~text
Class identity = (binary class name, defining ClassLoader)

(com.example.dto.Order, WebappClassLoader-A)
(com.example.dto.Order, WebappClassLoader-B)
~~~

These two classes share the same Java name, yet cannot be automatically cast to each other. They can arise when two Tomcat applications package the same library or when a redeploy creates a new ClassLoader.

Consequently, a **ClassCastException** message can mention the exact same class name on both sides. In that case, inspect the ClassLoader that defined each class instead of only comparing package names.

### 1.3. Loading, linking, and initialization are distinct tasks

The class execution lifecycle can involve:

1. **Loading:** locating and defining the class from bytecode.
2. **Linking:** verifying bytecode, preparing metadata, and resolving references per JVM rules.
3. **Initialization:** executing static initialization when required by Java.

These phases help distinguish errors: failing to find the class, finding it while missing a dependency, or loading the class but failing static initialization.

Do not equate **a class being found** with **a class being successfully initialized**.

## 2. Java's parent-first delegation model

In the standard delegation model, a loader asks its parent loader before searching for the class itself.

Conceptual flow:

~~~mermaid
flowchart TD
    Need["Need to load com.example.Feature"]
    Loaded{"Class already loaded?"}
    Parent["Delegate to parent"]
    FoundParent{"Parent found it?"}
    Local["Search current loader's sources"]
    FoundLocal{"Found?"}
    Return["Return Class"]
    Fail["ClassNotFoundException"]

    Need --> Loaded
    Loaded -->|"Yes"| Return
    Loaded -->|"No"| Parent
    Parent --> FoundParent
    FoundParent -->|"Yes"| Return
    FoundParent -->|"No"| Local
    Local --> FoundLocal
    FoundLocal -->|"Yes"| Return
    FoundLocal -->|"No"| Fail
~~~

This is the conceptual **parent-first** model, not the complete internal algorithm of every ClassLoader. Specialized loaders may apply their own rules; Java's class loading is also shaped by the module system and JVM constraints.

Main advantages of parent-first:

- Prevents applications from accidentally replacing shared runtime classes.
- Maintains a single consistent class definition for APIs shared across many components.
- Reduces type conflicts between application code and platform libraries.

For example, **java.lang.String** must come from the Java runtime and cannot be replaced by a same-named class inside WEB-INF/lib.

## 3. Tomcat's ClassLoader tiers

Tomcat organizes the classpath so server code and individual web applications have distinct scopes. A simplified model:

~~~mermaid
flowchart TD
    Runtime["Java runtime / Bootstrap and platform classes"]
    System["System ClassLoader<br/>Tomcat startup components"]
    Common["Common ClassLoader<br/>Tomcat shared libraries"]
    WebA["Webapp ClassLoader A<br/>WEB-INF/classes + WEB-INF/lib"]
    WebB["Webapp ClassLoader B<br/>WEB-INF/classes + WEB-INF/lib"]

    Runtime --> System
    System --> Common
    Common --> WebA
    Common --> WebB
~~~

The diagram illustrates typical links and delegation paths, not every loader or variation across all Tomcat versions. If **Server** or **Shared** classloaders are also configured, class visibility may differ.

| Tier | Primary role | Example contents |
|---|---|---|
| Java runtime | Provides Java SE APIs and implementations | java.lang, java.util, java.sql |
| System | Supports Tomcat startup | Tomcat bootstrap components |
| Common | Shared libraries visible to Tomcat and webapps | Libraries in the common.loader area |
| Webapp A | Classes belonging to application A | WEB-INF/classes and WEB-INF/lib of A |
| Webapp B | Classes belonging to application B | WEB-INF/classes and WEB-INF/lib of B |

In a typical setup, Tomcat uses areas under **CATALINA_HOME** and **CATALINA_BASE** to load server classes; **conf/catalina.properties** may define repositories such as **common.loader**. Actual paths depend on the installation layout, CATALINA_BASE separation, and instance classloader configuration.

Do not infer that JARs in one webapp's lib directory become automatically visible to another webapp. Webapps have separate ClassLoaders to isolate classes and dependencies.

### 3.1. WEB-INF/classes and WEB-INF/lib

A typical WAR:

~~~text
orders.war
├── WEB-INF/
│   ├── classes/
│   │   └── com/example/orders/OrderServlet.class
│   ├── lib/
│   │   ├── orders-core.jar
│   │   └── jackson-databind.jar
│   └── web.xml
└── index.html
~~~

The Webapp ClassLoader searches for application classes in WEB-INF/classes and JARs in WEB-INF/lib.

The ordering among multiple JARs in WEB-INF/lib should not be relied upon as a library version selection mechanism. If two JARs contain the same class, eliminate the duplicate dependency at build time instead of relying on Tomcat to pick the right JAR by filename.

### 3.2. Shared library scope

Placing a library in the shared area causes multiple applications to see the same class defined by a parent loader. This is useful for certain shared administrative components, but versions must be managed carefully.

If two applications require two incompatible versions of the same library, packaging them into separate WEB-INF/lib directories generally provides better isolation than placing both in Common.

Pay close attention to type boundaries for objects passed between shared code and application code: identical class names with different defining loaders can cause cast errors.

## 4. Default local-first rule of the Webapp ClassLoader

Under the default behavior of Tomcat's Webapp ClassLoader, for many application classes, the loader **searches locally before asking the parent**.

A simplified diagram for classes not subject to exceptions:

~~~mermaid
flowchart TD
    Need["Need to load com.example.util.Parser"]
    Loaded{"Already loaded?"}
    Local["Search WEB-INF/classes,<br/>WEB-INF/lib"]
    LocalFound{"Found?"}
    Parent["Search parent classloaders"]
    ParentFound{"Found?"}
    Success["Return Class"]
    Fail["ClassNotFoundException"]

    Need --> Loaded
    Loaded -->|"Yes"| Success
    Loaded -->|"No"| Local
    Local --> LocalFound
    LocalFound -->|"Yes"| Success
    LocalFound -->|"No"| Parent
    Parent --> ParentFound
    ParentFound -->|"Yes"| Success
    ParentFound -->|"No"| Fail
~~~

This allows an application to use its own library version even when Common has another version.

Example:

~~~text
$CATALINA_BASE/lib/
└── example-util-1.0.jar
    └── com.example.util.Parser

orders.war/WEB-INF/lib/
└── example-util-2.0.jar
    └── com.example.util.Parser
~~~

In normal local-first mode, **OrderServlet** loads **com.example.util.Parser** from Orders' local library rather than from Common.

However, this rule **does not apply unconditionally**. It has mandatory exceptions for the Java platform and specification APIs provided by Tomcat.

### 4.1. Conceptual order when delegate=false

For regular classes, the order can be described as:

1. Check whether the class has already been loaded by the loader.
2. Honor mandatory exceptions for platform classes.
3. Search in WEB-INF/classes.
4. Search in JARs under WEB-INF/lib.
5. Delegate to the parent to search classpath areas managed by the parent.

This is a model for analyzing configuration, not a guarantee about every internal method or every resource scan mechanism. Class lookup and resource lookup can use different APIs.

### 4.2. Why did Tomcat choose local-first?

Web applications commonly carry dependencies inside their WARs. Local-first enables:

- Each application to manage its own dependency versions.
- Two applications to use two versions of the same library.
- Upgrading one application's dependencies with minimal impact on other applications.
- Reduced dependence on the server's shared classpath.

In return, if server code or shared frameworks need to exchange concrete objects with application code, ClassLoader boundaries must be designed explicitly.

## 5. First exception: Java SE platform classes

Classes belonging to the **Java platform**, such as **java.lang.String**, **java.util.List**, **java.lang.Thread**, and other Java SE APIs, must be loaded within the boundaries defined by the JVM and runtime modules.

For example, even if a WAR contains:

~~~text
WEB-INF/classes/
└── java/
    └── lang/
        └── String.class
~~~

it **cannot replace the Java runtime's java.lang.String**. Defining classes inside JVM-protected packages is invalid.

Practical implications:

- An application cannot "patch" a Java SE API by dropping a same-named class into a WAR.
- If a program requires an API absent on the running Java version, adding a fake class in a Java package is not a valid fix.
- Choose the appropriate Java version for Tomcat and the application, or use a compatible library.

### 5.1. Java platform APIs and external libraries are not identical

Do not equate every package starting with **javax.** or **jakarta.** with the Java platform.

Examples:

- **java.sql.DataSource** is not the right API name; the standard API is **javax.sql.DataSource**, which belongs to Java SE.
- **javax.servlet.Servlet** in Tomcat 9 and **jakarta.servlet.Servlet** in Tomcat 10+ are container-provided Servlet APIs.
- **jakarta.persistence.Entity** is an API from the Jakarta Persistence ecosystem; a standalone Tomcat servlet container does not automatically provide a full Jakarta Persistence implementation.
- Other application libraries may use jakarta.* packages yet not belong to the list of APIs Tomcat protects in the same manner.

Identify **which component provides the API**, rather than looking solely at the package prefix.

### 5.2. Java module system

On modern Java, many platform APIs reside inside JDK modules. This adds rules governing package visibility, modules, and reflective access.

If you encounter **InaccessibleObjectException** or module access errors, the cause may be Java Module System reflection restrictions rather than simply WEB-INF/lib precedence.

Do not arbitrarily pass JVM module-opening flags to solve classpath errors; first understand which API the library is trying to access.

## 6. Second exception: specification APIs implemented by Tomcat

Tomcat must ensure applications use a consistent definition of the container APIs Tomcat implements. Therefore, the Webapp ClassLoader **always prioritizes delegation** for specific standard APIs, regardless of the local-first rule for regular libraries.

Commonly cited groups include:

- **Servlet API**.
- **JSP API**.
- **Expression Language (EL) API**.
- **WebSocket API**.

Specific package names depend on the Tomcat generation and specification version.

| Ecosystem | Example APIs | How to interpret |
|---|---|---|
| Tomcat 9 / Java EE | javax.servlet.*, javax.servlet.jsp.*, javax.el.*, javax.websocket.* | Container provides APIs under the javax namespace |
| Tomcat 10.1+ / Jakarta EE | jakarta.servlet.*, jakarta.servlet.jsp.*, jakarta.el.*, jakarta.websocket.* | Container provides APIs under the jakarta namespace |
| Java SE APIs | java.*, javax.sql.*, and JDK packages | Bound by the Java runtime/platform |
| Other application libraries | com.fasterxml.*, org.example.*, Jakarta APIs not provided by Tomcat | Governed by classpath and actual loader behavior |

This table is a guide. Do not infer that every jakarta.* package is provided by Tomcat or parent-delegated.

### 6.1. What happens if a WAR packages servlet-api.jar?

Suppose Tomcat 10.1 already provides **jakarta.servlet**, and the WAR also contains:

~~~text
orders.war
└── WEB-INF/
    └── lib/
        └── jakarta.servlet-api.jar
~~~

This is unnecessary packaging and creates version confusion. For container-implemented APIs, Tomcat prioritizes the container-provided API definition. Consequently, **dropping another JAR of the same API into WEB-INF/lib is not a valid way to upgrade Tomcat's Servlet API**.

In Maven projects, the Servlet API dependency is typically declared with **provided** scope:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

This example illustrates making the API available at compile time without packaging it into the WAR. The actual version must match the target Tomcat version; Tomcat 9 uses corresponding javax coordinates and namespace.

In Gradle, the equivalent idea is placing the Servlet API in a compile-only dependency configuration according to the plugins and build layout in use.

### 6.2. Do not use delegate=false to force-override platform APIs

A common misconception is "Tomcat is local-first, so a WAR can supply any class it wants."

This fails at platform API boundaries:

- Java SE must obey JVM rules.
- Servlet/JSP/EL/WebSocket APIs implemented by Tomcat are protected by the loader via corresponding delegation rules.
- Packaging a different API version in the application does not turn Tomcat into a newer version of the specification.
- API implementation libraries and API classes must match the actual container.

If an application requires a newer Servlet API than Tomcat supports, the fix is to upgrade Tomcat or recompile the application for the supported API, rather than copying a Servlet API JAR into the WAR.

## 7. Configuring delegate=true: when does parent-first return?

Tomcat allows changing the delegation order of the Webapp ClassLoader through the **delegate** attribute of the Loader attached to a Context.

Example Context descriptor:

~~~xml
<Context>
    <Loader
        className="org.apache.catalina.loader.WebappLoader"
        delegate="true" />
</Context>
~~~

When **delegate=true**, the Webapp ClassLoader prioritizes loading from the parent first for regular classes, closely matching the traditional Java parent-first model.

| Scenario | delegate=false (usually default) | delegate=true |
|---|---|---|
| Regular library class present in both WAR and parent | Prioritizes local class | Prioritizes parent class |
| Class only in WEB-INF/lib | Loaded from WEB-INF/lib | Loaded locally when absent in parent |
| Java SE class | Uses Java platform definition | Uses Java platform definition |
| Container API protected by Tomcat | Prioritizes container API | Prioritizes container API |
| Two WARs packaging private libraries | Usually isolated per webapp loader | Still isolated if parent does not contain that class |

### 7.1. Example choosing different classes

Suppose:

~~~text
Common:
  com.example.util.Parser version 1

Orders WEB-INF/lib:
  com.example.util.Parser version 2
~~~

With **delegate=false**, Orders usually receives Parser version 2 from WEB-INF/lib.

With **delegate=true**, Orders can receive Parser version 1 from Common if that class is present in the parent.

Simply flipping delegate can cause the application to hit **NoSuchMethodError**, because bytecode was compiled against version 2 while runtime loaded version 1 lacking the called method.

### 7.2. When should delegate=true be considered?

Certain legacy integrations or specialized environments require applications to use the exact shared library version provided by the parent. In such cases, delegate=true can be considered after clearly mapping out the dependency graph.

Before making the change:

1. Identify which classes/JARs load from the webapp and which from Common.
2. Confirm the parent library is ABI-compatible with application code.
3. Check whether multiple applications sharing Common require different versions.
4. Test key features during deployment and log class origins.
5. Prepare a rollback to the previous configuration.

Do not treat delegate=true as a universal fix for every ClassNotFoundException or ClassCastException. If classes are missing or multiple versions are mixed, fix the classpath first.

## 8. Decision table: who defines the class?

The following table summarizes the rules at an operational level:

| Class to load | In WEB-INF/lib? | In parent? | Typical outcome |
|---|---:|---:|---|
| java.lang.String | Duplicate file present | In Java runtime | Java runtime defines it; app cannot override |
| jakarta.servlet.http.HttpServlet on Tomcat 10.1 | Separate API copy present | Provided by Tomcat | Uses container API |
| com.example.util.Parser with delegate=false | Yes | Yes | Prioritizes local webapp |
| com.example.util.Parser with delegate=true | Yes | Yes | Prioritizes parent |
| com.example.orders.OrderServlet | In WEB-INF/classes | No | Webapp loader defines it |
| com.vendor.SpecialLib | No | Yes | Can be loaded via parent |
| com.vendor.MissingLib | No | No | ClassNotFoundException or related error |

"Typical" outcomes depend on the actual loader, previously loaded classes, how loadClass is invoked, and configuration. Whenever in doubt, verify **which loader defined the class**.

### 8.1. Step-by-step investigation rule

For a specific class:

1. Record the fully qualified class name.
2. Identify the application and Context requiring that class.
3. Identify the invoked loader: webapp, parent, or Thread Context ClassLoader.
4. Check whether the class exists in WEB-INF/classes or WEB-INF/lib.
5. Check whether a similar class exists in Common or parent areas.
6. Determine whether the class belongs to Java SE, a container API, or an application library.
7. Check the Context's delegate attribute.
8. Verify the class source actually chosen at runtime.

Step 6 usually determines the entire explanation: platform APIs are an exception, while regular application libraries are subject to local-first behavior.

## 9. Example: observing ClassLoaders inside an application

To investigate, you can log the loader of several classes in a test environment.

~~~java
public class ClassLoaderDiagnostics {

    public static void inspect(ServletContext context) {
        log(context, "Servlet class", HttpServlet.class);
        log(context, "App class", ClassLoaderDiagnostics.class);
        log(context, "Java class", String.class);
    }

    private static void log(
            ServletContext context,
            String label,
            Class<?> type
    ) {
        ClassLoader loader = type.getClassLoader();
        context.log(label + " -> " + type.getName()
                + ", loader=" + loader);
    }
}
~~~

If **type.getClassLoader()** is null, in many cases that indicates the class was defined by the bootstrap loader; it does **not** mean the class was not loaded.

For an application class, the output is usually a Tomcat Webapp ClassLoader; for a container API class, it may be a parent loader of the application. Do not hardcode loader object names as a stable API across versions.

### 9.1. Finding the bytecode location of a class

You can inspect the code source when available:

~~~java
public static void printCodeSource(
        ServletContext context,
        Class<?> type
) {
    ProtectionDomain domain = type.getProtectionDomain();
    CodeSource source =
            domain == null ? null : domain.getCodeSource();

    String location = (source == null
            || source.getLocation() == null)
            ? "<unknown or runtime module>"
            : source.getLocation().toString();

    context.log(type.getName() + " loaded from " + location);
}
~~~

This helps detect which JAR a class comes from. Not every class has a visible CodeSource URL, especially modern Java platform classes.

Enable diagnostics appropriately for the environment and avoid exposing system paths to external users.

### 9.2. Resource lookup and ClassLoader lookup are not always identical

**ClassLoader.loadClass** looks up Java class definitions; **getResource/getResources** looks up resources. Resource lookup order can follow different rules than loadClass order, especially when frameworks use ServiceLoader or configuration resources in META-INF.

Do not assume that the order in which a configuration file is found is the exact same order used to choose a same-named class.

## 10. Thread Context ClassLoader (TCCL) and frameworks

In addition to a class's defining loader, a thread has a **Context ClassLoader**:

~~~java
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();
~~~

Some frameworks or libraries use the TCCL to locate providers, resources, or classes when the library itself does not directly know the implementation name.

For example, Java ServiceLoader typically uses the TCCL depending on the API call used:

~~~java
ServiceLoader<MyExtension> loader =
        ServiceLoader.load(MyExtension.class);

for (MyExtension extension : loader) {
    // Use discovered provider
}
~~~

In a Tomcat context, a thread currently processing a request for a Context normally has an appropriate TCCL for that application to support class/resource discovery.

### 10.1. Why does TCCL matter?

A library loaded from Common may need to find a provider packaged by the application in WEB-INF/lib. If it only uses the loader that defined the library in Common, it might not see the application's implementation. The TCCL provides a way to look up classes within the current application context.

This also explains why some errors occur even though the class exists inside the WAR: the call is using a different loader than the application's loader.

### 10.2. Saving and restoring TCCL when switching context manually

In code that spawns threads or performs operations that change the TCCL, you must restore the old loader:

~~~java
Thread thread = Thread.currentThread();
ClassLoader original = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(applicationLoader);
    // Perform only operations with explicit scope and permissions
} finally {
    thread.setContextClassLoader(original);
}
~~~

This snippet illustrates the state-restoration principle; **applicationLoader** must be obtained from a valid context. You do not need to manually touch the TCCL in ordinary Servlets if Tomcat or the framework already manages it.

Spawning threads and keeping the TCCL referencing a Webapp ClassLoader can prevent the old loader from being freed when the Context is undeployed.

## 11. Servlet API and the javax-to-jakarta transition

This is a practical situation easily mistaken for a delegation problem.

Tomcat 9 uses the **javax.servlet** generation Servlet API. Tomcat 10 and later switched to **jakarta.servlet** under the Jakarta EE generation.

Import example for Tomcat 9:

~~~java
import javax.servlet.http.HttpServlet;
~~~

Import example for Tomcat 10.1:

~~~java
import jakarta.servlet.http.HttpServlet;
~~~

These are **two differently named types**, not two copies of the same class that a ClassLoader can automatically convert.

If a WAR using javax.servlet.* is deployed to Tomcat 10.1 without conversion, adding javax.servlet-api.jar to WEB-INF/lib does not turn the application into a valid Jakarta application. Application classes can still be incompatible with the Servlet interfaces the container expects.

How to handle it:

1. Identify the target Tomcat and the Servlet API Tomcat supports.
2. Choose source/dependencies compatible with the namespace.
3. Recompile and package the proper application libraries.
4. Exclude Servlet API JARs from the WAR if the container already provides them.
5. Check extensions, Filters, Listeners, JSP tag libraries, and frameworks in the same API generation.
6. Inspect deployment logs to detect class-loading errors or interface mismatches.

### 11.1. NoClassDefFoundError does not mean wrong delegation

Example:

~~~text
java.lang.NoClassDefFoundError: javax/servlet/Filter
~~~

If this error appears when running an old WAR on Jakarta-based Tomcat, the cause is very likely that **the application expects javax.servlet.Filter while the container provides jakarta.servlet.Filter**.

Changing delegate=true or delegate=false does not translate namespaces between the two APIs. Artifact compatibility must be fixed.

## 12. Common errors caused by classpath and delegation

### 12.1. ClassNotFoundException

Typical message:

~~~text
java.lang.ClassNotFoundException:
    com.example.integration.PaymentClient
~~~

Possible causes:

- The JAR containing the class was not packaged into WEB-INF/lib.
- The class was not compiled into WEB-INF/classes.
- Incorrect dependency scope.
- The class belongs to another application, outside the current classpath.
- Code uses a ClassLoader that cannot see the JAR containing the class.

Check whether the class actually exists in the WAR and which loader is calling loadClass.

### 12.2. NoClassDefFoundError

Example:

~~~text
java.lang.NoClassDefFoundError:
    com/vendor/Dependency
~~~

The initial class may have been found, yet its dependency is missing, suffered a linkage failure, or class initialization previously failed. Read the **Caused by** chain to locate the first failing class or exception.

Do not look only for the class named on the final line; the truly missing class may be a deeper dependency.

### 12.3. NoSuchMethodError and NoSuchFieldError

Example:

~~~text
java.lang.NoSuchMethodError:
    com.example.util.Parser.parseV2(...)
~~~

This error usually happens when bytecode was compiled against one library version, yet runtime loaded a different version lacking the required method or field.

If the library exists in both Common and WEB-INF/lib, determine the exact loaded code source and the delegate attribute. Then align the dependency version.

### 12.4. ClassCastException with the same class name

Conceptual example:

~~~text
class com.example.dto.Order cannot be cast to
class com.example.dto.Order
~~~

This can indicate that the same class name was defined by two different loaders. In modern JVMs, the error message often includes module/loader information to help identify it.

Do not look only at the class name; log the loaders of the **source class** and **target class**. If data must be exchanged across two classloaders, consider a shared API defined in a parent loader or transfer data via DTOs with a well-defined serialization/contract.

### 12.5. LinkageError and loader constraint violations

When two loaders have a type dependency through a method signature yet define the same class name with incompatible versions, the JVM can throw LinkageError.

This usually signals an inconsistent boundary between shared APIs and implementations. Inspect bytecode signatures, loaders of the involved types, and JAR placement in Common/Webapp.

## 13. Quick symptom-based analysis table

| Symptom | Primary hypothesis | How to verify |
|---|---|---|
| ClassNotFoundException | Class is outside loader's scope | Check WAR, classpath, and calling loader |
| NoClassDefFoundError | Missing dependency, initialization failure, or linkage error | Read the first Caused by and class source |
| NoSuchMethodError | Running the wrong library version | Print CodeSource and compare dependencies |
| ClassCastException with same name | Two different defining ClassLoaders | Log type.getClassLoader() |
| Incompatible Servlet API | Wrong Tomcat version/namespace | Check javax/jakarta and dependency scope |
| Class in WEB-INF/lib not chosen | Parent-first or API exception | Check delegate and class category |
| Class in Common chosen unexpectedly | delegate=true or loaded directly from Common | Check Context Loader and CodeSource |
| ServiceLoader fails to find provider | Wrong TCCL, provider file, or classpath | Check META-INF/services and TCCL |
| Errors after redeploy | Old loader retained or objects from two Context generations | Check threads, static references, JMX, and leak logs |
| Slow startup from JAR scanning | Scanner checks many dependencies | Review startup logs and JarScanner configuration |

## 14. Redeploy and ClassLoader leaks

Every time Tomcat undeploys or redeploys a web application, the application's old ClassLoader must be freed once no references remain.

If code leaves live references to the old loader, the JVM cannot reclaim metadata/classes belonging to the previous deployment generation.

Common reference retainers:

- Background threads created by the application and not stopped.
- ThreadLocals on thread pools holding application objects.
- Unshut-down Timers or ScheduledExecutorServices.
- JDBC drivers not deregistered in the required context.
- Static registries in shared loaders holding application Classes, Listeners, or objects.
- Libraries using Thread Context ClassLoader not properly reset.
- Global MBeans or callbacks not unregistered.

### 14.1. Example of an executor needing cleanup

A ServletContextListener can own the application's executor:

~~~java
public class WorkerLifecycle
        implements ServletContextListener {

    private ExecutorService executor;

    @Override
    public void contextInitialized(
            ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(2);
    }

    @Override
    public void contextDestroyed(
            ServletContextEvent event) {
        if (executor != null) {
            executor.shutdownNow();
        }
    }
}
~~~

This is a minimal lifecycle example; production applications need to stop work safely, wait for a bounded timeout if appropriate, and handle running tasks.

Tomcat has mechanisms to detect/warn about certain memory leaks when an application stops, but it cannot replace the application in managing all self-created resources.

### 14.2. Connection to delegation rules

The more objects from a webapp a shared loader retains without an explicit lifecycle, the higher the risk of retaining the old ClassLoader. Therefore:

- Limit passing webapp implementation objects into global registries in Common.
- Prefer small contract APIs used consistently across boundaries.
- Clean up callbacks, resources, and threads when the Context stops.
- Do not retain application ClassLoaders or Classes in static caches that outlive the application.

## 15. Production classloading diagnostic workflow

When an error appears after a deploy or Tomcat upgrade, proceed in order:

1. **Isolate the Context:** identify which application failed and which WAR version is running.
2. **Identify the failing class:** record the fully qualified name and original exception message.
3. **Read the full stack trace:** especially the first Caused by lines.
4. **Verify Java/Tomcat versions:** rule out API requirements exceeding container capabilities.
5. **Check namespaces:** distinguish javax.servlet from jakarta.servlet.
6. **Verify the artifact:** which WEB-INF/classes or JAR in WEB-INF/lib contains the class.
7. **Check for duplicate dependencies:** whether the same class exists in Common or multiple JARs.
8. **Check delegation:** does the Context set delegate=true; does the class fall under platform exceptions.
9. **Observe actual loaders:** log ClassLoader and CodeSource in a controlled environment.
10. **Verify dynamic loading:** check whether frameworks use TCCL, ServiceLoader, or reflection.
11. **Apply minimal change:** fix version/scope/JAR location or compatible API.
12. **Redeploy and verify:** validate key requests, lifecycle, and rollback capability.

You can use JDK tools to list the WAR:

~~~bash
jar tf orders.war
~~~

With an appropriate JVM, enable class-loading logging using the active Java version's options in a test environment, then identify the loader and class origin. Logging option syntax differs between Java 8 and Java 9+; verify against the exact JVM version.

Do not modify Tomcat's shared classpath in production just to test things randomly. A single JAR in Common can affect multiple applications simultaneously.

## 16. Practice scenario: two applications, two library versions

Suppose Tomcat hosts two webapps:

~~~text
webapps/
├── orders.war
│   └── WEB-INF/lib/example-util-2.0.jar
└── reports.war
    └── WEB-INF/lib/example-util-1.0.jar

$CATALINA_BASE/lib/
└── example-util-1.5.jar
~~~

All three JARs define **com.example.util.Parser**.

### 16.1. Default delegate configuration

When both webapps use local-first for regular libraries:

- Orders normally selects Parser 2.0.
- Reports normally selects Parser 1.0.
- Shared code in Common can select Parser 1.5.

Each webapp can run independently as long as they do not exchange objects whose class definitions conflict across loader boundaries.

### 16.2. When Orders switches to delegate=true

If Orders has:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

Orders may load Parser 1.5 from Common before trying local Parser 2.0.

If Orders code was compiled against an API only present in Parser 2.0, **NoSuchMethodError** can occur at runtime.

### 16.3. Sustainable fix

The appropriate solution is usually keeping private libraries inside each WAR and avoiding unnecessary copies in Common. If a shared library is mandatory, align on a single API/ABI version for all consuming applications.

Do not use JAR filenames or file-copy order as a mechanism to control class precedence. Align dependencies and verify actual class origins after deployment.

## 17. Self-check questions

1. Why does Tomcat use a separate Webapp ClassLoader for each application?
2. At which step in class selection does local-first differ from parent-first?
3. Why can't WEB-INF/lib override java.lang.String?
4. Why doesn't adding a Servlet API JAR to a WAR upgrade the container's API?
5. Why shouldn't you assume every jakarta.* package is an API provided by Tomcat?
6. What changes when Loader delegate=true is configured?
7. Why can't two classes with the same name but different loaders be cast to each other?
8. When encountering NoSuchMethodError, what should you check first?
9. How does TCCL support ServiceLoader and frameworks?
10. Which resources need cleanup on redeploy so the old ClassLoader can be freed?

## 18. Summary of key rules to remember

Three core points:

1. **Standard Java favors parent-first delegation**: loaders ask their parent first, protecting shared classes.
2. **Tomcat's Webapp ClassLoader favors local-first for application libraries**: allowing each WAR to manage dependencies independently.
3. **Java SE and standard APIs implemented by Tomcat are crucial exceptions**: they cannot be replaced simply by dropping a same-named class/JAR into WEB-INF/lib.

Configuring **delegate=true** changes precedence for many regular libraries, but **does not bypass JVM constraints or container APIs**.

When troubleshooting classloading errors, verify **which loader defined the class, which JAR provided the bytecode, and which API invoked it**. Analysis grounded in class identity and loader boundaries distinguishes missing dependencies, duplicate libraries, javax/jakarta incompatibilities, and post-redeploy classloader leaks.
