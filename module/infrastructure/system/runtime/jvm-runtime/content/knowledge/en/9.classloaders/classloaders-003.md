# Parent delegation and choosing a custom loading strategy

When the JVM needs a class, a class loader is responsible for locating the bytecode, defining the class, and linking it to the runtime. An application may have multiple class loaders: JDK loaders, the application loader, framework loaders, and dedicated loaders for plugins. Thus, the question is not only “is the class in a JAR?”, but also “which loader is searching for the class, whom does it ask first, and which loader actually defines the class?”.

By default, Java's `ClassLoader` uses **parent delegation**: checking whether the class has already been loaded, asking the parent loader first, and only then searching for the class itself if the parent does not find it. This mechanism gives platform classes and shared APIs a consistent single definition. Some applications, such as plugin platforms or application servers, need library version isolation and therefore choose child-first or a selective custom loading policy.

This lesson belongs to the **Class Loaders** chapter of the RUNTIME_JVM_RUNTIME module. The focus is on understanding the default workflow, knowing the extension points of `ClassLoader`, choosing an appropriate delegation policy, and recognizing errors that can arise when changing loading strategies.

After this lesson, you will be able to:

- Describe the parent-first flow in `ClassLoader.loadClass()`.
- Distinguish the bootstrap, platform, and application/system class loaders.
- Explain the roles of `findLoadedClass()`, `findClass()`, `defineClass()`, and `resolveClass()`.
- Choose between parent-first, child-first, or per-package delegation based on isolation and API-sharing requirements.
- Explain class identity by binary name and defining class loader.
- Identify `ClassCastException`, `LinkageError`, class conflicts, and class loader leaks.
- Use class-loading logs, `jcmd`, JFR, and runtime info for diagnostics.

## 1. Why do class loaders need delegation?

A Java class is not identified solely by its `.class` file name. The JVM needs a class loader to define it. Multiple loaders can coexist to form independent namespaces, yet parts of the application still need to share platform types and common APIs.

For example, an application might have:

```text
JVM
├── Bootstrap loader
│   └── Core Java platform classes
├── Platform loader
│   └── Java platform modules/classes
└── Application (system) loader
    ├── Main application
    ├── Framework
    └── Plugin loader
        ├── Plugin A
        └── Plugin B
```

If each plugin independently defined its own copy of `java.lang.String`, `java.sql.Connection`, or an API shared between the application and plugins, components would no longer speak the same runtime types. Parent delegation reduces this risk by prioritizing definitions already present in the parent loader.

Common benefits:

- **Platform type consistency:** core Java classes are loaded by the appropriate platform loader.
- **API sharing:** the application and plugins see the same API definition provided by the parent loader.
- **Avoiding duplicate loading:** child loaders can reuse classes already loaded by the parent loader.
- **Namespace boundaries:** plugins can have private classes while still using shared types from the parent.
- **Priority control:** the system can decide which packages use the application's library copy and which use a plugin's private copy.

Parent delegation is the standard policy of built-in loaders, not a hard requirement that every custom class loader must ask its parent first. The JVM allows applications to build loaders with different policies, provided they still respect platform constraints and protection rules.

## 2. Common class loader hierarchy

In modern JDKs, three foundational loaders are commonly referenced:

| Loader | General role | How to identify |
|---|---|---|
| Bootstrap class loader | Loads core platform classes from the runtime image. | Typically represented as `null` when calling `Class.getClassLoader()` for classes defined by the bootstrap loader. |
| Platform class loader | Loads Java platform classes that do not belong to the bootstrap group. | Can be retrieved via `ClassLoader.getPlatformClassLoader()` since Java 9. |
| Application/system class loader | Loads the application and libraries on the classpath or module path per launcher configuration. | Can be retrieved via `ClassLoader.getSystemClassLoader()`. |

The parent relationship generally takes the form:

```text
Bootstrap loader
       ↑
Platform loader
       ↑
Application/system loader
       ↑
Custom loader (e.g., plugin loader)
```

