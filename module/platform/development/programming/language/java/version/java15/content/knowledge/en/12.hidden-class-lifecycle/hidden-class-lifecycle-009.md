# Testing Hidden Class Reclamation Using Multiple Observation Sources (Java 15+)

> **Parent topic: Hidden class lifecycle.** Java 15 introduced `MethodHandles.Lookup.defineHiddenClass()` to define a *hidden class*. By default, a hidden class **can be unloaded even while its defining class loader remains alive**, if no strong references keep the class alive. With the `ClassOption.STRONG` option, the unloading lifecycle is bound to the defining loader like an ordinary class. However, **"eligible for unloading" does not mean "guaranteed to unload within the test window."** This lesson builds a controlled experiment and combines **`WeakReference` + `ReferenceQueue`, JVM logs, JFR, and MXBeans** to interpret results accurately.

The APIs and tools presented below remain supported in modern Java. Source code uses Java 17+; the demonstrations were compiled with `javac --release 17` and verified on JDK 24.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **a class eligible for unloading**, **a class becoming unreachable**, **the `Class<?>` mirror being GC'd**, and **an actual JVM class-unloading event**.
2. Explain the lifecycle difference between a default hidden class and a hidden class using `ClassOption.STRONG`.
3. Avoid having the test itself keep a hidden class alive via `Class<?>`, `Lookup`, `MethodHandle`, instances, caches, or stack variables.
4. Create **three control groups**: unpinned weak, intentionally pinned weak, and strong hidden class.
5. Observe references with `WeakReference<Class<?>>` and `ReferenceQueue<Class<?>>`, then correlate with `-Xlog:class+unload=info`.
6. Enable and read the JFR `jdk.ClassUnload` event, knowing it may not be enabled in default recording profiles.
7. Interpret `ClassLoadingMXBean.getUnloadedClassCount()` as an **aggregate signal**, without mistaking it for proof about a specific class.
8. Write well-founded QA conclusions that accept `NOT_OBSERVED` when GC has not run yet, instead of assuming every `System.gc()` leads to unloading.

## 1. Hidden class lifecycle model to understand before testing

### 1.1. Default hidden class: weak relationship with the defining loader

`MethodHandles.Lookup.defineHiddenClass(bytes, initialize)` defines a new hidden class. Under the API contract, **by default a hidden class can be unloaded even while its defining class loader remains reachable**. This differs from an ordinary Java class: an ordinary class has a strong relationship with its defining class loader and normally is not unloaded independently while the loader stays alive.

Example:

~~~java
// Illustrative snippet inside a method with appropriate privileges.
MethodHandles.Lookup lookup =
    MethodHandles.lookup().defineHiddenClass(classBytes, false);
Class<?> hiddenType = lookup.lookupClass();

System.out.println(hiddenType.isHidden()); // true
~~~

The returned `Lookup` maintains a relationship with the hidden class. If you retain `lookup` or `hiddenType` in a long-lived static field/cache, the hidden class can remain reachable **even when no instances are in use**.

**Do not use `Class.forName(hiddenType.getName())` to check whether it has unloaded.** A hidden class is inherently **not discoverable by binary name**, even while alive. Failure of `Class.forName()` does not prove the class has unloaded.

### 1.2. `ClassOption.STRONG`: test control group

~~~java
// Illustrative snippet; classBytes are valid class-file bytes
// belonging to the same package as the lookup class.
MethodHandles.Lookup lookup =
    MethodHandles.lookup().defineHiddenClass(
        classBytes, false,
        MethodHandles.Lookup.ClassOption.STRONG);
~~~

`STRONG` specifies that the hidden class has a **strong relationship with the defining loader**, like an ordinary class. While the loader remains reachable, this class does not unload independently merely because the application drops its `Class<?>` variable.

Therefore, a well-designed test should keep the defining loader alive and compare:

| Group | Definition | Intentionally held root? | Lifecycle expectation |
| --- | --- | --- | --- |
| **W — weak/no pin** | `defineHiddenClass(bytes, false)` | No | **Capable** of unloading once no strong references remain |
| **P — weak/pinned** | Same as W | Yes: retains `Lookup` in a static variable | Does not unload while the root holds it; after releasing the root, can unload |
| **S — strong** | Adds `ClassOption.STRONG` | Does not directly retain `Class<?>` | Does not unload independently while the defining loader remains reachable |

In each group, `Class<?>` and related objects must be created inside a **helper method that returns only observation data**, not the `Lookup`/`Class<?>` of W and S. If you accidentally retain those references, the experiment tests **your cache**, not the JVM's unloading policy.

### 1.3. What can keep a class reachable?

Several objects/memory areas can form a strong reference chain to a hidden class:

