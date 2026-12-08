# Choosing Heap Size Based on Process and Container Limits

When running **Apache Tomcat** to serve Java web applications, many engineers see an out-of-memory error and immediately increase `-Xmx`. That sometimes resolves an undersized Java heap, yet it can also make things worse: the JVM uses a larger heap while **metaspace, thread stacks, direct buffers, native memory, and page cache** still need RAM. On hosts with cgroup limits or Kubernetes, the kernel may terminate the entire process before the JVM has a chance to report `java.lang.OutOfMemoryError`.

Therefore, choosing the heap size must start from the **actual memory budget available to the Tomcat process**, not by treating all server RAM as heap. A sound configuration satisfies the application's live objects and allocation bursts while leaving safe headroom for off-heap components and traffic fluctuations.

This lesson belongs to the **Memory and JVM** chapter in the track on operating Apache Tomcat as a servlet container for Java web applications. The goal is to know how to determine host/container RAM limits, explain `-Xms`, `-Xmx`, and `-XX:MaxRAMPercentage`, build a memory budget, measure RSS/cgroup/heap/GC/NMT, evaluate the impact of Connector threads and sessions, distinguish OOM types, and validate changes via load/soak tests before promoting configurations to production.

## 1. Ask the Right Questions Before Choosing Heap Size

### 1.1. There Is No Single `-Xmx` for Every Tomcat

Two applications running the same Tomcat 11 can have very different memory needs:

- A website using Servlet/JSP with small sessions and short JSON responses.
- An API generating large reports with many byte arrays and object graphs.
- A WebSocket application maintaining many long-lived connections.
- An application handling file uploads, streaming, and off-heap processing.
- Multiple WARs deployed together into one JVM with separate classloaders and caches.
- An application with a large thread pool, JDBC pool, compression, or native libraries.

Thus, rules of thumb like "set heap to 80% of RAM" **are not universally safe rules**. Maximum heap should depend on the load model, post-GC live set, off-heap memory, resource limits, and fault tolerance.

### 1.2. Four Goals to Satisfy Simultaneously

| Goal | Question |
|---|---|
| Stay within budget | Do the JVM and shared cgroup consumers stay below the memory limit, including spikes? |
| Enough room for the app | Can the live set, allocations, caches, and sessions operate without OOME? |
| Acceptable GC latency | Do GC pauses, allocation stalls, and tail latency meet SLOs? |
| Operational stability | Do restarts, redeployments, load spikes, incident dumps, and monitoring have headroom? |

### 1.3. Start from Measurements, Not from Flags

Before changing heap settings, collect at minimum:

- JVM vendor/version, Tomcat version, and WAR build.
- Current settings: `-Xms`, `-Xmx`, GC, thread stacks, and direct-memory settings.
- The **effective** host or cgroup/container memory limit.
- Heap used after GC, heap committed/max, GC pauses, and allocations.
- Tomcat RSS and cgroup memory usage under representative load.
- Platform thread count, WebSocket/HTTP session count, and direct buffers.
- Exact failure type: `Java heap space`, `Metaspace`, `Direct buffer memory`, native thread allocation, or `OOMKilled`.

Without these measurements, any heap number is merely an initial hypothesis.

## 2. Memory Boundaries: Host, Process, Container, and Pod

### 2.1. Physical Host or VM Model

~~~text
Host / VM physical memory
├── Kernel, OS processes, filesystem cache
├── Reverse proxy / monitoring agent
├── Database / other services (if co-located on host)
├── Tomcat JVM process
│   ├── Java heap
│   ├── Metaspace, Code Cache, GC/JIT native
│   ├── Platform thread stacks
│   ├── Direct/native buffers
│   └── Other native allocations
└── Safety margin / available memory
~~~

On a host without per-Tomcat resource limits, total machine RAM is shared across processes. Setting `-Xmx` close to total host RAM easily leads to swapping or kernel OOM as soon as the OS, cache, or other processes need more memory.

### 2.2. Container/Cgroup Model

~~~text
Node / host
└── Pod (if using Kubernetes)
    ├── Tomcat container (cgroup memory limit)
    │   ├── Tomcat JVM heap
    │   ├── JVM off-heap/native
    │   ├── OS/page cache & tmpfs charged to cgroup
    │   └── Other processes inside same cgroup
    └── Sidecar container (separate limits/cgroup, depending on config)
~~~

On Linux, container memory limits are typically enforced by the runtime and kernel via **cgroups**. A cgroup may charge certain file caches/tmpfs belonging to the container, not just Java heap or JVM RSS alone.

A container with a 2 GiB memory limit **does not mean the JVM may set `-Xmx=2g`**. When the heap expands toward 2 GiB, native allocations and other accounted memory can already push the cgroup over the threshold.

### 2.3. Process Limits and Container Limits Differ

| Limit | What is constrained? | Is it a Java heap limit? |
|---|---|---|
| `-Xmx` | Maximum capacity of Java heap | Yes, for Java heap |
| `-XX:MaxRAMPercentage` | How the JVM computes max heap from available RAM | Heap calculation parameter, not a cgroup cap |
| cgroup `memory.max` (v2) | Cgroup memory accounting | No; includes many off-heap charges |
| Kubernetes `limits.memory` | Container memory limit enforced by runtime/kernel | No; can OOM kill before a Java OOME |
| Kubernetes `requests.memory` | Primarily for scheduling and resource management | Not a hard memory ceiling |
| OS RAM/swap | Shared host resources | Not a Tomcat-specific JVM limit |
| `-XX:MaxDirectMemorySize` | A class of NIO direct-buffer allocations per JVM impl | Does not cap all native memory |

### 2.4. Requests and Limits in Kubernetes

Suppose a container has:

~~~yaml
resources:
  requests:
    memory: "1536Mi"
  limits:
    memory: "2Gi"
~~~

`requests.memory` primarily influences scheduling and certain QoS/resource hints. `limits.memory` is the memory limit at the container layer. When a container exceeds its limit under kernel memory pressure, the process can be **OOM killed**; the JVM will not necessarily throw `OutOfMemoryError` or write a heap dump.

Memory requests set too low relative to actual resident usage also raise eviction risk when a node is short on resources. Do not set `requests` equal to `-Xmx` and assume it reflects the container's full RAM demand.

### 2.5. Things That Can Co-Consume Cgroup Memory

Outside the JVM:

- File/page cache charged to memory accounting.
- `emptyDir.medium: Memory` (tmpfs) volumes in Kubernetes.
- Memory of auxiliary processes running in the same container.
- Buffers or shared memory per kernel accounting mechanisms.
- Certain OS-level filesystem writes, uploads, and caches.

Therefore monitor actual **`memory.current` / container memory usage** alongside heap/RSS to choose a safe margin.

## 3. JVM Memory Is Not Only Heap

### 3.1. Memory Structure Map

~~~mermaid
flowchart TB
    C[Container / Process Memory Budget] --> H[Java Heap: objects, arrays, sessions]
    C --> M[Metaspace / Class metadata]
    C --> K[Code Cache / JIT]
    C --> T[Thread stacks and thread native state]
    C --> D[NIO direct buffers and native buffers]
    C --> G[GC data structures / JVM internal]
    C --> N[JNI, malloc, libraries, mmap and other native]
    C --> O[Page cache, tmpfs and cgroup charges]
~~~

These components do not always add up cleanly from a few metrics: heap `used`/`committed`, NMT `reserved`/`committed`, RSS, and cgroup memory have different accounting definitions. Use them to **spot trends and verify budgets**, not to double-count overlapping numbers.

### 3.2. Java Heap

The heap holds most Java objects and arrays used by a Tomcat application:

- `HttpSession` attributes and in-WAR caches.
- JSON object trees, DTOs, and lists.
- Uploaded file data if a library keeps it in RAM.
- Queued tasks/messages, servlet request state, WebSocket application state.
- Java objects used in Jackson, Hibernate, and frameworks.

`-Xmx` caps **Java heap capacity**, not the total memory of the JVM process.

### 3.3. Metaspace and Classloaders

Metaspace stores metadata about classes, typically in native memory. A Tomcat instance running multiple WARs or redeploying frequently can create/retain many classloaders. If an old Webapp classloader is retained by a thread, `ThreadLocal`, or static registry, its metadata and objects may not be freed.

