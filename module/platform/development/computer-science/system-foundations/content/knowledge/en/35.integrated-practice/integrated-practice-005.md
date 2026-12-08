# Observing Page Faults, Copy-on-Write, and Memory Pressure

In the **Computer Science System Foundations** module, virtual memory connects multiple CPU and operating system mechanisms: virtual addresses, page tables, the TLB, page faults, physical page allocation, processes, and RAM management. These mechanisms are often studied separately, yet when a program allocates memory, spawns a child process, and writes to initially shared memory, they all appear together.

This lab tracks an anonymous memory region touched page by page, then creates a child process via `fork()`. Initially, parent and child reference the same physical pages through **copy-on-write (COW)**. When the child writes to each page, the CPU raises a page fault because the mapping is write-protected; the kernel allocates a private copy and lets the write instruction resume. We observe minor/major fault counts, RSS/PSS, page cache state, and memory pressure metrics to understand why a page fault neither implies a program bug nor always implies a disk read.

## Learning Objectives

After this lesson, learners will be able to:

- Describe the path from a virtual address access to the page table and physical page.
- Distinguish valid page faults, minor faults, major faults, and access violations resulting in `SIGSEGV`.
- Explain how `fork()` uses copy-on-write to share pages between parent and child.
- Predict what happens when the child only reads versus writes pages after `fork()`.
- Measure page faults using `getrusage()`, `/usr/bin/time`, or `perf`.
- Read RSS, PSS, shared/private pages, and swap in `/proc`.
- Explain the effects of large working sets, reclaim, swap, and memory pressure.
- Observe memory limits and OOM events via cgroup v2.
- Design controlled experiments, read results, and avoid concluding from a single metric alone.

## 1. Experiment Context

We use a C program that performs the following steps:

1. Creates an anonymous memory region via `mmap()` with `MAP_PRIVATE`.
2. Writes one byte into each page so pages are allocated and populated with the parent process's data.
3. Calls `fork()` to create a child process.
4. The child process waits briefly so we can observe both processes while pages are still shared.
5. The child writes to each page. Written pages are separated into private copies via COW.
6. The child prints the delta of minor/major page faults and waits again so we can observe RSS/PSS.
7. The parent reaps the child with `waitpid()`.

```mermaid
flowchart TD
    A[Parent mmaps anonymous region] --> B[Parent writes one byte per page]
    B --> C[fork]
    C --> D[Parent and child reference same pages]
    D --> E[Observe RSS/PSS before COW]
    E --> F[Child writes to each page]
    F --> G[Write fault on COW page]
    G --> H[Kernel allocates private page and copies data]
    H --> I[Observe minor faults and PSS after COW]
    I --> J[Child exits, parent calls waitpid]
```

The experiment focuses on Linux and common Unix-like interfaces. Exact numbers depend on CPU architecture, page size, Transparent Huge Pages (THP), kernel, overcommit configuration, and execution environment.

## 2. A Page Fault Is Not Necessarily an Error

The CPU uses virtual addresses. When an instruction reads or writes an address, the MMU checks the TLB; if no matching translation is present, hardware or the kernel walks the page table. If the mapping is not ready or access permissions require handling, the CPU raises a **page fault** so the kernel decides how to proceed.

A page fault is a hardware exception that the kernel can handle normally. For example:

- An anonymous page does not yet have a physical page; the kernel allocates a new page and typically zero-fills it.
- A file-backed page is not yet in RAM; the kernel can read the data into the page cache.
- An anonymous page was swapped out; the kernel needs to bring the data back from swap.
- A COW page is currently shared; a write operation requires a private copy.
- The program accesses an invalid address or violates permissions; the kernel may deliver `SIGSEGV` or a corresponding signal/error.

Thus, seeing page faults in counters does not mean the program crashed. Many page faults are a normal part of demand paging and virtual memory management.

### Minor faults and major faults

On Linux, statistics typically distinguish:

- **Minor page fault:** the kernel resolves the fault without waiting to read data from a storage device. Examples: allocating a zero-filled page, establishing a mapping to data already in RAM, or handling COW when the source page is resident.
- **Major page fault:** handling the fault requires I/O to fetch data, typically reading a page from a file or swap. The operation may have to wait on the device or storage backend.

