# Page Faults from Valid Accesses vs. Invalid Access Errors

## 1. A Page Fault Is Not Always a Program Bug

When the CPU executes an instruction to read, write, or fetch instructions from memory, the address used by the program is usually a **virtual address**. Memory management hardware (**MMU**) cooperates with the operating system to check mappings, access permissions, and locate the corresponding physical page. If the access cannot complete immediately under the current mapping state, the CPU may raise a **page fault** for the operating system to handle.

The word "fault" easily leads learners to assume the program did something wrong. In reality, a page fault can be a normal part of **demand paging**, on-demand data loading, copy-on-write, or stack growth. Once the OS finishes handling it, the CPU retries the faulting instruction and the program continues normally. Only when the access cannot be accepted or recovered does the OS report an error to the program or terminate the process.

This lesson belongs to the **Memory Layout** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of programming language. The focus is distinguishing **valid accesses where the page is not yet ready in RAM** from **invalid accesses or permission violations**, how the MMU and kernel handle them, and observable signs while a program runs.

| Concept | Meaning |
|---|---|
| **Virtual address** | Address used by program instructions within virtual address space |
| **Physical page/frame** | Page/page frame in physical memory |
| **Page table** | Structure mapping virtual addresses to physical pages along with state/permission info |
| **MMU** | Hardware performing address translation and memory access permission checks |
| **TLB** | Cache of address translations to speed up accesses |
| **Page fault** | Exception/trap raised when hardware cannot complete a memory access under the current mapping state |
| **Valid page fault** | Fault that the OS can handle legitimately, such as loading a page or creating a copy on write |
| **Invalid access/protection fault** | Access outside valid regions or violating permissions, unacceptable under the memory contract |

**A page fault is a hardware/OS-level event; a memory access error is a program-level outcome.** The two concepts are related but not identical.

## 2. How Does the CPU Check Memory Accesses?

### 2.1. Virtual Addresses and Page Mapping

Each process usually has its own **virtual address space**. When an instruction accesses an address, the CPU/MMU must determine which virtual page the address belongs to, which physical frame that page maps to, and whether the current operation has permission.

A virtual address is typically divided into:

- **Virtual page number (VPN):** the part identifying the virtual page.
- **Page offset:** the byte position within the page.

Example with a hypothetical 4 KiB page size:

~~~text
Virtual address
+--------------------------+----------------+
| Virtual page number      | Page offset    |
+--------------------------+----------------+
             |                     |
             v                     v
        Page table             Preserved
             |
             v
        Physical frame
+--------------------------+----------------+
| Physical frame number    | Page offset    |
+--------------------------+----------------+
~~~

A 4 KiB size is common across many systems, though not the only one. CPUs/OSes may support multiple page sizes, including huge pages or large pages. The diagram only illustrates the principle of address translation.

### 2.2. What Information Does a Page Table Entry Contain?

A **page table entry (PTE)** may contain:

| Information | Role |
|---|---|
| **Present/valid state** | Indicates whether the page is mapped in the state required by hardware |
| **Physical frame number** | Corresponding physical frame if a present mapping exists |
| **Read/write permission** | Controls read/write operations per configured permissions |
| **Execute permission** | Controls ability to fetch instructions from the page, e.g., NX/XN mechanism on supported architectures |
| **User/supervisor permission** | Distinguishes accesses from user mode vs. kernel |
| **Accessed/dirty state** | Records whether the page has been accessed or written, depending on architecture |
| **Software-defined bits/metadata** | May be used by the OS to manage page state when hardware allows |

A PTE does not only say "whether this address exists." It also participates in enforcing permissions, presence status, and memory attributes.

### 2.3. A TLB Miss Does Not Mean a Page Fault

The **TLB** caches recent address translations. If the address to access is not in the TLB, the CPU can perform a page-table walk to find the PTE. If the PTE is valid and permissions match, the access proceeds **without needing a page fault** on many architectures with hardware page-table walks.

Only when translation/checking encounters a state that cannot be handled directly under hardware rules does the CPU raise a page fault or corresponding exception. Some architectures have dedicated TLB miss handling, yet **a TLB miss is a translation cache miss**, whereas **a page fault is an exception requiring mapping/permission handling**.