Symptoms include Metaspace rising across each redeploy, rising classloader counts, and old-generation heap failing to return to expected levels. **Increasing `-Xmx` does not automatically fix a classloader leak.**

### 3.4. Code Cache and JIT

The JVM compiles hot code paths into native machine code and stores it in the Code Cache. The JVM also maintains JIT structures, symbol tables, and GC metadata. This overhead sits off-heap or in JVM-managed regions.

Do not cap Code Cache or Metaspace too low just to "save RAM for the heap": hitting those caps can severely degrade performance or class loading.

### 3.5. Platform Thread Stacks

Each platform thread requires a stack and native metadata. These threads can come from:

- Tomcat Connector or shared `Executor`.
- Async tasks, scheduled jobs, and app-managed executors.
- JDBC pool maintenance, logging handlers, HTTP client pools.
- GC/JIT/compiler and JVM service threads.

`-Xss` is the stack size of a Java thread per JVM configuration; **do not naively multiply `threads × Xss` as a guaranteed RSS figure**, because stacks distinguish reserved space from actually committed/touched pages.

Nevertheless, 1,000 platform threads with 1 MiB stack reservations create far higher virtual address/native memory pressure than 100 threads. When raising `maxThreads`, remember to check the off-heap budget.

### 3.6. Virtual Threads

In Tomcat/JDK configurations using virtual threads, each virtual thread does not correspond to a platform OS thread with its own native stack. Stack/continuation frames may be managed on the heap; the JVM still has carrier threads and native overhead.

Virtual threads change the concurrency cost model, **yet do not eliminate heap pressure, pinned threads, connection pool contention, or native memory**. Do not apply "`virtual threads × Xss`" as with platform threads, and do not treat virtual threads as zero-memory.

### 3.7. Direct Buffers and Native Libraries

Java NIO `ByteBuffer.allocateDirect` uses memory outside the Java heap for buffer data, depending on the JVM implementation. Tomcat NIO, TLS, HTTP clients, or WebSocket binary transfers may require buffers; many libraries such as Netty, compression, and JNI have their own native allocation strategies.

`-XX:MaxDirectMemorySize` can cap a specific scope of JVM-managed direct-buffer memory, yet **does not cap every native allocation**. A library can call native `malloc`/`Unsafe` or use memory-mapped regions with different semantics.

### 3.8. Reserved, Committed, and Resident Are Not Identical

| Concept | Brief meaning | Is it physical RAM actually in use? |
|---|---|---|
| Virtual/reserved address space | Virtual address range set aside; pages may not be touched | Not necessarily |
| Committed | Logical/OS memory committed per subsystem | Not completely identical to RSS |
| Resident Set Size (RSS) | Physical pages currently resident for the process per OS metric | Closer, though not full cgroup usage |
| Java heap used | Object bytes on the heap per the JVM | Excludes native memory and free committed heap |
| Cgroup memory usage | Memory charged to the cgroup by the kernel | May include page cache/tmpfs and multiple processes |

A huge `VIRT` in `top` does not prove Java uses that much RAM. Conversely, low `heap used` does not rule out native leaks or cgroup OOMs.

## 4. Understanding `-Xms`, `-Xmx`, and Percentage Options Properly

### 4.1. `-Xmx`: Java Heap Ceiling

~~~text
-Xmx1024m
-Xmx2g
~~~

These are examples setting max heap. The `m`/`g` suffixes are interpreted by the JVM in binary multiples for standard heap options. This ceiling does not mean "the JVM process will use exactly this much RAM," and even less is it a container hard limit.

### 4.2. `-Xms`: Initial Heap Size

~~~text
-Xms512m
-Xmx1024m
~~~

`-Xms` sets initial heap size; the JVM can expand up to `-Xmx` as needed. Setting `-Xms = -Xmx` can keep heap capacity more stable over time, but tends to consume committed/resident memory earlier, especially with `-XX:+AlwaysPreTouch`.

In small containers, do not automatically set `-Xms = -Xmx` before measuring peaks, startup memory, GC behavior, and coexistence with native allocations.

### 4.3. `-XX:MaxRAMPercentage`

With container-aware HotSpot, when `-Xmx` is not explicitly set, the JVM can choose max heap based on available memory:

~~~text
-XX:MaxRAMPercentage=60.0
~~~

For example, with a 2 GiB cgroup limit: 60% suggests a max heap around **1.2 GiB**, subject to JVM ergonomics, rounding, and other flags. The remaining 40% **is not automatically sufficient headroom**, since an application may use heavy off-heap memory.

Per Java 21 HotSpot documentation, the default `MaxRAMPercentage` is **25%**, though that is a specific JDK/version default, not sizing advice. Inspect the effective flags of the exact running JVM.

### 4.4. Interaction with `-Xmx`

When `-Xmx` is explicitly set, it governs the heap ceiling; do not expect `MaxRAMPercentage` to further cap `-Xmx`. Setting both together causes confusion; pick one strategy and **verify the actual `MaxHeapSize`**.

### 4.5. `InitialRAMPercentage` and `MinRAMPercentage`

- `-XX:InitialRAMPercentage` participates in computing initial heap when `-Xms` is not explicitly used.
- `-XX:MaxRAMPercentage` participates in computing maximum heap.
- `-XX:MinRAMPercentage` applies to small-heap cases under HotSpot ergonomics; the name easily misleads people into thinking it means "minimum heap."

Do not treat `MinRAMPercentage` as equivalent to `-Xms`. Option precedence depends on the JDK version and explicit flags set.

### 4.6. JVM Container Awareness

Modern HotSpot JDKs on Linux typically enable `-XX:+UseContainerSupport` by default. It lets the JVM detect CPU/RAM limits from cgroups when supported by the runtime and cgroup hierarchy.

Conditions to verify:

- Does the JDK vendor/version/update support the host's cgroup v1/v2?
- Was `-XX:-UseContainerSupport` accidentally set?
- Does the actual cgroup have a memory limit or `max` (unlimited)?
- Does `-XX:MaxRAM` or another heap flag override the calculation?
- Do JVM/container startup scripts inject extra flags?

**Do not rely on the JVM "automatically understanding containers" and skip verification.** On older JDKs or special environments, the JVM may size against host RAM, producing a heap far too large for the container.

### 4.7. When to Choose Fixed `-Xmx` vs Percentage

| Approach | Advantages | Pitfalls to avoid |
|---|---|---|
| `-Xmx1024m` | Easy to control, reproducible across runs with same config | Too large if limit changes or deployed to smaller env |
| `-XX:MaxRAMPercentage=55.0` | Scales with JVM-detected available RAM | Native headroom shifts; sizing unstable if limit unclear |
| `-Xms512m -Xmx1024m` | Explicit initial and maximum control | Heap expansion/GC must be measured |
| `-Xms1024m -Xmx1024m` | Avoids heap capacity resizing under load | Early RSS/commitment, less elastic memory |
| No flags | Minimal config, relies on JVM ergonomics | Defaults may not fit workload and container |

Prefer **a measured, explainable, and verified configuration**, rather than assuming fixed or percentage is always better.

## 5. Determine Available Limits Before Calculating Heap

### 5.1. On a Linux Host

Read-only commands in an authorized environment:

~~~bash
free -h
cat /proc/meminfo | head -n 15
ulimit -a
~~~

`free -h` reflects host memory, not necessarily a container limit. `ulimit -a` shows resource limits affecting the process yet **does not replace** cgroup memory limits.

On a multi-process machine, collect RSS/working set of co-located processes and OS overhead during peak load, not just free RAM at idle.

### 5.2. On Linux Cgroup v2

Files typically available in the appropriate cgroup namespace:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

`memory.max` gives the limit (or `max` if no limit is set at that level). `memory.current` shows memory currently charged to the cgroup. `memory.events` helps spot `oom`/`oom_kill` and related events.

Actual paths depend on cgroup namespace, mount layout, and permissions. Do not assume every Linux system exposes v2 at `/sys/fs/cgroup`. Some kernels do not expose `memory.peak` in your context.

### 5.3. On Cgroup v1

Common paths:

~~~bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
~~~

