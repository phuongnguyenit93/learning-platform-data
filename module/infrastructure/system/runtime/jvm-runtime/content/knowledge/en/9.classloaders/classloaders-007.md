# Custom class loaders, plugins, and library version isolation

A Java application may need to load plugins after the host has started, run multiple plugins simultaneously, or allow each plugin to use its own library version. Custom class loaders are the foundational mechanism for organizing those independent class namespaces. However, a plugin design operates reliably only when it clearly defines **which types are shared**, **which types are isolated**, **which loader defines them**, and **when a loader is released**.

The JVM identifies a normal class by its binary name together with its defining class loader. Therefore, two classes with the same name defined by two loaders are two different runtime types. This allows plugin A and plugin B to use different versions of a library with identical class names, while also meaning objects of those two versions cannot automatically be passed across as the same type. This lesson presents how to establish those boundaries, use `URLClassLoader` and `ServiceLoader`, handle resources and the context class loader, manage plugin lifecycles, and prevent class loader leaks.

## 1. Why are custom class loaders needed?

### 1.1 Loading classes by namespace

A class loader locates bytecode and asks the JVM to define the class. A loader typically manages its own namespace. If loader A and loader B both define `com.acme.Plugin`, the JVM creates two distinct `Class` objects:

```java
Class<?> a = loaderA.loadClass("com.acme.Plugin");
Class<?> b = loaderB.loadClass("com.acme.Plugin");

System.out.println(a.getName().equals(b.getName())); // true
System.out.println(a == b);                          // false if defined separately by two loaders
System.out.println(a.getClassLoader());
System.out.println(b.getClassLoader());
```

This is the basis for plugin isolation. Two plugins can load different versions of a library without colliding in each other's namespaces, provided internal library types are not exchanged across plugin boundaries.

### 1.2 Practical use cases

- **Plugin runtimes:** a host loads implementations from JARs after startup, invokes lifecycle methods, and can stop individual plugins.
- **Multiple dependency versions:** plugin A requires `codec` library version 1, while plugin B requires version 2.
- **Hot reload:** updating an implementation with a new class loader, then releasing the old loader once no references remain.
- **Application servers:** each deployed application can have its own loader to isolate its classpath and lifecycle.
- **Tools and frameworks:** containers, scripting engines, test runners, or proxy frameworks can load classes from custom sources and policies.

Class loaders solve locating and defining classes. They do not design the plugin API, stop threads, close resources, or ensure safety for untrusted code. Those aspects must be designed separately.

## 2. Loader architecture for host and plugins

### 2.1 Sharing APIs, isolating implementations

A common architecture has a parent loader containing the host's shared API and separate child loaders for each plugin:

```mermaid
flowchart TD
    B[Bootstrap / Platform loaders]
    H[Host application loader\nShared Plugin API and DTOs]
    A[Plugin loader A\nImplementation A + private dependencies]
    C[Plugin loader B\nImplementation B + private dependencies]
    B --> H
    H --> A
    H --> C
```

Types crossing the host/plugin boundary must share a single common definition, usually placed in the parent loader:

- Interfaces implemented by plugins.
- DTOs or data types passed into plugins by the host and returned back.
- Shared callbacks, exceptions, and contracts.
- Platform APIs or libraries that both host and plugins must see identically.

Implementations and dependencies used strictly inside a plugin can belong to the child loader. For example, plugin A can use an older version of `com.vendor.codec.Parser` and plugin B can use a newer version of the same name, while both plugins exchange only `byte[]`, `String`, or host DTOs.

### 2.2 Defining a plugin API

Example API in a module/JAR shared by the host:

```java
package com.acme.spi;

public interface Plugin {
    String name();
    void start(PluginContext context) throws Exception;
    void stop() throws Exception;
}
```

`PluginContext` should also belong to the shared API. It can provide a logger, configuration, host services, and agreed-upon data types. Do not allow public interface methods to return a type that exists only in a plugin's private dependency.

For example, avoid designing an API like this if `VendorSession` may differ in version across plugins:

