# Private Memory, Shared Regions, and Copy-on-Write

## 1. Why Understand Private Memory and Shared Memory?

An application can create multiple processes to handle work in parallel. Each process needs private memory so its data cannot be arbitrarily overwritten by other processes. Yet processes still sometimes need to read a large dataset together, exchange results, or spawn a child process without immediately copying all of the parent process's memory.

Operating systems and memory management hardware provide several mechanisms for these needs: **private address spaces**, **shared memory mappings**, and **copy-on-write (COW)**. They are related yet solve different problems:

- Private memory establishes protection boundaries and independent state between processes.
- Shared memory regions allow multiple processes to access the same deliberately configured data region.
- COW allows multiple parties to temporarily share memory pages, then create a private copy when one party actually writes.

This lesson belongs to the **Memory Layout** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtime independent of programming language. Runtime in this lesson refers to the runtime of **programs and software in general**, not tied to any single programming language. These principles apply to native processes, virtual machines, system services, and managed execution environments.

**Main idea:** "private" and "shared" primarily describe access semantics and memory mapping behavior. They do not simply mean each process always has a separate physical RAM bank or every region at the same address is the same object.

## 2. Process Address Space

A **process** typically has its own **virtual address space**. The addresses used by the process's code are interpreted through memory mapping tables managed by the operating system and supported by hardware.

An address space may contain multiple regions:

| Conceptual region | Typical contents | Characteristics |
| --- | --- | --- |
| **Program code (text/code)** | Machine instructions or loaded code regions | Typically has read and execute permissions; read-only code pages can be shared across processes |
| **Static data (data/BSS)** | Global variables or data living for the program lifetime | May have read-only and writable portions |
| **Heap** | Dynamically allocated objects/memory regions | Lifetime does not necessarily match a single function call |
| **Thread stack** | Call state, local variables, and temporary data | Each thread normally has its own stack |
| **Memory mappings** | Libraries, files, shared memory, or device memory | Permissions and sharing behavior depend on mapping type |

This is a generalized model; actual layout depends on OS, architecture, loader, and runtime. A process may have many separate mapped regions rather than just a single contiguous block per data type.

### Virtual Addresses Are Not RAM Addresses

Two processes can use the exact same virtual address value, such as `0x400000`, yet that address in each process can map to two different physical pages. Conversely, two processes can map different virtual addresses to the same physical page when the OS sets up a shared region.

```text
Process A address space           Process B address space
0x400000 ──┐                      0x700000 ──┐
           │                                  │
           v                                  v
      Physical page P                    Physical page Q
      (private to A)                      (private to B)

0x500000 ──┐                      0x900000 ──┐
           │                                  │
           +──────────────┐  ┌────────────────+
                          v  v
                    Shared physical page S
```

The diagram illustrates both cases: separate virtual addresses mapping to private physical pages, and different virtual addresses mapping to the same shared physical page. Read/write/execute permissions are checked according to the mapping and platform protection mechanisms.

## 3. Private Memory: Each Process Has Independent State and Protection Boundaries

**Private memory** is a memory region with private access semantics for one owning process or execution context. In the common virtual memory model, a process can only access validly mapped addresses in its own address space according to permissions granted by the system.

For example, processes A and B both have a variable `counter` at the same virtual address. If each process maps that variable to a private physical page, A changing `counter` does not alter B's `counter`.

```text
Process A                          Process B
counter = 10                       counter = 10
    |                                  |
    v                                  v
Private page A                     Private page B

A writes counter = 11
    |
    v
Private page A: 11                 Private page B: 10
```

### What Does Private Memory Provide?

- **Data isolation:** another process cannot directly read or write a private region merely by guessing a virtual address.
- **Fault containment:** a memory write bug in one process usually does not directly overwrite another process's private regions.
- **Independent execution space:** the same binary can be loaded into multiple processes with separate data and state.
- **Permission management:** the OS can grant different mapping permissions per region and per process.

### Private Does Not Mean Never Shared

A process's address space is private, yet inside it there can still be mappings to shared physical pages. For instance, multiple processes can share read-only code pages of a library. A process can also explicitly map a shared memory region.

Therefore, distinguish:

- **Private address space:** each process has its own mapping and protection context.
- **Private physical page:** a page mapped by only one entity or having independent content.
- **Private mapping semantics:** writes by a process do not alter the view seen through other mappings under that mapping type's contract.

These three are related but not identical.