In v1, the limit may be a huge sentinel value representing effectively unlimited; do not treat that number as physical RAM to size the heap. Verify the hierarchy and effective limit, especially if the process runs in nested cgroups.

### 5.4. Inspect What the JVM Sees

On supported HotSpot JDKs:

~~~bash
java -XshowSettings:system -version
java -XshowSettings:vm -version
java -XX:+PrintFlagsFinal -version
~~~

You can filter flags using OS tools, remembering that launching a fresh `java` command **does not fully reflect the startup args of an already-running Tomcat**. To inspect live Tomcat runtime, use `jcmd <PID> VM.flags` or verified startup configuration.

### 5.5. Diagnosing Container Detection

When testing JVM startup in an authorized environment, you can enable:

~~~text
-Xlog:os+container=info
~~~

Or use `-Xlog:os+container=trace` in a lab when detail is needed. Do not leave verbose container tracing permanently enabled if logging overhead and diagnostic data are unnecessary.

### 5.6. Kubernetes: Reading Configuration and State

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl top pod <pod-name> -n <namespace> --containers
~~~

`describe` shows resource requests/limits and recent status; `top` provides a snapshot from the metrics pipeline. `top` values do not necessarily match `memory.current`, JVM RSS, or `jcmd`.

In exercises, replace placeholders with authorized Pods/namespaces; never run stress tests or modify manifests in production without an approval process.

## 6. Practical Memory Budget Formula

### 6.1. Think in Terms of Limits and Peaks

A planning model:

~~~text
Effective memory limit (L)
  >= Java heap peak / maximum commitment (H)
   + Metaspace, Code Cache, JVM internals, GC (J)
   + Platform thread stacks/native state (T)
   + Direct/other off-heap & JNI/native allocations (D)
   + Other processes, page cache, tmpfs charged to cgroup (C)
   + Safety headroom for spikes, measurement error, and rolling conditions (S)
~~~

This is an **estimation model**, not an equation where you can sum `RSS + heap committed + NMT` directly without double-counting.

During design, use a conservative bound:

~~~text
Candidate Xmx <= L - (J_peak + T_peak + D_peak + C_peak + S)
~~~

Then measure under **representative load and extreme scenarios** to calibrate each item. Do not take `L` from Kubernetes `requests.memory` when the container has a lower/higher `limits.memory`.

### 6.2. Headroom Is Mandatory

Do not allocate the entire remainder after a short benchmark as heap. Reserve room for:

- Startup/redeployment, classloading, JIT/Code Cache.
- HTTP bursts, upload/binary buffers, and WebSocket connections.
- Fluctuating GC metadata/tables.
- Spikes in temporary native allocations.
- Filesystem cache or tmpfs in the same cgroup.
- Collector/metrics agents in the same container.
- Changes in JDK, dependencies, and traffic mix.

There is no fixed safety margin percentage valid for every app. The margin should come from **measured variance**, OOM risk, recovery characteristics, and SLO constraints.

### 6.3. Distinguish Limit from Target

For example, if the cgroup limit is 2 GiB, the application should not continuously sit at 2 GiB. The operational target should sit below the limit to absorb spikes and avoid kernel OOM. If peak cgroup usage hugs the limit during normal workload, the configuration lacks safe margin.

### 6.4. Native Memory Projections Are Usually Not Constant

Metaspace grows with classloading, thread stacks vary with concurrency, direct buffers vary with HTTP/WebSocket load, and page cache varies with reads/writes. Use **conservative peak/upper-bound measurements** rather than low-load means.

## 7. Sizing Example: Tomcat in a 2 GiB Container

### 7.1. Illustrative Assumptions

A Tomcat container has:

~~~text
resources.limits.memory = 2Gi = 2048 MiB
JDK: HotSpot 21, container support active
WAR: REST API, with JDBC and some caches
Tomcat process: majority of memory inside the container
~~~

In staging, measured under controlled load and estimated:

| Line item | Assumed budget |
|---|---:|
| Candidate Java heap max | 1024 MiB |
| JVM internals, Metaspace, Code Cache, GC | 240 MiB |
| Platform threads and native thread state | 180 MiB |
| Direct/off-heap, TLS/native buffers | 200 MiB |
| Page cache/tmpfs/other cgroup charges | 150 MiB |
| Unallocated headroom | 254 MiB |
| **Total** | **2048 MiB** |

These values are **an example of allocation budgeting**, not Tomcat defaults, not real measured data, and not a guarantee that every workload has these exact peaks.

### 7.2. An Initial Candidate Configuration to Test

~~~text
-Xms512m
-Xmx1024m
~~~

Explanation:

- `-Xmx1024m` caps Java heap at roughly 1 GiB.
- `-Xms512m` starts the heap smaller than max.
- Remaining memory is left for native, direct, stacks, caches, and budgeted headroom.

This is a **candidate for testing**, not a proven production configuration.

### 7.3. If Using `MaxRAMPercentage`

In the same 2 GiB cgroup:

~~~text
-XX:MaxRAMPercentage=50.0
~~~

If the JVM detects the memory limit properly and no `-Xmx` overrides it, the expected heap ceiling is roughly 1 GiB. Verify actual `MaxHeapSize` via runtime flags because heap sizing can undergo rounding/ergonomics.

**Do not set `-Xmx1024m` and `MaxRAMPercentage=50` together and claim both cap the heap.** Choose one consistent strategy.

### 7.4. Why Is `-Xmx1800m` Risky?

With a 2048 MiB limit, `-Xmx1800m` leaves only 248 MiB for **all** native/direct/stack/cache and other headroom. A Tomcat instance with many threads, JDBC/TLS buffers, Metaspace, and native allocations can exceed the budget even before the heap fills.

If the container is OOMKilled, **raising `-Xmx`** usually only increases risk. Classify the failure and measure off-heap components before deciding.

### 7.5. What If Caches Need > 1 GiB Heap?

Consider:

- Raising the container memory limit via capacity planning.
- Shrinking caches or adding eviction/TTL.
- Reducing data retained in `HttpSession`.
- Streaming instead of holding entire responses/files on the heap.
- Optimizing allocations/liveness before enlarging the heap.
- Adjusting concurrency/buffers if many requests are held simultaneously.

Do not squeeze `Metaspace`, direct memory, and thread stacks mechanically just to "make room" for the heap.

## 8. Sizing Example: Multiple Services on One VM

### 8.1. Host RAM Is Not Tomcat's Private Budget

Suppose a VM has 8 GiB RAM and runs:

- OS/kernel/agents.
- Reverse proxy.
- A small cache or database.
- One or two Tomcat instances.

Setting 8 GiB × 75% = 6 GiB as `-Xmx` for Tomcat can starve the remaining processes even if Tomcat never hits `Java heap space`.

### 8.2. Host-Level Memory Allocation

**Hypothetical** example, not measured data:

| Item | Estimate |
|---|---:|
| Host RAM | 8192 MiB |
| OS/cache/monitoring and variance | 1536 MiB |
| DB/proxy/other services | 2048 MiB |
| Total budget for Tomcat processes | 3072 MiB |
| Host safety headroom | 1536 MiB |

That `3072 MiB` must then be allocated **per Tomcat JVM**, because each instance has its own heap and native overhead. With two instances, both cannot set `-Xmx3g` within this budget.

### 8.3. systemd `MemoryMax`

On a host enforcing cgroups via systemd, `MemoryMax` can set a unit/service-specific memory limit:

~~~ini
[Service]
User=tomcat
Group=tomcat
MemoryMax=3G
~~~

This is only an illustrative unit snippet. When Tomcat runs under a service wrapper or spawns subprocesses, verify cgroup membership and effective memory limits. `MemoryMax` is the unit limit; it does not set `-Xmx` for the JVM. Define the heap budget inside it.

### 8.4. Docker Without an Explicit Limit

A Docker container without a memory limit can cause the JVM to infer host RAM or a parent cgroup limit. When deployed onto a larger or smaller node, `MaxRAMPercentage` may cause max heap to change unintentionally.

Before choosing percentage sizing, confirm the container has an **explicit and stable** limit, or choose a fixed heap with separate off-JVM memory controls.

## 9. Implementing a Heap Budget in Kubernetes

