# Enabling Native Memory Tracking and Comparing VM.native_memory

When a Java application increases RAM usage, looking at the Java heap alone is rarely enough to find the cause. The process also uses native memory for class metadata, thread stacks, code cache, garbage collector structures, and many internal JVM components. **Native Memory Tracking (NMT)** is a HotSpot feature that tracks these internal memory groups. The diagnostic command **jcmd VM.native_memory** reads NMT metrics and allows comparing against a previously created baseline.

In Java 16, NMT can be used alongside Elastic Metaspace improvements to observe the Class memory category. This usage remains applicable in modern HotSpot JDKs. This lesson focuses on enabling the right mode, creating a baseline after warm-up, reading **summary.diff** and **detail.diff**, and correlating results with Metaspace, RSS, and operating system memory limits.

## 1. What Are NMT and VM.native_memory?

NMT is a diagnostic feature of the **Java HotSpot VM**. It records internal memory usage managed by HotSpot and aggregates it by subsystem or by allocation call site.

**VM.native_memory** is the diagnostic command that **jcmd** sends to the JVM to read NMT data. These two names are not two independent tracking systems:

| Component | Role |
|---|---|
| Native Memory Tracking | Mechanism recording HotSpot's internal native memory categories. |
| **-XX:NativeMemoryTracking** | JVM option selecting the tracking level at startup. |
| jcmd | Tool sending diagnostic commands to a running JVM. |
| VM.native_memory | JVM command to print reports, create baselines, and view diffs. |

NMT is only present in HotSpot and HotSpot-based JDK distributions that support this feature. It is not a mandatory Java SE API; do not assume every JVM vendor provides the same flags or output.

## 2. Which Memory Regions Does NMT Help Observe?

NMT groups memory by subsystem. Common categories include:

| Category | Typical Contents |
|---|---|
| Java Heap | Address space and committed memory dedicated to the heap. |
| Class | Class metadata, Metaspace, and class space. |
| Thread | Thread structures, stacks, and related memory regions. |
| Code | Code cache and generated machine code. |
| GC | Data structures and memory regions serving the garbage collector. |
| Compiler | Internal memory of the compiler. |
| Internal | JVM memory not belonging to other separate categories. |
| Symbol | Symbols and related data. |
| Native Memory Tracking | Memory used by NMT itself to perform tracking. |
| Module, Logging, Arguments, Arena Chunk | Memory serving the corresponding subsystems. |

The category list can vary by JDK release and configuration. Some builds add **GCCardSet**, which is a category related to G1's remembered set. Read the actual categories in the output of the running JVM.

NMT is especially useful when:

- Heap is relatively stable yet RSS or container memory keeps climbing.
- You want to know whether Class, Thread, Code, or GC is growing.
- You need to compare native memory before and after a workload.
- Investigating Metaspace or Compressed Class Space usage in applications with many class loaders.
- You want to locate allocation call sites of internal HotSpot regions when detail tracking is enabled.

## 3. NMT Does Not Measure Total Process RAM

This is the most important limitation when reading reports. NMT tracks HotSpot's internal memory, not every native allocation in the process.

NMT does not fully track:

- Native memory allocated by code outside the JVM, such as JNI or third-party C/C++ libraries.
- Allocations made by JDK class libraries.
- All memory associated with Class Data Sharing (CDS) archives.
- All components of RSS, shared mappings, page cache, or memory charged to the container by the OS.

Therefore, total **committed** in NMT does not necessarily equal process RSS or cgroup **memory.current**. If RSS increases while NMT stays nearly flat, check native libraries, JNI, direct/mapped buffers, memory mappings, and operating system metrics.

NMT is also not a heap profiler. Although reports contain a Java Heap category, it does not show which Java objects retain the most heap. Use heap dumps, JFR, or heap analysis tools when the question involves object retention.

## 4. Choosing summary or detail

HotSpot provides three modes:

| Mode | How Data Is Collected | When to Use |
|---|---|---|
| off | NMT disabled; this is the default. | When tracking is not needed. |
| summary | Aggregates memory by subsystem/category. | Tracking trends and identifying growing categories. |
| detail | Adds allocation info by call site and virtual memory regions. | Deeper investigation after identifying a suspicious category. |

Example enabling summary:

~~~bash
java -XX:NativeMemoryTracking=summary -jar inventory-service.jar
~~~

Enabling detail:

~~~bash
java -XX:NativeMemoryTracking=detail -jar inventory-service.jar
~~~

