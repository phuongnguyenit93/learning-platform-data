# Interaction with Locking, Identity Hash Code, and the Garbage Collector

> **Chapter:** Compact Object Headers — **JAVA_VERSION_JAVA24**. This lesson explains HotSpot's **Compact Object Headers** and their impact on **locks/monitors**, **identity hash codes**, and the **garbage collector (GC)**. The emphasis is on mechanisms that remain valuable across JDK upgrades, rather than treating the JVM's internal memory layout as part of the Java language contract.

**Version update (November 2026):** In **JDK 24**, Compact Object Headers are an **experimental feature, JEP 450**, requiring `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`. In **JDK 25–26**, **JEP 519** promotes the feature to a **product feature** that is **off by default**, requiring only `-XX:+UseCompactObjectHeaders` to enable. Starting in **JDK 27**, **JEP 534** enables compact headers **by default**; it can be temporarily disabled via `-XX:-UseCompactObjectHeaders`, though Oracle states the opt-out option is expected to be deprecated and later removed in a future release. This is an **internal HotSpot option, not a Java preview API**: do not use `--enable-preview`.

## 1. Learning Objectives and Prerequisites

After this lesson, you will be able to:

1. Compare traditional object headers with the 64-bit header and explain why small objects can save memory.
2. State the roles of **class pointer**, **lock bits**, **identity hash code**, **GC age**, and **GC forwarding** support metadata.
3. Distinguish Java monitor behavior from internal data structures storing lock state; understand that `synchronized` and `wait/notify` preserve their semantics.
4. Explain why `System.identityHashCode()` is not a memory address and must remain stable when GC relocates objects.
5. Recognize impacts on heap object density, CPU cache/bandwidth, GC work, and the roughly **4 million class** limit of the class pointer encoding.
6. Run Java code independent of JVM internals to test locking and identity; know how to configure tests **with/without compact headers** on the right JDK.
7. Measure footprint and GC behavior using JDK tools while avoiding performance conclusions derived solely from a theoretical size table.

**Prerequisites:** 64-bit HotSpot in JDK 24+ if trying the header option, and familiarity with `Object`, `synchronized`, `System.identityHashCode`, and basic GC concepts. Tools `javac`, `java`, `jcmd`, and JFR are included in a full JDK; no external libraries are required for the primary examples.

## 2. Why Does the Object Header Matter?

Every Java object on the heap contains more than just application fields. HotSpot also keeps a **header** to identify the object's class, support identity, handle synchronization, and manage memory.

On traditional 64-bit HotSpot with **compressed class pointers**, the start of an ordinary object contains:

- **Mark word:** roughly **8 bytes**, storing lock state, identity hash code, object age, and other VM bits.
- **Class word:** roughly **4 bytes**, storing the compressed class pointer (*narrow Klass pointer*).
- **Total header: 12 bytes** (excluding fields and alignment padding).

If class pointers are uncompressed in the legacy layout, the header can reach **16 bytes**. Arrays must also represent their **length**, typically adding another 4-byte word beyond these components. Actual sizes always depend on alignment and VM flags.

**Compact Object Headers** combine metadata into **a single 64-bit (8-byte) header** on 64-bit HotSpot. The goal is not to remove header capabilities, but to **encode them more efficiently**.

~~~text
Traditional 64-bit HotSpot (e.g., compressed class pointer):
┌──────────────────────────────┬──────────────────┬───────────────┐
│ Mark word (8 bytes)          │ Class word (4 B) │ Fields, pad   │
└──────────────────────────────┴──────────────────┴───────────────┘
           12-byte header

Compact Object Headers:
┌─────────────────────────────────┬───────────────┐
│ Compact header (8 bytes)        │ Fields, pad   │
│ klass / hash / lock / age / GC  │               │
└─────────────────────────────────┴───────────────┘
          8-byte header
~~~

**Note:** This is a conceptual diagram, not an exact bit layout across every VM version. Do not rely on this diagram to read or write raw memory using `Unsafe` or JNI.

### Does a Smaller Header Mean Every Object Shrinks by 4 Bytes?

**No.** The JVM also aligns allocation sizes, typically to **8-byte** multiples on common platforms.

**Illustrative** examples, assuming 64-bit HotSpot, 8-byte object alignment, compressed references, and no special hidden fields:

| Object | 12 B Header + Payload | Legacy Aligned Size | 8 B Header + Payload | Compact Aligned Size |
|---|---:|---:|---:|---:|
| `new Object()` | `12 + 0` | **16 B** | `8 + 0` | **8 B** |
| `Pair(int x, int y)` | `12 + 8` | **24 B** | `8 + 8` | **16 B** |
| Object with one `int` field | `12 + 4` | **16 B** | `8 + 4` | **16 B** |
| `int[3]` | `12 + 4 length + 12 data` | **32 B** | `8 + 4 length + 12 data` | **24 B** |