### 9.1. Minimal Memory-Focused Deployment Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tomcat-shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: tomcat-shop
  template:
    metadata:
      labels:
        app: tomcat-shop
    spec:
      containers:
        - name: tomcat
          image: registry.example.test/apps/tomcat-shop:11-jdk21
          resources:
            requests:
              cpu: "500m"
              memory: "1536Mi"
            limits:
              memory: "2Gi"
          env:
            - name: CATALINA_OPTS
              value: "-Xms512m -Xmx1024m"
          ports:
            - containerPort: 8080
~~~

This is a **memory-focused example**, not a complete production manifest: it omits readiness/liveness/startup probes, secret management, `securityContext`, volumes, rollout strategy, and full CPU policies.

Important: `CATALINA_OPTS` is read by Tomcat startup scripts like `catalina.sh`. If the container launches the JVM directly via a custom entrypoint, this variable **may not be applied**. Inspect how the image starts Tomcat and verify effective VM flags.

### 9.2. Why Not Set Request Equal to Max Heap?

`requests.memory` reflects container memory demand for scheduling/QoS, not only heap. With `-Xmx1024m`, the container still needs native allocations, buffers, page cache, and headroom.

An example `requests.memory: 1536Mi` is a scheduling assumption based on typical usage; tune it according to **steady-state cgroup usage**. If the workload normally uses 1.7 GiB, a 1.5 GiB request understates demand during node pressure.

### 9.3. If Using Percentages Instead of Fixed Heap

Example in `env` when supported by the runtime:

~~~yaml
env:
  - name: CATALINA_OPTS
    value: "-XX:InitialRAMPercentage=25.0 -XX:MaxRAMPercentage=50.0"
~~~

Do not also add `-Xmx` if you want `MaxRAMPercentage` to decide max heap. Verify the JVM reads the cgroup limit properly: in a 2 GiB container, the expected heap ceiling is roughly 1 GiB. Other images/JDKs may include extra flags.

### 9.4. `tmpfs` and `emptyDir` Can Cause Limit Overruns

A Pod with a volume:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: "256Mi"
~~~

If Tomcat or the app writes temporary files to that `tmpfs`, memory-backed files can be charged to the writing container's memory usage. Having `sizeLimit` does not mean `tmpfs` is granted **extra RAM outside the cgroup limit**.

For large uploads/exports, check the staging path, `java.io.tmpdir`, and volume mounts. A container with an adequate heap can still be OOMKilled if temporary files fill a memory-backed volume.

### 9.5. Pods with Sidecars

In a Pod with Tomcat and a log collector sidecar, each container typically has its own resource settings/cgroup. If an organizational policy involves Pod-level budgeting or node memory pressure, evaluate both the Pod and individual containers.

Do not automatically subtract sidecar memory from Tomcat's **container-specific** `limits.memory` as though they shared one limit; however, do sum them when planning total Pod and node memory requests/limits.

### 9.6. Restart Reasons

Read-only commands for investigation:

~~~bash
kubectl get pod <pod-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
~~~

`OOMKilled` in container last state is a key indicator of kernel/container memory limits. Exit code `137` typically relates to SIGKILL and can appear on OOM, yet **137 alone does not prove OOM**. Check `Last State`, node events, cgroup OOM counters, and contemporaneous monitoring.

## 10. Where to Set JVM Options When Running Tomcat?

### 10.1. Starting via `catalina.sh`/`catalina.bat`

Tomcat startup scripts support `CATALINA_OPTS` for JVM options when running Tomcat. On Unix, you can use `setenv.sh` in the location supported by Tomcat scripts, typically `CATALINA_BASE/bin/setenv.sh` or `CATALINA_HOME/bin/setenv.sh` as appropriate.

Shell snippet example:

~~~sh
CATALINA_OPTS="-Xms512m -Xmx1024m"
export CATALINA_OPTS
~~~

`CATALINA_OPTS` is generally preferred over `JAVA_OPTS` for server process heap because `JAVA_OPTS` can also apply to stop commands or helper invocations in startup scripts.

**Do not assume `setenv.sh` always takes effect.** Custom launch scripts, Docker entrypoints, systemd units, and Windows Services may bypass it.

### 10.2. systemd

A systemd unit can use `Environment`/`EnvironmentFile` if `ExecStart` invokes a Tomcat startup script that reads `CATALINA_OPTS`:

~~~ini
[Service]
User=tomcat
Group=tomcat
Environment="CATALINA_OPTS=-Xms512m -Xmx1024m"
MemoryMax=2G
~~~

The snippet is not a complete unit. `MemoryMax` limits the unit's memory via cgroup; `-Xmx` limits only the heap. If the unit executes `/usr/bin/java` directly, ensure the flags appear on the actual JVM command line rather than setting a variable no script reads.

### 10.3. Docker

An image using `catalina.sh run` as entrypoint can read:

~~~dockerfile
ENV CATALINA_OPTS="-Xms512m -Xmx1024m"
~~~

If the image defines a custom `ENTRYPOINT ["java", "..."]`, this may not apply. In Docker/Kubernetes, `JAVA_TOOL_OPTIONS` is typically read by the JVM at initialization, though its scope is broader and affects any other Java subprocesses too.

Do not guess flag injection; use `VM.command_line`/`VM.flags` to verify.

### 10.4. Windows Service

When Tomcat runs via Windows Service / Apache Commons Daemon Procrun, `setenv.bat` and startup-script environment variables may **not be used by the service**. Initial/maximum heap and Java options must be set in the installed service wrapper configuration, such as the Java tab in the service configuration tool.

Do not edit registry/service values casually in production. Verify the service name, account, process restart behavior, and native/service memory limits.

### 10.5. If Using a JVM Options File

Some deployments use `JDK_JAVA_OPTIONS` or an options file passed via the launcher. These have different semantics/scopes and are not Tomcat properties. Check JDK documentation and the actual launch command; avoid repeating the same option in multiple places where precedence becomes hard to predict.

### 10.6. Avoid Putting Credentials in Arguments

`VM.command_line`, process inspection, and crash diagnostics can expose JVM system properties containing passwords. Do not pass secrets in `-D...` for debugging convenience unless organizational policies protect process arguments.

Heap options themselves are not sensitive, yet when capturing full startup commands for baselines, redact credentials.

## 11. Verifying That Settings Actually Took Effect

### 11.1. Inspecting Startup Args of Running Tomcat

In an environment with JDK tools and attach permissions:

~~~bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> VM.info
jcmd <PID> GC.heap_info
~~~

`<PID>` is the actual Tomcat JVM PID. `VM.command_line` may contain secrets, so restrict where output is stored and who can access it.

Note: `VM.flags` displays many runtime parameters, though not necessarily every value in an easily readable way across all JDK vendors/versions. When needed, inspect `-XX:+PrintFlagsFinal` on a test JVM with identical flags and memory limits.

### 11.2. Do Not Rely Only on Checking `JAVA_OPTS` in a Shell

You might open a terminal in a container and see:

~~~bash
echo "$CATALINA_OPTS"
~~~

This **does not prove** the variable existed when Tomcat's JVM started or was used by the launcher. A post-deploy interactive shell can have a different environment.

Better: verify the actual PID, JVM flags, and secured startup logs.

### 11.3. Example of Verifying `MaxHeapSize`

When reading `MaxHeapSize` from JVM flags, convert bytes to MiB:

~~~text
max_heap_MiB = MaxHeapSize_bytes / (1024 * 1024)
~~~

A result around 1024 MiB proves the JVM chose a max heap near `-Xmx1024m` or the equivalent percentage in that environment. It **does not prove native headroom is sufficient**; you still must measure cgroup memory usage under load.

### 11.4. Checking JVM Container Support

~~~bash
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
~~~

If the test `java` command does not run inside the same cgroup/process environment as Tomcat, container detection results may differ. For a running runtime, prefer `jcmd VM.info` and cgroup metrics of the exact process.

### 11.5. Post-Deploy Verification Sequence

1. Identify the PID/process start time and container ID.
2. Read the effective memory cgroup limit.
3. Read max/initial heap applied by the JVM.
4. Read current RSS and cgroup usage at low load.
5. Monitor startup, classloading, JIT, and pool warm-up.
6. Check GC/heap used after warm-up.
7. Run representative load to check peaks and headroom.
8. Record results into the deployment baseline.

