# Secure Class Loading in Java: Closing Loaders and Limits of Unloading Loaded Classes

## 1. Practical Problem and Takeaways to Remember

A Java application sometimes needs to load a library/plugin from a JAR, run one version, update the JAR, and load a new version **without restarting the entire process**. A separate `URLClassLoader` per version helps create an independent class-defining namespace. However, “closing the loader,” “stopping class usage,” “deleting the JAR,” “GC reclaiming the ClassLoader,” and “the JVM unloading classes” **are distinct states**.

The lesson **“Closing Loaders and Limits of Unloading Loaded Classes”** belongs to the topic **“Secure Class Loading”** in Java 7. The material uses only knowledge **still valid in Java 17+**. Key points:

- `URLClassLoader` implements `Closeable`: it can be closed via `close()` or `try-with-resources`.
- `URLClassLoader.close()` stops further loading of **new classes/resources defined by that loader itself** and closes JAR/files it opened, with `IOException` error handling.
- `close()` **does not immediately unload defined `Class` objects**, does not destroy object instances, and does not cause methods on already-loaded classes to stop running.
- After `close()`, **previously loaded** classes and classes from the **parent class loader** remain accessible per contract.
- For the JVM to unload a class, **its defining class loader must be eligible for garbage collection**; the JVM *may* unload when appropriate, but there is no portable API to force unloading and no guaranteed deadline.
- References from the application host to `Class<?>`, instances, `Method`, `MethodHandle`, `ClassLoader`, Thread Context ClassLoader, threads, executors, ThreadLocal, or registries can keep the plugin alive.
- Creating a new loader from the same JAR can produce a `Class` with a **different identity**, yet **does not prove** the old loader has been reclaimed.
- ClassLoader creates a **namespace/type identity** boundary, **not a security sandbox** for untrusted code.

**In one sentence:** Closing `URLClassLoader` stops using the loading source and releases handles, whereas **class unloading only becomes possible after all paths retaining the loader and its classes from GC roots disappear**; GC/the JVM decides when to perform it.

## 2. Distinguishing Five Easily Confused Concepts

| Term | Meaning | What Is Not Guaranteed |
| --- | --- | --- |
| `URLClassLoader.close()` | Closes the loader regarding its ability to newly load from itself and the file handles it manages | Loaded classes disappearing |
| Stopping task/plugin | No more new requests; plugin workers stop | All strong references removed |
| Loader GC eligibility | No remaining strong reachability paths from roots to the loader/its class group | GC running immediately |
| Class unloading | JVM frees metadata/classes no longer needed per spec rules | Happening right after `close` or `System.gc` |
| Closing/deleting JAR | Releasing OS file handles owned by the loader then operating on the file | Replacing all copies of resources opened by other code |

In particular, **deleting a JAR successfully does not prove class unloading**. The JVM can continue executing previously loaded bytecode, even if the original JAR file has been closed or deleted. Conversely, an undeletable JAR may be held open by another stream or process, not proving a `Class<?>` is currently referenced.

### 2.1. ClassLoader Is Not a “Class-Closing” Object

`java.lang.ClassLoader` is an abstract class providing class loading mechanisms. The universal interface of every `ClassLoader` **does not have `close()`**. `URLClassLoader` provides `close` because it manages classpath URLs and JAR/file resources. Custom loaders or loaders managed by frameworks/module layers can have different resource lifecycles; **do not arbitrarily cast/close the system class loader**.

### 2.2. Metaspace Is the Region to Monitor

In modern JVMs (Java 17+), class metadata typically occupies **Metaspace**, not the PermGen of older JVMs. A service loading thousands of plugin versions without clearing references can grow the number of live loaders/classes, increasing memory pressure and causing metaspace-related errors.

Do not rely on obsolete PermGen settings. Diagnose against the actual JDK/runtime and GC configuration of the production application.

## 3. What Does `URLClassLoader.close()` Do per Java SE 17 Javadoc?

Method:

```java
public void close() throws IOException
```

Defined by `java.net.URLClassLoader` since Java 7 and still in use today. Contract summary:

1. **Stops loading new classes and resources defined by the loader itself.**
2. Classes and resources defined by the **parent delegation hierarchy** remain accessible.
3. **Previously loaded** classes/resources remain accessible per contract.
4. For `jar:` and `file:` URLs, `close` closes **files opened by the loader** to serve loading.
5. If another thread is concurrently loading a class through the same loader when `close()` runs, **the result of that load is undefined** per Javadoc. Therefore, stop admission/wait for in-flight operations before closing.
6. `close` attempts to close files, catching `IOException` internally; it may throw one IOException and attach additional closing errors as suppressed exceptions.
7. Calling `close` on an already-closed loader is a no-op, yet **do not call it haphazardly while other threads are still running**.

There is no promise that the JVM will immediately unload prior classes when `close()` returns.

### 3.1. Example Using `try-with-resources`

```java
URL jar = Path.of("plugins", "feature.jar").toUri().toURL();
try (URLClassLoader loader = new URLClassLoader(
        new URL[]{jar},
        ClassLoader.getSystemClassLoader())) {

    Class<?> type = Class.forName("plugin.Feature", true, loader);
    // Invoke plugin, copy result data into a host-owned DTO.
}
// loader.close() is called even if code inside try throws an exception.
```

This is an **illustrative snippet**, not standalone: it needs `import java.net.*`, `import java.nio.file.Path`, and the corresponding JAR/class; the method needs to handle/declare checked exceptions. It also omits stopping the plugin if the plugin spawns tasks running longer than the scope; it is only suitable when all work using the loader **has finished before exiting the try block**.

### 3.2. Example of Manual Closing with Proper Ownership

```java
URLClassLoader loader = new URLClassLoader(urls, parent);
try {
    // Load and use the plugin in a controlled manner.
} finally {
    loader.close();
}
```

