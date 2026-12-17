# Observing Class Loading, Linking, and Unloading With Runtime Tools

## Lesson Objectives

In a running Java application, the number of loaded classes can grow over time as users invoke new features, frameworks initialize components, or plugins are opened. When an application stops a plugin or redeploys a web application, classes belonging to the old class loader can be unloaded from the JVM if that loader is no longer referenced. If the class loader is retained unintentionally, class metadata can continue occupying Metaspace and cause memory growth with every reload.

You can observe these activities using unified logging, JMX, `jcmd`, and Java Flight Recorder (JFR). Each tool offers a different lens: logs show events over time, MXBeans provide aggregate counters, `jcmd` shows loader structure at a snapshot in time, and JFR correlates class loading with runtime activity.

After this lesson, you will be able to:

- Enable class loading, initialization, resolution, and unloading logs on appropriate JDK versions.
- Read the class file source and class loader in class-loading logs.
- Track loaded and unloaded class counts using `ClassLoadingMXBean`.
- Use `jcmd` to view statistics and the class loader tree of a JVM process.
- Capture JFR recordings to analyze class loading/unloading events.
- Explain class unloading conditions and identify references keeping a class loader alive.
- Build a plugin reload experiment and distinguish closing a JAR from unloading classes from the JVM.

## 1. Which Phases Should Be Observed?

The class lifecycle has distinct phases, and not all events happen at the same time:

- **Loading:** the JVM locates bytecode and creates a class definition. The class has a specific defining class loader.
- **Linking:** the JVM performs bytecode verification, class data preparation, and symbolic reference resolution. Resolution can be deferred until the reference is needed.
- **Initialization:** the JVM runs static initializers and static assignments per Java rules. A loaded class is not necessarily initialized yet.
- **Unloading:** the JVM reclaims class metadata when the defining class loader is no longer kept alive and appropriate reclamation conditions are met.

```mermaid
flowchart TD
    A["Application requests a type"] --> B["Loading: find bytecode and define class"]
    B --> C["Linking: verification and preparation"]
    C --> D["Resolution: resolve references when needed"]
    D --> E["Initialization: run static initializers when triggered"]
    E --> F["Class is used in runtime"]
    F --> G{"Is defining loader still kept alive?"}
    G -->|"Yes"| F
    G -->|"No, and GC reclaims loader data"| H["Unloading: reclaim class metadata"]
```

This is a conceptual diagram. Loading and linking can happen on demand; resolution can happen late. A class may be loaded before its static methods run. Conversely, certain references are only resolved when the actual code path reaches the instruction needing that reference.

When reading logs, do not equate `class load` with "the class has run its static initializer." Enable `class+init` logs when you need to observe initialization. Similarly, a class-load log does not immediately tell you whether that class is used frequently.

## 2. Class Load and Unload Logging on JDK 9 and Later

JDK 9 and later use unified logging. Class-related tags let you filter events by activity type.

### 2.1. Enabling Basic Logging

Run the application with load, initialization, and unload logs:

```bash
java -Xlog:class+load=info,class+init=info,class+unload=info \
     -jar app.jar
```

Meaning:

- `class+load=info`: records loaded classes.
- `class+init=info`: records initialized classes.
- `class+unload=info`: records unloaded classes.

To save to a file for later analysis:

```bash
java -Xlog:class+load=info,class+init=info,class+unload=info:file=class-lifecycle.log:time,uptime,level,tags \
     -jar app.jar
```

The `time`, `uptime`, `level`, and `tags` decorators add wall-clock time, time since JVM startup, log level, and tags. Logs can become very large in framework-heavy applications or long-running systems; enable them in reproduction environments, limit collection duration, or choose an appropriate log level.

### 2.2. Increasing Detail During Investigation

You can increase log verbosity for class loading or resolution on HotSpot:

```bash
java -Xlog:class+load=debug,class+resolve=debug,class+unload=info \
     -jar app.jar
```

Supported verbosity levels and tags depend on the JVM build. Verify actual tags and syntax with:

```bash
java -Xlog:help
```

If a log option is rejected, inspect the tag list on that exact JDK rather than guessing. Debug/trace logging can generate substantial output and add logging overhead.

### 2.3. Reading a Class Load Line

A class-loading log line on HotSpot typically contains the class name, loader info, and bytecode source. Exact formatting varies by JDK version, yet you can expect details such as:

- Binary name of the class, such as `java.lang.String` or `com.example.PluginEntry`.
- The class loader defining the class, sometimes with its name and internal identifier.
- Class source such as runtime module, class directory, JAR, or URL.
- Module-related details and timestamps.

When investigating, locate your specific application class and confirm it comes from the expected JAR or directory. If two same-named versions appear from different sources, identify the defining loader of each class. Identical class names do not prove they are the same runtime type.

A class load log shows the JVM defined the class. It does not necessarily mean the class was initialized or any of its methods were called. Cross-check `class+init` to pinpoint initialization timing.

## 3. Logging on JDK 8

JDK 8 lacks unified logging with `-Xlog` syntax. You can use:

```bash
java -verbose:class -jar app.jar
```

On HotSpot JDK 8, these diagnostic flags are also commonly used:

```bash
java -XX:+TraceClassLoading -XX:+TraceClassUnloading -jar app.jar
```

These are HotSpot- and version-dependent options. Verify them on the actual runtime. When writing operational runbooks, specify the JDK version clearly because JDK 9+ unified logging syntax cannot be applied verbatim to JDK 8.

## 4. Tracking Counters With ClassLoadingMXBean

The Java Management API provides `ClassLoadingMXBean`, an MXBean that tracks class counts in the JVM. You can obtain the bean via `ManagementFactory`:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingMetrics {
    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println("Currently loaded: "
                + bean.getLoadedClassCount());
        System.out.println("Total loaded since startup: "
                + bean.getTotalLoadedClassCount());
        System.out.println("Total unloaded since startup: "
                + bean.getUnloadedClassCount());
    }
}
```

The three metrics have distinct meanings:

| API | Meaning |
|---|---|
| `getLoadedClassCount()` | Number of classes currently considered loaded by the JVM |
| `getTotalLoadedClassCount()` | Total number of classes loaded since JVM startup, including unloaded ones |
| `getUnloadedClassCount()` | Total number of classes unloaded since JVM startup |

You can infer trends over time by sampling periodically. For instance, if total loaded classes climb steadily while unloaded classes remain nearly flat, check whether the application is creating new class loaders or generating classes dynamically. However, JVM-wide counters do not identify which class or loader is responsible.

### 4.1. Exporting Metrics Periodically

In a live service, these three values can be exposed as metrics to monitor over time:

```java
static void reportClassLoadingMetrics() {
    ClassLoadingMXBean bean =
            ManagementFactory.getClassLoadingMXBean();

    System.out.printf(
            "loaded=%d totalLoaded=%d unloaded=%d%n",
            bean.getLoadedClassCount(),
            bean.getTotalLoadedClassCount(),
            bean.getUnloadedClassCount());
}
```

Read trends alongside Metaspace usage, deployment/reload counts, active plugin counts, and class loader counts. A jump in loaded classes at startup or when loading a new module is normal. What warrants investigation is continuous growth across multiple cycles while the number of active components does not grow correspondingly.

## 5. Observing Class Loaders With jcmd

`jcmd` sends diagnostic commands to a running JVM. It is a useful tool for taking a point-in-time snapshot of class loader statistics.

First, list observable JVMs:

```bash
jcmd
```

Then use the application's process ID:

```bash
jcmd <pid> help
```

The exact command list depends on the JVM. On many modern HotSpot builds, relevant commands include:

```bash
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.classloaders
jcmd <pid> VM.class_hierarchy
```

- `VM.classloader_stats` provides per-class-loader statistics, such as defined class count and related metadata metrics.
- `VM.classloaders` displays the class loader hierarchy on supported versions.
- `VM.class_hierarchy` helps inspect loaded classes and inheritance hierarchies, useful when investigating loaded classes or type relationships.

Not every JVM implementation or JDK version supports all of these commands. Check first with `jcmd <pid> help` and view specific command help, for example:

```bash
jcmd <pid> help VM.classloader_stats
```

These commands are snapshots at the moment of execution. If a problem occurs only during a brief window, combine them with logs or JFR to capture the event sequence.

### 5.1. Reading Per-Loader Statistics

When inspecting statistics, look for:

- Which loader defines the most classes.
- Whether the number of loaders grows with each reload.
- Whether a loader persists long after its corresponding application/plugin has stopped.
- Whether metadata/class counts increase in lockstep with deployment counts.

Loader names may contain the implementation name and an internal identifier. Two loaders of the same class yet different instances are still two distinct loaders. Compare loader identities/identifiers across snapshots, not merely loader class names.

## 6. Using Java Flight Recorder to Observe Over Time

JFR collects runtime events with timestamps and metadata. Depending on the JDK, JVM implementation, and recording settings, a recording can include class load, class define, class unload events, and class loading statistics. JFR is helpful when you need to see which classes loaded during which time window and how that activity coincided with CPU, allocation, GC, or thread events.

### 6.1. Starting a Recording

For a running process, find the PID with `jcmd`, then start a recording:

```bash
jcmd <pid> JFR.start name=class-observe settings=profile duration=60s filename=class-observe.jfr
```

This tells the JVM to collect data for 60 seconds and write `class-observe.jfr`. Depending on the environment, relative file paths resolve against the process's working directory or per JFR rules; use an absolute path if you need to specify the exact output location.

To stop early or inspect active recordings:

```bash
jcmd <pid> JFR.check
jcmd <pid> JFR.stop name=class-observe
```

### 6.2. Reading a Recording

Use the `jfr` tool in the JDK:

```bash
jfr summary class-observe.jfr
jfr print --events jdk.ClassLoad,jdk.ClassUnload class-observe.jfr
```

Event names, fields, and default enabled states can differ by JDK version and recording settings. If expected events do not appear, check recording metadata and configuration rather than concluding no class loads/unloads happened. You can run:

```bash
jfr metadata class-observe.jfr
```

JFR helps correlate class load/unload events with GC, allocation, and thread activity. It does not automatically explain why a class loader is kept alive; combine loader statistics, heap dumps, or retention-path analysis when a leak is suspected.

## 7. Conditions for a Class to Be Unloaded

In typical JVMs, class unloading is tied to the lifecycle of the **defining class loader**. When a loader is no longer reachable from GC roots and no remaining references retain its loader data, the JVM can reclaim metadata of the classes defined by that loader during a GC cycle that supports class unloading.

Key points:

- A class defined by a custom class loader can be unloaded when that loader becomes eligible for reclamation.
- Multiple classes defined by the same loader are usually reclaimed together as a loader-data unit; do not assume individual classes unload independently while the loader stays alive.
- Closing a `URLClassLoader` releases JAR/URL resources held by the loader, yet does not by itself unload classes.
- Calling `System.gc()` is only a hint/request; it does not guarantee GC runs or classes unload immediately.
- Class unloading depends on the collector, JVM flags, and reachability state. Exact timing is not guaranteed.

Platform loaders such as bootstrap, platform, and application/system loaders usually persist for most of the process lifetime, so core classes and regular application classes stay loaded with those loaders. Unloading is more visibly observed with custom loaders used for plugins, web applications, scripting, or module reloading.

### 7.1. Closing a JAR Does Not Equal Unloading Classes

`URLClassLoader` implements `Closeable`. Calling `close()` closes open JARs and prevents the loader from opening new resources from managed URLs per the API contract. However, `Class` objects, instances, method handles, or other references can still keep the class loader alive. The JVM can only reclaim classes once the loader and its associated data become eligible for reclamation.

Example:

```java
try (var loader = new java.net.URLClassLoader(
        new java.net.URL[] { pluginJar.toUri().toURL() },
        ClassLoader.getSystemClassLoader())) {
    Class<?> pluginClass = Class.forName(
            "plugin.PluginEntry", true, loader);
    Object plugin = pluginClass.getDeclaredConstructor().newInstance();
    pluginClass.getMethod("run").invoke(plugin);
}
```

When the block exits, the loader is closed. However, if `plugin`, `pluginClass`, or an object created by the plugin was stored into a static cache of the application loader, the plugin loader can still be kept alive. Those references must be cleared before expecting class unloading.

## 8. Experiment: Observing Loading and Unloading a Plugin

This experiment needs a small plugin JAR and a host application. The goal is to observe a custom loader defining a class, closing the loader, dropping references, and watching unload logs.

### 8.1. Creating the Plugin

Create `plugin-src/plugin/PluginEntry.java`:

```java
package plugin;

