# CPU, RAM, Storage Devices, and I/O Devices

When a user opens an application, the operating system prepares a process; the **CPU** executes the required instructions; **RAM** holds working code and data; **SSD/HDD** stores files across reboots; and **input/output (I/O) devices** allow the program to receive requests, display results, read disks, and communicate over a network. These parts coordinate closely, yet they have very different roles and properties.

Understanding these roles properly helps explain why a machine with a fast CPU can still open files slowly, why upgrading RAM sometimes reduces stuttering more than upgrading the CPU, why an SSD has an advantage for many small reads, and why a file write returning success does not necessarily mean data is safe against every failure.

This lesson belongs to the **Computers and Execution** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, aiming to build computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity. The content connects these concepts to how operating systems, networks, databases, and real-world problems operate.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain the functions of the **CPU, registers, cache, RAM, SSD/HDD, and I/O devices**.
2. Describe conceptually the **fetch – decode – execute** cycle of a machine instruction.
3. Distinguish **ISA**, CPU microarchitecture, source code, machine code, runtime, and operating system.
4. Understand why **clock speed, core count, and hardware thread count** do not solely determine application speed.
5. Explain the **memory hierarchy**, cache hits/misses, and access locality.
6. Distinguish **physical RAM, virtual address space, memory pages, TLB, and page faults**.
7. Explain why general-purpose RAM differs from persistent storage devices.
8. Describe the roles of **filesystems, drivers, controllers, interrupts, DMA, and buses**.
9. Trace data paths when opening an application, reading/writing a file, and handling a web request.
10. Distinguish **latency, bandwidth, throughput, IOPS**, and related measurement units.
11. Identify **CPU-bound, memory-bound, and I/O-bound** bottlenecks based on measured data.
12. Understand limits of parallelization, queues, buffers, and resource pressure.
13. Write a Python example that reads a file in chunks and measures elapsed time without loading the entire dataset into RAM.
14. Recognize risks related to write durability, power loss, backups, and resource access safety.

## 2. Overall computer diagram

~~~mermaid
flowchart TD
    APP["Application and user"] --> OS["Operating system / runtime"]
    OS --> CPU["CPU: executes instructions"]
    CPU <--> CACHE["CPU Cache"]
    CACHE <--> RAM["RAM: working data"]
    OS <--> DRIVER["Drivers and I/O subsystem"]
    DRIVER <--> DISK["SSD / HDD: storage"]
    DRIVER <--> NET["Network / keyboard / display"]
~~~

This diagram is **functional**, not a detailed wiring blueprint: data from an SSD can be transferred via DMA into RAM without the CPU copying each byte, and devices have their own controllers.

| Component | Primary job | Example |
| --- | --- | --- |
| **CPU** | Executes instructions and computes | Adding numbers, comparing, branching |
| **Register** | Holds a small amount of state/operands near execution units | Operands of an instruction |
| **CPU Cache** | Holds data/instructions with locality near the CPU | Cache line of an array |
| **RAM** | Holds code, memory pages, and active working data | Process memory |
| **Storage** | Stores files persistently | Lesson file on an SSD |
| **I/O Devices** | Exchange data with the outside | NIC, disk drive, display |
| **Operating System** | Coordinates resources, protects processes, provides APIs | Scheduler, virtual memory, filesystem |

**The CPU is not RAM; RAM is not a disk drive.** Confusing the concepts leads to choosing the wrong optimizations.

## 3. Bits, bytes, and how information is represented

Digital electronic computers represent data through binary states:

- **Bit:** value 0 or 1.
- **Byte:** typically 8 bits in modern computers.
- **Integers:** bit sequences interpreted under signed or unsigned rules.
- **Text:** byte sequences under encodings such as UTF-8.
- **Images/audio:** numeric values following specific formats and encoding rules.
- **Machine instructions:** bit sequences having meaning under a specific instruction set.

The same byte value 65 can be interpreted as the integer 65, the character `A` in ASCII, or part of another data format. **Bits by themselves do not carry complete meaning without decoding rules**.

### 3.1. Source code and machine code

Example:

~~~python
total = a + b
~~~

The CPU does not execute this Python syntax as a primitive hardware instruction. The Python runtime and corresponding machine code perform the operations required to satisfy the statement's semantics.

In C, source code is typically compiled into machine code for a target architecture. In Java, code may go through bytecode and the JVM. One line of source code **does not necessarily correspond to exactly one machine instruction**.

### 3.2. File storage vs. runtime memory

A source file sitting on a storage drive can be read, parsed, or compiled. When executing, the code and data pages needed by the process can be mapped into memory; the OS can **load on demand**, rather than being forced to read the entire file immediately.

## 4. What functional blocks does a CPU have?

The **Central Processing Unit (CPU)** executes machine architecture instructions such as:

- Arithmetic and logic operations.
- Loading/storing data.
- Comparing and branching.
- Controlling instruction flow.
- Specialized operations depending on the ISA.

Commonly introduced components:

| Block | Role |
| --- | --- |
| **ALU** | Performs arithmetic and logic; real CPUs may have multiple specialized units |
| **Registers** | Operands and state close to execution units |
| **Program counter / instruction pointer** | Tracks the current instruction stream |
| **Control logic** | Decodes and coordinates execution |
| **Cache** | Stores copies of data/instructions to reduce RAM accesses |
| **MMU/TLB** | Assists with translating and checking memory addresses |

A modern CPU may feature pipelining, branch prediction, out-of-order execution, vector units, and multiple cache levels. An introductory model does not aim to list the entire microarchitecture.

### 4.1. The CPU does not manage every device directly by itself

The CPU runs OS and driver code to set up I/O, yet **device controllers** can carry out their own work. The OS can schedule another task on the CPU while a file is being read.

## 5. The fetch – decode – execute cycle

A basic way to describe machine instructions:

1. **Fetch:** retrieve an instruction from the memory/cache system.
2. **Decode:** decode the instruction type and operands.
3. **Execute:** perform the operation and update state/results.

~~~mermaid
flowchart LR
    PC["Instruction location"] --> F["Fetch"]
    F --> D["Decode"]
    D --> E["Execute"]
    E --> S["Result / state update"]
    S --> PC
~~~

