# G1 Returns Heap Memory to the OS via Concurrent Uncommit Work

Starting in JDK 16, G1 can return unneeded Java heap memory to the operating system without performing the entire uncommit operation inside a GC pause. This change is tracked under **JDK-8236926 — Concurrently Uncommit Memory in G1**. G1 still decides whether to shrink the heap during a GC pause, but shifts the time-consuming uncommit work to a background thread running concurrently with the application, processing memory regions in small chunks.

This helps reduce application pause times when the heap needs to shrink, especially for services with load spikes followed by drops, applications running in containers, or systems with multiple instances sharing a host. This is internal HotSpot G1 behavior enabled automatically starting in JDK 16; applications do not need to add a separate flag to activate concurrent uncommit.

## 1. The Problem Before JDK 16

G1 manages the heap as equally sized **regions**. When the application needs more memory, the JVM can commit additional heap regions to serve allocations. When demand drops, G1 can decide to shrink the heap and return unneeded committed regions to the operating system.

Before JDK-8236926, when G1 detected during a GC pause that the heap could shrink, the operation to return memory to the operating system ran directly inside that pause. If the amount of memory to uncommit was very large—for instance, several GB after a traffic spike—the OS operation could lengthen stop-the-world pause times.

JDK 16 changed how this executes:

1. During a GC pause, G1 determines how much memory to uncommit and which regions can be returned.
2. G1 records the work to be performed.
3. After the pause, a background thread performs uncommitting concurrently with application threads.
4. The background thread processes regions in small chunks to avoid occupying a long window right before the next GC pause.

According to JDK 16 release notes, each chunk of work is sized so that it typically takes at most a few milliseconds. The goal is to prevent a large uncommit operation from stretching pauses.

## 2. What Does Concurrent Uncommit Change?

| Aspect | Before JDK 16 | From JDK 16 Onward with G1 |
|---|---|---|
| Decision to shrink the heap | Made during a GC pause | Still made during a GC pause |
| Actual uncommit work | Could run directly inside the pause | Moved to a background thread |
| Handling large memory amounts | Could make pauses longer | Split into small chunks and processed concurrently with the application |
| Enabling flag | No separate flag | Always enabled in G1, no extra configuration needed |
| Goal | Shrink heap and return memory | Reduce uncommit cost inside stop-the-world pauses |

Key point: **concurrent uncommit does not make all of GC concurrent**. G1 still has stop-the-world phases to process objects, update references, and decide heap size. Only the memory uncommit step is moved to background work.

## 3. Distinguishing Object Reclamation, Heap Shrink, and Uncommit

These three operations are related but not synonymous:

| Operation | Meaning |
|---|---|
| Object reclamation | GC determines which objects are no longer reachable and reclaims their space for reuse. |
| Heap shrink | G1 decides to reduce committed heap capacity because current demand is lower. |
| Uncommit | The JVM returns backing memory of unneeded heap regions to the operating system. |

For example, after a traffic spike, the heap might have used 3 GB. Once load drops, GC reclaims many objects and empty regions become reusable. If G1 decides the current heap exceeds projected demand, it can shrink the heap and uncommit some empty regions.

Concurrent uncommit handles only the step of returning backing memory. It does not make objects unreachable on its own, does not replace GC, and does not fix memory leaks where the application retains references.

## 4. Step-by-Step Workflow

~~~mermaid
flowchart TD
    A["Application experiences high load spike"] --> B["G1 commits additional heap regions"]
    B --> C["Load drops; GC reclaims unused objects"]
    C --> D["G1 evaluates heap capacity eligible to shrink"]
    D --> E["GC pause: identifies regions to uncommit"]
    E --> F["Application resumes running"]
    F --> G["Background thread uncommits in small chunks"]
    G --> H["Committed heap decreases gradually"]
    H --> I["OS can reuse the memory"]
~~~

Walkthrough:

1. Application load rises and allocates many objects.
2. G1 expands the heap within configured limits.
3. When load drops, GC reclaims unreachable objects.
4. G1 evaluates the free heap ratio and expected demand.
5. If the heap can shrink, G1 selects suitable regions to uncommit.
6. The GC pause finishes after making the decision and preparing the work.
7. A background thread continues uncommitting the selected regions.
8. Committed capacity drops and memory is returned to the operating system.

This sequence explains why committed heap may drop after the GC pause has already ended. Do not take a single reading right after a pause and conclude the feature did not work.

## 5. Conditions Affecting the Ability to Return Memory