Minor faults still consume CPU and may require page allocation, page table updates, or copying data. Major faults typically have higher latency due to I/O, though exact accounting depends on the kernel and backing store type.

### Page faults vs. segmentation faults

A write fault on a COW page can be handled by the kernel: the kernel copies the page, updates the page table, and retries the write instruction. If a program writes to a `PROT_READ` region without valid COW semantics, or accesses an unmapped address, the kernel can send `SIGSEGV`. A page fault can therefore be resolved transparently or become a visible error in the application.

## 3. Copy-on-Write After `fork()`

`fork()` creates a child process with a logical address space initially identical to the parent's. If the kernel immediately copied every physical page, process creation would be expensive, especially when the parent holds lots of data while the child only reads or modifies a small portion.

With COW, the kernel lets parent and child reference the original physical pages. Page table entries are configured to forbid direct writes to still-shared pages. When a process writes to such a page:

1. The CPU raises a page fault because the write is disallowed under the current mapping.
2. The kernel identifies this as a valid COW case.
3. The kernel allocates a new physical page for the writing process.
4. The contents of the old page are copied to the new page.
5. The writing process's page table is updated to point to the private page with appropriate write permissions.
6. The write instruction is re-executed and proceeds normally.

The other process continues using the original page. If the child only reads, no copy is needed for reads. If the child writes to 10% of the pages, COW mainly creates copies for those written pages.

### Visual example

Suppose the parent wrote data into three pages A, B, and C before `fork()`:

```text
Right after fork:
Parent page table ──┐
                    ├──> Page A (physical)
Child page table ───┘

Parent page table ──┐
                    ├──> Page B (physical)
Child page table ───┘

Parent page table ──┐
                    ├──> Page C (physical)
Child page table ───┘

After child writes to B:
Parent ───────────────> Original page B
Child  ───────────────> Copy B'
```

The diagram simplifies the references; page table, permission, and TLB synchronization details vary by architecture. COW saves memory when data is mostly read or lightly modified, though if both processes write almost all pages, the kernel eventually has to create copies anyway.

### COW does not apply identically to all mappings

`MAP_PRIVATE` regions have copy-on-write semantics on private modifications. `MAP_SHARED` regions are designed so processes see shared updates according to sharing rules; writing to them does not create COW copies in the same way. Special mappings, shared memory, huge pages, and pinned pages may behave differently.

## 4. C Program to Observe COW

The program below uses 64 MiB so the experiment stays relatively small. It writes to each page before `fork()`, waits 10 seconds after creating the child, then the child writes to each page again and prints page fault deltas. After writing, the child waits 15 seconds so we can inspect `/proc`.

```c
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    const size_t length = 64UL * 1024 * 1024;
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        perror("sysconf");
        return 1;
    }

    volatile unsigned char *region = mmap(
        NULL, length, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (region == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    size_t pages = 0;
    for (size_t offset = 0; offset < length; offset += (size_t)page_size) {
        region[offset] = 1;
        pages++;
    }

    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        munmap((void *)region, length);
        return 1;
    }

    if (pid == 0) {
        struct rusage before, after;

        sleep(10); /* Time to observe both processes before child writes. */

        if (getrusage(RUSAGE_SELF, &before) == -1) {
            perror("getrusage before");
            _exit(2);
        }

        for (size_t offset = 0; offset < length; offset += (size_t)page_size) {
            region[offset] = (unsigned char)(region[offset] + 1);
        }

        if (getrusage(RUSAGE_SELF, &after) == -1) {
            perror("getrusage after");
            _exit(3);
        }

        printf("child pid=%ld, pages=%zu\n", (long)getpid(), pages);
        printf("minor faults delta=%ld\n", after.ru_minflt - before.ru_minflt);
        printf("major faults delta=%ld\n", after.ru_majflt - before.ru_majflt);
        fflush(stdout);

        sleep(15); /* Time to observe after child has written pages. */
        _exit(0);
    }

    printf("parent pid=%ld, child pid=%ld, page_size=%ld, pages=%zu\n",
           (long)getpid(), (long)pid, page_size, pages);
    printf("Child waits 10 seconds before writing, then stays alive 15 seconds.\n");
    fflush(stdout);

    int status;
    pid_t result;
    do {
        result = waitpid(pid, &status, 0);
    } while (result == -1 && errno == EINTR);

    if (result == -1) {
        perror("waitpid");
        munmap((void *)region, length);
        return 1;
    }

    munmap((void *)region, length);
    if (WIFEXITED(status)) {
        printf("child exit status=%d\n", WEXITSTATUS(status));
        return WEXITSTATUS(status);
    }
    if (WIFSIGNALED(status)) {
        printf("child terminated by signal=%d\n", WTERMSIG(status));
    }
    return 1;
}
```