For example, a loop summing an array involves these actions:

~~~text
Fetch element
Add to sum
Increment index
Compare stopping condition
Loop or exit
~~~

This is an **algorithmic description**, not an assertion that each action always maps to a single machine instruction.

### 5.1. Why are real CPUs more complex?

CPUs can overlap multiple stages, decode multiple instructions, predict branches, or execute out of order when data dependencies permit. Thus, the three-step model is an **initial reasoning tool**, not an exact timing diagram for every CPU.

## 6. ISA differs from microarchitecture and operating system

An **Instruction Set Architecture (ISA)** describes the machine-instruction interface that low-level software can rely on: instructions, architectural registers, and related rules.

Examples of ISA families include **x86-64** and **AArch64**. Two CPUs sharing the same ISA can still differ in:

- Caches and paths to RAM.
- Pipeline depth and branch prediction.
- Number of execution units.
- Power consumption and heat output.
- Performance across different workloads.

### 6.1. Which machine can a program run on?

x86-64 machine code is not automatically understood directly by a CPU supporting only AArch64. It may require recompilation, emulation, or an appropriate translation layer, while also ensuring compatibility with the OS and libraries.

### 6.2. The operating system is another layer

The **OS** provides processes, threads, filesystems, sockets, permissions, and memory management. Two machines with the same ISA can run two different operating systems with different programming interfaces.

## 7. Registers and intermediate data

**Registers** hold a small amount of data/state that the CPU uses to execute instructions. In some ISAs, a program loads data from RAM/cache into registers before computing.

~~~text
Read operands
 -> perform operation on execution unit
 -> use or write back result
~~~

Registers are finite in number and cannot replace RAM for large datasets.

### 7.1. A variable name is not a register location

An optimized variable **total** in C code might live in a register, a stack slot, or not even have a dedicated memory cell if the compiler eliminates intermediates. In Python, a local name is usually a binding to an object managed by the runtime.

**Names in programming languages are logical concepts; byte placement depends on the implementation.**

## 8. GHz, IPC, and CPU cost

**Clock frequency** measures cycles per second, commonly advertised in GHz. However, the number of instructions and the amount of work completed per cycle depend on design and workload.

An approximate model:

\[
T_{\text{CPU}}\approx
\frac{N_{\text{instructions}}\times CPI}{f}
=\frac{N_{\text{instructions}}}{IPC\times f},
\]

where CPI is average cycles per instruction, IPC is average instructions per cycle, and f is frequency.

### 8.1. Idealized example

Suppose \(2\times10^9\) instructions are needed, average IPC is 2, and frequency is 2 GHz:

\[
T\approx\frac{2\times10^9}{2\times2\times10^9}=0.5\text{ seconds}.
\]

This is a **formula exercise**, not a CPU benchmark. In reality, cache misses, branches, runtimes, scheduling, and frequency variations due to thermal/power limits all have an impact.

### 8.2. Why might higher GHz not be faster?

CPUs can differ in IPC, executed instruction count, caches, vector units, parallelism, and power limits. Additionally, if a program is mostly **waiting on the network**, boosting CPU clock speed may only accelerate a small fraction of total time.

## 9. CPU cores and types of threads

**Core:** an execution unit inside a CPU that can handle one or more hardware contexts depending on design.

**Hardware thread / logical processor:** an execution context presented by the CPU to the operating system; multiple logical threads can **share resources of the same core**.

**Software thread:** a unit of execution/scheduling of a program managed by the OS or runtime.

Do not equate:

- 16 logical processors with 16 independent cores.
- 8 cores with every program running 8× faster.
- Many threads with all threads always running simultaneously on the CPU.

### 9.1. Multitasking example

~~~text
Thread A: computing scores on CPU
Thread B: waiting on file read
Thread C: waiting on network response
~~~

While B or C is waiting, the OS can let the CPU run A or another task. This is one reason concurrency can improve **resource utilization**, not just increase CPU arithmetic count.

### 9.2. Limits to speedup

Inherently sequential work, cache/RAM contention, and locking overhead prevent speed from scaling linearly with thread count.

## 10. RAM: working memory

**Random Access Memory (RAM)** holds active program data, process code and state, as well as OS caches.

Typical properties of DRAM:

- Flexibly addressable.
- Usually much faster than secondary storage I/O.
- Much larger capacity than registers/caches, yet still finite.
- **Volatile:** loses contents under normal power loss.

RAM **does not execute computations in place of the CPU**; it is where data is stored for use by the CPU and devices per the architecture.

### 10.1. Why can adding RAM help?

If applications need more data than physical RAM can provide, the OS may reclaim pages, re-read from storage, or use swap. Adding RAM or reducing the active dataset helps avoid expensive operations.

If the machine already has enough RAM and the algorithm is CPU-bound, adding RAM will not automatically make the program twice as fast.

## 11. The memory hierarchy

~~~text
         Typically closer to CPU, smaller and faster
                    +-----------+
                    | Register  |
                    +-----------+
                   +-------------+
                   | L1 Cache    |
                   +-------------+
                  +---------------+
                  | L2/L3 Cache   |
                  +---------------+
                +-------------------+
                | RAM               |
                +-------------------+
              +-----------------------+
              | SSD / HDD             |
              +-----------------------+
         Typically larger capacity, higher latency
~~~

This is a qualitative model, not fixed access times for every CPU and every drive.

| Tier | Advantage | Limitation |
| --- | --- | --- |
| Register | Right next to instruction execution | Very few |
| L1 | Very low latency by design | Small capacity |
| L2/L3 | Reduces RAM accesses | Higher latency than L1 in many systems |
| RAM | Holds large active datasets | Finite capacity and volatile |
| SSD | Persistent file storage, good random access in many workloads | Slower than RAM, flash wear limits |
| HDD | Large capacity and favorable cost/byte | Random access constrained by mechanics |

**Multiple tiers are needed** because no technology can simultaneously optimize speed, size, low cost, and low power. Software often takes advantage of the fact that data is accessed **non-uniformly**.

## 12. CPU cache, cache hits, and cache misses

**CPU cache** holds copies of recently used or spatially local data or instructions.

- **Hit:** the needed data is already present at the cache level being checked.
- **Miss:** another memory tier must be queried or additional mechanisms invoked.