## 3. Two Groups of Cases to Distinguish

A helpful perspective is to separate two questions:

1. **Are the address and operation valid in the process's address space?**
2. **Is the page present and ready in physical memory yet?**

| Situation | Address region/permissions | Physical page present? | Common outcome |
|---|---|---|---|
| Page mapped with permission | Valid | Yes | Access proceeds, typically no fault |
| Page valid but not yet loaded | Valid | No | Page fault handled by kernel, then retry |
| Valid page under copy-on-write, PTE currently read-only | Write permitted by logical mapping | May have shared page | Fault for kernel to create copy and update mapping |
| Address outside valid mapping regions | Invalid | No valid mapping | Unrecoverable fault, access error reported |
| Page mapped, operation violates permissions | Invalid for that operation | May exist | Protection fault, usually error reported |

Core point: **valid/invalid concerns permissions and the mapping contract; present/not-present concerns the current physical mapping state**. An address can be valid even when the page is not yet in RAM; conversely, a page can be in RAM while the process is still not permitted to write or execute it.

## 4. Page Faults from Valid Accesses (Valid/Handled Page Fault)

### 4.1. Demand Paging: Valid Page Not Yet in RAM

With **demand paging**, the operating system does not necessarily load all pages of a program into RAM upon launch. It can set up valid address regions and load contents only when the program first accesses each page.

For example, an application has a large file-mapped region. Before the program reads a given page, that page's content may not yet be in RAM. The first access causes a page fault; the kernel checks the mapping, fetches the needed data, and updates the page table. Then the CPU re-executes the read instruction.

~~~mermaid
sequenceDiagram
    participant CPU
    participant K as Kernel
    participant M as Memory / backing store
    CPU->>CPU: Accesses non-resident virtual page
    CPU->>K: Page fault
    K->>K: Checks mapping and permissions
    K->>M: Allocates frame or reads page contents if needed
    M-->>K: Page is ready
    K->>K: Updates page table / TLB state
    K-->>CPU: Returns from fault
    CPU->>CPU: Retries faulting instruction
~~~

This fault **is not a program logic bug**. It is how the operating system loads data on demand.

### 4.2. Demand-Zero Page: Newly Allocated and Zero-Initialized Page

A virtual memory region may be validly allocated yet lack a private physical frame. When the program first reads or writes the page, the kernel can:

1. Allocate a new physical frame.
2. Set initial contents per rule, typically zero bytes for anonymous zero-fill memory.
3. Update the PTE to map the page.
4. Let the access instruction retry.

Some systems may use a **shared read-only zero page** for the first read operation, then allocate a private frame upon a write. Details depend on the OS and memory policy.

### 4.3. File-Backed Mapping

An address region can map to a file. Pages are read from the file when needed, instead of loading the entire file into RAM when calling the mapping API. This is commonly seen when:

- Loading executables and shared libraries.
- Using memory-mapped files to access data.
- Sharing file regions among processes per system policy.

If the page is already in the page cache, the fault can be handled without reading from the storage device. If the data is not yet in RAM, the OS may need to perform I/O to load the page.

### 4.4. Pages Moved to Swap and Accessed Again

When memory pressure rises, some operating systems may move infrequently used anonymous pages to **swap/backing store**. The logical mapping is maintained, yet the contents are no longer in the original RAM frame.

When the program accesses it again, a page fault lets the kernel recognize the state, read the contents from swap into a new frame, update the mapping, and resume the instruction. This is a valid access, though it can be very slow due to I/O.

Swap is not mandatory on every OS or configuration. Systems may use other memory management mechanisms; the key concept is that **a page can be valid even when its content must be restored from another storage location**.

### 4.5. Copy-on-Write (COW)

**Copy-on-write** allows multiple mappings to temporarily share the same physical page, typically marked read-only to detect the first write. When one process writes, the CPU raises a protection page fault. The kernel identifies this as a valid COW mapping, allocates a new frame, copies the contents, and lets the process write to its private copy.

~~~mermaid
flowchart TD
    A["Processes A and B both map page P"] --> B["PTE marked read-only/COW"]
    B --> C["Process A reads P: normal access"]
    B --> D["Process B writes P: page fault"]
    D --> E["Kernel allocates frame Q and copies P to Q"]
    E --> F["B maps Q with write permission"]
    F --> G["A keeps using P; B modifies Q"]