```java
// Avoid exposing private dependency types across the host/plugin API.
VendorSession openSession();
```

Instead, wrap internal types inside the implementation and return a host-shared interface/DTO:

```java
public interface PluginSession extends AutoCloseable {
    byte[] exchange(byte[] request) throws Exception;
    @Override
    void close() throws Exception;
}
```

### 2.3 Why can we not rely on class names alone?

If the host passes an instance of `com.acme.api.Message` defined by loader A to a plugin expecting `com.acme.api.Message` defined by loader B, a cast can fail even though the printed names match. Loading constraints can also cause linking to fail if two loaders must see the same type in a descriptor yet define two separate copies.

Runtime packages also depend on the defining loader. Two classes with the same package name defined by different loaders do not belong to the same runtime package; therefore, package-private access cannot be relied upon to share members between them.

## 3. Parent-first and child-first delegation

### 3.1 Default parent-first

`ClassLoader.loadClass` in its default implementation typically:

1. Checks whether the current loader has already loaded the class.
2. Attempts to load via the parent (or bootstrap loader if the parent is `null`).
3. If the parent does not find it, calls `findClass` on the current loader.
4. Resolves the class if requested by the caller.

Parent-first allows the host and plugins to share a single API definition. `URLClassLoader` uses this delegation mechanism by default as well.

If the host already has a newer version of `com.vendor.codec.Parser` on its classpath, a plugin using a parent-first `URLClassLoader` may receive the host's class instead of the older copy placed in the plugin directory. This is intentional delegation behavior, though it can cause `NoSuchMethodError` if the plugin was compiled against a different API.

### 3.2 Selective child-first

Child-first prioritizes searching for classes in the plugin's own scope first before asking the parent. This helps isolate private dependencies, but should not be applied to shared APIs or platform classes.

A common policy:

| Namespace | Typical policy |
|---|---|
| `java.*` and platform APIs | Parent/bootstrap-first |
| Host SPI and DTO packages, e.g., `com.acme.spi.*` | Parent-first |
| Plugin implementations | Child-first or searched only in the plugin loader |
| Private dependencies not exposed via API | Child-first when version isolation is needed |
| Shared libraries requiring compatibility | Parent-first using the host-controlled version |

Package matching must follow exact boundaries. For example, `com.acme.spi.` is an explicit prefix; checking `startsWith("com.acme.spi")` could unintentionally match `com.acme.spihelper`.

### 3.3 Example child-first loader with a parent-first package list

`URLClassLoader` already provides `findClass` to locate classes across URLs. You can extend it and reverse delegation order only for permitted namespaces:

```java
import java.net.URL;
import java.net.URLClassLoader;

public final class PluginClassLoader extends URLClassLoader {
    public PluginClassLoader(URL[] pluginJars, ClassLoader parent) {
        super(pluginJars, parent);
    }

    @Override
    protected Class<?> loadClass(String name, boolean resolve)
            throws ClassNotFoundException {
        synchronized (getClassLoadingLock(name)) {
            Class<?> type = findLoadedClass(name);

            if (type == null) {
                if (isParentFirst(name)) {
                    type = loadFromParent(name);
                } else {
                    try {
                        type = findClass(name); // Prefer plugin JARs.
                    } catch (ClassNotFoundException notInPlugin) {
                        type = loadFromParent(name);
                    }
                }
            }

            if (resolve) {
                resolveClass(type);
            }
            return type;
        }
    }

    private boolean isParentFirst(String name) {
        return name.startsWith("java.")
            || name.startsWith("com.acme.spi.");
    }

    private Class<?> loadFromParent(String name)
            throws ClassNotFoundException {
        ClassLoader parent = getParent();
        return parent != null
            ? parent.loadClass(name)
            : Class.forName(name, false, null); // Bootstrap loader.
    }
}
```

This is a policy-illustration pattern; adjust the package list and resource handling to match your real application structure. `getClassLoadingLock(name)` synchronizes per class name; `findLoadedClass` avoids redefining already-loaded classes; `findClass` searches the plugin's URLs; `loadFromParent` ensures shared namespaces come from the parent. If the parent lacks a class belonging to a parent-first namespace, the example above throws `ClassNotFoundException` rather than silently defining a duplicate copy from the plugin.