A critical miss can stall the CPU waiting for data; however, modern CPUs can hide part of this latency via out-of-order execution, prefetching, and multiple concurrent memory requests.

### 12.1. Cache line

Caches usually transfer data in **blocks (cache lines)** rather than individual bytes. When an element is accessed, neighboring bytes may be brought into the same block.

Cache line size depends on the architecture. Do not treat a specific size as a universal rule across all CPUs.

### 12.2. Cache coherence

Multi-core CPUs have hardware mechanisms to manage copies of data across caches according to the memory model. However, **cache coherence does not replace application synchronization** such as locks, atomic operations, or access-ordering contracts between threads.

## 13. Locality and data access order

- **Temporal locality:** recently used data is likely to be reused soon.
- **Spatial locality:** data near recently accessed locations is likely to be used next.

Example of a matrix stored **row-major**:

~~~python
# Access pattern of a two-dimensional array.
for row in range(rows):
    for col in range(cols):
        use(matrix[row, col])
~~~

This usually exploits spatial locality better than column-by-column traversal:

~~~python
for col in range(cols):
    for row in range(rows):
        use(matrix[row, col])
~~~

Both approaches visit R×C elements: Θ(RC) steps in that model. Yet actual latency can differ due to caches and data layout.

**Note:** a Python list of lists and a NumPy/C array have different physical layouts, so this example only illustrates the principle of **contiguous row-major layout**.

### 13.1. From Big-O to systems

Operation-count complexity does not capture cache misses and data transfer volume. An algorithm with good Big-O can still be slow if it accesses memory scatteredly or creates too many objects.

## 14. Physical RAM and virtual address space

A process usually operates inside a **virtual address space** supported by the OS and hardware. Addresses used by a program are not necessarily direct physical addresses in DRAM.

~~~mermaid
flowchart LR
    APP["Process: virtual address"] --> CPU["CPU / MMU"]
    CPU --> TLB["TLB / address translation"]
    TLB --> PAGE["Page tables when needed"]
    PAGE --> RAM["Physical RAM page"]
~~~

In practice, a **TLB hit** avoids walking page tables; a TLB miss triggers address translation according to the design.

### 14.1. Why is virtual memory important?

- Isolates processes.
- Protects read/write/execute permissions.
- Enables flexible memory allocation and mapping.
- Supports file-backed mapping and demand paging.
- Reduces program dependence on fixed physical RAM addresses.

### 14.2. Large virtual address space does not mean equivalent RAM usage

A process can reserve address space not yet backed by physical pages. **Virtual size, resident memory, and committed memory** are distinct metrics.

## 15. Memory pages, TLB, page faults, and swap

Virtual memory is typically organized in **pages**. A 4 KiB page size is common, though not the only rule.

The **TLB** caches address translations. A TLB miss does not mean the machine must access the SSD; hardware may walk page tables in RAM.

A **page fault** can occur when:

1. A new page must be allocated and initialized.
2. A page from a file needs to be loaded on demand.
3. Writing to a page using **copy-on-write**.
4. An access violates protection permissions.
5. A page must be read back from swap or an equivalent mechanism.

**Not every page fault reads from disk, and not every page fault is a program bug.**

### 15.1. Memory pressure

When the active working set becomes too large, the OS may reclaim caches, use swap, or apply other policies. If most time is spent swapping pages instead of doing useful work, the system can fall into **thrashing**.

That is why we must measure **memory pressure, page faults, and swap activity**, rather than just looking at RAM usage percentage.

## 16. Memory regions inside a process

Simplified model:

~~~text
Process address space (conceptual)
+------------------------------------+
| Mapped code and libraries          |
+------------------------------------+
| Static data, runtime data          |
+------------------------------------+
| Dynamic allocations / objects      |
+------------------------------------+
| Other mapped regions               |
+------------------------------------+
| Execution stack of a thread        |
+------------------------------------+
~~~

The diagram does not depict a fixed address ordering; a process can have multiple threads and separate stack regions.

### 16.1. Call stack and dynamic memory heap

The **call stack** holds or represents the context of active calls. The **memory heap** relates to dynamic allocation and object lifetimes; it is not the heap data structure used for priority queues.

### 16.2. Local data can outlive the call

~~~python
def create_scores():
    local_scores = [70, 80, 90]
    return local_scores

saved_scores = create_scores()
print(saved_scores)
~~~

The local name goes out of scope when the call ends, yet the list object can continue existing because the caller holds a reference. One must not claim **all data created inside a function is deleted when the function returns**.

## 17. SSD and HDD: secondary storage

**SSD/HDD** are primarily used to store files and data meant to survive application shutdown / normal power-off, unlike DRAM serving as working memory.

### 17.1. HDD

HDDs use **spinning magnetic platters** and mechanical read/write heads. They are often suitable for large capacity needs, yet random access is constrained by head movement / rotational latency.

### 17.2. SSD

SSDs use **flash memory and a controller**, with no spinning platters. They usually have lower random-access latency than HDDs, yet performance characteristics also depend on:

- Flash type and controller.
- Transfer interface.
- Size, read/write pattern, and queue depth.
- Temperature, internal cache, and free capacity.
- Flash write endurance limits and wear leveling.

### 17.3. Comparison table

| Factor | HDD | SSD |
| --- | --- | --- |
| Mechanism | Magnetic and mechanical | Flash / controller |
| Random access | Typically slower | Typically significantly better |
| Sequential I/O | Can suit large storage | Can achieve high bandwidth |
| Vibration and spinning noise | Yes | No spinning platters |
| Durability | Mechanical/electronic risks | Flash wear / electronic failure |
| Cost/capacity | Often advantageous for huge archives | Depends on type and market price |

One cannot claim **every SSD is faster than every HDD in every test** without knowing the configuration.

## 18. SATA, PCIe, NVMe, and M.2

These terms refer to different aspects:

- **SATA:** a common storage connection interface.
- **PCIe:** a high-speed device interconnect bus.
- **NVMe:** a protocol for accessing non-volatile storage devices, typically running over PCIe.
- **M.2:** a physical form factor/slot; some M.2 drives use SATA, while others use NVMe/PCIe.