## 4. What Is a Shared Memory Region?

**Shared memory** is a data region configured so that multiple processes or execution components can access the same physical content or the same jointly managed memory object.

A shared memory region can be created using OS APIs, file mappings, IPC mechanisms, runtime-managed shared memory, or equivalent platform mechanisms. Each process typically maps that region at its own virtual address; those addresses do not need to match.

```text
Process A                         Process B
virtual address 0x500000          virtual address 0x900000
        |                                  |
        +---------------+  +---------------+
                        v  v
                 Shared memory region
                 ┌────────────────────┐
                 │ shared counter = 5 │
                 │ shared queue      │
                 └────────────────────┘
```

If A writes a new value into the shared region, B can observe that change when accessing the corresponding region, subject to system synchronization and memory consistency rules.

### Use Cases for Shared Memory

- Exchanging large data blocks between processes without copying multiple times over sockets or pipes.
- Sharing caches, lookup tables, or common state.
- Connecting producer and consumer via an in-memory ring buffer or queue.
- Sharing data between a coordinator process and workers.
- Sharing data pages across components of a service running on the same host.

### Shared Memory Does Not Provide Synchronization Automatically

Two processes writing to the same data region can overwrite each other or read partially written state without synchronization rules. Shared memory only establishes shared access capability; it does not automatically solve race conditions, memory ordering, or data structure consistency.

## 5. Distinguishing Private Memory and Shared Memory

| Criterion | Private memory | Shared memory |
| --- | --- | --- |
| **Purpose** | Keep private state and isolate access | Exchange or maintain shared data |
| **Accessors** | By owning context and granted permissions | Multiple processes/components mapped or authorized |
| **Virtual address** | Belongs to the process's address space | Each process may map the same region at different addresses |
| **Physical page** | May be private; may also use sharing/COW underneath | Usually references the same shared pages or memory object |
| **Writing data** | Changes private view per private semantics | Changes can be observed by other parties |
| **Synchronization** | Usually less inter-process contention | Requires mutexes, semaphores, atomics, or proper coordination protocols |
| **Lifetime** | Usually tied to process or allocation region | Requires rules for creating, opening, closing, reclaiming, and handling owner death |
| **Risks** | Internal bugs, memory leaks, dangling access | Race conditions, inconsistent data, unauthorized access |

A real-world program usually uses **both**: most business data is private; specific regions are deliberately shared for communication or optimization.

## 6. What Is Copy-on-Write (COW)?

**Copy-on-write (COW)** is a technique that defers creating a copy of data until a party actually needs to modify that data. Initially, multiple entities can reference a single page or data region. The system protects that region from direct writes; when an entity attempts to write, the system creates a private copy for the writer and lets the operation proceed on the copy.

The goal of COW is avoiding unnecessary data copying. If parties only read, they can continue sharing the original data copy.

### Idea Across Three Points in Time

```text
T0 — Before any write
Process A ──┐
            ├────> Physical page P (shared, read-only for COW)
Process B ──┘

T1 — A attempts to write to page P
Process A ──> Page fault / COW handling
Process B ──> Physical page P

T2 — After COW handling
Process A ─────> Physical page P-A (private copy, writable)
Process B ─────> Physical page P   (original)
```

The diagram shows two processes sharing a page prior to a write; after A writes, A uses a private copy while B keeps using the original page. COW can apply to many entities and many pages, not just two processes.

## 7. How Does COW Work at the Memory Page Level?

In a virtual memory system supporting COW, a common mechanism unfolds as follows:

1. **Set up shared mapping:** two or more page tables reference the same physical page.
2. **Mark write permissions:** COW mappings are placed in a state disallowing direct writes, even though the region's logical semantics permit the process to modify its own data.
3. **Process executes a write instruction:** CPU/MMU detects that current write permission disallows it and raises a page fault or corresponding protection exception.
4. **OS kernel identifies COW:** the handler checks whether the page is a valid copy-on-write case.
5. **Create private page:** the system allocates a new physical page and copies the old page's contents to the new page.
6. **Update mapping:** the writing process's page table is updated to point to the new page with appropriate write permission.
7. **Resume instruction:** after handling succeeds, the write instruction can be re-executed on the private page.

