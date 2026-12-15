# Hidden Class Lifecycle: Distinguishing the Java Heap and HotSpot Metaspace

> **Context:** Java 15 standardized hidden classes via JEP 371 and `MethodHandles.Lookup.defineHiddenClass`. They remain an official API on modern JDKs. This lesson explains **which data resides on the heap and which belongs to Metaspace**, why creating many hidden classes can increase memory consumption via **two different mechanisms**, and when a hidden class can be unloaded by the JVM. **Metaspace is a HotSpot term/design**, whereas the Java Virtual Machine Specification does not require every JVM to use a native memory region with that exact name.

## 1. Short answer: heap holds objects, Metaspace holds class metadata

A hidden class is a **real class at runtime**. When defining it, the JVM must store **information describing the class**. If instances of the hidden class are created, the JVM must also allocate **objects**. These two groups typically belong to two different regions in **HotSpot**.

| Perspective | Java heap | HotSpot Metaspace |
| --- | --- | --- |
| Purpose | Holds **Java objects and arrays** | Holds **class metadata** managed by HotSpot |
| Examples related to hidden classes | Instances of the hidden class; arrays that are fields of instances; `byte[]` holding class-file bytes; `Class<?>` mirror in HotSpot; `Lookup`/`MethodHandle` objects | Metadata structures describing classes, methods, runtime constant pools, and linkage info managed by the VM |
| Allocation style | Java object memory region managed by the garbage collector | **Native/off-heap** memory managed by HotSpot's Metaspace allocator |
| Reclamation trigger | GC determines objects are no longer reachable | **Class unloading** allows the VM to free/recycle metadata; GC and VM policies affect timing |
| Common limit | `-Xmx` (maximum heap size) | `-XX:MaxMetaspaceSize` (HotSpot Metaspace limit if configured) |
| Common error | `OutOfMemoryError: Java heap space` | `OutOfMemoryError: Metaspace` or errors related to class metadata space |
| Observation tools | Heap histogram/dump, `GC.heap_info`, JFR/JMX | `VM.metaspace`, `VM.classloader_stats`, NMT, class load/unload logs |
| What cannot be inferred | Heap shrinking does not prove classes were unloaded | Metaspace shrinking does not prove all related objects on the heap are gone |

**Key point:** class metadata is not the instances of a class. A class is defined **once**, yet can have **millions of instances**. Conversely, a program can generate **many different classes** where each class has only one instance or none at all. These two growth patterns produce different memory consumption profiles.

Do not use formulas like "one class = one heap object" or "one instance = a new chunk of Metaspace." Class metadata and instances have related but non-identical lifecycles.

## 2. Four entities when calling `defineHiddenClass`

Conceptual example:

~~~java
byte[] classFileBytes = ...; // compiled class file
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(classFileBytes, false);
Class<?> hiddenType = hiddenLookup.lookupClass();
~~~

This is an **illustrative snippet**, not a self-running file. In modern HotSpot, recognize:

1. **`byte[] classFileBytes`:** a Java byte array on the **heap**. It is the **input** to the API, not the entire runtime memory the class later uses. After the class is defined, keeping a copy of a large `byte[]` in a cache can continue consuming **heap** independently of class metadata.
2. **Metadata of the hidden class:** the VM builds runtime structures needed to define methods, fields, interfaces, constant pools, and linkage. On HotSpot, this metadata resides in **Metaspace/native memory**; its size does not simply equal the byte count of the `.class` file.
3. **`Class<?> hiddenType`:** a **Java object** representing the class at runtime; on HotSpot, this Java mirror is an object on the **heap** connected to VM metadata. Do not assume that because `Class<?>` lives on the heap, all metadata also lives on the heap.
4. **`hiddenLookup`, method handles, and instances:** the Java objects to which the program holds references consume **heap**; some additional runtime resources may live in other VM regions. They can also **keep the hidden class alive** through reference chains.

Continuing further:

~~~java
MethodHandle constructor =
        hiddenLookup.findConstructor(
                hiddenType, MethodType.methodType(void.class));
Object instance = constructor.invoke();
~~~

`instance` is a Java object. Its object fields, such as `byte[] payload`, also live on the heap. Meanwhile, the **metadata defining the instance's class** still belongs to the class metadata region.