This is a snippet with `urls` and `parent` defined by the application. Do not let the plugin use the loader on another thread while the finally scope begins closing. `close()` can throw `IOException`, so appropriate logging/error reporting must be designed.

### 3.3. `getResourceAsStream` and File Handles

`URLClassLoader` may open JARs/files during `findClass`, `getResource`, or `getResourceAsStream`. Use `try (InputStream in = loader.getResourceAsStream(...))` to close the caller-owned stream **immediately when finished**; `URLClassLoader.close` manages handles opened by the loader but does not replace the responsibility to close all resources opened separately by external code from URLs/paths.

Do not assume a `URL` saved before the loader closes cannot be opened by another API; a plain `URL` can have files/connections opened independently by another application component. **The boundary is resources managed by URLClassLoader**, not a global lock on every JAR read in the process.

### 3.4. “Closed” Does Not Mean Every `loadClass` Fails

`ClassLoader.loadClass` normally follows **parent-first delegation**. After `URLClassLoader.close`:
- It can still return `Class<?>` for **a class previously loaded by the loader**.
- It can still return classes from the **parent**, such as `java.lang.String`.
- An **unloaded** plugin class residing only in the JAR provided by this loader will not be newly loaded from that source.

Do not observe `loader.loadClass("java.lang.String")` succeeding after close and conclude `close` “does not work.” That is a parent class, not a test of new child definition.

## 4. Loaded Before Closing: Why Do Methods Still Run?

Sequence example:

```text
T0: Jar plugin-v1.jar has First.class and Second.class
T1: URLClassLoader L is created for jar
T2: L defines First.class -> Class<?> first
T3: Host obtains Method first.getMethod("value")
T4: L.close()
T5: Method.invoke(null) on First still runs
T6: Fresh L.loadClass("Second") -> fails if parent does not provide it
T7: Host still holds first/method/L -> cannot expect GC unload yet
```

**Why is T5 valid?** `close` does not destroy already-defined `Class<?>`. The JVM can retain class metadata, bytecode, resolved constant pools, methods, and related objects. Even though the loader no longer opens the JAR to find new classes, the already-loaded parts still exist.

**Limit:** A method of an already-loaded class can **reference another unloaded class for the first time** after the loader closes. When lazy resolution is needed, it may encounter `ClassNotFoundException`/`NoClassDefFoundError` or an appropriate linkage error. Therefore, one cannot conclude “all plugin behavior continues working completely after close.” Only behaviors **not requiring loading new classes/resources from the closed loader** can continue.

### 4.1. Why Should You Not Try to Keep Using a Loader After Close?

Even though already-loaded classes still run, a live plugin often has lazy initialization, resource bundles, reflection, serialization, logging appenders, or service discovery that can load additional classes/resources. Closing the loader before the plugin has completely shut down is an operational risk. Treat close as a **lifecycle termination step after stopping all related work**, not a pause switch.

## 5. Class Unloading: What Conditions Are Required?

JLS Java SE 17 `12.7 on unloading states that a class/interface **may be unloaded only when its defining loader can be reclaimed by the garbage collector**. This is a necessary condition; it is not a promise that the JVM must unload immediately when the condition is satisfied.

### 5.1. Strong References to Avoid

Several common reference paths:

```text
GC ROOT
  |
  +-- Host singleton / static registry
  |      +-- Map<String, Class<?>> -> plugin Class -> defining loader L
  |      +-- service implementation instance -> Class -> L
  |      +-- Method / MethodHandle -> defining Class -> L
  |
  +-- Live worker thread
  |      +-- Thread.contextClassLoader -> L
  |      +-- running stack -> plugin execution/classes
  |      +-- ThreadLocal value -> plugin object -> L
  |
  +-- Executor queue / scheduler
  |      +-- Runnable/Callable from plugin -> Class -> L
  |
  +-- Registered listeners / callbacks / MXBeans / JDBC drivers
         +-- plugin implementation -> Class -> L

L.close() affects JAR/file handles; it DOES NOT cut these paths.
```

If any effective strong reachability path remains alive, the defining loader is not eligible for reclamation; the classes it defined cannot be expected to unload either.

### 5.2. A `Class<?>` Can Pin the Loader

According to the `ClassLoader` Javadoc, each `Class` object holds a reference to its defining `ClassLoader`. The host may accidentally keep `Class<?>` in a cache or static variable:

```java
static final Map<String, Class<?>> CACHE =
        new ConcurrentHashMap<>();

// Host retains Class defined by pluginLoader:
CACHE.put("plugin.feature", pluginClass);
```

This is a snippet in a class importing `java.util.Map` and `java.util.concurrent.ConcurrentHashMap`; it assumes `pluginClass` is defined by the plugin loader. If the host cache lives for the whole process, `Class<?>` and the loader can stay alive. Cleanup must remove relevant entries when unloading the plugin.

### 5.3. A Plugin Instance Pins Its Defining Class

A plugin instance carries its runtime class defined by the loader. If the host keeps `PluginImplementation instance` in a registry, callback, or listener, the loader cannot be considered completely unreferenced.

Converting results from the plugin into objects **belonging to the host/shared API classloader** (e.g., String/primitives or host-defined immutable DTOs) when crossing the plugin boundary avoids accidentally returning a plugin-specific type.

### 5.4. Method, MethodHandle, Constructor, Lambdas

Reflection objects `Method`, `Constructor`, `Field`, and `MethodHandle`s pointing to plugin members can retain related classes/loaders. Lambda/callback closures can hold plugin instances or classes.

**Do not merely clear a `ClassLoader loader` field and claim all references are gone.** Audit all classes, methods, and callbacks still stored by the host as well.

### 5.5. Thread Context ClassLoader (TCCL)

Java allows a thread to have a context class loader:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    // Perform only work needing the plugin loader inside a controlled scope.
} finally {
    thread.setContextClassLoader(previous);
}
```