```mermaid
sequenceDiagram
    participant App as Process A
    participant CPU as CPU / MMU
    participant Kernel as OS Page Fault Handler
    participant RAM as Physical Memory
    App->>CPU: Write to COW-marked page
    CPU->>Kernel: Write protection page fault
    Kernel->>Kernel: Verify mapping is valid COW
    Kernel->>RAM: Allocate new page and copy contents
    RAM-->>Kernel: New private page
    Kernel->>Kernel: Update page table and write permission
    Kernel-->>CPU: Finish fault handling
    CPU-->>App: Resume write instruction
```

The diagram depicts one common implementation path. Details can vary by architecture, OS, mapping type, and page state. If allocating a new page fails, the system may report an error or terminate the operation per resource policy.

### A COW Fault Is Not Necessarily a Program Bug

A page fault can be a normal mechanism for the OS to handle COW. It is not like an invalid access rejected permanently. Once the OS creates the private page and updates permissions, the original instruction can proceed successfully.

## 8. COW and Creating Child Processes

An application can spawn a child process from a parent process. Copying all memory contents immediately would cost time and memory, especially when the child only needs to read or modifies only a small portion.

Some operating systems use COW during process creation:

1. The parent process has mapped data pages.
2. The child process is created with a corresponding logical address space.
3. Initially, parent and child can both reference existing physical pages.
4. Eligible pages are protected using COW.
5. When parent or child writes to a page, the system creates a private copy for the writer.

```mermaid
flowchart TD
    P["Parent process: pages A, B, C"] --> FORK["Spawn child process"]
    FORK --> SHARE["Parent & child both map A, B, C via COW"]
    SHARE --> READ{"Read-only?"}
    READ -->|"Yes"| SAME["Continue sharing pages"]
    READ -->|"Parent writes B"| CP["Create private B-parent"]
    READ -->|"Child writes C"| CC["Create private C-child"]
    CP --> RESULT["Unwritten pages remain shared"]
    CC --> RESULT
```

The key point is that **not all heap and data must be copied immediately when spawning a child process**. Page copying is typically deferred until a write occurs. However, spawning a process still incurs overhead for setting up process structures, page tables, metadata, and other resources; it is not completely free.

### Example

Suppose a parent process has 100 MiB of data pages. After spawning a child:

- If both only read, most pages can remain shared.
- If the child writes 5 MiB of data scattered across various pages, only written pages need to split via COW.
- If the child writes nearly all data, the initial copy-saving benefit diminishes and the system eventually allocates close to full private capacity.

These numbers are illustrative only. COW operates at page granularity and metadata granularity, not strictly by the exact bytes the program modifies.

## 9. How COW Differs from Eager Copying

| Criterion | Eager copy | Copy-on-write |
| --- | --- | --- |
| **Copy timing** | Immediately when duplication is requested | When a write operation requires separating data |
| **Initial cost** | Spends time and memory copying data | Usually lower if data is not written yet |
| **Read-only case** | Still pays copy cost if full copy was made | Can keep sharing without copying pages |
| **On write** | Each copy already has its own data region | May raise page fault, allocate page, and copy |
| **Independence** | Copy has separate data right upon completion | Has separate semantics on write despite initial page sharing |
| **Runtime complexity** | Simpler mechanism at write time | Must track page permissions, handle faults, and update mappings |

### COW Is Not Shallow Copy or Deep Copy in the Data-Structure Sense

Shallow copy and deep copy describe how object structures and child objects are duplicated under data semantics. Memory-page-level COW concerns **when physical pages are separated on write**. A system may use COW to efficiently implement a form of logical copy, yet the two terms are not interchangeable.

For example, a structure holding pointers to other objects can be logically shallow-copied; page-level COW does not automatically decide which child objects should be deep-copied.

## 10. COW and Private/Shared File Mappings

A file can be mapped into a process's address space. Depending on mapping mode, writes have different semantics:

- **Shared mapping:** changes are written to the shared region and can be seen by other processes; for file mappings, changes can be written back to the file per OS rules.
- **Private mapping:** the process's changes are kept private; the system may use COW to avoid copying pages until an actual write occurs.

Conceptual example:

```text
File data
   |
   +---- Shared mapping in Process A
   |          |
   |          +-- A writes -> shared view can change for B
   |
   +---- Private/COW mapping in Process B
              |
              +-- B writes -> B receives private page
```

Not every change in a shared mapping is written to the storage device immediately. Caching, write synchronization, flushing, and consistency rules depend on the OS, filesystem, and API. "Other processes see changes" also depends on memory synchronization and observation timing.

## 11. How Does Shared Memory Need Synchronization?

