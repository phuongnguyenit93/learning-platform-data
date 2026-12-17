# Defining loaders, initiating loaders, and class visibility boundaries

## 1. Why distinguish the two roles of a class loader?

When the JVM needs a class, the load request can pass through multiple class loaders. The loader that initially receives the request is not necessarily the loader that actually defines the class. Under the common delegation model, an application loader may ask its parent loader; the parent loader finds the bytecode and defines the class. In that case, the application loader initiated the request, while the parent loader defined the class.

The JVM distinguishes two roles:

- **Defining loader:** the loader that actually creates the class definition in the JVM, typically via `defineClass()` or a corresponding definition mechanism. This loader determines the type identity of the class.
- **Initiating loader:** a loader that initiated the loading process for that class. It may define the class itself or delegate to another loader and receive back the definition created by that loader.

This distinction explains why two classes with the same name can still be incompatible, why parent and child class loaders see different sets of classes, and why a `ClassCastException` can display the exact same class name on both sides.

## 2. What is a defining loader?

Every class defined by the JVM is bound to a **defining class loader**. This loader is responsible for creating the class definition from bytecode or corresponding class data. In a custom class loader, the typical operation is calling `defineClass()` after reading the byte array of a `.class` file.

Minimal example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class DirectoryClassLoader extends ClassLoader {
    private final Path classesDirectory;

    public DirectoryClassLoader(Path classesDirectory, ClassLoader parent) {
        super(parent);
        this.classesDirectory = classesDirectory;
    }

    @Override
    protected Class<?> findClass(String name) throws ClassNotFoundException {
        Path classFile = classesDirectory.resolve(
                name.replace('.', '/') + ".class");
        try {
            byte[] bytecode = Files.readAllBytes(classFile);
            return defineClass(name, bytecode, 0, bytecode.length);
        } catch (IOException e) {
            throw new ClassNotFoundException(name, e);
        }
    }
}
```

This example illustrates the class-defining role: when the `loadClass()` mechanism decides to call `findClass()`, the loader reads the bytecode and calls `defineClass()`. In a real application, you must also handle packages, security, resources, modules, and closing data sources if applicable. Do not write a custom class loader if `URLClassLoader`, the module system, or a framework's plugin mechanism already meets your needs.

For a `Class<?>` object, `getClassLoader()` returns the defining loader of that class. If the class was defined by the bootstrap class loader, the return value is `null`.

```java
Class<?> type = java.util.ArrayList.class;
System.out.println(type.getName());
System.out.println(type.getClassLoader()); // null on standard runtimes
```

Note: `null` here represents the bootstrap loader, not that the class has no loader.

## 3. What is an initiating loader?

A loader is an **initiating loader** of a class when it initiates loading for that class. The loader may define the class directly or delegate to a parent loader. If the parent loader finds and defines the class, the delegating loader is still an initiating loader of that class.

Example with the parent-first model:

```text
ApplicationClassLoader requests demo.shared.Message
        |
        v
PlatformClassLoader / parent chain
        |
        v
Parent loader does not find the class
        |
        v
ApplicationClassLoader finds bytecode
        |
        v
ApplicationClassLoader calls defineClass()
        |
        +--> Defining loader: ApplicationClassLoader
        +--> Initiating loader: ApplicationClassLoader
```

If the application loader requests a class already present in a parent loader:

```text
ApplicationClassLoader requests java.lang.String
        |
        v
Bootstrap loader finds and defines the class
        |
        +--> Defining loader: Bootstrap loader
        +--> Initiating loader: Bootstrap loader
        +--> Initiating loader: ApplicationClassLoader