- `Class<?>` stored in a static field, instance field, map, list, or cache.
- `MethodHandles.Lookup` whose lookup class is the hidden class.
- `MethodHandle`, `VarHandle`, `MethodType`, or call site containing a reference to the hidden class.
- A live instance of the hidden class; that object must keep appropriate class metadata for runtime operation.
- Stack frames, *live* local variables, thread-locals, or callbacks still holding an instance/handle/class.
- A framework caching bytecode-generated types via long-lived keys/values.
- `ClassOption.STRONG` tying the class to the defining loader's lifecycle, even if application `Class<?>` variables have been dropped.

Conversely, **retaining only the runtime name string** from `getName()` does not retain `Class<?>`: the name is just `String` data and does not enable finding the hidden class again. Keeping the template class-file `byte[]` also does not by itself retain the **already-defined hidden class**, though it can keep heap memory for those bytes.

**Note:** This is a *reachability* model. Do not conclude merely from "I set a variable to `null`": the JIT, method handles, call sites, temporary variables, test frameworks, and other references can all affect liveness. Designing an isolating helper is essential.

## 2. Why use multiple observation sources?

A single observation usually cannot fully answer "has this hidden class unloaded yet?":

| Source | What it can observe | What it **cannot** prove on its own |
| --- | --- | --- |
| `WeakReference<Class<?>>.get() == null` | The `Class` mirror is no longer strongly reachable at the time of inspection | Does not describe the full JVM unload event history; GC has no deadline |
| `ReferenceQueue.poll()` returns the exact weak reference | GC placed the corresponding reference into the queue | No event does not mean still reachable; the queue may not have been processed yet or may have been drained |
| Unified logging `-Xlog:class+unload=info` | JVM reports unloading a class, along with runtime name and timestamp | Absence of logs may be due to config, timing, or the class not having unloaded yet |
| JFR `jdk.ClassUnload` | Unload event recorded by the JVM when **the event is enabled and a recording is active** | Absence of events when not enabled or when the recording does not cover the time window |
| `ClassLoadingMXBean.getUnloadedClassCount()` | Total number of classes unloaded since JVM startup | Does not identify a specific class; may include other classes |
| Class-loader dump/summary from diagnostic tools | Loader context and some statistics | Cannot substitute for evidence of a specific hidden class |

**Correlation principle:** Track **the class's own runtime name** (despite the VM-generated suffix), creation/GC/unload timestamps, weak reference status, and events/logs. Do not treat `getUnloadedClassCount()` incrementing by 1 as sole proof that *the exact hidden class just created* unloaded: the JVM may unload many other classes.

### 2.1. "Eligible to unload" differs from "has unloaded"

- `defineHiddenClass(bytes, false)` **does not command** the JVM to unload the class as soon as a method returns.
- `System.gc()` is only a **suggestion** for GC to collect; the JVM may ignore it or behave differently depending on collector and flags.
- Class unloading typically relates to suitable GC cycles, collector policies, memory pressure, and live references.
- A timeout elapsing without the weak reference being cleared means **unloading was not observed**, not automatically a JDK bug.
- `STRONG` does not mean the class lives **forever**: it is tied to the defining loader; when the loader becomes unreachable, the class can still unload under general rules.

In CI, tests acting as **smoke/observability** checks can report `OBSERVED`/`NOT_OBSERVED` instead of failing if no unload happens in a short window. If a product must guarantee resource bounds, run stress/soak tests with more deterministic conditions and measurements.

## 3. Designing a controlled experiment

We create **three separate hidden classes from the same `.class` template**. Each call to `defineHiddenClass()` defines a different runtime class; hence the runtime names receive different suffixes. In the program:

1. Read the class-file bytes of the nested `Template` class from the resource produced by `javac`.
2. Call `defineHiddenClass()` inside a helper so local `Lookup`/`Class<?>` variables stay scoped there, returning **only** the runtime name as a `String`, the `isHidden` flag, and a `WeakReference<Class<?>>` with a `ReferenceQueue`.
3. For group P, actively store `Lookup` in `static volatile Object pinnedLookup`; for groups W and S, store **no** strong reference.
4. Keep the app class loader alive throughout `main`. This serves as the control for group S.
5. Suggest GC a bounded number of times; then read reference and queue states.
6. Clear `pinnedLookup`, suggest GC again, and read again.
7. Read the total unloaded class count from `ClassLoadingMXBean`.
8. Run with unified logging for **per-class-name** evidence.

### 3.1. Complete example — weak, pinned, and STRONG

**File:** `src/demo/lifecycle/HiddenUnloadingProbe.java`. Runs on Java 17+, JDK only.

~~~java
package demo.lifecycle;

import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandles.Lookup.ClassOption;
import java.lang.management.ManagementFactory;
import java.lang.ref.Reference;
import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;

public class HiddenUnloadingProbe {
    static class Template {}

    // Intentional root to prove a Lookup can keep a class alive.
    static volatile Object pinnedLookup;