Compile on Linux:

```bash
cc -O2 -Wall -Wextra cow_demo.c -o cow_demo
./cow_demo
```

The program writes only one byte per page. From `page_size` and `pages`, we know roughly how many pages were touched. With 4 KiB pages and a 64 MiB region, the page count is typically 16,384. If the system uses a different base page size, the count will differ.

Run the program in a VM or test environment with enough RAM. Do not enlarge the memory region excessively on shared or production machines; allocating and touching large anonymous regions can trigger reclaim or OOM.

## 5. Observing the Two Phases Before and After COW

When the program runs, it prints the parent PID and child PID. Use those two PIDs in the following commands. The `/proc` paths and statistics fields below are for Linux.

### Phase A: after fork, before child writes

During the first 10 seconds, the child is sleeping and has not written to the memory region yet. Read metrics for both parent and child:

```bash
cat /proc/PARENT_PID/smaps_rollup
cat /proc/CHILD_PID/smaps_rollup
```

Replace `PARENT_PID` and `CHILD_PID` with actual PIDs. You can inspect key fields quickly:

```bash
grep -E 'VmRSS|RssAnon|RssFile|VmSwap' /proc/PARENT_PID/status
grep -E 'VmRSS|RssAnon|RssFile|VmSwap' /proc/CHILD_PID/status
```

Right after `fork()`, both processes can show significant RSS because RSS counts resident pages mapped into each process. However, many pages are shared. PSS distributes shared pages proportionally among processes, so it usually reflects total physical memory more fairly when comparing.

In `smaps_rollup`, note:

- `Rss`: total resident pages mapped.
- `Pss`: proportional set size; shared pages are divided among sharing processes.
- `Shared_Clean` and `Shared_Dirty`: clean/dirty shared pages.
- `Private_Clean` and `Private_Dirty`: pages belonging exclusively to this process.
- `Anonymous`: amount of mapped anonymous memory.
- `Swap` and `SwapPss`: information on pages currently in swap, if any.

These values are kernel statistics at the time of reading; accounting and updates may be affected by the kernel, THP, and concurrent activity.

If the kernel does not provide `smaps_rollup`, read `/proc/PID/smaps` and sum the mappings of interest. Reading `smaps` can be costlier on processes with very many mappings.

### Phase B: after child writes

After 10 seconds, the child writes to each page, prints fault counts, and sleeps for another 15 seconds. Once `minor faults delta=...` appears, re-read `smaps_rollup` for both processes.

Results typically trend as follows:

- Each process's RSS may remain close to the previous phase, since each process maps a region of the same size.
- The combined PSS of parent and child increases because many pages previously shared are now two separate copies.
- The child's `Private_Dirty` increases as COW pages are created and written.
- The child's minor faults increase substantially due to write faults handled via COW.
- Major faults typically remain low or 0 in this experiment because anonymous pages are already resident and do not need to be read from storage.

Do not expect minor faults to equal the exact page count. Stack, libraries, page tables, THP, kernel behavior, and auxiliary operations can all affect the count. If THP is used, a single fault may cover a region larger than a base page or the kernel may split a huge page.

## 6. Measuring Page Faults with Other Tools

### `getrusage()`

The program uses `getrusage(RUSAGE_SELF, ...)` to read `ru_minflt` and `ru_majflt`. Taking two snapshots before and after a work section and computing the delta helps isolate the phase being measured. This is an in-process measurement and requires no administrative privileges.

`RUSAGE_CHILDREN` has a different meaning: it reports resources reaped from terminated and waited-for child processes. Do not confuse it with metrics of a still-running process.

### `/usr/bin/time -v`

You can run:

```bash
/usr/bin/time -v ./cow_demo
```

GNU `time` typically displays minor page faults, major page faults, and maximum resident set size. The numbers represent a command-level summary as collected by the tool; to distinguish parent/child or individual phases, use `getrusage()` inside the program or inspect individual PIDs.