G1 can only return heap regions that are no longer needed and lie above the minimum heap level the JVM must maintain. Important factors include:

- **Live set:** Reachable objects still need space in the heap. If the application keeps many live objects, G1 cannot shrink the heap below that need.
- **Heap minimum:** **-Xms** or **-XX:MinHeapSize** sets the minimum floor. G1 will not shrink the heap below this limit.
- **Heap maximum:** **-Xmx** sets the maximum ceiling the heap can expand to; it is not a level the heap must always hold.
- **Free heap policy:** **-XX:MinHeapFreeRatio** and **-XX:MaxHeapFreeRatio** govern the free heap percentage the JVM aims to keep after GC.
- **GC activity:** If no GC runs or G1 has not reached a shrink evaluation point, memory may remain retained for reuse.
- **Region layout:** Only regions that can be returned without affecting live objects are eligible for uncommitting.

Consequently, you cannot force G1 to return a fixed amount of memory the instant request rates drop. It is an automatic decision based on heap state and JVM sizing policy.

## 6. Configuring Heap So G1 Has Room to Shrink

If minimum heap is set equal to maximum heap, G1 has no room to shrink:

~~~bash
java -Xms4g -Xmx4g -jar inventory-service.jar
~~~

This is a fixed 4 GB heap configuration. It can suit scenarios prioritizing heap size stability or avoiding heap resizing, but it is unsuitable if the goal is returning excess heap memory to the operating system.

If you want the heap to grow when needed and shrink when load drops, set the initial/minimum level lower than the maximum:

~~~bash
java -Xms512m -Xmx4g -jar inventory-service.jar
~~~

In this example, the heap can start around 512 MB and expand up to 4 GB. When load drops, G1 can shrink if heap state and sizing policy permit.

You can use **-XX:MinHeapSize** and **-XX:InitialHeapSize** separately to decouple the minimum floor from the startup size:

~~~bash
java \
  -XX:MinHeapSize=512m \
  -XX:InitialHeapSize=1g \
  -Xmx4g \
  -jar inventory-service.jar
~~~

Set these values only after measuring live set, startup footprint, and peak workload. Too low a minimum can force the JVM to repeatedly expand the heap when traffic returns.

## 7. MinHeapFreeRatio and MaxHeapFreeRatio

These two options guide the free heap ratio the JVM tries to maintain after GC:

| Option | Meaning |
|---|---|
| **-XX:MinHeapFreeRatio** | Desired minimum free heap percentage; if free heap falls below this, the JVM may expand the heap. |
| **-XX:MaxHeapFreeRatio** | Desired maximum free heap percentage; if free heap exceeds this, the JVM may shrink the heap. |

JDK 16 documentation notes defaults of 40 for **MinHeapFreeRatio** and 70 for **MaxHeapFreeRatio**. Do not hastily lower these values solely to reduce RSS. Setting them too low can cause the heap to repeatedly shrink and expand as load fluctuates, adding extra GC, commit/uncommit work, and OS overhead.

The following example only illustrates how to pass the values:

~~~bash
java \
  -XX:MinHeapFreeRatio=20 \
  -XX:MaxHeapFreeRatio=60 \
  -Xms512m \
  -Xmx4g \
  -jar inventory-service.jar
~~~

Benchmark with a workload covering both peak and off-peak hours. The goal is balancing memory footprint with stability when load ramps back up.

## 8. Concurrent Uncommit Is Default, with No Separate Toggle

JDK 16 release notes confirm **Concurrently Uncommit Memory in G1** is always enabled. You do not need to look for or add an option like **-XX:+UseConcurrentUncommit** to activate it.

What needs configuration are the conditions allowing the heap to shrink:

- Do not lock the heap at equal **-Xms** and **-Xmx** if footprint reduction is desired.
- Set a reasonable maximum heap limit.
- Measure and tune free heap policies only if backed by evidence.
- Ensure the workload has off-peak windows giving G1 opportunities to collect and shrink.

Concurrent uncommit is a change in how G1 performs the memory-return operation, not a new GC mode applications must opt into.

## 9. Distinguishing from G1 Periodic GC When Applications Are Idle

G1 has another feature for handling applications that remain idle for long periods: **periodic garbage collection**. This feature is controlled by **-XX:G1PeriodicGCInterval**.

The two mechanisms serve different purposes:

| Mechanism | Purpose |
|---|---|
| Concurrent uncommit from JDK 16 | Moves already-decided heap uncommit work to a background thread to reduce pause times. |
| Periodic GC | Creates extra GC opportunities during long idle periods when there are normally no allocations to trigger GC. |