    // Contains no Class<?>/Lookup/MethodHandle strong reference.
    record Probe(String name, boolean hidden,
                 WeakReference<Class<?>> ref,
                 ReferenceQueue<Class<?>> queue) {}

    static Probe define(byte[] bytes, boolean strong, boolean pin)
            throws IllegalAccessException {
        MethodHandles.Lookup base = MethodHandles.lookup();

        MethodHandles.Lookup lookup = strong
                ? base.defineHiddenClass(
                    bytes, false, ClassOption.STRONG)
                : base.defineHiddenClass(bytes, false);

        Class<?> type = lookup.lookupClass();

        if (pin) {
            pinnedLookup = lookup; // Only group P is strongly retained.
        }

        ReferenceQueue<Class<?>> queue = new ReferenceQueue<>();
        return new Probe(
                type.getName(),
                type.isHidden(),
                new WeakReference<>(type, queue),
                queue);
    }

    static void tryGc(int attempts) throws InterruptedException {
        for (int i = 0; i < attempts; i++) {
            System.gc();      // Hint only, does not guarantee GC.
            Thread.sleep(50); // Bounded wait.
        }
    }

    static boolean wasEnqueued(Probe probe) {
        Reference<? extends Class<?>> ref;
        boolean seen = false;
        while ((ref = probe.queue().poll()) != null) {
            if (ref == probe.ref()) {
                seen = true;
            }
        }
        return seen;
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes;
        try (InputStream in = Template.class.getResourceAsStream(
                "HiddenUnloadingProbe$Template.class")) {
            if (in == null) {
                throw new IllegalStateException("Missing class bytes");
            }
            bytes = in.readAllBytes();
        }

        long unloadedBefore = ManagementFactory
                .getClassLoadingMXBean().getUnloadedClassCount();

        Probe weak   = define(bytes, false, false); // Group W
        Probe pinned = define(bytes, false, true);  // Group P
        Probe strong = define(bytes, true, false);  // Group S

        System.out.println("threeHidden="
                + (weak.hidden() && pinned.hidden()
                && strong.hidden()));
        System.out.println("uniqueRuntimeNames="
                + (!weak.name().equals(pinned.name())
                && !weak.name().equals(strong.name())));

        // Print names to correlate with the JVM unload log file.
        System.out.println("weakRuntimeName=" + weak.name());
        System.out.println("pinnedRuntimeName=" + pinned.name());
        System.out.println("strongRuntimeName=" + strong.name());

        tryGc(12);

        System.out.println("whilePinned.pinnedAlive="
                + (pinned.ref().get() != null));
        System.out.println("whileLoaderAlive.strongAlive="
                + (strong.ref().get() != null));
        System.out.println("weakClearedObserved="
                + (weak.ref().get() == null));
        System.out.println("weakEnqueuedObserved="
                + wasEnqueued(weak));

        // Release the root created by the test itself.
        pinnedLookup = null;

        tryGc(12);

        System.out.println("afterRelease.pinnedClearedObserved="
                + (pinned.ref().get() == null));
        System.out.println("afterRelease.pinnedEnqueuedObserved="
                + wasEnqueued(pinned));
        System.out.println("afterRelease.strongAlive="
                + (strong.ref().get() != null));

        long unloadedAfter = ManagementFactory
                .getClassLoadingMXBean().getUnloadedClassCount();
        System.out.println("aggregateUnloadedDelta="
                + (unloadedAfter - unloadedBefore));
    }
}
~~~

**Compile:** From the directory containing `src`:

~~~bash
javac --release 17 -encoding UTF-8 -d out \
  src/demo/lifecycle/HiddenUnloadingProbe.java
~~~

On Windows PowerShell, use an equivalent single-line command:

~~~powershell
javac --release 17 -encoding UTF-8 -d out src/demo/lifecycle/HiddenUnloadingProbe.java
~~~

**Run with class unloading log** (one line, JDK 17+):

~~~bash
java -Xlog:class+unload=info:file=class-unload.log:uptime,level,tags -cp out demo.lifecycle.HiddenUnloadingProbe
~~~

`class-unload.log` is a file created by the JVM in the working directory. The filename and `-Xlog` syntax apply to modern HotSpot/OpenJDK; if another JVM does not support the same log tags, consult that VM's documentation rather than relying on an unsupported option.

### 3.2. Output from **an actual run** on JDK 24

The output below is an **observed sample**, not a set of values every VM must print identically. The VM-generated `0x...` suffixes will differ, and observed GC states may vary by collector/timing.

~~~text
threeHidden=true
uniqueRuntimeNames=true
weakRuntimeName=demo.lifecycle.HiddenUnloadingProbe$Template/0x00000210fe001800
pinnedRuntimeName=demo.lifecycle.HiddenUnloadingProbe$Template/0x00000210fe001c00
strongRuntimeName=demo.lifecycle.HiddenUnloadingProbe$Template/0x00000210fe002000
whilePinned.pinnedAlive=true
whileLoaderAlive.strongAlive=true
weakClearedObserved=true
weakEnqueuedObserved=true
afterRelease.pinnedClearedObserved=true
afterRelease.pinnedEnqueuedObserved=true
afterRelease.strongAlive=true
aggregateUnloadedDelta=2
~~~