```

In the second scenario, `ApplicationClassLoader` initiates the request but does not define `String`. Delegation allows multiple components to share a single definition of platform classes.

### 3.1. Which API tells which loader defined a class?

The most common API is:

```java
Class<?> type = Class.forName("demo.shared.Message");
ClassLoader definingLoader = type.getClassLoader();
System.out.println(definingLoader);
```

`Class.getClassLoader()` returns the defining loader, not the list of initiating loaders. Java SE does not provide a general public API to list all initiating loaders of a class.

In the `ClassLoader` API, `findLoadedClass(name)` returns the class if the JVM has recorded the current loader as an initiating loader for the class with that name; otherwise it returns `null`. This method is used during class loading implementation, not as an external API to query a complete list of initiating loaders.

## 4. Class identity: class name and defining loader

In the JVM, a class's identity is not based solely on its binary name. A class definition is identified by the pair:

\[
\text{Class identity} = (\text{binary name},\ \text{defining loader})
\]

Consequently, two `com.example.Plugin` classes created by two different defining loaders are two separate types, even if their binary names and bytecode are identical.

For example, a plugin application might load the same class through two independent `URLClassLoader` instances:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Paths;

public class LoaderIdentityDemo {
    public static void main(String[] args) throws Exception {
        URL pluginClasses = Paths.get("plugin-classes").toUri().toURL();
        ClassLoader parent = ClassLoader.getPlatformClassLoader();

        try (URLClassLoader loaderA =
                     new URLClassLoader(new URL[]{pluginClasses}, parent);
             URLClassLoader loaderB =
                     new URLClassLoader(new URL[]{pluginClasses}, parent)) {

            Class<?> typeA = Class.forName("plugin.Message", true, loaderA);
            Class<?> typeB = Class.forName("plugin.Message", true, loaderB);

            System.out.println(typeA.getName().equals(typeB.getName()));
            System.out.println(typeA == typeB);
            System.out.println(typeA.getClassLoader() == loaderA);
            System.out.println(typeB.getClassLoader() == loaderB);
            System.out.println(typeA.isAssignableFrom(typeB));
        }
    }
}
```

Assuming `plugin.Message` exists in `plugin-classes`, the output is:

```text
true
false
true
true
false
```

The two classes share the same name, yet `typeA` and `typeB` differ because their defining loaders differ. An object created from `typeA` cannot be cast to `typeB`. This is the cause of the error commonly reported as `plugin.Message cannot be cast to plugin.Message`.

The example uses `ClassLoader.getPlatformClassLoader()`, available since Java 9. This parent loader does not see application classes on the standard classpath, allowing each `URLClassLoader` to define `plugin.Message` independently. In real systems, select a parent suitable for shared APIs and plugin dependencies.

## 5. Runtime packages also depend on the defining loader

In Java, two classes with the same package name do not necessarily belong to the same **runtime package**. A runtime package is determined by the package name and the defining loader.

For example, two classes both declare:

```java
package com.example.internal;
```

but one class is defined by loader A and the other by loader B. They belong to two different runtime packages. Therefore, package-private access between them is not granted merely because the package name strings match.

This affects:

- Fields and methods not declared `public`, `protected`, or `private`.
- Package-private constructors.
- Certain reflection access mechanisms and proxy-generating frameworks.
- `IllegalAccessError` or runtime access errors when classes are defined in different namespaces.

When sharing APIs between plugins and a host application, place shared interfaces/DTOs in a parent loader visible to both host and plugins. Plugins can implement those interfaces using private classes in a child loader. Avoid bundling a duplicate copy of the shared API inside each plugin if objects must cross loader boundaries.

## 6. Class visibility limits in the delegation model

### 6.1. Parent-first delegation

The default `ClassLoader.loadClass()` implementation typically performs these general steps:

1. Check whether the loader has already recorded the class as loaded.
2. If there is a parent, ask the parent to load the class; otherwise try the bootstrap loader.
3. If the parent does not find it, call `findClass()` on the current loader.
4. If requested, resolve the class after loading.

This model is called **parent-first**. It prioritizes classes provided by the parent loader, helping avoid duplicate loading of platform or shared APIs.

### 6.2. Parents typically do not see classes defined by children

