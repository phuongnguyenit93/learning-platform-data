# How Class Loaders Determine the Lifecycle of Metadata

**Module:** JAVA_VERSION_JAVA16  
**Chapter:** Elastic Metaspace  
**Applies to:** Java 16 and later; the class loading, class unloading, and Metaspace management model continues to apply in modern JDKs.

Every Java class is defined by a class loader. A class loader not only determines where the JVM finds bytecode; it is also tied to the class's identity and the lifecycle of the metadata the JVM creates when loading the class.

Since Java 8, class metadata has been stored in native memory called **Metaspace** instead of PermGen. Java 16 further improved how this memory region is managed via JEP 387 — Elastic Metaspace. When a class loader is no longer referenced and becomes eligible for reclamation, the JVM can unload the classes defined by that loader; the corresponding metadata is returned to the Metaspace manager. Freed regions can be reused or uncommitted to return memory to the operating system.

Therefore, to understand why Metaspace grows or shrinks, you must first understand the class loader lifecycle:

```text
Create class loader
      |
      v
Load / link / initialize classes
      |
      v
Metadata allocated in Metaspace
      |
      v
Application and frameworks hold references to loader/classes/objects
      |
      v
References to the loader are released
      |
      v
Loader becomes eligible for garbage collector reclamation
      |
      v
Classes defined by the loader are unloaded
      |
      v
Metadata returns to the Metaspace manager
      |
      v
Memory region can be reused or uncommitted
```

## 1. Where Does Class Metadata Reside?

The JVM needs to store information to execute a class: class structure, method information, runtime constant pool, metadata for linking, and other internal data. On HotSpot, this metadata is managed in Metaspace, a native memory region.

Distinguish the components:

| Component | General Location | Role |
| --- | --- | --- |
| Class metadata | Native memory — Metaspace | Describes the class and runtime data serving the JVM |
| `Class<?>` object (class mirror) | Java heap | Represents the class in the Java API |
| Class instance | Java heap | Application object data |
| `ClassLoader` object | Java heap | Represents the loader and can be referenced by the application |
| Stack frame, local variable | Thread stack | Method execution state |

Do not assume that all data related to a class resides in Metaspace. For instance, `Class<?>` objects, instances, and much application data still live on the heap; Metaspace holds the JVM's native metadata.

## 2. How Does a Class Loader Tie Metadata to a Lifecycle?

When a class loader defines a class, the JVM creates metadata associated with that **defining class loader**. The defining loader is part of the type identity at runtime: two classes with the same fully qualified name defined by two different loaders are still two distinct types.

Example:

```java
Class<?> first = Class.forName(
    "com.acme.plugin.Message",
    true,
    pluginLoaderA
);

Class<?> second = Class.forName(
    "com.acme.plugin.Message",
    true,
    pluginLoaderB
);

System.out.println(first.getName().equals(second.getName())); // true
System.out.println(first == second);                          // false
```

If two loaders each actually define `com.acme.plugin.Message`, the JVM treats them as two separate types. They have separate metadata and class state, and the lifecycle of each group of classes is tied to its corresponding defining loader.

Note: parent delegation may cause a child loader to ask its parent to load a class. In that case, the defining loader is the parent; the class does not belong to the child loader's unload lifecycle.

## 3. Conditions for a Class to Be Unloaded

By JVM rules, a class can only be unloaded when its defining class loader can be reclaimed by the garbage collector. This means:

- There are no strong reference paths from GC roots to the class loader.
- No objects, classes, threads, caches, or application structures keep the loader alive.
- The collector/runtime executes a cycle that performs class unloading.

The loader becoming unreachable only makes it **eligible** for reclamation. Classes are not unloaded at the exact instant the last reference disappears. Actual timing depends on GC activity and collector configuration.

Classes defined by the bootstrap loader typically share the JVM's lifetime and are not a group of application classes that can be unloaded by dropping a custom loader.

There is no standard Java API to request unloading an individual class. The JVM manages class unloading by defining loader; the application must manage the loader's lifecycle and references to it.

## 4. Creating and Ending a Plugin Lifecycle

A plugin application can create a dedicated loader per plugin. Interfaces shared between the application and plugins should be loaded by a parent loader so both sides see the same API type:

```java
public interface Plugin {
    void start() throws Exception;
    void stop() throws Exception;
}
```

Example managing a plugin with `URLClassLoader`:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

