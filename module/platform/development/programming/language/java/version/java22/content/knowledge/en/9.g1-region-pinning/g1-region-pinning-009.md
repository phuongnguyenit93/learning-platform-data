# Measure effectiveness on the target JDK under realistic load before tuning G1

G1 Region Pinning was introduced in JDK 22 through JEP 423. This change allows G1 to continue collecting the heap while a thread is inside a JNI critical region holding a reference to a Java object. G1 keeps the needed objects in their current location while collecting other heap areas.

This feature remains present in G1 on modern JDKs, including JDK 25 LTS and JDK 27. It is automatic collector behavior, not a Java API, and has no separate flag to enable or disable region pinning. Therefore, the right way to evaluate it is to measure the application on the exact target JDK and deployment environment, observe actual GC and latency, and only then decide whether G1 configuration needs adjustment.

## 1. What does JEP 423 change?

G1 divides the Java heap into many **regions**. During collection, G1 typically moves live objects out of regions selected for reclamation, then reuses that memory.

Some native libraries use JNI to obtain pointers to Java array or string data. For example, the **GetPrimitiveArrayCritical(...)** and **ReleasePrimitiveArrayCritical(...)** function pair creates a JNI critical region. If the JVM returns a direct pointer to data on the heap, the object must be kept at a valid location until native code releases the pointer; the JVM may also return a copy instead of pinning the original object.

Before region pinning, some G1 code paths had to delay or could not perform collection while a critical region was active. JEP 423 changes how G1 handles this situation:

1. The native thread still holds a reference to the Java object inside the critical region.
2. G1 can continue running garbage collection rather than waiting for the entire critical region to end.
3. The region containing the object used by native code is kept in place so the pointer remains valid.
4. G1 can collect other regions in the heap.
5. When the pinned area is no longer held, G1 can return regions that hit evacuation failure to the candidate list for collection in later cycles.

Region pinning reduces interference between JNI critical regions and GC activity. It does not turn G1 into a real-time collector and does not guarantee every pause will be shorter.

### Scope of impact

| Scenario | Meaning of region pinning |
|---|---|
| Application has JNI critical regions using **GetPrimitiveArrayCritical** or similar functions and holds pointers to original heap data | G1 can continue collecting other regions while objects used by native code stay in place |
| Application does not use JNI critical regions | There is no such execution path to yield direct benefit from JEP 423 |
| Application uses only the Java heap and standard Java operations | Pinning behavior is not a reason by itself to change G1 configuration |
| Application uses FFM to operate on native memory | Do not assume FFM is pinning the Java heap; identify the library's actual native call path |

JEP 423 is an internal G1 change. Applications do not need to modify Java code or add JVM options to use this feature when running with G1.

## 2. Region pinning does not change the JNI critical region contract

Region pinning does not remove JNI constraints. According to the JNI specification, after calling **GetPrimitiveArrayCritical(...)**, native code must call the corresponding release function within a short time. Inside a critical region, native code must not call other JNI functions or system calls that could cause the current thread to block waiting for another Java thread.

Example of functions that must be paired:

~~~c
jboolean isCopy = JNI_FALSE;

jint *values = (*env)->GetPrimitiveArrayCritical(
    env, array, &isCopy
);

if (values == NULL) {
    return; // JVM may have thrown OutOfMemoryError
}

/* Process data briefly; make no other JNI calls,
   and do not wait on I/O or another Java thread. */

(*env)->ReleasePrimitiveArrayCritical(
    env, array, values, 0
);
~~~

This snippet only illustrates the acquire-and-release pointer lifecycle. If **isCopy** is passed, JNI reports whether the JVM returned a copy or the original data area; you must not assume the pointer always points directly to the array on the heap. Real native code must handle errors, array sizes, and the appropriate release mode.

Guidelines when reviewing JNI libraries:

- Release the pointer immediately after finishing the processing that needs direct data access.
- Do not hold pointers across I/O operations, lock waits, thread waits, or unbounded work.
- Do not call other JNI functions inside critical regions.
- Check the returned pointer value; the JVM may fail to grant access.
- Do not save the pointer after calling the corresponding release function.

G1 can collect other regions while a pinned object is still in use. That does not permit native code to hold pointers longer or ignore JNI rules.

Reference: [JNI Specification — GetPrimitiveArrayCritical and ReleasePrimitiveArrayCritical](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/functions.html).

## 3. Identify the actual collector on the target JDK

Do not rely on a development machine's configuration to infer the collector in production. You must identify the JDK, distribution, CPU/RAM resources, container limits, and the actual collector chosen by the JVM.