Therefore, **an M.2 drive does not automatically mean a high-speed NVMe drive**. One must check the protocol and capabilities of both the host and the drive.

### 18.1. Drive bandwidth does not determine the entire application

If the CPU is decompressing slowly, the network is the bottleneck, or data is already in the page cache, upgrading to an SSD with a higher bandwidth rating may improve performance very little.

## 19. Filesystems: from file names to stored data

A **filesystem** manages files, directories, metadata, access permissions, and how data is stored on devices.

~~~python
from pathlib import Path

path = Path("scores.txt")
text = path.read_text(encoding="utf-8")
~~~

Applications use file names and APIs rather than manually controlling byte placement on flash or magnetic platters. The OS, filesystem, drivers, and controllers cooperate to carry it out.

### 19.1. Files are not necessarily physically contiguous

A filesystem can distribute a file's contents across multiple blocks/extents, store metadata, and map logical offsets to device locations.

### 19.2. Reading a file does not always hit the SSD

When data is already in the **page cache**, a read call can be served from RAM.

Thus, two reads of the same file can take different amounts of time, even with no change in the SSD's physical performance.

## 20. CPU cache vs. OS page cache

| Property | CPU Cache | OS Page Cache |
| --- | --- | --- |
| Layer | Hardware close to CPU | Operating system using RAM |
| What is stored? | Cache lines holding instructions/data | File content pages and related data |
| Reduces access to | RAM | Storage devices |
| Primarily managed by | Hardware, coherence | Kernel |
| Metrics | Cache hits/misses | File cache and actual I/O |

### 20.1. Warm/cold cache example

~~~text
First time:
Application -> OS -> cache miss -> storage drive -> RAM -> application

Later:
Application -> OS -> page cache hit -> RAM -> application
~~~

The OS also has read-ahead, mmap, and other I/O paths, so this is only a **conceptual diagram**.

**Page cache and CPU cache are two different layers**, even though both aim to avoid accesses to slower resources.

## 21. What do input/output devices include?

**Input/Output (I/O)** is the exchange of data between a program/system and components outside the active computation core.

Examples:

- **Keyboard, mouse:** send input events.
- **Display, printer:** produce output.
- **Network Interface Card (NIC):** receives and sends frames/packets over a link.
- **SSD/HDD:** reads and writes stored data.
- **Camera/microphone:** bring images and audio into the system.
- **USB, sensors, embedded devices:** communicate with the external environment.

### 21.1. Storage is also a form of I/O

An SSD is a **storage device**, while reading from and writing to an SSD is **storage I/O**. The two concepts are not mutually exclusive.

### 21.2. Why does I/O need an interface?

Software should not depend on every electrical signal and hardware detail of every disk drive or network card. Operating systems and drivers provide interfaces with appropriate **access rules, error handling, and permissions**.

## 22. Drivers, controllers, interrupts, and DMA

Simplified device interaction path:

~~~mermaid
flowchart LR
    APP["Application"] --> SYS["API / system call"]
    SYS --> DRV["Kernel / driver"]
    DRV --> CTRL["Controller"]
    CTRL --> DEV["Device"]
    DEV --> CTRL
    CTRL --> DRV
~~~

### 22.1. Driver

A **driver** is a software component that helps the OS work with a type of device. It can configure controllers, send requests, receive notifications, and handle errors.

### 22.2. Interrupt

An **interrupt** lets a device or system component signal an event needing CPU handling, such as an I/O request completing.

Not every byte or every I/O request always triggers a separate interrupt. A device may use **polling**, interrupt coalescing, or other optimization mechanisms.

### 22.3. DMA

**Direct Memory Access (DMA)** enables transferring data between a device/controller and RAM without forcing the CPU to execute copy instructions for each individual byte.

The CPU and OS remain responsible for **setting up the request, managing addresses/buffers, access permissions, synchronization, and completion handling**. DMA does not mean the CPU has zero involvement.

### 22.4. Why is DMA useful?

A high-speed reading device can transfer many bytes without waking the CPU to process every single byte via application code. However, the I/O path may still involve **data copies between kernel and user space** depending on the API.

## 23. Buses, PCIe, and device interconnects

Components communicate over **buses/interconnects and controllers** with varying capabilities:

- CPU with DRAM memory.
- PCIe for many high-speed devices.
- SATA or NVMe for corresponding storage systems.
- USB for peripherals.
- Ethernet/Wi-Fi for network communication.

### 23.1. Latency and bandwidth differ

A link with **high peak bandwidth** does not necessarily have low response latency. Transferring a small packet may be dominated by request initialization and round-trip time; transferring a large file is usually more sensitive to sustained transfer rate.

### 23.2. Do not optimize one component in isolation

A pipeline:

~~~text
Read SSD -> decompress -> parse JSON -> send over network
~~~

can be bottlenecked by **CPU decompression**, even if the SSD is capable of reading much faster.

Look at the **end-to-end path of the entire task**.

## 24. Example: launching an application

When a user opens an application, a typical sequence might include:

1. The OS receives the launch request and checks permissions.
2. Creates an appropriate process or execution context.
3. Sets up the address space, stack, and management structures.
4. Maps required code and data into the address space.
5. Some pages are served from RAM/page cache; others may need to be read from storage.
6. The CPU executes initialization code and required runtime setup.
7. The application initializes its UI, libraries, and other resources.

~~~mermaid
flowchart TD
    USER["User opens application"] --> OS["OS creates / prepares process"]
    OS --> MAP["Map code and data"]
    MAP --> CACHE{"Pages already in RAM?"}
    CACHE -->|Yes| READY["Ready to use"]
    CACHE -->|No| DISK["Read needed parts from storage"]
    DISK --> READY
    READY --> EXEC["CPU executes startup code"]
    EXEC --> UI["App ready for events"]
~~~

This is a conceptual model: not every OS or application follows each exact step in a rigid order. There may be multiple threads, a dynamic loader, JIT compilation, and asynchronous I/O.

### 24.1. Why can launching an app be slow even when CPU usage is not 100%?

Causes can include reading many small files, insufficient RAM, loading libraries, waiting on the network, querying external resources, or device contention. Measure **startup time by phase**, rather than guessing solely from %CPU.

## 25. Example: a program reading a file

