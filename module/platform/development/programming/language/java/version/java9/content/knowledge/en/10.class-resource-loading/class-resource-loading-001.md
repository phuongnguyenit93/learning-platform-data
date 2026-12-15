# Roles of Bootstrap, Platform, and Application Class Loaders

In modern Java, three built-in class loaders form the primary hierarchy for loading JVM and application classes: **bootstrap**, **platform**, and **application**. Each loader has its own scope of responsibility while delegating to its parent loader under the default delegation mechanism.

Understanding their roles accurately helps determine where a class is loaded from, troubleshoot class-not-found errors, configure libraries on the classpath/module path, and integrate frameworks or plugins. Since Java 9, the platform class loader has taken on the platform role in the new architecture; older guides relying on the extension loader and the legacy extension directory are no longer appropriate.

## 1. The Big Picture

With the default Java launcher configuration, the parent-child relationship of the built-in class loaders is:

~~~text
Bootstrap Class Loader
        |
        v
Platform Class Loader
        |
        v
Application (System) Class Loader
        |
        v
Custom application class loaders (if any)
~~~

Read the diagram from bottom to top to understand the delegation direction: the application loader typically asks the platform loader first; the platform loader can ask the bootstrap loader. The bootstrap loader is the root of the chain and is handled specially by the JVM.

| Class loader | Primary role | Example classes typically loaded |
|---|---|---|
| **Bootstrap** | Loads core runtime classes, especially classes belonging to **java.base** | **java.lang.String**, **java.util.List** |
| **Platform** | Loads Java platform classes outside the core set loaded by bootstrap | **java.sql.Driver**, **javax.xml.parsers.DocumentBuilder** |
| **Application/System** | Loads application classes and resources from the classpath; usually also loads application modules on the module path | **Main**, classes in application libraries |

This is the typical division of the default runtime. An application can create its own class loaders or use a custom system class loader, so when diagnosing a specific process, inspect the actual loader rather than inferring solely from the class name.

## 2. Bootstrap Class Loader

The bootstrap class loader is the root loader, implemented by the JVM/runtime. It loads the essential classes required for Java to start and execute, including most classes belonging to the core **java.base** module.

Familiar examples:

- **java.lang.Object**
- **java.lang.String**
- **java.lang.Class**
- **java.util.List**
- **java.io.InputStream**

You can check the loader that defined a class with:

~~~java
System.out.println(String.class.getClassLoader());
~~~

Output:

~~~text
null
~~~

The value **null** has a special meaning: the class was defined by the bootstrap loader. It does **not** mean the class was not loaded by a class loader. The bootstrap loader is not represented as a regular Java **ClassLoader** object, so the API returns **null** in this case.

You should not call methods on the result of **getClassLoader()** without checking for **null**. If you need to display the loader name, handle bootstrap separately:

~~~java
static String loaderName(ClassLoader loader) {
    return loader == null ? "bootstrap" : loader.getName();
}
~~~

The bootstrap loader is the parent of the platform loader. When **platform.getParent()** returns **null**, that indicates the parent is the bootstrap loader; it does not mean the platform loader is detached from the hierarchy.

## 3. Platform Class Loader

The platform class loader has been provided since Java 9. It loads Java platform classes that are not loaded by the bootstrap loader, such as classes in certain Java SE modules like **java.sql** and **java.xml**.

You can obtain this loader via the API:

~~~java
ClassLoader platform = ClassLoader.getPlatformClassLoader();
~~~

For example, on the default runtime, **java.sql.Driver** is defined by the platform loader:

~~~java
System.out.println(java.sql.Driver.class.getClassLoader().getName());
~~~

Output on the JDK used to verify this article:

~~~text
platform
~~~

The platform loader sits between the bootstrap and application loaders. It allows applications to depend on platform APIs according to the runtime's module graph without putting Java platform classes on the application classpath.

An important point: the platform loader is not a loader for general third-party libraries. Application libraries are normally loaded by the application loader if placed on the classpath or belonging to an application module assigned to this loader.

In Java 9, the platform loader replaces the role of the extension class loader in the built-in structure. When configuring modern applications, use the classpath, module path, or intentional custom class loaders; do not rely on the legacy extension directory or the **java.ext.dirs** property.

## 4. Application Class Loader and System Class Loader

The application class loader is the default loader for application code. The standard API to obtain this loader is:

~~~java
ClassLoader application = ClassLoader.getSystemClassLoader();
~~~

In the default Java launcher configuration, the system class loader is the application class loader. It typically loads:

- Application classes placed on the classpath (**-cp** or **--class-path**).
- Application libraries on the classpath.
- Application modules assigned by the runtime to the system/application loader when launched with the module path.

For example, if **Main** is a class running from an output directory on the classpath:

~~~java
System.out.println(Main.class.getClassLoader().getName());
~~~

Output on the JDK used for verification:

~~~text
app
~~~

The name **app** is the default loader name in the tested runtime. In an application with a custom system class loader, the name and behavior may differ.