This is a snippet requiring a valid `pluginLoader`; `setContextClassLoader` does not exempt the application's access policy. If you forget to restore it on a **long-lived pool thread**, the thread can retain the loader even after the plugin stops. Do not hold `previous` in a registry longer than needed; if `previous` is another loader, its ownership must also be clear.

### 5.6. Threads and Executors Created by the Plugin

If a plugin creates an executor/scheduler, threads, or running tasks, those stack frames, Runnable/Callable objects, or contextCLs can pin plugin classes. A stop procedure should:
- Stop accepting new tasks.
- Request cooperative plugin stop/cancel.
- `shutdown()` the executor; `awaitTermination` with a deadline.
- If `shutdownNow()` and interrupts are needed, handle tasks that do not respect interrupts.
- Ensure no callbacks/timers/queues still reference the plugin.
- Restore TCCL on **every involved thread**, not just main.
- Close the loader only after work requiring class/resource loading has completed.

Do not automatically call `Thread.stop()`, as that API is unsafe and not a modern choice for managing plugin tasks. Do not force-kill threads from a loader without an isolation system design.

### 5.7. ThreadLocal

A `ThreadLocal` created by a plugin and set on **host pool threads** can hold a plugin value long-term, even after the plugin closes its loader. Cleanup `remove()` must run **on the exact worker thread that set it**; calling `remove` on main does not automatically clear ThreadLocal values of other workers.

It is better to design a per-task scope with `try/finally remove` right inside the worker. Do not rely on the internal ThreadLocal map having weak keys and infer values cannot leak; strong values and stale entries can persist.

### 5.8. Global Registries and Hooks

Registered objects living outside the loader can pin the plugin:
- Listeners/callbacks in application singletons, event buses, UI frameworks.
- JDBC drivers registered via `DriverManager` (depending on registration/driver lifecycle).
- MBeans in `MBeanServer`, scheduler tasks, shutdown hooks.
- Logging appenders/handlers or metrics registries created by the plugin.
- `ServiceLoader` instances and caches if the host holds provider objects.
- Host-side collections/caches containing plugin classes or closures.

When stopping a plugin, deregister items **owned by the plugin** from the host, taking care not to deregister shared registrations belonging to other plugins. Do not try to “wipe the whole JVM” globally to free one plugin.

### 5.9. Static Fields: Understanding Reference Direction Correctly

A `static Map` **inside a plugin class** can retain many plugin objects. However, a cycle consisting solely of plugin loader → classes → static fields → plugin objects → loader **does not keep the entire group alive forever if no external GC root remains**. GC can collect the entire cycle if truly unreachable.

The greatest danger is an **external root**, such as a host static cache or live thread pointing back into a plugin class/instance. Thus “the plugin has a static field” is not enough to prove a leak; the reachability chain must be identified.

## 6. What Can `WeakReference<ClassLoader>` Prove and Not Prove?

You can create:

```java
WeakReference<ClassLoader> observer =
        new WeakReference<>(pluginLoader);
```

This is a snippet with `import java.lang.ref.WeakReference` and `pluginLoader` in scope.

`observer.get()` **not null** means the referent still exists at that point in time; it **does not by itself say** there is a leak. `observer.get()==null` after a GC cycle can signal that the loader was collected, yet it does not prove all external plugin resources (processes/DB/sockets/threads) were cleaned up.

### 6.1. Do Not Assert GC Must Run Within 100 ms

There is no contract that:

```java
pluginLoader.close();
pluginLoader = null;
System.gc();
assert observer.get() == null;
```

will pass. This is an **anti-example**, not a reliable test. `System.gc()` is a GC suggestion that may be ignored, depending on JVM options, load, and collector. The JVM has the right not to unload classes even if the loader is eligible, or to retain references on stacks/caches longer than the test expects.

### 6.2. WeakReference While Strong Class Ref Still Exists

If you keep `Class<?> pluginClass` on the host and that class was defined by the loader, do not expect the loader to be reclaimed. In the complete demo, there are **strong references to loader/Class/Method**, so the test only verifies `observer.get()==loader` while the ref is still alive, **without running GC** and without claiming to measure class unloading.

### 6.3. When You Truly Want to Observe Unloading

On HotSpot, class unloading statistics/logging can be enabled using JDK tools such as:
- `-Xlog:class+unload=info` when running Java.
- `jcmd <pid> VM.classloader_stats` if the command exists in the JDK/runtime and attach permission is granted.
- Java Flight Recorder (JFR) class-loading/unloading events when configured properly.
- Comparing classloader instances, live classes, and Metaspace usage over time after controlled reload cycles.

**These are diagnostic tools**, not changes to the semantic contract: even observing unloading once does not promise every deployment will unload on the same schedule. `jcmd`/unified logging are implementation-specific tools; do not use them in mandatory portable unit tests on every commit.

## 7. Class Identity on Reload: Same Name Does Not Mean Same Class

The JVM identifies a class not only by *binary name* but also by **defining class loader**. For example:

```text
L1 defines example.plugin.First -> Class A
L1.close()
L2 defines example.plugin.First -> Class B

A.getName().equals(B.getName()) == true
A == B == false
A.getClassLoader() == L1
B.getClassLoader() == L2
```

This is an observable state when two independent loaders both define a class with the same name. **It does not prove Class A unloaded**; in the example A still exists and remains callable.

### 7.1. “Same Class Name” ClassCastException

If the host retains an instance of class A and tries to cast it to class B, the names printed in the stack trace can look identical, yet the JVM treats them as two different types. `B.isInstance(instanceFromA)` will be false if the two Class identities differ.

Plugin boundary design should have interfaces/DTOs **defined by the parent/shared loader**, so both host and plugin see **the exact same `Class<?>` identity** for the shared API. Child loaders define implementations, and the host should not cast an old version's implementation directly to a new version's implementation.

