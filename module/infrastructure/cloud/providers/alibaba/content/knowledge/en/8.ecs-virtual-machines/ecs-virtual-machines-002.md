# Choosing Instance Family, CPU, RAM, and Processor Architecture for Alibaba Cloud ECS

## 1. Objectives and Scope

**Elastic Compute Service (ECS)** is Alibaba Cloud's virtual server service, enabling application deployment inside a VPC without managing physical servers. In the **CLOUD_PROVIDERS_ALIBABA** module, ECS can run Spring Boot applications, web servers, data processing workers, container components, or internal services connecting to OSS, databases, serverless, and event systems. Choosing an ECS configuration is a decision that directly impacts **performance, stability, scalability, security, and cost**.

This lesson belongs to the **ECS Virtual Machines** chapter and delves into the question: **"How do you choose the instance family, CPU, RAM, and processor architecture?"** After studying it, you will be able to:

1. Read an ECS instance type name and deduce its resource family, CPU type, generation, and vCPU/RAM specification by convention.
2. Distinguish **general-purpose (g)**, **compute-optimized (c)**, **memory-optimized (r)**, and specialized families.
3. Calculate initial vCPU and memory requirements from operational metrics, then select a configuration with appropriate headroom.
4. Compare **x86-64 Intel/AMD** and **Arm64 YiTian** in terms of image, binary, container, Java, and native dependency compatibility.
5. Recognize CPU, RAM, network, or cloud disk bottlenecks to avoid upgrading the wrong resource.
6. Design load testing, measurement, cost selection, and safe configuration changes.

**Scope limits:** Example instance types only illustrate conventions and common ratios. Alibaba Cloud may change available instance types, performance figures, quotas, pricing, and features by region/AZ. When purchasing, verify against the official **ECS Instance Families** and **ECS Instance Type Selection** pages, pricing tables, and actual resource inventory in the target deployment zone.

## 2. Separating Instance Family, Instance Type, and ECS Server

A complete ECS setup involves multiple decisions:

| Decision | Meaning | Example |
| --- | --- | --- |
| **Instance family** | Hardware/performance line for specific needs | g9i, c9i, r9i |
| **Instance type/size** | Specific configuration within that family | ecs.g9i.xlarge |
| **Architecture** | CPU instruction set / binary execution architecture | x86-64 or Arm64 |
| **Image** | Operating system / boot image matching the architecture | Linux x86_64 or Linux aarch64 |
| **System/data disk** | Disk, performance level, and capacity | ESSD with appropriate IOPS/throughput |
| **Network** | VPC, vSwitch, ENI, private/public IP, bandwidth | vSwitch in AZ-A |
| **Billing** | Payment method and lifecycle | Pay-as-you-go, subscription, spot if supported |

An **instance family** is a group of types sharing similar hardware characteristics and CPU/RAM ratios. An **instance type** is a specific specification within the group, defining the vCPU count, RAM, and performance limits such as network bandwidth, packet rate, or disk I/O.

You cannot evaluate a server simply by "it has 8 vCPUs and 32 GiB of RAM." Two instances with the same CPU/RAM counts but different generations, CPU vendors, storage/network limits, or resource-sharing models can deliver different performance under the same workload.

~~~mermaid
flowchart TD
    Goal["Application requirements and SLOs"] --> Family["Choose instance family"]
    Family --> Size["Choose vCPU/RAM and instance size"]
    Size --> Arch["Choose CPU architecture and image"]
    Arch --> IO["Check disk/network/ENI/GPU"]
    IO --> Avail["Check region/AZ, quotas, and inventory"]
    Avail --> Benchmark["Benchmark and evaluate cost"]
    Benchmark --> Deploy["Deploy, measure, and adjust"]
~~~

## 3. Reading ECS Instance Type Names

Alibaba Cloud generally names types following the pattern:

~~~text
ecs.<family>.<size>
~~~

Example **ecs.g9i.xlarge**:

- **ecs**: Elastic Compute Service code.
- **g**: general-purpose group, typically 1 vCPU : 4 GiB RAM.
- **9**: generation of the family.
- **i**: suffix indicating Intel CPU in the naming convention of these families.
- **xlarge**: size typically corresponding to 4 vCPUs; family g gives 16 GiB RAM.

Example **ecs.c9i.2xlarge**: compute-optimized c9i family; size 2xlarge is typically **8 vCPUs** and a 1:2 ratio gives **16 GiB** RAM.

Example **ecs.r9i.2xlarge**: memory-optimized r9i family; size 2xlarge is typically **8 vCPUs**, and a 1:8 ratio gives **64 GiB** RAM.

### 3.1. Common Size Conventions

| Size | Typical vCPU Count by Convention |
| --- | ---: |
| small | 1 |
| large | 2 |
| xlarge | 4 |
| 2xlarge | 8 |
| 3xlarge | 12 |
| 4xlarge | 16 |
| 8xlarge | 32 |
| 16xlarge | 64 |

**Note:** These are naming rules for many common ECS families; certain specialized families use different suffixes and sizing rules. Always use the official specification table for the **exact instance type** to confirm.

### 3.2. Processor and Feature Suffixes

| Example Suffix | Meaning in Related Families |
| --- | --- |
| **i** | Intel |
| **a** | AMD |
| **ae** | AMD-enhanced |
| **y** | Alibaba Cloud YiTian, Arm architecture |
| **ne / nex** | Network-enhanced capability in certain families |
| **se** | Storage-enhanced capability in certain families |

Characters cannot be interpreted in isolation from the full family name. In particular, an **i** in a local SSD family name or GPU series may carry a different meaning from the Intel suffix. The ECS instance naming convention table is the authoritative reference.

A **higher generation** usually brings newer technology, but you cannot assume every vCPU of every newer generation is faster for every workload. Measuring CPU features, clock frequency, latency, network, disk, and pricing must be based on the actual instance type and application.