Do not implement child-first by omitting synchronization or omitting `findLoadedClass`. Doing so can cause duplicate definitions, race conditions, or hard-to-reproduce linkage errors. Complex loaders must also handle packages, sealing, signers, resources, and module rules.

### 3.4 Not every dependency needs child-first

Child-first increases the chance a plugin uses its own JARs, but it can also create two copies of a library the host expects to share. If types from that library appear in callbacks, exceptions, proxies, or exchanged DTOs, the copies may be incompatible.

Start with parent-first and switch only specific dependency namespaces to child-first when there is a clear versioning need. The list of shared packages should be managed as part of the plugin contract.

## 4. Loading plugins from JARs with URLClassLoader

### 4.1 URLClassLoader

`URLClassLoader` can load classes and resources from directories or JARs specified by URLs. It is a straightforward choice for classpath-based plugins:

```java
URL[] urls = {
    pluginDirectory.resolve("plugin.jar").toUri().toURL(),
    pluginDirectory.resolve("lib/codec.jar").toUri().toURL()
};

URLClassLoader loader = new URLClassLoader(
    urls,
    Plugin.class.getClassLoader()
);
```

The loader's parent is the loader that defined the `Plugin` API. Thanks to parent delegation, the plugin sees the exact same `Plugin.class` as the host. Classes/resources absent from the parent can be found in the plugin URLs.

Do not bundle a copy of the JAR containing `com.acme.spi.Plugin` inside the plugin if the API is already provided by the host. Parent-first typically selects the host copy, yet removing duplicates from the artifact prevents confusion when changing loader policies or debugging dependencies.

`URLClassLoader` remains usable in modern JDKs, although many newer modular systems opt for `ModuleLayer` or custom plugin mechanisms. For JARs opened by the loader, call `close()` once the plugin has stopped to close the JAR/URL resources managed by the loader.

### 4.2 Registering plugins with ServiceLoader

A common way to discover implementations is Java SPI with `ServiceLoader`.

Shared API:

```java
package com.acme.spi;

public interface Plugin {
    String name();
    void start(PluginContext context) throws Exception;
    void stop() throws Exception;
}
```

In the plugin JAR, create the resource file:

```text
META-INF/services/com.acme.spi.Plugin
```

The file contains binary names of providers, one implementation per line, for example:

```text
com.vendor.analytics.AnalyticsPlugin
```

The host discovers providers using the plugin loader:

```java
ServiceLoader<Plugin> discovered =
    ServiceLoader.load(Plugin.class, pluginLoader);

for (Plugin plugin : discovered) {
    System.out.println("Found: " + plugin.name());
    plugin.start(context);
}
```

`Plugin.class` must come from the host's shared loader. The provider is loaded by `pluginLoader`, yet the provider type must still implement the exact `Plugin` definition visible to the host.

`ServiceLoader` usually discovers providers lazily during iteration. Therefore, if you want to close the loader after initialization, iterate and retain the list of providers within the plugin lifecycle scope, then stop them before closing the loader. Do not allow iterators or `ServiceLoader` to be used after the loader has been closed.

### 4.3 Module layers with JPMS

For applications using the Java Platform Module System, plugins can be packaged as named modules and loaded into a `ModuleLayer`. A module layer manages the module graph, readability, exports, and service binding. APIs such as `ModuleLayer.defineModulesWithOneLoader` or `defineModulesWithManyLoaders` let you choose how modules map to class loaders; `ServiceLoader.load(layer, Plugin.class)` discovers providers in the layer.

Module layers and class loaders address related but distinct concerns: module layers describe module relationships, whereas class loaders define classes. Creating a layer does not automatically create a security sandbox, nor does it automatically solve plugin lifecycle management.

## 5. Isolating library versions

### 5.1 Example: two plugins requiring two versions

Suppose the host has two plugins:

| Component | Internal dependency |
|---|---|
| Plugin A | `com.vendor.codec` version 1.x |
| Plugin B | `com.vendor.codec` version 2.x |
| Host | Depends only on the shared plugin API, not internal codec types |

Each plugin is loaded by a separate loader. Plugins A and B can both load the name `com.vendor.codec.Parser`, yet A's `Parser` and B's `Parser` are two distinct runtime types.

For isolation to work:

- Private dependency JARs reside in the URL scope of the respective loader.
- The host does not place that dependency on the parent classpath if a plugin needs its own version under parent-first.
- If the host must carry a different version, the plugin loader needs selective child-first for the dependency package.
- Private dependency types must not appear in API signatures exchanged between host and plugin.

### 5.2 Keeping internal types inside the plugin

Example of a plugin creating its own parser and converting results into a shared DTO:

```java
public final class AnalyticsPlugin implements Plugin {
    private VendorParser parser;

    @Override
    public void start(PluginContext context) {
        parser = new VendorParser(); // Type belongs strictly to the plugin.
    }

    public PluginResult analyze(byte[] input) {
        VendorRecord record = parser.parse(input);
        return new PluginResult(record.toSummary());
    }
}
```

In this example, `VendorParser` and `VendorRecord` do not cross the loader boundary. Only `byte[]` and `PluginResult` from the shared API are exchanged.

### 5.3 Errors when dependency versions mismatch

| Error | Common meaning |
|---|---|
| `NoSuchMethodError` | Bytecode was compiled against a method missing from the loaded class version. |
| `NoSuchFieldError` | A field with the expected name/descriptor does not exist at runtime. |
| `IncompatibleClassChangeError` | A member or class/interface relationship changed in a binary-incompatible way. |
| `ClassCastException` | Two sides use two different type definitions, usually due to different loaders. |
| `LinkageError: loader constraint violation` | The JVM requires two loaders to see the same type across a linkage boundary, yet they define different copies. |
| `ServiceConfigurationError` | An SPI provider cannot be loaded, instantiated, or does not match the service API. |

When an error occurs, identify the actual class loader and JAR source of the class. Having the same library or package name is not enough to prove the expected version is in use.

## 6. Resources and the context class loader

### 6.1 Resources also have namespaces and search orders

Plugins often contain resources such as:

- `plugin.properties` or YAML configuration files.
- Templates, schemas, and default data files.
- `META-INF/services/...` for SPI.
- Resources for logging, serializers, or frameworks.

`ClassLoader.getResource(name)` and `getResources(name)` follow the loader's search policy. By default, `getResource` usually asks the parent first before searching locally. If class loading is configured as child-first while resources remain parent-first, a plugin may load classes from its own JAR yet mistakenly read an identically named resource from the host.

For service descriptors, `getResources` may need to return multiple resources from multiple JARs. When customizing resource lookup, do not accidentally drop other provider descriptors; resource ordering and merging are part of the plugin contract.

### 6.2 Thread context class loader (TCCL)