~~~python
with open("scores.txt", "r", encoding="utf-8") as stream:
    content = stream.read()
~~~

Conceptual flow:

~~~text
App calls read
  -> Runtime / kernel
     -> Data in page cache?
        -> Yes: serve from RAM
        -> No: request device read
           -> Driver / controller
           -> Data placed into RAM/appropriate buffer
  -> App receives data
  -> CPU decodes text and runs logic
~~~

### 25.1. Reading a file is not only reading the device

After obtaining bytes, the program may also:

- Decode UTF-8.
- Split lines and fields.
- Convert strings to numbers.
- Validate values.
- Compute and create objects in RAM.

If text processing is the slowest part, upgrading the SSD might help very little.

### 25.2. Reading everything into RAM carries risk

Unbounded **stream.read()** can allocate a single object as large as the file. For files tens of GB in size with limited RAM, processing **line by line or in chunks** is usually preferable.

## 26. Example: writing a file and data durability

~~~python
with open("report.txt", "w", encoding="utf-8") as stream:
    stream.write("Bao cao da tao\n")
~~~

Behind a write call, there can be multiple layers:

~~~text
Application
   -> Runtime buffer
   -> Kernel/page cache
   -> Queues and driver
   -> Storage controller
   -> Flash/disk
~~~

**`write` returning success does not by itself guarantee data persists safely on the medium.** The OS and devices may delay or coalesce writes to improve performance.

### 26.1. `flush` and `fsync` differ

- **flush():** typically pushes data from the file object's buffer down to the OS layer.
- **os.fsync(fd):** requests the OS to synchronize file data and relevant metadata according to the interface/platform.
- **Backup:** preserves recovery copies against failures that a single file sync cannot protect against.

Illustrative Python example:

~~~python
import os

def write_and_request_sync(path, text):
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())
~~~

### 26.2. Guarantee limits

Even a successful `fsync` is not a promise against **all hardware, firmware, filesystem failures, or application-level data loss**. When replacing a file via rename and requiring durability across power loss, directory metadata synchronization may also be needed depending on the OS.

### 26.3. Database writes

Databases typically use **transactions, write-ahead logs, checkpoints, and storage synchronization**. The durability contract of a `COMMIT` depends on the DBMS and configuration; an arbitrary file write cannot be treated as equivalent to a transaction.

## 27. Example: a network request to a server

A service returning the count of completed lessons:

~~~text
Client
   -> Packet arrives at NIC
   -> Kernel/network stack manages socket
   -> Web server receives request
   -> CPU runs authentication and app code
   -> Database/cache supplies data
   -> CPU builds JSON response
   -> Kernel/NIC sends data out
~~~

Here:

- **NIC** receives/transmits network data.
- **RAM** holds buffers, request/response objects, and caches.
- **CPU** executes application and necessary system code.
- **SSD** may participate if the database needs data not yet in RAM or writes logs.
- **OS** manages sockets, permissions, and scheduling.

### 27.1. Not every request hits disk

A query can be served from the DB buffer cache or RAM. The actual path depends on data design and cache state.

### 27.2. Total time has many components

An approximate breakdown:

\[
T_{\text{request}}\approx
T_{\text{network}}+T_{\text{queue}}+T_{\text{app}}+
T_{\text{db}}+T_{\text{response}}.
\]

Stages can overlap in asynchronous or multi-threaded systems, so treat this as a **decomposition of critical-path segments**, not an equation that always adds up strictly.

## 28. Latency, bandwidth, throughput, and IOPS

| Quantity | Definition | Example units |
| --- | --- | --- |
| **Latency** | Time from request start to a defined completion milestone | ms |
| **Bandwidth** | Capacity to transfer an amount of data per unit time | MB/s, Gb/s |
| **Throughput** | Amount of work completed per unit time | requests/s |
| **IOPS** | Number of I/O operations completed per second | operations/s |
| **Utilization** | Fraction of time or resource used per measurement definition | % |

### 28.1. IOPS and data volume are not the same

If a drive completes 50,000 I/O ops/second, each transferring 4 KiB:

\[
50{,}000\times4=200{,}000\;\text{KiB/s}
\]

\[
=195.3125\;\text{MiB/s}.
\]

If each transfer is 1 MiB, byte throughput is completely different. IOPS also depends on read/write mix, sequential/random access, queue depth, and the device.

### 28.2. Low latency matters for small requests

A high-bandwidth connection can still suffer high round-trip times. An API making hundreds of sequential requests can be slower than one batching requests, even when total bytes transferred are identical.

### 28.3. Contextualize benchmarks

When reporting performance, record:

- Data and request sizes.
- Concurrency level.
- Read vs. write; random vs. sequential.
- Warm vs. cold cache.
- Environment and configuration.
- Mean calculation method and latency distribution.

## 29. Bit/byte units, MB/MiB

Common units:

| Unit | Value |
| --- | --- |
| 1 byte | 8 bits |
| 1 kB | 1,000 bytes |
| 1 MB | 1,000,000 bytes |
| 1 GB | 1,000,000,000 bytes |
| 1 KiB | 1,024 bytes |
| 1 MiB | 1,048,576 bytes |
| 1 GiB | 1,073,741,824 bytes |

Prefixes **MB/GB** are decimal, while **MiB/GiB** are binary. Some system interfaces historically used inconsistent labels, so always verify the specific convention.

### 29.1. Network speed example

100 Mb/s (megabits/s) corresponds to a nominal byte rate of:

\[
100{,}000{,}000/8=12{,}500{,}000\;\text{bytes/s}
=12.5\;\text{MB/s}.
\]

Actual transfer time also includes protocol overhead, round-trips, device limits, and network conditions.

### 29.2. Drive capacity example

1 TB in decimal notation is \(10^{12}\) bytes, approximately **931.3 GiB**. Displayed differences come from unit conventions, in addition to partitioning, metadata, and reserved system space.

## 30. CPU-bound, memory-bound, and I/O-bound

### 30.1. CPU-bound

A program spends most of its time on CPU computation, such as heavy numerical processing or encryption/compression.

Improvements may come from better algorithms, optimized libraries, vectorization, parallelization, or suitable hardware.

### 30.2. Memory-bound