## 4. Choosing an Instance Family by Dominant Resource

The first three groups to consider for enterprise application deployments are usually **c**, **g**, and **r**.

| Family | Common vCPU : RAM Ratio | Suitable For | Things to Watch |
| --- | --- | --- | --- |
| **c — compute-optimized** | 1 : 2 GiB | CPU-bound APIs, batch jobs, encryption, analytics, and some web workers | RAM may be limiting for large cache/JVM applications |
| **g — general-purpose** | 1 : 4 GiB | Spring Boot, APIs, web servers, enterprise apps, balanced workers | Must verify the actual bottleneck |
| **r — memory-optimized** | 1 : 8 GiB | Caches, in-memory analytics, large JVM heaps, cache-heavy databases | Avoid paying for extra RAM if the workload does not use it |
| **u — universal** | Multiple ratios (1:1, 1:2, 1:4, 1:8) depending on type | Cost-sensitive general workloads | Verify CPU platform, performance, and type specifications |
| **e — economy** | Depends on type | Dev/test, small cost-sensitive workloads | Resource sharing behavior; suitable when variance is acceptable |
| **t — burstable** | Depends on type | Low-load apps with occasional CPU spikes | CPU credits and baseline; risk of throttling when credits run out |
| **hf** (hfc/hfg/hfr...) | Usually follows c/g/r | Game servers or workloads sensitive to single-thread performance/frequency | Does not replace latency benchmarking |
| **i / d / re / GPU** | Specialized | Local SSD, big data, very high RAM, AI/GPU | Storage lifecycle, hardware, costs, and specific limits |

### 4.1. When to Choose Compute-Optimized (c)?

Choose **c** when **CPU is the primary bottleneck** and memory needed per vCPU is relatively low. For example:

- Workers performing image transformation, data compression, or CPU encryption/decryption.
- Computation-heavy services running algorithms with short wait times and small intermediate data.
- Nginx/API proxies handling many connections and TLS handshakes if CPU is genuinely the limiting factor.

**Do not choose c just because request volume is high.** An API receiving many requests where each waits on DB queries may be bottlenecked by the database or network while application CPU remains low. Adding vCPUs will not help if the bottleneck lies outside ECS.

### 4.2. When to Choose General-Purpose (g)?

This is a practical starting point for web/APIs with a mix of CPU, RAM, connection pools, caches, and background jobs. For example, a Spring Boot app consuming 4 vCPUs and roughly 10–12 GiB of RAM can be evaluated on a **g** type with 4 vCPU/16 GiB.

However, the 1:4 ratio is not optimal if the app routinely uses 15 GiB RAM while CPU stays at 10%; you might consider an **r** type with fewer vCPUs if performance meets requirements, or separate the cache from the app.

### 4.3. When to Choose Memory-Optimized (r)?

Choose **r** when memory is the scarce resource:

- Self-managed Redis or in-memory caches with large datasets.
- Self-managed databases needing large page caches/buffer pools.
- Java applications with large heaps and in-memory data structures.
- Analytics or search workloads requiring data/index structures to reside in RAM.

**Warning:** Moving from **g** to **r** only makes sense after understanding the memory working set. If the problem is a memory leak, **r** only delays the crash.

### 4.4. Specialized Families Differ by More Than RAM

- **Local SSD (i):** suitable for high local I/O workloads, but you must understand the data lifecycle and data risk of **local disks** upon host failure or instance replacement. It does not replace backups or replication.
- **Big data (d):** suitable for specialized analytics/storage workloads; storage and network must be reviewed.
- **GPU (gn/gi and related families):** when parallel processing needs are supported by libraries/frameworks. Do not treat adding RAM to a CPU instance as a substitute for a GPU.
- **Bare metal/SCC:** suited for dedicated hardware, HPC, or specialized interconnect needs; usually unnecessary for standard APIs.

## 5. What Is a vCPU and Why vCPU Count Alone Does Not Measure CPU Power?

A **vCPU** is a logical processing capacity unit allocated by ECS to an instance. On many enterprise x86 families, one vCPU may correspond to **one hardware thread** on a physical CPU using SMT/Hyper-Threading. Therefore:

- **8 vCPUs do not automatically equal 8 independent physical cores.**
- Two CPUs of different architectures have different IPC (instructions per cycle), clock frequencies, caches, and instruction sets.
- A single-threaded task cannot utilize all 8 vCPUs merely because the VM has 8 vCPUs.
- An average CPU utilization of 70% does not prove all requests are served fast if thread contention or high tail latency exists.

### 5.1. Key CPU Metrics

| Metric | Meaning | Selection Impact |
| --- | --- | --- |
| CPU utilization | Percentage of time CPU is busy | Choose average compute capacity and headroom |
| Load average / run queue | Level of tasks running/waiting for CPU | Detect CPU contention; combine with vCPU count and I/O wait |
| User/system CPU | Time spent in application vs. kernel space | Identify computation cost vs. system overhead |
| iowait | Time waiting for I/O recorded on Linux | Suggests an I/O bottleneck, not necessarily insufficient CPU |
| p95/p99 latency | High-percentile request latency | May be poor even when average CPU is not high |
| CPU throttling/credits | Capacity cap at family or container level | Avoid misjudging available resources |
| Single-thread performance | Performance of a single thread | Critical for hot threads and sequential transactions |
| CPU instructions | AVX/NEON/SVE, vector operations, crypto | Affects binaries and cross-architecture benchmarks |

Do not use **all-day average CPU %** to choose instance size. Look at percentiles and peak windows (such as traffic spikes, promotions, and batch runs). Monitor host CPU, application metrics, and container CPU throttling simultaneously if workloads run on Docker/Kubernetes.

### 5.2. CPU Model, Cache, and Frequency

