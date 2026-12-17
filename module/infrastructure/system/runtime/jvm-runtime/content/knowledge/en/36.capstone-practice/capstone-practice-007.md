# Reproducing Heap, ThreadLocal, and Class Loader Leaks with Measured Data

A Java application can continuously grow its heap or metaspace even after requests finish and users no longer need the old data. Usually the cause is not a malfunctioning garbage collector, but a strong reference path still keeping objects alive: a static collection, a `ThreadLocal` on a long-lived thread, or an old class loader retained by a registry in a parent class loader.

In this capstone, we build a small lab to reproduce three retention patterns: a heap leak via a static collection, a `ThreadLocal` holding data on worker threads, and a class loader leak caused by a parent registry retaining `Class<?>`. After each run, we collect GC logs, JFR, heap dumps, class histograms, and class-loader statistics; inspect dominator trees and paths to GC roots; and then apply fixes and compare the measured data.

The goal is to distinguish high allocation from memory leaks, understand why objects remain reachable, find the exact retaining root, and verify the fix with repeatable measurements. The examples intentionally retain objects for investigation; run them only in a lab environment with bounded heap and disk space.

## 1. Learning Outcomes and Investigation Model

After this lab, you can:

- Distinguish heavy object allocation from continuously growing retained heap.
- Use GC logs and JFR to identify when heap/live set grows.
- Use heap dumps, dominator trees, and Path to GC Roots to locate retaining references.
- Recognize the reference chain `Thread -> ThreadLocalMap -> Entry.value`.
- Explain why `ThreadLocal.remove()` must execute on the exact thread owning the value.
- Recognize that `Class<?>`, instances, threads, TCCLs, or registries can keep a class loader alive.
- Understand why `URLClassLoader.close()` does not mean classes have been unloaded.
- Fix the retaining root and re-verify heap, class-loader counts, and GC behavior.

General workflow:

```mermaid
flowchart TD
    A[Run controlled workload] --> B[Collect GC logs and JFR]
    B --> C[Capture heap dump / histogram / classloader stats]
    C --> D[Compare live set and retained heap]
    D --> E[Follow reference path to GC root]
    E --> F[Identify retaining owner]
    F --> G[Fix lifecycle or reference]
    G --> H[Re-run same workload]
    H --> I{Live set / loader count stable?}
    I -- No --> E
    I -- Yes --> J[Record evidence and conclusion]
```

## 2. Preparing the Lab Environment

### 2.1 Tools

JDK 17 or newer is recommended, ideally using the same JDK build across all measurements. You need:

- `java`, `javac`, `jar` to build and run the lab.
- `jcmd` to collect heap info, histograms, heap dumps, JFR, and class-loader statistics.
- `jfr` to inspect recordings.
- HotSpot GC Unified Logging.
- Eclipse Memory Analyzer (MAT) or an equivalent heap-dump tool to inspect dominator trees and GC roots.

Verify runtime:

```bash
java -version
jcmd -h
jfr help
```

The diagnostic commands below use HotSpot syntax. Command names, events, and some output fields may vary by vendor/JDK; if a command is unavailable, check `jcmd <pid> help` and `jfr metadata` on your exact runtime.

### 2.2 Keeping Measurement Conditions Consistent

Run each scenario in a dedicated JVM so heap, JIT profiles, and GC history do not mix. Record:

- JDK vendor, version, and build.
- JVM flags, collector, and `-Xms`/`-Xmx`.
- Iteration count, payload size, and worker count.
- Start time, workload completion time, and dump capture time.
- Heap used/committed, GC count/time, class count, and class-loader count.
- Container CPU/memory limits if running inside a container.

Do not compare one run with a 256 MiB heap against another with a 1 GiB heap and draw conclusions purely from MB numbers. Use identical heap, collector, workload, and capture timing.

### 2.3 Lab Directory

Create an example layout:

```text
jvm-leak-lab/
  src/
    lab/LeakLab.java
  plugin-src/
    plugin/PluginMarker.java
  out/
  plugin-classes/
  recordings/
  dumps/
  logs/
```

The `out`, `plugin-classes`, `recordings`, `dumps`, and `logs` directories are strictly for the lab. Ensure sufficient disk space before creating heap dumps.

## 3. Building a Program to Reproduce Three Retention Patterns

### 3.1 Plugin Class Loaded by Its Own Class Loader

Create `plugin-src/plugin/PluginMarker.java`:

```java
package plugin;

public final class PluginMarker {
    public String name() {
        return "demo-plugin";
    }
}
```