static void runPlugin(Path pluginJar) throws Exception {
    ClassLoader previous =
        Thread.currentThread().getContextClassLoader();

    URL[] urls = { pluginJar.toUri().toURL() };
    URLClassLoader pluginLoader = new URLClassLoader(
        urls,
        Plugin.class.getClassLoader()
    );

    try {
        Thread.currentThread().setContextClassLoader(pluginLoader);

        Class<?> pluginType = Class.forName(
            "com.acme.plugin.WeatherPlugin",
            true,
            pluginLoader
        );

        Plugin plugin =
            (Plugin) pluginType.getDeclaredConstructor().newInstance();

        try {
            plugin.start();
            // The application uses the plugin for the designated duration.
        } finally {
            plugin.stop();
        }
    } finally {
        Thread.currentThread().setContextClassLoader(previous);
        pluginLoader.close();
    }
}
```

When the method exits, local variables are no longer held by an active stack frame. This example illustrates closing resources and restoring the context class loader; a real application must also stop threads, executors, and listeners, and unregister callbacks created by the plugin.

Closing a `URLClassLoader` does not guarantee immediate class unloading. If a cache, thread, or object elsewhere still references the loader or classes it defined, the loader stays alive.

## 5. close() Does Not Mean Class Unloading

`URLClassLoader.close()` is intended for resource management:

- Closes JARs/files opened by the loader.
- Prevents the loader from loading new classes or resources from its URLs after closing.
- Does not delete already-defined classes.
- Does not force the garbage collector to reclaim the loader.

Already-loaded classes can still be used while the loader remains referenced. Metadata must remain present for the JVM to execute methods of those classes.

Distinguish three operations:

| Operation | Effect |
| --- | --- |
| `URLClassLoader.close()` | Releases I/O resources opened by the loader and stops loading new items from URLs |
| Releasing all references to the loader | Allows the loader to become unreachable |
| Garbage collection with class unloading | Reclaims the loader and unloads classes when eligible |

Do not use `close()` as a metric confirming Metaspace has decreased. You need to observe class unloading and class loader statistics after the system runs through appropriate cycles.

## 6. References That Commonly Prevent a Class Loader from Being Reclaimed

Class loader leaks usually occur when a component with a longer lifecycle than the plugin holds a reference to an object or class of the plugin.

| Reference Holder | Example | How to Handle When Stopping the Plugin |
| --- | --- | --- |
| Static cache in parent/application loader | Map storing `Class<?>`, `Method`, plugin object | Remove entries registered by the plugin |
| Thread running plugin code | Thread created by the plugin that never terminates | Stop the thread in a controlled manner and wait for termination |
| Thread context class loader | Worker thread holds TCCL pointing to plugin loader | Restore TCCL or terminate worker thread |
| `ThreadLocal` | Shared thread pool holds plugin object in ThreadLocal | Call `remove()` on the right thread or terminate the thread |
| Listener/callback registry | Event bus or scheduler holds plugin lambda/listener | Unregister before dropping the loader |
| Reflection/method-handle cache | Global cache holds `Class`, `Method`, `MethodHandle` | Clear cache entries tied to the plugin |
| JNI/native global reference | Native code holds reference to a Java object | Release the global reference per the native contract |
| Active stack frame | Plugin method is still running on a thread | Wait for the task to finish and the thread to exit plugin code |

Pay special attention to shared thread pools. A worker thread can live long after the plugin stops; if the worker's TCCL or ThreadLocal still holds the class loader, metadata cannot be reclaimed.

## 7. Parent Loader and Child Loader: Reference Direction Matters

Normally, a child class loader holds a reference to its parent loader to perform delegation. That does not automatically mean the parent loader holds references to all child loaders.

However, an application can inadvertently create a reverse reference:

```text
Parent/application loader
       |
       | static registry / cache
       v
Plugin object or Class<?>
       |
       v