As of 2026-11-25, JDK 27 reached GA on 2026-09-15:

- **JDK 27** is the latest feature release. Under JEP 523, G1 is the default collector in all environments, including resource-constrained environments.
- **JDK 25** is the latest LTS. Default collector selection can depend on the environment; in some constrained environments, the JVM may select Serial GC.
- If you need to ensure measurements run with G1 across multiple environments or JDK versions, you can explicitly specify **-XX:+UseG1GC**.

Example of checking the runtime version:

~~~shell
java -version
~~~

To view the effective JVM flags of a process:

~~~shell
jcmd <pid> VM.flags -all
~~~

You can check the value of **UseG1GC** in the flag list. GC startup logs also indicate which collector the JVM uses. On JDK 27, G1 is selected by default; add **-XX:+UseG1GC** only when needed to make comparisons explicit or ensure the same collector across environments.

Do not assume two processes running the same Java version have identical configurations. Container CPU quotas, memory limits, JVM arguments, and deployment platform launchers can all alter runtime choices.

## 4. Set up measurements with realistic load

Before changing G1, determine what the application needs to improve. For example:

- Request p99 latency exceeds the SLO.
- Throughput drops as load rises.
- CPU spent on GC accounts for a large share.
- GC pauses run long or occur too frequently.
- Heap grows high, Full GCs appear frequently, or container memory pressure occurs.

Then run measurements with a production-representative workload.

### Keep comparison conditions consistent

Record the following factors for every run:

| Factor | What to hold constant or record |
|---|---|
| JDK | Vendor, full version, build, and update |
| Application | Commit/build, configuration, JNI and native libraries |
| Host machine | CPU, RAM, architecture, operating system |
| Container | CPU quota, memory limit, requests/limits, and how heap is sized |
| JVM | **-Xms**, **-Xmx**, collector, and GC flags |
| Workload | Input data, request distribution, payload sizes |
| Load | Client count, concurrency, request rate, and run duration |
| Application state | Warm-up, caches, connection pools, and preloaded data |

Do not compare a run on a developer machine with a run in production and conclude the difference came from G1. Differences in CPU quota, memory, data, or load levels can skew results.

### Run long enough to observe GC cycles

A short benchmark might capture only young collections without going through concurrent marking and mixed collections. For applications with large heaps, run long enough to observe GC phases occurring under normal and high load.

The process should include:

1. Warm up the application so the JIT compiler, caches, and connection pools reach steady state.
2. Run a representative workload, including realistic request distributions and concurrency.
3. Collect data across multiple GC cycles and high-load periods.
4. Repeat measurements multiple times to reduce environmental noise.
5. Compare runs under identical deployment conditions.

If evaluating a configuration change, alter only one group of parameters per test round. This helps identify which parameter caused the observed change.

## 5. Metrics to monitor

Do not look only at GC count or the duration of a single pause. Combine JVM metrics with application metrics.

| Category | Metric | Meaning |
|---|---|---|
| Application | Throughput, requests/second | Capacity to process work |
| Application | p50, p95, p99, p99.9 latency | Latency distribution, especially tail latency |
| Application | Error rate and timeouts | User-facing impact |
| Resources | Process CPU, CPU throttling | Distinguish GC cost from CPU starvation |
| Memory | Heap used, post-GC occupancy, RSS | Distinguish heap pressure from native/container memory pressure |
| GC | Collection count, collection type, pause duration | Frequency and duration of application stops |
| GC | Total pause time in measurement window | Amount of time the application actually stopped due to GC |
| GC | Allocation rate and promotion | Pressure from object creation and promotion to old generation |
| GC | Full GC, evacuation failure, humongous regions | Signs of missing destination space, heap pressure, or fragmentation |

G1 performs part of its work concurrently with application threads. Therefore, **total GC time** and **total application pause time** are two different quantities. When evaluating latency impact, look at pause times and correlate timestamps with slow requests.

For region pinning, watch for logs with the **Pinned** reason. However, seeing a single Pinned line is not enough to conclude pinning is the main cause of reduced throughput or higher p99. Examine frequency, duration, heap pressure, and application metrics within the same time window.

## 6. Collecting GC logs on current JDKs

Unified Logging is the current way to record GC activity.

### Info-level logging

You can start with:

~~~shell
java -XX:+UseG1GC -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

On JDK 27, **-XX:+UseG1GC** is explicit; G1 is already the default collector in all environments. On JDK 25, this option is useful when you need to ensure the benchmark process actually uses G1.

GC logs help identify:

- Collection type: young, concurrent start, mixed, or full.
- Heap occupancy before and after collection.
- Pause duration.
- Evacuation failures and reasons.
- Heap and region changes, plus information related to humongous objects.

### Increasing detail when diagnosing

When info logs do not yet explain a pause or time-consuming phase, collect more detailed logs:

~~~shell
java -XX:+UseG1GC -Xlog:gc*=debug:file=gc-debug.log:time,uptime,level,tags -jar app.jar
~~~

Debug level produces more logs and can increase I/O write overhead. Enable it only for the investigation window, and check logging overhead in a production-like environment.

Several useful log tag sets:

| Log tag set | Purpose |
|---|---|
| **gc** | GC type, pauses, heap occupancy, and evacuation failures |
| **gc+cpu** | Compare user, system, and real time during pauses |
| **gc+heap** | Track heap and region counts, including humongous regions |
| **gc+phases** | Inspect duration of each collection phase |
| **gc+ergo+cset** | Inspect how G1 selects the collection set and predicts time |

Oracle recommends starting with **-Xlog:gc*=debug** when diagnosing G1, then narrowing logs to the observed issue. Reference [Garbage-First Garbage Collector Tuning — JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html).

## 7. Using JDK Flight Recorder to inspect GC impact

GC logs describe collector decisions and phases. JDK Flight Recorder (JFR) helps view GC pauses in the context of application activity, CPU, and memory.

You can start a recording when running the application:

~~~shell
java -XX:+UseG1GC -XX:StartFlightRecording=filename=gc-profile.jfr,settings=profile,duration=30m -jar app.jar
~~~

The 30-minute duration is only an example; choose a window long enough to observe the application's workload and GC cycles. When collecting in production, evaluate overhead and the environment's recording storage policy.

Use the **jfr** tool to view a summary of the recording:

~~~shell
jfr summary gc-profile.jfr
~~~

Print GC pause events:

~~~shell
jfr print --events jdk.GCPhasePause gc-profile.jfr
~~~

In JDK Mission Control, you can view GC pauses, total pause time, heap usage, CPU, and related events along a timeline. Correlate pause timestamps with request latency to determine whether slow requests coincide with stop-the-world pauses.

When investigating GC, avoid enabling heap statistics collection just for extra data if unnecessary. Requesting heap statistics can trigger additional old collections and alter the behavior being measured. See [Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html).

## 8. Correctly interpreting pinning-related evacuation failures

On JDK 27, G1 can record an evacuation failure with one or both of the reasons **Allocation** and **Pinned**.

Example:

~~~text
GC(26) Pause Young (Normal) (G1 Evacuation Pause)
(Evacuation Failure: Allocation/Pinned)
2159M->402M(3000M) 6.108ms
~~~

These two reasons are not synonymous:

| Reason | Meaning | Investigation direction |
|---|---|---|
| **Pinned** | G1 encountered an object that cannot be moved because it is held for native code use, e.g., via **GetPrimitiveArrayCritical()** or similar JNI | Inspect JNI call paths, critical region hold times, and occurrence counts |
| **Allocation** | G1 could not find enough destination space to move objects in the collection set | Inspect heap pressure, allocation rate, concurrent marking, and heap capacity |

If G1 cannot move all objects out of a region, that region is temporarily unusable for allocation. G1 turns regions that hit evacuation failures into candidates for subsequent collections. Region pinning allows G1 to continue collecting other areas at the same time.

When reading logs, answer these questions:

1. Does **Pinned** appear, or only **Allocation**?
2. Does the occurrence rate rise when JNI load increases?
3. Do those occurrences coincide with p99 latency spikes or throughput drops?
4. Does the heap still have enough free regions, or is it experiencing allocation pressure?
5. Are the affected regions collected in subsequent collections?

**Pinned** is a signal to investigate, not an instruction to immediately increase heap size or adjust region size. If the cause is **Allocation**, changes related to JNI critical regions may not resolve the problem.

Reference [Evacuation Failure — JDK 27 G1 GC](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html).

## 9. Tuning G1 after gathering evidence

Oracle's general recommendation is to start with G1's default configuration. Only change parameters when logs and metrics show a specific problem.