### 7.2. Parent Delegation Affects “Reloading”

`URLClassLoader` searches the parent first by default, then its own classpath. If the parent already has a class with the same binary name, the child may **return the parent's class** instead of defining a new copy. In a plugin system, do not assume every class always gets an independent copy just because there is a separate `URLClassLoader`.

When isolation for plugin-specific packages is needed, design parent delegation and package exports/imports intentionally. **Do not blindly switch delegation to child-first everywhere**, as it can create duplicate types/JDK packages and serious linkage errors.

## 8. Safe Plugin Shutdown Order

A procedure usable in a service with separate loaders:

```text
1. Admission OFF
   Host stops sending new requests/tasks to the old plugin.

2. Quiesce / drain
   Wait for running work to complete, with deadline/cancellation.

3. Stop owned background work
   Stop executors, scheduled tasks, watchers, network loops.

4. Deregister
   Remove listeners, MBeans, driver registrations, shutdown hooks,
   service providers/callbacks owned by the plugin.

5. Release host references
   Clear caches, Class/Method/MethodHandle/instance references,
   detach event subscriptions, return host-owned DTOs.

6. Restore context and thread-local state
   TCCL and ThreadLocal on the exact threads that used them.

7. Close URLClassLoader
   Try-with-resources or explicit close; record IOException.

8. Drop manager references to old loader
   Safely swap old generation for new generation.

9. Observe / diagnose
   Monitor loaders/classes/Metaspace, without demanding immediate GC.
```

**The order may vary** depending on system ownership; the invariant is **do not close a loader while a worker is loading classes/resources through it**. If a framework owns executors/registries, use the framework's lifecycle API; do not terminate host resources yourself.

### 8.1. Why Turn Off Admission First?

If reloading occurs while still admitting requests to the old plugin, a task can suddenly lazy-load a class after the manager has closed the loader. This causes hard-to-reproduce errors. Closing a loader concurrently with active class loading is described by Javadoc as having undefined behavior.

### 8.2. Distinguishing “Graceful” vs “Forced” Shutdown

Graceful shutdown waits for current work to finish within a deadline. Forced shutdown can interrupt/cancel, but needs a business policy for in-flight requests (retry, idempotency, rollback, ack). Do not treat `loader.close()` as a task cancellation mechanism. Already-running methods on loaded classes **do not stop automatically**.

### 8.3. Plugin Shutdown Hooks and Callbacks

If a plugin registers its own shutdown hook with a `Thread` containing plugin code/classes, that hook can keep the classloader alive until process shutdown. When the plugin stops, if the plugin itself registered the hook, manage `Runtime.removeShutdownHook(thread)` according to the API and JVM state. Take care not to attempt removing a hook once shutdown has already begun.

## 9. Loading a New Loader After Close: Limits of Hot Reload

A simple approach for plugin generations:

```text
PluginManager
    |
    +-- generation 1 (loader L1, API adapters)
             |
             +-- stop -> close L1 -> detach references
    |
    +-- generation 2 (loader L2, new implementation)
             |
             +-- active calls
```

Each generation has a **clear owner** and shared service adapters/interfaces loaded by the host. After swapping, the host sends new requests to generation 2; in-flight requests on generation 1 need a drain/timeout policy.

### 9.1. Do Not Re-Define a Class in the Same Loader

`URLClassLoader.close()` does not delete classes already defined inside the loader and does not “reset” the old class. To load a new implementation with the same binary name, **create a new loader**. Attempting to reload the same name via `defineClass` in the same loader normally results in `LinkageError: duplicate class definition` if the class was already defined.

### 9.2. Hot Reload Does Not Replace Native Process Isolation

Both generations can coexist in one JVM, sharing threads/heap/native memory/process permissions. A bug or malicious code in a plugin can harm the entire process. **ClassLoader is not a sufficient protection mechanism for untrusted code.**

If the plugin source is untrusted, consider running it **in a separate process/container** with OS permissions, network/filesystem quotas, clear IPC protocols, and authentication. Do not build a “Java security sandbox” based solely on `URLClassLoader` or an obsolete SecurityManager deprecated in modern JDKs.

### 9.3. Metaspace Does Not Drop Immediately After Swap

Once generation 1 is detached, the loader can become eligible for GC and classes can unload during an appropriate collection. However, there is no guarantee that immediately after `L1.close()`, Metaspace metrics drop instantaneously or the class count drops by the exact number of classes in the JAR. The collector, fragmentation, caching, and runtime optimizations affect these metrics.

## 10. Limits of Resource Cleanup

### 10.1. JAR Files

On Windows, a JAR held open by a `JarFile`/classloader can block deletion/replacement due to file handles. `URLClassLoader.close()` releases file handles managed by the loader, which helps with plugin updates. **If another loader or external code also has the same JAR open, deletion may still fail**.

In the complete example, both the old loader and the fresh loader are closed before `Files.delete(jar)` is called. A successful deletion only says the demo file **was released by those loaders**, not that no Class objects remain.

### 10.2. InputStream and Resource URLs

Use `try-with-resources` for `InputStream` from the loader. `URLClassLoader.close` closes files opened by the loader, but does not automatically guarantee streams opened by the plugin itself via `Files.newInputStream` or network clients are closed. Those have separate owners.

### 10.3. Sockets, Threads, File Watchers, Database Connections

Closing the loader **does not close** `Socket`, `WatchService`, `Connection`, `ExecutorService`, or app-level file handles arbitrarily opened by the plugin. Each resource must be closed/shut down via its own API and ownership. If the plugin still has a thread holding a connection or callback, the loader can still be pinned.

### 10.4. Native Libraries