Arrows indicate the parent relationship: a lower loader typically delegates upward to the loader above before searching for a class itself. The bootstrap loader is not a normal Java `ClassLoader` object that applications can manipulate directly; APIs represent it as `null` in certain contexts.

### Historical differences between JDK 8 and JDK 9+

In JDK 8 and earlier versions, the hierarchy was typically described as bootstrap, extension, and application class loaders. From JDK 9 onward, the platform class loader replaced the extension loader in the standard loader model alongside the module system. When reading older documentation or thread dumps, keep in mind that loader names and runtime structures changed across versions.

### Relationship between class loaders and modules

Class loaders determine how classes are located and defined. The module system also manages module readability, exports, and opens. A class found by a loader does not guarantee its package can be read or validly accessed by another module. Therefore, module access errors cannot be solved simply by changing delegation order.

## 3. Default parent delegation flow

`ClassLoader.loadClass(name)` typically calls the `loadClass(name, false)` overload. The default implementation can be summarized as follows:

1. Acquire the appropriate synchronization lock for the class name via `getClassLoadingLock(name)`.
2. Check `findLoadedClass(name)` to see whether the loader has already been recorded as an initiating loader for that class.
3. If not found, attempt to load via the parent. If the parent is `null`, try the bootstrap loader.
4. If parent/bootstrap does not find it, call `findClass(name)` for the current loader to locate and define the class.
5. If the caller requested resolution, call `resolveClass(c)`.
6. Return the `Class` object.

Parent-first diagram:

```mermaid
flowchart TD
    A[loadClass class name] --> B[Synchronize on class-name lock]
    B --> C{findLoadedClass exists?}
    C -->|Yes| H[Return Class]
    C -->|No| D{Has parent?}
    D -->|Yes| E[Parent loadClass]
    D -->|No| F[Search bootstrap loader]
    E --> G{Found?}
    F --> G
    G -->|Yes| H
    G -->|No| I[Current loader findClass]
    I --> J{resolve requested?}
    J -->|Yes| K[resolveClass]
    J -->|No| H
    K --> H
```

This is the general model of how `ClassLoader` implements parent-first. Some platform loaders or custom loaders may have specialized logic. Loading and resolution can also be performed by the JVM at any time permitted by the specification; do not assume all classes in dependencies are loaded eagerly at startup.

### 3.1. `findLoadedClass(name)`

`findLoadedClass()` checks whether the class loader has already been recorded as an initiating loader for a class with that binary name. It helps avoid defining a class twice when the loader has previously participated in loading it.

Key distinction: an initiating loader is not necessarily the defining loader. For example, a plugin loader calls `loadClass("com.example.Api")`, the parent finds it and returns the class defined by the parent. The plugin loader initiated the load request and may be recorded as an initiating loader, while the parent is the defining loader.

### 3.2. `findClass(name)`

`findClass()` is the recommended extension point when a loader needs to locate bytecode on its own. The default parent-first implementation only calls `findClass()` after the parent fails to find the class.

Custom loaders typically override `findClass()` to locate bytecode in a directory, JAR, repository, or remote source and then define the class via `defineClass()`. Overriding `findClass()` preserves the default parent-first ordering of `loadClass()`.

### 3.3. `defineClass()`

`defineClass()` converts a byte array containing a class file into a `Class` object bound to the current defining loader. The JVM verifies the name, format, version, verifier rules, and related constraints. If the bytecode is invalid or the name does not match, the operation can fail with errors such as `ClassFormatError`, `UnsupportedClassVersionError`, `VerifyError`, `SecurityException`, or other linkage errors.

Defining a class carries constraints on packages, signers, and protection domains. Production loaders must handle package metadata, sealing, CodeSource, and access permissions consistently; `defineClass()` should not be treated as a trivial operation for loading arbitrary bytes.

### 3.4. `resolveClass()`

`resolveClass()` asks the JVM to link a defined class according to runtime rules. It is not equivalent to initialization and does not run static initializers simply because it was called. Initialization is a separate phase that occurs upon an active use meeting JVM specification rules.

