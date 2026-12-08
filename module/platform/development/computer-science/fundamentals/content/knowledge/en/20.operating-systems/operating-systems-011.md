# Resource Limits, Memory Exhaustion, Storage Exhaustion, and Failure Modes

An online learning platform runs smoothly with 100 learners, yet suddenly slows down or stops serving when 10,000 learners submit assignments simultaneously. Logs may show `MemoryError`, `OSError: [Errno 28] No space left on device`, `Too many open files`, or `Connection refused`. A container gets terminated for exceeding its RAM limit even while the host still has free memory; a process fails to spawn another thread even while CPU is idle; a write reports success, yet after power loss the data is missing.

Together these phenomena teach a vital lesson: **system resources are finite, limits exist at multiple scopes, and an operation can fail at any boundary**. Sound design is not merely "optimizing to use fewer resources," but **identifying limits, measuring usage, preserving data upon failure, and recovering in a controlled way**.

This lesson belongs to the **Operating Systems** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Following the module's orientation, learners build a computer science foundation through computational thinking, information representation, logic, algorithms, data structures, and complexity, while connecting them to how programs operate on operating systems, networks, databases, and real-world problems. We use **Python 3.10+**, operating-system terminology, and **Linux** command examples for explanation; differing traits on Windows/macOS, containers, and distributed environments are noted separately.

**Scope:** this lesson provides foundational concepts, illustrative code, and diagnostic procedures. Configuration values, numbers, and incident scenarios are **hypothetical examples**, not measurements taken on the learner's machine. Do not run experiments that intentionally fill RAM/disk or spawn unbounded processes on shared machines.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **resource**, **current usage**, **limit**, **quota**, **allocation capability**, **resource pressure**, and **exhaustion failure**.
2. Identify limit scopes: **a single call, process/thread, user, cgroup/container, filesystem, host, service, or distributed system**.
3. Explain differences between **allocation failure**, **OOM kill**, **rising RSS**, **swap/thrashing**, **virtual address space exhaustion**, and **exceeding a container memory limit**.
4. Distinguish **out of bytes on filesystem**, **out of inodes**, **quota**, **read-only filesystem**, **file too large**, **out of FDs**, and **device I/O errors**.
5. Recognize failures caused by **process/thread counts**, **CPU quota**, **connection pools**, **network ports**, **socket buffers**, **I/O bandwidth**, or **overloaded queues**.
6. Understand **partial failure**, **delayed error reporting**, **timeouts not proving an operation never completed**, and **duplicate side effects from retries**.
7. Design handling around **bounded resources**, **backpressure**, **deadlines**, **idempotency**, **cleanup**, and **atomicity within guaranteed boundaries**.
8. Properly apply metrics such as `RSS`, `MemAvailable`, `memory.current`, `memory.events`, `df`, `df -i`, `ulimit`, FD counts, task counts, and latency.
9. Write Python code that streams reads/writes, bounds concurrency, and handles resource errors without silently losing data.
10. Build a diagnostic **runbook** and safe failure tests, distinguishing temporary workarounds from root-cause fixes.

## 2. What Is a Resource and Where Are Limits Enforced?

A **resource** is anything a program needs to do work: CPU time, RAM pages, virtual address regions, storage space, inodes, file descriptors, sockets, DB connections, bandwidth, threads, processes, buffers, or wait time. They generally have a **finite capacity or threshold**, though not every threshold is measured in bytes of RAM.

### 2.1. Four Easily Confused Concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Capacity** | What maximum can the system provide under given conditions? | Disk size, CPU core count, DB throughput capacity |
| **Usage** | How much is currently used or accounted/charged? | Process RSS, cgroup `memory.current` |
| **Limit/quota** | How much does policy allow at maximum? | 512 MiB memory limit, FD soft limit |
| **Pressure/contention** | Does scarcity force the system to wait, reclaim, or contend? | CPU throttling, memory PSI, I/O wait |

**Usage below limit** does not guarantee a new allocation succeeds: the request may be too large, resources may be fragmented, another quota may apply, or system state may change before execution. Conversely, **high usage** does not automatically indicate an error if it represents reclaimable cache or intentional workload sizing.

### 2.2. Limit Scopes

```mermaid
flowchart TB
    HOST["Host: CPU, RAM, devices, filesystems"] --> USER["User / group / policy"]
    HOST --> CG["Cgroup / container / VM budget"]
    USER --> PROC["Process / service"]
    CG --> PROC
    PROC --> TH["Threads, handles, mappings"]
    PROC --> TASK["Requests, jobs, queues, buffers"]
    HOST --> DB["DB / network / remote resources"]
    TASK --> DB
```

For example, a single assignment-submission request can simultaneously hit:

- Container memory limit.
- Process file-descriptor limit.
- Maximum 20-connection DB pool.
- Maximum 100 concurrent requests.
- Free space of the temporary-file partition.
- Rate limit from an external notification service.

When a request fails, you must identify the **exact limit reached**, rather than looking solely at host resources.

### 2.3. Hard Limits and Throttling

| Type | Common behavior | Example |
| --- | --- | --- |
| **Hard limit** | Further allocation is rejected, call errors, or workload is terminated | FD limit, cgroup `memory.max` |
| **Soft/administrative limit** | Can be raised within policy or with suitable privileges | POSIX `RLIMIT_NOFILE` soft/hard |
| **Throttling** | Processing speed is curbed without necessarily returning an error | CPU quota, I/O rate limit |
| **Backpressure** | Producer must wait or be rejected when consumer cannot keep up | Bounded queue |
| **Best-effort capacity** | No fixed resource guarantee; depends on overall load | Shared host CPU |

Never assume each limit has only one symptom. Exceeding `memory.high` on cgroup v2 can increase reclaim/throttling, whereas hitting `memory.max` can trigger OOM if insufficient memory can be reclaimed.

## 3. Classifying Failure Modes

A **resource failure** does not necessarily mean "the program crashed." It can be:

1. **Failure on allocation request:** creating a socket or calling `malloc` is refused.
2. **Slowness or stalls under pressure:** long queues, heavy swapping, CPU throttling.
3. **Failure mid-I/O:** partial write followed by `ENOSPC`, or connection reset.
4. **Delayed error reporting:** buffered writes succeed yet fail during `flush`/`fsync`/`close`.
5. **External termination:** kernel/cgroup OOM kill, supervisor stopping due to deadline.
6. **Corrupted or missing data while still running:** retries causing duplicates, events silently dropped.
7. **Cascading degradation:** one slow dependency exhausts threads, FDs, and queues across the whole system.

### 3.1. Appropriate Responses Depend on Failure Type

| Type | Example | Handling direction |
| --- | --- | --- |
| Conditionally retryable later | Temporary service quota; transient connection drop | Backoff, deadline, idempotency checks |
| Misconfiguration/permission error | `EACCES`, missing write permission | Fix config/permissions; do not retry forever |
| Persistent resource exhaustion | Disk quota full, unbounded backlog growth | Clean/shed load/provision valid capacity |
| Invalid content | Malformed file, oversized input | Reject input per contract |
| Unknown outcome | Timeout after submitting transaction | Query state or retry using idempotency key |
| Abrupt termination | Container OOM kill | Recover from durable state, analyze peak and limits |

**Never catch every exception and proceed as if the operation succeeded.** A running system that silently drops student submissions is often more dangerous than an explicit failure.

## 4. Principle: One Request Can Consume Many Resources

Suppose an API receives a 50 MiB file and processes it:

```text
Read full request body into RAM
    -> decode / parse data
    -> allocate intermediate objects
    -> copy into queue
    -> write temp file
    -> call DB
    -> send notification
```

With N concurrent requests, counting just **one B-byte buffer per request**, the budget already approaches:

\[
M_{\text{payload}} \approx N \times B.
\]

**Hypothetical** example with N = 100, B = 50 MiB:

\[
M_{\text{payload}} \approx 5{,}000\ \text{MiB}.
\]

That is only the baseline buffer in this model. There may also be parsing copies, runtime objects, thread stacks, TLS buffers, kernel socket buffers, and page cache. **Concurrent request count** can drive RAM consumption just as strongly as single-request size.

### 4.1. Cascading Failures

```mermaid
flowchart LR
    DB["DB slows down"] --> W["Workers wait"]
    W --> Q["Queue builds backlog"]
    Q --> M["RAM rises"]
    M --> O["OOM / restart"]
    O --> RET["Clients retry"]
    RET --> Q
```

What begins as a **slow DB** can end as a **memory OOM**. Raising the memory limit without fixing backpressure or the slow DB can cause the incident to recur at larger scale.

## 5. Memory: Distinguish Allocation, Virtual Address Space, and Resident RAM

Programs see a **virtual address space**, while the operating system allocates and manages physical pages; language runtimes also maintain their own allocators. Consequently, "out of memory" can manifest across multiple layers.

### 5.1. Key Metrics

| Term | Meaning | Do not infer |
| --- | --- | --- |
| **VMS/VSZ** | Size of process virtual address space per measurement API | Not bytes of physical RAM used |
| **RSS** | Process pages currently resident in RAM, potentially including shared pages | Not private memory of this process alone |
| **USS** | Private resident portion of a process per measurement | Not automatically total cgroup usage |
| **PSS** | Proportional share of shared pages across processes | Not Python heap object count |
| **Heap used** | Runtime object memory per profiler measurement | Does not cover all native allocations |
| **Commit/committed** | Virtual memory resources committed per OS policy | Not necessarily resident |
| **Swap used** | Pages managed via swap mechanism per measurement | Does not equal RSS |
| **Peak memory** | Recorded maximum of a specific metric | Not current usage |

Two processes mapping the same 100 MiB shared library can both count those pages in their RSS. Therefore, **summing RSS across multiple workers can double-count shared pages**, so raw RSS sums cannot serve as an exact measure of private RAM.

### 5.2. Allocation Does Not Immediately Equal Resident RAM

A runtime can reserve address regions without touching every page yet. Only when the program accesses them do page faults and paging mechanisms make pages resident. Conversely, the OS can swap pages out or reclaim cache.

A 2 GiB mapping with 80 MiB RSS **is not automatically a bug**; check mapping type, access patterns, and commit policies.

### 5.3. Application Memory Is More Than Just the Heap

```text
Process memory
├── Runtime-managed objects
├── Native malloc / direct buffers
├── Thread stacks
├── Mapped code and shared libraries
├── Memory-mapped files
└── Allocator pools/caches and metadata

Cgroup / host may also account for
├── Other processes
├── Charged file page cache
└── Portion of kernel memory per accounting
```