This class has no dependencies on host application classes. That lets the lab use `ClassLoader.getPlatformClassLoader()` as parent and forces `URLClassLoader` to load `plugin.PluginMarker` itself.

### 3.2 LeakLab Program

Create `src/lab/LeakLab.java`:

```java
package lab;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class LeakLab {
    private static final List<byte[]> HEAP_ROOT = new ArrayList<>();
    private static volatile Object LAST_ALLOCATION;

    private static final ThreadLocal<List<byte[]>> REQUEST_DATA =
            ThreadLocal.withInitial(ArrayList::new);

    // Registry owned by the host/system class loader.
    // Retaining Class<?> defined by a plugin loader keeps that loader alive.
    private static final List<Class<?>> PLUGIN_TYPES = new ArrayList<>();

    private static final ExecutorService WORKERS =
            Executors.newFixedThreadPool(4);

    private LeakLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            throw new IllegalArgumentException(
                    "Usage: LeakLab <heap|heap-fixed|threadlocal|threadlocal-fixed|classloader|classloader-fixed> <count> [plugin.jar]");
        }

        String mode = args[0];
        int count = Integer.parseInt(args[1]);

        if ((mode.equals("classloader") || mode.equals("classloader-fixed"))
                && args.length < 3) {
            throw new IllegalArgumentException("ClassLoader mode requires plugin.jar path");
        }

        switch (mode) {
            case "heap" -> allocateHeap(count, true);
            case "heap-fixed" -> allocateHeap(count, false);
            case "threadlocal" -> runThreadLocal(count, true);
            case "threadlocal-fixed" -> runThreadLocal(count, false);
            case "classloader" -> runClassLoaders(Path.of(args[2]), count, true);
            case "classloader-fixed" -> runClassLoaders(Path.of(args[2]), count, false);
            default -> throw new IllegalArgumentException("Unknown mode: " + mode);
        }

        System.out.printf(
                "READY mode=%s pid=%d heapRoots=%d pluginTypes=%d%n",
                mode, ProcessHandle.current().pid(), HEAP_ROOT.size(), PLUGIN_TYPES.size());

        // Keep process alive so jcmd can attach and capture dumps.
        new CountDownLatch(1).await();
    }

    private static void allocateHeap(int count, boolean retain) {
        for (int i = 0; i < count; i++) {
            byte[] block = new byte[256 * 1024];
            block[0] = (byte) i;
            block[block.length - 1] = (byte) (i >>> 8);

            if (retain) {
                HEAP_ROOT.add(block);
            } else {
                // Keep only the last allocation to show earlier blocks
                // are no longer held in an unbounded collection.
                LAST_ALLOCATION = block;
            }
        }
    }

    private static void runThreadLocal(int itemsPerWorker, boolean leak)
            throws InterruptedException {
        int workerCount = 4;
        CountDownLatch ready = new CountDownLatch(workerCount);
        CountDownLatch hold = new CountDownLatch(1);

        for (int i = 0; i < workerCount; i++) {
            WORKERS.execute(() -> {
                try {
                    if (leak) {
                        processRequestsLeaking(itemsPerWorker);
                    } else {
                        processRequestsFixed(itemsPerWorker);
                    }
                    ready.countDown();
                    hold.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
        }

        // All four tasks keep workers alive so ThreadLocalMap remains observable.
        ready.await();
    }

    private static void processRequestsLeaking(int count) {
        List<byte[]> values = REQUEST_DATA.get();
        for (int i = 0; i < count; i++) {
            values.add(new byte[64 * 1024]);
        }
        // Intentionally missing REQUEST_DATA.remove().
    }

    private static void processRequestsFixed(int count) {
        try {
            List<byte[]> values = REQUEST_DATA.get();
            for (int i = 0; i < count; i++) {
                values.add(new byte[64 * 1024]);
            }
        } finally {
            // Must run on the same worker thread that called get()/set().
            REQUEST_DATA.remove();
        }
    }

    private static void runClassLoaders(Path pluginJar, int count, boolean leak)
            throws Exception {
        URL pluginUrl = pluginJar.toUri().toURL();

        for (int i = 0; i < count; i++) {
            try (URLClassLoader loader = new URLClassLoader(
                    new URL[]{pluginUrl}, ClassLoader.getPlatformClassLoader())) {
                Class<?> pluginType = loader.loadClass("plugin.PluginMarker");
                if (leak) {
                    PLUGIN_TYPES.add(pluginType);
                }
            }
            // close() closes JAR/URL resources of the loader; Class<?> in
            // PLUGIN_TYPES still keeps the class and defining loader alive when leak=true.
        }
    }
}
```