## 4. Writing a class loader by extending `findClass()`

If the goal is simply to load classes from a custom directory or repository while still preferring the parent, keep the default `loadClass()` and override `findClass()`.

Illustrative example of a loader reading class files from a directory:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DirectoryClassLoader extends ClassLoader {
    private final Path root;

    public DirectoryClassLoader(Path root, ClassLoader parent) {
        super(parent);
        this.root = root.toAbsolutePath().normalize();
    }

    @Override
    protected Class<?> findClass(String name) throws ClassNotFoundException {
        if (!name.startsWith("plugins.")) {
            throw new ClassNotFoundException(name);
        }

        Path classFile = root
                .resolve(name.replace('.', '/') + ".class")
                .normalize();

        if (!classFile.startsWith(root)) {
            throw new ClassNotFoundException(name);
        }

        try {
            byte[] bytes = Files.readAllBytes(classFile);
            return defineClass(name, bytes, 0, bytes.length);
        } catch (IOException ex) {
            throw new ClassNotFoundException(name, ex);
        }
    }
}
```

Usage:

```java
Path pluginDirectory = Path.of("plugins/classes");
ClassLoader loader = new DirectoryClassLoader(
        pluginDirectory,
        ClassLoader.getSystemClassLoader()
);

Class<?> pluginType = loader.loadClass("plugins.PdfPlugin");
```

When `loader.loadClass("plugins.PdfPlugin")` is called, the parent is queried first. Only if the parent does not find it does `findClass()` read the file from the plugin directory. The example restricts the `plugins.` package so the loader does not arbitrarily define platform classes or shared APIs.

This is an educational example, not a production-ready loader. A real implementation must address package metadata, resources, JAR sealing, CodeSource, signing, access permissions, synchronization, and resource-closing lifecycle. If you only need to load from JARs or URLs, consider `URLClassLoader`, `ModuleLayer`, or an existing plugin framework instead of writing a loader from scratch.

## 5. When is child-first needed?

Parent-first works well when the application wants platform classes and shared APIs to have a single consistent definition. However, some systems need to prioritize library versions bundled inside a child loader.

For example, a server application has two plugins:

```text
Plugin A ── uses library-json version 1
Plugin B ── uses library-json version 2
```

If both plugins share one application loader and the classpath holds only a single version, they can hit dependency conflicts. Giving each plugin its own child-first loader lets each load its own library version while still delegating shared APIs to the parent.

Child-first typically has these characteristics:

- Checks whether the class has already been loaded by the child loader.
- Attempts to locate and define the class in the child loader's own sources first.
- Only delegates to parent/bootstrap if not found.
- Can use a per-package policy: child-first for internal libraries, parent-first for shared APIs and platform classes.

Child-first is not a default fix for `ClassNotFoundException`. It is an architectural decision about namespaces and dependency isolation.

### 5.1. Child-first pseudocode

Do not copy a naive `loadClass()` override that omits locking, already-loaded checks, or bootstrap delegation. The following pseudocode illustrates the core idea:

```text
loadClass(name, resolve):
    lock = getClassLoadingLock(name)
    synchronize on lock:
        class = findLoadedClass(name)

        if class is not loaded:
            if name belongs to parent-first package:
                try parent/bootstrap first
                if not found: try findClass(name)
            else:
                try findClass(name) first
                if not found: try parent/bootstrap

        if resolve:
            resolveClass(class)

        return class