In that exact same run, the JVM log also showed:

~~~text
[0.166s][info][class,unload] unloading class demo.lifecycle.HiddenUnloadingProbe$Template/0x00000210fe001800 0x00000210fe001800
[0.810s][info][class,unload] unloading class demo.lifecycle.HiddenUnloadingProbe$Template/0x00000210fe001c00 0x00000210fe001c00
~~~

**How to read this:**

- `threeHidden=true` confirms all three defined classes are hidden. This is a deterministic assertion for a valid class-file template.
- `uniqueRuntimeNames=true` indicates three independent runtime classes; do not use the address suffix as a long-term ID.
- `whilePinned.pinnedAlive=true` shows that while `pinnedLookup` still holds the `Lookup`, group P's class remains reachable.
- `whileLoaderAlive.strongAlive=true` and `afterRelease.strongAlive=true` show group S has not unloaded while the defining loader stays alive. It is the **control** for the `STRONG` policy.
- `weakClearedObserved=true` + `weakEnqueuedObserved=true` are signals from Java references: W's `Class<?>` mirror was collected/enqueued.
- After releasing `pinnedLookup`, group P was also observed cleared/queued. This indicates the test's own root had been preventing P from being freed.
- `aggregateUnloadedDelta=2` indicates total unloaded classes increased by 2 during the observation window. This count **does not by itself identify** which classes; the two JVM log lines with **matching runtime names** provide per-class proof for W and P.

**If results differ:** It is completely possible to observe `weakClearedObserved=false`, `weakEnqueuedObserved=false`, `afterRelease.pinnedClearedObserved=false`, and `aggregateUnloadedDelta=0` within a short test interval. That means **unloading has not been observed yet**; recheck GC conditions, remaining roots, and whether logging is enabled rather than declaring the API broken.

### 3.3. Why must the `define(...)` helper return `Probe` instead of `Class<?>`?

The following test is **unsuitable** for proving unloading while a local still holds the class:

~~~java
// Illustrative snippet unsuitable for testing unloading.
Class<?> hidden = lookup.defineHiddenClass(bytes, false).lookupClass();
WeakReference<Class<?>> ref = new WeakReference<>(hidden);
System.gc();
System.out.println(ref.get() == null);
~~~

The variable `hidden` (and `lookup` if still live) can form a strong root right inside the test's stack frame. Although the JIT is permitted to determine a variable's live range has ended, you should not rely on a specific optimization.

In the main example, the helper creates `Lookup`/`Class<?>` and returns only:
- **String name** for log correlation.
- **Boolean flag** computed while the class is still alive.
- **Weak reference** and queue that add no strong reachability to the referent.

Group P deliberately keeps `Lookup` in a static field; groups W/S do not. This structure separates root issues from unloading behavior.

### 3.4. Why is `ReferenceQueue` an independent observation source?

When creating:

~~~java
// Illustration, placed inside a method when Class<?> type is available.
ReferenceQueue<Class<?>> q = new ReferenceQueue<>();
WeakReference<Class<?>> r = new WeakReference<>(type, q);
~~~

`r.get() == null` indicates the referent has been cleared. `q.poll()` lets you observe that the reference was enqueued after GC processed it. You must keep **the `WeakReference` object itself** alive long enough to read the queue state, without retaining the referent `type` in a cache.

**Do not equate**:
- `r.get() == null`: the weak reference has been cleared.
- `r.isEnqueued()`: legacy API that is unnecessary; reading the queue via `poll()`/`remove(timeout)` is more appropriate.
- `q.poll() == null`: no element is waiting at the moment of polling; not proof that the class is still alive.

`ReferenceQueue.poll()` removes an element from the queue. If multiple components read the same queue, another consumer might already have drained the event. In the sample, a dedicated queue per probe with a single reader keeps results clear.

### 3.5. Why is `ClassLoadingMXBean` only an aggregate signal?

`ManagementFactory.getClassLoadingMXBean().getUnloadedClassCount()` returns the **total number of unloaded classes** reported by the runtime, not broken down into hidden classes W/P/S. If a library, lambda-generated class, or other class unloads at the same time, the delta can exceed the number of classes the test created.

Use it to:
- Observe trends over a time interval / compare workloads.
- Detect whether the JVM reports any class unloading activity.
- Cross-check **at the system level** with logs/JFR.

Do not use it in a condition like `assertEquals(2, unloadedDelta)` in an ordinary unit test; it easily flakes due to the runtime and other classes.

## 4. JVM Unified Logging: direct evidence by runtime name