When a plugin loads a native library, lifecycle and class-loader association have their own constraints. Do not think of `URLClassLoader.close` as a portable command forcing a native library to unload or allowing the same native library to be loaded arbitrarily across two defining loaders. If using JNI/native code, document library loading policies, cleanup, and test on the target JVM/OS.

### 10.5. Java Module System

With JPMS `ModuleLayer` and classes loaded by module loaders, there is no guarantee a `URLClassLoader.close()` call releases every module layer created by other APIs. The general ClassLoader API has no close; releasing references to `ModuleLayer`, `Module`, services, loaders, and resources may be needed per each mechanism's lifecycle.

## 11. Standalone Java 17+ Example: Creating a Plugin JAR, Closing Loader, and Verifying

The **`LoaderCloseDemo.java`** program below runs **using only JDK 17+**, without needing external JARs/drivers/IDEs. It performs:

1. Creates a temporary directory under `java.io.tmpdir`.
2. Creates two small plugin source files: `example.plugin.First` and `example.plugin.Second`.
3. Compiles them using the JDK's `javax.tools.JavaCompiler` into a classes directory.
4. Adds resource `example/plugin/info.txt` into the classes directory.
5. Creates a JAR using `JarOutputStream`.
6. Creates a `URLClassLoader` with the platform loader as parent, loads **only class First**, invokes its method, and reads the resource.
7. Closes the old loader with `try-with-resources`.
8. Verifies `First` can still be called/looked up via the old loader; yet `Second` and new resources cannot be loaded/found from the old loader.
9. Checks that the old loader still delegates `java.lang.String` to the parent.
10. Verifies that while strong references to the loader and `Class<?>` remain held, there is no basis to expect class unloading.
11. Creates a **new URLClassLoader** from the same JAR and loads the class with the same binary name, receiving a **new Class identity**.
12. Closes both loaders, deletes the JAR, and cleans up the temporary directory.

**Test limitations:** this is an API/lifecycle and type identity demo **on one JDK**, not a test sufficient to prove class unloading or measure GC. It does not call `System.gc()`, does not assert WeakReference clearance, and does not measure Metaspace.

### 11.1. Complete Code `LoaderCloseDemo.java`

```java
import java.io.*;
import java.lang.ref.WeakReference;
import java.lang.reflect.Method;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Comparator;
import java.util.List;
import java.util.jar.*;
import java.util.stream.Stream;
import javax.tools.*;

public final class LoaderCloseDemo {
    private static void check(boolean value, String label) {
        if (!value) throw new AssertionError(label);
    }

    private static Path makePluginJar(Path dir) throws Exception {
        Path sources = dir.resolve("src").resolve("example").resolve("plugin");
        Files.createDirectories(sources);
        Path first = sources.resolve("First.java");
        Path second = sources.resolve("Second.java");
        Files.writeString(first,
                "package example.plugin; public final class First { "
              + "public static String value() { return \"ALIVE\"; } }",
                StandardCharsets.UTF_8);
        Files.writeString(second,
                "package example.plugin; public final class Second { "
              + "public static String value() { return \"NEW\"; } }",
                StandardCharsets.UTF_8);

        Path classes = dir.resolve("classes");
        Files.createDirectories(classes);
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        check(compiler != null, "JDK compiler needed");
        int result = compiler.run(null, null, null,
                "-encoding", "UTF-8",
                "-d", classes.toString(),
                first.toString(), second.toString());
        check(result == 0, "plugin compilation failed");
        Path res = classes.resolve("example").resolve("plugin")
                .resolve("info.txt");
        Files.writeString(res, "resource-ok", StandardCharsets.UTF_8);

        Path jar = dir.resolve("demo-plugin.jar");
        try (JarOutputStream zip =
                     new JarOutputStream(Files.newOutputStream(jar));
             Stream<Path> files = Files.walk(classes)) {
            List<Path> entries = files
                    .filter(Files::isRegularFile)
                    .sorted(Comparator.comparing(Path::toString)).toList();
            for (Path file : entries) {
                String name = classes.relativize(file)
                        .toString().replace('\\', '/');
                zip.putNextEntry(new JarEntry(name));
                Files.copy(file, zip);
                zip.closeEntry();
            }
        }
        return jar;
    }

    private static void deleteTree(Path dir) throws IOException {
        if (!Files.exists(dir)) return;
        Files.walkFileTree(dir, new SimpleFileVisitor<>() {
            @Override public FileVisitResult visitFile(Path file,
                    BasicFileAttributes attrs) throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }
            @Override public FileVisitResult postVisitDirectory(
                    Path path, IOException error) throws IOException {
                if (error != null) throw error;
                Files.delete(path);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempDirectory("loader-close-");
        try {
            Path jar = makePluginJar(temp);
            URL[] classpath = {jar.toUri().toURL()};
            Class<?> oldClass;
            Method oldMethod;
            URLClassLoader oldLoader =
                    new URLClassLoader(classpath,
                            ClassLoader.getPlatformClassLoader());
            WeakReference<ClassLoader> observer =
                    new WeakReference<>(oldLoader);

            try (oldLoader) {
                oldClass = Class.forName(
                        "example.plugin.First", true, oldLoader);
                oldMethod = oldClass.getMethod("value");
                check(oldClass.getClassLoader() == oldLoader,
                        "wrong defining loader");
                check("ALIVE".equals(oldMethod.invoke(null)),
                        "first invocation failed");
                try (InputStream input =
                         oldLoader.getResourceAsStream(
                                  "example/plugin/info.txt")) {
                    check(input != null, "resource missing");
                    check("resource-ok".equals(
                            new String(input.readAllBytes(),
                                    StandardCharsets.UTF_8)),
                            "resource content");
                }
                System.out.println("beforeClose.firstLoaded=true");
                System.out.println("beforeClose.resourceRead=true");
            }

            // close() stops fresh lookup from this loader.
            // Already-defined classes and parent classes remain usable.
            check(oldLoader.loadClass("example.plugin.First") == oldClass,
                    "previously loaded class was lost");
            check("ALIVE".equals(oldMethod.invoke(null)),
                    "loaded class became unusable");
            check(oldLoader.getResource(
                    "example/plugin/info.txt") == null,
                    "resource should not be newly located");
            boolean newClassRejected = false;
            try {
                oldLoader.loadClass("example.plugin.Second");
            } catch (ClassNotFoundException expected) {
                newClassRejected = true;
            }
            check(newClassRejected, "closed loader loaded new plugin class");
            check(oldLoader.loadClass("java.lang.String") == String.class,
                    "parent class not accessible");
            check(observer.get() == oldLoader
                            && oldClass.getClassLoader() == oldLoader,
                    "strong references should still retain loader");
            System.out.println("afterClose.oldMethodStillWorks=true");
            System.out.println("afterClose.newPluginClassRejected=true");
            System.out.println("afterClose.newResourceMissing=true");
            System.out.println("afterClose.parentDelegationWorks=true");
            System.out.println("afterClose.strongReferenceStillKeepsLoader=true");

            // Fresh loader defines an independent Class for the same name.
            // That does not prove old class unloading.
            try (URLClassLoader fresh =
                     new URLClassLoader(classpath,
                             ClassLoader.getPlatformClassLoader())) {
                Class<?> freshClass =
                        Class.forName("example.plugin.First", true, fresh);
                check(freshClass != oldClass, "class identity must differ");
                check(freshClass.getName().equals(oldClass.getName()),
                        "expected same binary class name");
                check(freshClass.getClassLoader() == fresh,
                        "fresh loader mismatch");
                check("ALIVE".equals(
                        freshClass.getMethod("value").invoke(null)),
                        "new loader class failed");
                System.out.println("replacement.sameNameNewClassIdentity=true");
            }
            Files.delete(jar);
            check(!Files.exists(jar), "jar not deleted");
            System.out.println("jar.deletedAfterClose=true");
            System.out.println("checks=PASS");
        } finally {
            deleteTree(temp);
        }
    }
}
```