### `perf stat`

On systems supporting the corresponding events:

```bash
perf stat -e page-faults,minor-faults,major-faults ./cow_demo
```

Event names and access permissions depend on the `perf` version, kernel, and `perf_event_paranoid` policy. If an event is unsupported, check `perf list` for available events. Whole-process measurements do not replace per-PID phase analysis.

### Continuous monitoring

```bash
pidstat -r -p PARENT_PID 1
pidstat -r -p CHILD_PID 1
vmstat 1
```

`pidstat -r` displays process RSS and page fault rates periodically. `vmstat 1` gives a system-wide view including available memory, swap in/out, and waiting processes. Distinguish faults of one process from machine-wide memory pressure.

## 7. RSS, PSS, and Why One Number Is Not Enough

Tools commonly display several memory metrics:

| Metric | Meaning | Interpretation limits |
|---|---|---|
| VSZ/VmSize | Virtual address space mapped or reserved | Not equivalent to actual RAM in use |
| RSS/VmRSS | Resident pages currently mapped into the process | Can double-count shared pages across multiple processes' RSS |
| PSS | Shared pages divided proportionally among processes | Accounting estimate; check at the right time and mapping |
| Private_* | Pages mapped exclusively by that process per smaps classification | Can change due to COW, reclaim, and mappings |
| Shared_* | Pages shared with other mappings | Not all sharing mappings necessarily belong to the same app |
| VmSwap/SwapPss | Process pages accounted as currently in swap | Reporting depends on kernel and mapping type |

Right after `fork()`, parent and child RSS can look like two separate large memory regions even while physically shared. PSS avoids double-counting shared pages. After the child writes, pages diverge and total PSS rises because the system must hold two copies of the data.

In real applications, do not look at RSS alone to conclude whether COW saves memory. Inspect PSS, private/shared pages, fault counts, swap, and execution time.

## 8. What Is Memory Pressure?

**Memory pressure** occurs when RAM demand exceeds what the system or a memory cgroup can comfortably satisfy. The kernel must reclaim reclaimable pages, write out dirty data, swap anonymous pages if permitted, or stall processes to free memory.

Not all used RAM is a problem. Linux uses free RAM as page cache, which can be reclaimed when applications need memory. `MemAvailable` is generally more useful than `MemFree` when assessing capacity to satisfy allocations.

### Page types and reclaimability

- **File-backed clean pages:** can be dropped from RAM and re-read from the file when needed.
- **File-backed dirty pages:** require writeback before they can be safely dropped.
- **Anonymous pages:** data without a direct file backing; may require swap if enabled and permitted by policy.
- **Kernel memory/slab:** partially reclaimable, while other parts are pinned by kernel structures or active use.
- **Pinned pages:** pages pinned for DMA or special purposes may be hard or impossible to reclaim until unpinned.

As pressure rises, the kernel may reclaim page cache, swap anonymous pages, compact memory, or delay allocations. If demand cannot be met, the system may trigger the OOM killer or cgroup OOM handling.

### Memory pressure and COW

COW avoids copying pages that are never written. However, when the child writes to many pages, the kernel must allocate new pages and copy data. If RAM is tight, COW operations can take longer due to reclaiming other pages, allocation stalls, or bringing swapped pages back in. In extreme cases, allocation may fail or a process may be terminated by the OOM killer.

If the source page was swapped out, a write may need to bring data back before creating the copy; that fault can involve I/O and be counted as a major fault depending on the code path. Hence, the same COW program may see mostly minor faults on a machine with ample RAM yet much higher latency under memory pressure.

## 9. Observing Memory Pressure on Linux

### System-wide statistics

```bash
free -h
grep -E 'MemTotal|MemFree|MemAvailable|Buffers|Cached|SwapTotal|SwapFree' /proc/meminfo
vmstat 1
```

- `MemAvailable` estimates memory allocatable for applications without heavy swapping.
- `si` and `so` in `vmstat` show swap in and swap out rates over intervals.
- `r` and `b` help observe runnable and blocked processes.
- A large cache does not automatically mean the machine is out of RAM; evaluate reclaimability and latency.

### Pressure Stall Information (PSI)

Linux provides PSI to measure time tasks spend stalled due to resource contention:

```bash
cat /proc/pressure/memory
```