The program provides six modes:

| Mode | Behavior |
|---|---|
| `heap` | Retains every `byte[]` in static `HEAP_ROOT`. |
| `heap-fixed` | Retains only the last allocation in a volatile field. |
| `threadlocal` | Each worker accumulates payloads in a ThreadLocal without removing. |
| `threadlocal-fixed` | Clears the ThreadLocal on the worker itself after processing. |
| `classloader` | Parent registry retains `Class<?>` from each loader. |
| `classloader-fixed` | Does not retain classes in the registry; loaders can become unreachable. |

The code uses modern Java switch expression syntax and `ProcessHandle`; if running on an older JDK, switch to `if/else` and obtain the PID via OS tools.

### 3.3 Build the Lab

From `jvm-leak-lab`:

```bash
mkdir -p out plugin-classes recordings dumps logs
javac -d out src/lab/LeakLab.java
javac -d plugin-classes plugin-src/plugin/PluginMarker.java
jar --create --file plugin.jar -C plugin-classes .
```

On Windows PowerShell, create directories with `New-Item -ItemType Directory -Force`, then run the same `javac` and `jar` commands with Windows paths. Run each scenario in a separate terminal and keep the process alive until all data capture completes.

## 4. Enabling JVM Observation

### 4.1 GC Log and Class Unloading Log

Run a scenario with bounded heap and Unified Logging:

```bash
java \
  -Xms128m -Xmx256m \
  -XX:+UseG1GC \
  -Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags \
  -Xlog:class+unload=info:file=logs/class-unload.log:time,uptime,level,tags \
  -cp out lab.LeakLab heap 400
```

`heap 400` retains roughly 100 MiB of payload before object/list overhead. This is enough to show a clear difference on a 256 MiB heap, though you should still monitor actual usage. Do not raise count unboundedly; stop the scenario if the heap nears its limit or the machine comes under memory pressure.

Other modes:

```bash
java -Xms128m -Xmx256m -XX:+UseG1GC -Xlog:gc*:file=logs/threadlocal-gc.log:time,uptime,level,tags -cp out lab.LeakLab threadlocal 250

java -Xms128m -Xmx256m -XX:+UseG1GC -Xlog:gc*:file=logs/classloader-gc.log:time,uptime,level,tags -Xlog:class+unload=info:file=logs/class-unload.log:time,uptime,level,tags -cp out lab.LeakLab classloader 300 plugin.jar
```

Each thread-local worker retains 250 × 64 KiB, roughly 16 MiB of payload; four workers retain roughly 64 MiB of payload, excluding list and object overhead. Class-loader mode creates 300 loaders and 300 independent definitions of `PluginMarker`.

### 4.2 Identifying PID and JVM Flags

The program prints a `READY` line with its PID. You can double-check with:

```bash
jcmd -l
ps -p <pid> -o pid,nlwp,%cpu,%mem,rss,etime,args
jcmd <pid> VM.flags
jcmd <pid> VM.info
```

Use only the exact PID of the scenario being measured. If multiple JVMs are running on the machine, record mode and start time to avoid taking dumps from the wrong process.

### 4.3 Starting JFR

After the process prints `READY`:

```bash
jcmd <pid> JFR.start name=capstone settings=profile filename=recordings/capstone.jfr
```

Run the planned workload, then dump the recording:

```bash
jcmd <pid> JFR.dump name=capstone filename=recordings/capstone.jfr
jcmd <pid> JFR.stop name=capstone
jfr summary recordings/capstone.jfr
```

Read event metadata and selected useful events:

```bash
jfr metadata recordings/capstone.jfr
jfr print --events jdk.ObjectAllocationSample,jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ClassLoad,jdk.ClassUnload recordings/capstone.jfr
```

Event lists vary by JDK and recording settings. If an event does not appear, inspect `jfr metadata` and recording configuration; do not conclude an event never occurred simply because the profile did not record it.

JFR allocation sampling indicates notable allocation sites by sampling, not an exact inventory of all live objects. To find which objects remain retained and what keeps them alive, you need a heap dump.

### 4.4 Capturing Histograms and Heap Dumps