For example, Python's `tracemalloc` can stay flat while RSS rises due to native libraries or `mmap`; do not conclude "the profiler is broken" or "it's definitely a leak" from a single pair of charts.

## 6. Out of Memory Inside a Program: Allocation Failure

When requesting new memory, the language or OS allocator may fail to satisfy the request based on **limits, policies, and current state**.

In Python, many failed allocations raise `MemoryError`. In C, `malloc` normally returns a null pointer when unable to allocate per contract; in C++ `new` can throw `std::bad_alloc`. However, these errors **are not guaranteed to be delivered before every form of RAM exhaustion**.

### 6.1. Why Shouldn't You Think "Just Catch `MemoryError`"?

1. The **kernel may terminate the process** via the OOM killer without raising a catchable Python exception.
2. When nearly out of memory, even **creating logs, exception objects, or recovery buffers** can fail.
3. The operation may have **partially mutated state** before the final allocation failed.
4. Native extensions or other runtimes may fail differently than `MemoryError`.
5. On some systems, allocation succeeds upfront, yet physical backing cannot be supplied later on access.

**Preventive design via input limits and concurrency caps matters far more than catching exceptions at the last second.**

### 6.2. Example of Bounded Allocation

```python
def make_buffer(size: int, *, max_size: int = 8 * 1024 * 1024) -> bytearray:
    if not 0 <= size <= max_size:
        raise ValueError("Size outside allowed limit")
    return bytearray(size)


buffer = make_buffer(1024)
assert len(buffer) == 1024

try:
    make_buffer(20 * 1024 * 1024)
except ValueError:
    pass
else:
    raise AssertionError("Must reject oversized input")
```

This snippet enforces a **business limit before allocating**; it does not promise `bytearray` succeeds in all conditions even for valid sizes. A real system must also bound aggregate memory **across all concurrent requests**.

### 6.3. Do Not Try to Trigger OOM by Allocating Unboundedly

Never run a loop like:

```python
# DO NOT RUN:
# while True:
#     chunks.append(bytearray(100_000_000))
```

Doing so can hang the machine, kill the container, or disrupt others. To test error paths, **simulate an allocator returning failure** or use an **isolated test environment** with explicit limits.

## 7. Linux Overcommit, Page Faults, and the OOM Killer

Linux can accept certain virtual-memory requests under an **overcommit policy**: asking for virtual address space or commit does not always allocate full physical pages immediately.

### 7.1. Possible Execution Chain

```text
Application requests virtual memory
        |
        v
Kernel/runtime may permit mapping
        |
        v
Application writes to pages for the first time
        |
        v
OS needs physical pages / reclaim / swap
        |
        +-- Resources available -> proceed
        |
        +-- Cannot satisfy -> allocation error / OOM handling
```

Not every failure travels the same path. A successful `mmap` does not prove **every byte will succeed on touch** across every configuration.

### 7.2. What Does the OOM Killer Do?

When the system or a bounded scope cannot reclaim sufficient resources, the kernel can choose to terminate one or more processes per **OOM policy**. On Linux, victim selection depends on OOM scope, scores, kernel policy, and settings such as `oom_score_adj`. Never treat a single score as a deterministic guarantee of which process dies.

**OOM kill differs from `MemoryError`:** a killed process cannot log an application error, invoke `finally`, or run normal shutdown hooks.

### 7.3. Host OOM vs Container OOM

A container limited to 512 MiB can be OOM-killed upon crossing that limit even while the host still has gigabytes of free RAM. Conversely, the host can experience pressure from aggregate load or processes outside the container.

When reviewing logs, identify **which cgroup experienced OOM, which process was killed, when, and under what workload**.

### 7.4. When Do Allocations Fail Early?

Under strict commit accounting or address-space limits, allocation calls can fail **before pages are ever touched**. There is no universal rule that "Linux always overcommits" or "if `malloc` succeeds you can definitely touch every page."

## 8. Cgroup v2 and Container RAM Limits

On Linux using cgroup v2, the OS accounts memory per task group. Important files/metrics to distinguish:

| File/metric | Role |
| --- | --- |
| `memory.current` | Memory currently charged to the cgroup and its descendants per kernel accounting |
| `memory.max` | Hard limit; can be `max` when unlimited |
| `memory.high` | Throttling/reclaim threshold; exceeding it does not automatically trigger OOM |
| `memory.peak` | Peak usage recorded within accounting scope |
| `memory.stat` | Breakdown such as anonymous, file, kernel, and kernel-defined counters |
| `memory.events` | Event counters for thresholds, OOM, or OOM kills per kernel |
| `memory.swap.current` | Swap usage charged to the cgroup where supported |

### 8.1. Reading Information (Read-Only)

```bash
# Applies only when /sys/fs/cgroup is the specific cgroup to inspect.
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

Mount paths and actual cgroup locations depend on the system/container runtime. Never read files from an arbitrary cgroup path and assume they represent your application's limit. In cgroup v1, file names and semantics differ.

### 8.2. Why Doesn't `memory.current` Equal the Main PID's RSS?

A cgroup can account for:

- Memory across multiple processes inside the group.
- Portions of charged file page cache and kernel memory.
- Additional items per kernel accounting.

RSS measures only the resident pages of **one process**, and may include shared pages; the two layers use different accounting. Thus **there is no universal formula saying cgroup usage = sum of RSS**.

### 8.3. "Working Set" in Dashboards Is Not USS

Some container dashboards report a "working set" metric computed as cgroup usage minus **part of inactive file cache**. This estimates less-reclaimable memory per exporter definitions—it is not synonymous with **USS, RSS, or live heap bytes**.

When Docker/Kubernetes charts disagree with `ps`, compare **metric source, scope, units, sampling interval, and calculation method** before calling it an anomaly.

### 8.4. `memory.high` vs `memory.max`

Exceeding `memory.high` can induce **reclaim/throttling**, increasing latency without killing the service. When new demand cannot fit within `memory.max`, the system may trigger **cgroup OOM** per policy.

Observe **latency, pressure, events, and peak**, not merely current usage percentage relative to the hard limit.

## 9. Swap, Reclaim, Page Faults, and Memory Pressure

The OS uses free memory for caches; under demand, some pages can be reclaimed directly, while others require writeback or swapping depending on type and state.

### 9.1. `MemFree` vs `MemAvailable`

On Linux:

- `MemFree` reports completely unused RAM per accounting.
- `MemAvailable` estimates RAM available for new workloads **without heavy swapping**, factoring in reclaimable caches.

Hence **low `MemFree`** does not by itself prove RAM is nearly exhausted. Conversely, rising memory pressure, swap I/O, and latency can signal real scarcity even when caches exist.

### 9.2. Minor vs Major Page Faults

A **page fault** is an event where the CPU asks the kernel to resolve page access state—not automatically a bug:

- **Minor fault:** typically resolved without reading page contents from storage.
- **Major fault:** typically requires storage I/O to load needed data into RAM.

The first touch on newly mapped memory causes normal minor faults. Total faults since process start are insufficient on their own; inspect **fault rate, latency, and fault type**.

### 9.3. Thrashing

**Thrashing** occurs when the system spends excessive time paging/reclaiming relative to useful work. Symptoms include surging swap I/O, major faults, latency, and memory pressure—not merely `swap used > 0`.

### 9.4. Memory PSI on Linux

Many Linux systems expose **Pressure Stall Information**:

```bash
cat /proc/pressure/memory
```

PSI reports the **fraction of time tasks were stalled** due to memory pressure per kernel scope and definitions. It is not a byte count. Depending on cgroup/host setup, per-cgroup PSI files also exist; always use the matching scope when interpreting values.

## 10. Preventing OOM via Bounded Memory Instead of Unbounded Processing

Fundamental safeguards:

1. Cap **size per input/payload**.
2. Cap **concurrent active requests/jobs**.
3. Cap **queued pending events**.
4. Avoid **large intermediate copies** when parsing or transforming data.
5. Use **streaming/chunking** for files and large payloads.
6. Apply **backpressure or rejection** when budget is exhausted.
7. Measure **peak memory under realistic load**, not only averages.

### 10.1. Reading a File in Chunks

```python
from pathlib import Path


def count_bytes(path: Path, *, chunk_size: int = 64 * 1024) -> int:
    if chunk_size <= 0 or chunk_size > 1024 * 1024:
        raise ValueError("chunk_size out of bounds")
    total = 0
    with path.open("rb") as source:
        while True:
            block = source.read(chunk_size)
            if not block:
                break
            total += len(block)
    return total
```

This function buffers only one chunk per iteration instead of an unbounded `source.read()`. Still, **the file can change while being read**, and an increasing byte count alone does not stop an infinite stream from running forever. To bound *total* input allowed, add `max_total_bytes` and a rejection policy.

### 10.2. Streaming Does Not Automatically Solve All Exhaustion

A streaming parser can still accumulate every parsed item in a final list, allocate millions of objects, or push records into an unbounded queue. Inspect the **entire data path**, not just the read API.

### 10.3. Concurrency Budget

If each request uses an average 4 MiB buffer, 20 concurrent requests need roughly 80 MiB for that part alone. Yet **peak usage** can be far higher if payloads vary or create intermediate copies.

Set concurrency limits using **per-request peak and memory headroom**, not averages alone.

## 11. Failure in Python: Do Not Rely on `MemoryError` to Clean Up Everything

This example illustrates **guarding against large inputs**, without attempting to force OOM:

```python
def parse_bounded_lines(
    lines,
    *,
    max_lines: int = 10_000,
    max_line_chars: int = 10_000,
) -> list[str]:
    if max_lines <= 0 or max_line_chars <= 0:
        raise ValueError("Limits must be positive")
    result: list[str] = []
    for raw_line in lines:
        if len(result) >= max_lines:
            raise ValueError("Too many lines")
        if len(raw_line) > max_line_chars:
            raise ValueError("Line exceeds limit")
        result.append(raw_line.rstrip("\n"))
    return result


assert parse_bounded_lines(["A\n", "B\n"]) == ["A", "B"]
```

Two-dimensional bounds do not strictly cap exact RAM bytes: Python objects carry overhead, strings vary in internal representation, and the input iterable might already be loaded in memory. Still, they eliminate an entire class of unbounded-input risks.

### 11.1. `finally` Helps Yet Cannot Shield Against Kill

```python
def using_resource(resource) -> None:
    try:
        resource.perform()
    finally:
        resource.close()