CPU model, base/turbo clock speeds, and L3 cache can significantly affect workloads:

- A mostly single-threaded service can benefit from higher IPC or clock frequency.
- Math/vector code can leverage specific instruction sets.
- Multi-threaded workloads depend on vCPU count, memory bandwidth, locks, and scheduler behavior.
- Turbo/boost frequencies are not sustained performance levels guaranteed under all conditions.

Therefore, if a workload is CPU-sensitive, check the instance family specifications and run **real benchmarks** rather than choosing by vCPU count alone.

### 5.3. CPU Cores and Hyper-Threading Options

Some instance families support **CPU Options** to adjust the number of active physical cores or threads per core. For example, certain x86 families in newer g/c/r generations support adjustments per ECS documentation.

This feature is not available on every size or instance. Reducing threads/cores can serve specific licensing or performance needs, but you must check CPU options and corresponding billing; do not assume reducing vCPUs automatically reduces price proportionally.

### 5.4. Burstable CPU Credits on t5/t6

Burstable instances are designed for applications with a **low baseline CPU but short bursts of load**. CPU credits accumulate when usage stays below the baseline and are consumed when running above the baseline.

Theoretical example: an instance has a low baseline CPU but occasionally reaches 90% utilization. While sufficient credits remain, bursts can absorb the spike. When credits run out in **standard mode**, performance can no longer exceed the baseline per product mechanics. **Unlimited mode** may allow continued bursting, but incurs fees for surplus credits.

**Do not use t-series as a default** for continuously CPU-heavy batch jobs or production services with tight SLOs without modeling credit cycles. Read the baseline and credit/cost policy of the exact type selected.

## 6. RAM: Calculating Needs from Working Set and Application Lifecycle

**RAM is virtualized physical memory allocated to the instance**, measured in **GiB** in ECS specifications. One GiB equals $2^{30}$ bytes, which is not identical to a decimal GB ($10^9$ bytes).

Required capacity depends on:

- Operating system memory, agents, daemons, monitoring/logging.
- Application: heap, stack, runtime, and libraries.
- Off-heap/native allocations, direct buffers, mmap.
- Page cache used to accelerate I/O performance.
- Auxiliary processes: sidecars, cron jobs, workers, container runtime.
- Headroom to absorb spikes and avoid OOM.

### 6.1. A Testable Estimation Formula

One way to start:

\[
RAM_{required}=RAM_{OS}+RAM_{app}+RAM_{native}+RAM_{sidecar}+RAM_{headroom}
\]

Avoid double-counting components. For example, if **RAM_app** counts only Java heap, native/direct memory must be separated; if the measurement is total JVM RSS/working set, it already includes many non-heap areas.

**Spring Boot Application Illustration:**

| Component | Illustrative Estimate |
| --- | ---: |
| Target Java heap | 6 GiB |
| Non-heap, thread stacks, direct buffers, JVM native | 1.5 GiB |
| OS, agents, and sidecars | 1.5 GiB |
| Useful page cache/buffering | 1 GiB |
| Spike and growth headroom | 2 GiB |
| **Total estimate** | **12 GiB** |

That application may need an ECS with roughly **16 GiB RAM** to provide a safety margin, though this is only an initial assumption; measure RSS, peak commit, swap, and container memory limits under load testing.

### 6.2. When Is RAM Insufficient?

Signals include:

- Linux continuously uses swap with rising major page faults and increasing response times.
- The kernel OOM killer terminates processes or containers get **OOMKilled**.
- Continuous JVM GC, heap usage near its limit, and increasing GC pauses.
- Database buffer cache hit ratio drops, and disk read I/O increases.
- Workers lack RAM to hold batches, continuously paging or reading from disk.

Do not treat the Linux **used memory** number in isolation as a sign of low RAM: cache can be reclaimed by the kernel. Inspect **MemAvailable**, swap in/out, RSS, page faults, and application performance.

### 6.3. JVM and Containers Require Separate Limit Checks

A Java service with **-Xmx** set to 8 GiB does not mean RSS will always stay $\le$ 8 GiB. The JVM also uses metaspace, thread stacks, JIT code cache, direct buffers, and native allocations. When running Docker/Kubernetes, measure alongside the **container memory limit**; **OOMKilled** can happen before the entire ECS host runs out of RAM.

Avoid setting **-Xmx** close to the entire VM RAM, especially when multiple Java processes, Fluent Bit/agents, or sidecars are present.

## 7. Choosing CPU Architecture: x86-64 Intel/AMD and Arm64 YiTian

Alibaba Cloud ECS offers families based on **x86-64** (Intel/AMD and variants) and **Arm64** (notably Alibaba YiTian 710). This choice affects the operating system, native libraries, container images, and CI/CD pipelines.

### 7.1. Architecture Comparison Table

| Criterion | x86-64 (Intel/AMD) | Arm64 (YiTian) |
| --- | --- | --- |
| Binary machine code | x86-64 instruction set | AArch64 instruction set |
| Operating system | Uses type-compatible x86-64 images | Uses type-compatible Arm64 images |
| Java/Python/Node | Usually abundant x86-64 runtimes | Many runtimes have Arm64 builds; verify |
| Native/JNI | `.so`/`.dll` binaries compiled for x86 | Must have Arm64-compiled binaries |
| Container image | `amd64`/`x86_64` manifest | `arm64` or multi-arch manifest |
| SIMD | Typically SSE/AVX depending on CPU | NEON/SVE depending on CPU and compiler |
| Proprietary software | Usually easier to find x86 builds | Must check vendor support for Arm |
| Cost/performance | Depends on model and region | Depends on workload, compiler, and instance type |

**You cannot run a native x86-64 binary unmodified on Arm64** without a compatibility/emulation layer and corresponding conditions, which can degrade performance. For production applications, build artifacts for the target architecture rather than relying on emulation assumptions.