Child/plugin loader
```

When the parent loader holds a plugin object or `Class<?>`, the child loader remains reachable. A registry in the application loader can therefore prevent a plugin from unloading even if the application has called `URLClassLoader.close()`.

Registry design should support unregistering by plugin identity and avoid keeping plugin classes/objects longer than the plugin lifecycle. Using `WeakReference` is not a substitute for proper shutdown procedures; weak references also do not resolve running threads or native references.

## 8. Modules Do Not Replace Defining Class Loaders

JPMS modules and class loaders are two different concepts:

- A module defines dependency boundaries, readability, exports, and opens.
- A class loader defines classes and associates them with a runtime type namespace.
- Multiple modules can be defined within the same class loader.
- A new module layer does not mean every class in the layer has a separate class loader; how the layer is created determines which loaders are used.

Therefore, you cannot infer that metadata will unload merely because a `ModuleLayer` or a module is no longer used by business logic. You must examine the defining loaders of the classes in the layer and all references to those loaders.

## 9. How Does Elastic Metaspace Improve Memory Reclamation?

JEP 387 introduced Elastic Metaspace in Java 16 to make allocating and reclaiming Metaspace native memory more flexible. The main goal is to reduce footprint and return unneeded memory regions to the operating system more efficiently.

At a high level:

1. The class loader defines classes, and the JVM allocates metadata in Metaspace.
2. When the loader is reclaimed and class unloading occurs, the corresponding metadata blocks become free space in the Metaspace manager.
3. The manager can reuse free space for new class metadata.
4. Committed portions that do not need to be retained can be uncommitted and returned to the operating system according to memory management policies.

Crucial point: **class unloading and uncommitting are two separate steps**. Unloading classes logically frees metadata; Elastic Metaspace manages free chunks and decides when unneeded native memory pages can be returned.

Do not expect process RSS to drop immediately after every unload. The JVM may retain part of the committed region for reuse, or the operating system may update resident memory figures at different times. Freed Metaspace can be useful for subsequent class loading without requesting additional native memory.

## 10. Distinguishing used, committed, and reserved

When reading Metaspace metrics, understand these concepts:

| Concept | General Meaning |
| --- | --- |
| Used | Memory currently containing allocated metadata |
| Committed | Native memory the JVM has committed so it can be used |
| Reserved | Address space reserved for memory region management purposes |

These numbers are not synonymous. `Used` decreases after class unloading, but `Committed` may stay unchanged for a while because the JVM wants to reuse the memory. `Reserved` is likewise not the amount of physical RAM being consumed.

When evaluating Elastic Metaspace, observe trends across multiple plugin load/unload or redeploy cycles rather than concluding from a single snapshot.

## 11. Example of a Class Loader Leak in a Plugin Application

Suppose an application has a global registry:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class PluginRegistry {
    static final Map<String, Object> INSTANCES =
        new ConcurrentHashMap<>();

    static void register(String id, Object plugin) {
        INSTANCES.put(id, plugin);
    }

    static void unregister(String id) {
        INSTANCES.remove(id);
    }
}
```

If a plugin registers an instance, and on shutdown only closes the URLClassLoader without calling `unregister`, the registry still holds the instance. The instance has a class defined by the plugin loader; consequently, the loader and the metadata of the plugin classes remain reachable.

The shutdown procedure must remove the registry entry before dropping the loader:

```java
static void stopPlugin(String id, Plugin plugin) throws Exception {
    try {
        plugin.stop();
    } finally {
        PluginRegistry.unregister(id);
    }
}
```

This is only part of the procedure. Worker threads, schedulers, callbacks, TCCL, and related caches must also be stopped/cleaned up. If there are multiple resource types, close them in order so the plugin cannot enqueue new work during shutdown.

## 12. Checking Class Unloading and Metaspace

When suspecting a class loader leak, measure before and after load/unload cycles under the same workload.

### Logging Class Load/Unload

Unified logging is the current way to observe events:

```sh
java -Xlog:class+load=info,class+unload=info -jar application.jar
```

Class unload logs help confirm whether the JVM unloads classes. Not seeing logs immediately after closing a loader does not prove a leak; the loader may not yet be unreachable or a GC cycle handling class unloading may not have occurred yet.

### Viewing Class Loader Statistics

For a running process:

```sh
jcmd <pid> VM.classloader_stats
```

This command provides statistics per class loader and metadata-related data. Compare loader count, class count, and Metaspace size across plugin deployments to spot abnormal upward trends.

### Viewing Native Memory

If detailed native memory analysis is needed, enable Native Memory Tracking at JVM startup:

```sh
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Then retrieve the summary:

```sh
jcmd <pid> VM.native_memory summary
```

Native Memory Tracking has overhead and must be enabled at JVM startup. NMT figures help inspect the Class/Metaspace category at the native memory level; combine them with class loader stats and unload logs to identify the cause.

## 13. When Is Metaspace Growth Normal?

Metaspace growth does not automatically mean a memory leak. Normal cases:

- The application just loaded many classes for the first time.
- Frameworks generate dynamic proxies or classes during startup.
- Multiple plugins are running concurrently by design.
- The JVM retains committed regions for reuse after classes unload.

Signs worth investigating:

- The number of class loaders grows after each redeploy without dropping or stabilizing back down.
- The number of classes defined by application/plugin loaders grows without bound.
- Class unloading does not occur even though a loader is supposedly stopped and no longer used.
- Metaspace `Used` climbs steadily across cycles with the same load without returning to a stable range.
- `OutOfMemoryError: Metaspace` occurs as the application continues loading classes.

When investigating, inspect the reference path to the loader in a heap dump or profiler. Metaspace statistics reveal the trend; heap analysis usually helps locate the object/cache/thread retaining the loader.

## 14. Should MaxMetaspaceSize Be Set Up Front?

`-XX:MaxMetaspaceSize` sets a cap for Metaspace. This resource limit can be useful in environments with a strict memory budget, but setting it too low can break the application during legitimate class loading.

Do not use raising `MaxMetaspaceSize` as a fix for a class loader leak. If every redeploy creates another uncollectible loader, raising the cap only delays `OutOfMemoryError: Metaspace`.

Before tuning:

1. Measure class loader count and class count across a representative workload.
2. Verify that class unloading occurs.
3. Find references retaining loaders if loader count keeps climbing.
4. Measure `Used`, `Committed`, and native memory across multiple cycles.
5. Only set a limit after understanding normal demand and application headroom.

Do not use PermGen guides or old GC options to tune modern Metaspace. PermGen was removed in Java 8; Elastic Metaspace is the current mechanism from Java 16 onward.

## 15. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| Class metadata resides completely on the Java heap. | **False** | HotSpot manages class metadata in native Metaspace; `Class<?>` mirrors and application objects live on the heap. |
| Classes with the same name are always the same type. | **False** | The defining class loader is part of type identity. |
| Calling `URLClassLoader.close()` unloads all classes. | **False** | `close()` manages I/O resources; it does not force GC to reclaim the loader. |
| An unreachable loader means classes unload immediately. | **False** | The loader is eligible for reclamation; class unloading depends on GC cycles. |
| Parent delegation causes the parent to always hold all child loaders. | **False** | Normal reference direction is child to parent; application-created registries/caches can retain children. |
| Thread context class loader can keep a plugin loader alive. | **True** | Long-lived threads holding a TCCL pointing to a plugin loader are a common leak source. |
| Class unloading and Metaspace uncommitting are the same operation. | **False** | Unloading frees metadata; Elastic Metaspace manages reuse and uncommitting empty native regions. |
| RSS must drop immediately when classes unload. | **False** | The JVM may keep committed regions for reuse. |
| Metaspace growing during startup is always a leak. | **False** | Frameworks and applications may legitimately load additional classes. |
| Raising `MaxMetaspaceSize` fixes class loader leaks. | **False** | It only raises the limit before the error appears. |

## 16. Class Loader Lifecycle Management Checklist

1. Which class loader actually defines the plugin/framework classes?
2. Is a new class loader created for each reload, and is there a limit on concurrent loaders?
3. Has the plugin stopped its threads, executors, schedulers, and callbacks?
4. Has the thread context class loader been restored, or have worker threads terminated?
5. Have `ThreadLocal` values on shared threads been removed?
6. Have registries/caches in the parent loader dropped plugin objects, `Class`, `Method`, and `MethodHandle` references?
7. Has `URLClassLoader` been closed to release I/O resources?
8. Have all strong references to the loader been removed before expecting classes to unload?
9. Is class unloading monitored with unified logging?
10. Is `VM.classloader_stats` compared across load/unload cycles?
11. If native memory details are needed, was NMT enabled at startup?
12. Are `Used`, `Committed`, `Reserved`, and RSS distinguished?
13. Have reference paths to the loader been inspected when Metaspace climbs steadily?

**Key takeaway:** The defining class loader determines the group of classes and metadata that can be reclaimed together. When a loader is no longer reachable, the JVM can unload the classes it defined during an appropriate GC cycle. `URLClassLoader.close()` only closes resources opened by the loader; it does not force unloading. Elastic Metaspace from Java 16 improves reuse and uncommitting of freed native memory; therefore, distinguish class unloading, Metaspace used/committed, and RSS. When Metaspace grows continuously, find the references retaining loaders instead of merely raising memory limits.

## Official References

- [JEP 387 — Elastic Metaspace, delivered in Java 16](https://openjdk.org/jeps/387).
- [Java Virtual Machine Specification — Section 5.3, Creation and Loading](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-5.html#jvms-5.3).
- [Java Language Specification — Section 12.7, Unloading of Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html#jls-12.7).
- [Java SE 26 API — ClassLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html).
- [Java SE 26 API — URLClassLoader.close()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLClassLoader.html#close()).
- [Java SE 26 jcmd Tool — VM.classloader_stats and VM.native_memory](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html).
- [Java SE 26 java Launcher — Unified Logging and Native Memory Tracking options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html).