~~~

This is a **successfully handled** page fault, even though hardware initially detected a write to a read-only page. The kernel relies on mapping metadata to know write permission was deferred by COW, not a genuine violation.

### 4.6. Stack Growth and Guard Mechanisms

Some OSes/runtimes manage stacks with incremental allocation. When a thread uses more stack space past the current boundary, the access may touch a **guard page** or uncommitted region. If the address lies within valid expansion limits, the kernel can allocate an additional page and continue.

However, a guard page can also be used to detect **stack overflow**. If the access exceeds allowed limits, the system does not expand further and reports an error. Therefore, you cannot conclude every fault near the stack is an error or every guard-page fault recovers automatically; examine the OS/runtime stack policy.

## 5. How Does the Kernel Handle a Valid Page Fault?

A generalized handling path:

1. **CPU detects fault condition:** records faulting address, access type (read/write/instruction fetch), privilege level, and required architectural state.
2. **Transition to kernel:** CPU transfers control to the OS exception handler.
3. **Locate managed address region:** kernel checks which process mapping region the address belongs to and whether that operation type is permitted.
4. **Determine why access could not proceed:** demand paging, demand-zero, COW, swap-in, file-backed page, stack growth, or another cause.
5. **Prepare the page:** allocate a frame, read data from backing store, create a copy, or perform needed operations.
6. **Update mapping and permissions:** update page table/PTE, page management state, and handle TLB coherence/invalidation as required.
7. **Return and retry:** restore state so the CPU retries the faulting instruction.

The kernel may have to wait for I/O or synchronize with other threads during this process. Consequently, valid page faults can have widely varying latencies: allocating a zero-fill page can be far cheaper than reading a page from a storage device.

### 5.1. When Multiple Threads Fault on the Same Page

Two threads can concurrently access the same non-resident page. The kernel must synchronize to avoid duplicate loading or allocation, inconsistent PTE updates, or backing-store state corruption. One thread may perform the I/O while the other waits for the result and resumes once the page is ready.

### 5.2. Retry Does Not Mean Every Fault Is Retried

The CPU typically re-executes the faulting instruction **when the handler has restored valid access conditions**. If the address is wrong or permissions forbid it, the kernel cannot simply update the PTE to let the instruction keep running. It delivers the error to the process's error-handling mechanism or terminates the process per policy.

## 6. Invalid Accesses and Protection Faults

### 6.1. Address Outside Valid Mapping Regions

An access can fault because the address does not lie in any virtual address region the process is permitted to use. Examples:

- Dereferencing a null pointer if the corresponding address region is unmapped.
- Accessing an arbitrary address outside allocated or mapped regions.
- Using a corrupted pointer, miscomputing an address, or overrunning a mapped region.
- Accessing a region that has been unmapped.

The kernel checks memory-region management metadata. If no valid region exists to satisfy the access, it cannot allocate a page merely because the CPU requested that address.

### 6.2. Mapped Yet Wrong Permissions

The address may be mapped to a physical page yet the operation is disallowed:

| Mapping/permissions | Access | Possible outcome |
|---|---|---|
| Read-only | Write | Protection fault |
| Non-executable (NX/XN) | Instruction fetch to execute | Execute fault |
| User-accessible | Kernel-only page from user mode | Protection fault |
| No read permission | Read | Protection fault |
| COW read-only, logical mapping allows write | Write | Fault handled by kernel via copy-on-write |

The COW case shows that **the exact same hardware symptom can be a valid mechanism or a real error**, depending on metadata and mapping policy.

### 6.3. Guard Pages and Boundary Overruns

A guard page is a region deliberately set to no-access to detect touching a boundary. It is commonly placed around stacks, protected regions, or allocations. Accessing a guard page can:

- Trigger stack growth if within the permitted region and rules.
- Be used by the runtime/OS to detect stack overflow.
- Report an error if the access exceeds limits or lacks a recovery handler.

Do not confuse a guard page with an ordinary non-resident data page. A guard page is intentionally there to protect a boundary.