`-Xlog:class+unload=info` is the current logging option on HotSpot/OpenJDK. Do not use old tracing flag names; they are not the recommended choice in modern JVMs.

### 4.1. Running with logs printed to the console

~~~bash
java -Xlog:class+unload=info -cp out demo.lifecycle.HiddenUnloadingProbe
~~~

The JVM may print lines tagged `[class,unload]` alongside application stdout. When output is long, log to a file to avoid confusion.

### 4.2. Running with a dedicated log file and timestamps

~~~bash
java -Xlog:class+unload=info:file=class-unload.log:uptime,level,tags -cp out demo.lifecycle.HiddenUnloadingProbe
~~~

A line like:

~~~text
[0.810s][info][class,unload] unloading class demo.lifecycle.HiddenUnloadingProbe$Template/0x00000210fe001c00 0x00000210fe001c00
~~~

shows the VM recorded a **class unload event** for that runtime name. This matters far more than merely comparing total unloaded class counts.

**Proper correlation procedure:**

1. Print `weakRuntimeName`, `pinnedRuntimeName`, and `strongRuntimeName` **before** GC rounds.
2. After the run, search the log for the specific runtime names of W and P.
3. Check timing: P should not have unloaded during the phase while the root was held, assuming the program ran as designed; P can unload after releasing the root.
4. For S, while the defining loader remains alive, **do not expect** to see this class unload independently in the test.
5. Do not mix results from **different runs**, because runtime suffixes change.

**Absence of a `class,unload` line is not proof the class is still alive** unless you verify that logging was enabled, the VM supports the tags, an appropriate GC ran, and all roots were dropped.

## 5. JFR: an unload event source independent of text logs

Java Flight Recorder (JFR) provides the `jdk.ClassUnload` event. It is a structured source recording class-unloading events that can be analyzed alongside timestamps and other JVM data. **Do not assume this event is always enabled in default recording profiles.** The example code below explicitly calls `Recording.enable("jdk.ClassUnload")` before starting.

### 5.1. Complete JFR example

**File:** `src/demo/lifecycle/HiddenJfrProbe.java`. Requires JDK 17+ with the `jdk.jfr` module available (standard JDK distributions include this module). The program runs standalone, independent of `HiddenUnloadingProbe`.

~~~java
package demo.lifecycle;

import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.ref.WeakReference;
import java.nio.file.Path;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordingFile;
import jdk.jfr.consumer.RecordedEvent;

public class HiddenJfrProbe {
    static class Template {}

    static WeakReference<Class<?>> create(byte[] bytes) throws Exception {
        Class<?> type = MethodHandles.lookup()
                .defineHiddenClass(bytes, false).lookupClass();
        return new WeakReference<>(type);
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes;
        try (InputStream in = Template.class.getResourceAsStream(
                "HiddenJfrProbe$Template.class")) {
            if (in == null) {
                throw new IllegalStateException("Missing template");
            }
            bytes = in.readAllBytes();
        }

        // Pass the .jfr file path via command-line argument.
        Path out = Path.of(args[0]);
        boolean reclaimed;

        try (Recording recording = new Recording()) {
            // Must enable the event explicitly; do not rely on default profile.
            recording.enable("jdk.ClassUnload");
            recording.start();

            WeakReference<Class<?>> ref = create(bytes);
            for (int i = 0; i < 15 && ref.get() != null; i++) {
                System.gc();
                Thread.sleep(90);
            }

            reclaimed = ref.get() == null;
            Thread.sleep(400);  // Allow events to be recorded within the window.
            recording.stop();
            recording.dump(out);
        }

        long all = 0;
        long matches = 0;
        for (RecordedEvent event : RecordingFile.readAllEvents(out)) {
            if (event.getEventType().getName().equals("jdk.ClassUnload")) {
                all++;
                String name = event.getClass("unloadedClass").getName();

                // Do not rely on JFR's suffix separator character.
                if (name.contains("HiddenJfrProbe$Template")) {
                    matches++;
                }
            }
        }

        System.out.println("referenceClearedObserved=" + reclaimed);
        System.out.println("classUnloadEvents=" + all);
        System.out.println("matchingHiddenEvents=" + matches);
    }
}
~~~

**Compile and run:**

~~~bash
javac --release 17 -encoding UTF-8 -d out src/demo/lifecycle/HiddenJfrProbe.java
java -cp out demo.lifecycle.HiddenJfrProbe hidden-unload.jfr
jfr print --events jdk.ClassUnload hidden-unload.jfr
~~~

Example stdout observed when running on JDK 24:

~~~text
referenceClearedObserved=true
classUnloadEvents=1
matchingHiddenEvents=1
~~~

This is only **a single observation**; if the JVM does not unload during the test window or the recording cannot capture the event, event counts can be 0. The `contains("HiddenJfrProbe$Template")` check illustrates selecting relevant events; if an application generates many similarly named classes, combine runtime name, defining loader, timestamp, and other event fields to avoid misattribution.