### 7.2. Intel or AMD in the x86 Ecosystem?

Both use the x86-64 architecture, so many applications and operating systems run on either without recompiling. Even so, check:

- Specific instruction sets required by the application, such as AVX2/AVX-512.
- IPC, frequency, cache, and memory bandwidth.
- Whether vendor-certified software requires a specific CPU model.
- Hardware/drivers, virtualized features, and software licensing.
- Price/performance in the exact region and AZ.

**Do not assume AMD is always faster/cheaper than Intel in every scenario**, or vice versa. Only real benchmarks and product support confirm the outcome.

### 7.3. Arm64 and YiTian for Java Applications

Java bytecode is generally portable, provided the **JDK/JRE supports Arm64** and all dependencies are compatible. However:

- JNI/JNA calls to native libraries must have Arm64 builds.
- Container images must include the **linux/arm64** architecture or a multi-platform manifest.
- JIT/runtime, cryptography, compression codecs, and SIMD optimizations may yield different performance.
- Native executables (GraalVM Native Image, Go, C/C++, Rust) must be built for the target architecture.
- Base images, monitoring agents, tracing agents, antivirus, and proprietary libraries must be verified with vendors.

Example:

~~~text
Java artifact:
app.jar (bytecode) -- runs on a compatible Arm64 JDK

Native dependency:
libfastcodec.so (x86_64) -- CANNOT be used directly on Arm64
libfastcodec.so (aarch64) -- usable if ABI, version, and dependencies match
~~~

### 7.4. Quick Architecture Check in Linux

~~~bash
uname -m
lscpu
getconf LONG_BIT

# Inspect a binary if the file tool is available
file /usr/bin/java

# Check Java runtime architecture when JDK is installed
java -XshowSettings:properties -version
~~~

Output **x86_64** typically indicates an x86-64 environment; **aarch64** typically indicates Arm64. Run these commands in an organization-approved test environment; do not conclude all binaries will run solely from a single **uname -m** line because incompatible native dependencies may still exist.

### 7.5. Migrating from x86 to Arm64 in a Controlled Manner

1. Inventory the OS image, runtime, containers, binaries, native libraries, compilers, and agents in use.
2. Confirm all dependencies have valid Arm64 builds.
3. Build multi-architecture images; verify manifests, package managers, and registries.
4. Deploy the Arm64 build in a test environment with equivalent specifications.
5. Benchmark throughput, latency, memory RSS, and cost under the same scenario.
6. Compare functional tests, TLS/crypto, image processing, serialization, and native features.
7. Run canary/blue-green if needed, keeping a rollback path to x86.
8. Cut over completely only when metrics, compatibility, and operational processes meet requirements.

Families **g8y, c8y, and r8y** are examples of YiTian 710 Arm64 in ECS documentation; regional availability, capacity, and pricing must be verified at purchase time.

## 8. Measuring Workloads Before Deciding vCPU/RAM

### 8.1. Separating Load into Bottleneck Types

| Symptom | Metrics to Collect | Selection Direction |
| --- | --- | --- |
| Sustained high CPU, long run queue | CPU utilization, p95 latency, instruction profile | Add CPU, choose c/hf, or scale out if workload is splittable |
| Low RAM, page faults/OOM | MemAvailable, RSS, heap, GC, swap | Increase RAM/choose r, or fix memory leaks |
| Waiting on storage | IOPS, throughput, queue depth, await latency, iowait | Check ESSD disk/instance I/O limits, not just adding CPU |
| Waiting on network | PPS, connection count, bandwidth, retransmits | Choose a type with suitable network capacity/ENIs |
| Slow database | Query latency, lock waits, connections | Optimize DB or managed DB, not just scaling app ECS |
| Short spikes, low baseline load | CPU time series and credit balance | Consider t-series if credits/costs align |
| Many independent requests | RPS, latency, concurrent tasks | Consider scale-out via ALB/NLB and Auto Scaling |
| One hot single-threaded task | Single-core utilization and p99 | Prioritize single-thread performance, tune algorithms/cache |

### 8.2. Collecting Representative Metrics

At a minimum, collect:

- Low load, average load, **peak-hour load**, and projected growth.
- Average and p95 CPU; peak RSS/heap, GC pauses, swap, OOM events.
- RPS/QPS, request concurrency, p50/p95/p99 latency, and error rate.
- Disk IOPS and throughput, read/write latency, cache hit rate if applicable.
- Network baseline/burst, connection count, PPS, retransmits.
- Boot time, image size, OS and licensing requirements.
- Current cost and projected cost under load growth.

Metrics can typically be gathered from **CloudMonitor**, host metrics, application logs/metrics, APM, and OS performance tools. Define clear measurement windows and units to compare across types.

### 8.3. Basic Observation Commands on Linux ECS

~~~bash
# CPU architecture, logical CPU count, cache, and CPU model
lscpu

# Total and available memory
free -h

# Load snapshot and uptime
uptime

# Per-process CPU/RAM usage
top -b -n 1

# CPU/memory/IO metrics over time if tool is installed
vmstat 1 5

# Available partition disk space
df -h
~~~

These commands show point-in-time state; **a brief snapshot is insufficient** for sizing decisions. For production workloads, use time-series metrics and repeated load tests to avoid noise.

## 9. Preliminary Calculation of vCPU and RAM

There is no single formula for all workloads, but you can start from measurements and headroom targets.

### 9.1. Estimating CPU from Measured Utilization

Suppose a service currently runs on **8 vCPUs**, peak average CPU per vCPU is measured at **75%**, and the application needs **30%** load growth. Current equivalent vCPU load:

\[
8 \times 0.75 = 6\ \text{vCPU-equivalent}
\]

If load grows by 30% and target CPU utilization must not exceed 65%:

\[
vCPU_{candidate}=\left\lceil\frac{6\times1.30}{0.65}\right\rceil
=\lceil12\rceil=12
\]