### Conceptual diagram

~~~text
Java HEAP                              HOTSPOT METASPACE / NATIVE
┌────────────────────────────────┐     ┌────────────────────────────┐
│ byte[] classFileBytes           │     │ hidden class metadata      │
│ Class<?> hiddenType ─────────────┼────>│ method/field descriptors   │
│ Lookup hiddenLookup             │     │ runtime constant pool...   │
│ MethodHandle constructor        │     └────────────────────────────┘
│ instance ──> byte[] payload      │
│ other objects/caches            │     Other regions, e.g. Code Cache:
└────────────────────────────────┘     │ JIT-compiled machine code  │
                                       └────────────────────────────┘
~~~

The diagram only shows **roles**, not an actual JVM address map. For instance, the **Code Cache** for JIT-compiled machine code on HotSpot is a separate region and should not be unconditionally lumped into either the heap or Metaspace class metadata.

## 3. Why distinguish `Class<?>` from class metadata?

Java code sees `Class<?>` through `hiddenLookup.lookupClass()`, `object.getClass()`, or reflection APIs. It is easy to assume there is just one object and GC will reclaim everything like any other object.

In reality on HotSpot:

- `Class<?>` is the **class reflection mirror object** that Java code can hold.
- The JVM maintains VM-level metadata describing class structure for verification/linking, dispatch, and lifecycle management.
- A **reachable** `Class<?>` Java object can prevent the corresponding class from unloading, even when the Java application has no instances left.
- A method handle, `Lookup`, call site, or another cache can retain class information **indirectly**, giving the class a reason to stay alive.
- Even if the application no longer holds `Class<?>` directly, a live instance or another reference chain can still require the class to be kept.

Therefore, do not ask only "how many hidden class instances exist?" when investigating class metadata. A cache holding thousands of `Class<?>`/`MethodHandle` entries can keep many classes alive even with zero active business objects.

**Do not confuse `String.getClass()` with obtaining a copy of metadata.** Those APIs return the class mirror/reference; they do not create a new runtime class.

## 4. How default hidden classes and named classes differ in unloading

### 4.1. Named classes: more tightly bound to the defining class loader

A named class defined through a normal class loader has a strong lifecycle relationship with its **defining loader**. Under the class unloading model, it can only be unloaded when its defining loader becomes reclaimable, along with related conditions. With an **application class loader** that lives for almost the entire run, many named classes are kept long-term.

This does not mean Java never unloads named classes: a plugin system using **short-lived class loaders** can unload a group of classes together with their loader when no references prevent reclamation.

### 4.2. Default hidden classes: can unload even while the loader is alive

According to the Javadoc for `Lookup.defineHiddenClass`, **by default** a hidden class can be unloaded **even when the class loader recorded as its defining loader remains reachable**.

This is why hidden classes are useful in runtimes that generate **many short-lived classes**, such as certain code-generation strategies. The VM can free metadata of unneeded hidden classes without having to discard the entire loader.

**However, "can be unloaded" is not "will be unloaded immediately":**

- If instances, the `Class<?>` mirror, `Lookup`, method handles, or retaining references remain, the class is not yet eligible for reclamation.
- Once relevant references are gone, the VM/GC **still decides when** to perform unloading.
- There is no guarantee that calling `System.gc()` will immediately unload the class.
- Losing a reference to a `Class<?>` variable in **one method** does not prove all caches, call sites, or internal resources have released the class.

### 4.3. `ClassOption.STRONG`: lifecycle like a named class's relationship with its loader

Creation:

~~~java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(
                classFileBytes,
                false,
                MethodHandles.Lookup.ClassOption.STRONG
        );
~~~

`STRONG` is described in `MethodHandles.Lookup.ClassOption`: the hidden class has a **strong relationship** with its defining class loader, like an ordinary class. It can only be unloaded when the defining loader becomes unreachable and can be reclaimed by GC.

Important consequences:

- Using `STRONG` with a long-lived loader can cause hidden class metadata to **live much longer**.
- Generating tens of thousands of `STRONG` hidden classes under a process-long loader can put pressure on Metaspace similar to generating many named classes.
- Omitting `STRONG` does **not** mean the class vanishes immediately when an instance dies. Reachability rules and GC policy still apply.
- The unloading relationship is established **at class definition time**, not as a flag that can be changed after creation.

