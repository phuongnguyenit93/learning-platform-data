# Copy-on-Write and Its Relationship to Process Creation

## 1. Why does process creation relate to virtual memory?

When a program needs to create a child process, the operating system must give the new process an execution environment: CPU state, an address space, memory mapping tables, scheduling metadata, and related resources. Copying the entire memory contents of the parent process immediately could make process creation very expensive, especially when the parent holds a large heap while the child only needs to invoke another program and replace its memory image.

**Copy-on-write (CoW)** solves this problem by deferring data copying until one side actually writes to a region that needs a private copy. After process creation, parent and child can initially reference the same physical pages. When one side writes to a shared private page, the operating system creates a copy for the writer and updates its memory mapping.

This mechanism is especially important in the Unix-style process creation model, where the **`fork()`** call creates a child process from the parent's state. It is also used in other scenarios such as private memory mappings, memory snapshots, and certain data cloning mechanisms.

In **Computer Science System Foundations**, CoW connects virtual memory, page tables, page faults, processes, system calls, caches, and performance. Understanding CoW explains why `fork()` can be much faster than copying all of RAM, while also showing why subsequent writes still carry a cost.

## 2. How does fork() create a child process?

On Unix-like operating systems, `fork()` creates a child process that is almost a logical duplicate of the calling process. After `fork()` succeeds, both processes continue executing from the point right after the call, each with its own PID and control flow.

The return value distinguishes the two sides:

- In the parent process, `fork()` returns the child's PID.
- In the child process, `fork()` returns 0.
- If process creation fails, the parent receives -1 and `errno` describes the error.

Example:

~~~c
pid_t pid = fork();

if (pid < 0) {
    /* Process creation failed. */
} else if (pid == 0) {
    /* Child process branch. */
} else {
    /* Parent process branch; pid is the child's PID. */
}
~~~

Parent and child have separate virtual address spaces under process semantics. If the parent assigns a global variable after `fork()`, the child does not automatically see that change; if the child writes its own variable, the parent does not see that change either. CoW is the mechanism that realizes this independence without copying every data page at `fork()` time.

The execution order of parent and child is not guaranteed by `fork()` alone. The scheduler may run the parent first, the child first, or alternate between them. If a specific order is required, the program must use `wait()`, `waitpid()`, pipes, signals, or an appropriate synchronization mechanism.

## 3. Common misconception: fork() immediately copies all of RAM

One might naively imagine that `fork()` creates a complete physical duplicate of the parent process. However, interpreting that as the operating system immediately copying every byte in the heap, stack, and all data regions to new RAM does not match common CoW implementations.

Instead, the operating system typically:

1. Creates child process management structures.
2. Creates a separate address space and page tables for the child.
3. Copies or sets up the necessary page mapping entries.
4. Lets parent and child reference existing physical pages for regions eligible for CoW sharing.
5. Marks private writable mappings so that subsequent writes raise a page fault.
6. Copies page contents only when one side actually writes while the page is still shared.

Thus, CoW defers copying **page data contents**. It does not mean `fork()` is completely free or creates no new structures. Page tables, process metadata, kernel state, and other management structures still must be set up.

## 4. Physical pages shared after fork()

Suppose the parent process has three virtual data pages:

~~~text
Parent process address space
Virtual page       Physical page
+-----------+      +-------------+
|    V0     | ---->|     P0      |
+-----------+      +-------------+
|    V1     | ---->|     P1      |
+-----------+      +-------------+
|    V2     | ---->|     P2      |
+-----------+      +-------------+
~~~

After `fork()`, the child process has its own address space. Its corresponding mappings may initially point to the same physical pages:

~~~text
Parent process                 Child process
Virtual -> Physical            Virtual -> Physical
V0 ---------> P0               V0 ---------> P0
V1 ---------> P1               V1 ---------> P1
V2 ---------> P2               V2 ---------> P2

P0, P1, P2 are referenced by both processes.
Private writable pages are managed via CoW.
~~~

Two processes having identical virtual addresses does not mean they share the same address space. Each process has its own page table; the two page tables merely map corresponding virtual addresses to the same physical pages.