The 12 vCPU result is an **initial compute capacity estimate**, not a guarantee that one 12-vCPU instance will deliver the target latency. Changing generations or architectures makes vCPUs non-equivalent; benchmarking is required. A 12-vCPU size might not be available in the chosen AZ; consider 16 vCPUs or splitting load across multiple instances.

### 9.2. Estimating RAM from Peak Memory

If an application has a total peak RSS/working set of **12 GiB** and you want **25% headroom above demand**:

\[
RAM_{candidate} \ge 12\times 1.25=15\ \text{GiB}
\]

A **16 GiB** configuration is an initial candidate for testing. However, if measured RAM includes reclaimable page cache or containers are overcommitted, adjust the calculation using real data. Do not substitute a fixed headroom percentage for actual measurement.

### 9.3. Combining CPU and RAM Results

Assuming simultaneous demand of **12 vCPUs** and **16 GiB RAM**, compare options:

| Illustrative Option | Closest Configuration | Notes |
| --- | --- | --- |
| Family c, size 3xlarge (if available) | 12 vCPU / 24 GiB | Better suited for CPU-heavy loads |
| Family g, size 3xlarge (if available) | 12 vCPU / 48 GiB | May overprovision RAM |
| Split into 3 compute-optimized ECS | ~4 vCPU / 8 GiB each | Enables scale-out, but increases operational machine count |
| One larger compute-optimized ECS | 16 vCPU / 32 GiB | High headroom, higher cost, and single point of failure |

Do not treat these samples as guaranteed inventory in every zone: verify actual instance types. **Splitting load** only makes sense if the application supports multiple replicas and handles state properly.

## 10. Example Comparison of Specific Types

According to ECS specification tables published in October–November 2026, three 9th-generation Intel families have the following illustrative configurations:

| Instance Type | vCPU | RAM | Ratio | Highlight |
| --- | ---: | ---: | --- | --- |
| **ecs.c9i.large** | 2 | 4 GiB | 1:2 | Compute-optimized |
| **ecs.g9i.large** | 2 | 8 GiB | 1:4 | General-purpose |
| **ecs.r9i.large** | 2 | 16 GiB | 1:8 | Memory-optimized |
| **ecs.c9i.xlarge** | 4 | 8 GiB | 1:2 | CPU-heavy application |
| **ecs.g9i.xlarge** | 4 | 16 GiB | 1:4 | General API/JVM |
| **ecs.r9i.xlarge** | 4 | 32 GiB | 1:8 | Memory-heavy service |

This table covers only **vCPU and RAM**, not total performance. Types of the same size can differ in network bandwidth limits, PPS, storage IOPS, ENI counts, and host features. Pricing, purchasable types, quotas, and availability must be verified per region/AZ.

### 10.1. Looking Beyond CPU and RAM

When comparing two types with identical CPU/RAM, also check:

- CPU vendor/model, generation, and instruction set.
- Baseline/burst network bandwidth, PPS, and concurrent connections.
- Baseline/burst disk IOPS, instance storage bandwidth, and supported cloud disk types.
- Number of attachable ENIs and IP addresses.
- Support for IPv6, eRDMA, jumbo frames, and trusted computing/vTPM if needed.
- OS image and boot mode compatibility.
- Quotas, AZ inventory, and instance type change compatibility.
- Pricing and resource discounts by purchasing option.

**Network burst and disk IOPS burst are not guaranteed sustained levels.** For continuously running workloads, prioritize **baseline** figures and steady-state test results.

## 11. Selecting ECS Types by Real-World Application

| Workload | Primary Signal | Starting Family to Evaluate | Additional Notes |
| --- | --- | --- | --- |
| Multi-route Spring Boot API | Relatively balanced CPU/RAM | g | Measure heap, non-heap, GC, p95 latency |
| Nginx reverse proxy or light compute API | More CPU/network than memory | c or g | PPS, bandwidth, TLS handshakes |
| Image transformation/compression batch worker | CPU-bound | c | May need GPU if algorithm supports it |
| Self-managed Redis / memory cache | Large working set | r | Prevent OOM, plan replication, persistence, and HA |
| Self-managed database | Cache/I/O/CPU, backup procedures | r/g or specialized storage family | Consider ApsaraDB RDS to reduce operational burden |
| Small dev/test | Cost, light load, insensitive to tail latency | u/e/t depending on support | Burst credits, shared CPU, and cost |
| Video encoding/AI | Vector CPU or GPU | c/hf or GPU | Compare throughput on real inputs |
| Search/Elasticsearch | RAM, CPU, disk I/O | r/g or supported local SSD family | Indexing, page cache, IOPS |
| IoT Gateway | PPS, high connection count, throughput | c/g or network-enhanced | Pair with NLB, verify connection quotas |

These are **starting points**. Each case requires benchmarking and cost comparison rather than treating this as an immutable list of "best families."

### 11.1. Spring Boot Example on Alibaba Cloud

A Spring Boot API has these characteristics:

- 800 requests/second at peak, target p95 latency under 200 ms.
- Measured peak RAM of 10–12 GiB for JVM + agents.
- Peak CPU around 60–70% on 4 vCPUs.
- Database on ApsaraDB RDS; large objects stored in OSS.
- Service must tolerate the failure of one ECS/AZ.

Instead of creating one very large ECS, you can test **2 g-family ECS instances** across two AZs behind an ALB, each 4 vCPU/16 GiB if measurements show each replica handles the load and memory. Then:

- Routing and health checks are handled by ALB.
- Each replica uses its own RAM/CPU.
- You must measure how the total 800 RPS is distributed and whether the database can handle the increased connection count.
- 16 GiB RAM per machine is an assumption and may be overprovisioned depending on test results.
- OSS/RDS permissions must be configured separately via RAM, network, and database users, not merely by sizing ECS.