### 4.4. `NESTMATE` is not a memory-management flag

Another option is `ClassOption.NESTMATE`, used to place the hidden class into an appropriate **nestmate/private access** relationship. It is **not** `STRONG` and does not by itself guarantee faster or slower unloading.

Options can be combined where the API allows:

~~~java
lookup.defineHiddenClass(
        bytes,
        false,
        MethodHandles.Lookup.ClassOption.NESTMATE,
        MethodHandles.Lookup.ClassOption.STRONG
);
~~~

This is an **illustrative code fragment** inside a method; readers must understand that each option has a distinct responsibility: nest-based access privileges and loader lifecycle relationship.

## 5. A table of scenarios for sound reasoning

| Scenario | Heap | Metaspace / class unloading |
| --- | --- | --- |
| Caching `byte[]` of 10,000 class files | Heap can grow sharply from holding many arrays | **Insufficient evidence** that Metaspace grows: the bytes may never have been defined as classes |
| Creating one hidden class and many instances each holding a large `byte[] payload` | Heap grows with instances/payloads | Metadata for one class does not scale linearly with instance count |
| Calling `defineHiddenClass` thousands of times with identical class-file bytes | `Class<?>` mirrors and related runtime objects exist | Each call creates **a new runtime class**; metadata can grow |
| Keeping `Class<?>` of every hidden class in a strong `List` | Heap holds the list and class mirrors | Classes stay reachable; unloading eligibility is restricted |
| Keeping every returned `MethodHandle` in a static cache | Heap holds handles/cache | Handles can keep class/target metadata alive |
| Dropping all references to a default hidden class | Unreachable objects can be reclaimed by GC | The class **can** unload even while the loader stays reachable; no deadline |
| Using `STRONG` with a long-lived loader | Heap may have few business objects | Metaspace may retain metadata until the loader becomes reclaimable |
| Unloading a plugin and making its class loader unreachable | Related Java objects can be reclaimed by GC | Named/strong hidden classes of the loader can unload; depends on references and GC |
| Increasing `-Xmx` while `Metaspace` errors still occur | Heap is allowed to grow larger | Does not directly raise the native Metaspace metadata limit |
| Increasing `-XX:MaxMetaspaceSize` while Java heap is full | Metaspace is allowed to grow larger | Does not fix object leaks on the heap |

Two points to remember: **heap pressure** and **metadata pressure** can occur together, yet they are not the same phenomenon; **class unloading** relates to GC, yet is not identical to reclaiming an ordinary instance.

## 6. Runnable Java 17+ example: class metadata and instances are two distinct entities

The example uses **two files** in the same directory and default package. It defines two hidden classes at the same time from the same bytes—one default and one with `STRONG`—and then instantiates an object with a payload array on the heap.

### File `TaskTemplate.java`

~~~java
public class TaskTemplate implements Runnable {
    private final byte[] payload = new byte[32];

    public TaskTemplate() {
    }

    @Override
    public void run() {
        System.out.println("payload bytes: " + payload.length);
    }
}
~~~

This class is a **named template** for `javac` to produce `TaskTemplate.class`. The goal of the program below is not to convert the named class into a hidden class; each `defineHiddenClass` call creates **a new runtime class** from the template's bytes.

### File `HiddenMemoryDemo.java`

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.nio.file.Files;
import java.nio.file.Path;