When multiple processes read/write a shared region concurrently, you must ensure they do not observe intermediate states or overwrite each other unintentionally.

Common mechanisms:

| Mechanism | Role |
| --- | --- |
| **Inter-process mutex** | Ensures a critical section is accessed exclusively by one party at a time |
| **Semaphore** | Coordinates how many entities may proceed or signals events |
| **Atomic operation** | Performs operations on shared values with supported atomicity |
| **Condition/event** | Notifies that a condition or state has changed |
| **Protocol/ownership** | Defines which party can read/write each region and when ownership transfers |

Producer-consumer example:

```text
Producer process                    Consumer process
       |                                    |
       | writes item to shared queue        |
       v                                    |
   [Shared queue]                           |
       |                                    |
       +---- signal "item available" ------>|
                                            v
                                      reads item from queue
                                            |
                                      updates read index
```

If the producer updates data without updating queue state in the proper order, the consumer may read incomplete data. Appropriate synchronization primitives and memory ordering rules are required.

### Race Condition

Suppose two processes both read `counter` as 10, both increment to 11, and both write back. The final result can be 11 instead of 12 because the increment was not atomic. This is an example of a **lost update**.

Shared memory makes exchange faster, yet does not automatically make read-modify-write operations atomic. Locks or atomic operations must be chosen as required.

## 12. Access Permissions and Security of Shared Regions

Shared memory expands data boundaries: a bug or untrusted component can alter data used by another party.

When designing shared memory, determine:

- **Who can create the region?** Which process has permission to initialize and set its size?
- **Who can open/map it?** Are identity, permissions, or namespaces verified?
- **Who can read/write?** Can consumers be given read-only access and producers write access?
- **Who owns the lifetime?** Which component is responsible for closing/reclaiming it?
- **Is data validated?** Does the receiver validate structure, size, and state before use?
- **Is sensitive data involved?** Must it be zeroed or access restricted after the session ends?

Do not grant write permission over the entire shared region to every process if only certain parties need to update it. Partitioning data regions, separating producer/consumer roles, and using validation protocols reduce risk.

### Process Dying While Holding a Lock

If a process dies while holding a mutex or mid-update on a data structure, other processes can hang or observe a broken state. Some primitives support detecting a dead owner; the application still needs recovery procedures and invariant restoration. Do not assume the OS can automatically repair corrupted shared-memory structures.

## 13. Costs and Performance of COW

COW reduces initial copy cost when many pages remain unmodified, shifting part of the cost to write time.

### Potential Costs

- Page fault on first write to a COW page.
- Allocating a new physical page.
- Copying page contents, usually the whole page even for a small modification.
- Updating page tables and potentially handling TLB invalidation.
- Rising memory usage as many pages are written across separate copies.
- Latency spikes in write-heavy workloads right after creating copies.

### When Is COW Beneficial?

- Child processes mostly read parent process data.
- Snapshots are taken while most pages remain unchanged.
- Multiple instances share read-only base data.
- Logical copies are created frequently while only a small fraction of data is modified.

### When Do Benefits Diminish?

- Immediately after copying, all parties write to most pages.
- Pages hold frequently changing data, triggering constant COW splits.
- The system lacks RAM, causing new page allocations to trigger memory pressure or swap.
- Page-fault/copy overhead degrades latency on critical write paths.

**COW does not make copying vanish; it defers it and applies it only to parts that need separation.**

## 14. COW and Shared Library Memory

Multiple processes can load the same library. Read-only code pages can be mapped as shared because no process is permitted to alter that code content. Data regions that need per-process modifications can be mapped privately and use COW or an equivalent mechanism.

```text
Process A                    Process B
  code mapping                 code mapping
       |                            |
       +------------+  +------------+
                    v  v
             Shared read-only code page

  writable data mapping       writable data mapping
       |                            |
       v                            v
   Private data A              Private data B
```

This lets multiple processes execute the same library code while keeping separate state data. However, exact mappings depend on binary format, loader, page permissions, and OS.

## 15. Measuring Private Memory and Shared Memory

System tools can report different memory metrics. Understand how they are calculated before summing numbers across multiple processes.

| Metric | General meaning | Note |
| --- | --- | --- |
| **Virtual size (VSZ/VIRT)** | Total virtual address space mapped or reserved | Not equal to physical RAM in use |
| **Resident set size (RSS)** | Pages currently present in RAM for the process | Can count shared pages in every process |
| **Private dirty** | Private pages written and needing separate retention | Useful for seeing actual private memory |
| **Shared clean** | Shared pages not modified in a way requiring a private copy | Often library code or other shared pages |
| **Proportional set size (PSS)** | Proportionally apportions shared pages among using processes | Helps estimate memory attributable to each process |