Some libraries do not directly know the loader of the calling class. They use the **thread context class loader** to discover providers, drivers, or resources according to application context. API to get/set TCCL:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    plugin.start(context);
} finally {
    thread.setContextClassLoader(previous);
}
```

Always restore TCCL in `finally`. If a long-lived thread pool thread retains a TCCL pointing to the plugin loader after the plugin stops, that thread can keep the loader and all of the plugin's class metadata alive longer than expected.

### 6.3 Worker threads and inherited TCCL

New threads typically inherit the context class loader from the thread that created them. If a plugin spawns a worker while TCCL points to the plugin loader, the worker can continue retaining that loader. When stopping a plugin, request workers to terminate, restore/set an appropriate TCCL, and inspect thread dumps to confirm no plugin threads remain alive.

## 7. Resources, packages, and metadata when defining classes

### 7.1 Packages belong to the defining loader

A runtime package is identified by both package name and defining class loader. Therefore, two classes both declaring `package com.acme.internal` yet defined by two different loaders do not belong to the same runtime package. Package-private access between them is not guaranteed.

When building custom loaders, avoid splitting an internal package across multiple loaders if the design relies on package-private access. Keep classes needing package-private access under the same defining loader.

### 7.2 Package sealing and signers

A JAR can declare package sealing to require classes in a package to originate from the same code source under `URLClassLoader` rules. Signed JARs also carry signer information verified by the JVM when defining classes. If a plugin merges different JARs containing the same package, package sealing or signer mismatches can cause class definition to fail.

For plugin loaders, decide clearly which packages belong to the plugin, which are shared, and which JAR sources may supply classes for each package. Avoid placing classes of the same package in multiple loaders when consistent package access or sealing is required.

### 7.3 CodeSource and ProtectionDomain

When defining a class, a loader can attach `CodeSource` and `ProtectionDomain` metadata indicating the bytecode source and related attributes. This is helpful for diagnosing JAR origins, though it does not turn a class loader into a reliable security boundary for untrusted code.

## 8. Plugin lifecycle and class loader unloading

### 8.1 Closing URLClassLoader does not mean unloading classes

`URLClassLoader.close()` closes the JAR/URL resources opened by the loader and prevents opening certain new resources through it. This call does **not** automatically remove defined classes from the JVM and does not guarantee class metadata is reclaimed immediately.

Class unloading can occur when the class loader becomes eligible for garbage collection, typically when the loader and the classes it defined are no longer reachable from live roots. The exact reclamation timing is decided by the JVM/GC.

### 8.2 Plugin shutdown workflow

A controlled lifecycle generally follows this sequence:

1. Stop accepting new requests or tasks for the plugin.
2. Call `stop()` so the plugin completes in-flight work within a time limit.
3. Shut down executors/schedulers created by the plugin; wait for tasks to finish, then interrupt remaining tasks if needed.
4. Close sockets, files, database connections, native resources, and other plugin-owned resources.
5. Unregister listeners, callbacks, MBeans, JDBC drivers, or registry entries registered by the plugin.
6. Clear references in caches, static registries, thread locals, proxies, and host service containers.
7. Restore TCCL on host threads; verify plugin threads have terminated.
8. Call `URLClassLoader.close()`.
9. Drop all remaining references to provider instances, `Class`, `Method`, `MethodHandle`, reflection metadata, and the loader.

```mermaid
flowchart TD
    A[Plugin active] --> B[Stop accepting new work]
    B --> C[Call Plugin.stop]
    C --> D[Shut down threads and executors]
    D --> E[Close resources, unregister listeners]
    E --> F[Clear caches and references]
    F --> G[Restore TCCL]
    G --> H[Close URLClassLoader]
    H --> I[Loader no longer reachable]
    I --> J[GC can unload class metadata]