For read-only code pages, sharing physical pages is normal and requires no copying during execution. For private writable data regions, the operating system can use CoW to ensure one process's modifications do not affect the other.

## 5. Page tables and write permissions in CoW

The CPU translates virtual addresses through the TLB and page tables. A page-table entry (PTE) describes which physical frame a virtual page maps to along with permissions such as read, write, and execute.

When parent and child share a private writable page, the operating system typically sets up mappings so direct writes to the shared page are disallowed. Depending on the architecture and operating system, CoW state can be represented via PTE permissions and page management metadata.

If a process attempts to write, the CPU raises a page fault due to a write permission violation. The kernel checks the cause. If it is a valid write to a CoW page, the kernel handles it by allocating a new page or optimizing if only one reference remains.

Key point: a page fault is not always a program bug. A page fault is a hardware mechanism notifying the kernel that a memory access needs handling; it can be a normal part of demand paging or CoW.

## 6. What happens when one side writes to a CoW page?

Suppose parent and child both reference page P1. The child process writes to a variable residing in that page.

High-level flow:

1. The child's write instruction accesses a virtual address within P1.
2. The current PTE does not allow direct writes because the page is shared under CoW.
3. The CPU raises a page fault and transfers control to the kernel.
4. The kernel verifies this is a valid write to a CoW private memory region.
5. The kernel allocates a new physical frame.
6. The kernel copies the contents of the old page to the new frame.
7. The kernel updates the child's PTE to point to the new frame and enable writes.
8. The child's reference to the old page is decremented; the parent still points to the old page.
9. The kernel handles necessary TLB consistency requirements and resumes the write instruction.

~~~mermaid
flowchart TD
    A["Parent and child both map page P1"]
    B["Child executes write instruction"]
    C["Page fault because CoW page is not writable"]
    D["Kernel checks private mapping"]
    E["Allocate new frame and copy contents of P1"]
    F["Update child PTE to P1-copy"]
    G["Child writes to private copy"]
    H["Parent continues using original P1"]
    A --> B --> C --> D --> E --> F --> G
    F --> H
~~~

After this operation:

~~~text
Parent process                 Child process
V1 ---------> P1               V1 ---------> P1-copy

P1       : old data            P1-copy : modified copy
~~~

Parent and child observe their own values. The old physical page is retained until no mappings or references still need it.

## 7. What if only one process references the page?

Not every CoW write page fault requires copying data. In the time following `fork()`, one process might exit or unmap the region, leaving the page with only one relevant reference.

If the kernel determines the page is no longer shared with any mapping needing preservation, it can simply restore write permission and continue without copying the entire page contents. This is an important optimization.

The exact decision depends on page management metadata, mapping type, and kernel rules. Do not assume every CoW page fault always allocates a new frame.

## 8. Copy granularity: typically a page, not a byte

Virtual memory CoW typically operates at page granularity. A common page size may be 4 KiB on many configurations, though systems can support other sizes, including huge pages.

Suppose a 4 KiB page holds multiple variables. If a process modifies only one byte in a shared page, the kernel generally must split ownership at the whole-page level: allocate a new page and copy the old page's contents before performing the write.

Therefore:

- Writing one byte can incur the cost of copying an entire page.
- Subsequent writes to the same page after the first split usually do not require re-copying for that mapping.
- Writing across many different pages can generate many page faults and many copies.
- A large data region that remains read-only after `fork()` can continue to be shared.

This explains why read-mostly workloads after `fork()` utilize CoW well, whereas workloads writing scatteredly across most of memory can quickly trigger many copies.

## 9. Whether parent or child writes first follows the same rule

CoW is not exclusive to the child process. After `fork()`, either parent or child can be the first to write to a shared page.

For example:

- If the child writes first, the kernel creates a private copy for the child; the parent keeps the old page.
- If the parent writes first, the kernel creates a private copy for the parent; the child keeps the old page.
- If both sequentially write to the same page, each can end up with its own physical copy.