In a standard parent-first loader tree, a child can query its parent and use classes the parent provides. The reverse does not happen automatically: a parent does not query children to locate classes. Thus:

- Classes defined by a parent typically see platform classes and classes the parent can load.
- Classes defined by a child can see classes provided by the parent via delegation.
- Classes defined by a sibling child are typically not visible from another child.
- A parent does not automatically see private implementations residing only in a child.

This is the common lookup rule, not an absolute limit of every class loader. Custom loaders can alter delegation order or exchange `Class<?>` references directly between components. When doing so, tightly control namespaces and avoid defining shared APIs twice.

```mermaid
flowchart TD
    P[Parent loader: Shared API] --> A[Child loader A: Plugin A]
    P --> B[Child loader B: Plugin B]
    A -->|Can delegate up to parent| P
    B -->|Can delegate up to parent| P
    A -.->|Does not automatically see private classes| B
    B -.->|Does not automatically see private classes| A
```

For example, the parent contains `com.example.spi.Plugin`; child A contains `pluginA.Implementation`; child B contains `pluginB.Implementation`. Both implementations can implement the same SPI interface defined by the parent. However, child A cannot by default load child B's private classes by class name alone.

### 6.3. Child-first and custom strategies

Some containers or plugin frameworks use **child-first** for certain packages: the child loader tries to locate the class in its own sources first before asking the parent. This lets each application carry its own library versions, but can cause conflicts if the child reloads platform classes or APIs the host expects to share.

A practical strategy is typically hybrid:

- Platform packages such as `java.*` are always handled according to special platform rules.
- Shared or container APIs are preferred from the parent.
- Plugin-private dependencies can be preferred from the child.

Do not implement child-first for all packages without first identifying which data types must be shared across the host/plugin boundary.

## 7. Loadability differs from accessibility

A class may be **located and loaded successfully** yet still be unusable from calling code due to Java language or module system access rules.

Distinguish between:

1. **Loadability:** whether a loader can locate and define the class.
2. **Linkage:** whether references to classes, fields, and methods can be resolved, and whether loader constraints are satisfied.
3. **Language access:** whether the class/member permits the caller to access it under `public`, `protected`, package-private, and `private` rules.
4. **Module access:** whether the package is exported by its containing module to the calling module, and whether deep reflection is opened via `opens` when required.

For example, a module may contain `com.example.internal.Secret` and that class can be loaded, yet the package is not exported to other modules. Code in external modules may not be able to access public APIs in that package under module rules.

Common errors:

- `ClassNotFoundException`: an API load request could not locate the class.
- `NoClassDefFoundError`: the JVM needed a class definition but could not use it; causes include missing dependencies, linkage errors, or an earlier initialization failure.
- `IllegalAccessError`: bytecode linked, but runtime access is invalid, for instance due to class loader or module differences.
- `InaccessibleObjectException`: deep reflection was blocked by the module system in applicable scenarios.
- `LinkageError` or `loader constraint violation`: loaders produced type definitions that fail to satisfy the consistency constraints required by the JVM.

Therefore, when a “class exists” in a JAR yet the application still cannot use it, check loaders, modules, and access permissions rather than checking only file existence.

## 8. Which loader is used to load a class's dependencies?

When the JVM resolves symbolic references from a class, the defining loader of the class containing the reference is the primary starting point for loading the referenced type. This ensures a class is linked within the namespace of the loader that defined it.

For example, `pluginA.ServiceImpl` is defined by loader A and its bytecode references `com.example.spi.Service`. When the JVM resolves that reference, loading `Service` proceeds via `ServiceImpl`'s defining loader and loader A's delegation rules. If the `Service` API resides in the parent, loader A can delegate upward to the parent and receive the shared definition.

If the shared API exists only in loader B (a sibling of A), loader A typically cannot find it via parent-first delegation. Passing objects across the boundary can then fail due to missing classes or the two sides using two different definitions.