The `some` and `full` lines represent stall time caused by memory pressure: `some` records the fraction of time at least one non-idle task was stalled; `full` records the fraction of time all non-idle tasks in the scope were stalled simultaneously. `avg10`, `avg60`, `avg300` are windowed averages, while `total` is cumulative stall time. PSI helps detect pressure affecting tasks even before the machine completely exhausts RAM.

### Kernel logs and OOM

If a process is unexpectedly terminated due to memory exhaustion, inspect kernel logs subject to system permissions:

```bash
dmesg -T | grep -i -E 'out of memory|oom-kill|killed process'
```

Logs may be restricted by permissions, journald, or security policies. In containers, a cgroup OOM can kill a process inside without exhausting host RAM; check cgroup events rather than relying solely on `free -h` on the host.

## 10. Memory cgroup v2: Group Limits and Observation

A host may still have free RAM while a container or service hits its own memory limit. Linux cgroup v2 provides a memory controller to monitor and limit process groups.

In the cgroup directory applying to a process, common files include:

| File | Content |
|---|---|
| `memory.current` | Current memory usage of the cgroup and its descendants as accounted by the controller |
| `memory.high` | Pressure threshold; exceeding it can trigger reclaim/throttling |
| `memory.max` | Hard limit; if reclaim cannot satisfy it, OOM handling can occur within the cgroup |
| `memory.swap.current` | Current swap usage by the cgroup |
| `memory.swap.max` | Swap limit of the cgroup |
| `memory.events` | Event counters such as `high`, `max`, `oom`, `oom_kill` |
| `memory.stat` | Breakdown of usage such as anonymous, file cache, kernel, and slab |
| `memory.pressure` | PSI for the cgroup's memory pressure |

The actual cgroup path depends on mount namespaces, systemd, container runtime, and permissions. Determine a process's cgroup with:

```bash
cat /proc/PID/cgroup
```

Then locate the corresponding directory under the cgroup v2 mountpoint, typically `/sys/fs/cgroup`, and read the memory files there. Inside containers, displayed paths may be namespaced; do not assume the root directory is always the process's cgroup.

### Distinguishing `memory.high` and `memory.max`

- Exceeding `memory.high` subjects the cgroup to reclaim and throttling to curb usage; this is a controlled pressure mechanism rather than a hard limit directly causing OOM.
- Exceeding `memory.max` without being able to reclaim enough memory can lead to OOM handling within the cgroup.

This is a useful tool for testing memory pressure without exhausting RAM on the entire host. However, changing cgroup limits requires administrative privileges or runtime configuration; this lab only requires observing existing values.

## 11. Step-by-Step Integrated Practice

Perform this in a VM or test container with appropriate resource limits. Do not intentionally exhaust RAM on a shared machine.

### Step 1: record baseline configuration

```bash
getconf PAGESIZE
free -h
grep -E 'MemTotal|MemAvailable|SwapTotal|SwapFree' /proc/meminfo
cat /proc/pressure/memory
```

Record page size, available RAM, swap, and PSI before the experiment.

### Step 2: compile and run the program

```bash
cc -O2 -Wall -Wextra cow_demo.c -o cow_demo
./cow_demo
```

Record parent PID, child PID, page size, page count, and minor/major fault deltas printed by the child.

### Step 3: observe while pages are still shared

During the first 10 seconds after the program prints the PIDs, read `smaps_rollup` of both parent and child. Compare RSS, PSS, Shared, and Private. Expect most of the newly touched anonymous region to be accounted as shared between the two processes.

### Step 4: observe after child writes

Once the child prints fault counts, it stays alive for another 15 seconds. Re-read `smaps_rollup`. Compare PSS and `Private_Dirty` with the previous phase. Check how much minor faults increased and whether major faults changed.

### Step 5: measure with system tools

Re-run in separate runs with `/usr/bin/time -v`, `perf stat`, or `pidstat -r`. Each tool measures at a different scope; note the tool, PID, timestamp, and workload for comparison.

### Step 6: observe memory pressure

Read `memory.current`, `memory.high`, `memory.max`, `memory.events`, `memory.stat`, and `memory.pressure` of the cgroup if permitted. If the environment already has configured limits, observe while running a program with a working set near the threshold. Do not arbitrarily lower limits or run workloads large enough to trigger OOM on machines serving other work.