Do not mark a configuration as "successfully applied" merely because a manifest or environment file contains the new value.

## 12. Measurements Needed to Choose Heap Size

### 12.1. Three Telemetry Layers

| Layer | Typical metric | Used to understand |
|---|---|---|
| JVM heap | Heap used, committed/max; post-GC old-gen/live-set | Whether heap is sufficient for Java objects |
| Off-heap JVM | Metaspace/code cache, direct buffers, NMT native categories, thread count | Which components consume memory outside heap |
| OS/cgroup | RSS, cgroup current/peak, OOM events, page cache/tmpfs | Whether process/container is approaching its limit |

Do not take **`heap used`** and compare it directly against the cgroup limit while ignoring committed heap and native memory.

### 12.2. Post-GC Live-Set Measurement

When GC reclaims temporary objects, heap used drops. The stable `used` level after appropriate collections helps estimate the application's **live-set**.

Simulated example:

~~~text
Heap max:             1024 MiB
Heap used before GC:   850 MiB
Heap used after GC:    430 MiB
Heap used peak:        940 MiB
~~~

`430 MiB` after GC may represent part of the live-set at that moment, yet does not guarantee the live-set under peak load is only 430 MiB. Observe bursts, caches, sessions, and long durations.

### 12.3. Allocation Rate and GC Pressure

An application with a small live-set that creates many short-lived objects can have a high allocation rate and significant GC pauses/CPU. An undersized heap can trigger more frequent GC, whereas an oversized heap can inflate footprint without improving SLOs.

Therefore compare configurations using:

- Allocation rate (bytes/s).
- GC pause p95/p99/max and total GC time.
- Frequency of young/mixed/full collections.
- Post-GC occupancy and old-generation trend.
- Throughput, error rate, and tail latency.
- Peak RSS/cgroup usage.

Do not pick the largest heap merely because Full GCs are rarest; consider overall latency and memory cost.

### 12.4. Java `MemoryMXBean`

JMX `java.lang:type=Memory` provides `HeapMemoryUsage` and `NonHeapMemoryUsage`. `MemoryPoolMXBean` instances break down heap pools/Metaspace/Code Cache depending on the collector.

The JVM's `NonHeapMemoryUsage` **does not encompass all native allocations**. It does not replace `RSS`, cgroup telemetry, or NMT.

### 12.5. Direct Buffer Metrics

JVM `BufferPoolMXBean` instances may report `direct` and `mapped`:

~~~text
java.nio:type=BufferPool,name=direct
java.nio:type=BufferPool,name=mapped
~~~

These MBeans provide `Count`, `MemoryUsed`, and `TotalCapacity` depending on the JDK. Use them to track JVM-known buffer pools, without assuming every library native allocation appears here.

### 12.6. Threads and Connection Load

A Tomcat NIO instance with many HTTP keep-alive connections may not need a dedicated platform thread per connection. Meanwhile, application executors, scheduled jobs, and blocking request handlers can create many threads.

Record:

- Current Tomcat Connector/Executor busy threads.
- JVM platform thread counts.
- Number of open connections.
- Sessions/caches holding references.
- Concurrency and request payload sizes.

Whenever `maxThreads` or application concurrency increases, repeat memory sizing because `T_peak` and the live-set can increase.

### 12.7. Suggested Dashboard Telemetry

~~~text
jvm_memory_used_bytes{area="heap"}
jvm_memory_committed_bytes{area="heap"}
jvm_memory_max_bytes{area="heap"}
jvm_threads_live_threads
jvm_gc_pause_seconds_count
jvm_gc_pause_seconds_sum
process_resident_memory_bytes
container_memory_usage_or_working_set_bytes
container_memory_limit_bytes
cgroup_memory_oom_kill_total
tomcat_connector_current_threads_busy
~~~

**The names above are only illustrative names from the metrics ecosystem, not a promise that any particular exporter emits those exact names.** Names/labels differ across Micrometer, OpenTelemetry, Prometheus JMX Exporter, and container collectors. Document metric sources/semantics clearly when building dashboards.

## 13. Native Memory Tracking (NMT)

### 13.1. What Is NMT Used For?

HotSpot Native Memory Tracking helps categorize several memory areas used by the JVM, such as Java Heap, Class/Metaspace, Thread, Code, GC, Compiler, Internal, and other categories.

NMT distinguishes **reserved** and **committed** memory. It has overhead and **does not necessarily track every native allocation outside the JVM**, such as some JNI or third-party library allocations.

### 13.2. Enabling NMT at JVM Startup

Example in staging `CATALINA_OPTS`:

~~~text
-XX:NativeMemoryTracking=summary
~~~

For finer granularity there is `detail` with higher overhead. Enabling NMT must be factored into measurement cost; choosing `summary`/`detail` depends on context, and heavy mode should not be turned on by default for every production instance.

### 13.3. Collecting an NMT Report

With the Tomcat PID:

~~~bash
jcmd <PID> VM.native_memory summary scale=MB
~~~

If NMT was not enabled at JVM startup, the command may report tracking is not enabled. Do not treat that as a Tomcat bug; plan to enable it during an authorized restart/deployment window.

### 13.4. Comparing NMT Over Time

When NMT is enabled, capture a baseline:

~~~bash
jcmd <PID> VM.native_memory baseline
~~~

After representative load, inspect the delta:

~~~bash
jcmd <PID> VM.native_memory summary.diff scale=MB
~~~

Check exact syntax on the running JDK. NMT data is a trend-analysis source; do not subtract `NMT committed` from `RSS` and call the entire difference a "memory leak," as accounting differs.

### 13.5. What If RSS Grows While NMT Does Not?

It may relate to page cache/cgroup accounting, memory-mapped allocations, native libraries, allocator fragmentation, or sampling at different times. Combine:

- `/proc/<PID>/status` and `/proc/<PID>/smaps_rollup` when authorized.
- Cgroup `memory.stat` to inspect memory charge categories.
- `BufferPoolMXBean`s.
- Load profile and native library usage.
- An appropriate profiler with evaluated overhead.

Do not increase the heap to cure an off-heap native memory spike.

## 14. GC and Heap Size: Trading Latency for Headroom

### 14.1. Heap Too Small

A heap too small for the live-set or allocation bursts can cause:

- Frequent GC and higher GC CPU.
- Allocation stalls or Full GCs.
- Higher tail latency during collection cycles.
- `OutOfMemoryError: Java heap space`.
- More aggressive cache eviction (app-dependent) and lower throughput.

### 14.2. Heap Too Large

A heap too large for the memory budget can:

- Exhaust container headroom for native memory.
- Increase RSS as heap pages are touched/committed.
- Lengthen some GC phases depending on collector/workload.
- Increase startup/pre-touch time and RAM usage.
- Retain more garbage without improving business latency.
- Under memory pressure, increase kernel OOM kill risk instead of recoverable OOMEs.

Do not evaluate from `heap max` alone; observe live-set, pause SLOs, and process/cgroup peaks.

### 14.3. G1, ZGC, and Other Collectors

Collector selection affects latency/throughput/footprint. Tomcat does not enforce one collector; the JVM/JDK and startup flags decide.

- G1 is commonly the default on many modern server HotSpot JDKs, though this must be verified.
- ZGC prioritizes low latency for certain workloads; footprint and CPU trade-offs depend on JDK/version.
- Serial/Parallel/Shenandoah or other collectors have specific applicability.

Do not change collector, heap size, request thread pool, and JDK version **all at once** and then guess which factor changed performance.

### 14.4. GC Logging

Example on HotSpot JDKs supporting unified logging:

~~~text
-Xlog:gc*:file=/srv/tomcat/secure-logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Create the directory beforehand and grant appropriate write permissions. GC logs do not replace container OOM event logs. Document settings and keep them consistent between before/after measurements.

### 14.5. Pauses and Tail Latency

If HTTP p99 latency spikes alongside long GC pauses, inspect correlation. However, do not claim "GC causes every p99 spike" without checking traces, CPU throttling, downstream waits, and queues.