```

`finally` handles cleanup when **Python control flow unwinds through normal exceptions**. Under **OS `kill -9`/OOM kill**, the process gets no chance to run `finally`. Critical data needing crash recovery requires appropriate **durable state/transactions**, not just in-memory cleanup.

### 11.2. Recovering After Partial State Mutation

If a program appends to a list, writes a file, and then fails allocating a final buffer, catching `MemoryError` does not guarantee rollback of prior effects. Better design:

- Validate conditions before committing whenever possible.
- Build new output and **swap state at an explicit commit point**.
- Use DB transactions or atomic file replacement where appropriate.
- Persist request IDs so post-crash retries avoid duplication.

## 12. When Is Rising RSS a Leak vs a Cache?

An application-level **memory leak** is memory retained longer than needed or uncollectable despite no longer being useful. High RSS alone does not prove a leak:

- Allocators/runtimes can hold arenas/pools for reuse.
- Page cache or mappings remain resident.
- Application caches may grow intentionally up to a bound.
- Native libraries allocate outside Python's heap tracer.
- Added threads or buffers expand baseline footprint.
- Copy-on-write can materialize private pages as workers mutate data.

### 12.1. Observing Multiple Cycles Under Identical Workload

```text
Example A:
  RSS after successive cycles = 100, 145, 150, 151, 151 MiB
  -> Likely warm-up reaching steady state.

Example B:
  RSS after successive cycles = 100, 150, 200, 250, 300 MiB
  -> Warrants investigating monotonic retention growth.
```

These are hypothetical patterns. Even in B, growth might be **intentional** (e.g., valid dataset growth) rather than a leak. Combine **live objects, cache size, USS/PSS, native allocations, worker counts, and input metrics**.

### 12.2. Peaks Matter More Than Final Readings

A batch job may spike by 1.5 GiB for 200 ms before dropping back to 200 MiB. A dashboard polling every 15 seconds can miss the spike and report "healthy," right while the container gets OOM-killed during the burst.

When sizing memory limits, measure **process/cgroup peaks** at appropriate scope and resolution. Different "peak" metrics (heap peak, peak RSS, cgroup `memory.peak`) are **not interchangeable**.

## 13. Storage Exhaustion: Not Just Running Out of Bytes

Operating systems abstract storage through **filesystems, files, directories, metadata, and namespaces**. File creation or writes can fail for distinct reasons often lumped together as "disk full."

### 13.1. Causes to Distinguish

| Cause | Common symptom | Explanation |
| --- | --- | --- |
| **Filesystem out of blocks/bytes** | `ENOSPC`, "No space left on device" | No usable space left per filesystem policy |
| **Out of inodes or metadata** | Can also report `ENOSPC` | No metadata slots left to create new entries/files |
| **User/group/project quota** | `EDQUOT` or quota error | Filesystem as a whole may still have space |
| **Read-only filesystem** | `EROFS` | Writes disallowed, distinct from being out of space |
| **Permission denied** | `EACCES`/`EPERM` | Denied by permissions/policy |
| **File size limit exceeded** | `EFBIG` or OS/API error | Exceeds per-file or policy maximum |
| **I/O error** | `EIO` or similar error | Device/filesystem failure, not necessarily full |
| **Missing path or directory** | `ENOENT` | Wrong namespace/path or unlinked target |

**Errno values depend on OS, API, and failure location.** Not every storage failure surfaces through a single code or identical Python exception type.

### 13.2. Why Can File Creation Fail Even with "Free Space"?

- Inodes/metadata exhausted.
- Per-user/project quota reached.
- Filesystem reserves blocks for system/root use.
- Writing to a **different mount/filesystem** than the one checked.
- Container writable layer, volume, or tmpfs has its own limit.
- Permissions, read-only mount, or security policy.
- Another process consumed remaining space between check and write.

Never take one `df -h /` snapshot as proof that every path on the machine is writable.

## 14. Filesystem Capacity, Inodes, Quotas, and Temp Directories

On Linux/Unix-like systems, **read-only** commands help separate causes:

```bash
# Inspect the filesystem actually backing the target path:
df -h /path/to/target

# Inspect inode usage on that filesystem:
df -i /path/to/target

# Inspect directory tree size per du:
du -sh /path/to/directory
```

Replace placeholder paths with real paths. `du` measures directory tree usage under its rules, not remaining writable space. Commands and visibility into quotas depend on permissions and platform.

### 14.1. Inode Exhaustion Despite Free Bytes

Traditional filesystems can have plenty of free data blocks while running out of inodes needed to create new files. A service generating **millions of tiny files** can fail to create new entries even when `df -h` shows free capacity.

Fixes include bounding temp files, bundling records, deleting genuinely obsolete files, or adjusting filesystem/storage layout. Never randomly delete files without knowing which services own them.

### 14.2. Quotas vs Shared Space

Quotas can apply per **user, group, project, volume, or service policy**. An account hitting `EDQUOT` does not mean the whole disk is full. Expanding the underlying filesystem **may not** automatically raise that account's quota.

### 14.3. `/tmp` Is Not Necessarily on the Same Disk

Temporary directories can live on **tmpfs**, a dedicated volume, or the container's writable layer. Writing large temp files can:

- Hit a tmpfs size limit.
- Increase cgroup memory charges per kernel accounting.
- Trigger OOM or `ENOSPC` depending on scope.

Thus "spilling data from RAM to `/tmp`" does not always avoid memory limits, especially when `/tmp` is memory-backed.

## 15. File Writes Can Fail Mid-Operation or After the Call

Beginners often assume `file.write(data)` or `close()` is an all-or-nothing atomic step. In reality there are multiple layers:

```text
Application / runtime buffer
        |
write / flush
        |
Kernel page cache / filesystem
        |
writeback / journal / device cache
        |
Storage device
```

Calls can merely **copy bytes into buffers**, without guaranteeing device persistence. Low-level `write` can also write **fewer** bytes than requested, or fail after writing part of the data.

### 15.1. A File Can Be Left Half-Written

```text
Before:
  results.json = valid old version

Application opens results.json in truncate/overwrite mode
  -> old file truncated
  -> writes part of new contents
  -> ENOSPC or process crash

After:
  results.json may be truncated or corrupted
```

If this stores student progress, that constitutes **data loss even if the exception was caught**. Use an explicit **commit** pattern instead of truncating in place.

### 15.2. `flush`, `fsync`, and `close` Differ

- **Runtime buffer flush:** pushes runtime-buffered bytes down to the OS per stream contract.
- **`fsync`/equivalent:** requests synchronization of data and relevant metadata to storage per API guarantees.
- **`close`:** releases the file descriptor/handle; may surface delayed write errors.

No single call unconditionally guarantees "survives every hardware fault and power outage." Durability also depends on **filesystem, drive, write caches, and virtualization layers**.

### 15.3. Never Trust Pre-Write "Free Space" Checks Alone

`os.statvfs` or `df` estimates space at the time of measurement, yet:

1. Another process can consume space immediately afterward.
2. Quotas/permissions/metadata can impose tighter restrictions.
3. Compression/encoding/metadata overhead alters actual bytes consumed.
4. Filesystems use delayed allocation, copy-on-write, or reserved blocks not fully visible in simple checks.

This is a **TOCTOU** (*time-of-check to time-of-use*) flaw. **Pre-checks never replace error handling on the actual write.**

## 16. Safer File Replacement via Temporary Files

For small config/state files, a common pattern is **writing to a temp file in the same directory, flushing/`fsync`ing the temp file, and replacing the target path via rename/replace** on the same filesystem.

```python
import os
import tempfile
from pathlib import Path


def replace_file_safely(target: Path, data: bytes) -> None:
    """Illustrates writing a full new file then replacing the target name.

    Assumes target parent directory exists; requires write permissions and a
    filesystem supporting appropriate replace semantics. Not a multi-file transaction.
    """
    parent = target.parent
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        dir=parent,
    )
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, target)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)
```

### 16.1. How It Works

1. The existing file is not truncated when opening the temp file.
2. If writing the temp file fails **before `replace`**, the previous file normally stays intact.
3. `os.replace` swaps the target path to the complete file per OS/filesystem rename semantics.
4. `finally` removes leftover temp files on error paths **when Python gets to execute**.

**Important limitations:**

- The temp file requires sufficient **additional space** to coexist alongside the old copy before replacement.
- **Atomic visibility** of replace does not equal **power-loss durability**.
- On many POSIX filesystems, increasing confidence in **name persistence after rename** also requires `fsync` on the **parent directory** where supported.
- On Windows, open handles and file-sharing rules can block replacement.
- Permissions/ownership/metadata may differ if not preserved; do not treat this snippet as a complete universal config writer.
- If `os.replace` succeeds and a subsequent verification step fails, you cannot assume the old version remains active.
- Never run this directly against untrusted user-controlled paths vulnerable to symlink races; secure directory permissions and anti-race checks are required.

### 16.2. About `fsync` on the Parent Directory

On certain POSIX filesystems, after `os.replace` succeeds, code may open the parent directory and call `fsync` on the directory descriptor to request persisting the directory-entry update. Exact behavior and guarantees **vary across OSes, filesystems, and storage backends**. When strict durability is required, write **platform-specific specs and crash/recovery tests**.

### 16.3. Multi-GB Files Need Streaming Instead of Holding All `data`

The helper above takes `bytes` already in RAM. For large uploads, **stream chunks into the temp file**, validate size quotas and checksums per contract, then commit via replace/transaction as appropriate.

## 17. File Descriptors and Handles Can Also Be Exhausted

Every open file, socket, pipe, or similar resource typically consumes a **file descriptor (FD)** on Unix-like systems, or a **handle** on Windows. Quantities are bounded per process, system, or policy.

### 17.1. Two Common Unix-Like Errors

| Errno | Typical meaning |
| --- | --- |
| **`EMFILE`** | Process has reached its own open-FD limit |
| **`ENFILE`** | System-wide open-file table limit/capacity reached per OS |

Having plenty of free RAM **does not help** open more FDs once `RLIMIT_NOFILE` is hit. An application can hit `EMFILE` even with empty disks.

### 17.2. Example of an FD Leak

```python
# Never leave files open after each request:
#
# open_files = []
# def on_request(path):
#     f = open(path, "rb")
#     open_files.append(f)
#     return f.read()
#
# Keeping file objects in the list keeps FDs open.
```

Instead:

```python
from pathlib import Path


def read_small_file(path: Path, *, max_size: int = 1024 * 1024) -> bytes:
    if max_size <= 0:
        raise ValueError("max_size must be positive")
    with path.open("rb") as source:
        data = source.read(max_size + 1)
    if len(data) > max_size:
        raise ValueError("File exceeds limit")
    return data
```

`with` closes the file via its context manager even on normal read exceptions. **Bounded reading** avoids pulling arbitrary-sized files into RAM, though read size alone does not prove static disk size if the file changes concurrently or represents a special device.

### 17.3. Observing FD Limits (Linux/POSIX)

```bash
# Soft limit of current shell; exact syntax depends on shell:
ulimit -n