If an application sits idle for hours and no GC occurs, the heap may still hold committed memory even though many objects are no longer needed. Periodic GC helps G1 inspect and reclaim memory regions during those idle stretches.

Configuration example:

~~~bash
java \
  -XX:G1PeriodicGCInterval=300000 \
  -jar inventory-service.jar
~~~

The value **300000** corresponds to 5 minutes. This is the minimum interval G1 uses to consider periodic GC after detecting idle state and since the previous GC pause. It is not a guarantee that a GC will occur every exact 5 minutes or that RSS will drop immediately.

Per current HotSpot documentation:

- **-XX:G1PeriodicGCInterval=0** is the default and disables periodic GC.
- **-XX:+G1PeriodicGCInvokesConcurrent** is the default; periodic GC can start concurrent marking or continue an ongoing cycle.
- Using **-XX:-G1PeriodicGCInvokesConcurrent** can cause periodic GC to execute a Full GC, increasing the risk of long pauses.
- **-XX:G1PeriodicGCSystemLoadThreshold** can prevent periodic GC when system load exceeds a threshold; a value of 0.0 disables this check.

Consider periodic GC only when an application genuinely has long idle windows and needs to yield memory to other workloads. Do not enable frequent periodic GC intervals on busy services without measuring the impact.

## 10. Observing Heap Shrinking and Uncommitting with GC Logging

Unified logging helps track heap behavior and GC activity. Start with:

~~~bash
java \
  -Xlog:gc+heap=debug \
  -Xlog:gc=info \
  -Xms512m \
  -Xmx4g \
  -jar inventory-service.jar
~~~

During investigation, you can write logs to a file:

~~~bash
java \
  '-Xlog:gc=info,gc+heap=debug:file=logs/gc-heap.log:time,uptime,level,tags:filecount=5,filesize=20m' \
  -Xms512m \
  -Xmx4g \
  -jar inventory-service.jar
~~~

Read the logs to identify:

- GC type and trigger cause.
- Heap used before and after GC.
- Heap capacity/region counts changing over time.
- Information about G1 deciding to shrink the heap.
- Information on concurrent uncommit or concurrent heap memory work if emitted by the runtime at the selected log level.
- Pause durations and when background work continues.

Exact log wording can vary by JDK vendor and release. Use **-Xlog:gc*=debug** in investigation environments when more detail is needed, keeping in mind log volume can be large. Do not enable broad debug logging across all of production without file size and time bounds.

## 11. Comparing Committed Heap Against Process Memory

To verify memory has been returned, inspect multiple layers of metrics:

| Metric | What Does It Show? |
|---|---|
| Heap used | Volume of objects occupying the heap from the JVM's perspective. |
| Heap committed/capacity | Heap capacity committed and available for allocation. |
| Heap max | Maximum configured or JVM-permitted limit. |
| Process RSS | Resident memory pages as accounted for by the operating system. |
| Container memory | Memory charged to the container cgroup, which can include multiple off-heap components. |

JVM inspection commands:

~~~bash
jcmd -l
jcmd 12345 GC.heap_info
jcmd 12345 VM.flags
~~~

Replace **12345** with the actual PID. **GC.heap_info** provides heap state at sampling time; **VM.flags** verifies heap and GC options.

On Linux, you can inspect process RSS:

~~~bash
grep -E 'VmRSS|VmSize' /proc/12345/status
~~~

In a cgroup v2 container, you can check:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
~~~

Cgroup paths can vary by runtime/container orchestrator. On Windows, use Performance Monitor or process monitoring tools to track Working Set and Private Bytes.

### 11.1. Why Can Committed Heap Drop Without RSS Dropping Equivalently?

RSS may not drop at the same time or by the exact same byte count as committed heap:

- OS accounting and memory page reclamation have their own latency.
- The process still uses native memory for Metaspace, code cache, thread stacks, direct buffers, and JNI.
- Other pages or mappings remain resident.
- Heap may be uncommitted while the process still holds reserved virtual address space.
- Container memory includes auxiliary processes and page cache depending on how it is measured.

Therefore, verify GC logs, committed heap, and OS metrics together. Do not conclude concurrent uncommit failed merely because RSS does not immediately drop to a specific value.

## 12. Example: Service Ramps Load Up Then Returns to Idle

Suppose a service starts with a 512 MB minimum heap and 4 GB maximum:

~~~bash
java -Xms512m -Xmx4g -jar inventory-service.jar
~~~

