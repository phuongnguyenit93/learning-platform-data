# Distinguishing Reserved, Committed, and Used When Reading Metrics

Metaspace stores class metadata in the JVM's native memory. When monitoring Metaspace, the three metrics **reserved**, **committed**, and **used** describe three different layers of the memory region. They are not interchangeable and are not synonymous with RSS or total RAM occupied by the process.

- **Reserved:** virtual address space the JVM sets aside for Metaspace so it can expand later.
- **Committed:** portion of memory the JVM has committed so the allocator can use it.
- **Used:** portion of committed capacity currently used to hold metadata.

Therefore, large reserved memory does not mean the JVM is using that much physical RAM; committed being larger than used is not automatically a leak; and continuously growing used is the signal that warrants investigation alongside class loader lifecycles, class unloading, and workload.

## 1. Where Does Metaspace Reside?

Since Java 8, HotSpot uses Metaspace in native memory to store class metadata instead of PermGen. Metaspace grows on demand and can acquire additional virtual address space when needed. It does not reside in the Java heap, so looking only at `-Xmx` or heap charts is insufficient to evaluate metadata memory.

Classes defined by a class loader are tied to metadata and storage managed by Metaspace. When a class loader is no longer referenced and becomes eligible to unload, the JVM can reclaim the corresponding metadata during a GC that handles class unloading.

Metaspace has its own allocator and chunk management. Part of committed memory may not hold useful application metadata at the moment of observation; it may be free space inside allocated chunks or space retained for reuse.

## 2. Reserved: Virtual Address Space Set Aside

Reserved represents the virtual address space the JVM has set aside for a memory region. It is a reservation of an address range that can be used, not proof that the entire range has been committed or is occupying physical RAM.

Illustrative example:

| State | Capacity |
| --- | ---: |
| Reserved | 512 MiB |
| Committed | 64 MiB |
| Used | 42 MiB |

In the example, the JVM reserves 512 MiB of address space for Metaspace, yet has only committed 64 MiB and is using 42 MiB of metadata. You cannot conclude the process has consumed 512 MiB of RAM from the reserved figure alone.

Reserved can be large due to how the JVM prepares space for growth, class space configuration, or JVM and platform implementation details. Compare metrics on the same JDK, configuration, and environment rather than judging an isolated number.

## 3. Committed: Memory Region Committed by the JVM

Committed is the amount of memory the JVM has committed for the Metaspace allocator to use. It typically includes both metadata currently in use and remaining free space inside committed chunks.

In the example above:

- 64 MiB has been committed.
- 42 MiB is currently in use.
- The remaining roughly 22 MiB is the gap between committed and used in the illustrative metrics.

This gap is not by default waste or a leak. The JVM may keep committed chunks to serve subsequent class loads, avoiding repeated commit/uncommit operations. After class unloading, used may drop while committed does not drop immediately.

Committed is also not synonymous with resident set size (RSS). Committed memory pages might not yet be touched and may not be fully present in physical RAM. RSS is a process/OS-level measurement with a broader scope that includes many other memory regions outside Metaspace.

## 4. Used: Metadata Currently Occupying Space

Used represents the amount of Metaspace currently considered by the allocator to be in use for metadata. This is usually the number to watch when you want to know whether live metadata is growing or shrinking.

Used can grow when:

- The application loads more classes or creates more class loaders.
- Frameworks generate dynamic classes, proxies, or bytecode at runtime.
- The application deploys plugins, performs hot reloads, or runs multiple deployments in the same JVM.
- Old class loaders remain referenced, so the classes they defined cannot unload yet.

Used can drop after a GC with class unloading if the corresponding class loaders and classes are no longer kept alive. Decreasing used depends on metadata reclamation eligibility; simply calling `System.gc()` does not guarantee class loaders will unload.

If used climbs across deploy or reload cycles and does not drop after appropriate GCs, investigate class loader retention, thread context class loaders, static references, ThreadLocals, listeners, caches, MBeans, and objects holding class loaders.