# Resource limits of the inspected process:
cat /proc/self/limits

# Open FDs of the command process itself:
ls -l /proc/self/fd
```

**Caution:** `/proc/self` inside a child shell command refers to the command process executing that lookup, **not the target application**. Inspect `/proc/<PID>/fd` and `/proc/<PID>/limits` for the real PID when permitted.

### 17.4. Raising Limits Does Not Fix Leaks

If an app opens 1,000 sockets per minute without closing them, bumping the limit from 1,024 to 100,000 only **delays the outage**. Audit lifecycles, connection pools, timeout/error paths, and cleanup.

## 18. Process Counts, Thread Counts, and Stack Resources

The OS allocates control structures for each task along with stacks, scheduler state, address spaces, or process tables. Creating processes/threads is therefore **not free**.

### 18.1. Related Limits

- Per-user/policy task limits (`RLIMIT_NPROC` on supporting POSIX systems, with account/privilege specifics).
- PID/task-group limits via **cgroup pids** (`pids.max` on Linux v2).
- Virtual address space and memory allocated for stacks.
- Runtime, library, or OS implementation limits.

When exceeded, thread/process creation can fail with `EAGAIN` or an equivalent API error; memory exhaustion can also cause task creation to fail.

### 18.2. Each Thread Has Its Own Stack

Suppose a process has 1,000 threads. Even while sleeping, the system manages a stack and runtime metadata for each thread. **Reserved stack size does not mean all stack pages are resident**, yet excessive thread counts increase overhead and virtual/RAM pressure.

### 18.3. Use Pools Instead of "Unbounded Thread Per Request"

```python
from concurrent.futures import ThreadPoolExecutor


def normalize(lesson_id: str) -> str:
    return lesson_id.strip().lower()


items = [" CS-01 ", " LOGIC-01 ", " DB-01 "]

with ThreadPoolExecutor(max_workers=4) as pool:
    result = list(pool.map(normalize, items))

assert result == ["cs-01", "logic-01", "db-01"]
```

A pool bounds **active worker threads**, yet does not automatically cap **submitted tasks or buffered input data in memory**. Some executors use internal queues that are unbounded relative to programmer expectations; bound the **backlog** too.

### 18.4. CPU Count Does Not Reveal CPU Quota

`os.cpu_count()` can report logical CPUs visible in the environment, which need not match the CPU quota granted to a container. Never scale workers blindly off host CPU count while ignoring **affinity, cgroup CPU quotas, and workload profile**.

## 19. CPU Can Be Throttled Without Raising Any Exception

When CPUs are busy or a cgroup consumes its time budget for a period, tasks may have to **wait to be scheduled**. This manifests as **performance degradation**, without necessarily raising `OSError`.

### 19.1. Three Easily Confused Causes of Slowness

| Symptom | Nature | Metrics to check |
| --- | --- | --- |
| **CPU-bound** | Executing real computation | CPU time, profiling |
| **CPU throttling** | Ready to run yet curbed by quota policy | Cgroup `cpu.stat`, throttled time |
| **Waiting/blocked** | Waiting on I/O, mutexes, DB, network, or timers | Thread states, tracing, latency, queues |

A request taking 10 seconds while burning only 50 ms of CPU likely spent its time **waiting on a DB** or lock. Adding CPU cores rarely helps.

### 19.2. CPU Quota vs Priority

- **Quota** bounds total CPU time over an interval per policy.
- **Priority/weight** shapes contention share or CPU distribution.
- **Affinity** pins tasks to specific CPUs.

These are distinct mechanisms. A high-priority service with a tight hard quota still gets throttled once its time budget is spent.

### 19.3. Reading Cgroup CPU Metrics (Read-Only)

```bash
# Meaningful only inside the specific cgroup v2 path being monitored:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
```

Field names and meanings can vary across kernel versions. **Never compare raw host %CPU directly against container quotas without normalizing units and scope.**

## 20. I/O Can Bottleneck Even with Ample Free Space

An SSD with 500 GiB free can still saturate **IOPS/bandwidth**; a machine with free RAM can stall under **excessive concurrent `fsync` calls** or high device latency.

### 20.1. Capacity, Throughput, and Latency Are Distinct Metrics

| Quantity | Question |
| --- | --- |
| **Capacity** | How many more bytes/files can be stored? |
| **IOPS** | How many I/O operations execute per second? |
| **Throughput** | How many bytes transfer per second? |
| **Latency** | How long does a single I/O operation take? |
| **Queue depth** | How many I/O requests are queued/in flight? |
| **Error rate** | How many operations fail? |

Reading millions of tiny files behaves completely differently from sequentially reading one large file of identical total bytes. A DB can likewise bottleneck on **lock contention, transactions, or query plans** well before hitting physical device limits.

### 20.2. "I/O Wait" Alone Does Not Measure All I/O Bottlenecks

Linux CPU I/O wait reflects CPU idle time while I/O is pending per kernel accounting; it is not directly "percent SSD saturation," especially on multicore machines. Combine it with **I/O latency, queue depths, request rates, and load**.

### 20.3. Deep Queues Amplify Cascading Failures

If steady submission rate exceeds device service rate, backlogs grow; timeouts and retries can then pile on even more load. Sound policies include:

- Bounding concurrent storage requests.
- Batching where appropriate.
- Backpressure.
- Timeouts and conditional retries.
- Alerting before latency breaches SLAs.

## 21. Networks, Ports, Socket Buffers, and Connection Limits

Network failures can stem from:

- Unreachable service or wrong address/port.
- Firewalls, policies, or DNS.
- Exhausted connection pools.
- Exhausted sockets/FDs.
- Ephemeral port range temporarily tight for the connection pattern.
- Saturated socket buffers/links.
- Destination refusal, reset, or timeout.

### 21.1. Distinguishing Common Errnos

| Typical error | What to investigate |
| --- | --- |
| **`EADDRINUSE`** | Requested address/port already bound or cannot bind per policy |
| **`EADDRNOTAVAIL`** | Requested source address unavailable in context; sometimes tied to ephemeral port allocation |
| **`ECONNREFUSED`** | Connection refused along path/protocol |
| **`ECONNRESET`** | Connection reset by peer or network |
| **`ETIMEDOUT`** | Operation exceeded API-defined timeout |
| **`EPIPE`** | Writing to a pipe/socket whose peer closed the receiving end |
| **`ENOBUFS`** | Insufficient system buffers per OS/API context |

These errnos are **not a strict one-to-one mapping** from root cause to code; diagnosis requires context, socket state, and network logs.

### 21.2. TCP Does Not Preserve Application Message Boundaries

One `send` may require multiple `recv` calls to obtain the full payload, or a single `recv` can return data from multiple `send` calls. Moreover, a successful send **does not** prove the server committed business state.

Applications therefore need **framing, timeouts, application-level acknowledgments, and idempotency** where required.

### 21.3. Ephemeral Port Exhaustion and `TIME_WAIT`

A client opening massive numbers of short-lived TCP connections can pressure its **ephemeral source port pool** and connection states like `TIME_WAIT`. Exact details depend on address/port tuples, reuse behavior, OS, and configuration. Avoid fixing this by blindly disabling TCP safety mechanisms.

Common remedies to evaluate:

- Reuse connections via **connection pooling/keep-alive**.
- Bound concurrency and connection-creation rate.
- Set timeouts and close connections cleanly per lifecycle.
- Inspect actual socket states and ephemeral port ranges.

### 21.4. Socket Buffers Are Finite

When a receiver lags, data builds up in network buffers. Sending can **block**, return "would block," error out, or require API backpressure. Having an application generate unbounded messages in RAM **is not solved automatically by the kernel**.

## 22. Databases and Remote Limits

A service may have spare CPU/RAM/FDs yet still **fail to acquire a DB connection** because the pool is exhausted or the DB server reached its connection limit.

### 22.1. Connection Pools

Suppose a pool allows at most 20 connections. The 21st request must:

- Wait for a connection to return.
- Time out waiting and error.
- Be rejected early for overload.

This is an **application/DB limit**, not necessarily a kernel TCP limit. Increasing a pool from 20 to 500 can **overload the DB server further** rather than raising throughput.

### 22.2. Locks, Transactions, and Storage

A slow query can stem from:

- Row/table locks or deadlocks in the DB.
- Missing indexes or poor query plans.
- Storage I/O latency.
- DB memory, caches, or buffer pools.
- Slow network connectivity to the DB.

Never conclude every timeout means "out of RAM" or "disk is full."

### 22.3. Exhausting Transaction Resources

Each transaction holds locks, version state, logs, and connections. Opening a transaction and waiting on slow network calls **extends resource hold times**, blocking other requests.

Practical rule: keep transactions **as short as consistency allows**, close/roll back on error paths, avoid unnecessary network calls inside transactions, and monitor wait times.

## 23. Queues and Backlogs: Indirect Memory Exhaustion

Producers generate 2,000 jobs/second; consumers complete 1,500 jobs/second. Over the first 60 seconds, ignoring variance, backlog grows by:

\[
(2000 - 1500) \times 60 = 30{,}000\ \text{jobs}.
\]

If each job carries an average 2 KiB payload before overhead, payload data alone reaches:

\[
30{,}000 \times 2\ \text{KiB} \approx 58.6\ \text{MiB}.
\]

Real queues and metadata add extra memory; retries and fan-out amplify load further.

### 23.1. A Bounded Queue Alone Fails If Producers Spawn Unbounded Waiters

`asyncio.Queue(maxsize=100)` caps only **items inside the queue**, not **one million coroutines blocked waiting on `put()`**. Each waiting task still occupies RAM and scheduler state.

Bound all layers:

- Accepted/in-flight requests.
- Concurrent producers.
- Tasks waiting to submit.
- Jobs executing in consumers.

### 23.2. Not Every Event Can Be Dropped

| Event type | Reasonable strategy |
| --- | --- |
| Continuous mouse-position stream | Keep latest sample, throttle, or drop if business logic allows |
| Non-critical high-res telemetry | Sample while tracking dropped counts |
| Assignment submission already acknowledged durably by API | Must not drop silently; needs reliable queue/recovery |
| Committed financial/state transaction | Preserve data, idempotency, and appropriate logs |

**Backpressure communicates consumer capacity back to producers**, not merely a throughput tweak.

## 24. Classifying Errors Before Retrying

A decision framework:

```mermaid
flowchart TD
    E["Operation failed"] --> A{"Certain it did not execute?"}
    A -->|Unknown| U["Check state / idempotency key"]
    A -->|Yes| B{"Transient / wait-recoverable error?"}
    B -->|No| X["Report error and fix root cause"]
    B -->|Yes| D{"Retry budget / deadline remaining?"}
    D -->|No| X
    D -->|Yes| R["Backoff + jitter; controlled retry"]
    U --> D