### 11.2. How to Compile and Run

Ensure you use **JDK 17+** with `javac` and module `java.compiler`; a Java runtime with only `java` and no compiler will not suffice for a test that compiles classes itself. Run:

```bash
javac -encoding UTF-8 LoaderCloseDemo.java
java LoaderCloseDemo
```

The program creates and cleans up its temporary directory automatically. It does not write to the current project, does not connect to the network, and requires no database.

### 11.3. Exact Verified Stdout

```text
beforeClose.firstLoaded=true
beforeClose.resourceRead=true
afterClose.oldMethodStillWorks=true
afterClose.newPluginClassRejected=true
afterClose.newResourceMissing=true
afterClose.parentDelegationWorks=true
afterClose.strongReferenceStillKeepsLoader=true
replacement.sameNameNewClassIdentity=true
jar.deletedAfterClose=true
checks=PASS
```

This is actual run output with an appropriate Java/JDK, exit code 0. The output does not print temporary paths or unstable classloader identities, making it easy to compare.

### 11.4. `beforeClose.*`

The new loader loads `example.plugin.First` from the JAR, calls `First.value()` returning `ALIVE`, and reads `example/plugin/info.txt` with content `resource-ok`. Class `Second` is in the JAR, but the program has not called loadClass for it.

### 11.5. `afterClose.oldMethodStillWorks`

After the old loader closes, `oldMethod.invoke(null)` still runs. This is a practical example distinguishing **loader close** from **class unloading**: class First defined earlier remains usable.

### 11.6. `afterClose.newPluginClassRejected`

`oldLoader.loadClass("example.plugin.Second")` attempts to load a class not defined before close. Because the class exists only in the child JAR and the parent does not supply it, the call fails with `ClassNotFoundException`, matching the closed URLClassLoader contract.

### 11.7. `afterClose.newResourceMissing`

`oldLoader.getResource("example/plugin/info.txt")` returns null after the loader closes. Here the resource is not provided by the parent. Do not overgeneralize this into “any URL that ever pointed into the JAR can no longer be read by any Java API”; the scope is the closed classloader.

### 11.8. `afterClose.parentDelegationWorks`

`oldLoader.loadClass("java.lang.String")` still returns `String.class`, because the platform class is defined by the parent/bootstrap hierarchy, not a new class defined by the child JAR.

### 11.9. `afterClose.strongReferenceStillKeepsLoader`

`oldClass.getClassLoader()==oldLoader` and `observer.get()==oldLoader` while the program still holds strong references. **No GC is called**; the test illustrates existing reachability rather than proving whether the old loader will or will not unload later.

### 11.10. `replacement.sameNameNewClassIdentity`

The new loader loads a `Class<?>` with binary name `example.plugin.First`, yet it is a different class object from oldClass. Two versions can exist in parallel. Class identity differing **is not a measurement of class unloading**.

### 11.11. `jar.deletedAfterClose`

After closing both the old and fresh loaders, the program deletes `demo-plugin.jar`. This verifies successful file manipulation **in a local fixture**, not a guarantee against every external process/file lock on every OS.

## 12. A Real Plugin Lifecycle Manager Will Be More Complex Than the Example

The example in section 11 intentionally does not create long-lived workers, global caches, or register SPIs. In real applications, a plugin manager typically needs:
- A **generation ID** per plugin version.
- A `STARTING/RUNNING/DRAINING/CLOSED` state or equivalent defined by the host.
- A common interface defined by the host classloader.
- An admission gate preventing new requests from reaching a closing generation.
- In-flight counters or task tracking without busy-spinning.
- A completion/cancellation protocol.
- A registry of plugin-owned resources for cleanup.
- Ability to switch the active generation safely.
- Verification that the JAR is authenticated/approved and permissions for files/network/processes outside the JVM.
- Observing close errors, error stacks, and classloader metrics.