## 9. Context class loader: passing a loader along the call thread

Java provides the **thread context class loader (TCCL)** so that a component can ask another library to load classes or resources according to the current thread's context. TCCL is commonly useful in frameworks, containers, service providers, and libraries invoked from platform code that need to see application implementations.

For example, `ServiceLoader` typically uses the thread's context class loader when loading providers via the appropriate overload:

```java
import java.util.ServiceLoader;

ClassLoader contextLoader = Thread.currentThread().getContextClassLoader();
ServiceLoader<PaymentProvider> providers =
        ServiceLoader.load(PaymentProvider.class, contextLoader);

for (PaymentProvider provider : providers) {
    provider.process();
}
```

TCCL differs from the defining loader of the currently executing class. A class may be defined by a parent loader while its method executes on a thread whose context loader is a child loader. This enables library code to locate providers implemented by the application.

However, TCCL can cause class loader leaks if a long-lived thread retains a reference to the loader of a stopped application. When changing TCCL manually, always restore the previous value:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(pluginLoader);
    runPluginOperation();
} finally {
    thread.setContextClassLoader(previous);
}
```

Only change TCCL within the necessary scope, and ensure thread pools, schedulers, or callbacks do not accidentally retain the loader after a plugin is unloaded.

## 10. Observing defining loaders and class sources

You can print loader details directly from within the application:

```java
public static void describeClass(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    Module module = type.getModule();

    System.out.println("class=" + type.getName());
    System.out.println("definingLoader=" + loader);
    System.out.println("module=" + module.getName());
    System.out.println("moduleLayer=" + module.getLayer());
    System.out.println("classResource=" +
            type.getResource(type.getSimpleName() + ".class"));
}
```

`Class.getClassLoader()` gives the defining loader; `getModule()` gives the containing module; `getResource()` can help identify the class resource source. For bootstrap classes, the loader is `null`. For dynamically generated classes or custom loaders, a resource URL may not exist or may not reflect a file on disk.

To view class loading logs on JDK 9 and later:

```bash
java -Xlog:class+load=info -jar app.jar
```

To also view class unloading information:

```bash
java -Xlog:class+load=info,class+unload=info -jar app.jar
```

On JDK 8, you can use:

```bash
java -verbose:class -jar app.jar
```

Class loading logs can be very verbose in large applications. Filter by class name or capture logs within a targeted window. Log formatting and loader details depend on the JVM implementation and version.

## 11. Typical errors related to loader namespaces

| Symptom | Common cause | What to check |
|---|---|---|
| `X cannot be cast to X` | Two definitions with the same name created by two different defining loaders | Print `getClassLoader()` of the object and the target type |
| `ClassNotFoundException` | Initiating loader could not find the class in its namespace | Check parent chain, classpath, module path, and plugin sources |
| `NoClassDefFoundError` | Missing dependent class, linkage error, or earlier initialization failure | Find the root cause in logs and identify the loader of the referencing class |
| `NoSuchMethodError` | Class was loaded from a different dependency version than compiled against | Check JAR sources and the loaders that defined each involved type |
| `IllegalAccessError` | Different runtime packages or module/package forbids access | Check defining loaders, packages, exports, and opens |
| `LinkageError: loader constraint violation` | Loaders supply incompatible definitions for the same type that must agree across a method signature | Check shared APIs, parameter/return types, and duplicate dependencies |
| Plugin cannot find provider | TCCL or loader used by `ServiceLoader` does not see provider/module | Check context loader, service descriptor files, and module `provides` |
| Class loader is not released | Threads, TCCL, ThreadLocal, static references, or callbacks still retain loader classes | Find references retaining the loader and close resources on unload |

### 11.1. Why do cast errors show the same class name?

Suppose both host and plugin package a copy of `com.example.api.Event`. The host defines `Event` via the app loader, while the plugin defines another copy via the plugin loader. Even though the fully qualified names match, the two types are not equal. When the plugin returns an object of its own copy, the host cannot cast it to the host's copy of `Event`.

The fix is usually to place the shared API in a parent loader and exclude duplicate copies of that API from the plugin's private packaging. The plugin then packages only its implementation and truly private dependencies.

### 11.2. Loader constraint violation

The JVM enforces **loading constraints** to ensure that types appearing in method signatures are interpreted consistently when methods are invoked across related classes or interfaces. If two loaders attempt to define two identically named classes for a type that linkage rules require to be unified, the JVM can throw a `LinkageError` with a loader constraint violation message.

This error frequently appears in plugin/container environments with multiple API versions. Inspect parameter types, return types, shared interfaces, and duplicate dependencies; looking only at a class name or a single JAR location is rarely enough.

## 12. Diagnostic workflow for class visibility issues

When a class exists in an artifact yet cannot be found or cast, follow these steps in order:

1. Record the full binary name of the class and the class loader of the object or target class.
2. Use `Class.getClassLoader()` to identify the defining loader on both sides.
3. Inspect the parent chain and delegation strategy of each loader.
4. Check the bytecode source: classpath, module path, JARs, plugin directories, or custom loaders.
5. Determine which loader defines shared API classes; ensure host and plugins use the same definition.
6. Distinguish loadability from Java/module access permissions.
7. Check TCCL if a framework or `ServiceLoader` loads providers based on thread context.
8. Enable class loading logs during a controlled reproduction and verify class sources.
9. If a loader leak is suspected, search for threads, TCCL, ThreadLocal, static fields, and callbacks retaining references to the old loader.

Do not resolve cast errors by collapsing all classes into a single loader without first defining sharing boundaries. Some applications require dependency isolation; what must be ensured is that types crossing shared APIs have a single unified definition.

## 13. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| The loader that first receives a request is always the defining loader | It can delegate; the parent loader may define the class |
| `Class.getClassLoader()` returns the initiating loader | This API returns the defining loader |
| Two classes with the same name are definitely the same type | Identity also depends on the defining loader |
| Two classes in the same package always share package-private access | Runtime packages also depend on the defining loader |
| Parent-first means the parent sees every class in the child | Default delegation goes from child to parent; parents do not automatically search down into children |
| Child A can automatically use child B's private classes | Sibling loaders normally have separate namespaces |
| Being able to load a class means being able to access it | Java access rules and module exports/opens can still block access |
| TCCL is the loader that defined the currently running class | TCCL is the loader attached to the current thread for libraries to use when context-based lookup is needed |
| `null` from `getClassLoader()` means the class has no loader | `null` represents the bootstrap loader |

## 14. Knowledge self-check

1. How does a defining loader differ from an initiating loader?
2. If `AppClassLoader` delegates to its parent and the parent successfully defines the class, which loader is the defining loader and which loader(s) can be initiating loaders?
3. Why can `Class.getClassLoader()` not be used to list all initiating loaders?
4. What factors determine the identity of a class in the JVM?
5. Why might two classes with the same package name but different loaders fail to access each other's package-private members?
6. In the parent-first model, how does a child see its parent and siblings? Does the parent automatically see the child?
7. Distinguish loadability, linkage, Java access, and module access.
8. What need does TCCL solve in frameworks or `ServiceLoader`?
9. What is the common cause of `X cannot be cast to X` errors?
10. What types of references should be checked when an old class loader is not reclaimed?

## 15. Key takeaways

A defining loader creates the class definition and forms part of class identity; an initiating loader is any loader that initiated the load request, even if it delegated to another loader. In parent-first delegation, children generally see classes provided by parents, while parents and siblings do not automatically see another child's private classes. Type identity, runtime packages, module access permissions, and TCCL all affect whether a class can be found, linked, and used across loader boundaries. When investigating, identify the defining loader on both sides before concluding two identically named classes are the same type.