Take before and after snapshots using:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump dumps/heap-after.hprof
```

`GC.heap_dump` can cause noticeable pauses and requires disk space close to the heap dump size. Histograms/heap dumps may trigger GC activity depending on command and options. Record capture timestamps to correlate with GC logs.

If you need multiple checkpoints, name files by scenario and timing—for instance, `heap-before.hprof`, `heap-after-100.hprof`, `heap-after-fix.hprof`. Never overwrite prior dumps.

### 4.5 Thread Dumps and Class-Loader Statistics

```bash
jcmd <pid> Thread.print -l
jcmd <pid> VM.classloader_stats
```

Thread dumps confirm workers are alive, their waiting states, and thread counts. They normally do not display object contents inside `ThreadLocalMap`; heap dumps are the right source to trace values. `VM.classloader_stats` helps compare class/loader counts and memory chunks per class loader in HotSpot.

## 5. Scenario A — Heap Leak via a Static Collection

### 5.1 Mechanism

In `heap` mode, each iteration allocates a 256 KiB `byte[]` and adds it to static `HEAP_ROOT`. Static fields are held by the class loaded by the application class loader; that class lives for the lifetime of the process. Every array in the list remains reachable from a GC root.

```text
GC Root: LeakLab class / static field
  -> HEAP_ROOT (ArrayList)
     -> elementData[]
        -> byte[256 KiB]
        -> byte[256 KiB]
        -> byte[256 KiB]
        -> ...
```

GC cannot reclaim those arrays because valid strong references remain. This is a memory leak in the sense that the application retains data longer than needed, even though no object is technically "lost" from the heap.

### 5.2 Running and Collecting Data

```bash
java -Xms128m -Xmx256m -XX:+UseG1GC \
  -Xlog:gc*:file=logs/heap-leak-gc.log:time,uptime,level,tags \
  -cp out lab.LeakLab heap 400