A snippet of `jfr print` output on JDK 24 looks like:

~~~text
jdk.ClassUnload {
  unloadedClass = demo.lifecycle.HiddenJfrProbe$Template.0x0000022477007400 (classLoader = null)
  definingClassLoader = N/A
  eventThread = "VM Thread"
}
~~~

JFR's name representation in the example above contains `.0x...`, whereas `Class.getName()`/unified logs may display `/0x...`. **Do not compare the two name formats verbatim without understanding each source's formatting convention**; use the base name, suffix, and time/loader context appropriately.

### 5.2. Reading JFR properly

- `jdk.ClassUnload` must be **enabled** before unloading occurs.
- The recording must remain active during the exact observation window.
- The `unloadedClass` field identifies the class reported unloaded by the JVM, serving as an event-level correlation source.
- `RecordedEvent.getClass("unloadedClass")` returns class metadata **recorded inside the recording**, without reloading the unloaded runtime class into the application.
- JFR can add observation overhead and does not force the JVM to GC/unload. It is an **observation instrument**, not a mechanism to force reclamation.
- If using `.jfc` configuration files instead of `Recording.enable(...)`, inspect the specific `jdk.ClassUnload` setting inside the profile; do not guess from names like `default` or `profile`.

## 6. Combining sources into a well-founded conclusion

### 6.1. Recommended conclusion table

| Weak reference / queue | `ClassUnload` log/JFR for the exact runtime class | Conclusion |
| --- | --- | --- |
| Cleared + queue received exact ref | Matching unload event/log in name and time window | **Class unloading observed**; sources corroborate each other |
| Cleared or queued | No event seen yet | Evidence of **GC/reachability**, yet missing JVM unload confirmation; check config/timing |
| Not cleared | Matching event by name | **Contradiction to investigate**: mixed-up runtime name/run, reference/loader, logging, or test logic |
| Not cleared | No event | **Unloading not observed**; do not conclude API failure |
| Group P still pinned, or group S with live loader | No event | Matches control expectation, though verify the test truly retains the root/loader |
| Total `getUnloadedClassCount()` increased | No per-class details | **Only overall count increased**; insufficient proof for the target class |

`ReferenceQueue` and `WeakReference` typically change very close together during a GC cycle, so do not treat them as two completely independent measurements of JVM internals. The value of correlation lies in comparing signals from **Java reference processing** against **JVM unload logs/JFR events**. The MXBean adds system-level numbers.

### 6.2. What should a good test report record?

Do not merely report "PASS because `System.gc()` finished." A report might contain:

~~~text
JDK: 24 (HotSpot), Java source compatibility: 17
Mode: default weak hidden class
Runtime name: demo.lifecycle.HiddenUnloadingProbe$Template/0x...
Strong root: none by test design
Defining loader: application loader remains reachable
WeakReference cleared: observed
ReferenceQueue enqueue: observed
JVM class+unload log: matching class observed
JFR jdk.ClassUnload: observed in JFR run when enabled
MXBean unloaded count: increased (aggregate only)
Conclusion: class unloading observed in this execution
~~~

The runtime name line in the report is an **illustrative template**; replace it with the exact string printed on your machine, without reusing a suffix from another run.

For a test where unloading was not recorded, the conclusion should be `NOT_OBSERVED_WITHIN_WINDOW`, along with collector/JDK/flags, duration, primary roots, logging/JFR settings, and next investigation steps. Do not write `PASS: JVM never unloads hidden class` based on a single run where no event was seen.

## 7. Building less flaky tests

### 7.1. Isolate the class under test

- Use a `define(...)` helper so local `Lookup` and `Class<?>` go out of scope before suggesting GC; do not return strong references for groups W/S.
- If a method handle exists to a constructor/method of the hidden class, it can keep the class reachable: drop handles/caches/call sites when measuring unloadability.
- If an instance of the hidden class remains alive, do not expect the class to unload while the instance still needs it.
- Record names in a `String` for log correlation, but do not store `Class<?>` in a map just for logging.
- Watch out for `ThreadLocal`, running worker threads, callbacks, lambda caches, and static fields in the test harness.

### 7.2. Include positive and negative controls

**Anti-reclamation control (P):** Retain `Lookup` in `static volatile Object pinnedLookup`. While the root is held, the weak ref to that hidden class should still observe it as alive; after dropping the root, it can be cleared.

**STRONG control (S):** Add `ClassOption.STRONG`. While the app loader remains reachable, do not expect this class to unload independently. This group distinguishes the **STRONG** policy from the default, not "faster class unloading."

**Group under test (W):** Hold no strong root by design. If the JVM finds the class unreachable and performs appropriate GC/unloading, you can observe weak ref clearing and class unload events.