### Results recording table

| Phase | Parent/child RSS | Parent/child PSS | Private_Dirty | Minor faults | Major faults | Notes |
|---|---|---|---|---|---|---|
| After touching pages, before fork | Record measurement | No child yet | Record measurement | Record measurement | Record measurement | Parent owns anonymous pages |
| After fork, before child write | Record measurement | Record measurement | Record measurement | Record measurement | Record measurement | Pages mostly shared |
| After child write | Record measurement | Record measurement | Record measurement | Record measurement | Record measurement | COW creates private pages for child |
| Under memory pressure | Record measurement | Record measurement | Record measurement | Record measurement | Record measurement | Track reclaim, swap, and PSI |

Do not fill in synthetic numbers. Record results from actual runs and save kernel version, page size, THP status, and cgroup limits so others can reproduce them.

## 12. Interpreting Results

A reasonable result typically exhibits these traits:

- Before `fork()`, first writes to each page can generate many minor faults from demand allocation/zero-fill.
- `fork()` creates additional page tables and shares pages without immediately copying all physical data.
- After `fork()` but before writes, each process's RSS can appear large while PSS splits shared pages.
- When the child writes to each page, minor faults increase as the kernel handles COW; `Private_Dirty` and total PSS tend to rise.
- Major faults typically do not rise much in the basic COW exercise because data is already resident.
- As memory pressure rises, reclaim, swap, and PSI can increase; operation time may lengthen even though the number of bytes written is unchanged.

If results differ from predictions, check:

- Did the program actually write to every page, or did the compiler optimize operations away? Use `volatile` and verify page count.
- Does the kernel use THP or a different page size?
- Is another process generating memory pressure?
- Is the mapping `MAP_PRIVATE` anonymous as in the example?
- Are metrics sampled during the exact before/after child-write intervals?
- Is the tool counting faults for the parent, the child, or the entire command?
- Does the cgroup or container have separate memory/swap limits?

## 13. Distinguishing COW, Demand Paging, and Swap

Three mechanisms can appear together yet solve different problems:

| Mechanism | When does it happen? | Work performed by the kernel |
|---|---|---|
| Demand paging | Page is accessed for the first time or is not resident | Allocate/read page and set up page table |
| Copy-on-write | Process writes to a page shared under COW | Allocate private page, copy data, and update mapping |
| Swap-in | Process accesses an anonymous page that was swapped out | Read page from swap back into RAM and update mapping |

Demand paging can produce minor faults if pages are zero-filled or data is already in RAM; it can produce major faults if a file read is needed. COW typically produces minor faults if the source page is resident, though it can hit I/O if relevant data is no longer resident. Swap-in typically requires I/O and can be accounted as major faults.

## 14. Trade-offs and Related Optimizations

### When does COW save memory?

COW is useful when the child reads most of the inherited data—for example, `fork()` followed quickly by `exec()` of a new program. Many pages can be skipped or shared until modified. If both parent and child write to almost the entire memory region, the savings shrink because the kernel has to create many copies.

### THP and page size

Transparent Huge Pages can map large regions with large pages, reducing TLB pressure and page table entries. However, observed COW granularity and fault counts may differ from base pages. The kernel may split huge pages or copy at a larger granularity depending on the case. When analyzing, check `AnonHugePages` in `smaps` or THP settings if necessary.

### Overcommit and lazy allocation

Successful `mmap()` or `malloc()` does not necessarily mean all physical RAM was allocated immediately. Linux can overcommit and allocate pages only when touched. Thus, measuring after an allocation call yet before writing can show VSZ increasing without a corresponding rise in RSS.

### Avoid optimizing a single number

Reducing minor faults does not always make a program faster; it can trade off against higher memory usage. Reducing RSS can increase page faults if the working set is continually reclaimed. Increasing page size can cut TLB misses yet increase waste or COW overhead. Measure latency, throughput, PSS, swap, PSI, and faults together.

## 15. Common Pitfalls During Practice

**Assuming `mmap()` already allocated all RAM.** Virtual address mappings may be established upfront; physical pages are normally allocated when touched.

**Assuming `fork()` copies all memory immediately.** The kernel typically uses COW to defer copying until the first write.

**Assuming every page fault is a bug.** Demand paging and COW trigger valid page faults handled by the kernel.