```

This flowchart expresses decision logic; **not every unknown-state case can safely retry**. If an operation is non-idempotent and lacks state lookup, use **reconciliation** rather than blind replay.

### 24.1. Classification Examples

| Error | Retry reasonable? | Notes |
| --- | --- | --- |
| `ENOSPC` on full volume | Generally no until space or different storage available | Do not hammer retries |
| `EDQUOT` | No until quota/usage changes | Other operations may succeed under other quotas |
| `EACCES` | Generally no until permissions/config fixed | Do not mask security errors |
| `EMFILE` | Possibly once FDs close | Fix leak, cap connections; avoid infinite loop |
| Network timeout | Only with deadline and unknown-state handling | Server may have already executed |
| Rate limit 429/503 | Possibly per server policy, `Retry-After` if present | Backoff, jitter, and global load awareness |
| DB deadlock victim | Usually retry **whole transaction** | Re-establish state and avoid repeating external effects |
| Invalid input | No if input unchanged | Return clear error to caller |
| OOM kill | No in-process handler runs | Out-of-process recovery; fix memory budget |

### 24.2. Backoff and Jitter

Immediate retries from thousands of clients trigger **retry storms**. Common pattern:

```text
attempt 1 -> short wait
attempt 2 -> longer wait
attempt 3 -> longer wait, capped at maximum
...
add jitter to prevent synchronized client wakeups
```

Enforce **caps on retry count, total elapsed time, and request rate**—never use "retrying might help" as an excuse for unbounded load.

## 25. Partial Success and Ambiguous State

One of the most hazardous failure modes occurs when **the caller cannot tell whether an operation actually finished**.

Example:

```text
Client: POST /submit-assignment
          |
          v
Server: saves submission to DB -> COMMIT succeeds
          |
          X connection drops before HTTP response is sent
          |
          v
Client: timeout
```

**A client timeout does not prove the commit failed.** If the client retries and the server inserts a new row each time, one submission creates two records or duplicate side effects.

### 25.1. Idempotency

An operation is **idempotent in observable state** if repeating the same request produces no further state change beyond the first execution per contract:

\[
f(f(S, x), x) = f(S, x).
\]

For example, "mark lesson complete" via set union `completed ∪ {lesson_id}` is idempotent over the set. "Increment submission counter by 1" is not idempotent on replay.

### 25.2. Idempotency Keys

For impactful requests, the client sends a stable **`request_id`** representing one logical operation. The server:

1. Checks whether the ID was already processed.
2. If processed, returns the recorded outcome/status from before.
3. If new, executes the effect and **records the ID within the same transaction** where architecture supports it.
4. On retry, skips re-applying the mutation.

**An ID works only if checking and recording remain consistent under concurrency.** A per-worker in-memory `dict` cannot prevent duplicates across restarts or multiple instances.

### 25.3. Distinguishing "Accepted" from "Completed"

| Response status | Guaranteed commitment |
| --- | --- |
| **Rejected** | System refused execution per contract |
| **Accepted/queued** | Request accepted for deferred execution under a defined guarantee |
| **Committed** | Change persisted at source of truth via transaction |
| **Completed** | Promised workflow and effects finished |
| **Unknown** | Final outcome unknown; lookup/reconciliation required |

APIs must document their **commit points**. Status codes like HTTP 202, 200, 201, 500, or timeouts carry exact meaning only alongside the application's failure-handling contract.

### 25.4. One Transaction Cannot Encompass Every System

A single database transaction does not automatically span **sending emails, writing object storage, or updating another service**. To publish events reliably after commit, you can use a **transactional outbox**:

```text
Inside the same DB transaction:
    save progress
    save outbox record
COMMIT

Relay:
    read outbox, publish message
    mark published

Consumer:
    deduplicate and update state appropriately
```

The relay can still **publish twice** if disconnected after publishing yet before marking it sent. An outbox preserves publishing intent, not end-to-end "exactly once" across all external effects.

## 26. Deadlines, Timeouts, Cancellation, and Resource Ownership

A **timeout** bounds **a single operation** per API. A **deadline** marks the final cutoff after which the entire unit of work is no longer useful. **Cancellation** requests stopping work; it may not halt immediately or undo already executed effects.

### 26.1. Per-Step Timeouts Can Exceed the Overall Deadline

```text
API budget = 3 seconds

DB timeout = 2 seconds
HTTP call timeout = 2 seconds
retry 2 times

Applying per-step timeouts independently without subtracting from the shared budget
can stretch the request well past 3 seconds.
```

Propagate the **remaining deadline/budget** across steps, cancel work once no longer useful, and stop retrying once the budget is spent.

### 26.2. Monotonic Clocks

```python
import time


def remaining_seconds(deadline: float) -> float:
    return max(0.0, deadline - time.monotonic())


deadline = time.monotonic() + 2.0
assert remaining_seconds(deadline) >= 0
```

`time.monotonic()` suits elapsed intervals and timeouts because it is unaffected by wall-clock adjustments in typical environments. Never store monotonic ticks as calendar timestamps such as "submission date."

### 26.3. Canceling a Task Does Not Equal Rollback

Canceling a coroutine after sending a DB command may not stop the DB from **committing**; abandoning a thread wait does not un-happen a remote operation. Therefore:

- Attach idempotency keys to retryable work.
- Query outcome after timeouts when required.
- Clean up releasable local resources.
- Avoid dispatching further downstream effects once the caller no longer wants them, if allowed by contract.

### 26.4. Cleanup via Context Managers

```python
from contextlib import closing
import io

def consume_memory_stream(data: bytes) -> int:
    with closing(io.BytesIO(data)) as source:
        return len(source.read())

assert consume_memory_stream(b"abc") == 3
```

Context managers **close resources on normal return and Python exceptions**, yet do not cover abrupt process kills. You need both **resource lifecycle management and durable recovery**.

## 27. Graceful Degradation Instead of Cascading Collapse

When capacity falls short, a service can choose to:

- **Reject early** with a clear overload signal instead of accepting work only to lose it.
- **Bound concurrency** to keep the core system stable.
- **Degrade optional features**, such as deferring personalized recommendations.
- **Prioritize critical work** via transparent policy.
- **Serve bounded caches** or slightly stale data if allowed by contract.
- **Trip circuit breakers** to pause calls to failing dependencies per policy.
- **Persist critical deferred jobs** into durable queues while monitoring lag.

### 27.1. Fail Fast and Load Shedding

**Load shedding** proactively declines or reduces part of incoming work once capacity thresholds are exceeded. It is safe only when the system **never promises success for dropped work**.

For instance, return an explicit overload status instructing controlled retry; never reply "submitted successfully" unless the submission was durably stored.

### 27.2. Circuit Breakers Do Not Fix the Root Dependency Failure

A circuit breaker reduces calls to a struggling dependency, limiting cascades. However, if all clients retry simultaneously when it re-opens, the dependency faces a **thundering herd**. Pair with backoff, jitter, and global retry caps.

### 27.3. Non-Droppable Obligations

In a learning platform, real-time analytics dashboards might be **optional**; recording an acknowledged student submission is a **data obligation**. Classify work by business contract instead of dropping events indiscriminately when queues fill.

## 28. Observability Metrics: Symptoms vs Root Causes

To diagnose issues, never track only "% used." Combine **usage, limit, pressure, rate of change, and user impact**.

### 28.1. Minimal Metric Set

| Category | Helpful metrics |
| --- | --- |
| Process memory | RSS, private/PSS where needed, heap current/peak, thread count |
| Container | `memory.current`, `memory.peak`, `memory.max`, `memory.events`, restarts/OOM |
| Host memory | `MemAvailable`, swap-in/out, major faults, PSI |
| CPU | CPU time/usage, throttled periods/time, run-queue latency |
| Storage capacity | Available bytes, inodes/quota, free space per mount |
| Storage performance | IOPS, throughput, request latency, queue depth, errors |
| FD/sockets | Open FD count, soft/hard limits, connection states |
| Processes/threads | Task count, PID limit, creation failures |
| DB | Active/idle connections, pool wait time, transaction latency |
| Queue | Backlog length, oldest item age, enqueue/completion rates |
| API/SLA | Request rate, p50/p95/p99 latency, timeouts, rejections, error ratio |

### 28.2. Three Metric Types Never to Mix Up

- **Gauge:** point-in-time value, e.g., current RSS, queue depth.
- **Counter:** cumulative event count, e.g., OOM kills or allocation errors; analyze **rate of increase** over time.
- **Histogram/distribution:** distribution of latency, payload size, or batch size; inspecting **high percentiles** reveals tail latency hidden by averages.

A counter staying nonzero after a fix **does not prove failures are still happening**; check whether it is **still incrementing**.

### 28.3. Peaks and Sampling

If a request spikes RAM by 800 MiB for 50 ms and finishes, 15-second dashboard polling can miss the entire burst. Use high-water marks or profilers/intervals matched to burst timescales.

**Peak RSS** of a process differs from **peak heap allocations** and **peak cgroup memory**. Reports must state exactly which quantity's peak was measured.

## 29. Linux Observation Tooling (Read-Only)

The commands below are **read-only inspection examples**; they do not modify limits or intentionally fill resources.

### 29.1. Memory and OOM

```bash
free -h
grep -E '^(MemTotal|MemFree|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo

# Accurate only if /sys/fs/cgroup is the target cgroup:
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

### 29.2. Files and Filesystems

```bash
df -h /path/to/target
df -i /path/to/target
du -sh /path/to/directory

# Inspect shell's FD soft limit:
ulimit -n
```

### 29.3. Processes and Cgroups

```bash
ps -eo pid,ppid,stat,comm,rss,vsz
cat /proc/self/limits
cat /proc/pressure/memory
cat /proc/pressure/cpu

# cgroup v2, if pointing at the target cgroup:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
```

### 29.4. Networks and Connections

```bash
ss -s
ss -lnt
```

Some commands require installed utilities, privileges, or may be absent in minimal containers. **Paths can differ across systems.** Never hardcode assumed paths in monitoring scripts and treat whatever data appears as belonging to the target service.

### 29.5. Reading `/proc/<PID>/status`

```bash
# Replace 12345 with an actual permitted PID:
grep -E '^(Name|Pid|Threads|VmSize|VmRSS|VmHWM|VmSwap):' /proc/12345/status
```

On Linux, `VmSize` is virtual size, `VmRSS` is reported resident size, `VmHWM` is high-water RSS, and `Threads` is kernel thread count. These numbers **do not capture total usage of an entire container or multi-process service**.