**summary** is usually a sensible starting point because reports are easier to read. **detail** generates additional data about call sites and virtual memory maps, useful when pinpointing allocation locations, though it also increases the volume of data to process.

## 5. Enabling NMT at JVM Startup

NMT must be enabled via a JVM option **before the application starts**. You cannot enable or restart NMT via **jcmd** on a JVM that launched with NMT disabled.

If a process is already running without NMT enabled:

1. Schedule a restart per operational procedures.
2. Add **-XX:NativeMemoryTracking=summary** or **detail** to the startup configuration.
3. Restart the application.
4. Confirm the new JVM received the option.
5. Use **jcmd** to retrieve reports.

Do not confuse running **jcmd <pid> VM.native_memory** with enabling NMT. That command only queries data the JVM has already collected.

### 5.1. Confirming the Option Is Effective

You can inspect JVM flags:

~~~bash
jcmd 12345 VM.flags
~~~

Or view the process command line:

~~~bash
jcmd 12345 VM.command_line
~~~

Replace **12345** with the actual PID. Use **jcmd <pid> help VM.native_memory** to inspect command syntax supported by the exact runtime.

### 5.2. Configuring Services or Containers

Place the option in the application's exact startup configuration:

- systemd service: add to `ExecStart` or the JVM config file read by the service.
- Container: add to command/entrypoint or the image's JVM configuration variable.
- Script: add to the JVM options list before `-jar`, `-m`, or main class.
- jpackage launcher: configure Java options for the application launcher.

Do not set the option globally in the environment if only one service needs NMT. Document the active mode in the deployment configuration so operators know whether the process carries tracking overhead.

## 6. Understanding the Cost of Enabling NMT

Oracle documentation notes that enabling NMT can reduce JVM performance by roughly **5–10%**, depending on workload and tracking level. NMT also adds two machine words to the header of allocations made via malloc; memory used by NMT itself is also tracked by NMT.

Therefore:

- Measure performance before and after enabling NMT on a representative workload.
- Start with **summary** if the goal is simply tracking categories.
- Use **detail** during investigation phases requiring call sites.
- Do not enable **detail** broadly across the entire fleet without evaluating overhead and output storage cost.
- When investigating production, pick a canary or small group of observable instances for comparison.

Do not interpret 5–10% as a fixed number for all applications. Actual impact depends on JVM, workload, allocation rate, and environment.

## 7. Using jcmd to Find the JVM and Read Reports

**jcmd** resides in the JDK's `bin` directory. List accessible JVMs:

~~~bash
jcmd -l
~~~

After identifying the PID, read the summary report:

~~~bash
jcmd 12345 VM.native_memory summary
~~~

Read the detail report:

~~~bash
jcmd 12345 VM.native_memory detail
~~~

You can choose the unit:

~~~bash
jcmd 12345 VM.native_memory summary scale=MB
~~~

Or:

~~~bash
jcmd 12345 VM.native_memory detail scale=MB
~~~

**jcmd** must run on the same machine as the JVM and under an effective user/group matching the process that launched the JVM. In container environments, it is usually necessary to run the command inside the exact container or PID namespace to see and attach to the process.

If **jcmd** does not see the process or cannot attach, check PID namespace, user, permissions, container boundaries, and the JDK tool being used. Do not conclude NMT is broken solely from an attach error.

## 8. Creating a Baseline and Comparing with summary.diff

A baseline is a snapshot of metrics at a point in time. NMT uses the latest baseline to compute differences for subsequent queries.

Recommended workflow:

1. Start the JVM with NMT enabled.
2. Wait for the application to complete startup and warm-up.
3. Run a representative steady-state workload.
4. Create a baseline.
5. Run the workload under investigation.
6. Retrieve **summary.diff**.
7. Repeat across multiple intervals to distinguish short-term growth from sustained trends.

Create baseline:

~~~bash
jcmd 12345 VM.native_memory baseline
~~~

Read summary diff:

~~~bash
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

**summary.diff** displays changes relative to the latest baseline. A **+** indicates growth and a **-** indicates reduction. Compare each category, especially **committed**, rather than looking only at the Total line.

### 8.1. Why Create the Baseline After Warm-Up?

During startup, the JVM still loads classes, creates threads, initializes compilers, GC, logging, and other subsystems. Creating a baseline immediately when the process starts will cause natural warm-up growth to appear in the diff and obscure the results.

For plugin systems or applications with periodic jobs, the baseline should be created after:

- Startup completes.
- Caches and connection pools have reached representative operating state.
- Core classes and frameworks have been loaded.
- Background workload has stabilized.