### 12.1. State Machine Example

```text
CREATED -> STARTING -> RUNNING -> DRAINING -> CLOSED
                         |
                         +-------> FAILED -> DRAINING -> CLOSED
```

Transitions must be guarded according to the application's concurrency model. Do not admit new requests after moving to DRAINING. If a task cannot be stopped, report timeout/failure per policy rather than ignoring it and closing the loader mid-class-load.

### 12.2. API Boundary Should Separate Data from Implementation

Suppose the host has a `PluginApi` interface loaded by the parent. The plugin implementation in the child returns a `PluginResult` also defined by the parent. On reload, the host keeps the interface type/DTO stable and does not need to keep the old implementation class. **If the API type is also defined twice by the child, casts and linkage can fail even with identical class names.**

### 12.3. Handling Close Errors

With `try-with-resources`, if code in the body and `close()` both throw, Java retains suppressed close exceptions. If closing manually in the manager, record failures rather than turning every error into “successfully released.” Even if `close()` has an `IOException`, still clean up other registrations/resources with separate ownership, possibly chaining suppressed exceptions.

### 12.4. Old References Still Exist During Reload

A system with graceful draining may keep generation 1 alive long enough to finish already-accepted requests while generation 2 accepts new requests. That **is not automatically a leak**. A leak only appears when the old generation has no remaining business requests yet stays pinned indefinitely by an uncleaned root/callback/resource.

## 13. Common Real-World Mistakes

| Mistake | Why It Is Wrong | Fix Direction |
| --- | --- | --- |
| “`URLClassLoader.close` immediately unloads classes” | Close mainly releases URL/file handles and stops new loads | Distinguish GC eligibility and unloading |
| “Closing the loader automatically stops plugin code” | Already-loaded methods can still run | Stop tasks first |
| “Closing loader while leaving plugin's executor alive” | Threads/tasks pin the classloader | Shutdown/await/cancel |
| “Deleting the JAR means classes unloaded” | File deletion differs from metadata lifecycle | Check reachability/metrics |
| “URLClassLoader has no leak since there is no cached loader field” | Host holding Class/instance/Method can pin loader | Audit reference graph |
| “TCCL on main was restored so all threads are clean” | Pool threads retain their own context loader | Restore on the exact worker threads |
| “Calling `ThreadLocal.remove` on main cleans pool thread” | ThreadLocal value is per-thread | Clean up in worker scope |
| “Static state inside plugin always leaks even without roots” | GC collects unreachable cycles | Find external GC roots |
| “WeakReference.clear after System.gc is a contract” | GC has no deadline | Best-effort diagnostics, not a rigid CI assertion |
| “New class loader defining a different Class proves old unloaded” | Two types can coexist | Distinguish identity and unloading |
| “After close, loadClass(String) must also fail” | Parent classes and loaded classes remain usable | Test a never-loaded class belonging to child |
| “After close, all plugin methods definitely run fine” | Lazy loading new classes/resources can fail | Do not use loader after shutdown |
| “Having URLClassLoader is a sandbox” | Same process lacks trust boundary | OS process/container isolation |
| “Every ModuleLayer closes via URLClassLoader” | Loader types/lifecycles differ | Follow framework/module API |
| “Same-name ClassCastException is a JVM bug” | Type identity includes defining loader | Shared parent API types |
| “Calling close while another thread loads is always fine” | Javadoc says concurrent load result is undefined | Admission gate + drain |
| “Calling close multiple times replaces other resource cleanups” | Close only covers loader-managed resources | Clean up sockets/threads/registries separately |
| “Catching IOException and declaring cleaned” | Close can fail/best effort | Log/suppressed and verify resource state |
| “Switching to new plugin frees old instance automatically” | Registries/caches may still hold it | Explicit deregister and drop references |
| “Metaspace must drop right after close” | JVM/GC decides unloading | Monitor across multiple cycles |
| “Raising PermGen size is a Java 17 solution” | Modern JDKs use Metaspace | Fix leaks + monitor native memory |
| “Letting plugin close host classloader itself” | Wrong ownership | Only the manager owning the loader closes it |

## 14. Operations and Testing Checklist

### 14.1. Correctness of Loader Close

- [ ] The loader is a `URLClassLoader` owned by this component.
- [ ] Do not close the system/platform loader or loaders owned by another framework.
- [ ] Blocked new requests and waited for tasks needing lazy loads to finish before close.
- [ ] Handled `IOException` and suppressed exceptions from `close`.
- [ ] Do not reuse a closed loader for unloaded classes/resources.
- [ ] Do not assume loaded classes immediately become unusable.
- [ ] Tests distinguish already-loaded classes, unloaded classes, and parent classes.
- [ ] Streams/JarFiles/other files are closed per ownership.

### 14.2. Favorable Conditions for Unloading

- [ ] No host cache retains plugin `Class<?>`.
- [ ] No plugin instances are retained by the host.
- [ ] No plugin `Method`/`MethodHandle`/callbacks remain in registries.
- [ ] Plugin workers/executors/tasks/scheduled loops have stopped.
- [ ] ContextClassLoader is restored on each involved thread.
- [ ] ThreadLocal values have been removed in the proper thread/scope.
- [ ] Plugin listeners, hooks, drivers, MBeans, and resource registrations are removed.
- [ ] No host static singletons point to the old generation.
- [ ] No PluginManager/generation table retains the old loader.
- [ ] Understand that a self-contained reference cycle is not automatically a leak if there are no roots.
- [ ] Do not demand `System.gc()` cause unloading on a deadline.
- [ ] Metaspace/classloader metrics are monitored over time if the app reloads frequently.

### 14.3. Safety When Loading Plugins