```

This is pseudocode to clarify ordering, not directly compilable Java code. In Java, you must handle a `null` parent via proper bootstrap lookup, preserve meaningful exceptions, avoid duplicate definitions under concurrent loading, and respect protected platform package restrictions.

### 5.2. Do not self-define platform classes

Application class loaders are not permitted to define classes in protected namespaces such as `java.*`. Attempting to define a class whose name belongs to a forbidden platform package can throw `SecurityException` or be rejected by the JVM. With child-first, always delegate platform classes to standard loaders.

For other packages, clearly determine which packages must use the shared copy. For instance, if `com.example.plugin.spi.Plugin` is redefined inside each plugin loader, the plugin object will fail to cast to the interface expected by the host application. Therefore, API packages usually need parent-first, while private implementation libraries can use child-first.

## 6. Per-package delegation and hybrid policies

In practice, policy is rarely parent-first for all classes or child-first for all classes. A loader can classify packages:

| Package group | Typically appropriate policy | Reason |
|---|---|---|
| `java.*` and platform classes | Always delegate to platform loader | Cannot be self-defined as replacements and must use standard runtime types. |
| Shared plugin APIs | Parent-first | Host and plugins must agree on the class identity of interfaces/DTOs. |
| Plugin-private libraries | May be child-first | Allows plugins to use independent versions. |
| Logging, JDBC, or shared SPIs | Requires explicit architectural choice | Prevents duplicate providers, drivers, or APIs that frameworks expect to share. |
| Internal application packages | Usually parent-first or owned by a single loader | Avoids unnecessary duplicate definitions. |

Package policies must be designed alongside resource lookup. `getResource()`, `getResources()`, and `ServiceLoader` have their own resource/provider resolution rules; child-first class loading paired with parent-first resource loading can create situations where classes and configuration/provider files come from two different sources.

For example, `META-INF/services/com.example.spi.Codec` declares providers for `ServiceLoader`. If a plugin loader loads the provider class from its own directory while the service resource is retrieved from the parent (or vice versa), the provider may go undiscovered or have an incompatible type. Verify both class lookup and resource lookup.

## 7. Class identity: class name and defining loader

The runtime identity of a class is determined by its binary name and defining class loader:

\[
\text{Class identity} = (\text{binary name},\; \text{defining loader})
\]

Suppose two loaders both define `com.example.api.Message`:

```text
Loader A ── defineClass("com.example.api.Message")
Loader B ── defineClass("com.example.api.Message")
```

The two results are two distinct runtime types even though their displayed names are identical. An object created from loader A's class cannot be automatically cast to the identically named class defined by loader B.

A classic error:

```text
ClassCastException: class com.example.api.Message
cannot be cast to class com.example.api.Message
```

The message looks absurd, but the cause is usually two different defining loaders. Print the loaders of both classes:

```java
System.out.println(typeA.getClassLoader());
System.out.println(typeB.getClassLoader());
System.out.println(typeA == typeB);
```

`Class.getClassLoader()` reveals the defining loader. If the result is `null`, the class was defined by the bootstrap loader.

### 7.1. Initiating loader and defining loader

These two roles are not the same:

- **Initiating loader:** a loader that started or participated in a class loading request and was recorded by the JVM as an initiating loader.
- **Defining loader:** the loader that actually invoked the class definition mechanism and established class identity.

In parent delegation, the child may be an initiating loader while the parent is the defining loader. When diagnosing, ask both “which loader requested the class?” and “which loader defined the class?”.

### 7.2. Loader constraints and linkage errors

The JVM enforces type constraints to ensure methods link consistently, particularly for types appearing in descriptors of overridden methods or calls spanning multiple loaders. If loaders define incompatible types at points that must agree, the JVM can throw a `LinkageError`, such as a specific `LinkageError` for loader constraint violations or `IncompatibleClassChangeError`, depending on the situation.

Do not inspect only the class name in the stack trace; inspect the defining loaders, descriptors, and artifact sources of each class.

## 8. Risks of changing delegation policy

Child-first can resolve dependency conflicts, but it also introduces new risks:

- **Duplicate API loading:** host and plugins no longer share the same interfaces or DTOs, causing `ClassCastException` or linkage errors.
- **Mismatched class versions:** a class from library A references a method/field from version B, leading to `NoSuchMethodError`, `NoSuchFieldError`, or `IncompatibleClassChangeError`.
- **Package conflicts:** multiple loaders define the same package or violate package sealing.
- **Service/provider mismatches:** `META-INF/services` resources and provider classes come from different loaders.
- **Unpredictable reflection:** a framework uses one loader to look up classes while application code uses another.
- **Increased footprint:** each loader can retain its own metadata and classes, increasing Metaspace and loaded class counts.
- **Class loader leaks:** live references from threads, ThreadLocals, static caches, listeners, or JNI can keep a loader and all its classes from being unloaded.
- **Deadlocks during concurrent loading:** poorly synchronized custom loaders can create wait cycles between loaders.

Therefore, choose child-first only for namespaces that truly require isolation. APIs exchanged between host and plugins should be defined in a common parent loader.

## 9. Concurrent class loading and class loader locks

Multiple threads can request the same class concurrently. A class loader must prevent defining the same class multiple times and avoid inconsistent state.

The default implementation of `ClassLoader.loadClass()` synchronizes on the lock returned by `getClassLoadingLock(name)`. For a non-parallel-capable loader, the lock is typically the loader itself; for a parallel-capable loader, the runtime can use per-class-name locks to allow loading different classes concurrently.

A custom loader can register parallel capability via `registerAsParallelCapable()` during class initialization of the loader class, provided required superclasses also support it. When doing so, code overriding `loadClass()` must use `getClassLoadingLock(name)` instead of creating global locks or synchronizing arbitrarily.

### 9.1. Avoiding deadlocks between loaders

Suppose loader A holds A's lock and requests a class from B, while simultaneously loader B holds B's lock and requests a class from A. If each loader holds its lock across the call into the other loader, the two threads can wait on each other indefinitely.

To reduce the risk:

- Prefer the standard `loadClass()` mechanism and override only what is necessary.
- Follow the rules for `getClassLoadingLock(name)`.
- Avoid invoking application callbacks or performing long-running work while holding the lock.
- Design delegation relationships without cycles like A → B → A.
- Test concurrent loading of classes with cross-dependencies.

## 10. Resource loading and `ServiceLoader`

Class loaders also provide resource lookup APIs such as:

```java
URL resource = loader.getResource("config/plugin.properties");
Enumeration<URL> all = loader.getResources("META-INF/services/com.example.spi.Codec");
```

Resource lookup is related to a loader but is not identical to defining classes. A loader can apply a separate policy for `getResource()` or `getResources()`. When designing child-first, decide the resource search order and how multiple resources with the same name are merged.

`ServiceLoader` defaults to the thread context class loader when calling `ServiceLoader.load(ServiceType.class)` without passing an explicit loader. You can specify a loader explicitly:

```java
ServiceLoader<Codec> codecs = ServiceLoader.load(
        Codec.class,
        pluginClassLoader
);
```

Ensure `Codec.class` is a shared API visible to plugin providers. If the host and plugin have two copies of `Codec` defined by two different loaders, a provider may be incompatible with the type expected by the host.

## 11. Class loader lifecycle and unloading

Classes are generally unloaded when their defining class loader becomes eligible for garbage collection and no live classes, objects, or references retain it according to runtime rules. The JVM does not provide a simple operation to “unload a class” while its loader and related references remain alive.

Reference sources that commonly retain a class loader unintentionally:

- Running threads whose context class loader points to the plugin loader.
- `ThreadLocal` values on threads holding plugin objects or classes.
- Static caches in classes defined by a parent loader holding plugin objects.
- Uncancelled listeners, callbacks, timers, or executors.
- JNI global references or native libraries holding objects/classes.
- Thread pools or frameworks holding plugin classes, method handles, or proxies.

When undeploying a plugin, stop threads owned by the plugin, cancel tasks, remove listeners, clean up ThreadLocals and caches, close the loader if supported by the API, and release references from the host. `URLClassLoader.close()` closes the JAR/file resources managed by the loader; it does not force immediate class unloading. Unloading still depends on the class loader becoming unreachable and an appropriate GC cycle occurring.

Class loader leaks can manifest as rising loaded class counts or Metaspace growth across repeated deploy/undeploy cycles. Combine class-loader statistics, heap dumps, and reference paths to find the objects retaining the loader.

## 12. Tools for observing delegation and class loading

### 12.1. Printing the defining loader of a class

```java
static void printLoader(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    System.out.println(type.getName() + " -> " + loader);

    for (ClassLoader current = loader;
         current != null;
         current = current.getParent()) {
        System.out.println("  parent chain: " + current);
    }
    System.out.println("  parent chain: bootstrap");
}
```

The loop prints the parent chain until `null`, which represents bootstrap in the API. Note that the loader of platform classes is often `null`, so you cannot call `getParent()` on the bootstrap loader itself.

### 12.2. Enabling class-loading logs

On HotSpot JDK 9 and later:

```bash
java -Xlog:class+load=info -jar service.jar
```

To also view class unloading:

```bash
java -Xlog:class+load=info,class+unload=info -jar service.jar
```

On older JDKs, you can use:

```bash
java -verbose:class -jar service.jar
```

Logs can show which classes are loaded and the source reported by the JVM. Syntax and detail levels vary by version; class loading logs can be very large, so enable them only within the necessary scope.

### 12.3. Using `jcmd`

With HotSpot, check which commands the process supports:

```bash
jcmd <pid> help
```

Some JDK releases support class loader statistics commands such as:

```bash
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
```

Command names and detail levels vary by version. Run `jcmd <pid> help` to confirm available commands on the running runtime. Statistics help inspect the loader tree, class counts, or related metadata; a heap dump may be needed to trace references retaining a loader.

### 12.4. JFR and heap dumps

Java Flight Recorder can emit class loading, class definition, class unloading events, or related stack traces depending on configuration and JDK version. JFR is useful for tracking when classes are loaded and which thread performed the operation.

Heap dumps are useful when you suspect a class loader is not being collected. In a heap analysis tool, locate instances of the custom loader, inspect the retained set, and trace reference paths from GC roots. Check threads, `ThreadLocal`, static caches, and executors in particular.

## 13. Lab exercise: comparing parent-first and child-first

The goal is to observe how the same binary name can resolve from different sources depending on loader policy.

### Step 1: Prepare two versions of a class

Create two directories containing a class with the same name `demo.version.VersionInfo`, but different implementations:

```java
package demo.version;