### 29.6. Even Read-Only Commands Have Overhead

Repeatedly scanning `smaps`/`smaps_rollup` across thousands of processes or walking huge directory trees with `du` adds real load. During live incidents, gather **just enough telemetry** without compounding slowdowns.

## 30. Windows and macOS Use Different Terminology

Never translate Linux metric tables verbatim onto Windows/macOS assuming identical definitions.

### 30.1. Windows

Common concepts:

- **Working Set / Private Working Set:** physical pages per Windows accounting.
- **Private Bytes / Commit Size:** private committed virtual memory, not necessarily all resident.
- **Handles:** kernel objects held by a process; limits and types differ from POSIX FDs.
- **Job Objects:** Windows mechanism for grouping, limiting, and managing processes.
- **Page file / commit limit:** governs system memory commit policies.

Task Manager, Resource Monitor, Performance Monitor, Event Viewer, and profilers support inspection. Pick the **exact column/counter**, never relying on a generic "Memory" column alone.

### 30.2. macOS

Tools like Activity Monitor, `top`, `vm_stat`, and profilers expose **memory pressure, physical footprint, compressed memory, swap, and process memory** using platform-specific accounting. Terms like "Memory" or "footprint" do not directly equal Linux `RSS`.

### 30.3. Differences in Errors and Permissions

Windows uses distinct error codes and exception types for storage, file locks, handles, and memory. POSIX errnos in our examples apply mainly to Unix-like APIs. Cross-platform applications should map **errors by semantics**, not by substring-matching English error text.

## 31. Kubernetes: Restarts, OOMKilled, and Resource Requests/Limits

In Kubernetes, containers can specify **resource requests** and **limits** per platform rules; each serves a distinct role.

### 31.1. Requests vs Limits

| Term | General role |
| --- | --- |
| **Resource request** | Capacity hint used by the scheduler to place Pods per policy |
| **Resource limit** | Consumption cap enforced by runtime/OS mechanisms |
| **Usage/working set** | Measured runtime consumption, defined by the exporter |
| **Restart count** | Count of container restarts recorded in Pod status |

**A request is not a permanently isolated reservation in all respects**, and exceeding CPU vs memory limits behaves differently: CPU gets **throttled**, while hitting memory limits can trigger an **OOM kill**.

### 31.2. OOMKilled Does Not Automatically Mean a Leak

A process with a **legitimate peak** exceeding its limit still gets killed. Check:

1. Peak under representative workload.
2. Worker count and concurrency.
3. Memory breakdown across anonymous/file/kernel.
4. Input and buffer sizes.
5. Timing and increments of `memory.events`.
6. Restart frequency and request impact.

Raising limits makes sense when peak demand is legitimate and cluster budget allows; raising limits on an unbounded queue only postpones failure.

### 31.3. Restarts Do Not Restore Lost In-Memory State

Restarting clears process memory, meaning **state kept solely in RAM vanishes**. Requests already ACKed yet not persisted risk loss. Architectures must define:

- Which data must persist before ACK.
- Which jobs can be retried from queues/logs.
- Which state is reconstructible.
- How to prevent duplicate effects after restarts.

### 31.4. Multi-Container Pods

If a Pod includes sidecars or runs multiple workers/processes, inspecting **just one container/process** misses substantial usage. Measure at the **scope matching both the enforced limit and the failing task**.

## 32. Building a Resource Budget Before Scaling

Forecasting requires estimating **baseline + load-driven demand + headroom**.

### 32.1. A Simple Budget Model

\[
M_{\text{required}} \approx
M_{\text{base}} + N \times M_{\text{request,peak}}
+ M_{\text{cache}} + M_{\text{overhead}} + M_{\text{headroom}}.
\]

Where:

- `M_base`: interpreter/runtime, loaded libraries, startup workers.
- `N`: actually concurrent requests/jobs.
- `M_request,peak`: incremental **peak** memory per request under test conditions.
- `M_cache`: bounded cache size.
- `M_overhead`: allocator pools, stacks, buffers, kernel charges.
- `M_headroom`: buffer for variance and bursts.

**Warning:** components can overlap or share pages, and per-request peaks may not align independently. This is a **budgeting model**, not an exact predictor of RSS/cgroup values in every case. Validate through workload testing.

### 32.2. Hypothetical Example

```text
M_base                = 120 MiB
N = 25
M_request,peak        =   6 MiB
M_cache               =  80 MiB
M_overhead            =  40 MiB
M_headroom            =  90 MiB

Estimated budget = 120 + 25×6 + 80 + 40 + 90
                 = 480 MiB.
```

With a 512 MiB container limit, this budget warns that you are **close to the ceiling** and need load testing matching real payload distributions and worker counts. Never assume safety merely because the arithmetic sits 32 MiB under the cap.

### 32.3. Which Levers Can You Adjust?

| Variable | Intervention |
| --- | --- |
| `M_request,peak` | Streaming, chunking, avoiding unnecessary copies |
| `N` | Semaphores, bounded queues, load shedding |
| `M_cache` | LRU/TTL, byte/entry limits |
| `M_base` | Trim unnecessary workers/runtime modules |
| `M_overhead` | Bound threads, FDs, buffers, native pools |
| `M_headroom` | Size margin per SLO and observed variance |

### 32.4. Using Little's Law to Spot Backlogs

In steady state, with consistent scope and units:

\[
L = \lambda W,
\]

where L is mean concurrent items in the system, \(\lambda\) is mean throughput, and W is mean time spent in the system. This shows **longer wait times** inflate concurrency, pulling RAM and FD demand upward.

It does **not** imply increasing concurrency infinitely scales throughput. Once a dependency saturates, higher concurrency mostly increases queue depth and latency.

## 33. Case Study: Submission System Hits Disk Full and OOM Simultaneously

Suppose a learning platform's submission service initially works like this:

```text
HTTP upload 100 MiB
  -> read all into RAM
  -> write /tmp/submission.tmp
  -> save metadata to DB
  -> emit "AssignmentSubmitted" event
  -> return 200
```

When 200 learners submit together:

- Idealized payload RAM alone could reach 20 GiB if each holds 100 MiB, ignoring copies.
- `/tmp` may be tmpfs or a tiny volume.
- The DB connection pool can exhaust.
- Timeout-triggered retries pile up additional requests.
- Temp files can be left orphaned after crashes without reclamation.

### 33.1. Defining the Business Promise Order

Never report "submitted successfully" until the system holds proof that **the submission was received and persisted per contract**.

A viable redesign:

1. Authenticate user, check permissions, and **enforce upload size limits**.
2. Cap concurrent uploads.
3. **Stream chunks** into storage with explicit quotas and lifecycle tracking.
4. Compute checksum/metadata and verify completeness.
5. At an explicit **commit point**, record the submission entry.
6. Enqueue event publication via an outbox or equivalent reliable mechanism.
7. Return status matching the **achieved commitment level**.
8. Reap uncommitted temp files via cleanup/reconciliation policies.

Coordinating commit between **object/file storage and DB** requires explicit strategy since the two do not share one atomic transaction. You can stage temp objects with state, promote to "ready" after verification, and reconcile partial failures.

### 33.2. Failure Matrix by Stage

| Failure stage | Risk | Required behavior |
| --- | --- | --- |
| Before upload starts | No data stored | Reject/advise controlled retry |
| While writing temp file | Incomplete file, disk/tmpfs full | Clean temp file if possible, report failure |
| File saved, DB commit fails | Orphaned file | Mark/clean later, never report submission success |
| DB committed, response times out | Client unsure of outcome | Look up by `request_id` / idempotency key |
| DB committed, event publish fails | Downstream consumers unaware | Outbox + relay/retry |
| Consumer receives duplicate event | Duplicate grading/emails | Consumer deduplication/idempotency |
| Container OOM kill mid-request | No in-process cleanup runs | Durable state, external timeout/cleanup |

### 33.3. Never Try to Fix This by "Adding Another Retry Button"

Unbounded retries when disk is full or the DB is slow make the system **even more congested**, multiply temp files, and accelerate OOMs. Retries help only when:

- The failure is transient/recoverable.
- Operations are idempotent.
- Deadlines/budgets apply.
- Producers stay within consumer capacity.

### 33.4. Incident Triage Priority

If the system is rejecting submissions:

1. **Shed/limit incoming load** to stop new data loss.
2. Determine which records are **committed/ACKed**.
3. Identify the exact constrained resource (`memory.max`, disk quota, FDs, DB pool).
4. Restore capacity and **reconcile requests in unknown state**.
5. Measure, bound inputs/concurrency, and fix overload triggers before reopening fully.

Never blindly purge temp files before verifying which ones back **user-committed uploads**.

## 34. Testing Error Paths via Simulation Without Exhausting Real Resources

To verify how code handles full disks, exhausted FDs, or timeouts, **you do not need** to fill disks, spawn infinite processes, or eat all RAM. Inject a **fake adapter** configured to fail at a chosen step.

### 34.1. Simulating `ENOSPC` Mid-Write

```python
import errno


class FakeLimitedSink:
    """Simulated byte-limited sink; touches no disk."""

    def __init__(self, capacity: int) -> None:
        self.capacity = capacity
        self.content = bytearray()

    def write(self, chunk: bytes) -> int:
        available = self.capacity - len(self.content)
        if available <= 0:
            raise OSError(errno.ENOSPC, "No space left (simulated)")
        count = min(len(chunk), available)
        self.content.extend(chunk[:count])
        return count


def write_all(sink, data: bytes) -> None:
    view = memoryview(data)
    offset = 0
    while offset < len(view):
        count = sink.write(view[offset:])
        if not isinstance(count, int) or count <= 0:
            raise OSError(errno.EIO, "No write progress")
        if count > len(view) - offset:
            raise ValueError("Writer reported more bytes than provided")
        offset += count


fake = FakeLimitedSink(capacity=3)
try:
    write_all(fake, b"abcdef")
except OSError as error:
    assert error.errno == errno.ENOSPC
else:
    raise AssertionError("Simulated out-of-space failure must be caught")

assert fake.content == b"abc"  # Partially written.
```

**Takeaway:** a write can succeed **partially** before failing. Code must account for that. `write_all` merely keeps pushing bytes into the adapter; it **has no transaction/rollback** and cannot undo bytes already written when an exception occurs. That is why **temp files + commit** or real transactions are essential for critical data.

### 34.2. Testing "No False Success Acknowledgment"