## 5. Relationship Between the Three Metrics

Within the same measurement scope and at the same timestamp, you can picture:

```text
Reserved
└── Committed
    ├── Used
    └── Committed but currently unused
```

Typically, within the same measurement scope:

`Used <= Committed <= Reserved`

This is an explanatory model at the Metaspace region level; when reading actual reports, compare the exact same category and calculation method. Some tools display Metaspace metadata and Compressed Class Space separately, or aggregate under different categories. Do not take numbers from two different scopes and apply the inequality as if they were the same pool.

The differences prompt useful questions:

- `Reserved - Committed`: how much space is reserved but not yet committed?
- `Committed - Used`: how much capacity is committed but not currently used for metadata?

These two gaps describe allocator state; they do not by themselves establish a leak or RAM pressure.

## 6. JMX `MemoryUsage`: Reading used, committed, and max

The Java Management API provides `MemoryPoolMXBean` and `MemoryUsage`. On HotSpot, the pool is typically named `Metaspace`; when compressed class pointers are used, a separate `Compressed Class Space` pool may appear.

`MemoryUsage` provides:

| Getter | Meaning |
| --- | --- |
| `getUsed()` | Amount of memory currently used. |
| `getCommitted()` | Amount of memory committed. |
| `getMax()` | Maximum limit if determinable; `-1` means undefined. |
| `getInit()` | Initial value if determinable; `-1` means undefined. |

The `MemoryUsage` object has no `reserved` field. Thus, JMX `MemoryPoolMXBean` is suitable for reading used/committed/max, but insufficient to retrieve all three reserved/committed/used values from a single API.

Example listing non-heap pools and printing metrics:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.lang.management.MemoryUsage;

class MetaspaceUsage {
    private static final long MIB = 1024L * 1024L;