With response streaming/async, duration measured at `AccessLogValve` has different semantics per business operation; measure the right lifecycle.

## 15. How Tomcat and Applications Grow the Heap

### 15.1. `HttpSession` and Retained Objects

If each session holds a large object graph:

~~~text
100,000 sessions × 20 KiB/session ≈ 1.9 GiB
~~~

This is a simple estimate ignoring JVM object overhead, sharing, serialization, and GC fragmentation. It shows you cannot size the heap solely from requests/second; **session count × retained size** also matters.

Do not store large query results, uploaded files, or raw security credentials in the session. Bound session timeouts, clean attributes by lifecycle, and consider an external state store if business requirements demand it.

### 15.2. Multiple WARs on One Tomcat

Each WAR has its own classloader and caches/registries. When running multiple WARs in the same JVM, total memory can scale with the number of applications. An `-Xmx` sufficient for one WAR is not necessarily enough for three WARs under independent load.

Evaluate:

- Metaspace/class counts.
- Static caches and singleton references.
- HTTP sessions per Context.
- App-specific executors/schedulers.
- JDBC pools and library direct buffers.
- Classloader cleanup on reload/undeploy.

### 15.3. Request Concurrency and Buffer Amplification

Suppose an application temporarily holds 2 MiB of data per request:

~~~text
200 concurrent requests × 2 MiB = 400 MiB
~~~

That excludes object headers, JSON parser allocations, and other buffers. Increasing request concurrency can raise peak Java heap and native buffers simultaneously. Thus heap sizing must coordinate with concurrency, payload, and queue limits.

### 15.4. Uploads and Response Streaming

Avoid reading large uploaded files into a single `byte[]` when business logic can stream/write to disk with limits. Multipart processing can use temp disk, yet application libraries might still buffer parts in heap or direct memory.

For file downloads/reports, use streaming appropriately rather than letting hundreds of concurrent requests materialize entire files in RAM.

### 15.5. WebSocket and Outbound Queues

A WebSocket session can consume memory through connection state, encoder/decoder buffers, and application subscriptions. If an app maintains unbounded queues for slow clients, heap grows even when new HTTP request rates are low.

Use per-session bounded queues, message/byte caps, overflow policies, and cleanup in `@OnClose`. `AsyncRemote` does not automatically guarantee queues never bloat.

### 15.6. `ThreadLocal` and Classloader Leaks

A `ThreadLocal` on a long-lived thread pool can retain references to webapp objects after undeploy, preventing classloader reclamation. Raising the heap may only delay the failure.

Use lifecycle cleanup, `ThreadLocal.remove()` in `finally`, stop app-managed threads/executors, and monitor Metaspace/heap across multiple redeployments.

## 16. Classifying `OutOfMemoryError` and `OOMKilled`

### 16.1. Not Just One Kind of "Out of RAM"

| Symptom | Typical meaning | What to verify |
|---|---|---|
| `OutOfMemoryError: Java heap space` | Cannot allocate an object on the heap | Live-set, GC, Xmx, caches/leaks |
| `GC overhead limit exceeded` | Too much GC with very little reclaimed under JVM conditions | Heap occupancy, allocations, GC logs |
| `OutOfMemoryError: Metaspace` | Exceeded class/metadata allocation capability | Classloaders, MaxMetaspaceSize, native limit |
| `Cannot reserve ... direct buffer memory` | Direct-buffer allocation hit cap or failed | BufferPool, MaxDirectMemorySize, leaks |
| `unable to create native thread` | Cannot create an OS thread | Thread count, stack/native RAM, PID/ulimit limits |
| Process killed by kernel OOM | Cgroup/host memory pressure | OOMKilled, `memory.events`, host events |
| SIGKILL/exit 137 | Process killed, possibly OOM or another signal | Kernel/kubelet/service events; don't guess from exit code |

### 16.2. Java Heap OOME Does Not Mean Container OOMKilled

An `OutOfMemoryError: Java heap space` can be thrown by the JVM when a heap allocation cannot be satisfied. The process may still remain alive to write logs/heap dumps, depending on flags and state.

Conversely, a kernel kill happens when **cgroup memory** exceeds the threshold; the JVM may stop without a Java stack trace or heap dump. Therefore monitor both JVM and kernel/container layers.

### 16.3. Why Can Raising `-Xmx` Worsen an Incident?

If the cause is a direct buffer leak or threads/native memory, raising the heap tightens the overall budget and increases kernel OOM kill risk. If the cause is a Java heap leak, raising `-Xmx` only postpones failure.

Only raise the heap with evidence that the legitimate live-set exceeds current heap **and the cgroup/process budget can support it**.

### 16.4. Inspect the Real Failure Before Changing Flags

Procedure:

1. Determine whether the error occurred inside the JVM or was terminated by kernel/kubelet.
2. Record timestamp and process/container ID.
3. Inspect recent GC/heap/cgroup usage.
4. Measure threads, metaspace, direct buffers, queues, and app sessions.
5. If native memory is suspected, use NMT/tracing appropriately.
6. Investigate memory leaks or excessive buffering if present.
7. Build a candidate configuration with headroom.
8. Test under representative load and monitor latency/errors.

### 16.5. Heap Dumps Must Be Strictly Protected

A heap dump can contain passwords, cookies, JWTs, session attributes, and user data. On HotSpot JVMs, you can configure:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/srv/tomcat/secure-dumps
~~~

The dump directory must be pre-provisioned with tight file permissions, enough capacity, an encryption/retention policy, and a handling runbook. On small containers, a heap dump can take gigabytes and fill volumes; do not enable it without accounting for disk/ephemeral storage. On kernel OOM kills, the JVM **has no guarantee of writing a heap dump**.

## 17. Measurement-Driven Heap Sizing Workflow

### 17.1. Record the Actual Budget

First identify the boundary the JVM must respect: shared VM memory, systemd `MemoryMax`, container `limits.memory`, or another cgroup limit. Record units in MiB/GiB and verify the effective limit, not just manifest files.

### 17.2. Verify JVM Flags

~~~text
Run ID:
JDK version/vendor:
Tomcat version and WAR build:
Container limit / cgroup version:
-Xms / InitialHeapSize:
-Xmx / MaxHeapSize:
UseContainerSupport:
GC algorithm:
Thread stack size:
Direct-memory setting:
Other native flags:
~~~

If Tomcat starts via a custom container entrypoint, never infer flags from `CATALINA_OPTS` without reading effective `VM.flags`.

### 17.3. Measure Live-Set and Off-Heap Costs

Once the system is warmed up and running representative load, capture:

- Heap used after GC, heap committed/max, allocation rate, and peaks.
- GC pause duration, time ratio, and HTTP p95/p99 latency.
- Metaspace/Code Cache, `BufferPool` direct/mapped.
- Platform thread count and native memory if NMT is enabled.
- Process RSS and cgroup memory current/peak.
- `tmpfs`/page cache and other memory charges where applicable.
- HTTP sessions, concurrent requests, WebSocket clients, and outbound queues.

Never use an idle snapshot to represent peak load.

### 17.4. Estimate

~~~text
L = effective process/container memory budget
H = candidate heap maximum
J = JVM metadata/GC/CodeCache/native overhead peak
T = platform thread stacks/native thread overhead peak
D = direct and other off-heap peak
C = cgroup charges outside JVM (page cache/tmpfs/other)
S = safety margin

Check: H + J + T + D + C + S <= L
~~~

These items are **estimates from measurement sources whose accounting may overlap**, not a blind sum of a `top` line with NMT and `RSS`. If the room left for `H` is smaller than live-set and allocation needs, optimize the application or allocate more resources instead of undersizing the heap.

### 17.5. Change One Variable, Test, Rollback

After choosing `-Xmx` or `MaxRAMPercentage`, change **one targeted configuration group**. Keep app build, JDK, GC, dataset, traffic mix, node limits, and observability equivalent. Restart/redeploy per runbook, verify the new flags, and re-measure.

Keep the candidate only if there are no OOME/OOMKilled events, memory peaks retain headroom, p95/p99 and HTTP errors meet SLOs, and numbers stay reasonably steady across runs. Otherwise roll back and analyze differences before testing the next configuration.

## 18. Validating via Load and Soak Tests