public class HiddenMemoryDemo {
    public static void main(String[] args) throws Throwable {
        byte[] bytes = Files.readAllBytes(
                Path.of("TaskTemplate.class"));

        MethodHandles.Lookup host = MethodHandles.lookup();

        MethodHandles.Lookup ordinaryHidden =
                host.defineHiddenClass(bytes, false);

        MethodHandles.Lookup strongHidden =
                host.defineHiddenClass(
                        bytes, false,
                        MethodHandles.Lookup.ClassOption.STRONG);

        Class<?> ordinaryType = ordinaryHidden.lookupClass();
        Class<?> strongType = strongHidden.lookupClass();

        System.out.println(
                "ordinary hidden: " + ordinaryType.isHidden());
        System.out.println(
                "STRONG hidden: " + strongType.isHidden());
        System.out.println(
                "different runtime classes: "
                        + (ordinaryType != strongType));

        MethodHandle constructor =
                ordinaryHidden.findConstructor(
                        ordinaryType,
                        MethodType.methodType(void.class));

        Runnable task = (Runnable) constructor.invoke();

        System.out.println(
                "instance hidden: " + task.getClass().isHidden());
        System.out.println(
                "named template hidden: "
                        + TaskTemplate.class.isHidden());
        System.out.println(
                "instance is Runnable: "
                        + (task instanceof Runnable));

        task.run();
    }
}
~~~

Both `TaskTemplate` and `HiddenMemoryDemo` belong to the unnamed package, satisfying the same-package and full-privilege requirements of `defineHiddenClass` in the example.

Compile/run with JDK 17+:

~~~bash
javac TaskTemplate.java HiddenMemoryDemo.java
java HiddenMemoryDemo
~~~

**Exact stdout:**

~~~text
ordinary hidden: true
STRONG hidden: true
different runtime classes: true
instance hidden: true
named template hidden: false
instance is Runnable: true
payload bytes: 32
~~~

Point-by-point explanation:

1. Both classes created by `defineHiddenClass` are hidden: **`isHidden() == true`**.
2. Two `defineHiddenClass` calls with identical bytes create **two separate runtime classes**, not two different names for the same class.
3. `task` is an instance of the default hidden class. The instance and its `payload` array are **Java objects on the heap**.
4. The metadata enabling the VM to execute the instance belongs to the defined hidden class; on HotSpot, that is the class metadata region in **Metaspace**, not `payload`.
5. `TaskTemplate.class` refers to the **named class** compiled and loaded from the classpath; it differs from the two hidden variants created.
6. The `STRONG` variant is still a **hidden class**. The option affects the **unloading** relationship, does not change `Class.isHidden()`, and does not make it a named class.

**Determinism of the demo:** the program does not assume GC will occur and **does not measure unloading time**. It prints no memory addresses, Metaspace sizes, or hidden class names with unstable runtime suffixes, so the stdout above is stable when execution conditions are met.

To check compilation compatibility with Java 15 on a compiler supporting that target:

~~~bash
javac --release 15 TaskTemplate.java HiddenMemoryDemo.java
~~~

No `--enable-preview` is needed. The hidden class API has been official since Java 15.

## 7. Why not use `System.gc()` to prove metadata was freed?

A common test attempt:

~~~java
// Illustrative snippet, NOT a reliable unloading test:
hiddenType = null;
System.gc();
System.out.println("unloaded");
~~~

This snippet **does not prove** the hidden class unloaded:

- Setting a local variable to `null` does not remove other references such as `Lookup`, instances, method handles, static caches, and call sites.
- `System.gc()` is only a **request/hint**; the JVM does not promise to run GC or class unloading immediately.
- The JIT compiler, local-variable liveness, and safepoints affect reference retention/termination in tests.
- Metaspace **used**, **committed**, and **reserved** are three distinct metrics; after unloading, memory may be retained by the VM for reuse instead of being returned immediately to the OS.
- A single snapshot measurement is insufficient to conclude a class leak. You must track **trends over multiple operational/GC cycles**.

If you want to observe weak reachability using `WeakReference<Class<?>>`, treat it as a **non-deterministic GC experiment**, not an assertion required to pass after a fixed timeout. Even when a weak reference is cleared, use proper class-unloading/Metaspace data to evaluate metadata lifecycle rather than equating the two events at the exact same instant.

## 8. Metaspace on HotSpot: used, committed, reserved

Distinguish three metrics before drawing conclusions:

| Metric | General meaning | Proper interpretation |
| --- | --- | --- |
| **Used** | Memory the VM actually uses for metadata as measured by tools | Can be lower than committed; not equal to total process RSS |
| **Committed** | Native memory pages the VM has committed for use in that region | Can remain large after unloading due to management/reuse policies |
| **Reserved** | Virtual address space range reserved by the VM for potential allocation | Does not mean that much physical RAM is being consumed |