**ClassLoader.getSystemClassLoader()** is an API to obtain the system loader, not an API to obtain every loader that exists. If an application creates a plugin loader, that loader must be held and managed separately.

## 5. Delegation: Class Loaders Delegate to Their Parent

The default delegation mechanism helps avoid duplicate loading of core classes and maintains a single consistent class definition across the loader chain.

When a loader receives a request to load a class, the standard workflow of **ClassLoader.loadClass** is essentially:

1. Check whether the class has already been loaded by that loader.
2. If there is a parent, ask the parent to load the class first.
3. If the parent cannot find the class, the current loader searches for the class via **findClass**.
4. If it is still not found, throw **ClassNotFoundException**.

For example, the application loader needs the class **java.lang.String**. It delegates up to the platform loader; the platform loader continues delegating up to the bootstrap loader. The bootstrap loader finds the core class, and that result is used throughout the entire chain.

This approach is commonly called **parent-first delegation**. It reduces the risk of application libraries accidentally replacing platform classes with the same name.

The **ClassLoader** class provides extension points such as **findClass** and **findResource**. When building a custom loader, you should usually customize class lookup in **findClass** and preserve the default parent delegation mechanism. Only override **loadClass** when you genuinely need a different policy, such as child-first for an isolated plugin; changing the order can cause type conflicts or load the wrong library version.

## 6. Inspecting Class Loaders at Runtime

Some commonly used APIs:

| API | Meaning |
|---|---|
| **Class.getClassLoader()** | The loader that defined that class; returns **null** if it is bootstrap |
| **ClassLoader.getPlatformClassLoader()** | Gets the platform loader |
| **ClassLoader.getSystemClassLoader()** | Gets the default system/application loader |
| **ClassLoader.getParent()** | Gets the parent; **null** indicates the bootstrap loader |
| **ClassLoader.getName()** | Gets the loader name if available |
| **ClassLoader.loadClass(name)** | Requests the loader to load a class by name |
| **Class.forName(name, initialize, loader)** | Finds a class using the specified loader and decides whether to initialize the class |
| **Class.getModule()** | Inspects the module containing the class, helping distinguish module from loader |

Do not confuse **Class.getClassLoader()** with **Thread.currentThread().getContextClassLoader()**. The first API returns the loader that defined the class; the second returns the thread's context loader, often used by frameworks to locate classes or services according to the application's context.

## 7. Complete Example: Observing the Three Built-in Class Loaders

The following example uses three representative classes: **String** from the core, **Driver** from the **java.sql** platform module, and **Main** from the application. The program also checks the parent relationships of the platform and application loaders.

**File Main.java:**

~~~java
import java.sql.Driver;

public class Main {
    private static String name(ClassLoader loader) {
        return loader == null ? "bootstrap" : loader.getName();
    }

    public static void main(String[] args) {
        ClassLoader platform = ClassLoader.getPlatformClassLoader();
        ClassLoader application = ClassLoader.getSystemClassLoader();

        System.out.println("String: " + name(String.class.getClassLoader()));
        System.out.println("Driver: " + name(Driver.class.getClassLoader()));
        System.out.println("Main: " + name(Main.class.getClassLoader()));
        System.out.println("Platform parent is bootstrap: " + (platform.getParent() == null));
        System.out.println("Application parent is platform: " + (application.getParent() == platform));
    }
}
~~~

Compile with JDK 17 or later:

~~~bash
javac --release 17 -d out Main.java
java -cp out Main
~~~

Output on JDK 24:

~~~text
String: bootstrap
Driver: platform
Main: app
Platform parent is bootstrap: true
Application parent is platform: true
~~~

The loader names and parent relationships above correspond to the built-in loaders of the default Java launcher. If the application uses a custom system loader or a special launch environment, read the actual runtime output.

## 8. Class Loaders and the Java Module System Are Distinct Concepts

Class loaders and modules are related but not identical:

- A **class loader** is responsible for finding, loading, and defining classes/resources.
- A **module** groups packages, declares dependencies, and determines which packages are exported or opened for reflection.
- A loaded class can have its module inspected via **SomeClass.class.getModule()**.
- One class loader can define multiple modules; a module does not necessarily correspond to a separate class loader.

For example, a named module can be loaded by the application loader while still keeping packages unexported. A class being successfully loaded does not mean all other modules are permitted to access types in that package. JPMS readability, exports, and opens rules still apply.

Each class loader also has its own unnamed module for classes not belonging to a named module defined by that loader. Therefore, you should not infer that every class on the classpath across every loader belongs to the same unnamed module.

When debugging, you can print both the loader and the module:

~~~java
Class<?> type = Main.class;
System.out.println("Loader: " + type.getClassLoader());
System.out.println("Module: " + type.getModule());
~~~

This helps distinguish errors caused by a class not being found from errors caused by a module not reading another module or a package not being exported.

## 9. Context Class Loader and Frameworks