### 18.1. Workloads to Include

| Scenario | Memory risk to verify |
|---|---|
| Cold start | Classloading, initial heap, and JVM native setup |
| Warm steady state | Normal heap live-set, GC, and RSS |
| Burst traffic | Object allocations, HTTP bodies, and queue spikes |
| Many `HttpSession`s | Session-retained objects and expiration |
| Large payloads | Uploads, JSON, compression, and streaming |
| WebSocket slow consumer | Per-session queues, direct buffers, retained state |
| Slow database | Queued in-flight requests and retained heap buffers |
| Extended soak | Heap/native/metaspace leaks |
| Redeploy/restart | Classloader cleanup, startup memory, and readiness |

Not every test applies to every application; select workloads reflecting real production.

### 18.2. Avoid Unsafe Testing

In staging:

1. Use non-sensitive data and safe endpoints.
2. Cap RPS/concurrency/duration.
3. Monitor CPU, GC, cgroup usage, OOM events, and the DB pool.
4. Set stop criteria when nearing the container limit or when error rates rise.
5. Keep the load generator well-resourced and log offered vs completed throughput.
6. Never run stress-to-OOM on user-serving production.

If testing heap changes in production, favor monitored canary/rolling changes with rollback, never changing many replicas at once without evidence.

### 18.3. Heap Sawtooth Is Not a Leak

~~~text
Heap used
  ^
  |       /|        /|        /|
  |      / |       / |       / |
  |_____/  |______/  |______/  |___> time
          GC         GC        GC
~~~

Rising then dropping at GC can be completely normal. Suspect a leak when **post-GC retained heap**, Metaspace, or native usage grows steadily under equivalent load without stabilizing over sufficient duration.

### 18.4. Long Tests and Redeployments

Observe multiple allocation/GC cycles, cache growth, session expiration, application schedulers, and WebSocket disconnects. If your workflow redeploys WARs into the same JVM, inspect classloaders, Metaspace, and threads after each redeploy.

Do not try to force repeated Full GCs in production just to produce a clean chart; that hurts performance and does not fix memory leaks.

### 18.5. Report Both Latency and Endurance

A heap configuration with a low cgroup peak whose p99 doubles may still fail requirements. Report:

~~~text
offered_rps / completed_rps
p50 / p95 / p99 request duration
HTTP 5xx and client timeouts
heap used after GC / heap committed / heap max
GC pauses / CPU time
Metaspace and direct memory
native thread count
process RSS and cgroup peak
OOM events and restart count
~~~

With multiple replicas, inspect each JVM individually rather than only cluster averages.

## 19. Capacity Planning, Autoscaling, and Rolling Updates

### 19.1. Adding Replicas Does Not Fix a Memory Leak

Adding Tomcat instances splits traffic, yet leaks in `ThreadLocal`, classloaders, or direct-buffer lifecycles persist on every instance. HPA does not replace fixing retaining references and native allocations.

### 19.2. Larger Heaps Affect Deployment Density

Raising a container limit from 2 GiB to 4 GiB can reduce how many Pods fit on a node and increase infrastructure cost. Balance per-JVM throughput, memory per request/session, node capacity, replica counts, and resilience during node loss.

### 19.3. Resource Requests and Node Pressure

Memory requests drive scheduling and QoS. If a request sits far below real demand, a Pod may be evicted under node memory pressure even before hitting its own limit. Observe steady/peak resident usage and set requests according to operational policy.

### 19.4. Rolling Deployments Have Surge

During updates, old and new replicas coexist temporarily. Clusters need enough node memory to schedule surge Pods per the Deployment strategy. That **does not change each individual container's cgroup limit**.

## 20. Common Mental Mistakes

### 20.1. Setting `-Xmx` Equal to the Container Limit

~~~text
Container limit = 2Gi
-Xmx2g
~~~

Heap is not all JVM memory. No reliable budget remains for Metaspace, thread stacks, direct buffers, and other memory.

### 20.2. Believing `-Xmx` Always Prevents Process RAM Growth

`-Xmx1024m` does not prevent process RSS from exceeding 1024 MiB. Committed heap, native allocations, buffers, and mappings still exist.

### 20.3. Raising `-Xmx` When a Container Is OOMKilled

If the process is killed by the kernel because cgroup usage nears the limit while `heap used` is low, raising `-Xmx` can make things worse. Inspect `memory.events`, direct buffers, native allocations, and `tmpfs`.

### 20.4. Setting `-Xms=-Xmx` and `AlwaysPreTouch` from the Start

~~~text
-Xms1800m -Xmx1800m
-XX:+AlwaysPreTouch
~~~

With a 2 GiB container limit, this can create memory pressure right at JVM startup. Avoid this without budgeting startup heap and native overhead.

### 20.5. Squeezing Metaspace or Stacks Too Low

`-XX:MaxMetaspaceSize` and `-Xss` have trade-offs. Setting them too low can trigger Metaspace OOME or `StackOverflowError`; do not apply them blindly just to cram a JVM into a tiny budget.

### 20.6. Increasing `maxThreads` Without Measuring Native Memory

A larger HTTP thread pool increases thread stacks and retained request-scoped objects. Increasing Connector threads without checking the DB pool and request concurrency can raise memory, queues, or latency.

### 20.7. Confusing Host Memory with Container Memory

`free -h` on a 64 GiB host does not mean a 2 GiB container can use 64 GiB. Use actual cgroup limits and JVM container detection.

### 20.8. Forgetting `tmpfs` in Containers

A memory-backed volume holding temporary files consumes cgroup memory even though Java heap does not rise correspondingly. Use disk-backed volumes where appropriate and cap uploads/temp files.

## 21. Case Studies: Analyzing Before Changing Heap

### 21.1. Case A — Java Heap OOME While Cgroup Has Headroom

~~~text
Container limit:          2048 MiB
Heap max:                  768 MiB
Heap used after GC:        735 MiB
Cgroup peak:              1380 MiB
Failure: OutOfMemoryError: Java heap space
~~~

The heap may genuinely be too small for the live-set, or a leak/queue retention may exist. Investigate object graphs and GC first; if the live-set is legitimate, try raising `-Xmx` within remaining budget headroom and compare latency/GC.

### 21.2. Case B — OOMKilled Despite Low Heap Used

~~~text
Container limit:          2048 MiB
Heap max:                 1200 MiB
Heap used near failure:    620 MiB
Direct buffers:           rising
Cgroup memory.current:    near limit
Last State:               OOMKilled
~~~

Suspect **off-heap** pressure. Check cgroup events/stat, `BufferPoolMXBean`s, NMT if enabled, `tmpfs`, and native libraries. Do not raise `-Xmx` as the first response.

### 21.3. Case C — Metaspace Climbs Across Redeployments

~~~text
After deploy 1: Metaspace 180 MiB
After deploy 3: Metaspace 275 MiB
After deploy 6: Metaspace 430 MiB
~~~

If the app itself hasn't grown and old classloaders remain retained, suspect a lifecycle leak. Investigate threads, `ThreadLocal`, schedulers, static references, and JDBC driver cleanup. Raising the heap will not release classloaders.

### 21.4. Case D — Lowering `-Xmx` Degrades GC p99

~~~text
Before: Xmx=1536 MiB, p99=220 ms, peak cgroup=1900 MiB
After:  Xmx=1024 MiB, p99=600 ms, peak cgroup=1500 MiB
~~~

The new setting shrinks footprint yet worsens latency in this example. Do not call "lower RAM" a success if SLOs fail. You may need to trim retained objects, grant more cgroup memory, or try a different heap size.

### 21.5. Case E — Unbounded WebSocket Queue Growth

If each slow WebSocket client has an unbounded queue, heap grows linearly with queued events. Use bounded queues, a coalescing/drop policy, and cleanup on `@OnClose`; increasing `-Xmx` only delays OOME.

## 22. Hands-On Lab: From Container Limit to Heap Configuration

### 22.1. Assumed Environment

Tomcat 11 on HotSpot JDK 21, staging Kubernetes container limit `2Gi`, request `1536Mi`, running a REST API WAR with a JDBC pool and `HttpSession`s.

Goal: choose a justified heap size, keep p95/p99 below SLO, and maintain cgroup headroom.