```python
def save_then_ack(sink, data: bytes, acknowledgements: list[str]) -> None:
    write_all(sink, data)
    acknowledgements.append("stored")


ack: list[str] = []
sink = FakeLimitedSink(capacity=2)
try:
    save_then_ack(sink, b"12345", ack)
except OSError as error:
    assert error.errno == errno.ENOSPC
else:
    raise AssertionError("Test error must be raised")

assert ack == []  # Never acknowledge success on incomplete write.
```

Here the `ack` contract merely means **the fake sink accepted all bytes**; it does not pretend `fsync` or power-loss persistence occurred. Real adapters claiming "durably stored" must define and verify actual commit/durability semantics.

### 34.3. Other Faults Injectable the Same Way

| Simulated fault | Expected behavior tested |
| --- | --- |
| `ENOSPC` on third write | Never mark success; preserve or clean temp file |
| `EDQUOT` | Report quota error; do not retry endlessly |
| `EMFILE` on file open | Close owned resources; reduce concurrency |
| Allocation adapter fails | Leave no half-transitioned state |
| DB timeout after commit | Check request ID before retrying |
| HTTP 429/503 | Apply backoff and stop at retry budget |
| Consumer canceled | Never ACK before commit per contract |
| Duplicate event delivery | Produce no duplicate business effect |

### 34.4. Limits of Mock Tests

Fakes verify **application logic** under chosen scenarios; they do not prove the real kernel, filesystem, DB, and message broker behave identically during power loss, races, or OOM kills.

For critical systems, add:

- Integration tests on **isolated** filesystems/containers.
- Controlled crash/restart tests.
- Real permission/quota/timeout verification in test environments.
- Cgroup throttling, pressure, and telemetry validation.

Never run resource-exhaustion stress tests on production hosts or shared machines.

## 35. Runbook: When Resources Run Out, Where Do You Start?

A **runbook** is a repeatable sequence of steps to identify, mitigate, and resolve an incident.

### 35.1. Step 1 — Identify Symptoms and Scope

Record:

- Error codes and failing calls, not just message prose.
- Timestamp, request ID, PID, container/cgroup/host.
- Affected users, error rate, and latency.
- Were there restarts/OOM kills, or just slow requests?
- Recent changes: deployments, input sizes, worker counts, quotas.

Never assume a **recent restart** automatically means OOM; check runtime and supervisor termination reasons.

### 35.2. Step 2 — Classify the Resource

```mermaid
flowchart TD
    S["Service failing or slow"] --> E{"Specific error present?"}
    E -->|MemoryError/OOM| M["Process RSS, cgroup memory, events, pressure"]
    E -->|ENOSPC/EDQUOT| D["Target mount, free bytes, inodes, quota"]
    E -->|EMFILE/ENFILE| F["FD count, limits, socket lifecycle"]
    E -->|EAGAIN spawning task| T["Thread/PID counts, pids limit, memory"]
    E -->|Timeout| W["CPU throttling, DB pool, I/O, network, locks"]
    E -->|Unclear| O["Tracing, logs, metrics, and process states"]
```

### 35.3. Step 3 — Preserve Data Before Cleaning Up

If temp files or in-flight messages exist:

1. Separate **committed** state from **uncommitted** state.
2. Save recovery metadata if needed.
3. Shed incoming load and curb retry storms.
4. Never blindly delete files, queues, or logs holding unprocessed data.
5. Clean up only after verifying ownership, lifecycle, and reconstructibility.

In real incidents, "freeing disk quickly" by deleting live data files often inflicts far worse damage than the original outage.

### 35.4. Step 4 — Controlled Recovery

Depending on root cause:

- **Out of disk:** remove/move genuinely obsolete data per procedure, expand valid storage, fix retention.
- **Memory OOM:** cap concurrency/batches, fix leaks/caches, size limits to real peaks.
- **Out of FDs:** fix leaks, cap connections, tune pools/limits with evidence.
- **CPU throttling:** optimize CPU-bound paths, adjust quotas/scheduling per capacity.
- **DB bottleneck:** reduce concurrency/transaction hold time, inspect queries/locks.
- **Network timeouts:** verify connectivity, dependencies, request IDs, bounded retries.

### 35.5. Step 5 — Verify Recovery

Do not close an incident just because a single test request succeeded. Monitor:

- Error rate drops and stays low as load returns.
- Queue lag drains back to healthy bounds.
- Retries and failed/ambiguous jobs are reconciled.
- Memory peaks stay comfortably below limits with headroom.
- FD/task counts remain stable across load cycles.
- Space/inodes/quotas hold steady with retention active.
- p95/p99 latency and throughput meet expectations.

Document the **root cause**, cascading factors, and guardrails added to prevent recurrence.

## 36. Common Misconceptions

| Misconception | Issue | Accurate understanding |
| --- | --- | --- |
| Out of RAM always raises `MemoryError` | OOM killer can terminate the process | Check OOM kills, cgroups, and runtime status |
| Large VMS means that much RAM is in use | VMS includes un-resident virtual mappings | Inspect RSS/PSS/USS and mapping types |
| High RSS guarantees a memory leak | May be caches, allocator arenas, shared pages | Check trends, live objects, and scope |
| `gc.collect()` returns all RAM | Allocators retain pools; native memory sits outside GC | Identify the real allocator and objects |
| Host has free RAM so container won't OOM | Cgroup enforces its own hard limit | Inspect `memory.max`/`memory.events` |
| Slow CPU always raises an exception | May be throttled or waiting in run queue | Measure CPU quota/throttling/latency |
| Disk has free bytes so file creation always works | Out of inodes/quota/metadata or read-only | Check exact filesystem, `df -i`, quotas |
| `ENOSPC` means out of RAM | Typically a storage/filesystem context | Check the failing syscall and mount |
| Every write error happens on `write` | Buffering and delayed writeback exist | Handle `flush`/`fsync`/`close` and commit |
| `write` returning success means power-loss durable | Multi-tier caches sit below | Follow specific durability contracts |
| Checking `df` beforehand suffices | TOCTOU, quotas, and races | Handle errors on the real write |
| `os.replace` is a universal transaction | Applies only to namespace per API bounds | Separate atomic visibility, durability, multi-file |
| Opening files costs no scarce resources | FDs/handles are bounded | Use context managers and manage lifecycles |
| Raising `ulimit -n` fixes an FD leak | Leak simply climbs to the new cap | Fix the handle lifecycle |
| Adding threads always speeds things up | Costs stack, PIDs, scheduling, locks | Bound and measure concurrency |
| Queue `maxsize=100` bounds total memory to 100 jobs | Waiting `put` tasks and unqueued requests still exist | Bound the entire pipeline |
| Increasing DB pool size always helps the DB | Can overwhelm the DB further | Measure DB throughput, locks, and wait time |
| Timeout proves the server never ran the request | Response may drop after commit | Check status/idempotency |
| Retrying harder guarantees success | Retry storms and duplicate side effects | Deadlines, backoff, jitter, reconciliation |
| Container restarts restore lost work | In-memory state is wiped | Persist, replay queues/logs, deduplicate |
| Low current chart means no spike | Coarse polling misses short peaks | Measure high-water marks and scoped peaks |
| One error code always maps to one cause | Contexts and APIs vary | Combine logs, metrics, and call paths |
| All resource errors are kernel bugs | App/DB quotas, pools, caches, policies exist | Pinpoint the responsible layer |

## 37. Applied Exercises with Answers

### Exercise 1 — Limit Scope

**Problem:** The host still has 8 GiB of available RAM, yet a container is OOM-killed at its 512 MiB memory limit. Is there a contradiction?

**Answer:** **No.** Cgroups/containers enforce independent limits. Inspect charges and events for that exact cgroup; never use host free RAM to deny a container OOM.

### Exercise 2 — VMS vs RSS

**Problem:** VMS=4 GiB, RSS=120 MiB. Can you conclude 4 GiB of physical RAM is occupied?

**Answer:** No. VMS includes non-resident virtual address mappings; RSS approximates currently resident pages of the process, potentially including shared pages.

### Exercise 3 — RSS Does Not Drop

**Problem:** After `del big_list; gc.collect()`, live objects drop yet RSS remains high. Does that prove a leak?

**Answer:** **No.** Allocators retain arenas, memory may be fragmented, and pages remain resident. Measure live objects, USS/PSS, native allocations, and trends over multiple cycles.

### Exercise 4 — Peak vs Current

**Problem:** Process RAM moves 100 → 900 → 150 MiB, while a dashboard samples only the start and end. What was missed?

**Answer:** The **900 MiB** peak went unobserved; a 512 MiB container would fail mid-spike. Appropriate peak telemetry is required.

### Exercise 5 — Allocation Failure

**Problem:** Why does catching `MemoryError` fail to fully protect a process from OOM?

**Answer:** The kernel can kill the process without letting Python run exception handlers, allocation can fail after partial state changes, and native libraries/runtimes report failures differently.

### Exercise 6 — Cgroup High vs Max

**Problem:** A service slows down when `memory.current` exceeds `memory.high` while remaining under `memory.max`. Was it definitely OOM-killed?

**Answer:** No. `memory.high` triggers reclaim/throttling; inspect PSI, latency, events, and process status. `memory.max` is the hard ceiling with different enforcement.

### Exercise 7 — Free Space

**Problem:** `df -h` shows 20 GiB free, yet creating a new file returns `ENOSPC`. Give three possible reasons.

**Answer:** Exhausted inodes/metadata; writing to a different mount than checked; user/project quotas or reserved space. Inspect `df -i`, the exact target mount, and quotas/policies.

### Exercise 8 — Quota

**Problem:** A user gets `EDQUOT` when writing files even though the shared filesystem has free space. Should you increase the process's RAM?

**Answer:** **No.** That is a per-user/group/project storage quota; adjust usage/quotas or storage destination per policy.

### Exercise 9 — Read-Only Filesystem

**Problem:** File writing fails with `EROFS`. Should the program retry every 10 ms waiting for disk space?

**Answer:** Not appropriate while the filesystem remains read-only. Inspect mount state/policy and fix configuration; tight retries cannot grant write permission.

### Exercise 10 — Partial Write

**Problem:** An adapter writes 5 of 10 bytes and then raises `ENOSPC`. Once the handler catches the error, can you claim zero bytes were written?

**Answer:** **No.** The write had a **partial effect**. Use temporary files/transactions or explicit rollback instead of assuming exceptions undo I/O.

### Exercise 11 — Atomic Replacement

**Problem:** Why is writing a temporary file and calling `os.replace` usually safer than truncating a config file directly?

**Answer:** If writing the temp file fails before replace, the old version typically remains un-truncated. Still, filesystem-scoped atomic replace **does not equal power-loss durability**, does not form a multi-file transaction, and may need a parent directory `fsync`.

### Exercise 12 — Pre-Write Space Check