```

If you skip stopping threads or clearing references, the loader can remain reachable and fail to unload even after calling `close()`.

### 8.3 Sources of class loader leaks

Common sources retaining a plugin loader:

- Long-lived threads or executors whose TCCL points to the plugin loader.
- `ThreadLocal` values on shared threads holding objects defined by the plugin.
- Host static caches or registries holding plugin `Class`, instances, or callbacks.
- Unregistered listeners, timers, shutdown hooks, or MBeans.
- JDBC drivers, logging plugins, serializers, or framework registries holding implementations.
- Proxies, lambdas, `MethodHandle`s, or reflection objects cached on the host side.
- Threads spawned by the plugin that never stopped; thread stack frames or contexts still reference plugin classes.

Consequences can include Metaspace growth on every reload, rising class loader counts, and eventually `OutOfMemoryError: Metaspace`.

### 8.4 Checking unloadability

On HotSpot, you can use these tools:

```bash
java -Xlog:class+load=info,class+unload=info -jar host.jar
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_histogram
```

The `class+unload` log confirms classes are unloaded; `VM.classloader_stats` shows loaders and managed metadata; the histogram highlights which object types remain heavily retained. Depending on JDK version, command names and detail levels may vary. If a loader is not reclaimed, trace reference chains in a heap dump and check thread dumps/TCCL.

## 9. Class loaders are not a security sandbox

Class loaders can isolate namespaces, dependency versions, and class-loading resources. They are not a strong enough security boundary to run untrusted plugins inside the same process. A plugin can access resources and APIs permitted to the process, spawn threads, invoke native code, or exhaust CPU/memory.

If you must run untrusted third-party code, consider separate processes or containers with OS privileges, CPU/memory limits, filesystem/network policies, and controlled IPC. Class loaders remain valuable for structuring plugins within a process, but they do not replace OS-level isolation.

## 10. Design and diagnostic checklist

### 10.1 Before deploying plugins

- Identify which APIs/DTOs must be shared and place them in the parent/shared loader.
- List private dependency packages requiring version isolation.
- Choose parent-first by default; apply child-first only to controlled namespaces.
- Never allow internal dependency types to appear in public method descriptors of the plugin API.
- Define resource lookup rules and how `META-INF/services` are merged.
- Establish ownership of plugin threads, executors, TCCL, listeners, caches, and resources.
- Design `start`/`stop` to be callable in a clear lifecycle with timeouts.

### 10.2 When encountering errors

| Symptom | First thing to check |
|---|---|
| `ClassCastException` despite identical class names | Compare `getClassLoader()` of both types. |
| `NoSuchMethodError` or `NoSuchFieldError` | Identify the actual JAR and class version loaded. |
| `LinkageError: loader constraint violation` | Compare loaders of types in method/field descriptors. |
| Plugin cannot find provider | Check `META-INF/services`, loader passed to `ServiceLoader`, and resource lookup. |
| Plugin reads wrong config file | Check `getResource`/`getResources` order and identically named resources in parent. |
| Metaspace grows after reload | Check threads, TCCL, `ThreadLocal`, static caches, listeners, and registries. |
| Package-private access error | Verify classes belong to the same runtime package and defining loader. |

### 10.3 Class diagnostic snippet

```java
static void describe(Class<?> type) {
    var source = type.getProtectionDomain().getCodeSource();
    System.out.println("class  = " + type.getName());
    System.out.println("loader = " + type.getClassLoader());
    System.out.println("module = " + type.getModule());
    System.out.println("source = " + (source == null ? null : source.getLocation()));
}
```

Call this method on the plugin interface, implementation, DTOs, and suspected duplicate dependency types. Comparing class name, defining loader, module, and code source reveals whether the JVM is using the expected artifact and namespace.

## 11. Points to remember

- Custom class loaders allow loading classes from separate sources and namespaces; class identity depends on binary name plus defining loader.
- Stable plugin architectures typically share APIs/DTOs in a parent loader and isolate implementations/dependencies in child loaders.
- Parent-first is the safe default for shared types. Child-first should be applied selectively only to internal dependencies needing separate versions.
- `URLClassLoader` loads classes/resources from URLs; `ServiceLoader` can discover providers via a specified loader.
- Classes and resources can have different delegation orders. Inspect both `getResource` and `getResources`, especially for `META-INF/services`.
- TCCL helps libraries discover classes/resources by context; always restore TCCL and stop workers to avoid retaining loaders.
- A runtime package includes package name and defining loader; matching package strings do not mean the same runtime package.
- `URLClassLoader.close()` closes JAR resources but does not itself unload classes. GC can reclaim class metadata only when the loader is no longer reachable.
- Threads, `ThreadLocal`, caches, listeners, registries, and reflection objects are common sources of class loader leaks.
- Class loader isolation is not a security sandbox for untrusted code; use processes/containers when security boundaries are required.
- Combine class loading/unloading logs, `jcmd VM.classloader_stats`, thread dumps, and heap dumps to verify plugins load and release cleanly across their lifecycle.

When designing plugins, establish type boundaries upfront: which APIs host and plugin share, which dependencies belong strictly to the plugin, and which resources must come from which loader. Then manage the lifecycle end-to-end — stop work, close resources, clear references, and release the loader — to achieve both library version isolation and avoid retaining unnecessary class metadata in the JVM.