Record the timestamp, workload, and application state when creating the baseline so others can reproduce the measurement.

## 9. Using detail.diff to Find Allocation Call Sites

If **summary.diff** shows a category growing abnormally without revealing the cause, detail tracking can be used.

The JVM must have been started with:

~~~bash
java -XX:NativeMemoryTracking=detail -jar inventory-service.jar
~~~

Create baseline:

~~~bash
jcmd 12345 VM.native_memory baseline
~~~

After the workload:

~~~bash
jcmd 12345 VM.native_memory detail.diff scale=MB
~~~

Detail reports allocation sites and virtual memory regions tracked by NMT. It points toward internal HotSpot code paths allocating memory.

Detail is not a stack trace for every Java object, nor does it directly pinpoint the line of application code that leaked. If a call site leads into a JVM subsystem, combine workload analysis, JFR, GC logs, and specialized tools to find the higher-level cause.

## 10. Reading the Output Structure of VM.native_memory

An NMT report typically has an abbreviated shape like this:

~~~text
Native Memory Tracking:
Total: reserved=...KB, committed=...KB

- Java Heap (reserved=...KB, committed=...KB)
- Class (reserved=...KB, committed=...KB)
    (classes #...)
    (Metadata: reserved=...KB, committed=...KB)
    (Class space: reserved=...KB, committed=...KB)
- Thread (reserved=...KB, committed=...KB)
- Code (reserved=...KB, committed=...KB)
- GC (reserved=...KB, committed=...KB)
- Compiler (reserved=...KB, committed=...KB)
- Internal (reserved=...KB, committed=...KB)
- Native Memory Tracking (reserved=...KB, committed=...KB)
~~~

This is an illustration of commonly seen fields, not a fixed output for every JDK. Categories and exact layout may change.

Important fields:

| Field | Meaning |
|---|---|
| reserved | Virtual address space the JVM has reserved for the subsystem. |
| committed | Portion of memory the JVM has committed for the subsystem to use. |
| malloc | Allocations made via malloc recorded by NMT. |
| mmap | Memory regions mapped via memory mapping. |
| classes # | Number of loaded classes at report time, with breakdowns if available. |
| used | Usage metric shown in certain detail sections, such as metadata or class space. |
| free | Remaining free capacity in the reported region or chunk. |
| tracking overhead | Memory used by NMT itself to collect metrics. |

## 11. Distinguishing reserved and committed

These two numbers are often confused:

- **Reserved** is virtual address space set aside by the JVM. It does not mean the entire region occupies physical RAM.
- **Committed** is the portion committed by the JVM for use. This is the primary metric when assessing native memory growth managed by the JVM.

For example, the JVM may reserve a large heap region per **-Xmx**, yet commit only part of it based on current demand. Thus, high reserved memory is not automatically an error.

Committed is also not a byte-accurate measurement of RSS. RSS reflects memory pages resident according to how the operating system accounts for them; NMT describes memory regions managed by the JVM. The two tools observe memory at different layers.

When investigating:

1. Compare committed per category across baselines.
2. Check whether reserved grew or only committed grew.
3. Cross-check RSS or cgroup memory.
4. If RSS increased much more than NMT, search for allocations outside NMT's scope.

## 12. Reading the Class Category in the Context of Elastic Metaspace

With Elastic Metaspace, the **Class** category is the first section to inspect. Reports may display:

- Number of loaded classes.
- **Metadata**: class metadata region.
- **Class space**: Compressed Class Space region if the corresponding mechanism is enabled.
- reserved, committed, used, free, and related allocations.

Interpretation examples:

| Symptom | Investigation Direction |
|---|---|
| Class count and Class committed rise together | Application may be loading new classes; check workload, plugins, proxies, and class loaders. |
| Class count is stable while Class committed grows | Check chunks, allocator, and internal changes; cross-check with `VM.metaspace`. |
| Class used grows across deploy cycles | Check whether old class loaders remain reachable or dynamic classes are generated repeatedly. |
| Class used drops while committed has not dropped | JVM may retain committed regions for reuse; insufficient to conclude a leak. |
| Compressed Class Space grows quickly | Check class count, compressed class pointers, and the class space region. |

NMT helps view the Class category within overall native memory. To inspect the allocator and class loaders in more detail, cross-check with:

~~~bash
jcmd 12345 VM.metaspace
jcmd 12345 VM.classloader_stats
~~~

**VM.metaspace** focuses on HotSpot's Metaspace state; **VM.classloader_stats** provides per-class-loader metrics. Combining all three reports helps distinguish legitimate class metadata growth from unintentionally retained class loaders.

## 13. Example Comparing Baselines Across Two Phases

Suppose a service runs a job that creates and destroys plugins. After warm-up, the operations team takes a baseline. After 30 minutes, **summary.diff** shows an illustrative result:

~~~text
Total: committed=620MB +48MB

- Class: committed=180MB +34MB
- Thread: committed=42MB +2MB
- Code: committed=38MB +3MB
- GC: committed=76MB +4MB
- Internal: committed=18MB +1MB
~~~

The numbers above are hypothetical examples only. How to read them:

1. Total committed grew by 48 MB.
2. The Class category accounts for the largest increase.
3. Check class count and **VM.classloader_stats**.
4. If each plugin cycle creates another class loader without old loaders disappearing, investigate references holding loaders.
5. If loader count is stable and the workload legitimately loaded more classes, the increase may be valid.
6. Repeat the measurement under the same workload to confirm the trend.

Do not conclude a leak from a single diff. One increase may stem from incomplete warm-up, higher traffic, new plugins, or internal caches.

## 14. Using Multiple Baselines to Analyze Trends

NMT allows creating a new baseline after reading a diff. You can use a measurement cycle:

~~~bash
# After warm-up and when the application stabilizes
jcmd 12345 VM.native_memory baseline

# After the first workload
jcmd 12345 VM.native_memory summary.diff scale=MB

# Create a new baseline for the next phase
jcmd 12345 VM.native_memory baseline

# After the second workload
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

Each call to **baseline** sets a new comparison point. Record timestamp and workload for each baseline; otherwise, readers can confuse which baseline a diff is comparing against.

For small leaks, observe long enough and repeat multiple cycles. Oracle notes that small leaks may take time to show up clearly in reports.

## 15. Distinguishing Normal Growth from a Native Memory Leak

NMT helps pinpoint which memory category grew, though it does not determine the root cause on its own. Look for reproducible trends:

**Signs worth investigating:**

- Committed of a category rises steadily across equivalent workload cycles.
- After the task ends, committed or allocation counts fail to stabilize.
- Detail diff repeatedly shows the same call site creating new allocations.
- Growth continues post-warm-up and cannot be explained by traffic changes.

**Signs insufficient to conclude a leak:**

- Reserved grows while committed does not rise correspondingly.
- A category grows during startup and then stabilizes.
- Committed grows during heavy load and drops/stabilizes afterward.
- NMT tracking overhead increases after enabling NMT.
- A single `summary.diff` shows an increase that does not repeat.

To conclude, compare multiple baselines, control the workload, and cross-check with other tools.

## 16. Limitations and How to Combine Other Tools

| Tool | Best Suited to Answer |
|---|---|
| NMT summary | Which HotSpot subsystem is increasing committed memory? |
| NMT detail | Which allocation call site or virtual memory region is growing? |
| jcmd VM.metaspace | What allocator state are Metaspace and class space in? |
| jcmd VM.classloader_stats | Which class loader holds substantial class metadata? |
| JFR/JDK Mission Control | How do class loading, GC, threads, and application activity unfold over time? |
| Heap dump | Which objects or references retain class loaders or Java structures? |
| OS tools | How are RSS, mappings, native allocations, and process/container memory changing? |

For example, if RSS increases by 300 MB while NMT committed only increases by 20 MB:

1. Check cgroup or OS RSS.
2. Inspect which NMT categories changed.
3. Check JNI/native libraries and allocations outside HotSpot.
4. Check direct/mapped buffers using appropriate buffer pool metrics.
5. Inspect memory mappings, CDS, and shared memory regions.
6. Use native profilers or tools if NMT does not cover the growing allocations.

Do not try to force total NMT to equal RSS. They measure different scopes.

## 17. NMT in Container Environments

Container memory limits apply to total memory accounted by cgroups, not just the Java heap and not just the categories tracked by NMT.

When correlating:

- Record NMT committed per category.
- Record process RSS or cgroup **memory.current**.
- Record heap, thread count, workload, and measurement timestamp.
- Inspect native libraries and allocations outside HotSpot.
- Do not rely on NMT alone to accurately predict how much memory the container has left.

If NMT is stable while cgroup memory rises, investigate regions NMT does not track. That is a useful result because it narrows down the search space.

## 18. Printing an NMT Report on JVM Exit

You can ask HotSpot to print final NMT statistics when the JVM exits:

~~~bash
java \
  -XX:NativeMemoryTracking=summary \
  -XX:+UnlockDiagnosticVMOptions \
  -XX:+PrintNMTStatistics \
  -jar inventory-service.jar
~~~

**-XX:+PrintNMTStatistics** prints final metrics when NMT was enabled. This option is useful when you need to save a report at process termination; it does not replace baseline/diff while the application is running.

## 19. Stopping NMT and Lifecycle Limitations

Tracking can be stopped with:

~~~bash
jcmd 12345 VM.native_memory shutdown
~~~

After shutdown, NMT stops collecting data. **jcmd** cannot start or restart NMT on the same process. To track again, a new JVM must be started with **-XX:NativeMemoryTracking=summary** or **detail**.

Therefore, do not run **shutdown** while further baselines are still needed. During an investigation workflow, only shut it down once sufficient data is collected or when preparing to terminate the process.

## 20. Common Pitfalls When Enabling and Reading NMT

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| `VM.native_memory` reports NMT not enabled | JVM started without the tracking option | Restart JVM with summary or detail. |
| Added option to environment but has no effect | Service/container did not read the edited variable or config file | Verify actual command line and restart the right process. |
| `jcmd` does not find JVM | Different PID namespace, user, or host | Run in the exact host/container and exact effective user/group. |
| `summary.diff` shows no notable difference | Workload created no extra allocations or baseline placed at wrong time | Verify workload, take baseline after warm-up, and re-measure. |
| Class committed rises after redeploy | Old class loaders still alive or application loaded legitimate classes | Cross-check class count, classloader stats, and Metaspace. |
| RSS rises while NMT does not | Allocations outside NMT scope or OS mappings | Use OS tools and native profilers. |
| Detail report has too much data | Detail enabled too long or workload has many allocations | Use summary first; enable detail during targeted investigation phases. |
| NMT output differs between two JDKs | Categories or internal management changed across releases | Compare within the same JDK/vendor/build and avoid assuming fixed output. |
| NMT cannot be re-enabled after shutdown | NMT cannot be restarted via jcmd | Start a new JVM with the tracking option. |

## 21. Recommended Investigation Workflow

1. Identify the JVM's JDK vendor, version, build, and PID.
2. Verify whether NMT is enabled at summary or detail.
3. Confirm workload and memory baseline before measuring.
4. Create a baseline after warm-up.
5. Run a repeatable workload.
6. Read `summary.diff` to find growing categories.
7. If needed, use detail mode and `detail.diff` to inspect call sites.
8. For the Class category, cross-check `VM.metaspace` and `VM.classloader_stats`.
9. For RSS growth beyond NMT metrics, use OS tools and native profilers.
10. Repeat multiple cycles to confirm trends.
11. Record mode, overhead, baseline time, workload, and results.
12. Only conclude a leak when the growth trend is reproducible and warm-up/valid load has been ruled out.

## 22. How to Apply in Modern Java

- Use NMT on HotSpot to monitor internal JVM memory; do not treat it as a measurement of all off-heap or RSS.
- Enable **-XX:NativeMemoryTracking=summary** or **detail** at JVM startup; do not expect to turn it back on via **jcmd**.
- Start with **summary**, create a baseline after warm-up, and compare using **summary.diff**.
- Switch to **detail** and **detail.diff** when allocation call sites need identifying.
- Read **reserved** and **committed** separately; do not treat reserved as RAM in use.
- Observe the **Class** category when investigating Elastic Metaspace, then cross-check with **VM.metaspace** and **VM.classloader_stats**.
- Factor the 5–10% overhead noted by Oracle into decisions to enable NMT, especially in production.
- Combine NMT with JFR, heap dumps, and OS tools when memory growth lies outside tracking scope.
- Document the exact JDK vendor/build and observed categories because output can change across releases.

NMT turns the question “where is the Java process using extra RAM?” into comparable measurements by subsystem and call site. When enabled properly from the start, with controlled baselines and diffs read across multiple cycles, operations teams can determine whether growing native memory stems from Class, Thread, Code, GC, or lies outside HotSpot's scope requiring different tools.

## References

- [Oracle JDK 16 — The java Command: NativeMemoryTracking](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html)
- [Oracle JDK 16 — Java Virtual Machine Guide: Native Memory Tracking](https://docs.oracle.com/en/java/javase/16/vm/java-virtual-machine-guide.pdf)
- [Oracle JDK 26 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/vm/native-memory-tracking.html)
- [Oracle JDK 26 — The jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [Oracle JDK 26 — Diagnostic Tools: Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [Oracle JDK 26 — Troubleshooting Guide: Diagnosing Native Memory Leaks](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-guide.pdf)