The semantics observed by the application are two private memory spaces. The order in which page faults occur only decides which physical page remains shared and which side receives a copy at that moment.

## 10. C example: modifying a variable in parent and child

The following program illustrates that ordinary variables have independent values in each process after `fork()`. Calling `fflush` before `fork()` avoids having buffered `stdout` data duplicated when both processes proceed.

~~~c
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>

int main(void) {
    int value = 10;

    if (fflush(stdout) == EOF) {
        perror("fflush");
        return 1;
    }

    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        value = 20;
        printf("child: value = %d\n", value);
        fflush(stdout);
        _exit(0);
    }

    int status;
    if (waitpid(pid, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    value = 30;
    printf("parent: value = %d\n", value);
    return 0;
}
~~~

Output takes the form:

~~~text
child: value = 20
parent: value = 30
~~~

The child changes its variable to 20. The parent retains its own value and later sets it to 30. `waitpid()` makes the parent wait for the child to finish before printing, so the order of the two lines in this example is deterministic.

The example illustrates private memory semantics. It does not prove that every variable starts on its own separate physical page; the operating system decides the mappings and splits pages only when needed.

## 11. Why does fork() often pair with exec()?

A common pattern in shells is:

1. The shell calls `fork()` to create a child process.
2. The child calls `execve()` or an `exec*` function to load a new program.
3. The parent continues managing the shell and usually calls `waitpid()` if it needs to wait for the command to finish.

`exec()` replaces the memory image of the current process with a new program: old mappings are replaced per `exec` rules, and a new stack, heap, and code region are set up. The process's PID remains unchanged.

~~~mermaid
sequenceDiagram
    participant S as Shell (parent)
    participant C as Child process
    participant K as Kernel

    S->>K: fork()
    K-->>S: Child PID
    K-->>C: Child starts after fork()
    C->>K: execve(program, argv, envp)
    K->>K: Replace child memory image
    K-->>C: Start new program
    S->>K: waitpid() (if waiting)
    C-->>K: exit()
    K-->>S: Child exit status
~~~

CoW makes the fork-then-exec pattern more efficient: if the child does not modify inherited data pages before `exec`, most old memory contents do not need copying. When `exec` succeeds, old mappings are replaced. Still, `fork` carries the cost of process creation and page table setup.

## 12. CoW does not mean fork() copies every kind of state the same way

`fork()` creates a child process with defined semantics for each resource type. Not everything is a private memory page handled like the heap.

Examples:

- **Address space:** parent and child have separate mappings under process semantics; private pages may use CoW.
- **PID:** the child gets a different PID.
- **File descriptors:** the child's descriptor table is created from the parent's state, yet corresponding descriptors usually refer to the same open file description.
- **Current working directory:** working directory state is inherited per OS rules.
- **Signal dispositions and other state:** inherited or adjusted per platform `fork` rules.
- **Threads:** in the POSIX model, only the thread calling `fork()` exists in the child process.

Therefore, you should not claim `fork()` simply shares RAM or that all resources are copy-on-write. CoW mainly describes how private memory pages are managed.

## 13. File descriptors: tables are duplicated, but open file descriptions can be shared

This is an important point when understanding `fork()` semantics.

After `fork()`, the child has descriptors matching those of the parent. However, two descriptors can refer to the same **open file description** in the kernel. State such as file offset and certain file status flags is shared through the open file description.

For example, if parent and child both read from an inherited file descriptor, one side's read can advance the file offset observed by the other. This differs from ordinary C variables on the heap or stack, which are isolated by private address space semantics and CoW.

If two processes need to read independently, the program can open the file separately in each process or use explicit-offset read APIs such as `pread()` when appropriate.

## 14. mmap(), MAP_PRIVATE, and MAP_SHARED

CoW does not appear only with `fork()`. Mapping files into memory via `mmap()` can use the same mechanism.

- **`MAP_PRIVATE`:** changes in the mapping are private to the process; writing to a page can trigger CoW and changes are not visible to other mappings. On Linux, changes through this mapping are not written back to the underlying file; POSIX leaves unspecified whether modifications propagate to the underlying file.
- **`MAP_SHARED`:** processes mapping the shared region can observe changes per mapping synchronization rules. This is how mapped memory shares data rather than private CoW.

If a process has a `MAP_PRIVATE` region and calls `fork()`, those private mappings continue with private semantics. `MAP_SHARED` regions remain shared; writes to them can be seen by other processes.

Do not use `MAP_PRIVATE` as a synchronization mechanism between processes. If shared state is needed, choose `MAP_SHARED` and design appropriate synchronization primitives such as process-shared mutexes or atomics guaranteed by the platform to work across processes.

## 15. How do COW and shared memory differ?

Both concepts can initially use shared physical pages, yet their goals and semantics differ.

| Characteristic | Copy-on-write | Shared memory |
|---|---|---|
| Goal | Maintain private contents when one side writes | Let multiple parties access a shared data region |
| On read | Can read the same physical page | Parties read the shared region |
| On write | Private page can be split and copied | Write modifies the shared region |
| Visibility | The other side does not see private changes | The other side can see changes |
| Synchronization | No sync needed merely to split private copies, though still needed for other resources | Synchronization required for concurrent accesses with dependencies |

CoW optimizes creating private copies from initial data. Shared memory optimizes exchanging data through a common memory region. Choosing the wrong model can cause logic bugs: an application expecting shared state using private mappings, or expecting isolated data using shared regions.

## 16. fork() in multi-threaded programs

In a multi-threaded process, `fork()` has an important POSIX limitation: the child process contains only the thread that called `fork()`. Other threads do not exist in the child, yet memory state may contain mutexes or synchronization structures left in an inconsistent or locked state at the moment of `fork()`.

For instance, another thread might hold an allocator mutex. After `fork()`, the thread holding that mutex does not exist in the child, yet the mutex may still be locked. If the child calls `malloc()` before `exec()`, it can deadlock.

Therefore, in a multi-threaded process, POSIX restricts safe operations in the child after `fork()` until `exec` succeeds: in principle, only async-signal-safe functions should be called before quickly calling `exec` or `_exit`. Avoid arbitrarily calling `malloc()`, `printf()`, logging, or library functions that may acquire internal locks.

If the goal is to spawn a new process to run another program, `posix_spawn()` is often a more convenient choice because it combines process creation and program loading, and implementations can optimize it per platform.

## 17. vfork() and why caution is needed

Some systems provide `vfork()` as a process creation variant intended for cases where the child immediately calls `exec()` or `_exit()`. During the interval before the child exits or execs, the parent may be suspended and the child shares an address space with the parent under `vfork()`'s specific contract.

Because of these tight semantics, the child must not arbitrarily modify the parent's data, return from the function containing the `vfork()` call, or perform disallowed operations. Misuse can cause undefined behavior under the relevant specification.

Do not treat `vfork()` as a general way to create processes faster. Use `fork()` or `posix_spawn()` according to requirements and platform documentation.

## 18. Costs of fork() despite CoW

CoW reduces how much data must be copied immediately during `fork()`, yet the operation still has costs:

- Creating process management structures and kernel state.
- Creating or duplicating page table structures.
- Traversing and setting up mappings for the address space.
- Updating PTE permissions to manage CoW.
- Managing page reference counts.
- Synchronizing TLBs or related structures as needed.
- Copying pages when writes occur.
- Managing file descriptor resources and process state.

For a process with a very large address space or many mappings, page table creation and traversal costs can still be significant even if almost no data pages are copied. Exact costs depend on the kernel, architecture, mapping count, page count, and workload.

## 19. When does CoW save memory and when does it not?

CoW helps when multiple parties read the same data and only a small portion is modified. For example:

- A parent process spawns multiple workers; workers mostly read shared initialization data.
- An analysis program has large data, and after `fork()` child processes only read.
- A child process calls `exec()` early, replacing the old address space before writing much.
- A memory snapshot preserves initial state while one side continues updating.

CoW helps less when most pages are written by multiple processes. Pages are gradually copied, actual memory usage can approach that of multiple private copies, plus page fault and copying costs.

For example, if both parent and child write to 90% of inherited pages, the system may have to create many copies. CoW deferred the cost rather than eliminating the memory needed to maintain two independent datasets.

## 20. CoW page faults and performance

A CoW page fault requires kernel handling before the write instruction resumes. If the page is in RAM, this is usually a minor fault: no storage read is needed, yet there is still kernel trap overhead, allocating or updating mappings, and potentially copying a page.

Costs can rise due to:

- Many pages being written for the first time after `fork()`.
- Page copies contending for memory bandwidth.
- Memory pressure making page allocation difficult.
- Many processes triggering faults in a short period.
- Huge page structures requiring handling or splitting per kernel policy.
- Mapping and TLB updates incurring overhead on multi-core systems.

Not every page fault is a CoW fault. Demand paging, accessing unloaded regions, permission errors, or invalid address accesses have different causes and handling.

## 21. Huge pages, NUMA, and implementation details

When a system uses huge pages or Transparent Huge Pages (THP), the mapping unit can be larger than a base page. If a huge page region is written under CoW, the kernel may need to copy the entire huge page or split it into smaller pages depending on the architecture, configuration, and situation.

On NUMA systems, a newly allocated page may reside on a different memory node from where the process runs. That affects locality and access bandwidth. Thus, an application spawning many processes and writing scatteredly across large memory can suffer both CoW overhead and remote NUMA access costs.

These are implementation details, not guarantees of the `fork()` API. When optimizing, measure on the target kernel, hardware, and workload.

## 22. COW and memory overcommit

Some operating systems allow allocating virtual address space larger than available physical RAM, assuming not every page will be used at once. `fork()` with CoW can make this more efficient because many pages are shared instead of immediately copied.

However, if a parent and many children write to most pages, actual RAM demand can climb quickly. The system may encounter memory pressure, reclamation, swapping, or allocation failures. On Linux, overcommit behavior depends on kernel configuration and policy; you should not infer that `fork()` succeeding guarantees enough RAM will exist to split every future CoW page.

Applications should handle resource errors, limit process counts, and control writes to inherited data.

## 23. Distinguishing memory CoW from filesystem reflinks

CoW is a broad idea: share data initially and create private copies on modification. In virtual memory, the unit is usually a page and the kernel updates page tables after a page fault.

Some filesystems support reflinks or copy-on-write clones. When copying a file with a reflink, two files can share data extents on storage; when one file is modified, the filesystem allocates private extents for the changed region according to its own mechanism.

The two mechanisms share the concept yet operate at different layers:

- Virtual memory CoW operates on pages, PTEs, physical frames, and page faults.
- Filesystem CoW/reflinks operate on blocks/extents, metadata, and I/O operations.
- Both must manage reference counts and handle writes to preserve private contents.
- Costs and copy granularity differ.

Do not confuse a reflink with a hard link. A hard link is another directory entry pointing to the same inode; a reflink creates a separate file that can initially share data extents.

## 24. How to observe CoW on Linux

Several tools can observe the effects of `fork()` and memory usage:

| Tool | Purpose |
|---|---|
| `ps -o pid,ppid,rss,vsz,stat,comm` | View PID, parent-child relationship, and basic memory figures |
| `/proc/PID/smaps` | View mappings, RSS, PSS, and per-region page statistics |
| `/proc/PID/status` | View `VmSize`, `VmRSS`, and process info |
| `time` or `perf stat` | Measure runtime and performance counters |
| `strace -f` | Observe `fork`/`clone`, `execve`, `wait`, and related system calls |

Parent and child RSS can both include shared physical pages, so summing RSS across two processes can double-count shared memory. PSS divides shared pages proportionally by reference count, making it more useful when estimating memory attributable to each process.

Metrics in `/proc` and `perf` depend on kernel version, permissions, and configuration. They aid observation rather than serving as a guaranteed interface for applications to infer every internal mapping.

## 25. Experiment: comparing reads and writes after fork()

You can design an experiment to observe CoW:

1. Allocate a large memory region and write data so pages are genuinely touched.
2. Call `fork()`.
3. In Experiment A, parent and child only read the data region.
4. In Experiment B, the child writes to every page in the data region.
5. In Experiment C, both parent and child write to corresponding pages.
6. Measure runtime, page faults, and PSS/RSS before and after each phase.

Predictions:

- Experiment A can continue sharing most physical pages.
- Experiment B creates private copies for pages written by the child.
- Experiment C can create private copies on both sides for pages written by both.
- Costs depend on page size, touched page count, available memory, and kernel policies.

When measuring, eliminate noise from page cache, swap, compiler optimizations, and other processes. Repeat multiple times with consistent configuration and compare identical workloads.

## 26. Common mistakes when using fork() and CoW

- **Assuming `fork()` immediately copies the entire heap:** private page contents are usually shared initially via CoW.
- **Assuming `fork()` has zero cost:** page tables and process structures still need setup.
- **Assuming parent and child share ordinary variables:** they have separate address spaces; private changes do not propagate to the other side.
- **Assuming a page fault is always a fatal error:** CoW faults can be normal operation.
- **Assuming every CoW write copies:** if a page has only one relevant reference left, the kernel may simply change permissions.
- **Confusing CoW with shared memory:** CoW creates private copies on write; shared memory lets parties observe the same state.
- **Confusing file descriptors with memory contents:** descriptors are duplicated yet can refer to the same open file description and share file offsets.
- **Calling arbitrary library functions in the child of a multi-threaded `fork()`:** internal locks may be held by threads that do not exist in the child.
- **Assuming `exec()` creates a new PID:** `exec` replaces the program image within the same process.
- **Assuming `vfork()` is equivalent to `fork()`:** `vfork` imposes very strict constraints on child behavior.
- **Ignoring RAM pressure:** multiple processes writing can cause CoW to create many copies and raise real memory usage.

## 27. Workflow for choosing and using process creation mechanisms

When a program needs to create a process, determine:

1. Do you need a copy of current state to continue processing, or just to run a new program?
2. Is the parent process multi-threaded?
3. Does the child need to read large initialization data from the parent?
4. Will the child write heavily to inherited memory regions?
5. Can inherited file descriptors share open file descriptions?
6. Is data sharing needed via `MAP_SHARED` or IPC?
7. Can `posix_spawn()` simplify fork-then-exec?
8. Are process counts and memory limits set to avoid CoW pressure?
9. Is `waitpid()` needed to reap child process status?
10. Have page faults, PSS, process creation time, and post-`fork()` write costs been measured?

Use `fork()` when creating a child from current state fits semantics. Use `exec()` when replacing the program image. Use shared memory or IPC when intentional data exchange is needed. Use `posix_spawn()` when the primary goal is launching another program and that API meets requirements.

## 28. Key takeaways

- `fork()` creates a child process with its own PID and separate address space under process semantics.
- CoW allows parent and child to initially reference the same physical pages for private memory regions.
- Each process still has its own page tables; identical virtual addresses do not mean a shared address space.
- Writing to a CoW page triggers a page fault so the kernel can split the page when needed.
- Copying typically occurs at page granularity, not byte granularity.
- If a page has only one relevant reference remaining, the kernel can avoid copying and simply restore write permission.
- CoW defers data copying cost; it does not eliminate process creation and page table setup costs.
- `fork()` often pairs with `exec()`; `exec` replaces the memory image while keeping the process's PID.
- Parent and child file descriptors can reference the same open file description, so file offsets may be shared.
- `MAP_PRIVATE` has private semantics and can use CoW; `MAP_SHARED` is used to share modifications.
- After `fork()` in a multi-threaded process, the child only has the calling thread; adhere to async-signal-safe limits until `exec` or `_exit`.
- CoW benefits read-heavy, write-light data; write-heavy workloads can generate many copies.
- RSS can double-count shared pages; PSS allocates shared memory proportionally.
- Virtual memory CoW and filesystem reflinks share the same concept yet differ in layer, data unit, and implementation mechanism.