## 7. An Invalid Memory Access Does Not Always Raise a Page Fault

This is a crucial point when debugging: **the CPU/MMU enforces permissions at the page level and does not understand all program object boundaries**.

Suppose a 16-byte array sits in the middle of a mapped RAM page with read/write permissions. The program accesses the 17th byte, outside the array yet still inside the same permitted page. Hardware may let that access pass **without raising a page fault**. The consequence can still be misreading or overwriting adjacent data.

~~~text
A mapped page with read/write permissions:
+---------------------------------------------------+
| Valid array: 16 bytes | adjacent area in same page|
+---------------------------------------------------+
  offset 0..15            offset 16...
       ^                     ^
       |                     |
  inside object         outside object
  valid                 logic bug, yet potentially
                        still inside permitted page
~~~

That explains why:

- Object-level **out-of-bounds access** might not raise a page fault.
- **Use-after-free** might still access memory if the page containing the object has not been unmapped or protected.
- Two objects sharing one page can overwrite each other without the MMU detecting it.
- Tools like AddressSanitizer or allocators with red zones/guard mechanisms can catch errors at a finer granularity than page tables.

Conversely, a buggy access that happens to hit an unmapped or unpermitted page can raise a page fault. Thus, page faults are not a detector for every memory safety bug.

## 8. From a Page Fault to an Error Observed by the Application

### 8.1. The Kernel Can Recover or Report an Error

Upon receiving a page fault, the kernel classifies the cause:

~~~mermaid
flowchart TD
    A["CPU raises page fault"] --> B["Kernel checks address, mapping, and permissions"]
    B --> C{"Can be handled legitimately?"}
    C -->|"Yes"| D["Load/allocate/copy page, update PTE"]
    D --> E["Retry instruction; program continues"]
    C -->|"No"| F["Deliver error to process or terminate"]
    F --> G["Signal / exception / error status per OS"]
~~~

An invalid access typically leads to an OS-level **memory protection exception**. The application may receive a signal, exception, error code, or termination; exact names and handling vary by platform.

### 8.2. Examples on Unix-like Systems: SIGSEGV and SIGBUS

On many Unix-like systems:

- **SIGSEGV** is commonly used when a process performs an invalid memory access or permission violation.
- **SIGBUS** can appear in certain cases of accessing an unsatisfiable mapping, alignment errors, or faults involving a mapped object, depending on the system.

Signal names are not a portable hardware classification across all OSes. A successfully handled page fault normally **does not send SIGSEGV**; it is simply handled by the kernel and returns.

### 8.3. Examples on Windows

On Windows, a memory access violation is commonly represented by an **access violation exception** or a guard-page exception. Structured exception handling mechanisms and how the runtime surfaces errors to the application depend on exception type and environment.

Do not equate error names across OSes. What is shared is that **hardware detects an access that cannot complete, and the kernel/runtime decides whether to recover or report an error**.

## 9. Minor Faults and Major Faults

Some operating systems, especially in Linux observability tools, distinguish page faults by whether storage I/O is needed:

| Common term | General meaning | Typical cost |
|---|---|---|
| **Minor page fault** | Kernel handles it without reading the page from a storage device, e.g., mapping already in page cache, allocating a zero-fill page, or certain COW operations | Usually lower, though still involves kernel and mapping-management overhead |
| **Major page fault** | Must wait for I/O to read page data from a backing store per OS/tool classification | Can be much higher due to storage latency |

Naming and counting depend on the OS. On Linux, `minor` and `major` are familiar categories in process statistics; do not assume every OS uses identical definitions or counters.

**Minor/major is not valid/invalid.** These are two orthogonal axes:

- Valid/invalid concerns whether the access is acceptable under mappings and permissions.
- Minor/major concerns page-handling cost/path regarding storage I/O in the corresponding accounting model.

A valid fault can be either minor or major. An invalid access is normally not classified as a successful page load.

## 10. Common Page Fault Examples

### 10.1. First Touch of a Newly Allocated Region

An application requests a large anonymous memory region. The API may confirm the virtual address range and set up a logical mapping without allocating separate physical frames for every page. As the program writes to each page, page faults are handled by allocating frames and initializing contents per rule.

This prevents the system from having to allocate and clear physical contents for an entire region if the application uses only a portion.