For example, if one 4 KiB physical page is mapped into four processes, each process's RSS may count 4 KiB. Summing RSS yields 16 KiB even though only one physical page exists. PSS may apportion roughly 1 KiB per process under equal sharing; exact reporting depends on tool and OS.

Therefore, **do not mechanically sum RSS across processes to deduce the unique RAM consumed by an application**. Inspect private/shared metrics, PSS, or appropriate system-wide metrics.

## 16. COW in Snapshots and Other Systems

The COW idea is not limited to process creation. Several systems use similar techniques for snapshots:

- **VM memory snapshots:** multiple states can reference the same initial pages; pages split when the guest or system writes.
- **Filesystem/volume snapshots:** data blocks are shared until a version needs to modify a block.
- **Deployment image/layers:** multiple layers can share base data while changes are written to a separate layer.
- **Persistent/immutable data structures:** new versions share unchanged portions and create new nodes for changed parts.

These cases use the same idea yet **copy units and implementation layers differ**. Virtual memory COW usually operates per page; filesystem snapshots operate per block or storage unit; persistent data structures operate per logical node/branch.

Do not assume COW at one layer automatically guarantees COW at every other layer.

## 17. Commonly Confused Scenarios

### Scenario A — two processes with the same virtual address

Processes A and B both have virtual address `0x800000`. If their page tables map to two different physical pages, the data is private despite identical address numbers. To know whether memory is shared, inspect physical mappings/region rules.

### Scenario B — two processes with different virtual addresses

A maps shared memory at `0x500000`, while B maps the same region at `0x900000`. The two addresses differ yet can access the same physical region. Sharing cannot be determined merely by comparing address numbers.

### Scenario C — spawning a child process without RAM doubling

After spawning a child process, parent and child may share pages via COW. If the child only reads, many pages need no copying. RAM rises more sharply when one or both parties write to many pages.

### Scenario D — a process writes to a private mapping

If a private mapping uses COW, the process's changes are kept in private pages and do not alter contents seen via other mappings or write back to the source file under that mapping's semantics.

### Scenario E — shared memory gets corrupted data

Two processes access a queue in shared memory without proper synchronization. Even though memory is shared properly, the queue can still break due to race conditions. The issue lies in the synchronization protocol, not in whether mapping succeeded.

## 18. Diagnosis and Troubleshooting

| Symptom | Potential factor | What to inspect |
| --- | --- | --- |
| Memory jumps sharply after spawning many child processes | Many pages written, so COW creates private copies | Monitor private dirty, page faults, and write workload |
| Sum of per-process RSS exceeds actual RAM used | Shared pages counted in multiple processes' RSS | Inspect PSS, shared/private breakdown, and host totals |
| Data unexpectedly changes in another process | Shared memory region or aliasing | Check mappings, write permissions, and who can modify |
| Two processes overwrite each other's state | Missing synchronization in shared memory | Check mutexes/atomics, critical sections, and memory ordering |
| Page faults rise after fork/snapshot | COW faults when pages are first written | Check dirty page count, write scatter, and copy overhead |
| Process hangs using shared memory | Lock held, wrong wait protocol, or dead owner | Check lock status, timeouts, and owner recovery |
| Private data leaks between processes | Misconfigured mapping/permissions or shared region | Check page permissions, identity, and shared region access rights |

### Investigation Procedure

1. Identify whether the data resides in a private mapping, shared mapping, or COW region.
2. Check which process created the memory region and which opened/mapped it with what permissions.
3. Determine whether page faults are demand paging, COW faults, or invalid accesses.
4. Measure RSS, private dirty, shared pages, and PSS instead of looking only at total VIRT.
5. Inspect synchronization and access ordering if multiple processes write concurrently.
6. Check lifetime: could the shared region be closed/reclaimed while a process still uses it?
7. Reproduce with read-only vs. write workloads to isolate COW costs.

## 19. Design Checklist