With compressed class pointers in certain 64-bit HotSpot configurations, reports may separate **class space** from the rest of **Metaspace**. Do not conclude that a large reserved size means consuming the same amount of RAM; distinguish reserved from committed.

In a modern JDK, the practical flow is typically:

~~~text
Define many classes -> metadata allocated in Metaspace
        |
        v
Classes still alive? ---- Yes ----> metadata still needed
        |
        No
        v
GC/class unloading can reclaim metadata
        |
        v
HotSpot may reuse or return some committed memory to the OS
        (degree depends on JDK version, collector, and reclaim policy)
~~~

**JEP 387 — Elastic Metaspace** was introduced in **Java 16**, after Java 15. Modern JDKs inherit improved Metaspace management, helping return unused memory more effectively in appropriate situations. Do not attribute JEP 387 to Java 15; and do not claim that every class unloading event reduces committed memory or RSS immediately.

## 9. Diagnosing memory errors: heap and metaspace require different tools

### 9.1. Two common symptoms

**Case A — `OutOfMemoryError: Java heap space`**

Inspect objects/arrays occupying the heap:

- Instance payload arrays, data caches, collections, and buffers retained long-term.
- Many `byte[]` class-file byte arrays retained in `List`/`Map`.
- `Class<?>` mirrors, lookup/method-handle objects, and other objects remaining reachable.
- May require heap dumps, heap histograms, allocation profiling, and inspecting retaining reference paths.

**Case B — `OutOfMemoryError: Metaspace`**

Inspect why **class metadata** keeps growing:

- Framework creating swarms of new hidden classes instead of reusing them.
- Creating `STRONG` hidden classes with an overly long-lived defining loader.
- Caches holding `Class<?>`/`Lookup`/`MethodHandle` keeping default hidden classes reachable.
- Many class loaders or plugin loaders unable to be reclaimed due to threads, static caches, or callbacks.
- VM configured with `-XX:MaxMetaspaceSize` too low for a legitimate workload.

Do not assume by default that a `Metaspace` error means a "memory leak": it may also be a legitimately large class count or an undersized limit. Determine **class counts, loaders, lifecycles, used/committed, and trends**.

### 9.2. Flags with different meanings

| Flag / tool | Effect / role | Do not misunderstand |
| --- | --- | --- |
| `-Xmx256m` | Caps Java heap maximum at 256 MiB | Does not grant a corresponding limit to Metaspace |
| `-Xms64m` | Sets initial heap size | Does not mean Metaspace has 64 MiB |
| `-XX:MaxMetaspaceSize=256m` | Caps Metaspace on HotSpot | Does not fix class leaks or heap leaks |
| `-XX:MetaspaceSize=...` | Initial threshold involved in triggering GC due to metadata pressure on HotSpot | Not "the maximum size of Metaspace" |
| `-XX:NativeMemoryTracking=summary` | Enables NMT to track HotSpot native memory categories | NMT is not a heap profiler or a tool tracking every native library |
| `-Xlog:class+load=info,class+unload=info` | Observes class load/unload events on compatible HotSpot | Logs do not prove heap objects were reclaimed |

**Do not tune the wrong target:** raising `-Xmx` to solve dynamically generated classes retaining metadata may have no effect; raising `MaxMetaspaceSize` to address huge object arrays on the heap is also inappropriate. Both may need adjustment after proper analysis, but tuning does not replace fixing lifecycle/reference retention.

## 10. JDK tools for practical inspection

The following commands apply to a **HotSpot/JDK process running long enough** to attach tools. The demo in section 6 finishes very quickly, so to observe, use a long-running test application or a real server you are permitted to inspect.

### 10.1. `jcmd`: listing processes and metrics

~~~bash
jcmd -l
~~~

Once you know the process ID (e.g., illustrative `12345`), run:

~~~bash
jcmd 12345 GC.heap_info
jcmd 12345 VM.metaspace
jcmd 12345 VM.classloader_stats
jcmd 12345 GC.class_histogram
~~~

Roles of the commands:

- `GC.heap_info`: Java heap information provided by the collector; JDK versions may vary output formats.
- `VM.metaspace`: HotSpot Metaspace and class-space details (if supported by the version), helping distinguish used/committed/reserved and per-loader/chunk usage depending on options.
- `VM.classloader_stats`: loader and class statistics; useful for detecting class-loader retention.
- `GC.class_histogram`: histogram of **Java objects on the heap**; this command can have noticeable overhead and does not replace metadata metrics.

Do not rely on a fixed output format across all JDKs. Check actual supported commands:

~~~bash
jcmd 12345 help
jcmd 12345 help VM.metaspace
~~~

If `VM.metaspace` is absent, check your vendor/JDK and available tooling; diagnostic commands/APIs are implementation details.

### 10.2. Native Memory Tracking (NMT)

Launch the application **deliberately** with:

~~~bash
java -XX:NativeMemoryTracking=summary -Xmx256m YourMainClass
~~~

Here `YourMainClass` represents the actual entry class of the application under observation, not a JDK class. Then:

~~~bash
jcmd 12345 VM.native_memory summary
jcmd 12345 VM.native_memory baseline
jcmd 12345 VM.native_memory summary.diff
~~~

NMT lets you observe native memory categories such as Class/Metaspace and track changes. **It must be enabled at JVM startup** to gather statistics this way; baseline/diff are only meaningful across a clear measurement interval and workload. NMT carries observation overhead; use it appropriately in permitted test or investigation environments.

Some HotSpot versions report Metaspace separately in `VM.metaspace`, and NMT category naming for Class/Metaspace may differ. Do not treat `VM.native_memory` as a simple sum "heap + metaspace = total process RAM": thread stacks, code cache, GC, JNI, and many other native allocations also exist.

### 10.3. Logging class loading and unloading events

HotSpot unified logging can be used:

~~~bash
java -Xlog:class+load=info,class+unload=info YourMainClass
~~~

This log tracks class definition/unloading **events**. On workloads that continuously generate classes, output can be huge and costly; enable it only in suitable environments and log levels.

If no unload lines appear in a short run, **do not conclude** the JVM lacks hidden-class unloading support. GC may not have decided to unload yet, or the classes may still be reachable.

### 10.4. JMX/`MemoryPoolMXBean`

Java SE allows querying memory pools via `ManagementFactory.getMemoryPoolMXBeans()`. In HotSpot, there is typically a pool named **`Metaspace`** and a class-space pool depending on configuration.

~~~java
// Illustrative snippet inside a method:
for (java.lang.management.MemoryPoolMXBean pool
        : java.lang.management.ManagementFactory
                .getMemoryPoolMXBeans()) {
    if ("Metaspace".equals(pool.getName())) {
        System.out.println(pool.getUsage());
    }
}
~~~

Output consists of **runtime point-in-time measurements**, not fixed values. Not every JVM or version is required to have a pool with that exact name. A pool with `MemoryType.NON_HEAP` does **not** mean all non-heap memory belongs to Metaspace; code cache is another region as well.

## 11. Diagnosing two easily confused errors by scenario

### Scenario A — instances grow, class count does not

A service creates a single `PayloadTask` hidden class, then creates one million instances, each owning a `byte[1024]`.

**Expected analysis:** most of the new memory pressure concerns the **Java heap** because payload arrays are allocated per object. Metadata for a single class does not multiply by a million. If the instances become unreachable, GC can reclaim the heap objects while the class itself remains alive (for example, cached via `Class<?>`).

**What to fix:** inspect live instance counts, payload sizes, caches, request lifecycles, and whether each buffer is necessary.

### Scenario B — hidden class count grows, few instances

An engine repeatedly calls `defineHiddenClass` per request with the same bytes, creates only one tiny instance, yet stores every `Lookup` in a `static Map`.

**Expected analysis:** Metaspace can grow because **each definition produces a new runtime class**; heap also grows due to lookup objects and the cache. Default hidden classes could qualify for unloading earlier than named classes, **yet the strong cache** prevents that.

**What to fix:** check whether **classes/handles can be reused** instead of redefined, shrink caches at lifecycle boundaries, and avoid retaining references too long.

### Scenario C — using `STRONG` with a process-long class loader

The engine generates thousands of STRONG hidden classes using the application loader.