```

Once ready, capture `GC.heap_info`, `GC.class_histogram`, JFR, and a heap dump. Then wait briefly or run a controlled allocation amount in a separate run and take the next snapshot.

In MAT:

1. Open the heap dump.
2. Inspect the Histogram and look for `[B` (byte arrays).
3. Open the Dominator Tree, sorted by Retained Heap.
4. Locate `LeakLab` or `HEAP_ROOT` and inspect its retained set.
5. Use Path to GC Roots to trace from a large array back to the static list.

`Shallow Heap` is the direct size of an object itself; `Retained Heap` is the heap freed if that dominator object and its retained set became unreachable. A tiny `ArrayList` has a small shallow size yet can dominate hundreds of MiB of arrays.

### 5.3 Expected Data

With 400 × 256 KiB payloads, retained payload bytes total roughly 100 MiB. Actual heap also contains list backing arrays, object headers, runtime metadata, and other data. When GC runs, post-collection used heap tends to keep climbing because the arrays remain reachable.

### 5.4 Fixing It

If the list is only a temporary buffer, do not retain all payloads:

```java
private static void processWithoutRetention(int count) {
    for (int i = 0; i < count; i++) {
        byte[] block = new byte[256 * 1024];
        block[0] = (byte) i;
        LAST_ALLOCATION = block;
    }
}
```

If the list is an intentional cache, bound its capacity, apply an eviction policy, and enforce expiration rules. Calling `clear()` or removing entries is only valid when lifecycle semantics confirm data is no longer needed; do not wipe active request caches just to make heap graphs drop.

After fixing, run `heap-fixed` with identical count and flags. Post-GC heap should remain much more stable; allocation rate can still be high because the program continues creating arrays, yet live set does not grow with iteration count.

## 6. Scenario B — ThreadLocal Retaining Data on Worker Threads

### 6.1 Where Does ThreadLocal Store Values?

`ThreadLocal` does not keep one global map containing all values. Each `Thread` owns its own `ThreadLocalMap`. Calling `REQUEST_DATA.get()` on a worker stores the value inside that worker's map.

In `threadlocal` mode, each worker accumulates multiple payloads into a list inside its ThreadLocal and then waits on a latch. Because the thread pool and workers stay alive, the values remain reachable:

```text
GC Root: live worker Thread
  -> threadLocals
     -> ThreadLocalMap.table
        -> Entry.value
           -> ArrayList<byte[]>
              -> byte[64 KiB] ...
```

In common implementations, the key of `ThreadLocalMap.Entry` is a weak reference to `ThreadLocal`, while `value` remains a strong reference. If the key is reclaimed, the entry becomes stale; the value can still remain retained until `ThreadLocalMap` cleans up stale entries during subsequent operations. This is why creating temporary ThreadLocals and forgetting `remove()` can cause retention.

### 6.2 Two Common Failure Patterns

**Pattern 1: A static ThreadLocal retains the last context on long-lived threads.** The key stays alive via the static field, while worker threads retain values after requests finish. With a single value, retention is bounded by worker count, yet it can still hold request/user/session objects longer than intended.

**Pattern 2: Values accumulate or ThreadLocal keys are lost.** If the value is a growing collection, retained data scales with requests. If code creates a new ThreadLocal key every time, weak keys may vanish while values linger in stale entries awaiting map cleanup.

### 6.3 Why Thread Pools Prolong the Issue

Thread pools reuse platform threads. Finishing a task does not terminate the worker thread. Because the worker keeps living, ThreadLocal values can persist across many requests. That is why request-scoped context code must clear state before returning workers to the pool.

### 6.4 Fixing with try/finally and Removing on the Right Thread

Recommended pattern:

```java
private static final ThreadLocal<RequestContext> CONTEXT = new ThreadLocal<>();

void handle(Request request) {
    try {
        CONTEXT.set(buildContext(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

`remove()` must run on the exact thread that called `set()`. Calling `CONTEXT.remove()` from a coordinator/main thread does not clear entries on worker threads. If a task has multiple return or exception paths, place cleanup inside `finally` so it is never skipped.

Do not store entire request bodies, session graphs, or large objects in ThreadLocals when only a few small fields are needed. Consider passing context explicitly as parameters whenever possible.

### 6.5 Verification

In the heap dump, locate `java.lang.Thread`, `threadLocals`, `ThreadLocalMap$Entry`, `value`, and trace down to `ArrayList` and `byte[]`. Use Path to GC Roots to identify which worker holds the list. Thread dumps confirm workers are alive and waiting, while heap dumps show the exact structures retaining values.

Run `threadlocal-fixed` with the same worker count and payload. Once the helper returns, `remove()` has executed on each worker; the threads still exist, yet `ThreadLocalMap` no longer retains the task payload lists.

## 7. Scenario C — Class Loader Leak

### 7.1 Class Loader Lifecycle

A class is defined by a specific class loader. Two classes with the same binary name defined by two different loaders are two distinct runtime classes. Once a plugin loader becomes unreachable, classes it defined can be unloaded during a GC cycle that supports class unloading.

For a class loader to become eligible for unloading, there must be no strong references to the loader, any class it defined, or any object retaining the loader/class. Calling `close()` alone does not satisfy this condition.

### 7.2 Retaining Root in the Lab

`classloader` mode creates a new `URLClassLoader`, loads `plugin.PluginMarker`, adds `Class<?>` to the host's static `PLUGIN_TYPES`, and closes the loader.

```text
GC Root: application/system class loader
  -> LeakLab.PLUGIN_TYPES (static)
     -> Class<?> plugin.PluginMarker
        -> defining ClassLoader (URLClassLoader)
           -> loaded class metadata
```

`Class<?>` retains its defining class loader. Because the parent/system loader retains the registry, the plugin loader cannot be reclaimed. Across iterations, loader counts and defined class counts climb; metaspace/class metadata may grow as well.

### 7.3 close() Is Not unload()

`URLClassLoader.close()` closes JAR/file handles and prevents the loader from opening further resources from closed URLs per its contract. Already-defined classes remain alive until the loader becomes unreachable and the JVM performs class unloading. Therefore, closing a URLClassLoader is I/O resource cleanup, not a class-unloading command.

### 7.4 Observing Class Loaders

```bash
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_histogram
```

Compare class loader counts, class counts, and metaspace/chunk usage before and after the workload. In class unload logs, look for unloading entries for `plugin.PluginMarker` when loaders are finally reclaimed. Output names and formats vary by JDK.

JFR can record class load/unload events and class-loader statistics depending on recording settings. Use `jfr metadata` to confirm which events are present in your JDK.

### 7.5 Fixing via Lifecycle Unregistration

When stopping a plugin, the host must drop all parent-owned references before discarding the loader:

```java
void unloadPlugin(ClassLoader loader, Class<?> pluginType) throws Exception {
    // Example: remove from host registry/cache.
    PLUGIN_TYPES.remove(pluginType);

    // Then close URLClassLoader resources.
    if (loader instanceof URLClassLoader urlLoader) {
        urlLoader.close();
    }
}
```

This snippet illustrates the general order. In real applications, release every reference, not just one registry. Check:

- Plugin instances stored in host caches or static collections.
- Listeners registered on event buses or callback registries.
- Plugin-created threads and `Thread` context class loaders (TCCL).
- `ThreadLocal` values on worker threads.
- Unstopped executors, timers, or scheduled tasks.
- Registered JDBC drivers, logging plugins, MBeans, or service providers.
- Shutdown hooks, callbacks, reflection `Method`, `MethodHandle`, or proxy classes.
- Framework caches holding plugin `Class`, `ClassLoader`, or metadata.

Threads spawned by a plugin can inherit the plugin's context class loader. As long as such threads stay alive, the loader can remain reachable even after class registries are cleared. Stop threads, reset context class loaders, or shut down executors according to your lifecycle design.

### 7.6 Verifying Unload

Run `classloader-fixed` with the same plugin JAR and iteration count. Capture class-loader statistics before and after, then request a GC in the lab if needed:

```bash
jcmd <pid> GC.run
```

`GC.run` is a diagnostic GC request, not a guarantee that every class loader will unload immediately, and should not be called routinely in production. Inspect `class-unload.log` and `VM.classloader_stats` afterward. If loaders persist, return to the heap dump and inspect Path to GC Roots.

## 8. Reading Heap Dumps with Dominator Trees and GC Roots

### 8.1 Shallow Size and Retained Size

- **Shallow size:** memory directly occupied by an object itself, excluding objects it references.
- **Retained size:** total memory of objects reachable only through that dominator; if the dominator disappears and no other root paths exist, the retained set can be freed.
- **Dominator:** object A dominates B if every path from GC roots to B passes through A.

A small object like an `ArrayList` or registry can retain hundreds of MiB of payloads. Sorting by shallow size alone often misses the true owner; the dominator tree usually surfaces the objects retaining the most memory.

### 8.2 Path to GC Roots

For a suspicious object, trace backward to a GC root and note every edge:

1. Is the root a static field, live thread, JNI global reference, or runtime structure?
2. Which intermediate objects hold the payload?
3. Which owner is responsible for ending the lifecycle?
4. Why has the owner not released the reference after the request/plugin ended?
5. Where and on which thread should cleanup occur?

In MAT, use `Path to GC Roots` and exclude weak/soft/phantom references when focusing on strong retention. Read the full chain, not only the terminal object.

### 8.3 Signatures of the Three Scenarios

| Scenario | Typical Dominator / Root | Retained Objects |
|---|---|---|
| Heap static list | `LeakLab.HEAP_ROOT` or `ArrayList.elementData` | Many `[B` (byte arrays). |
| ThreadLocal | `Thread.threadLocals` → `ThreadLocalMap$Entry.value` | Lists and payloads owned by worker threads. |
| Class loader | `LeakLab.PLUGIN_TYPES` → `Class<?>` → defining loader | Class metadata and objects belonging to plugin loaders. |

If a dump shows multiple root paths, an object may be held by multiple owners. Clearing one reference is insufficient if another strong reference path remains.

## 9. Reading GC Logs, JFR, and Histograms Together

### 9.1 GC Logs Reveal Post-Collection Heap

In GC logs, monitor:

- Heap used before/after GC.
- Whether old generation / live set climbs across cycles.
- Young/Full GC frequency and duration.
- Pause durations and concurrent work.
- Allocation pressure and signs of evacuation/allocation failures.

If used heap drops after GC and climbs rapidly again due to short-lived allocations, that may be churn. If post-GC heap across equivalent collections keeps climbing over time, search for retained objects.

### 9.2 JFR Reveals Where Allocation Happens

In JFR, inspect allocation samples to locate methods/packages creating objects, GC events to place collection markers, and class load/unload events to track loaders. JFR answers "where and when are allocations coming from?"; heap dumps answer "which objects are alive and what retains them?".

Never conclude a memory leak solely from high allocation samples. A workload with a high allocation rate whose objects die quickly can have a flat live set and only generate GC pressure.

### 9.3 Histograms Reveal Which Classes Grow

Capture histograms at multiple timestamps and compare instance counts and bytes by class. Example signals:

- `[B` climbing sharply: byte arrays retained or high allocation churn.
- `ArrayList` and backing arrays climbing: collections/caches may be accumulating.
- `ThreadLocalMap$Entry` or payload classes climbing: inspect ThreadLocals and worker lifetimes.
- Plugin classes alongside class loader counts climbing: inspect plugin unload lifecycles.

Histograms do not show the full retaining owner; use heap dumps to confirm reference chains.

## 10. Sample Measured Data and Interpretation

The table below is **illustrative data** for practicing trend analysis, not benchmark results measured on the learner's machine. When practicing, replace it with actual figures from your lab's GC logs, histograms, and heap dumps.

| Scenario | Post-Warmup | Post-Workload, Pre-GC Snapshot | Post-GC Under Same Conditions | Interpretation |
|---|---:|---:|---:|---|
| Heap static list — heap used | 42 MiB | 145 MiB | 143 MiB | Payloads remain reachable via the static list. |
| Heap fixed — heap used | 42 MiB | 48 MiB | 44 MiB | Allocation occurred, yet most blocks are no longer retained. |
| ThreadLocal leak — heap used | 43 MiB | 110 MiB | 108 MiB | Four live workers retain lists inside ThreadLocalMap. |
| ThreadLocal fixed — heap used | 43 MiB | 111 MiB | 45 MiB | `remove()` ran on workers; GC reclaimed unreachable payloads. |
| ClassLoader leak — loader count | 12 | 312 | 312 | Parent registry retains `Class<?>` and defining loaders. |
| ClassLoader fixed — loader count | 12 | 312 during load | Near baseline after unload | Loaders became unreachable; GC/class unloading required to reclaim. |

### 10.1 Why Live Heap and RSS Differ

Heap dumps and histograms reflect objects on the Java heap. RSS also includes committed/resident heap pages, metaspace, code cache, thread stacks, direct buffers, JNI/native memory, mapped files, and shared pages. Consequently:

- Lower live heap does not guarantee RSS drops immediately.
- Class loader unloading can shrink metaspace after GC/class unloading runs; the OS may retain committed pages for reuse.
- ThreadLocal cleanup can reduce retained heap, yet thread stacks remain because the worker pool is still alive.
- High RSS does not automatically prove a Java heap leak; check native memory and cgroup metrics.

### 10.2 Proper Comparison Method

1. Capture baseline after warm-up with identical flags.
2. Run the same request/iteration count and payload size.
3. Capture histogram/heap dump after the workload.
4. Perform cleanup per the proper owner lifecycle.
5. Give the runtime a chance to execute GC/class unloading; do not treat `System.gc()` as a guarantee.
6. Re-capture the same metrics.
7. Compare live set, retained heap, loader count, and GC behavior, recording RSS separately.

## 11. Expected Before-and-After Results

| Evidence | Before Fix | After Fix |
|---|---|---|
| Heap after equivalent GCs | Climbs with workload. | Stabilizes around required live set. |
| Dominator tree | Static list/ThreadLocal/registry retains payloads. | Old owner's retained set disappears or stays bounded. |
| ThreadLocal | Worker threads retain values after requests. | `remove()` runs on workers; values gone from map. |
| Class loader | Loader count climbs without dropping. | Loaders can unload once all strong references are dropped. |
| Class unloading log | Few/no unloads for retained plugin loaders. | Class unloads appear once loaders are unreachable and suitable GC runs. |
| Allocation rate | May be high. | May stay high; fixing leaks does not necessarily reduce allocation. |
| GC frequency | May rise due to large live set or churn. | May drop if retained heap shrinks; depends on workload. |

A good fix does not necessarily reduce every metric. For example, replacing an unbounded cache with a bounded cache can stabilize live heap while leaving allocation rate unchanged. Evaluate against the goals and evidence for each leak type.

## 12. Extended Exercises

### Exercise 1: Distinguishing Churn from Leaks

Replace heap mode with a workload that allocates payloads and immediately drops references. Capture JFR allocation samples and multiple post-GC histograms. Explain why allocation rate can be high while live set remains steady.

### Exercise 2: ThreadLocal Stale Keys

Create a local ThreadLocal key inside a task, `set()` a large payload, and let the key go out of scope without calling `remove()`. Keep the worker alive. Capture a heap dump and locate a `ThreadLocalMap$Entry` whose key is cleared while its value persists. Observe that stale entries can be cleaned up during later map operations; do not assume deterministic cleanup timing.

### Exercise 3: Class Loader Retained by a Thread

After removing `PLUGIN_TYPES`, spawn a thread whose `contextClassLoader` points to the plugin loader and keep the thread alive. Verify the loader remains in `VM.classloader_stats`. Stop the thread and restore TCCL to an appropriate loader; re-run and observe class unloading.

### Exercise 4: Multiple Retention Paths for One Plugin

Have the plugin register a listener, MBean, or JDBC driver. Remove only the class from `PLUGIN_TYPES` and capture a dump. Find the remaining root, implement the corresponding cleanup, and demonstrate that the loader can unload.

### Exercise 5: Comparing G1 and ZGC

Run the same workload under both collectors if supported by your JDK. Compare pauses, GC CPU, live heap, and throughput. Never conclude that a collector fixes a memory leak: a collector can alter GC timing and symptoms, but it cannot remove strong references kept by broken lifecycles.

## 13. Common Investigation Errors

| Symptom / Hasty Conclusion | What to Verify |
|---|---|
| High heap used means a leak. | Compare live heap after equivalent collections and inspect retained paths. |
| Large allocation samples prove a leak. | Allocation may be churn; check whether objects stay alive. |
| `System.gc()` runs and heap does not drop; GC is broken. | Objects may still be reachable; GC does not reclaim strongly referenced objects. |
| Called `ThreadLocal.remove()` on main thread, yet workers still hold values. | `remove()` only removes the entry for the calling thread. |
| ThreadLocal key was GC'd so value is definitely gone immediately. | Entry key is weak, value is strong; stale entries can linger until map cleanup. |
| `URLClassLoader.close()` finished so classes are unloaded. | Closing resources does not drop strong references to classes/loaders. |
| Clearing the static registry is enough to unload a plugin. | Threads, TCCLs, listeners, MBeans, JDBC drivers, ThreadLocals, and caches may still retain the loader. |
| Class loader count hasn't dropped immediately, so the leak remains. | Unloading requires loader unreachability, GC, and class unloading; check root paths and logs. |
| RSS didn't shrink after heap dropped, so the fix failed. | RSS includes native/committed/shared memory and does not necessarily shrink immediately. |
| Heap dump shows no huge individual object, so no leak exists. | The leak may be an object graph of many small nodes; inspect dominator/retained sizes and classloader metadata. |

## 14. Capstone Completion Checklist

### Preparation and Reproduction

- [ ] Recorded JDK vendor/version, collector, and heap limits.
- [ ] Built `LeakLab` and plugin JAR.
- [ ] Ran heap leak, ThreadLocal leak, and class loader leak separately.
- [ ] Captured GC logs, JFR, histograms, heap dumps, and class-loader statistics.
- [ ] Recorded PID, iteration count, payload size, and capture timestamps.

### Analysis

- [ ] Determined whether post-GC live set increased.
- [ ] Identified classes/arrays with large retained heap.
- [ ] Documented Path to GC Roots for each scenario.
- [ ] Pinpointed the owner responsible for releasing references.
- [ ] Distinguished heap, metaspace, and RSS.

### Fixing and Verification

- [ ] Bounded or cleared static collections according to lifecycle.
- [ ] Called `ThreadLocal.remove()` inside `finally` on the exact worker thread.
- [ ] Unregistered plugin references, stopped threads/tasks, and closed loaders.
- [ ] Re-ran the same workload with identical JVM flags.
- [ ] Compared live heap, retained heap, ThreadLocalMap, loader count, and class-unload logs.
- [ ] Preserved before/after evidence and documented measurement limitations.

## 15. Technical Summary

- Java memory leaks typically involve objects remaining reachable via strong references when no longer needed.
- A high allocation rate does not mean a leak; post-GC live set and retained heap show whether objects are held.
- Static collections can form long-lived GC root paths retaining entire payloads.
- `ThreadLocal` values reside in per-thread maps; thread pools reuse workers, so values can outlive individual requests.
- `ThreadLocal.remove()` must execute on the thread that owns the value, typically inside `finally`.
- ThreadLocal keys are weak references in standard implementations, while values are strong references; stale entries can retain values until map cleanup.
- Classes are defined by specific loaders; `Class<?>`, instances, threads, TCCLs, or registries can keep a loader alive.
- `URLClassLoader.close()` closes resources without forcing class unloading.
- Class unloading can occur only once the loader and all dependent classes/objects become unreachable and GC/class unloading runs.
- JFR allocation samples identify where objects are allocated; GC logs reveal collection trends; heap dumps and dominator trees pinpoint retaining owners.
- `VM.classloader_stats`, class histograms, and class-unload logs help verify class loader lifecycles.
- Fixes must release the right reference on the right owner and thread; merely enlarging the heap or switching collectors does not resolve the root cause.
- Results must be verified using identical workloads, flags, and comparable before/after snapshots.

The capstone is complete when each scenario has three pieces of evidence: a measured trend, a GC root reference path explaining why objects stayed alive, and a re-run demonstrating that cleanup stabilized or eliminated the retained set. Conclusions must distinguish heap objects, class metadata, and process RSS while clearly stating what JFR, GC logs, heap dumps, and class-loader statistics can and cannot prove.

## 16. References

- [Java SE API — ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html) — semantics of `get`, `set`, and `remove`.
- [Java SE API — URLClassLoader](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLClassLoader.html) — lifecycle and `close()`.
- [JDK Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html) — analyzing Java Flight Recorder recordings.
- [JDK Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — recordings and event data.
- [Eclipse Memory Analyzer](https://eclipse.dev/mat/) — heap dumps, dominator trees, and leak analysis.