**Assuming minor faults have zero cost.** Minor faults need no storage I/O yet still require kernel handling, page table updates, or page copying.

**Assuming major faults are always hardware errors.** A major fault is a statistical category for faults requiring I/O; it can be normal behavior when loading files or swapping in.

**Assuming parent RSS + child RSS equals actual physical RAM.** Shared pages may be counted in both processes' RSS; PSS is more useful for attribution.

**Assuming every COW fault is one 4 KiB page.** THP and architecture page sizes can change granularity.

**Assuming low `free` always means imminent OOM.** Linux uses RAM as cache; inspect `MemAvailable`, PSI, swap, reclaim, and cgroup limits.

**Assuming OOM only occurs when the whole host runs out of RAM.** A memory cgroup can trigger OOM inside a process group even while the host still has memory.

## 16. Investigation Workflow When an App Has Abnormal Memory Growth

When a service experiences rising RSS or slows down from memory pressure, follow this workflow:

1. **Identify scope:** one process, one container/cgroup, or the whole host?
2. **Inspect mappings:** check `/proc/PID/maps`, `smaps`, or `smaps_rollup` to classify anonymous, file-backed, shared, and private pages.
3. **Measure faults:** use `getrusage()`, `pidstat`, `perf`, or `/usr/bin/time -v`; separate minor and major faults.
4. **Check fork/COW:** determine whether child processes are spawned while holding large memory regions and how many pages children write.
5. **Check reclaim/swap:** inspect `vmstat`, `/proc/meminfo`, `VmSwap`, and cgroup memory stats.
6. **Measure PSI:** check whether the process is stalled by memory pressure.
7. **Check limits:** read `memory.high`, `memory.max`, and `memory.events` of the corresponding cgroup.
8. **Correlate timelines:** align page fault, I/O, and scheduler events with application latency.
9. **Test changes in a controlled environment:** shrink the working set, adjust worker spawning, or tune memory limits, then re-measure.

The goal is to identify whether the problem stems from initial allocation, post-fork COW, working set exceeding RAM, swap, cgroup limits, or another cause. Never disable swap, toggle THP, or change memory limits in production based on a single measurement.

## 17. Self-Check Questions

1. Why can `fork()` create a child process faster than copying all RAM immediately?
2. If the child only reads inherited pages, why does COW usually avoid copying data?
3. Why can a write fault on a COW page be handled without sending `SIGSEGV`?
4. Why can minor faults jump sharply in the experiment while major faults stay near 0?
5. Why can parent RSS plus child RSS exceed the physical RAM the data region actually occupies?
6. How does PSS change when a shared page is split into two private pages?
7. How does `memory.high` differ from `memory.max`?
8. Why are `MemAvailable` and PSI usually more informative than looking at `MemFree` alone?
9. Is a major page fault necessarily an application bug? Explain.
10. If COW increases PSS and minor faults, is that sufficient to conclude `fork()` is the sole cause of a slowdown?

### Answer hints

- COW defers copying until a write occurs, allowing read-only pages to remain shared.
- Reads do not violate COW permissions; writes trigger a fault so the kernel creates a private copy.
- COW on resident pages is usually resolved by allocating/copying in RAM, making it a minor fault.
- RSS counts shared pages for each process; PSS apportions shared pages proportionally.
- `memory.high` induces reclaim/throttling pressure; `memory.max` is a hard limit that can lead to OOM if enough memory cannot be reclaimed.
- Major faults can be normal demand paging or swap-in activity; inspect the cause and latency.
- Correlate working set, swap, PSI, I/O, scheduler, and workload before attributing performance bottlenecks.

## Key Takeaways

A page fault is a mechanism for the kernel to handle unready memory mappings or permission transitions; it is not by default a program error. Minor faults are typically resolved without storage I/O, whereas major faults typically require reading data from a file or swap. After `fork()`, copy-on-write allows parent and child to share pages until one writes; a valid write fault causes the kernel to allocate a private copy and update page tables. RSS can count shared pages across multiple processes, while PSS apportions shared usage. Under memory pressure, the kernel reclaims page cache, swaps anonymous pages, delays allocations, or triggers OOM within host/cgroup scopes. To understand behavior accurately, combine fault counts, RSS/PSS, swap, PSI, cgroup events, and execution time in a controlled experiment.