A program is limited by the **latency/bandwidth of the memory system**. A very simple operation over massive amounts of data may spend more time waiting to read/write bytes than computing.

Pay attention to locality, data layout, RAM access count, and cache misses.

### 30.3. I/O-bound

A program spends significant time waiting on storage devices, networks, or external services.

Improvements can come from:

- Reducing round-trips.
- Batching or streaming.
- Caching in the right places.
- Efficient database queries and indexes.
- Bounded asynchrony/concurrency.
- Devices or networks suited to the workload.

### 30.4. Bottlenecks can shift

When one step is optimized, another step may become the new bottleneck. Therefore, **do not permanently label a workload CPU-bound across all stages**; re-measure after changes.

## 31. Parallelization and Amdahl's Law

Suppose the non-parallelizable part takes fraction \(s\) of total time, while the remainder divides ideally across p processors. Maximum speedup in the model:

\[
S(p)=\frac{1}{s+(1-s)/p}.
\]

With \(s=0.2\), \(p=4\):

\[
S(4)=\frac{1}{0.2+0.8/4}=2.5.
\]

As core count grows without bound:

\[
\lim_{p\to\infty}S(p)=\frac{1}{s}=5.
\]

### 31.1. Why is real speedup lower?

The model above ignores:

- Thread creation and synchronization costs.
- Cache and RAM contention.
- I/O waits.
- Imbalanced workloads.
- Queue, lock, and data-transfer overhead.

**Adding cores will not fix a sequential step or a slow network service.**

## 32. Buffering, queues, and backpressure

~~~text
Producer creates tasks
        |
        v
   Queue/buffer
        |
        v
 Consumer / device
        |
        v
     Complete
~~~

**Buffering** batches or temporarily holds data to smooth rate mismatches between components. It can reduce small operations, yet consumes RAM.

**Backpressure** is the mechanism that slows or pauses the producer when the consumer cannot keep up.

### 32.1. When arrival rate exceeds processing rate

If a producer submits an average of 130 tasks/s while a worker stably processes 100 tasks/s, the queue tends to grow unboundedly unless the system enforces limits, rejects requests, buffers temporarily, or adds processing capacity.

### 32.2. Little's Law

In steady state under appropriate assumptions:

\[
L=\lambda W,
\]

where L is the average number of tasks in the system, \(\lambda\) is average throughput, and W is the average time a task spends in the system.

For example, a throughput of 100 requests/s and an average residence time of 0.2 s corresponds to roughly **20 requests** in the system on average.

This is an average relationship; it does not mean every request takes exactly 0.2 seconds.

## 33. Python: reading a file in chunks instead of loading all into RAM

A practical example is computing the **SHA-256** of a large file:

~~~python
import hashlib
from pathlib import Path

def sha256_file(path: str | Path, chunk_bytes: int = 1024 * 1024) -> str:
    if type(chunk_bytes) is not int or chunk_bytes <= 0:
        raise ValueError("chunk_bytes phai la so nguyen duong")

    digest = hashlib.sha256()

    with open(path, "rb") as stream:
        while True:
            chunk = stream.read(chunk_bytes)
            if not chunk:
                break
            digest.update(chunk)

    return digest.hexdigest()
~~~

The type syntax **str | Path** requires a Python version supporting union syntax (e.g., Python 3.10+).

### 33.1. Analyzing the path

1. Runtime opens the file and creates a file object.
2. Each `read` requests one chunk.
3. The OS may serve from the page cache or read the device.
4. Data arrives in a `bytes` object inside the process.
5. CPU/library computes and updates the digest.
6. `with` closes the file upon completion or exception.

### 33.2. Cost

For an N-byte file and maximum chunk size C bytes:

- We do not have to hold all N bytes in a single Python object.
- Direct memory for a chunk is O(C), aside from hash state and other buffers.
- Total data to read and process is N bytes, giving an O(N) time cost bound at constant cost per byte.

One cannot conclude the whole OS uses only O(C) RAM because the **page cache may retain many more pages**.

### 33.3. File changing while being read

If another process modifies the file during reading, the hash reflects the bytes actually read rather than automatically guaranteeing an atomic snapshot of a fixed version.

## 34. Measuring time: elapsed vs. CPU time

~~~python
from time import perf_counter

start = perf_counter()
result = sum(range(1_000_000))
elapsed = perf_counter() - start

print("Ket qua:", result)
print("Thoi gian (giay):", elapsed)
~~~

**perf_counter** measures elapsed time with appropriate resolution.

### 34.1. Measure multiple times

A single run can be affected by the scheduler, caches, background tasks, CPU turbo, and temperature. When comparing two approaches, use the same data, same conditions, and perform multiple controlled runs.

### 34.2. Wall time and CPU time

- **Elapsed / wall-clock time:** actual real-world time elapsed.
- **CPU time:** CPU time charged by the measurement tool to the process/threads per its definition.

Waiting two seconds on a network call increases wall time by two seconds while increasing CPU time by much less.

### 34.3. Do not infer SSD performance from a sum-of-integers benchmark

The Python example above is not designed to measure SSD or I/O speed. Choose benchmarks that reflect the **target workload**.

## 35. Diagnosing resources with multiple metrics

| Symptom | Metrics to inspect |
| --- | --- |
| CPU continuously busy | Per-core usage, user/kernel time, workload |
| Machine stutters when switching apps | Available RAM, swap, page faults, memory pressure |
| Slow file reads | Cache, device latency, queue depth, request size |
| Slow API | Network RTT, queue time, DB latency, app processing |
| Many threads without speedup | Amdahl, lock contention, cache/memory bandwidth |
| Drive starts fast then slows | Thermal state, device cache, sustained write behavior |
| Slow database | Query plan, indexes, round-trips, transactions, I/O |

### 35.1. Metrics require proper interpretation

High RAM usage may be due to **reclaimable page cache**. 100% CPU utilization may indicate the CPU is working productively, not necessarily a bug. Conversely, low CPU usage with high latency may indicate waiting on network/disk.

### 35.2. Measure the slowest stage

If a request consists of 180 ms of DB queries and 2 ms of Python processing, optimizing Python from 2 ms to 1 ms reduces the total only slightly. Prioritize the **critical path** and measured slow causes.