- [ ] Determine which data must be per-process private and which needs sharing.
- [ ] Choose an appropriate sharing mechanism: shared memory, file mapping, other IPC, or a data service.
- [ ] Define read/write permissions and identities permitted to map the shared region.
- [ ] Define synchronization protocols for any data that can be written concurrently.
- [ ] Identify ownership and lifetime of the shared region.
- [ ] Handle cases where a process dies mid-operation or while holding a lock.
- [ ] Evaluate write intensity to estimate COW benefits and costs.
- [ ] Check RAM pressure when many pages undergo copy-on-write.
- [ ] Use memory metrics separating private and shared during monitoring.
- [ ] Test on target OS and runtime rather than assuming all platforms share the same implementation.

## 20. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Each process has completely separate physical RAM." | Each process has a separate address space; physical pages may be shared or COW. |
| "Same virtual address means same data." | Each process's mapping can point to different physical pages. |
| "Different virtual addresses mean private data." | Multiple virtual addresses can map to the same physical page. |
| "Private mappings always have an immediate physical copy." | Some systems use COW and create private pages only on write. |
| "COW never copies data." | COW defers copying; write operations can trigger page copies. |
| "A page fault is always a fatal error." | A page fault can be a normal mechanism to load pages or handle COW. |
| "Shared memory automatically synchronizes writes." | Locks, atomics, semaphores, or proper protocols are required. |
| "Shared memory is always faster than all IPC." | Synchronization, contention, cache, and lifecycle management overhead can still be significant. |
| "COW always saves RAM." | If most pages are written, many copies must eventually be made. |
| "Process RSS values can be summed for unique RAM." | Shared pages can be double-counted; inspect PSS and private/shared metrics. |
| "Memory COW and deep copy are the same concept." | Page-level COW defers splitting memory regions; deep copy describes duplicating data structures. |

## 21. Self-Check

**Question 1.** Two processes share the same virtual address `0x500000`. Can we conclude they are accessing the same physical page?

**Question 2.** Two processes map the same shared memory at two different virtual addresses. Can they see each other's changes?

**Question 3.** After spawning a child process via COW, if both parent and child only read data pages, must everything be copied immediately?

**Question 4.** Process A writes to a page shared via COW. What usually happens before the write instruction proceeds?

**Question 5.** Why does shared memory need a mutex or atomic when multiple processes update a counter?

**Question 6.** A process has 100 MiB RSS, of which 60 MiB are shared pages. If you sum the RSS of four similar processes, can you conclude they consume 400 MiB of private physical RAM?

**Question 7.** A process writes to a private file mapping. Under COW-based private mapping semantics, is that change necessarily written to the original file?

**Question 8.** A system creates a memory snapshot, yet the subsequent workload writes to nearly all pages. How does the COW benefit change?

### Suggested Answers

1. **No.** Check the mapping tables; the same virtual address can point to different physical pages in each process.
2. **Yes.** If both map the same shared region, changes can be observed through the other mapping subject to synchronization and memory consistency rules.
3. **Not necessarily.** Pages can continue being shared; COW only splits a page when a write requires a private copy.
4. The CPU raises a page fault; the OS confirms the COW case, allocates a new page, copies contents, and updates the mapping/write permission.
5. Because read-modify-write operations can interleave, causing lost updates or inconsistent state; mutexes/atomics establish coordination rules.
6. **No.** RSS can double-count shared pages in each process; inspect PSS, private pages, and system-wide metrics.
7. **Not necessarily.** Under private mapping semantics, changes stay private to the process and do not alter the source file like a shared mapping.
8. Benefits diminish because many pages must be copied; COW overhead turns into page allocations and copies, potentially approaching eager copying.

## 22. Key Takeaways

When analyzing a memory region, ask:

1. **Which address space uses this region?** Which process's virtual address is it?
2. **Where does it map?** A private physical page, a shared page, or a page shared via COW?
3. **Who has read/write permissions?** Are mapping permissions and identities appropriate?
4. **What happens on write?** Writing directly to a shared region, modifying a private copy, or triggering a COW fault?
5. **Who handles synchronization and lifetime?** Are locks, atomics, ownership, and reclamation rules clear?

Private memory isolates state between processes; shared memory allows data exchange across a deliberately established region; copy-on-write defers splitting pages until a party needs to write. COW can reduce initial copy costs, yet does not eliminate write costs and should be evaluated against actual workloads.

For the **runtime of programs and software in general**, understanding these three mechanisms explains how multiple processes can share part of RAM while preserving private state, why spawning a child process does not require copying all data immediately, and why shared memory requires synchronization as well as permission controls. This is foundational for analyzing how operating systems, runtimes, and programs coordinate memory management.