**Expected analysis:** even if temporary Java references are cleared, the strong relationship with the loader allows those classes to unload only when the loader becomes unreachable; the application loader typically lives long, so metadata can accumulate.

**What to fix:** consider default hidden classes if semantics permit, manage class-loader lifecycles, or cap generated class counts instead of defaulting to `STRONG`.

### Scenario D — heap looks healthy yet RSS remains high

After a GC cycle, heap used drops noticeably, yet **process RSS** does not drop proportionally.

**Possible explanation:** Metaspace, compressed class space, code cache, stacks, and other native regions remain committed or held by the OS/VM for reuse. Additionally, even committed heap might not yet be returned to the OS. Data from the respective tools is needed to know the cause.

**What not to do:** declare a memory leak solely because RSS differs from heap used, or treat raising `-Xmx` as the default answer.

## 12. Common mistakes

| Misconception | Why it is wrong | Correct mental model |
| --- | --- | --- |
| "Hidden classes reside entirely in Metaspace" | Instances, `Class<?>` mirrors, and many related objects live on the heap | Distinguish **runtime metadata** from **Java objects** |
| "If `Class<?>` is on the heap, metadata is on the heap too" | The heap mirror references HotSpot's native metadata structures | Two distinct storage areas can be linked by references |
| "Creating 1,000 more instances means 1,000 class definitions" | Instances share the runtime class | Count class definitions and instances separately |
| "Holding `byte[]` class file bytes consumes Metaspace" | The byte array is on the heap; it may never even have defined a class | Identify bytes, metadata, and runtime handles separately |
| "Dropping the last reference and calling `System.gc()` guarantees unloading" | GC/unloading has no immediacy guarantee | Track trends and actual reachability |
| "Default hidden classes always unload before named classes" | No guaranteed GC order or timing | State only that they **can unload independently of the loader** |
| "`STRONG` has nothing to do with memory" | It changes unloading eligibility with the defining loader | Evaluate loader lifecycle before choosing STRONG |
| "`NESTMATE` makes a class immortal" | NESTMATE governs access/nest, not a STRONG relationship | Do not confuse option purposes |
| "`-Xmx` is the total JVM RAM ceiling" | The JVM also uses off-heap native memory | Analyze Metaspace and other native regions |
| "`-XX:MetaspaceSize` is the hard Metaspace cap" | It is a GC/metaspace management threshold, not a max size | Use `MaxMetaspaceSize` if a cap is needed after analysis |
| "Metaspace reserved 1 GiB means 1 GiB of RAM is occupied" | Reserved is **virtual address space** | Check used and committed first |
| "Heap dump doesn't show lots of class metadata so there's no class leak" | Heap dumps focus on Java objects | Combine `VM.metaspace`, class-loader stats, JFR/NMT |
| "`OutOfMemoryError: Metaspace` must be a leak" | Can be caused by legitimate workload or too low a limit | Analyze trends, caches, class lifecycles, and sizing |
| "No unload logs means the VM never unloads hidden classes" | Classes might still be reachable or no suitable GC ran | Run long-lived experiments and cross-check multiple metrics |

## 13. Self-check exercises

**Exercise 1.** A hidden class has 2,000 instances; each instance holds a `byte[4096]` array. Do those array bytes reside on the heap or in Metaspace?

**Answer:** **heap**, because `byte[]` is a Java array object. The metadata describing the hidden class belongs to Metaspace on HotSpot; the number of arrays does not multiply class metadata.

**Exercise 2.** A framework defines 10,000 hidden classes all from the bytes of one template. Does it have only one named class `Template`?

**Answer:** **No**. Each successful `defineHiddenClass` creates a **new runtime class**. Even with identical input bytes, the number of class definitions/metadata grows with the number of calls.

**Exercise 3.** Both default hidden classes and STRONG hidden classes have `isHidden()==true`. So what is the difference?

**Answer:** both are hidden in terms of naming/runtime identity; **default** can unload even while its defining loader remains reachable, whereas **STRONG** has a strong relationship with the loader and can only unload when the loader can be reclaimed. They do not differ in `isHidden`.

**Exercise 4.** `System.gc()` was called yet committed Metaspace did not shrink. Can we conclude for sure that the class cannot unload?