**Problem:** Why doesn't `df` showing 1 GiB free guarantee that writing a 900 MiB file will succeed?

**Answer:** Quotas, metadata, reserved space, concurrent writers, and delayed allocation can interfere. **TOCTOU:** state changes between check and write.

### Exercise 13 — File Descriptors

**Problem:** A process has `RLIMIT_NOFILE` of 1,024 and has nearly all FDs open. Opening another file fails with `EMFILE` despite ample RAM and disk. Solution?

**Answer:** Close unneeded FDs, fix leaks, manage pools/concurrency. Raise limits only when justified and permitted—never as a substitute for lifecycle management.

### Exercise 14 — Task Exhaustion

**Problem:** A container has `pids.max=256`, and spawning new threads fails even with idle CPU. Why might this happen?

**Answer:** Threads/tasks count toward the cgroup PID limit; active tasks reached quota, or another limit applies. Idle CPU does not rule out task-limit failure.

### Exercise 15 — CPU Throttling

**Problem:** Request latency rises with no exceptions thrown; cgroup `cpu.stat` shows increasing throttled time. What does this suggest?

**Answer:** The workload is likely **hitting its CPU quota**, forcing tasks to wait for scheduling slices. Compare CPU time, request rate, and quota; optimize work or resize limits accordingly.

### Exercise 16 — Disk Throughput

**Problem:** A filesystem has 1 TB free, yet DB write requests are slow. Does it definitely need more disk capacity?

**Answer:** No. The cause may be **IOPS, latency, queue depth, locks, `fsync`, or query behavior**. Measure I/O performance, not just capacity.

### Exercise 17 — Port Exhaustion

**Problem:** A client opens thousands of ultra-short TCP connections and hits ephemeral address/port errors. Name two ways to ease pressure.

**Answer:** Reuse connections via pooling/keep-alive and limit connection rate/concurrency. Inspect ephemeral port ranges, `TIME_WAIT`, and OS settings before tuning parameters.

### Exercise 18 — DB Pool

**Problem:** A DB pool caps at 20 connections while 100 slow queries arrive concurrently. Will bumping the pool to 500 definitely help?

**Answer:** No. The DB may crumble under 500 concurrent queries; measure pool wait time, query plans, locks, and throughput, cap concurrency, and shorten transactions.

### Exercise 19 — Queue Backlog

**Problem:** Producers generate 2,000 jobs/s and consumers finish 1,500 jobs/s for 60 seconds. Assuming no drops/retries, how much does the backlog grow?

**Answer:** `(2,000 − 1,500) × 60 = 30,000 jobs`. A bounded queue hits capacity and requires appropriate backpressure/rejection.

### Exercise 20 — Queues and Waiting Tasks

**Problem:** With `asyncio.Queue(maxsize=100)`, the app creates 1 million tasks blocked in `put`. Is system memory strictly bounded to 100 items?

**Answer:** **No.** Every waiting task consumes memory too. Bound producers, accepted requests, and pipeline-wide backlog.

### Exercise 21 — Misguided Retries

**Problem:** File writes return `ENOSPC`, and a worker retries tight in a loop with no delay. Why is that dangerous?

**Answer:** It generates useless load that cannot free disk space, floods logs/CPU, and masks the incident. Surface the failure, remediate storage, or reroute work per policy.

### Exercise 22 — Timeout After Commit

**Problem:** The server commits to the DB yet the client times out before receiving the response. The client retries its "create submission" request. What is the risk?

**Answer:** Creating **duplicate records/side effects**. Use request IDs/idempotency keys, consistency constraints, and status lookup before/on retry.

### Exercise 23 — Outbox

**Problem:** A relay publishes an event successfully yet crashes before marking it sent. Can it publish the event again?

**Answer:** **Yes.** An outbox preserves publishing intent at commit time, so consumers still need idempotency for redelivered events.

### Exercise 24 — Cancellation

**Problem:** A coroutine is canceled right after sending a payment command to an external service. Can you conclude the transaction did not execute?

**Answer:** No. Local cancellation does not un-send or roll back remote operations. You need idempotency, state lookups, or reconciliation.

### Exercise 25 — Resource Budget

**Problem:** `M_base=100 MiB`, 20 concurrent requests × 5 MiB/request, cache 70 MiB, overhead 40 MiB, headroom 90 MiB. Estimated budget?

**Answer:** `100 + 20×5 + 70 + 40 + 90 = 400 MiB`. This is a **planning model** requiring validation against real cgroup peaks and shared memory, not a direct measurement.

### Exercise 26 — Protecting Committed Data

**Problem:** File upload succeeds to storage, yet the DB transaction fails. Should the system emit `AssignmentSubmitted` and return "success"?

**Answer:** Not if the contract requires a committed DB record. Clean/mark the orphaned object, apply proper retry/reconciliation, and emit business events strictly per actual commit points.

### Exercise 27 — Observability

**Problem:** An RSS chart polls every 30 seconds while the container OOMs on a 100 ms spike. What extra telemetry is needed?

**Answer:** Process/cgroup peak metrics, `memory.events`, OOM kill timestamps, payload/workload context, `memory.stat` breakdown, and finer measurement resolution. **Current snapshots** cannot disprove spikes.

### Exercise 28 — Windows Private Bytes

**Problem:** Windows reports Private Bytes 600 MiB and Private Working Set 200 MiB. Is that contradictory?

**Answer:** No. Committed private virtual memory and private resident working set are **two distinct Windows quantities**.

### Exercise 29 — Cleaning Before Analyzing

**Problem:** Disk is nearly full and an engineer plans to delete every temp file belonging to the submission service. What is the risk?

**Answer:** Some temp files may contain committed uploads or items needed for recovery; unchecked deletion can cause **data loss**. Classify ownership, commit state, and retention rules before deleting.

### Exercise 30 — Resilience Design

**Problem:** A service gets killed whenever its queue grows large. Name at least four architectural fixes beyond simply adding RAM.

**Answer:** Bound concurrency and queues, apply backpressure/early rejection, stream/use smaller batches, speed up slow consumers/dependencies, enforce idempotency/retry budgets, bound caches, persist ACKed requests, and monitor peaks/pressure.

## 38. Operational and Design Checklist

1. **Scope:** is the fault at request, PID, user, cgroup, filesystem, host, or remote service level?
2. **Resource:** RAM, virtual address space, CPU, FDs, PIDs, storage bytes, inodes, quotas, sockets, or DB connections?
3. **Limit:** soft limit, hard limit, cgroup max, pool size, or policy?
4. **Metric:** current, peak, counter, rate, or latency?
5. **Units:** bytes, KiB, MiB, MB, pages, file count, CPU time?
6. **Shared accounting:** double-counting RSS/shared memory or missing worker processes?
7. **Memory:** distinguish heap, native, RSS, cgroup, and swap?
8. **Disk:** checked exact mount, free bytes, inodes, quotas, and read-only state?
9. **FDs/tasks:** any handle, thread, process, or blocked-task leaks?
10. **CPU:** actively computing vs quota-throttled vs blocked on I/O/locks?
11. **I/O:** out of capacity vs bottlenecked on throughput/latency/IOPS?
12. **Network:** timeouts, resets, refusals, port exhaustion, or buffer saturation?
13. **DB:** pools, locks, query plans, transaction lifetime, or I/O?
14. **Input limits:** max bytes/records accepted per request?
15. **Concurrency:** total requests/tasks/queues/in-flight work bounded?
16. **Partial effects:** could a failed call leave partial writes or committed remote state?
17. **ACK:** confirm success only after passing the contractual commit point?
18. **Retries:** idempotent, deadline-bound, exponential backoff, and jitter?
19. **Durability:** critical crash-recovery state persisted appropriately?
20. **Cleanup:** which temp artifacts are safe to reap and who owns them?
21. **Security:** account privileges, sandboxes, quotas, and trust boundaries?
22. **Observability:** request IDs, metrics, logs, and error counters sufficient to investigate?
23. **Testing:** safely injecting faults/timeouts in isolated tests?
24. **Recovery:** restarts restore needed work without creating duplicates?
25. **Verification:** re-measured peak, latency, and error rates under realistic load after fixes?

### Quick Reference Table: Error → First Checks

| Symptom | First check |
| --- | --- |
| `MemoryError` | Requested size, allocator/runtime, memory/address-space limits |
| OOMKilled | Cgroup `memory.max`, `memory.peak`, `memory.events`, worker counts |
| `ENOSPC` | Target filesystem, `df -h`, `df -i`, metadata/quotas |
| `EDQUOT` | User/group/project/volume quotas |
| `EROFS` | Read-only mount status, policies, filesystem health |
| `EMFILE` | Open FD count vs soft/hard limits, socket/file leaks |
| `ENFILE` | System-wide open-file resources per OS |
| Thread/process spawn failure | `pids.max`, task limits, stack/virtual memory |
| Slow CPU without errors | CPU quota/stat, wait states, profiling |
| Slow disk writes | Latency/IOPS, `fsync`, filesystem, DB locks |
| Socket connection failures | Errno, target port/address, FD limits, network policy |
| DB pool timeouts | Pool wait, active connections, transactions/locks |
| Growing queue backlog | Producer rate, consumer rate, capacity, retries |
| Client timeout after send | Lookup commit status, idempotency/reconciliation |

## 39. Conclusion

**Resource limits** encompass far more than RAM bytes or disk capacity. Every program also consumes CPU time, virtual address space, processes/threads, file descriptors, sockets, network ports, buffers, inodes, connection pools, and queues. Limits live across **process, user, cgroup/container, filesystem, host, and remote service** boundaries. Consequently, a request failing while the physical host "still looks idle" is completely natural once a **narrower limit** is hit.

**Memory exhaustion** can appear as allocation failure, memory pressure, swap/thrashing, or an **OOM kill throwing no in-app exception**. **Storage exhaustion** can mean out of bytes, out of inodes, quotas, file-size limits, or simply a read-only mount. Other failures—such as **FD/task exhaustion, CPU throttling, I/O saturation, socket/connection exhaustion, and unbounded queues**—cascade into one another, hiding the original root cause behind downstream symptoms.

Resilient design demands **bounding resources before allocation, managing lifecycles, streaming, concurrency budgets, backpressure, explicit error handling, durable commit points, idempotency, and bounded retries**. When measuring, always state **metric, scope, unit, current vs peak, and sampling resolution**, then tie numbers to real outcomes like latency, error rate, and affected data. These principles connect algorithm and data-structure thinking straight to real-world operating systems, networks, and databases: **a correct program does not merely produce the right answer when resources are plentiful—it fails gracefully and protects its commitments when resources run out.**