- [ ] Do not take an arbitrary JAR from an untrusted source and run it in the host process.
- [ ] Verify JAR source/allowlist/checksum or digital signature per threat model.
- [ ] Parent/shared API types are defined consistently, avoiding ClassCastException.
- [ ] Do not abuse child-first, private reflection, or altering module boundaries to load plugins.
- [ ] Do not treat URLClassLoader as a security sandbox.
- [ ] If genuinely untrusted code must be isolated, use a process/container boundary.
- [ ] Do not let plugins obtain credentials/secrets from the host beyond design privileges.
- [ ] Do not let plugin shutdown code arbitrarily close host resources.

## 15. Frequently Asked Questions

**1. Does `URLClassLoader.close()` cause loaded classes to unload immediately?**  
No. Already-defined classes remain usable; unloading is a mechanism decided by the JVM/GC when the defining loader can be reclaimed.

**2. After close, can a method of an already-loaded class be called?**  
Yes, if the method does not have to load additional new dependencies/resources from the closed loader. The demo verified the old method keeps working.

**3. After close, can `loadClass("java.lang.String")` succeed?**  
Yes, because the parent/bootstrap hierarchy provides String; close only stops new loads defined by the closed loader itself.

**4. After close, can an unloaded plugin class still be loaded?**  
Not from the closed URLClassLoader's search path; if the parent has a class with the same name, parent delegation is a separate matter.

**5. Does every `ClassLoader` have `close`?**  
No. `URLClassLoader` implements `Closeable`, whereas general `ClassLoader` does not provide `close`.

**6. Does closing the loader close the plugin's executors/threads?**  
No. They must be shut down/cancelled/awaited via their own API and ownership.

**7. Why can a `Class<?>` still pin a loader?**  
A Class object holds a reference to its defining loader; a host class cache can keep the loader alive.

**8. Does `WeakReference.get()!=null` definitely mean a leak?**  
No. It only indicates the referent still exists at observation time; this could be due to valid strong refs or GC not having run yet.

**9. Does `WeakReference.get()==null` prove all resources were released?**  
No. Sockets, database connections, and native/process resources must be closed per their own lifecycles.

**10. Should `System.gc()` be called after every plugin stop?**  
No. That is not a portable unload protocol and can waste resources.

**11. Why does casting fail when class names are identical?**  
Different defining loaders create two different type identities.

**12. Can an already-defined class be reloaded into the same loader?**  
Not via a simple reset; use a new loader generation to get a new type identity.

**13. Does closing URLClassLoader help delete a JAR on Windows?**  
It closes handles managed by the loader, usually a necessary step to replace/delete a JAR; handles from other sources may still exist.

**14. Does closing a loader automatically clean up Connection/JDBC Driver registrations?**  
No. Those resources and registrations have separate cleanup.

**15. Does TCCL affect unloading?**  
It can. A live pool thread holding a plugin's context loader will pin the loader.

**16. Does a plugin static field alone cause a leak?**  
Not necessarily; if the entire group is no longer reachable from roots, GC can collect the reference cycle.

**17. Does Java 17 still use PermGen?**  
No. Class metadata in modern JVMs involves Metaspace; monitor using corresponding tools.

**18. Do all classes of a plugin unload at the same second after close?**  
There is no deadline guaranteed by the JLS. Do not design around GC timing.

**19. Is the result of `close()` concurrent with `loadClass()` defined?**  
Javadoc states the result of loading occurring during close is undefined; quiesce beforehand.

**20. Should ClassLoader be used to run untrusted plugins like a sandbox?**  
No. Loader namespace isolation does not replace OS/process-level security isolation.

## 16. Conclusion and Official Java 17 References

For the lesson **“Closing Loaders and Limits of Unloading Loaded Classes,”** always distinguish:

1. **Closing `URLClassLoader`:** manages search path/JAR/file handles, stops new loads from that loader, and cleans up per `Closeable`.
2. **Already-defined classes:** continue existing and remain usable after close; lazy new dependencies may fail.
3. **GC eligibility:** requires severing all strong references from GC roots to the plugin's defining loader/classes/instances/callbacks.
4. **Class unloading:** only *may* occur per JVM/GC; there is no portable `unloadClassNow()` API and `System.gc()` is not a promise.
5. **Proper reload:** create a new loader generation, manage class identity and API boundaries, and do not assume the old generation has vanished.
6. **Security:** loaders do not create a sandbox for untrusted code; use trust policies or process isolation.
7. **Verification:** use runnable code to test close/load/identity/files, while class unloading must be observed via diagnostics and reachability analysis rather than a chancy assertion.

### Official Java SE 17 Sources

- [Oracle `URLClassLoader`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLClassLoader.html): `close()`, file resources, parent delegation, and accessibility of already-loaded classes.
- [Oracle `ClassLoader`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html): defining loader, `Class` reference to defining loader, delegation, and built-in loaders.
- [Oracle `Class`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html): `getClassLoader()`, class identity, and runtime class introspection.
- [Oracle `Thread`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Thread.html): context class loader, thread lifecycle.
- [Oracle `ThreadLocal`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ThreadLocal.html): per-thread values and `remove()`.
- [Oracle `ExecutorService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`/`awaitTermination` and stopping tasks.
- [Oracle `WeakReference`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ref/WeakReference.html): weak reachability is not a GC command.
- [Oracle `JavaCompiler`](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaCompiler.html): compiling Java source from a JDK program.
- [Oracle `JarOutputStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/jar/JarOutputStream.html): creating JAR files.
- [JLS Java SE 17 `12.7 — Unloading of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html#jls-12.7): conditions for defining class loader GC reclamation and that unloading has no timing guarantee.
- [JVMS Java SE 17 `5.3 — Creation and Loading](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html#jvms-5.3): class loaders and class identity.
- [JVMS Java SE 17 `5.5 — Initialization / `5.3 class loading](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html): class lifecycle phases.