### 10.2. Reading a File via Memory Mapping

A program maps a data file into its address space. Reading an offset can fault if the corresponding page is not yet resident. The kernel fetches contents from the page cache or reads from the file, then updates the mapping. Subsequent reads can be served faster while the page stays in RAM.

If the file is truncated during the mapping or the backing object encounters an error, accesses may no longer recover along the normal path; exact behavior depends on the OS.

### 10.3. Writing to a Copy-on-Write Page

After a COW-based process creation, two processes can share unwritten pages. When one process writes to a page, a fault lets the kernel split off a copy so that process's changes do not affect the other process.

### 10.4. Accessing an Unmapped Pointer

An application holds onto an address after the mapped region has been freed. The next access can encounter an address with no valid mapping and trigger a protection/access violation. This is usually a resource-lifetime bug in the program, not demand paging.

### 10.5. Writing to a Read-Only Region

A constant data region or read-only mapping is in RAM. When the program attempts to write, the CPU detects that write permission is disallowed. The kernel cannot flip permissions just to satisfy a bad instruction, so it reports an error to the process unless metadata indicates a special mechanism such as COW.

## 11. Performance: Valid Page Faults Can Still Be Very Expensive

A successfully handled page fault does not mean zero cost. Depending on type:

- **Demand-zero:** may need frame allocation, clearing/initializing the page, and updating the page table.
- **COW:** requires allocating a new frame, copying contents, and updating the mapping.
- **File-backed page:** may need to wait for the page cache or storage device I/O.
- **Swap-in:** may need to read data from swap.
- **Stack growth:** needs allocating additional pages and adjusting mappings.

### 11.1. Working Set and Locality

The **working set** is the set of pages a program frequently uses during a phase. If RAM suffices to hold the working set, most accesses can be served without loading pages from storage. If the working set exceeds available RAM resources, the system may continuously reclaim and reload pages.

**Thrashing** occurs when the system spends excessive time moving pages between RAM and backing stores instead of doing useful work. It can cause severe latency spikes and throughput drops.

### 11.2. Signs of Memory Pressure

- Rising major faults or paging-related I/O.
- Storage wait time increasing while CPU utilization does not match load.
- Processes losing pages or working sets fluctuating sharply.
- Requests seeing latency spikes when touching large data regions for the first time.
- Multiple processes competing for RAM and the system beginning reclaim/swap.

Do not conclude solely from total page fault count. An application can have many minor faults at startup and still run well; a handful of major faults can cause high latency if they lie on a latency-sensitive request path.

## 12. Diagnosing Page Faults and Memory Access Errors

### 12.1. First Questions

When seeing page faults or crashes, determine:

1. **Which address caused the fault?** Is it in code, heap, stack, file mapping, or another region?
2. **What is the access type?** Data read, data write, or instruction fetch?
3. **Is the mapping valid?** Does the address region exist and allow that operation?
4. **Is the page merely non-resident or truly wrong permissions?**
5. **Was the fault handled and retried, or turned into an application error?**
6. **Is storage I/O, COW, demand-zero, or stack growth involved?**

### 12.2. Observing on Linux

On Linux, several tools and sources can assist:

~~~bash
cat /proc/<PID>/maps
cat /proc/<PID>/status
vmstat 1
pidstat -r -p <PID> 1
perf stat -e page-faults,minor-faults,major-faults -- <command>
~~~

- `/proc/<PID>/maps` shows mapped address regions along with basic permissions.
- `/proc/<PID>/status` includes fault counters in corresponding fields.
- `vmstat` helps observe system-wide memory and paging activity.
- `pidstat -r` displays per-process memory/fault metrics.
- `perf stat` can collect page fault events if the kernel and permissions allow.

The commands above are **Linux examples**; field names, events, and observation permissions depend on kernel/configuration. When diagnosing crashes, also gather core dumps, signal/exception context, stack traces, memory maps, and appropriate symbols.

### 12.3. Separating Logic Bugs from Page-Level Errors

An out-of-bounds access might not fault if the address remains within a mapped and permitted page. To detect object-level bugs, you may need:

- Sanitizers or instrumentation in builds/tests.
- Debug allocators with red zones or guard pages.
- Bounds and ownership checks in data design.
- Tracking allocation/free/unmap lifetimes.
- Testing across multiple configurations and optimization levels.

Page tables only provide page-granularity protection; they do not replace object-level memory safety rules.

## 13. Risk Reduction and Performance Improvement Practices

### 13.1. Use Mappings and Permissions Matching Intent

Do not grant broader write or execute permissions than needed. Separate code, read-only data, writable data, and guard regions. **W^X** (regions not simultaneously writable and executable under appropriate policy) reduces certain risks of writing data and executing it as code.

### 13.2. Manage Memory Lifetimes

- Never use pointers after `free` or `unmap`.
- Clearly define ownership and when mappings are released.
- Synchronize if multiple threads share memory regions that could be unmapped or have permissions changed.
- Validate sizes and offsets before accessing mapped regions.
- Use appropriate allocation/mapping APIs and handle returned errors.

### 13.3. Reduce Costly Page Faults on Sensitive Paths

- Preload essential data if first-access latency is an issue.
- Size working sets and caches sensibly.
- Avoid allocating/touching overly large memory regions unnecessarily.
- Preserve locality and process data in suitable batches.
- Measure major/minor faults and I/O before changing memory policies.
- Consider prefetching or locking/pinning memory only when required and system costs are understood.

Do not try to eliminate every page fault. Demand paging helps use RAM efficiently; the goal is avoiding **unexpected faults or paging I/O on low-latency critical paths**.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "A page fault is always a bug." | Many faults are normal: demand paging, demand-zero, COW, swap-in, or file mapping. |
| "A page not in RAM means the address is invalid." | A mapping can be valid even when the page is not yet resident. |
| "If the page is in RAM, every access is valid." | Read/write/execute permissions and privilege levels are still checked. |
| "A TLB miss is a page fault." | A TLB miss can be handled by a page-table walk without raising a page fault. |
| "Every out-of-bounds array access causes a fault." | MMU checks per page; accessing outside an object within a valid page may go undetected. |
| "Use-after-free always crashes immediately." | The page may remain mapped; the bug can silently corrupt data or surface later. |
| "A COW fault is a permission error." | The PTE can be read-only to defer copying; the kernel handles the fault via COW metadata. |
| "Major fault and invalid fault are the same." | Major/minor describes I/O handling path per tools; valid/invalid concerns mapping and permissions. |
| "A page fault always reads from disk." | Demand-zero, COW, and many minor faults need no storage reads. |
| "SIGSEGV is the name of a hardware page fault." | SIGSEGV is an OS-level error mechanism delivered to a process on some Unix-like systems; page fault is a hardware-level exception. |
| "The kernel will automatically allocate a page for any address." | The kernel recovers only if the address and operation match allowed mapping regions/rules. |

## 15. Summary: Classifying a Faulting Access

~~~mermaid
flowchart TD
    A["CPU accesses virtual address"] --> B["MMU/TLB checks translation and permissions"]
    B --> C{"Can complete immediately?"}
    C -->|"Yes"| D["Access continues"]
    C -->|"No"| E["Page fault / exception"]
    E --> F["Kernel finds mapping and checks access type"]
    F --> G{"Address + permissions valid?"}
    G -->|"No"| H["Report access error / terminate per OS"]
    G -->|"Yes"| I{"Why inaccessible?"}
    I --> J["Demand paging / file / swap"]
    I --> K["Demand-zero / stack growth"]
    I --> L["Copy-on-write"]
    J --> M["Prepare frame and update mapping"]
    K --> M
    L --> M
    M --> N["Retry instruction"]
    N --> D
~~~

When analyzing a page fault, separate **the validity of the address region and operation permissions** from **the resident status of the page**. If the region is valid, the kernel can load, allocate, or copy the page and let the CPU retry. If the address is unmapped or the operation violates permissions, the error is delivered to the program per OS mechanisms.

The final key point is that page faults only detect issues observable by page and permission mechanisms. They do not understand a program's full array bounds, object boundaries, or pointer lifetimes. Understanding that boundary helps distinguish normal page faults from genuine memory bugs, diagnose root causes accurately, and evaluate runtime performance for software in general, independent of programming language.