### 22.2. Exercise 1: Verify Resources

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
java -XshowSettings:system -version
~~~

If the system uses cgroup v1 or different paths, read the files matching your mount/hierarchy. Record actual limits and JDK version before calculating.

### 22.3. Exercise 2: Verify Effective Flags

~~~bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
~~~

Restrict read access to output because command lines can contain credentials. Convert `MaxHeapSize` bytes to MiB and compare against configured `-Xmx`/`MaxRAMPercentage`.

### 22.4. Exercise 3: Build the Budget

Fill in the table:

| Component | Measured or estimated value |
|---|---|
| Effective cgroup limit | ... MiB |
| JVM internal/Metaspace/Code/GC peak | ... MiB |
| Thread stacks/native peak | ... MiB |
| Direct/native buffers peak | ... MiB |
| Cache/tmpfs/other cgroup charges | ... MiB |
| Safety headroom | ... MiB |
| Remaining candidate Xmx | ... MiB |
| Live-set/GC evidence | ... |
| Tested workload scope | ... |

Do not set unmeasured items to 0. Without NMT, combine `BufferPool`, cgroup, RSS, and documented estimates noting uncertainty.

### 22.5. Exercise 4: Test Two Candidates

Candidate A:

~~~text
-Xms384m -Xmx768m
~~~

Candidate B:

~~~text
-Xms384m -Xmx1024m
~~~

While testing `-Xmx` impact, hold `-Xms` fixed to minimize changing variables. Keep build, traffic mix, warm-up, dataset, GC, and memory limit identical across candidates.

Collect:

- Offered/completed RPS, 5xx/timeouts.
- Client p95/p99.
- Post-GC heap, GC pauses.
- Direct buffers, Metaspace, threads.
- Peak cgroup memory and OOM events.
- Drift during soak and after reconnect/redeploy.

### 22.6. Completion Criteria

Learners should be able to explain:

1. Why `-Xmx2g` is unsafe with a 2Gi limit.
2. When `MaxRAMPercentage` applies and how to verify it.
3. Why `RSS > heapUsed` does not automatically indicate a leak.
4. The difference between `Java heap space` and `OOMKilled`.
5. When raising heap helps and when it hurts native headroom.
6. Why a configuration is acceptable only when latency, errors, and memory budget all pass.

## 23. Quick Troubleshooting

| Symptom | Possible cause | Check |
|---|---|---|
| Manifest has `-Xmx` but runtime differs | Launcher ignores env var or flag overridden | `VM.command_line` and `VM.flags` |
| JVM picks heap larger than container budget | JDK container support/limit mismatch | cgroup, `UseContainerSupport`, `MaxHeapSize` |
| OOMKilled with heap not full | Native/direct/tmpfs/cgroup charges | `memory.events`/stat, NMT, `BufferPool` |
| `Java heap space` | Heap too small or leak/retained queue | GC/live-set, heap analysis |
| `Metaspace` OOME | Classloader leak or low cap | Classes, NMT, redeploy lifecycle |
| Direct-buffer allocation failure | Direct memory cap or leak | `BufferPoolMXBean`s, `MaxDirectMemorySize` |
| `unable to create native thread` | PID/memory limits, thread stacks | Threads, cgroup `pids.max`, native budget |
| Early startup kill | `Xms`/pre-touch/native setup | Startup logs, `memory.events` |
| Too frequent GC | Insufficient heap or high allocations | GC logs, heap after GC, p99 |
| Large RSS despite small heap used | Committed heap + native allocations | Heap committed, NMT, direct/thread |
| Large VIRT | Virtual address reservation | RSS, cgroup, committed |
| `kubectl top` differs from `memory.current` | Different metric source/sampling/cache | Metric definition and timing |
| Evicted without OOMKilled | Node pressure/resource QoS | Pod events, node conditions, requests |
| Heap grows with WebSocket clients | Session/queue/buffer retention | Counters, per-session queue sizes |
| Metaspace stays high after redeploy | Live classloader references | Lifecycle cleanup, heap analysis |
| Raising heap worsens p99 | GC or cgroup headroom changed | A/B test, GC timestamps, CPU |

## 24. Production Checklist

1. Identify the exact host/process/container/cgroup memory limit.
2. Distinguish Kubernetes `requests.memory` from `limits.memory`.
3. Inspect cgroup usage, peak, and OOM events over the same window.
4. Account for native memory regions and off-heap cgroup charges.
5. Verify JVM vendor/version and container-awareness.
6. Verify the heap flags actually used by the Tomcat process.
7. Deliberately choose either fixed `-Xmx` or percentage sizing.
8. Never set `-Xmx` close to the hard memory limit.
9. Budget Metaspace, CodeCache, GC, and JVM internals.
10. Budget thread stacks and platform thread counts.
11. Collect direct buffer and native library usage metrics.
12. Enforce policies limiting upload sizes, session sizes, and outbound queues.
13. Account for page cache/`tmpfs`/other cgroup charges.
14. Reserve enough headroom for spikes, startup, and noise.
15. Choose `-Xms` based on startup/GC measurements, not blind rules.
16. Collect post-GC live-set and GC pause metrics.
17. Collect process RSS and container memory metrics.
18. Test warm-up, steady state, bursts, and soak where appropriate.
19. Do not raise `maxThreads` while ignoring native/heap budgets.
20. Track p95/p99 latency SLOs, throughput, and HTTP errors.
21. Capture before/after baselines for every flag change.
22. Classify `OutOfMemoryError` vs `OOMKilled`.
23. Enforce permissions and retention on heap dumps/GC logs/NMT reports.
24. Never run stress-to-OOM in production.
25. Have rollback ready if memory/latency/errors breach policy.
26. Monitor memory pressure at both Pod and node levels.
27. Check capacity when scaling replicas or performing rolling updates.
28. Re-measure periodically after changing JDK, Tomcat, WAR, or traffic mix.

## 25. Summary

Sizing heap for Apache Tomcat is a problem of **allocating memory across the entire JVM/process/container**, not picking an arbitrary percentage of host RAM. The Java heap coexists with Metaspace, Code Cache, thread stacks, direct/native buffers, GC internals, and cgroup memory items like `tmpfs`/page cache. Neither `-Xmx` nor `-XX:MaxRAMPercentage` **sets a hard cap on RSS or total container memory**.

A sustainable workflow: verify effective memory limits and JVM flags; measure live-set, GC, direct/native, and RSS/cgroup usage under realistic load; construct a budget with headroom; choose `Xms/Xmx` or `MaxRAMPercentage`; and validate through repeated load/soak tests tracking latency, errors, and OOM counters. If a container is `OOMKilled` while heap has room left, investigate off-heap memory first instead of automatically enlarging the heap.

**A right-sized heap with headroom that meets SLOs is far more reliable than a huge heap hugging the limit.** If a small heap creates GC pressure, enlarging the heap is not always the cure: you may need to trim retained state, adjust concurrency, optimize the application, or provision an appropriate memory limit. Decisions must rest on measurements and a clear rollback plan.

## References

- [Oracle Java 21 — The java Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-Xms`, `-Xmx`, `MaxRAMPercentage`, `InitialRAMPercentage`, and `UseContainerSupport`.
- [Oracle JDK 21 — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): JVM flags, heap info, and Native Memory Tracking commands.
- [Oracle Java 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html): JVM native memory classification and measurement limits.
- [Apache Tomcat 11 — RUNNING.txt](https://tomcat.apache.org/tomcat-11.0-doc/RUNNING.txt): `CATALINA_OPTS`, `setenv.sh`, startup flags.
- [Apache Tomcat — Memory FAQ](https://cwiki.apache.org/confluence/spaces/TOMCAT/pages/103098949/Memory): memory settings and OOME in Tomcat.
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): Connectors, threads, and connection behavior.
- [Apache Tomcat 11 — Executor](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): platform/virtual Executors.
- [Apache Tomcat 11 — Monitoring](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html): JMX runtime monitoring.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, OOM kills, and memory-backed volumes.
- [Kubernetes — Assign Memory Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/): container memory limits and OOMKilled.
- [Linux kernel — Cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory): `memory.max`/`current`/`stat`/`events`.