public class PluginEntry {
    public PluginEntry() {
        System.out.println("PluginEntry constructed");
    }

    public void run() {
        System.out.println("Plugin is running");
    }
}
```

Compile and package:

```bash
javac -d plugin-classes plugin-src/plugin/PluginEntry.java
jar --create --file plugin.jar -C plugin-classes .
```

### 8.2. Host Loading the Plugin in an Isolated Scope

Create `PluginHost.java`:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class PluginHost {
    private static void runPlugin(Path jar) throws Exception {
        URL pluginUrl = jar.toUri().toURL();

        try (URLClassLoader loader = new URLClassLoader(
                new URL[] { pluginUrl },
                ClassLoader.getSystemClassLoader())) {

            Class<?> type = Class.forName(
                    "plugin.PluginEntry", true, loader);
            Object instance = type.getDeclaredConstructor().newInstance();
            type.getMethod("run").invoke(instance);

            System.out.println("Defining loader: " + type.getClassLoader());
        }
    }

    public static void main(String[] args) throws Exception {
        runPlugin(Path.of("plugin.jar"));
        System.out.println("Plugin loader scope has ended");
    }
}
```

Compile and run the host with the plugin JAR at the specified path:

```bash
javac PluginHost.java
java -Xlog:class+load=info,class+unload=info -cp . PluginHost
```