~~~mermaid
flowchart LR
    Users["Clients"] --> ALB["ALB HTTPS"]
    ALB --> A["ECS g-family AZ-A"]
    ALB --> B["ECS g-family AZ-B"]
    A --> DB["ApsaraDB RDS"]
    B --> DB
    A --> OSS["OSS"]
    B --> OSS
~~~

### 11.2. What If the Same Workload Needs More CPU Than RAM?

Suppose Spring Boot performs CPU-bound image processing, with each worker using 3–4 vCPUs but only 4–6 GiB RAM on independent tasks. In that case, test the **c family** or scale out workers horizontally, benchmarking throughput/job, queue time, and CPU limits.

### 11.3. What If Heap and Cache Exceed CPU?

If a service needs a 24 GiB heap plus native/OS memory while only 4 vCPUs remain moderately active, test the **r family**. At the same time, check for memory leaks, cache policies, and offloading data from the heap. If an unbounded cache design is the root cause, simply adding RAM will not fix the problem.

## 12. Network and Storage Considerations When Choosing Size

An ECS with sufficient vCPU/RAM can still be bottlenecked by **network** or **storage I/O**.

### 12.1. Network Baseline, Burst, and PPS

Alibaba Cloud documents baseline bandwidth, burst capability on certain types, packet forwarding rate (PPS), and ENI/IP address limits. From an application perspective:

- APIs transferring large files care about **bandwidth/throughput**.
- DNS proxies or protocols with many small packets care about **PPS**.
- Workloads with many open sockets care about **concurrent connections** and OS limits.
- Multi-queue NICs/ENIs can improve throughput when CPU and drivers match.

Burst network performance may depend on credits or resource availability and is not guaranteed like the baseline. Do not rely on maximum burst as guaranteed link capacity in SLO designs.

### 12.2. Cloud Disk Throughput and IOPS

Separate:

- **Capacity (GiB):** is there enough space for the data?
- **IOPS:** number of read/write I/O operations per second.
- **Throughput:** actual MB/s or Gbit/s.
- **Latency:** time to complete a single I/O operation.
- **Instance-level I/O limit:** the limit the ECS can process.
- **Disk-level I/O limit:** the limit determined by disk type and size.

Final performance can be capped by the smaller of **disk** and **instance** limits or application configuration. Buying a high-tier ESSD on an ECS with low storage bandwidth/IOPS may still fall short of expectations.

### 12.3. Some Types Allow Adjusting Network/Storage Bandwidth Allocation

Alibaba Cloud documentation from September 2026 describes **Network and Storage Bandwidth Configuration** on certain large types in the g9i/g9ae, c9i/c9ae, and r9i/r9ae families. This option can increase baseline network bandwidth at the expense of cloud disk bandwidth, or vice versa, **without increasing the total physical bandwidth budget**.

This feature **depends on the instance family and size**, not a universal toggle for every ECS. If a workload simultaneously demands high network and high disk throughput, evaluate the trade-off rather than flipping an option by guesswork.

## 13. Costs and Risks of Each Choice

ECS cost is more than the hourly instance price. Also include:

| Item | What Must Be Counted |
| --- | --- |
| Compute instance | Pay-as-you-go, subscription, reserved capacity/discounts, spot if supported |
| Disk | System/data disks, ESSD/PL tier, capacity, snapshots |
| Network | Public bandwidth/EIP, Internet traffic, NAT, load balancer, cross-AZ/region if applicable |
| Operations | CloudMonitor/logging, backups, security, agents, licenses |
| Availability | Multiple replicas/AZs, redundancy, staging, capacity buffers |
| Migration | Downtime, testing, images, architecture changes, data transfer |

### 13.1. Pay-as-you-go, Subscription, and Spot

- **Pay-as-you-go:** flexible, suitable for experiments or variable loads, but monitor running hours and disk/network charges.
- **Subscription:** suitable for steady workloads over a committed term with purchasing plans; check billing constraints, resize rules, and refund policies if any.
- **Spot:** economical for batch jobs, CI, or workers tolerant of reclamation. **Do not place a critical single component on Spot** without retry/checkpoint/recovery mechanisms.

Prices and policies vary by region, AZ, type, and time. Do not rely on outdated unit prices for production decisions; use the **ECS Pricing Calculator** and the actual account purchase page.

### 13.2. Cost-per-Work-Unit Rule

One way to compare batch workloads:

\[
CostPerJob = \frac{InstanceCostDuringTest + RelatedCosts}{CompletedJobs}
\]

Or for web/APIs:

\[
CostPerMillionRequests = \frac{TotalCostInPeriod}{SuccessfulRequests/1{,}000{,}000}
\]

At the same time, ensure **latency and error rate SLOs** are met. A cheaper hourly instance can cost more per completed task if lower performance leads to longer runs, timeouts, or needing more replicas.

### 13.3. Redundancy and Administrative Permissions

One large ECS may be cheaper than two smaller ECS instances in some scenarios, yet single-point-of-failure and downtime risks may be unacceptable. Compare total cost including **ALB, two AZs, backups, Auto Scaling**, and operational overhead.

For applications needing OSS/RDS access, configure supported RAM roles/credentials, tight SGs, backups, and monitoring. Choosing a good instance family does not substitute for protecting the root account, VPC network, or secrets management.

## 14. Process for Selecting and Testing an Instance Type

### Step 1 — Write Acceptance Criteria

Document workload, concurrency, peak RPS/job throughput, p95 latency, peak CPU/memory, disk/network, startup time, RTO/RPO if applicable, SLA, and budget.

### Step 2 — Shortlist by Family

For a Java API, for example: compare an x86 **g** type, a **c** type if CPU-bound, and an **r** type if data proves memory-bound. To evaluate Arm64, add **g8y/c8y/r8y** compatible with software versions.