These numbers are **assumption-based examples**, not size guarantees from the Java Language Specification. For objects with diverse fields, results also depend on **field layout**, reference compression, object alignment, arrays, and the JVM build.

A program creating many small objects can save substantially; a program holding few objects but **very large primitive arrays** benefits much less as a percentage of heap. Never take the "4-byte header reduction", subtract `4 × object count`, and treat that as actual savings.

## 3. What Information Must a Compact Header Still Store?

A compact header must still fulfill the VM's responsibilities:

| Logical Component | Purpose |
|---|---|
| **Compressed class pointer** | Enables the JVM to identify class metadata for type checks, dispatch, reflection, and GC. |
| **Identity hash code** | Stores the identity code once generated by the JVM for the object per implementation policy. |
| **Lock/tag bits** | Represents state for lightweight locking or inflated monitors. |
| **GC age** | Supports object age tracking in generational GCs. |
| **GC forwarding/marker** | Helps GC identify object state during copy/relocation phases. |
| **Reserved bits** | Allows future VM layout extensions. |

The compact header design encodes a **narrower class pointer** than traditional 32-bit compressed class pointers by reusing bits in the mark word. An operational consequence is a **limit of roughly 4 million distinct loaded classes** in this mode, as noted in the Oracle GC Tuning Guide. Most applications never approach this limit, though systems generating massive dynamic classes or proxies should monitor it.

**Do not conflate these three quantities:** `System.identityHashCode()` is an integer assigned by the JVM to **an object**, the class pointer describes **the object's type**, and tag/lock bits relate to **synchronization state**. They serve different roles; never use identity hashes to infer memory addresses or lock states.

## 4. Interaction with `synchronized` and Java Monitors

Every **identity object** can participate in monitor locking. At the language level, two threads attempting to enter the same monitor synchronize under the exact same rules: only one thread holds the monitor at a time (allowing the lock-holding thread to reenter — *reentrant*).

~~~java
Object lock = new Object();

synchronized (lock) {
    // Critical section: semantics unchanged by compact headers.
}
~~~

Internal storage mechanics can change substantially:

1. **Lightweight locking:** The VM uses compact lock states, often updating appropriate bits/tags rather than copying the entire header onto the stack as in historical designs.
2. **Upon contention or special monitor operations:** The VM may require an **inflated monitor**, an external synchronization structure managing ownership/queues/waiters.
3. **The header indicates monitor-related state**, while detailed owner/waiter data may reside in separate VM structures. JDK 27 also enables the **Object Monitor Table** by default (JDK-8379782); do not assume the header always holds a direct, fixed monitor pointer.
4. Once the lock is released and when the VM deflates the monitor, Java classes continue using the same object — source code itself requires zero changes.

~~~mermaid
flowchart TD
    A["Object with 64-bit header"] --> B{"Enter synchronized?"}
    B -->|"No"| C["Normal execution"]
    B -->|"Yes, lightweight lock"| D["Operate on lock/tag bits"]
    D --> E{"Contention / wait / monitor path needed?"}
    E -->|"No"| F["Exit critical section, unlock"]
    E -->|"Yes"| G["May use inflated monitor<br/>managed in VM structures"]
    G --> H["Notify/wait/contend per Java semantics"]
    H --> F
~~~

### What Does NOT Change

- `synchronized` still provides **mutual exclusion** and **happens-before** relationships under the Java Memory Model.
- `Object.wait()` still requires the calling thread to hold the monitor; it releases the monitor while waiting and re-contends to reacquire it before proceeding.
- `notify()/notifyAll()` still require holding the monitor and do not guarantee the notified thread immediately runs ahead of other threads.
- `IllegalMonitorStateException` is still thrown if `wait/notify` is called without owning the monitor.
- Java locks can still experience heavy contention. **A smaller header does not automatically make critical sections faster** or turn synchronization into lock-free operations.

### Combining with Virtual Threads: Two Independent Changes

In JDK 24, **JEP 491** prevents virtual threads from **pinning carrier threads merely by holding an ordinary Java monitor**. However, that is a **separate** change from JEP 450's compact headers.

| Feature | Goal |
|---|---|
| JEP 450 — Compact Object Headers | Shrinks per-object metadata and adapts how the VM interacts with class pointers, hashes, locks, and GC. |
| JEP 491 — Synchronize Virtual Threads without Pinning | Allows virtual threads to wait/hold Java monitors without default monitor-induced carrier pinning. |