`PluginEntry` is defined by the new `URLClassLoader`. `PluginHost` is defined by the application loader. The two loaders serve different roles in the same process.

After `runPlugin` returns, local references to the loader, `Class`, and instance leave method scope. `URLClassLoader.close()` closes JAR resources. However, the exact time the JVM unloads `PluginEntry` is not guaranteed; an appropriate GC cycle and absence of any other reference keeping the loader alive may be required.

### 8.3. Testing Multiple Reloads

You can invoke `runPlugin` multiple times to create multiple independent loaders:

```java
for (int i = 0; i < 5; i++) {
    runPlugin(Path.of("plugin.jar"));
}
```

Each call creates a new `URLClassLoader`, so the same name `plugin.PluginEntry` can be defined multiple times by different loaders. Once an old loader becomes eligible for reclamation, `class+unload` logs can record the class being unloaded. Not seeing unload immediately does not prove a loader leak; GC might not have run yet or the collector might not have performed unloading at the moment of observation.

Do not run a loop creating thousands of loaders in production to "force" unloading. Run bounded tests, observe loader counts, unload counters, and Metaspace, and then stop the test process.

## 9. Class Loader Leaks and References Keeping Loaders Alive

A class loader leak happens when the loader of a retired module/plugin remains reachable from a longer-lived object. Because class metadata is tied to loader data, retaining the loader can prevent many classes and their metadata from being reclaimed.

Common retention sources:

| Reference Source | How It Retains the Class Loader |
|---|---|
| Static cache on application loader | Cache holds a `Class`, instance, lambda, or callback created by the plugin |
| Surviving thread | Thread holds a context class loader, `Runnable`, context, or stack frame belonging to the plugin |
| Thread context class loader (TCCL) | A shared worker thread sets TCCL to the plugin loader and fails to restore it before returning to the pool |
| `ThreadLocal` on shared worker | Thread-local value retains a plugin instance after the request/plugin finishes |
| Executor or scheduler | Pending tasks, periodic tasks, or thread factories hold plugin classes and loader |
| Globally registered listeners and callbacks | Long-lived registry retains a listener defined by the plugin |
| Unremoved shutdown hook or MBean | Runtime registry retains plugin objects or classes |
| JNI global reference | Native code holds a reference to an object/class on the Java heap |
| Reflection, method handles, or service registry | Long-lived structure holds a plugin `Class`, `Method`, provider, or instance |

### 9.1. Common TCCL Scenario

A request is processed by a shared worker thread. A framework temporarily sets the thread's context class loader to the plugin's loader to locate resources. If it fails to restore the previous loader after the request, the worker stays alive in the pool and retains the plugin loader via TCCL.