Some frameworks need to load classes provided by an application or plugin, while the framework itself may be loaded by a different loader. To support this scenario, Java provides the **thread context class loader (TCCL)**.

Getting the current context loader:

~~~java
ClassLoader contextLoader = Thread.currentThread().getContextClassLoader();
~~~

Setting the context loader when there is a clear reason:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    // Perform operations where the framework needs to locate classes/services via the context loader.
} finally {
    thread.setContextClassLoader(previous);
}
~~~

The TCCL does not change the loader that defined the current class. It is a per-thread reference so that APIs or frameworks can use a loader appropriate to the calling context.

**ServiceLoader.load(Service.class)** typically uses the current thread's context class loader. When running in a plugin environment, application server, or custom module layer, determine the required loader/layer and consider explicit **ServiceLoader** overloads to avoid accidentally relying on the context loader.

If you change the TCCL, restore the old value in a **finally** block; otherwise, a thread reused in a thread pool may carry over the previous task's context loader and cause a class loader leak or load the wrong service.

## 10. Class Identity, Plugins, and Common Errors

In the JVM, a class's identity is not based solely on its fully qualified name. A class is identified by its **binary name and defining class loader**. Two different loaders can define two classes with the same name, yet the JVM treats them as two distinct types.

This explains several common errors when using plugins:

| Symptom | Common cause | Resolution |
|---|---|---|
| **ClassNotFoundException** | The requested loader cannot find the class name | Check the classpath/module path and the actual loader used to search for the class |
| **NoClassDefFoundError** | A required class is unavailable at linking/initialization time, or a previous load failed | Check the root cause, dependencies, and initialization logs |
| **ClassCastException** even though both classes have the same name | Two versions of the class were defined by two different loaders | Share the API type through a common parent loader; avoid packaging duplicate APIs in plugins |
| **LinkageError** | Version conflict, duplicate class names, or incompatible signatures across loaders | Check delegation order and the source from which classes are loaded |
| Framework cannot find service/plugin | Incorrect context loader or module layer | Check TCCL, **ServiceLoader** overloads, and module layers |
| Platform class loaded from an application library | Custom loader uses unusual delegation or packages JDK classes | Do not package Java platform classes; keep default parent delegation |

When designing plugins, clearly determine which APIs are shared from the parent loader and which dependencies are isolated in the plugin loader. If each plugin loads its own copy of an interface used to exchange objects, casting between the two sides can fail even when the interface names are identical.

Class loaders do not by themselves establish a complete security boundary. You should not use loader separation as the sole mechanism for running untrusted code; use process boundaries and isolation mechanisms suited to your security requirements.

## 11. Notes for Developing and Operating on Modern JDKs

- **Use the right classpath/module path:** the classpath is typically handled by the system/application loader; named modules are resolved from the module path and bound to loaders according to the module layer configuration.
- **Do not rely on the legacy extension directory:** since Java 9, the platform loader takes on the platform role in the new architecture. **jre/lib/ext** and **java.ext.dirs** configurations are not current library deployment practices.
- **Do not assume every Java class is loaded by bootstrap:** some Java platform modules are loaded by the platform loader. Check **getClassLoader()** when you need to know for sure.
- **Do not assume every application class is loaded by the application loader:** custom loaders, plugin frameworks, and custom module layers can define classes with different loaders.
- **Keep a single shared API source:** for plugins, interfaces exchanged between the host and plugins should be loaded by a common parent loader to avoid identity errors.
- **Manage loader lifecycles:** static references, threads, TCCL, thread locals, or caches holding classes from a plugin can prevent the loader from being reclaimed after the plugin stops.
- **Initialize classes only when needed:** **loadClass** and **Class.forName** have overloads with different initialization behavior. Do not confuse loading/defining a class with running its static initializer.
- **Record runtime evidence:** when diagnosing, print the class name, **getClassLoader()**, and **getModule()** to determine the defining source rather than just looking at JAR names.

## 12. Class Loader Diagnostic Checklist

- [ ] Identified the failing class and its exact binary name.
- [ ] Checked the defining loader using **Class.getClassLoader()**.
- [ ] Handled **null** as an indicator of the bootstrap loader.
- [ ] Checked the parent chain via **getParent()**.
- [ ] Distinguished the system/application loader from the platform loader.
- [ ] Checked whether the class is on the classpath or the module path.
- [ ] Checked the module via **Class.getModule()** if the error relates to JPMS.
- [ ] Checked the context class loader if a framework or ServiceLoader cannot find a plugin.
- [ ] Checked for same-named classes defined by multiple loaders.
- [ ] Restored the TCCL and released references to the plugin loader when the task finishes.

## 13. References

- [Java SE 25 API — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html)
- [Java SE 25 API — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html)
- [Java SE 25 API — Thread context class loader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html)
- [Java SE 25 API — ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html)
- [Java Language Specification — Loading, Linking, and Initializing, Chapter 12](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)