**Do not conclude** that every application using many virtual threads speeds up from compact headers, or replace `synchronized` with `ReentrantLock` merely because the header changed. Measure actual **lock contention**, monitor enter/wait times, and request performance.

## 5. Identity Hash Code: Unchanged Identity When Headers Change

### 5.1. `Object.hashCode()` Differs from `System.identityHashCode()`

- `Object.hashCode()` can be **overridden** by a class based on field contents. Ordinary records generate `hashCode()` from their components.
- `System.identityHashCode(obj)` returns the **identity hash code** used by the JVM per the default `Object.hashCode` implementation, **ignoring class overrides**.
- Two distinct objects **can have the same identity hash code**. It is not a globally unique ID, not a memory address, and not a cryptographic key.
- The identity hash of a single object must remain **stable within a single JVM execution**, even when GC relocates the object.

~~~java
record Pair(int left, int right) {}

Pair a = new Pair(1, 2);
Pair b = new Pair(1, 2);

System.out.println(a.equals(b)); // true: record compares by components
System.out.println(a == b);       // false: two separate objects
System.out.println(a.hashCode() == b.hashCode()); // true
// Do not assume identityHashCode(a) != identityHashCode(b):
// collisions are allowed.
~~~

The snippet above is an **example placed inside a Java method**, not a standalone file. The distinction between **equality** and **identity** matters more than whether the header is 8 or 12 bytes.

### 5.2. What Does the VM Do When Identity Hash Is Requested?

In traditional layouts, the mark word can store the identity hash code once generated by the JVM. The compact layout must **retain sufficient hash information** alongside the class pointer, GC age, and lock state.

A conceptual sequence:

~~~text
Object allocated (no concrete identity hash needed yet)
   ↓
System.identityHashCode(obj)
   ↓
JVM generates or retrieves identity hash, preserved per contract
   ↓
synchronized(obj), wait/notify, or GC relocates the object
   ↓
System.identityHashCode(obj) still returns the same value
~~~

Older explanations sometimes stated "the hash is always the object's address" or "locking overwrites the entire mark word and loses the hash". **Do not use those descriptions to guess JDK 24+ behavior**. The VM preserves necessary metadata even as lock state or object location changes.

### 5.3. Stability Is Not a Unique ID

For instance, applications often use `IdentityHashMap` to distinguish two **object references** rather than relying on `equals()`. However, an **identity map** still handles hash collisions and compares reference identity internally; never use `identityHashCode` alone as an absolute unique key in databases, distributed tracing, or audit logs.

**Do not persist identity hashes into serialized data as permanent business entity identifiers.** Upon deserialization or object creation in another JVM, it is a different object and may receive a different identity hash.

## 6. Runnable Example: Locking and Identity Hash Keep Identical Semantics

Create **`HeaderSemantics.java`**:

~~~java
import java.util.IdentityHashMap;
import java.util.Map;
import java.util.concurrent.CountDownLatch;

public class HeaderSemantics {

    record Pair(int x, int y) {}

    public static void main(String[] args) throws InterruptedException {
        Object monitor = new Object();
        int before = System.identityHashCode(monitor);

        CountDownLatch ready = new CountDownLatch(1);
        boolean[] released = {false}; // Accessed only while holding monitor.

        Thread waiter = Thread.ofPlatform()
                .name("monitor-waiter")
                .start(() -> {
                    synchronized (monitor) {
                        ready.countDown();
                        while (!released[0]) {
                            try {
                                monitor.wait(); // Releases monitor while waiting.
                            } catch (InterruptedException ex) {
                                Thread.currentThread().interrupt();
                                return;
                            }
                        }
                    }
                });

        ready.await();
        synchronized (monitor) {
            released[0] = true;
            monitor.notifyAll();
        }
        waiter.join();

        int after = System.identityHashCode(monitor);
        if (before != after) {
            throw new AssertionError("Identity hash changed");
        }

        Pair a = new Pair(1, 2);
        Pair b = new Pair(1, 2);
        Map<Pair, String> identities = new IdentityHashMap<>();
        identities.put(a, "A");
        identities.put(b, "B");

        System.out.println("Identity hash stable: " + (before == after));
        System.out.println("a.equals(b): " + a.equals(b));
        System.out.println("a == b: " + (a == b));
        System.out.println("IdentityHashMap size: " + identities.size());
        System.out.println("Monitor wait/notify: completed");
    }
}
~~~

Compile and run:

~~~shell
javac HeaderSemantics.java
java HeaderSemantics
~~~