public class VersionInfo {
    public String value() {
        return "parent-version";
    }
}
```

```java
package demo.version;

public class VersionInfo {
    public String value() {
        return "plugin-version";
    }
}
```

Compile both copies into two separate directories. Put the parent copy on the application classpath and the plugin copy in a directory searchable by the custom loader.

### Step 2: Use a loader that only overrides `findClass()`

Extend `ClassLoader` with the system loader as parent, overriding `findClass()` to read the plugin copy. Call `loadClass("demo.version.VersionInfo")`.

Expected result: parent-first finds the class on the application classpath first; the child loader's `findClass()` is not invoked for this name. The returned value is `parent-version`.

### Step 3: Try selective child-first

Create a custom loader that checks the `demo.version` package first, while still delegating platform packages and shared host APIs. Load the same class name through the new loader.

Expected result: the child loader defines the plugin copy and returns `plugin-version`. Comparing the `Class` objects from both loaders, `typeFromParent == typeFromPlugin` is `false` even though `getName()` matches.

### Step 4: Observe type mismatch errors

Create a shared API interface defined by the parent, then have a plugin return an object whose interface has the same name but was redefined inside the child loader. Try casting that object to the parent's API.

The result may be `ClassCastException`. Fix the design by placing the exchanged API in the common parent loader while keeping the plugin's private implementation in the child loader.

### Step 5: Observe class loader lifecycle

Create and release a plugin loader repeatedly. After closing resources and clearing all references, observe class unloading via logs/JFR. If the loader remains retained, use a heap dump to find reference paths from GC roots.

Do not expect class unloading to happen immediately after calling `close()` or setting the loader variable to `null`; GC and class unloading are not guaranteed to occur instantaneously.

## 14. Process for choosing a loader policy

Before writing a custom class loader, answer these questions:

1. **Is dependency isolation actually needed?** If you only need to load classes from additional JARs, parent-first with `URLClassLoader` or standard loaders may suffice.
2. **Which APIs must be shared?** Place interfaces, DTOs, and host–plugin contracts in a common parent loader.
3. **Which packages may be child-first?** Explicitly specify an allowlist of plugin-private packages; default to parent-first for everything else.
4. **Which policy governs resource lookup?** Check `META-INF/services`, configuration files, logging providers, and identically named resources.
5. **Who owns the loader and resources?** Establish who closes URL/JAR resources, stops threads, cancels tasks, and releases references.
6. **Is module isolation needed?** If using JPMS, consider `ModuleLayer` rather than relying solely on class loaders.
7. **Have concurrent loading and unloading been tested?** Test parallel loading, repeated undeploys, and measure class counts/Metaspace.

## 15. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| The JVMS requires every class loader to be parent-first. | Parent delegation is the default/common policy; custom loaders may choose another policy. |
| Overriding `findClass()` makes a loader child-first. | No. Default `loadClass()` still asks the parent first before calling `findClass()`. |
| The loader that requested a class is also the loader that defined it. | Not necessarily; a parent may define and return the class to the child. |
| Two classes with the same name are always compatible. | Class identity also depends on the defining loader. |
| Child-first should be applied to all packages for complete isolation. | Host–plugin APIs and platform classes must be shared; full child-first easily causes type and linkage errors. |
| `resolveClass()` runs static initializers. | Resolution/linking differs from initialization; static initializers run upon an appropriate active use. |
| Closing `URLClassLoader` immediately unloads all classes. | `close()` closes resources; unloading depends on the loader becoming unreachable and GC running. |
| Class loaders only look up `.class` files. | Loaders also participate in resource lookup; resource lookup may follow a different policy from class lookup. |
| If a JAR is on the classpath, every loader sees that JAR. | Visibility depends on the loader, parent chain, module layer, and class lookup policy. |
| Child-first automatically solves dependency conflicts. | It can isolate some libraries but also introduces duplicate APIs, service issues, and linkage conflicts. |

## 16. Self-check

**Scenario 1:** A custom loader only overrides `findClass()` to read classes from a plugin directory. When `loadClass()` is called, the parent also has a class with the same name. Which copy is used?

**Hint:** The parent's copy is used because default `loadClass()` queries the parent before calling `findClass()`.

**Scenario 2:** A child loader requests `com.example.api.Plugin`, and the parent finds and returns the class. Which loader is the defining loader?

**Hint:** The parent is the defining loader; the child loader may be an initiating loader.

**Scenario 3:** Two plugin loaders each define `com.example.api.Message`. Why can the host not cast an object from plugin A to the `Message` type loaded by the host?

**Hint:** The two classes have the same binary name but different defining loaders, making them two distinct runtime types.

**Scenario 4:** Why does child-first need exceptions for shared API packages?

**Hint:** Host and plugin need the same class identity for exchanged interfaces/DTOs; duplicate loading can cause `ClassCastException` or linkage errors.

**Scenario 5:** After calling `URLClassLoader.close()`, plugin classes still show up in a heap dump. Is this necessarily a bug in `close()`?

**Hint:** No. `close()` closes resources; class unloading requires the loader to become unreachable and GC to reclaim it.

**Scenario 6:** A plugin loader can load a provider class, yet `ServiceLoader` fails to find the provider. What should you check?

**Hint:** Check the `META-INF/services` resource, the TCCL/loader passed to `ServiceLoader.load`, the `getResources()` policy, and the class identity of the service interface.

## Conclusion

Parent delegation ensures platform classes and shared APIs are loaded consistently: a loader checks already-loaded classes, asks parent/bootstrap first, and only searches itself afterward. When dependency isolation is needed, custom loaders can choose child-first or per-package delegation, but must preserve class identity for shared APIs and properly handle resources, synchronization, and loader lifecycles. Understanding `loadClass`, `findClass`, `defineClass`, defining loaders, and initiating loaders enables you to design controlled plugin systems and diagnose type and linkage errors when multiple loaders participate in an application.