During peak hours, the service loads data and handles heavy requests:

~~~text
Heap max       = 4 GB
Heap committed = 3.5 GB
Heap used      = 2.8 GB
~~~

After peak hours, requests drop and some objects become unreachable:

~~~text
Heap committed = 3.5 GB
Heap used      = 450 MB
~~~

G1 can decide to shrink the heap based on this state and sizing policy. During a GC pause, G1 identifies the regions to uncommit. After the application resumes, the background thread uncommits them piecewise.

Observable progression over time:

| Point in Time | Heap Used | Heap Committed | Meaning |
|---|---:|---:|---|
| Peak load | 2.8 GB | 3.5 GB | Heap expanded to serve load. |
| After GC reclaims objects | 450 MB | 3.5 GB | Many objects reclaimed, but heap has not finished shrinking. |
| During concurrent uncommit | 450 MB | 2.4 GB | Background thread is returning unneeded regions. |
| Once stabilized | 450 MB | 1.2 GB | Committed heap decreased while still leaving headroom for upcoming load. |

The numbers above are illustrative only. Actual results depend on live set, region layout, heap minimum, free heap policy, and workload.

## 13. Impact on Latency and Throughput

Concurrent uncommit is designed to reduce memory-return work inside stop-the-world pauses. The benefit is clearest when the heap needs to shrink substantially after high load.

However, it is not free:

- The background thread still consumes CPU and OS resources.
- Uncommitting can compete for resources with the application if load ramps back up at that moment.
- If the heap constantly expands and shrinks, the system can incur repeated commit/uncommit cycles.
- Memory returned too early can force the JVM to re-commit when workload rises again.
- GC pauses from marking, evacuation, reference processing, or Full GCs still exist.

Accordingly, do not optimize solely for the lowest RSS number. Evaluate concurrently:

- p95/p99 request latency.
- GC pause duration and frequency.
- Heap committed and RSS over time.
- Application and GC CPU usage.
- Commit/uncommit frequency under fluctuating workloads.

## 14. Impact in Containers and Multi-JVM Environments

Concurrent uncommit is useful when multiple services share the same node. When one service's load drops, excess heap memory can be returned for other services or processes to use.

In containers:

- **-Xmx** must fit within the container memory limit.
- **-Xms** should not be set too high if you want the heap to shrink when idle.
- Include Metaspace, thread stacks, direct buffers, code cache, GC structures, and native libraries in the budget.
- Monitor cgroup memory alongside committed heap; do not use heap used as a proxy for total memory.
- Test load returning right after an uncommit phase to measure re-commit cost and latency impact.

When multiple JVMs share a node, one JVM returning memory can help the node avoid OOM kills when another JVM's workload spikes.

## 15. How to Test Concurrent Uncommit

For repeatable testing, create a workload with two distinct phases:

1. **High-load phase:** allocate enough objects for the heap to grow near the expected peak.
2. **Load-drop phase:** stop large allocations, drop references to temporary objects, and let the application go idle.
3. Collect GC logs and heap metrics across both phases.
4. Compare committed heap before and after G1 shrinks.
5. Cross-check RSS/process memory and container memory.
6. Repeat across multiple cycles to see whether the heap oscillates excessively.

Minimum test matrix:

| Test | Configuration | Goal |
|---|---|---|
| T01 | **-Xms512m -Xmx4g** | Confirm heap can grow and then shrink when load drops. |
| T02 | **-Xms4g -Xmx4g** | Confirm a fixed minimum heap prevents shrinking below 4 GB. |
| T03 | **-Xms512m -Xmx4g** with fluctuating load | Measure the impact of repeated commit/uncommit cycles. |
| T04 | Container memory limit | Confirm memory is returned and node/container retains headroom. |
| T05 | Periodic GC enabled in long-idle service | Evaluate whether periodic GC is needed to create shrink opportunities when natural GC is absent. |

Do not use **System.gc()** in production applications to force shrinking. In isolated tests, controlled GC triggers may be used to construct test cases, provided it is clearly noted this is not natural workload behavior.

## 16. When Is G1PeriodicGCInterval Needed?

If an application frequently sits idle for long stretches, G1 may not run GC because there are not enough allocations to trigger a new cycle. Reclaimable memory then remains inside the committed heap.

**-XX:G1PeriodicGCInterval** lets G1 consider periodic GC during idle intervals:

~~~bash
java \
  -XX:G1PeriodicGCInterval=300000 \
  -XX:+G1PeriodicGCInvokesConcurrent \
  -Xms512m \
  -Xmx4g \
  -jar inventory-service.jar