Expected output (without printing random identity hash values):

~~~text
Identity hash stable: true
a.equals(b): true
a == b: false
IdentityHashMap size: 2
Monitor wait/notify: completed
~~~

**Why does `CountDownLatch` prevent missed signals here?** The waiter thread calls `ready.countDown()` **while still holding `monitor`**, then proceeds to `wait()`. The main thread can only enter `synchronized(monitor)` to notify **after** the waiter thread releases the monitor. Thus, under normal execution, main cannot notify before the waiter starts waiting. The `while` loop also guards against *spurious wakeups*.

**What this verifies:** `synchronized`, `wait/notify`, identity hashing, and equality work properly. What **cannot** be observed from stdout alone is header byte width; ordinary Java code **has no standard API** to inspect raw layout of every object.

## 7. Why Must the GC Care About the Header?

The garbage collector determines which objects are live, collects/copies/relocates them, and updates references accurately. Throughout this, object metadata must be preserved:

1. **Class metadata:** GC must know the object's layout to locate reference fields, especially when scanning/copying the heap.
2. **Age:** In generational collectors, age tracks promotion thresholds or generational management steps.
3. **Identity hash:** After moving an object to a new address, `System.identityHashCode(obj)` must match what it was before.
4. **Lock/monitor state:** Synchronized objects must not lose lock ownership, `wait/notify` correctness, or contention state just because GC moves them.
5. **Forwarding:** When copying/evacuating an object, GC needs a way to locate the new copy and update references; the header layout can participate in certain forwarding schemes.

~~~mermaid
flowchart LR
    A["Object O in old heap region<br/>klass/hash/lock/age"] -->|"GC evacuate/copy"| B["Object O in new heap region"]
    B --> C["References to O<br/>are updated"]
    B --> D["Same logical identity<br/>hash/monitor remain valid"]
    A -. "forwarding state / metadata<br/>managed by GC" .-> B
~~~

**Key point:** An 8-byte header means **fewer metadata bytes** exist per object; more objects can share a cache line or heap region. In small-object-heavy workloads, this can lower **live-set footprint**, bytes GC must read/copy, and memory pressure. However, never assume GC counts, pause times, or CPU drop by a fixed ratio because:

- GC algorithms and workloads vary.
- Object/array sizes, object alignment, and reference density vary.
- Memory occupancy, allocation rate, GC ergonomics, and heap sizing affect collection thresholds.
- Collectors have distinct code paths for forwarding, barriers, metadata, and monitors.

### Which GCs Support It?

Compact headers are a **HotSpot** mechanism, not a new GC algorithm. Check the exact **JDK build and collector** in use (G1, Parallel, Serial, ZGC, Shenandoah... as supported by your distribution). The same application may see different gains or have specific configuration constraints.

Never assume a flag working on one 64-bit JDK works identically in every JVM implementation, architecture, or port/backport. For latency-sensitive services, measure **pause distributions**, **allocation rates**, and **throughput** of the active collector directly rather than just heap size.

### Loaded Class Limit

Because the class pointer is tightly compressed inside the header, Oracle documents a limit of **roughly 4 million distinct loaded classes** when compact headers are enabled. Systems generating many dynamic classes per request/tenant, bytecode generation, or numerous classloaders must measure loaded class counts.

You can use:

~~~shell
jcmd <PID> VM.classloader_stats
~~~

and `-Xlog:class+load=info` when deep analysis is needed, alongside tracking metadata/metaspace. **Do not** confuse the class limit with an **object count limit**: a single class can have millions of instances.

## 8. Enabling/Disabling Compact Headers Properly by JDK Version

Verify the actual runtime:

~~~shell
java --version
javac --version
~~~

| Version | Status | Enable Command | Command for Legacy Layout |
|---|---|---|---|
| **JDK 24** | **JEP 450 — experimental, off by default** | `java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders ...` | `java ...` |
| **JDK 25** | **JEP 519 — product feature, off by default** | `java -XX:+UseCompactObjectHeaders ...` | `java ...` |
| **JDK 26** | Product feature, **off by default** | `java -XX:+UseCompactObjectHeaders ...` | `java ...` |
| **JDK 27** | **JEP 534 — enabled by default** | `java ...` | `java -XX:-UseCompactObjectHeaders ...` |

**Note on future versions:** `-XX:-UseCompactObjectHeaders` still works in JDK 27 for A/B testing and fallback, but Oracle announced plans to **remove this opt-out in the future**. Do not write production scripts assuming this flag will exist indefinitely.

### Running `HeaderSemantics` with Both Layouts

**JDK 24:**