## 36. Persistent storage, power loss, and backups

**Persistent storage** preserves data across normal shutdowns, yet **does not guarantee data can never be lost**.

Risks include:

- Drive, controller, or power failure.
- Accidental deletion, logic bugs, or malware.
- Unsynchronized writes.
- Simultaneous failure of multiple devices.
- Disasters or operational mistakes.

### 36.1. RAM is not a backup

Increasing RAM does not create data copies that survive power loss.

### 36.2. RAID does not replace backups

RAID can improve availability or hardware fault tolerance depending on configuration; it does not save data from accidental deletion, logic errors, or ransomware.

### 36.3. Designing for critical data

Consider:

- Appropriate transactions and synchronization.
- Backups and **restore testing**.
- Permissions, logging, and monitoring.
- RPO/RTO targets if required by business needs.

## 37. Memory and device protection

The operating system cooperates with hardware to control resources:

- **Privilege modes:** separate kernel and application execution.
- **Page permissions:** restrict read/write/execute.
- **Process address spaces:** isolate memory between applications.
- **Drivers and IOMMU (if present):** help manage memory access from DMA devices.
- **Filesystem permissions:** control which users/processes may read or write files.

These mechanisms do not fix business-level authorization bugs, SQL injection, race conditions, or improper data access policies. **Software must still enforce authorization at decision points and authoritative write points.**

## 38. Case study: a slow grading service

A grading service:

~~~mermaid
flowchart LR
    A["Receive submission via network"] --> B["Query DB metadata"]
    B --> C["Read submission from storage"]
    C --> D["CPU runs grader"]
    D --> E["Write result to DB"]
    E --> F["Notify"]
~~~

| Stage | Prominent potential resources | What to inspect |
| --- | --- | --- |
| Receive submission | NIC, queue server | Receive time and worker wait |
| Metadata | DB, RAM/cache | Query plan, round-trip count |
| Read submission | SSD, object storage, cache | Random I/O, size |
| Run grader | CPU, RAM, sandbox | CPU time, memory limits |
| Write result | DB, log, SSD | Transaction/commit latency |
| Notify | Broker, network | Retries, timeouts, idempotency |

### 38.1. Optimization choices must follow the bottleneck

- Grader maxing out CPU with many independent jobs → consider parallelization / CPU upgrade.
- Heavy swapping → increase RAM or reduce footprint.
- Reading many small files → improve I/O batching, caching, or SSD.
- Slow DB queries → indexes, query plans, batching, or data structures.
- Network dominates time → reduce round-trips or change architecture.

**No single component fixes every stage of a system.**

## 39. Common misconceptions

| Misconception | Why it is wrong | Accurate understanding |
| --- | --- | --- |
| CPU stores all data | RAM and storage are needed for large datasets | CPU uses registers/caches and memory hierarchy |
| RAM is a fast disk | Persistence across power loss differs | RAM is volatile, SSD/HDD is persistent |
| High GHz always runs fast | IPC, caches, workloads, algorithms differ | Measure real results |
| More cores speed up linearly by core count | Sequential portions and overhead | Amdahl and measure parallelism |
| CPU cache is the page cache | Management layers differ | Hardware cache vs. OS file cache |
| Page faults always read SSD | Demand-zero, COW, protection exist | Identify the fault type |
| High RAM usage means out of RAM | Reclaimable buffers exist | Inspect memory pressure |
| Fast SSD makes APIs fast | May be waiting on network/DB/CPU | Measure each stage |
| M.2 is always NVMe | Form factor/slot differs from protocol | Check specifications |
| `write` complete means absolute durability | Buffer layers and failure risks remain | Sync and backup per contract |
| High bandwidth means low latency | Two distinct quantities | Measure both |
| Reading a file always reads physical disk | Page cache exists | Distinguish warm/cold cache |
| DMA means CPU does nothing | CPU/OS manage requests | DMA avoids per-byte copying |
| One I/O always equals one interrupt | Polling and coalescing exist | Depends on driver |
| Thread locals are always safe | May reference shared data | Synchronization needed |
| Upgrading RAM gives backups | RAM loses data on power off | Durable backups needed |

## 40. Applied exercises

### Exercise 1 — Component roles

A program reads a score file on an SSD, sums the scores, and displays the result. What do the CPU, RAM, SSD, and display do?

### Exercise 2 — Machine instructions

Describe fetch–decode–execute and explain why one line of Python is not equal to one CPU instruction.

### Exercise 3 — Clock speed and IPC

A workload executes 1.2 billion instructions, average IPC is 1.5, and clock is 2 GHz. Compute the ideal time and state two reasons real time differs.

### Exercise 4 — ISA

Why does an x86-64 machine-code program not run directly on a CPU supporting only AArch64? Name two approaches.

### Exercise 5 — Cache locality

Compare row-wise and column-wise traversal of a row-major array. Do they have the same Big-O?

### Exercise 6 — RAM pressure

A laptop runs many apps and swaps continuously. When is upgrading RAM more helpful than replacing the CPU?

### Exercise 7 — Page fault

Name three page fault scenarios that do not necessarily read from SSD/HDD.

### Exercise 8 — Two file reads

Why might a second read of a file be faster than the first with no hardware changes?

### Exercise 9 — SSD and HDD

Which device is usually better suited for many small random accesses, and which can suit storing very large, infrequently accessed archives?

### Exercise 10 — I/O path

Describe the path from a stored file through RAM/CPU to a result sent over the network.

### Exercise 11 — DMA

What does DMA do? Why must the CPU and OS still participate?

### Exercise 12 — Speed units

How many MB/s is 80 Mb/s under the arithmetic bound? In that model, what is the minimum time to download 100 MB?

### Exercise 13 — IOPS

25,000 IOPS, each request transferring 8 KiB. Compute KiB/s and MiB/s.

### Exercise 14 — Amdahl

Sequential fraction s=0.25, 4 ideal cores. Compute speedup and the limit with infinite cores.

### Exercise 15 — Writing files

Distinguish `write`, `flush`, `fsync`, and backup. Why is a single `write` insufficient to guarantee absolute durability?

### Exercise 16 — Streaming

A 15 GB file needs its SHA-256 computed while application RAM is limited. Why does reading in chunks help, and what other RAM might still be used?