| Observed evidence | Investigation or testing direction |
|---|---|
| Pauses exceed latency target while throughput has headroom | Try tuning the pause-time goal via **-XX:MaxGCPauseMillis** |
| GC takes significant time, heap has ample headroom, and application prioritizes throughput | Try relaxing the pause-time goal or evaluating a larger heap size |
| Young collections have long Object Copy phases and many surviving objects | Investigate young generation size and survivor ratio before altering limits |
| Mixed collections spend significant time on old regions | Inspect **gc+ergo+cset=debug**; only then consider parameters such as **G1MixedGCCountTarget** |
| Full GCs appear after Allocation evacuation failures | Investigate allocation rate, concurrent marking timing, heap capacity, and humongous objects |
| Humongous regions account for a high proportion and signs of fragmentation appear | Inspect object and region sizes before considering **-XX:G1HeapRegionSize** |
| Logs show real pause much larger than combined user/system time | Investigate CPU throttling, OS, memory allocation, or environmental I/O |

### Pause-time goal is not a latency guarantee

Example:

~~~shell
java -XX:+UseG1GC -XX:MaxGCPauseMillis=150 -jar app.jar
~~~

**-XX:MaxGCPauseMillis** is a target for G1 to adjust the amount of work per pause. It is not a hard limit and does not guarantee every pause is under 150 ms.

A lower pause target may cause G1 to collect more frequently or do less work per pause, thereby affecting throughput. Evaluate both latency and throughput after any change.

### Avoid locking young generation size without reason

Do not arbitrarily set **-Xmn**, **-XX:NewRatio**, or restrict the young generation to a fixed size. G1 uses young generation sizing to regulate pause times; locking that size can disable automatic pause control.

When migrating from another collector to G1, Oracle recommends starting by removing legacy GC flags, then setting only heap size and pause-time goal if measurements show it is necessary.

## 10. Distinguishing JEP 423's effect from other JDK changes

JEP 423 is included in JDK 22 and continues to be used when applications run G1 on modern JDKs. However, when comparing JDK 22 with JDK 25 or JDK 27, you cannot attribute all performance changes to region pinning.

Later JDK releases also include other changes in the compiler, runtime, G1, and collector selection. For example, JDK 27 makes G1 the default collector in all environments via JEP 523. A measurement across two JDK versions therefore reflects the combined runtime changes, rather than isolating JEP 423 alone.

If you need to evaluate the impact of a JDK upgrade:

- Keep the same application, native libraries, workload, and heap configuration.
- Record the exact collector selected on each version.
- Measure the same application and GC metrics.
- Note other runtime changes between the two versions.
- Draw conclusions only about the overall impact of the upgrade, unless you have a dedicated experiment capable of isolating a single change.

JEP 423 has no toggle flag to run a direct A/B test on the same JDK. Do not invent a hypothetical JVM flag to disable region pinning. To determine whether the feature is relevant to an issue, check if the application uses JNI critical regions, monitor for **Pinned** signals, and correlate with metrics under real workload.

## 11. Practical workflow before changing G1 configuration

1. **Define the goal.** Choose the SLO to improve: p99 latency, throughput, CPU, heap footprint, or Full GC rate.
2. **Verify the runtime.** Record the vendor, JDK build, actual collector, CPU quota, memory limit, and all JVM flags.
3. **Check JNI.** Identify which libraries use **GetPrimitiveArrayCritical()**, **GetStringCritical()**, or similar APIs; verify critical regions are released properly.
4. **Measure baseline.** Run a production-like workload with the current configuration, collecting GC logs, JFR, and application metrics.
5. **Analyze root causes.** Distinguish long pauses, frequent GCs, Allocation failures, Pinned failures, Full GCs, and CPU throttling.
6. **Test one change.** Pick a parameter matching the identified cause; keep other conditions stable.
7. **Re-measure and compare.** Repeat the workload and compare latency distributions, throughput, CPU, heap, and total pause time.
8. **Validate on real deployment.** Deploy to a canary or small group of instances, monitor under peak load, and roll back if metrics degrade.

If there is no evidence that G1 is causing a problem, keeping the default configuration is usually a good choice. If signs of pinning appear, prioritize inspecting JNI critical regions and pointer hold times before changing heap size or unrelated GC parameters.

## Official references

- [JEP 423 — Region Pinning for G1](https://openjdk.org/jeps/423): goals and design of region pinning in JDK 22.
- [JDK 22 Release Notes — Region Pinning for G1](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html): describes G1 continuing collection while JNI critical regions hold references to Java objects.
- [JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523): default collector selection change in JDK 27.
- [JDK 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html): regions, collection cycles, evacuation failure, and collector status.
- [JDK 27 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html): default configuration recommendations, GC logging, and latency/throughput diagnostics.
- [JNI Specification — GetPrimitiveArrayCritical](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/functions.html): constraints, `isCopy` values, and lifecycle of JNI critical regions.
- [Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html): using JFR to analyze GC pauses and application activity.