If P gets cleared **before** dropping the root, investigate the test logic: is the exact `Lookup` actually being retained, is the right weak reference being checked, or were logs mixed across runs?

### 7.3. Bounded waits and GC are hints, not contracts

The program uses 12 iterations of `System.gc()` sleeping 50 ms each to create a **bounded measurement window**. This is an experimental technique, **not a production requirement and not a guarantee of unloading**.

In environments with `-XX:+DisableExplicitGC`, `System.gc()` calls may not do what you expect; different collectors/configurations handle full GCs or class unloading differently. Do not write unit tests requiring `weakClearedObserved=true` on every machine/CI, as that can be flaky.

If deeper investigation is needed:
- Run a sufficiently long workload in a dedicated JVM to reduce noise.
- Record and keep collector and JVM flags identical across comparison groups.
- Keep the same runtime/JDK version when measuring regressions.
- Distinguish **heap** used for objects/bytes/weak refs from **native/metaspace** and class metadata.
- Use multi-run trend metrics and logs/JFR to confirm real unloading.
- Base pass/fail criteria on *stable workload resource levels* and *no remaining references retaining the class* rather than expecting fixed GC timing.

### 7.4. Altering the created class can invalidate the experiment

- `defineHiddenClass()` requires a lookup with full privilege access; class-file bytes must describe a class in the lookup class's package.
- Each definition creates a **new runtime class**, even when bytes are identical.
- Defining an **ordinary named class** with a new loader and dropping the loader tests **class-loader unloading**, not the same hypothesis as a weak hidden class while its defining loader stays alive.
- Adding `ClassOption.STRONG` changes unloading policy; do not use it in group W.
- Adding `NESTMATE` relates to nest access rights; it is not a way to force a hidden class to unload.
- Changing initialization (`initialize=true/false`) can affect timing, static state, and reachability, without changing the default-vs-STRONG nature. Keep configuration consistent when comparing.

## 8. Common mistakes

### Mistake 1 — Assuming `Class.forName(hidden.getName())` throwing means the class was unloaded

Incorrect. A hidden class cannot be looked up by ordinary binary name even while alive. Lifecycle checks must use reference processing and unload events.

### Mistake 2 — Retaining `Lookup` or `MethodHandle` and waiting for the class to unload

These objects can keep the class reachable. Place creation inside a helper, clear/cut unnecessary roots, and avoid long-lived static caches.

### Mistake 3 — Using `STRONG` yet expecting the class to unload while the application loader stays alive

`ClassOption.STRONG` binds the class to its defining loader. It is a lifecycle control, not an independent-unloading test mode.

### Mistake 4 — Treating `System.gc()` as a synchronous command that completes class unloading

`System.gc()` provides no deadline or guarantee that a class will unload; GC may ignore the hint. Use a reasonable timeout and conclude "not observed" when evidence is lacking.

### Mistake 5 — Reading `WeakReference.get()` only once immediately after creating the class

The object may still be reachable from a stack frame, GC may not have run, or references may not have been processed yet. Do not use a single immediate read as an absolute criterion.

### Mistake 6 — Treating `ReferenceQueue.poll() == null` as proof the class is still alive

An empty queue can mean not yet enqueued, already drained by another consumer, or GC has not processed it. Check both the weak ref and the queue, using a dedicated queue per probe.

### Mistake 7 — Treating an increase in `ClassLoadingMXBean` as meaning the exact target hidden class unloaded

The MXBean returns an **aggregate** count. Correlate runtime names in `class+unload` logs or JFR events.

### Mistake 8 — Enabling JFR and assuming `jdk.ClassUnload` is recorded by default

That specific event may be disabled by recording settings; call `recording.enable("jdk.ClassUnload")` or verify `.jfc` settings before concluding.

### Mistake 9 — Comparing `0x...` suffixes across JVM runs

The suffix is VM-assigned, not a persistent ID. Use the runtime name printed **during that exact run** and correlate within the time window.

### Mistake 10 — Treating the absence of logs as proof of survival

Missing logs can result from `-Xlog` not being enabled, the class not yet being eligible, GC not having run, or the VM not emitting events in that window.

### Mistake 11 — Assuming that because a hidden class unloaded, the app loader unloaded

A default hidden class can unload while the app loader stays alive. That is the very property being tested; loader unloading is a separate problem.

### Mistake 12 — Conflating "heap dropped," "metaspace dropped," and "class unloaded"

These are different metrics; the JVM may retain reserved areas or not return memory to the OS immediately after unloading. Do not demand that class unloading reduce RSS instantaneously.

### Mistake 13 — Using `finalize()` or instance finalizers to measure class unloading

Finalization is unreliable and no longer appropriate for building modern lifecycle tests. Use `java.lang.ref`, JVM logs, and JFR instead of finalizers.

## 9. Practice exercises