    public static void main(String[] args) {
        for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
            if (pool.getType() != MemoryType.NON_HEAP) {
                continue;
            }

            String name = pool.getName();
            if (!name.contains("Metaspace") && !name.contains("Class Space")) {
                continue;
            }

            MemoryUsage usage = pool.getUsage();
            if (usage == null) {
                System.out.println(name + ": usage unavailable");
                continue;
            }

            System.out.printf(
                "%s: used=%.1f MiB, committed=%.1f MiB, max=%s%n",
                name,
                usage.getUsed() / (double) MIB,
                usage.getCommitted() / (double) MIB,
                formatMax(usage.getMax())
            );
        }
    }

    private static String formatMax(long max) {
        return max < 0 ? "undefined"
            : String.format("%.1f MiB", max / (double) MIB);
    }
}
```

Pool names and how a JVM splits pools are implementation details; the code above filters by names commonly used in HotSpot. When supporting multiple JVM vendors, print all non-heap pools and identify the right pools from that JVM's documentation.

`MemoryMXBean.getNonHeapMemoryUsage()` returns total non-heap metrics, which may include Metaspace, Compressed Class Space, Code Cache, and other non-heap regions. Do not use total non-heap as a standalone Metaspace figure.

## 7. Reserved and Committed via Native Memory Tracking

HotSpot's Native Memory Tracking (NMT) tracks native memory managed by the JVM. NMT can report reserved and committed by category, which is helpful for viewing Metaspace alongside other native areas.

NMT must be enabled at JVM startup; it cannot be fully enabled retroactively on an already-running process:

```text
-XX:NativeMemoryTracking=summary
```

Or use the more detailed level when diagnosing:

```text
-XX:NativeMemoryTracking=detail
```

NMT has memory and CPU overhead, especially at the `detail` level. Enable only the necessary level in diagnostic or test environments where overhead has been evaluated.

Once the JVM is running, obtain the PID and view the summary:

```powershell
jcmd <pid> VM.native_memory summary scale=MB
```

To compare changes over time:

```powershell
jcmd <pid> VM.native_memory baseline
```

Wait for a workload or a deploy/reload cycle, then run:

```powershell
jcmd <pid> VM.native_memory summary.diff scale=MB
```

NMT typically presents `reserved` and `committed` by categories such as `Class`, `Metaspace`, or `Compressed Class Space`, depending on the version and how the JVM reports. Cross-check categories and their corresponding subcategories; do not sum both parent and child because that can double-count.

NMT summary does not necessarily provide the same `used` definition as JMX `MemoryUsage`. You can use HotSpot's Metaspace diagnostic command for more detailed allocator statistics:

```powershell
jcmd <pid> VM.metaspace
```

Available diagnostic commands and parameters may vary by JDK vendor/build. Check supported commands on the running JVM with:

```powershell
jcmd <pid> help
```

## 8. Reading Metrics from a Realistic Scenario

Suppose a dashboard shows:

| Timestamp | Reserved | Committed | Used |
| --- | ---: | ---: | ---: |
| After startup | 512 MiB | 48 MiB | 31 MiB |
| After warm-up | 512 MiB | 64 MiB | 46 MiB |
| After plugin deploy | 512 MiB | 96 MiB | 78 MiB |
| After class unloading | 512 MiB | 96 MiB | 49 MiB |

This can be interpreted as:

1. Reserved is unchanged: the virtual address space set aside for Metaspace remains the same.
2. Committed increased: the JVM committed more chunks to satisfy metadata loading.
3. Used increased after deploy: the plugin likely loaded additional classes.
4. Used decreased after class unloading: part of the metadata was reclaimed.
5. Committed remains at 96 MiB: the JVM is holding committed regions for potential reuse; that alone does not prove a leak.

If subsequent deploys make used grow continuously without dropping, check whether old class loaders are still held by threads, caches, or static references. If used stabilizes while committed stays higher, that may simply be chunks retained for reuse.

## 9. Do Not Confuse Metaspace with All Non-Heap or Process RAM

The JVM manages multiple native/non-heap regions:

- Metaspace stores class metadata.
- Compressed Class Space is a region dedicated to compressed class pointers in eligible HotSpot configurations.
- Code Cache holds machine code generated by the JIT compiler.
- Thread stacks, direct buffers, GC structures, and other native allocations also consume native memory.

Therefore:

- Low heap used does not mean total JVM memory is low.
- High non-heap used does not mean Metaspace used is high.
- Metaspace committed is not RSS.
- RSS cannot be derived by adding Metaspace used and heap used alone.

When investigating total process RAM, combine NMT, OS process metrics, and JMX heap/non-heap metrics. Ensure sources are measured at the same time and understand each metric's scope.

## 10. How Do `MaxMetaspaceSize` and `MetaspaceSize` Take Effect?

The two flags have similar names but different roles:

| Flag | Role |
| --- | --- |
| `-XX:MaxMetaspaceSize` | Upper limit for the amount of Metaspace the JVM can use; if metadata cannot be allocated within the limit, the application may encounter `OutOfMemoryError: Metaspace`. |
| `-XX:MetaspaceSize` | Initial threshold related to triggering GC to reclaim class metadata; the JVM can adjust this threshold based on runtime behavior. It is not the maximum limit. |

Do not interpret `MetaspaceSize` as the initial allocated RAM or as a hard cap. Nor should you treat `MaxMetaspaceSize` as the reserved virtual address space size.

Only set `MaxMetaspaceSize` after measuring workload, class loading rate, and growth over time. Too low a limit can trigger frequent metadata GCs or cause allocation failures when the application needs more classes. Before raising the cap, determine whether used grew due to normal workload, class generation, or retained class loaders.

## 11. Class Unloading and Signs of a Class Loader Leak

Metaspace normally increases when classes are loaded. A class loader no longer being used is an important condition for metadata of the classes it defined to be reclaimable.

Signs to investigate:

- Used grows with each redeploy or plugin reload.
- Class loader count climbs steadily across cycles.
- After GC with class unloading, used does not drop as expected.
- Heap dumps show old class loaders still reachable from static collections, threads, ThreadLocals, executors, MBeans, or caches.
- Frameworks generate dynamic proxies/classes without releasing the corresponding caches or class loaders.

You can use HotSpot diagnostic tools such as:

```powershell
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace
```

Combine class loading/unloading logs, JFR, and heap dumps when you need to find reference paths retaining class loaders. Do not conclude a class loader leak merely because committed has not dropped; tracking used and class loader count across multiple cycles is far more meaningful.

## 12. Systematic Workflow for Reading Metrics

1. **Identify the metric:** is the dashboard showing Metaspace used, committed, reserved, non-heap, or RSS?
2. **Identify the source:** JMX, NMT, `jcmd VM.metaspace`, or an OS monitor?
3. **Identify the scope:** Metaspace, Compressed Class Space, the `Class` category, or total native memory?
4. **Compare over time:** take a baseline after startup/warm-up and measure after workloads, deploys, and class unloading.
5. **Cross-check used against committed:** rising used indicates growing live metadata; rising committed while used is stable may mean the allocator is expanding or keeping chunks for reuse.
6. **Cross-check reserved:** large reserved alone does not prove RAM consumption or a leak.
7. **Inspect class loaders:** if used climbs persistently, examine loader count, class generation, and references holding loaders.
8. **Measure whole process memory:** if RSS climbs while Metaspace used is stable, investigate direct buffers, thread stacks, code cache, GC, and native libraries.

## 13. Common Interpretation Mistakes

| Misinterpretation | Accurate Understanding |
| --- | --- |
| Reserved 1 GiB means the JVM occupies 1 GiB of RAM. | Reserved is virtual address space set aside; it does not mean committed or resident. |
| Committed always equals resident physical RAM. | Committed is the amount the JVM committed; RSS is a separate OS-level measurement. |
| Committed greater than used is a memory leak. | The difference may be empty chunks retained for reuse. |
| If used drops, committed must drop immediately. | The JVM may keep committed chunks after class unloading. |
| JMX `MemoryUsage` can return reserved. | `MemoryUsage` provides init, used, committed, and max; it has no reserved. |
| `MemoryMXBean.getNonHeapMemoryUsage()` is Metaspace itself. | Non-heap includes multiple pools, not just Metaspace. |
| `MetaspaceSize` is a hard cap. | `MaxMetaspaceSize` is the maximum limit; `MetaspaceSize` is an adjustable initial GC threshold. |
| Growing RSS is definitely caused by Metaspace. | RSS is also affected by heap, direct memory, thread stacks, code cache, and other native allocations. |

## 14. Key Points to Remember

- Reserved is virtual address space set aside; it is not RAM in use.
- Committed is the portion the JVM has committed for allocator use; it is not synonymous with RSS.
- Used is metadata currently in use and is the primary metric for tracking class metadata growth.
- JMX `MemoryUsage` provides used/committed/max, not reserved.
- NMT and `jcmd VM.native_memory` help inspect reserved/committed by category; `jcmd VM.metaspace` provides HotSpot's allocator perspective.
- Committed can remain high after used drops because the JVM reuses chunks.
- Monitor class loaders and class unloading when used grows continuously across cycles.
- `MaxMetaspaceSize` is the cap; `MetaspaceSize` is the initial GC threshold, not a hard cap.
- Read metrics within the same scope, at the same timestamp, and combine JMX, NMT, and OS metrics.

When reading Metaspace, start by asking whether a metric describes address space, capacity committed by the JVM, or live metadata. Only after separating those three layers can you distinguish normal growth, chunks retained for reuse, or signs of class loader retention that require investigation.

## References

- [JEP 122: Remove the Permanent Generation](https://openjdk.org/jeps/122)
- [MemoryUsage – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.management/java/lang/management/MemoryUsage.html)
- [MemoryPoolMXBean – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html)
- [Native Memory Tracking – Java SE 16 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/16/troubleshoot/diagnostic-tools.html)
- [jcmd – Java SE 16 Tools Reference](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jcmd.html)
- [Native Memory Tracking – Java SE 26 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