### Exercise 17 — CPU-bound or I/O-bound

A request uses 5 ms of CPU and waits 200 ms on a network service. Which phase dominates, and what are two ways to improve it?

### Exercise 18 — Queues

A worker processes 100 tasks/s, while a producer continuously submits 130 tasks/s. How does the queue behave, and what should be done?

### Exercise 19 — Little's Law

A steady-state system processes 250 requests/s with an average time in the system of 0.12 s. Compute the average number of requests present.

### Exercise 20 — Consistency

A DB commit finishes, yet sending the notification email fails. Will upgrading CPU/SSD guarantee fixing this bug? What design is needed?

## 41. Solution hints

**Exercise 1.** SSD holds the file; OS/driver brings data into an appropriate memory region; RAM holds active data being processed; CPU performs the additions; display receives visual output via graphics subsystem/driver.

**Exercise 2.** Fetch retrieves the instruction, decode interprets it, execute carries it out. A line of Python passes through the runtime and may require many machine instructions / library calls.

**Exercise 3.** \(T=1.2\times10^9/(1.5\times2\times10^9)=0.4\) seconds. Cache misses, varying clock speeds, the scheduler, and real IPC differ from the assumptions.

**Exercise 4.** Two ISAs have different instruction encodings. One can recompile for AArch64 or use an appropriate emulation / binary translation environment.

**Exercise 5.** With contiguous row-major layout, row-wise traversal usually has better spatial locality. Both visit R×C elements, giving the same Θ(RC) steps.

**Exercise 6.** When insufficient RAM causes constant swapping/re-reading of pages, adding RAM or shrinking the active dataset can be effective. If CPU-bound, upgrading the CPU fits better; measure first.

**Exercise 7.** Demand-zero, copy-on-write, and protection faults do not necessarily read from disk. A TLB miss also does not mean reading the SSD.

**Exercise 8.** The OS may serve the second read from the page cache in RAM. Controlled testing is needed because background tasks and system state also affect timing.

**Exercise 9.** SSDs usually have an advantage for many small random I/Os; HDDs can have a cost/capacity advantage for large archives. Consider durability, recovery, and workload.

**Exercise 10.** Application calls read, OS/cache/driver supplies data into RAM, CPU processes/decodes, and then the network stack and NIC send the response out. The CPU does not necessarily copy every byte across each component.

**Exercise 11.** DMA transfers data between a device and RAM without CPU instructions copying every byte. The CPU/OS still configure buffers, permissions, requests, and handle completion.

**Exercise 12.** 80 Mb/s = **10 MB/s**; 100 MB / 10 MB/s = **10 seconds** ideally, excluding overhead.

**Exercise 13.** 25,000×8 = **200,000 KiB/s**, equivalent to **195.3125 MiB/s**.

**Exercise 14.** \(S(4)=1/(0.25+0.75/4)=1/0.4375\approx2.286\). Limit is \(1/0.25=4\times\).

**Exercise 15.** `write` sends data to the write mechanism; `flush` pushes the file object's buffer; `fsync` requests OS file sync; backup protects against other data loss types. Cache layers and hardware faults prevent `write` from guaranteeing absolute durability.

**Exercise 16.** Chunked reading avoids allocating a 15 GB `bytes` object; direct application RAM stays O(C) per chunk, though runtime buffers and the OS page cache still use memory.

**Exercise 17.** Network waiting dominates. One can reduce round-trips/batching or optimize the target service and bounded async execution; raising GHz only affects the small CPU part.

**Exercise 18.** Arrival rate exceeds processing rate, so the queue grows along with latency and RAM if unbounded. Add capacity, backpressure, bounds, or scheduling policies.

**Exercise 19.** \(L=\lambda W=250\times0.12=30\) requests on average.

**Exercise 20.** No. This is consistency across side effects; it requires transactions, retries/idempotency, and potentially a transactional outbox with a notification worker.

## 42. Self-assessment checklist

### Hardware

- [ ] Distinguish CPU, registers, caches, RAM, and storage drives?
- [ ] Understand fetch–decode–execute and ISA?
- [ ] Avoid equating GHz with application speed?
- [ ] Distinguish core, logical processor, and software thread?
- [ ] Understand the memory hierarchy and locality?

### Memory and storage

- [ ] Distinguish virtual/physical addresses and TLB/page faults?
- [ ] Distinguish volatile RAM from SSD/HDD?
- [ ] Know page cache differs from CPU cache?
- [ ] Understand why insufficient RAM can cause thrashing?
- [ ] Avoid equating `write` success with absolute data safety?

### I/O and performance

- [ ] Describe file read/write and network transmission flows?
- [ ] Understand drivers, interrupts, DMA, and buses?
- [ ] Distinguish latency, bandwidth, throughput, and IOPS?
- [ ] Correctly use bit/byte and MB/MiB units?
- [ ] Identify CPU-bound, memory-bound, and I/O-bound workloads?
- [ ] Measure performance with attention to workload, caches, and concurrency?
- [ ] Bound buffers, memory, and queue depths?

### Real systems

- [ ] Distinguish hardware optimization from fixing business bugs?
- [ ] Know transactions and backups solve different problems?
- [ ] Understand process and device access permissions?
- [ ] Propose measurements to verify bottlenecks before upgrading?

## 43. Summary

The **CPU** executes instructions and computes; **registers and caches** hold data/instructions near execution; **RAM** stores working data; **SSD/HDD** preserves files across runs; and **drivers, controllers, I/O devices, and the operating system** coordinate data exchange.

Real computer operation is not simply a **CPU → RAM → disk** line. There are multiple cache layers, virtual addresses, page caches, DMA, interrupts, buffers, and queues. Therefore, when a program is slow, separate **CPU compute cost**, **memory access**, **disk I/O**, and **network or service wait time**.

Algorithms, data structures, parallelism, locality, and filesystem contracts strongly affect outcomes. **A fast SSD will not fix a poor SQL query; many cores do not erase sequential steps; adding RAM does not create backups.**

The core question is: **"Where are instructions executing, which memory tier holds the data, which step is waiting on I/O, and which resource truly limits the result?"** Answering with evidence helps choose the right solution for real programs and systems.