**Exercise 1 — Meaning of groups W and S.**  
You keep the defining loader alive. Group W defines a default hidden class; group S uses `ClassOption.STRONG`. After GC, W can unload while S does not. What does this demonstrate?

**Answer:** By default, a hidden class can unload independently of its defining loader when no strong roots remain; the `STRONG` option ties its unloading lifecycle to the loader like an ordinary class.

**Exercise 2 — Bug from the test itself holding a root.**  
You store a `MethodHandles.Lookup` on a hidden class in a static map for debugging and then see `weakRef.get() != null`. What should you fix before concluding the JVM does not unload?

**Answer:** Drop/cut that strong reference (and any other references via `Class<?>`/instances/handles), move class creation into a helper, and re-observe using logs/JFR.

**Exercise 3 — Why shouldn't you write `assertTrue(weakRef.get() == null)` right after `System.gc()`?**

**Answer:** GC and class unloading have no timing guarantees; the reference may still be live, or the collector may not perform class unloading during that invocation. In CI, classify as not observed or use dedicated tests under controlled runtime conditions.

**Exercise 4 — `getUnloadedClassCount()` increases by 4, yet the log does not show your hidden class's name. Can you conclude it unloaded?**

**Answer:** No. The MXBean count is JVM-wide and could come from other classes. Per-class data or verification of instrumentation and time windows is required.

**Exercise 5 — A JFR recording ran, yet `jfr print --events jdk.ClassUnload` has no events. What do you check?**

**Answer:** Verify whether `jdk.ClassUnload` was enabled before the unload occurred; whether the recording covered the right measurement window; whether any class actually unloaded; the JVM/JDK and collector; and cross-check unified logs and the weak-ref queue.

**Exercise 6 — You see `weakClearedObserved=true` and a JVM log line with group W's exact runtime name. What is a reasonable conclusion?**

**Answer:** There is corroborated evidence from Java reference processing and the JVM that **the target hidden class unloaded in this run**. Do not generalize that every run will have identical timing.

**Exercise 7 — A class has unloaded, yet process RSS has not dropped. Does this contradict the result?**

**Answer:** Not necessarily. The JVM may retain committed/reserved memory; metaspace management and native allocators are not required to return every region to the OS the instant a class unloads.

## 10. Checklist before reporting results

- [ ] Confirmed created classes are hidden via `isHidden()`; each probe has a distinct runtime name.
- [ ] Group W holds no `Class<?>`, `Lookup`, `MethodHandle`, or instance via live strong roots.
- [ ] Group P has an active root and releases it at the intended point.
- [ ] Group S uses `ClassOption.STRONG`, and the defining loader stays reachable during the test window.
- [ ] A bounded wait duration is used; JDK version, collector, GC options, and class unloading flags are recorded.
- [ ] Weak reference and reference queue are read for **the exact probe**.
- [ ] `-Xlog:class+unload=info` is enabled and the target class's runtime name is saved for correlation.
- [ ] If using JFR, the `jdk.ClassUnload` event is explicitly enabled prior to GC/unloading.
- [ ] `ClassLoadingMXBean` is interpreted as aggregate data, not substituted for per-class proof.
- [ ] Conclusions distinguish **OBSERVED**, **NOT_OBSERVED_WITHIN_WINDOW**, and **BLOCKED_BY_STRONG_REFERENCE**, without asserting GC guarantees.
- [ ] This test is not treated as a security boundary for untrusted bytecode. Hidden classes still execute bytecode inside the process.

## Key takeaways

- **Default:** a hidden class can unload even while its defining loader remains alive, if no strong references remain.
- **`STRONG`:** the class follows the loader's lifecycle; it does not unload independently while the loader is reachable.
- **No guaranteed "immediate unload" action:** `System.gc()` is only a hint; GC and unloading depend on JVM/collector/reachability.
- **Controlled testing:** unpinned weak, pinned weak, and STRONG groups help catch tests retaining classes themselves.
- **Multi-source evidence:** `WeakReference` + `ReferenceQueue` show the referent was GC'd; `-Xlog:class+unload` and `jdk.ClassUnload` show per-class JVM events; MXBeans show overall trends.
- **Accurate conclusions:** "unloading observed in this run" is completely different from "will unload in N milliseconds on every machine."

## Current official references

- [JDK 25 API — `MethodHandles.Lookup#defineHiddenClass`: unload behavior and `STRONG`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [JDK 25 API — `MethodHandles.Lookup.ClassOption.STRONG`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html)
- [OpenJDK — JEP 371: Hidden Classes](https://openjdk.org/jeps/371)
- [JDK 25 — `WeakReference` and `ReferenceQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/package-summary.html)
- [JDK 25 — `ClassLoadingMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html)
- [JDK 25 — `java` command / Unified Logging (`-Xlog`)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [JDK 25 — JFR `Recording` API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [JDK 25 — JFR `RecordingFile` API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)