~~~

In this configuration:

- G1 checks for periodic GC at a minimum interval of 5 minutes when it detects the application is idle.
- **G1PeriodicGCInvokesConcurrent** preserves concurrent marking behavior for periodic GC when needed.
- After GC, if G1 decides the heap can shrink, G1's concurrent uncommit handles returning the memory.

These are two coordinated steps with distinct functions: periodic GC creates an opportunity to reclaim objects and evaluate the heap while idle; concurrent uncommit executes the return of committed regions once decided.

## 17. Common Misconceptions

| Misconception | Reality |
|---|---|
| Concurrent uncommit makes all of GC run in the background. | Only uncommitting moves to a background thread; G1 still has stop-the-world pauses. |
| G1 returns memory immediately once requests drop. | G1 needs a GC opportunity, heap evaluation, and uncommit execution; there is no instant timing guarantee. |
| **-Xmx** is the heap size always held. | **-Xmx** is the upper limit; the heap can be smaller if minimum settings and policy allow. |
| **-Xms** does not affect shrinking ability. | **-Xms** sets minimum and initial heap size; setting it too high keeps the heap floor high. |
| If heap used drops, RSS must drop by the exact same amount. | Heap used, committed, and RSS measure different aspects. |
| A separate flag is needed to enable concurrent uncommit. | This JDK 16 G1 feature is always enabled. |
| **G1PeriodicGCInterval** enables concurrent uncommit. | It triggers periodic GC when idle; concurrent uncommit is a separate G1 change from JDK 16. |
| **System.gc()** is an operational way to shrink the heap. | This is not a stable production strategy; rely on GC policy and workload. |
| RSS not dropping immediately means G1 failed to uncommit. | Cross-check committed heap, GC logs, and OS/container memory accounting. |

## 18. Recommended Tuning Workflow

1. Start with G1 defaults and a suitable **-Xmx**.
2. Choose **-Xms** based on startup footprint and realistic minimum heap needs.
3. Leave room between minimum and maximum heap if elastic sizing is desired.
4. Measure live set after warm-up and after peak hours.
5. Enable appropriate GC logging to observe heap sizing and concurrent uncommit.
6. Cross-check committed heap against RSS and cgroup memory.
7. If the heap does not shrink, check **-Xms**/**MinHeapSize**, free heap policy, live set, and GC timing.
8. If the service sits idle for long periods without GC, consider periodic GC after measuring its cost.
9. Test load returning after heap uncommits to measure commit latency and request p99.
10. Modify **MinHeapFreeRatio**/**MaxHeapFreeRatio** only when data shows the default policy is unsuitable.

## 19. How to Apply This in Modern Java

- G1 concurrent uncommit is enabled by default starting in JDK 16 via JDK-8236926.
- G1 still decides to shrink the heap inside a GC pause; a background thread uncommits piecewise afterward.
- Maintain a sensible gap between **-Xms**/**MinHeapSize** and **-Xmx** if you want the heap to return memory when load drops.
- Do not set **-Xms** equal to **-Xmx** when the goal is lowering committed heap during idle periods.
- Track heap used, heap committed, RSS, and cgroup memory separately.
- Use **-Xlog:gc+heap=debug**, **jcmd GC.heap_info**, and OS tools to verify.
- Use **G1PeriodicGCInterval** only when the application has long idle periods needing extra GC opportunities; it is separate from concurrent uncommit.
- Evaluate p95/p99 latency and CPU when load returns, not just memory reduction.
- Do not rely on **System.gc()** as an operational solution.

Concurrent uncommit helps G1 reduce heap-memory return work inside GC pauses. When the heap is allowed to expand and shrink, an application can yield excess memory back to the operating system without executing the entire uncommit inside one long pause. To use this effectively, configure a sensible heap minimum, measure real workloads, and confirm with both GC logs and OS memory metrics.

## References

- [Oracle JDK 16 — Consolidated Release Notes: Concurrently Uncommit Memory in G1](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [JDK-8236926 — Concurrently Uncommit Memory in G1](https://bugs.java.com/bugdatabase/view_bug.do?bug_id=JDK-8236926)
- [Thomas Schatzl — JDK 16 G1/Parallel GC Changes](https://tschatzl.github.io/2021/03/12/jdk16-g1-parallel-gc-changes.html)
- [Oracle JDK 16 — The java Command: Heap Sizing Options](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html)
- [Oracle JDK 26 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html)
- [Oracle JDK 26 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html)