### Step 3 — Check Provisioning Conditions

- Are the instance types sold in the target region and AZ?
- Are quotas/capacity sufficient for production and HA?
- Are the OS image, boot mode, drivers, and architecture compatible?
- Are ENIs, disks, baseline network/storage, and security features sufficient?
- Is there an upgrade path for changing instance types or scaling out as load grows?

### Step 4 — Build an Isolated Benchmark Environment

Use equivalent images, code versions, JVM flags, disk types, and network topologies. Change only the variables under comparison; when switching x86 to Arm, explicitly record the matching binaries and JDK/OS builds.

For APIs, test multiple RPS levels; for batch, run identical input data; for caches, test both read and write loads; for databases, compare query latency, IOPS, and buffer hit rates.

### Step 5 — Record Enough Metrics to Conclude

| Result Area | What to Measure |
| --- | --- |
| Throughput | Successful RPS or completed jobs/hour |
| Latency | p50, p95, p99 |
| CPU | Average/peak, run queue, throttling |
| RAM | RSS, heap, GC, swap, OOM |
| I/O and network | Disk latency, IOPS, throughput, PPS, retransmits |
| Cost | Instance + disk/network, cost per request/job |
| Stability | 30–60 minutes steady state or workload-appropriate window; repeat as needed |

If three candidates all meet the p95 target, pick the one with reasonable **cost per unit of capacity** and operability; do not blindly choose the lowest CPU utilization. If a cheap option exhibits big p99 spikes, investigate the root cause before deciding.

### Step 6 — Choose Size and Scaling Plan

Define scale-up/scale-down thresholds for CPU/RAM/latency changes. Stateless apps should consider **scale-out** via ALB + Auto Scaling. Stateful apps or per-core licensed software may prefer **scale-up**, factoring in downtime and HA.

### Step 7 — Monitor After Deployment

Set up CloudMonitor/APM dashboards and alerts for application logs, CPU/RAM, I/O, network, p95 latency, and cost. After a few weeks or the first peak event, compare benchmarks against live metrics and adjust.

## 15. Changing Instance Type and Migrating Architecture Safely

Changing instance types may require **stop/restart** or be constrained by billing/type rules. Types can transition according to Alibaba Cloud's **compatibility matrix**. Some cross-generation or cross-architecture changes are not supported directly and require launching a new ECS.

Recommended procedure:

1. Verify backups/snapshots and rollback plan.
2. Review the instance type change matrix, stop/restart requirements, and pricing.
3. Verify target capacity in the AZ; prepare an alternate zone if the new type is out of stock.
4. Check image, disk drivers, boot mode, and CPU architecture, especially when moving to Arm.
5. If incompatible, provision a new ECS from an architecture-matched image and deploy code/data via pipeline.
6. Run health checks, smoke tests, benchmarks, and check logs and metrics.
7. Shift traffic gradually via ALB/NLB or an appropriate orchestrator.
8. Monitor errors/latency and roll back if agreed thresholds are breached.
9. Clean up old resources after the observation window ends to avoid paying twice.

**Do not assume an x86-64 snapshot/image can boot as-is on an Arm64 ECS.** Architecture-matched images and binaries are required; data can be migrated through separate storage mechanisms.

### 15.1. Scale-up vs. Scale-out

| Strategy | Benefits | Limitations |
| --- | --- | --- |
| **Scale-up** (increase one ECS size) | Easy to apply for hard-to-distribute workloads | Size ceiling, may require stopping, single point of failure |
| **Scale-out** (add replicas) | Supports HA, multi-AZ load distribution | Requires stateless apps/data partitioning, LB, and operational overhead |
| **Change family** | Rebalances CPU/RAM ratio | Requires benchmarking; may alter billing and compatibility |
| **Change architecture** | Can improve cost/performance | Must rebuild/test images, native dependencies, and rollback |

When expanding from ECS to ACK/containers/serverless, CPU/RAM sizing principles and architecture checks still apply to nodes, container images, workers, and backends.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Choosing c because the API gets many requests | DB/RAM bottlenecks remain | Measure bottleneck, RPS, and p95 latency first |
| Choosing r when there is only a memory leak | RAM keeps growing until OOM | Profile/capture heap dumps per procedure and fix the leak |
| Using t-series for continuous 90% CPU | Credits exhaust, throttling or extra fees | Check baseline/credits and switch to a suitable family |
| Equating vCPUs with physical cores | Misjudges CPU power | Check CPU model, SMT, and benchmark |
| Confusing GB and GiB | Under-provisioned memory | Standardize units |
| Moving to Arm with x86 images/binaries | Fails to start or native libraries crash | Build Arm64/multi-arch images and test dependencies |
| Buying fast ESSDs on low-I/O ECS | Fails to reach target IOPS | Check both disk-level and instance-level limits |
| Treating network burst as sustained throughput | Breaks SLOs once burst expires | Size on baseline and measure long peaks |
| Looking only at average CPU | Misses p99 latency or spikes | Use percentile metrics and load tests |
| Picking a type solely for low hourly price | High cost/job, many retries | Compare cost per successful request/job |
| Skipping AZ inventory checks | Unable to launch enough replicas when scaling | Check region/AZ, quotas, and fallback types |
| Resizing production without rollback | Downtime and compatibility failures | Have images/backups, canary, and traffic-shift procedures |

## 17. Practice Exercise: Selecting ECS for a Spring Boot Application

### 17.1. Problem Statement

A team is deploying a Spring Boot REST API connecting to ApsaraDB RDS and OSS. Expected requirements:

- 1,200 requests/second at peak, target p95 latency under 250 ms.
- Tested on a 4 vCPU/16 GiB ECS: peak CPU 78%, peak RSS memory 11 GiB.
- The application stores no sessions in local memory; multiple replicas can run.
- Each replica must be placed in an appropriate AZ; target is to keep operating if one instance fails.
- One native image-compression library currently has only x86-64 binaries.
- Budget is a priority, but SLOs and HA must not be compromised.