The safe pattern is saving the previous value and restoring it in `finally`:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(pluginLoader);
    handlePluginRequest();
} finally {
    thread.setContextClassLoader(previous);
}
```

Restoring TCCL does not replace stopping dedicated threads spawned by the plugin or removing listeners/caches. It only clears one of the reference paths that can retain the loader.

### 9.2. Warning Signs of a Class Loader Leak

- After each reload, the number of class loaders or currently loaded classes continues rising.
- Unloaded class counts fail to keep pace with loaded class counts even though plugins were stopped.
- Metaspace grows with redeploy count and does not drop after GC cycles with unloading.
- Thread dumps still show threads whose names, contexts, or stack traces relate to old plugins.
- Heap dumps show reference paths from static caches, executors, `ThreadLocal`, MBeans, or registries to `ClassLoader`.

A single metric is insufficient to conclude a leak. For example, total loaded classes rising is normal if the application continues activating new features. Compare live loader count, current loaded classes, unload count, Metaspace, and reload count over the same time window.

## 10. Combining Logs, JMX, jcmd, and JFR

Each tool answers a different question:

| Tool | Primary Question | Limitation |
|---|---|---|
| `-Xlog:class+load` | Which class was loaded, from what source, and when? | Logs can be huge; format depends on JVM |
| `-Xlog:class+init` | Which class was initialized? | Not complete linking information |
| `-Xlog:class+unload` | Which class was unloaded? | Not seeing unload right away does not prove a leak |
| `ClassLoadingMXBean` | What are current, total loaded, and unloaded class totals? | Global counters, not broken down per loader |
| `jcmd VM.classloader_stats` | How many classes does each loader define and how is metadata used? | Point-in-time snapshot; HotSpot/JDK-dependent |
| `jcmd VM.classloaders` | How are loaders structured relative to each other? | Not supported by every JVM |
| JFR | When did class load/unload events happen and what activity coincided? | Events/settings depend on version and configuration |
| Heap dump | Which object is holding a reference to the loader? | Large file, requires retention-path analysis |
| Thread dump | Which thread or context might be holding the loader? | Only a snapshot of thread state |

A practical investigation workflow:

1. Enable class load/unload logging during a reload reproduction window.
2. Sample `ClassLoadingMXBean` before and after each reload.
3. Run `jcmd <pid> VM.classloader_stats` to compare loader counts and defined classes.
4. Capture JFR if you need to correlate with GC, threads, allocations, and application activity.
5. If old loader counts do not drop, take a heap dump and trace reference paths from GC roots to the loader.
6. Check thread dumps, TCCL, `ThreadLocal`, executors, listeners, and static caches.
7. Fix reference ownership: stop threads, cancel tasks, remove listeners, clear caches, restore TCCL, and close loaders.
8. Repeat measurements across multiple reload cycles to confirm loader counts and Metaspace stabilize.

## 11. Misconceptions to Avoid

- **"A class load log means the static initializer ran."** Incorrect; use `class+init` to observe initialization.
- **"Resolution always happens right after loading."** The JVM can defer resolution until a reference is needed.
- **"Closing a URLClassLoader unloads all classes."** `close()` closes URL/JAR resources; unloading depends on reachability and GC.
- **"Calling `System.gc()` guarantees class unloading."** It is only a hint/request, not a guarantee.
- **"Not seeing unload logs immediately means a leak."** GC may not have run yet or may not have performed unloading.
- **"Two classes with the same name are the same class."** Class identity includes binary name and defining class loader.
- **"Class loader leaks only increase Java objects."** They can retain class metadata in Metaspace along with associated objects and structures.
- **"A single jcmd snapshot proves a leak."** You need time-series data and retention paths holding the loader.

## 12. Lab Exercise

1. Create `PluginEntry.java`, package it into `plugin.jar`, and run `PluginHost` from section 8.
2. Enable `-Xlog:class+load=info,class+unload=info` and identify the loader defining `plugin.PluginEntry`.
3. Add `-Xlog:class+init=info` to distinguish load time from initialization time.
4. Call `runPlugin` multiple times. Record loader counts and current loaded class counts via `ClassLoadingMXBean`.
5. Capture `jcmd <pid> VM.classloader_stats` before and after a reload sequence if supported by your JVM.
6. Capture a 60-second JFR recording and inspect the summary plus any class load/unload events contained in the recording.
7. Create a static variable in the host retaining the plugin's `Class<?>` after the loader closes. Observe why the old loader can remain alive. Then clear the reference and re-run the test.
8. Try leaving a worker thread's TCCL pointing to the plugin loader, then fix it by restoring TCCL in `finally`. Compare results across multiple cycles.

A single run is not required to show class unloading immediately. Your findings should explain the difference between a closed loader, a loader eligible for GC, and a class actually reported as unloaded by the JVM.

## Takeaways

Unified logging reports class loading, initialization, and unloading events; `ClassLoadingMXBean` provides aggregate counters; `jcmd` reveals class loader statistics and structure; JFR records timestamped events over time. Class unloading depends on the lifecycle of the defining class loader and an appropriate reclamation cycle. `URLClassLoader.close()` releases JAR resources but does not unload classes on its own. When suspecting a class loader leak, look for long-lived references such as static caches, threads, TCCL, `ThreadLocal`, executors, listeners, and JNI global references, then confirm with measurements across multiple reload cycles.