**Answer:** **No**. GC is not guaranteed to be immediate; the class might still be reachable; Metaspace chunks may be retained by the VM for reuse. You must monitor class counts, used/committed, GC/unload events, and references.

**Exercise 5.** Why can a heap dump be helpful during a Metaspace incident?

**Answer:** a heap dump can help find **Java-side retainers** such as caches holding `Class<?>`, `Lookup`, method handles, or class loaders, even though the retained metadata itself resides in native Metaspace. Heap dumps and Metaspace stats provide **two complementary perspectives**.

**Exercise 6.** Should `-XX:MaxMetaspaceSize` be used instead of `-Xmx` to fix `OutOfMemoryError: Java heap space`?

**Answer:** **No**. `MaxMetaspaceSize` is not a heap limit. Identify the type of OOME and inspect the corresponding region, metrics, and lifecycle.

**Exercise 7.** For a named class under a long-lived loader, can it be unloaded individually simply by setting the `Class<?>` variable to `null`?

**Answer:** Do not expect that. A named class's class unloading is tied to its defining loader; if the loader remains reachable, a named class generally cannot unload independently like a default hidden class.

**Exercise 8.** A `MethodHandle` held in a long-term cache references a member of a default hidden class. Is that class guaranteed to unload once no instances remain?

**Answer:** **No**. The method handle/reference can keep the class alive; the entire graph of references must be analyzed, not just instance counts.

## 14. Implementation and operations checklist

Before using hidden classes to reduce memory pressure, confirm:

1. **Clear goal:** the application needs dynamic runtime class generation for architectural reasons, not merely to replace an ordinary Java class.
2. **Measure both regions:** track heap and Metaspace separately, and distinguish used/committed/reserved on HotSpot.
3. **Count created classes:** is one class per request truly required, or can classes be reused?
4. **No unbounded caches:** audit `Class<?>`, `Lookup`, `MethodHandle`, `CallSite`, instance, and class-loader references.
5. **Choose `STRONG` deliberately:** only when you want the class's lifecycle bound to the loader. Do not use it merely thinking "stronger is better."
6. **Do not conflate `NESTMATE`:** it addresses access control, not GC policy.
7. **Check collector and workload:** class unloading depends on GC behavior, options, and reachability conditions.
8. **Collect metrics before/after the same workload:** class counts, loader counts, Metaspace used/committed, heap histograms, and GC logs.
9. **Set memory limits with evidence:** `-Xmx`/`MaxMetaspaceSize`, container limits, and total process native memory must be evaluated separately.
10. **Do not conclude from one snapshot:** evaluate trends across loops of creating/clearing classes as well as memory recovery over time.
11. **Test on target JDK:** tool names, output formats, and HotSpot policies can change; pick a maintained JDK.
12. **Prioritize fixing improper reference retention:** raising memory limits may only delay the issue if the framework retains all classes/handles forever.

## 15. Official documentation still applicable

- **JEP 371 — Hidden Classes (introduced in Java 15):** https://openjdk.org/jeps/371
- **Java SE 17 — `Lookup.defineHiddenClass` (default/`STRONG`, class unloading):** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...)
- **Java SE 17 — `MethodHandles.Lookup.ClassOption`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html
- **JEP 387 — Elastic Metaspace (Java 16, improvements still applicable on modern JDKs):** https://openjdk.org/jeps/387
- **Oracle — Java HotSpot GC Tuning, Class Metadata:** https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html
- **Oracle — `jcmd` (VM.metaspace, VM.classloader_stats, VM.native_memory):** https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html
- **Oracle — Troubleshooting, Native Memory Tracking:** https://docs.oracle.com/en/java/javase/17/troubleshoot/diagnostic-tools.html

**In summary:** in HotSpot, the **heap** primarily holds Java objects such as instances, arrays, `Class<?>` mirrors, and method handles, while **Metaspace** holds **class metadata**. Default hidden classes can unload **independently of the defining loader** when no suitable live references remain; `STRONG` enforces a loader lifecycle relationship like a named class. When investigating issues, measure the **right memory region** and find the **references keeping classes alive**, rather than looking only at `-Xmx` or counting instances alone.