### 17.2. Part A — Choose Family and Architecture

1. Explain why the **g family** is a solid starting candidate for a JVM API.
2. When would the **c family** be worth testing? When would the **r family** be worth testing?
3. Given the native dependency only exists for x86-64, should you immediately pick **g8y Arm64**? State the conditions required to evaluate it.
4. Why should a continuously high-CPU workload not be moved to **t-series** just to save money?

**Hint:** Based on current measurements, x86-64 g family is an easy starting candidate. The c family fits if lower RAM remains safe and CPU dominates. The r family may overprovision RAM if peak is only 11 GiB. Arm64 should only be evaluated once the native library has an Arm64 build and passes functional/performance tests.

### 17.3. Part B — Calculate CPU and RAM Headroom

Assuming current CPU is 4 vCPUs at 78%, expected request volume grows 25%, and target CPU is 65%:

\[
vCPU_{candidate}=\left\lceil\frac{4\times0.78\times1.25}{0.65}\right\rceil
=\lceil6\rceil=6
\]

This is an estimate of **total CPU capacity** assuming constant work per request. It does not mean you must buy a single 6-vCPU ECS: select an actual size and consider scale-out.

Peak RSS is 11 GiB, assuming 25% headroom:

\[
RAM_{candidate}\ge 11\times1.25=13.75\ \text{GiB}
\]

A 16 GiB instance appears sufficient on paper if measurements and data hold. However, if it must survive losing one replica, calculate the total load the remaining replica receives after failover. Test directly by removing one ECS from the ALB.

### 17.4. Part C — Propose Topology

~~~mermaid
flowchart TD
    Users["Clients"] --> ALB["ALB HTTPS / health check"]
    ALB --> A["ECS API AZ-A"]
    ALB --> B["ECS API AZ-B"]
    A --> DB["ApsaraDB RDS"]
    B --> DB
    A --> OSS["OSS"]
    B --> OSS
~~~

**Submission requirements:**

- A candidate table of at least three configurations across g/c/r or g x86 vs. g Arm.
- A benchmark table on identical input data recording CPU, RAM, RPS, latency, errors, and cost per million requests.
- A VPC/vSwitch/SG/ALB diagram showing how backend RDS/OSS access is properly authorized.
- A dual-AZ plan and failure test when one ECS goes down.
- A final family/architecture recommendation with evidence, risks, and rollback steps.

Do not create billable resources without authorization; if no sandbox is available, complete via simulation/assumptions and clearly state that results are not empirically measured.

## 18. Quick Decision Matrix

| Observed Condition | Preferred Candidate |
| --- | --- |
| CPU-bound, low RAM per vCPU | **c** |
| Balanced CPU/RAM, web/API/JVM | **g** |
| In-memory, very large heap/cache | **r** |
| Cost-sensitive, dev/test, tolerates performance variance | **u/e**, check SLA and type |
| Low baseline CPU, short bursts | **t**, check CPU credits |
| Single-thread latency/frequency critical | **hf** if workload proves benefit |
| Needs local SSD, specialized throughput | **i/d** per storage and data lifecycle needs |
| Optimized GPU/ML workloads | **GPU family**, verify GPU model and framework |
| Code and dependencies already support Arm64 | Compare **g8y/c8y/r8y** vs. x86 via benchmarks |
| Proprietary binary/JNI supports x86-64 only | Use compatible x86 family until an Arm64 build exists |

**The decision path should be:** characterize load → classify bottleneck → choose compatible family and architecture → choose vCPU/RAM → verify network/disk and AZ/quotas → benchmark → estimate cost → deploy with monitoring and a recovery path.

## 19. Official References

The following Alibaba Cloud documents provide details on families, naming, architectures, and limits to verify during deployment:

1. [Instance families – ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-families/) — instance groups, CPU/RAM ratios, and suffix conventions.
2. [Instance type categorization and naming](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-specification-naming-and-classification) — how to read `ecs.family.size`.
3. [Instance family overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-instance-families) — catalog by CPU and features.
4. [General-purpose instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/general-purpose-instance-families) — g series, specific specs.
5. [Compute-optimized instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/compute-optimized-instance-families) — c series.
6. [Memory-optimized instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/memory-optimized-instance-families-1) — r series.
7. [ECS instance type selection](https://www.alibabacloud.com/help/en/ecs/user-guide/best-practices-for-instance-type-selection) — how to select by workload.
8. [Migrate x86 applications to YiTian ECS instances](https://www.alibabacloud.com/help/en/ecs/user-guide/summary-of-the-migration) — Arm64 and application migration conditions.
9. [Overview of burstable instances](https://www.alibabacloud.com/help/en/ecs/user-guide/burst-performance-instance-overview) — CPU credits for t5/t6.
10. [CPU Options for ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/specify-and-view-cpu-options) — adjusting CPU cores/threads.
11. [ECS instance network and storage bandwidth](https://www.alibabacloud.com/help/en/ecs/user-guide/network-and-storage-bandwidth-configuration-of-an-ecs-instance) — network/storage trade-off on supported types.
12. [ECS storage I/O performance](https://www.alibabacloud.com/help/en/ecs/user-guide/storage-i-or-o-performance) and [Network bandwidth](https://www.alibabacloud.com/help/en/ecs/user-guide/network-bandwidth/) — baseline/burst and limits.
13. [Instance type change compatibility](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-families-that-support-instance-type-changes) — when scaling up or changing generations.

**Operational note:** Family names, specifications, prices, images, and available instance stock depend on region/AZ and are subject to change. Example configurations in this lesson are starting points for practice, not substitutes for current product documentation or benchmark results on the real application.