~~~shell
javac HeaderSemantics.java
java HeaderSemantics
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders HeaderSemantics
~~~

**JDK 25 or 26:**

~~~shell
javac HeaderSemantics.java
java HeaderSemantics
java -XX:+UseCompactObjectHeaders HeaderSemantics
~~~

**JDK 27:**

~~~shell
javac HeaderSemantics.java
java HeaderSemantics
java -XX:-UseCompactObjectHeaders HeaderSemantics
~~~

Commands using `\` line continuation are for **Bash**; on Windows PowerShell, put the entire `java` command on one line. The program must still print **identical semantics** for `synchronized`, `IdentityHashMap`, and identity hashes.

### Confirming the Actual Flag Value

On Linux/macOS:

~~~shell
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
~~~

On **JDK 24**, when inspecting experimental options, add the unlock flag before `-XX:+PrintFlagsFinal`:

~~~shell
java -XX:+UnlockExperimentalVMOptions \
     -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
~~~

In PowerShell:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
~~~

The value column indicates `true`/`false`, though **the flag may not appear** in certain JVM builds or when experimental options are not unlocked. Do not assume a VM lacks the feature merely because a filtered command prints nothing; inspect `java --version` and launcher messages.

**Do not use `-XX:-UseCompressedClassPointers` to compare the two layouts**. That flag was deprecated in JDK 25 and is **obsolete in JDK 27**; HotSpot now uses compressed class pointers. To A/B test on Java 27, toggle **`UseCompactObjectHeaders` itself**.

## 9. Measuring Actual Footprint of Many Small Objects

A controlled experiment should hold **live data**, **heap size**, **JDK, and GC** constant while toggling compact headers on/off. Simply running `Runtime.totalMemory() - freeMemory()` once is invalid because results depend on GC timing.

Create **`HeaderFootprint.java`**:

~~~java
import java.io.IOException;
import java.lang.ref.Reference;
import java.util.ArrayList;
import java.util.List;

public class HeaderFootprint {

    record Pair(int x, int y) {}

    public static void main(String[] args) throws IOException {
        int count = args.length == 0
                ? 1_000_000
                : Integer.parseInt(args[0]);

        if (count <= 0) {
            throw new IllegalArgumentException("count must be positive");
        }

        List<Pair> live = new ArrayList<>(count);
        long checksum = 0;

        for (int i = 0; i < count; i++) {
            Pair pair = new Pair(i, i ^ 0x5A5A5A5A);
            live.add(pair);
            checksum += pair.x();
        }

        System.out.println("PID=" + ProcessHandle.current().pid());
        System.out.println("Objects=" + live.size()
                + ", checksum=" + checksum);
        System.out.println("Holding process for jcmd. Press Enter to exit.");
        System.in.read();

        // Keep list strongly reachable until the end of the program.
        Reference.reachabilityFence(live);
    }
}
~~~

Compile:

~~~shell
javac HeaderFootprint.java
~~~

### Step A — Run Legacy Layout

On JDK 25 or 26:

~~~shell
java -Xms512m -Xmx512m -XX:-UseCompactObjectHeaders \
     -Xlog:gc*:file=gc-legacy.log:time,uptime,level,tags \
     HeaderFootprint
~~~

On JDK 27, this command can also be used to **temporarily disable** compact headers.

### Step B — Run Compact Layout

On JDK 25 or 26:

~~~shell
java -Xms512m -Xmx512m -XX:+UseCompactObjectHeaders \
     -Xlog:gc*:file=gc-compact.log:time,uptime,level,tags \
     HeaderFootprint
~~~

On JDK 27, compact headers are already on by default; run with the same `-Xms`, `-Xmx`, and logging without needing `-XX:+UseCompactObjectHeaders`.

On JDK 24, substitute the pair of **no flag** and **`-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`**. Ideally, measure on **a single JDK 25/26 or 27 release**, so the only variable changing is header layout rather than other cross-version JVM changes.

### Step C — Use `jcmd` to Inspect Heap and Class Histogram

While the program prints `PID=...` and waits for Enter, open a **second terminal**:

~~~shell
jcmd <PID> GC.heap_info
jcmd <PID> GC.class_histogram -all
~~~

`<PID>` is the **actual numeric process ID** printed by the program—do not type angle brackets into the terminal. In `GC.class_histogram -all`, find the `HeaderFootprint$Pair` row to see the **instance count** and **total bytes**. Typically, compact layout lowers the average size of a two-`int` pair under aligned conditions as in the theoretical example.

**Observation warning:** Class histograms are diagnostic operations that can trigger **significant safepoints/pauses** on large heaps. The `-all` option includes uncollected objects; it avoids some overhead of live-object-only collection yet is still unsafe to invoke repeatedly in production. Run in test environments, note heap/GC state, and keep measurement tooling identical across runs.

After viewing results, return to the Java terminal and **press Enter** to exit, then run the other variant.

### Recording Results Without Fabricating Data

| Metric | Legacy Header | Compact Header | How to Obtain |
|---|---:|---:|---|
| `HeaderFootprint$Pair` instance count | Fill after measuring | Fill after measuring | `GC.class_histogram -all` |
| Total bytes of `Pair` instances | Fill | Fill | `GC.class_histogram -all` |
| Heap used at measurement time | Fill | Fill | `GC.heap_info`/GC logs |
| GC count during a loaded run | Fill | Fill | GC logs/JFR |
| GC pause P95 | Fill | Fill | GC logs/JFR, sufficient samples |
| Business throughput/latency | Fill | Fill | Application benchmark |

**This test demonstrates footprint**, not throughput or GC pauses. Because the application retains all objects in a `List` and pauses waiting on console input, GC counts barely change after initialization. Evaluating GC requires a **workload with repeated allocation and reclamation** plus appropriate metrics.

## 10. Identity Hash and GC: Testing Correctness Across Object Relocation

An object relocated by GC remains the **exact same object** to the Java program. If its hash was computed before GC, the VM must preserve that hash after relocation:

~~~java
Object obj = new Object();
int hashBefore = System.identityHashCode(obj);

// Application may continue allocating and GC may relocate obj.
// No standard Java call guarantees obj is forcibly moved.

int hashAfter = System.identityHashCode(obj);
if (hashBefore != hashAfter) {
    throw new AssertionError("Identity hash unstable");
}
~~~

Do not rely on `System.gc()` as a way to **force** object relocation: the JVM may ignore it or use a collector that does not move that object. To test GC relocation paths, use a **loaded test harness while observing the collector** on the target JVM; compare functionality, hashes, and outputs after actual logged GC cycles.

### FAQ: Does Computing a Hash Code Make Objects Heavier or Inflate Monitors?

Generating an identity hash code requires the VM to store/restore that value, but **does not mean automatically inflating monitors for every object**. How hashes combine with lock state is a HotSpot implementation detail that evolves across JVM versions. For applications, what matters is ensuring **identity hashes remain stable** and **monitors synchronize properly**, rather than guessing each internal step.

### FAQ: Can a Locked Object Be Relocated?

GC must still perform its work while the application holds monitors, preserving monitor/owner associations and object addresses properly. Exact mechanics depend on the GC and VM. Never design around an assumption like "once `synchronized`, GC will never move the object".

## 11. Observing Contention and GC in Real Applications

To separate the effect of **header size** from **lock contention**, measure two metric groups.

### Synchronization Group

- Time spent waiting to enter `synchronized`.
- Monitor contention counts and wait durations.
- Time inside `Object.wait` and notify counts.
- Throughput and p95/p99 latency of endpoints heavily using monitors.

You can use JFR and tools like **JDK Mission Control**. Key events typically include `jdk.JavaMonitorEnter` and `jdk.JavaMonitorWait` (verify exact event names/recording configs for your JDK). For example:

~~~shell
java -XX:StartFlightRecording=filename=locks.jfr,dumponexit=true,settings=profile \
     -jar your-app.jar
~~~

After the JVM exits:

~~~shell
jfr summary locks.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait locks.jfr
~~~

**Do not claim zero contention just because few events were recorded**: JFR typically applies duration thresholds, so short waits may go unrecorded. Check settings and workload before drawing conclusions.

### Memory and GC Group

- **Live set** and heap occupancy after GC.
- Allocation rate, GC count, bytes promoted, and memory utilization.
- Pause distribution and CPU time spent in GC.
- Actual object counts and size breakdown for major classes.
- RSS/native memory: not all process memory sits in the Java heap.

You can record GC logs:

~~~shell
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar your-app.jar
~~~

For long-running apps, enable JFR with the profile setting and inspect heap/GC events; do not rely on a single `Runtime.freeMemory()` sample.

**What to avoid:** Compact headers can reduce live bytes in the heap **without directly shrinking Metaspace** (class metadata is managed outside the Java heap). Class counts and Metaspace still require separate observation. In workloads dominated by large objects or I/O latency, processing speed may barely change.

## 12. Trade-Offs and Compatibility When Upgrading JDKs

| Area | What to Verify |
|---|---|
| **Java source/bytecode compatibility** | No new Java syntax and no recompilation required solely to use compact headers. |
| **Native/JVMTI agents, profilers, instrumentation** | Tools assuming mark/class word offsets or reading raw memory may break; upgrade to supported APIs/SDKs instead of raw offsets. |
| **Reflection, serialization** | Standard APIs should not depend on object headers; inspect low-level libraries using `Unsafe` or bytecode agents. |
| **Compressed class pointers** | Starting in JDK 27, `UseCompressedClassPointers` is obsolete; do not force legacy layout with this flag. |
| **CDS/AOT cache** | Header layout affects archive configuration and compatibility. Do not share AOT/CDS archives across incompatible layouts if the JVM rejects them. |
| **GC collector** | Verify supported GCs on your target JDK/build; measure pauses, heap footprint, and throughput. |
| **Dynamic class loading** | Compact headers have an approximate 4 million class limit; monitor systems with massive code generation/proxies. |
| **Object alignment/field layout** | Actual savings are not fixed at 4 bytes per object; do not predict from header size alone. |
| **JDK 27 enabled by default** | Upgrading from 25/26 to 27 can alter layout **even without changing JVM flags**; re-benchmark and run regression tests. |
| **Rollback** | On JDK 27, `-XX:-UseCompactObjectHeaders` is a temporary diagnostic fallback; scheduled for future removal. |

### Special Note on CDS in JDK 24

JDK 24 released Compact Object Headers as experimental. Per Oracle release notes, the JDK distribution may **not include CDS archives built specifically for compact layout**. Consequently, enabling compact headers on JDK 24 can change startup measurements due to CDS archives, not just header reduction.

Some guides mention:

~~~shell
java -Xshare:dump -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders
~~~

That command generates a configuration-specific archive and may write into the JDK installation directory; it is **not a required exercise step**. Do not run it directly on shared JDK installations without controlling write permissions and environment scope. Use an isolated test JDK, check distribution docs, and hold CDS conditions constant when comparing startup.

**JDK 25+** provides additional CDS archives for compact headers; **JDK 27** makes compact layout the default so default archives reflect that too. Therefore, cross-JDK startup comparisons must always isolate header effects, CDS/AOT, and other runtime optimizations.

## 13. Pre-Production A/B Checklist

1. **Document environment:** vendor, exact `java --version`, OS/CPU, 64-bit architecture, container image, JVM flags, and GC collector.
2. **Isolate one primary variable:** compare **same JDK, same heap, same app artifact**, changing only `UseCompactObjectHeaders`.
3. **Verify actual flags:** check `PrintFlagsFinal` or VM logs instead of assuming passed flags took effect.
4. **Run regression tests:** `synchronized`, `wait/notify`, identity hashing, collections/serialization, agents/profilers, and JNI/FFM paths if present.
5. **Measure footprint:** class histograms or reliable layout tools on classes dominating heap usage.
6. **Measure GC:** allocation/live-set, CPU, p95/p99 pauses, and GC cycles under equivalent load.
7. **Measure business performance:** request/job throughput and latency, not merely a microbenchmark.
8. **Observe startup:** separate CDS/AOT archive effects, especially in experimental JDK 24.
9. **Ensure rollback:** package configs clearly and note the deprecation horizon of `-XX:-UseCompactObjectHeaders` on JDK 27.
10. **Re-evaluate upon upgrades:** JDK 24 → 25 changes feature status; 25/26 → 27 changes the **default**, along with other VM subsystems.

### Result Report Template

| Metric | Legacy Layout | Compact Layout | Conclusion |
|---|---:|---:|---|
| JVM/GC/flags | Fill | Fill | Identical environment? |
| Live heap after GC (MiB) | Measure | Measure | How much change? |
| Average bytes of common classes | Measure | Measure | Reduced after alignment? |
| GC pause p95 (ms) | Measure | Measure | Enough samples? |
| Lock contention p95 (ms) | Measure | Measure | Any regression? |
| Throughput (requests/s) | Measure | Measure | Business gain? |
| RSS (MiB) | Measure | Measure | Do not confuse heap with total process memory |
| Startup / ready-to-serve | Measure | Measure | Kept equivalent CDS/AOT? |

**Never pre-fill unmeasured savings percentages or speedups.** Benchmarks in JEP 519 and JDK docs report notable gains on specific workloads; they are not guarantees for your application.

## 14. Common Misinterpretations

| Misconception | Accurate Understanding |
|---|---|
| "JDK 24 has compact headers enabled by default." | **False:** JDK 24 is experimental and must be unlocked + enabled. |
| "Starting in JDK 25 the feature is on by default." | **False:** JDK 25–26 have it as a product feature but off by default; JDK 27 turns it on by default. |
| "Shrinking headers by 4 bytes makes every object 4 bytes smaller." | **False:** object alignment and field layout can leave sizes unchanged or reduce them by alignment multiples. |
| "Hash code is a heap address, so GC changes the hash." | **False:** identity hash is not a memory address; it must remain stable when objects move. |
| "The new feature stops `synchronized` from locking." | **False:** Java monitors keep identical semantics; only internal state encoding changes. |
| "Calling `identityHashCode` always inflates a monitor." | **Not a Java rule:** hash/lock mechanics are VM-specific. |
| "Smaller GC means lower pauses in every scenario." | **Not guaranteed:** must measure on the actual collector/workload. |
| "No Java API for header size means it cannot be checked." | Use `jcmd` histograms, JVM tools, or tools like JOL for detailed layout analysis. |
| "Enabling `UseCompressedClassPointers` replaces compact headers." | Two different concepts; that flag is obsolete in JDK 27. |
| "Choosing JDK 27 lets you roll back to legacy layout forever." | The opt-out exists in JDK 27, but is planned for removal in the future. |

## 15. Practice Exercises

1. **Describe headers:** Draw the traditional mark word + class word layout and the 64-bit header. Name at least four pieces of VM metadata that must still be maintained.
2. **Calculate footprint:** For `Pair(int, int)` with 8-byte alignment, compute theoretical sizes for 12-byte and 8-byte headers; explain why the object difference is 8 bytes even though the header only shrunk by 4 bytes.
3. **Identity:** Run `HeaderSemantics` in both modes. Why can you assert that a **single object's** hash is stable, yet cannot assert two distinct objects have different hashes?
4. **Locking:** Explain why `Object.wait()` still requires owning the monitor and why compact headers do not allow dropping the `while` loop when waiting on a condition.
5. **GC relocation:** List the metadata GC must preserve when relocating an object that already has an identity hash and is actively participating in monitor synchronization.
6. **Memory lab:** Run `HeaderFootprint` on the same JDK with both header configs; use histograms to compare bytes/instance without guessing output ahead of time.
7. **Distinguish memory areas:** Why does reducing live heap not mean Metaspace and RSS shrink by the same percentage?
8. **Collector isolation:** Keep the same GC in both runs, then evaluate another collector separately if needed. Explain why changing both GC and header at once invalidates attributing differences solely to headers.
9. **Versions:** Write the commands to enable compact headers for JDK 24, 25, and 26, and state JDK 27's default behavior.
10. **Upgrading:** A service uses a native agent relying on mark-word offsets. Identify the risks when moving from JDK 26 to 27 and outline a sensible verification/rollback plan.
11. **Class limit:** Why can a system with few objects still hit the compact-header class encoding limit if it generates massive numbers of dynamic classes?
12. **Rollout:** Build an A/B table comparing footprint, latency, GC pauses, and monitor contention on the same workload; define acceptance criteria before enabling the flag.

**Completion criteria:** You can explain the three interactions — **locking, identity hash, and GC** — that compact headers must preserve, run experiments with/without 8-byte headers using valid version-specific flags, and evaluate results using measured data rather than assumptions.

## 16. Official References

1. OpenJDK, [JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450) — 64-bit header design, lock/hash/GC interactions, and JDK 24 status.
2. OpenJDK, [JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) — becomes a product feature in JDK 25; limits and trade-offs.
3. OpenJDK, [JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — default change in JDK 27.
4. Oracle, [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — how to enable the experimental feature.
5. Oracle, [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — `UseCompactObjectHeaders` and CDS archive notes.
6. Oracle, [JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html) — `UseCompactObjectHeaders` becomes a product option, still off by default.
7. Oracle, [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — enabled by default, temporary opt-out flag, `UseCompressedClassPointers` obsolete, and CDS archives.
8. Oracle, [HotSpot VM GC Tuning Guide — Compact Object Headers, JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html) — header size and ~4 million class limit.
9. Oracle, [`Object` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html) and [`System.identityHashCode` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#identityHashCode(java.lang.Object)) — monitor and identity hash contracts.
10. Inside Java, [Performance Improvements in JDK 27](https://inside.java/2026/09/28/performance-update-jdk27/) — performance context, Object Monitor Table, and workload-based evaluation.

> **Takeaway:** Compact headers alter **HotSpot metadata layout**, not the semantics of `synchronized`, `Object.hashCode`, `System.identityHashCode`, or GC correctness. **JDK 24: experimental; JDK 25–26: product opt-in; JDK 27: on by default.** Test on your actual JDK/GC/hardware and always separate measured data from theoretical assumptions.
