# What Is a Computer System: Hardware, Software, and the Execution Environment

A computer is more than just a CPU or a laptop. When a program opens a file, displays an image, or sends a request over the Internet, multiple components must work together: electronic circuits process bits, memory holds data currently in use, the operating system allocates resources, and libraries provide functionality to the application. Understanding this coordination is the first step in explaining why a program runs successfully, runs slowly, encounters errors, or produces different results in two different environments.

## Learning Objectives

After this lesson, you will be able to:

1. Describe a computer system as a collection of components that process, store, and exchange information, rather than equating it with a specific physical device.
2. Distinguish the roles of the CPU, RAM, cache, storage devices, and input/output (I/O) devices.
3. Explain the software layers: firmware, operating system, drivers, libraries, runtime, and applications.
4. Trace the basic steps from source code to a running process and to a file read operation.
5. Identify the elements of an execution environment, as well as the differences between running directly on the OS, in a virtual machine, and in a container.
6. Use the layered model to form an initial hypothesis for a performance issue or system error.

## 1. What Does a Computer System Actually Consist Of?

A **computer system** is a collection of hardware, software, data, and operating conditions that work together to **receive input, process, store, and exchange information** for a specific purpose.

For example, when you type a character into an editor:

1. The keyboard or touchscreen generates an input signal.
2. Device hardware and control software convert the signal into an event that the program can handle.
3. The CPU executes the editor's instructions; RAM holds the state of the currently open document.
4. The graphics subsystem renders the character onto the screen.
5. When you select **Save**, the application asks the operating system to write the data to a file system; the storage device retains the data after the application closes.

A phone, a server, an embedded computer in a car, or a cluster of servers serving a website are all examples of computer systems. They differ in scale and physical devices, yet they all solve similar problems: data representation, computation, resource management, and communication.

You can view a system through three questions:

| Question | Related Components | Example |
| --- | --- | --- |
| **What performs the computation?** | CPU, GPU, digital circuits, memory | The CPU executes an instruction to add two numbers |
| **What specifies what needs to be done?** | Application, libraries, operating system, firmware | The application requests to read a file |
| **Under what conditions does the program run?** | CPU architecture, operating system, runtime, configuration, resources, access permissions | The program has the required libraries and permission to read the file |

These three perspectives are interconnected. The same program file may fail to run on another machine if the CPU architecture differs, a runtime is missing, configuration is incorrect, or permissions are insufficient.

## 2. Hardware: Where Data Becomes Physical Operation

At a low level, computers use electronic circuits to represent and transform information. A **bit** has two logic values, `0` or `1`; eight bits form a **byte**. Bits can encode numbers, characters, colors, memory addresses, machine instructions, and many other kinds of data. Digital logic circuits are built from logic gates such as AND, OR, and NOT; from these, adders, registers, control units, and more complex components are constructed.

Crucially, **how bits are interpreted depends on context**. The bit sequence `01000001` can represent the integer 65 or the character `A` in ASCII. Hardware manipulates bits according to instructions; software decides what they mean in a given problem.

### 2.1. Main Components

| Component | Primary Function | Key Point to Remember |
| --- | --- | --- |
| **CPU (Central Processing Unit)** | Fetches, decodes, and executes machine instructions; controls execution flow | May have multiple cores; program speed does not depend on clock rate alone |
| **Registers** | Hold operands, addresses, and status currently used by the CPU | Very fast, very small capacity |
| **CPU Cache (L1/L2/L3)** | Holds copies of frequently used data or instructions to reduce accesses to slower memory | Cache hits or cache misses can strongly affect execution time |
| **RAM** | Holds instructions and data currently in use by the system | Working memory; typically loses contents when power is lost |
| **SSD/HDD** | Stores files, applications, and long-term data | Data generally persists after power-off, but access is slower than RAM |
| **Input/Output (I/O) Devices** | Receive or output information: keyboard, display, USB, sensors, etc. | Requires communication through appropriate controllers and software |
| **Network Interface (NIC/Wi-Fi)** | Sends and receives data over a network | Networks have their own latency, bandwidth, and failure modes |
| **Bus / Hardware Interconnects** | Transfers data and signals between components | Transfer bandwidth and latency also limit performance |
| **GPU (if present)** | Handles massive volumes of parallel computations, especially for graphics | Suited for specific workloads; does not replace all CPU tasks |

### 2.2. How Do CPU, RAM, and Disk Work Together?

When you launch an application, the operating system sets up a process and maps the required machine code and data into the process's address space. Data pages are brought into RAM as needed; the CPU fetches instructions, operates on registers, and reads/writes data through the memory hierarchy.

The following simplified diagram shows storage types ordered by logical distance from the CPU:

```text
                 CPU executing instructions
                  │
              Registers
                  │
             L1/L2/L3 Cache
                  │
                 RAM
                  │
          SSD/HDD (file storage)
```

This is a model for understanding access levels; **it does not mean every byte travels sequentially through every tier** on every operation. The CPU can use caches, I/O devices can transfer data via DMA, and the operating system can use file caches. In general, tiers closer to the CPU are faster and smaller; tiers farther away have larger capacity but typically incur higher access times.

For example, the same algorithm summing elements in an array can run fast when the data fits in cache and much slower when it constantly waits to fetch data from RAM. Therefore, *how a program accesses memory* also affects performance, alongside the number of operations.

**Important Distinctions:**

- **RAM is not SSD:** RAM holds active working state; SSD stores persistent files. When saving a document, data may still reside in buffers/caches before being written to the physical device.
- **Capacity does not equal speed:** 32 GB of RAM does not automatically make the CPU compute twice as fast as 16 GB of RAM. It helps if the application previously lacked memory or had to continuously swap data with the storage device.
- **More cores do not automatically speed up a single task:** The program must have work that can run concurrently and still incurs coordination overhead.

## 3. Software: The Layers That Turn Hardware into Useful Tools

Hardware understands machine instructions and electrical signals. Application developers typically work at higher abstraction layers: files, windows, sockets, processes, strings, and objects.

| Software Layer | Role | Examples |
| --- | --- | --- |
| **Firmware** | Code close to hardware; initializes, configures, or controls certain devices | UEFI, SSD firmware |
| **Operating System (OS)** | Manages resources and provides controlled interfaces to use hardware | Linux, Windows, macOS |
| **Kernel** | Privileged core component managing CPU, memory, processes, devices, file systems, and networking | Linux kernel, Windows NT kernel |
| **Driver** | Enables the operating system to communicate with a specific device | Network card driver or storage controller driver |
| **Library** | Provides reusable functions and data structures for programs | C standard library, JSON processing library |
| **Runtime** | Supports a program at execution time, depending on the language/platform | JVM, .NET runtime, Python interpreter |
| **Application** | Performs user or business tasks | Web browser, editor, web server |

One way to visualize the typical path of an I/O request:

```mermaid
flowchart TB
    A["Application: wants to read a file"]
    B["Library or runtime"]
    C["OS API / system call"]
    D["Kernel: permission checks, file system, cache"]
    E["Driver and storage controller"]
    F["Storage device"]
    A --> B --> C --> D --> E --> F
```

The diagram shows a typical path, not a rule that every instruction passes through every layer. **The CPU executes a program's machine instructions directly in user mode**; the program transitions to the kernel when it needs protected services such as I/O or process management. Libraries and runtimes may be optional layers, and part of the data being read may already be in cache, avoiding physical device access.

### Why Do We Need an Operating System?

Suppose two applications both want to use the CPU, RAM, disk, and network card. If each application had full unrestricted control over hardware, they could easily contend with or corrupt each other's data. The operating system provides mechanisms for:

- **CPU scheduling:** deciding which thread runs at what time on each core.
- **Virtual memory and memory protection:** creating isolated address spaces for processes and managing mappings from virtual addresses to physical memory.
- **Processes and threads:** organizing execution units, state, and resources.
- **File systems:** providing file names, directories, permissions, and unified read/write operations.
- **I/O and networking:** coordinating devices, buffers, sockets, and data exchange.
- **Protection and access control:** preventing a program from arbitrarily accessing another program's data or devices.

An operating system cannot eliminate all failures: applications can still hang, data can be corrupted if storage fails, and networks can drop connections. However, these mechanisms establish the foundation for sharing resources, isolating faults, and operating reliably.

## 4. Execution Environment: Why Can the Same Source Code Run Differently?

An **execution environment** is the full set of conditions required by and affecting a running program: hardware or CPU architecture, the operating system and its interfaces, the program loader, libraries/runtime, resources, permissions, configuration, and dependent services.

Consider a program compiled on machine A and moved to machine B. There are at least six factors to check:

| Factor | Practical Question | Potential Symptoms |
| --- | --- | --- |
| **CPU Architecture / ISA** | Is the executable built for x86-64 or ARM64? | Cannot execute machine instructions of another architecture without an appropriate compatibility/emulation layer |
| **OS and ABI** | Which executable format, calling convention, and system interface does the program use? | A Linux executable does not run natively on Windows by default |
| **Libraries and Runtime** | Are the right versions of libraries, JVM, Python, or .NET present? | Missing library errors or incompatible version failures |
| **Permissions and Resources** | Does it have permission to read files, write directories, or open network ports? Is there enough RAM/CPU/disk? | `Permission denied`, out of memory, inability to bind a port |
| **Configuration** | Are environment variables, working directory, config files, and timezone correct? | File not found, connecting to the wrong server, incorrect timestamps |
| **External Services** | Are DNS, network, databases, and APIs available and running? | Timeouts, connection refused, authentication errors |

Two easily confused concepts:

- **ISA (Instruction Set Architecture)** describes the instruction set and rules that machine software must follow for the CPU to execute it. Examples: x86-64, ARM64.
- **ABI (Application Binary Interface)** describes binary-level conventions so compiled components can interoperate, such as calling conventions, data layout, and linking rules. Whether a program runs depends on many conditions, not just the CPU name.

Sometimes people say "it works on my machine" because the source code is identical, yet the **execution environment is not**. For example, an application calls an API via the environment variable `API_URL`. On the development machine, this variable points to the right server; on the deployment machine, it may be missing or pointing to the wrong address. The failure is a configuration issue even though the data-processing algorithm is correct.

## 5. From Source Code to a Running Program

To see how the layers relate, let us trace a small program. The example below uses **C in a Unix-like environment** (Linux or macOS with a C compiler) to make the compilation step and file operations clear.

Create `main.c`:

```c
#include <stdio.h>

int main(void) {
    FILE *file = fopen("thong-bao.txt", "r");
    if (file == NULL) {
        perror("Khong mo duoc tep");
        return 1;
    }

    char line[128];
    if (fgets(line, sizeof(line), file) != NULL) {
        printf("%s", line);
    }

    fclose(file);
    return 0;
}
```

In a Unix-like terminal, in the same directory:

```sh
printf 'Xin chao tu he thong!\n' > thong-bao.txt
cc -std=c11 -Wall -Wextra main.c -o demo
./demo
```

Expected output:

```text
Xin chao tu he thong!
```

Stage-by-stage breakdown:

1. **Source code:** `main.c` contains human-readable C statements. Names such as `fopen`, `fgets`, and `printf` are library function interfaces.
2. **Compilation and linking:** the compiler translates C code into machine code for the target architecture; the linker combines the necessary parts and produces the executable `demo`. The program may still depend on shared libraries at runtime.
3. **Loading and process creation:** when you invoke `./demo`, the shell asks the operating system to execute the file; the loader sets up the address space, maps code/data sections, and prepares required libraries.
4. **Execution:** the CPU runs the process's instructions. Data and addresses flow through registers, caches, and RAM; the operating system schedules the process alongside other processes.
5. **Reading the file:** `fopen` and `fgets` use the C library, ultimately relying on operating system services to access the file. The kernel checks permissions and serves data from cache or the storage device as needed.
6. **Printing output and exiting:** `printf` writes to the standard output stream, which here is attached to the terminal. The program closes the file, returns exit code `0`, and the operating system reclaims the process's resources.

### How Does Compilation Differ from Interpretation?

The C example above produces a **machine-code executable** for a specific platform. With Python, a statement like:

```python
print("Xin chào từ Python")
```

is typically executed through the **Python interpreter** and its runtime. The Python interpreter itself is a program built for the host operating system and CPU architecture. Some environments use bytecode or runtime compilation mechanisms; thus "interpreted" does not mean the CPU understands Python code directly. **Ultimately, the CPU still executes machine instructions** of the appropriate program or runtime.

In summary, **source code → translation/execution mechanism → machine code executed by the CPU** is the core relationship, even though details vary by language.

## 6. Processes, Threads, and Memory While a Program Runs

### 6.1. What Is a Process?

A **program** can be a file containing code and data. A **process** is an active execution of a program, with state and resources managed by the operating system: a virtual address space, threads, open files, and associated privilege metadata.

You can open two windows of the same application without them necessarily sharing all memory or running in the same process; the organization depends on application design. Conversely, a single application may spawn multiple processes working together.

Inside a process, there are typically:

- **Text/code segment:** the instructions to be executed.
- **Static data segment:** global variables and long-lived data.
- **Heap:** dynamically allocated memory on demand.
- **Per-thread stacks:** function call frames and local variables following compilation conventions.

This is a conceptual model; actual layout depends on the operating system, architecture, and runtime. Addresses used by a program are generally **virtual addresses**; the operating system and memory management hardware map them to physical pages as needed. As a result, two processes can use the same virtual address value without implicitly pointing to the same physical data.

### 6.2. Threads, Concurrency, and Parallelism

A **thread** is a schedulable stream of execution; multiple threads within the same process generally share the address space while maintaining their own stack and execution state.

- **Concurrency:** multiple tasks make progress over overlapping time periods; a single CPU core can still alternate between threads.
- **Parallelism:** tasks actually execute simultaneously, such as across multiple CPU cores.

For example, a browser can process user input while waiting for network data. Waiting on the network is an I/O operation; the CPU does not need to spin executing instructions just to "wait" for packets to arrive. The operating system can switch the CPU to other work.

Sharing memory makes data exchange convenient, but if two threads update the same variable without proper synchronization, the outcome can depend on execution order (*race condition*). This is why system foundations lead directly into topics of locks, synchronization, and thread safety.

## 7. How Does a Web Request Travel Through the System?

Consider opening a web page in a browser. When content must be fetched from a server over HTTPS, the event flow might look like this:

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant O as Operating System
    participant N as Network
    participant S as Server
    U->>B: Enter page address
    B->>O: Request network connection
    O->>N: Send data through network device
    N->>S: Forward request
    S-->>N: Return response
    N-->>O: Deliver data back to machine
    O-->>B: Provide data to application
    B-->>U: Render content
```

An actual page load may include DNS lookup, connection establishment, TLS negotiation, fetching additional images/scripts, serving cached data, or multiple requests to different servers. The diagram summarizes only the main path.

Let us map foundational components onto this flow:

1. **CPU and RAM on the client:** the browser handles the UI, renders the page, and stores active state.
2. **Operating system and network card:** provide sockets, run parts of the network stack, and send/receive data via the network device.
3. **Network:** transports information between endpoints; latency, packet loss, or disconnects can affect response time.
4. **Server:** also has its own CPU, RAM, storage, operating system, and request-serving processes.
5. **Data services:** the server may read from a cache or query a database. If these services reside on multiple machines, the problem extends into coordination across distributed systems.

If a page loads slowly, the cause could be on the client, the network path, the server, the database, or the page content itself. Looking only at client CPU usage is insufficient to draw a conclusion.

## 8. Running Directly, in Virtual Machines, and in Containers

A program needs an execution environment, but that environment does not have to be a dedicated physical computer.

| Model | Organization | Strengths and Limits to Understand |
| --- | --- | --- |
| **Running directly on the OS** | The program is a process of the host operating system | Minimal indirection; still depends on host OS, libraries, and configuration |
| **Virtual Machine (VM)** | A hypervisor creates virtual hardware for a guest OS; the program runs inside the guest OS | Can run a separate OS environment, at the cost of extra resources and virtualization overhead |
| **Container** | A group of processes isolated at the OS level using mechanisms like namespaces and resource limits; typically packaged with libraries/dependencies | Lighter than running a separate kernel per environment; still shares the host OS kernel |

Conceptual model:

```text
Direct Execution        Virtual Machine (VM)     Container
┌──────────────┐        ┌──────────────┐         ┌──────────────┐
│ Application  │        │ Application  │         │ Application  │
├──────────────┤        ├──────────────┤         │ + deps       │
│ Host OS      │        │ Guest OS     │         ├──────────────┤
├──────────────┤        ├──────────────┤         │ Container    │
│ Hardware     │        │ Virtual HW   │         │ runtime      │
└──────────────┘        ├──────────────┤         ├──────────────┤
                        │ Hypervisor   │         │ Host Kernel  │
                        ├──────────────┤         ├──────────────┤
                        │ Hardware     │         │ Hardware     │
                        └──────────────┘         └──────────────┘
```

The diagram omits certain details such as a hypervisor's host OS and different container implementations. The key point is that **a VM has a guest OS with its own kernel**, whereas **a typical container shares the host kernel**. For instance, a Linux container normally requires a Linux kernel; on machines running another OS, container tooling may run a Linux VM underneath.

Container packaging makes repeating libraries and configurations easier, yet it does not guarantee compatibility with every CPU architecture, every kernel, or every external service outside the container. This is another reason to understand the execution environment before deploying to the cloud.

## 9. Using Foundational Knowledge to Explain Errors and Performance

Instead of blaming every incident on a "weak machine," identify which operation is affected and which component performs it.

| Symptom | Hypothesis to Test | Useful Signals or Questions |
| --- | --- | --- |
| Long computation, CPU continuously busy | Operation-heavy algorithm, underutilized cores, CPU contention | How much CPU is the process using? Can the work be split? |
| Program slows down on large data | Poor memory access patterns, insufficient RAM, frequent disk reads/writes | How do RAM usage, swap usage, and I/O frequency change? |
| File open failure | Wrong path, wrong working directory, missing permissions, nonexistent file | Is the file where the program looks? Under which user account is it running? |
| Works in dev but fails in deployment | Wrong architecture/OS, missing libraries, runtime, or config | Do runtime versions, environment variables, permissions, and architecture match? |
| API call times out | DNS, network path, target service, overload, timeout config | Does the failure occur while connecting or waiting for response? Are there server logs? |
| Multi-threaded program yields inconsistent results | Data races, missing synchronization, execution-order dependency | Are threads writing to shared data or mutating shared state? |

An initial investigation workflow:

1. **Pinpoint the specific symptom:** which operation fails, when does it happen, always or intermittently?
2. **Identify the boundary:** does the issue lie in inputs, application code, runtime, OS, hardware, or external services?
3. **Collect evidence:** error messages, logs, CPU/RAM metrics, I/O, permissions, configuration, response times, and environment versions.
4. **Test one hypothesis at a time:** change a single variable under control and compare results.

For example, seeing `Permission denied` when reading a file is a reason to check **access permissions and file paths** before optimizing the CPU. If two processes race to update shared data, adding RAM will not fix the synchronization bug. Layering prevents fixing the wrong component.

## 10. Applied Exercises

### Scenario A: "I clicked Save, why did the data disappear after rebooting?"

An application only updates variables stored in RAM; the UI displays "Saved" without actually writing to a file or database.

**Question:** Why was the data lost? At which layer must an action be added?

**Suggested Answer:** RAM holds volatile working state and typically loses contents on power loss. The application must perform a durable write operation through the OS to a storage device or data service, and handle write errors. Even when issuing a write call, buffering and sync mechanisms must be understood if durability across crashes is required.

### Scenario B: "The `demo` binary runs on Linux x86-64 but fails to run directly on ARM64."

**Question:** Is the C source code necessarily wrong? What should be checked?

**Suggested Answer:** There is not enough evidence to conclude the source code is buggy. The `demo` binary likely contains x86-64 machine instructions. You should check target architecture, operating system, ABI, and libraries; typically you must recompile for the target environment or use an appropriate compatibility layer.

### Scenario C: "Two threads each increment a shared counter 10,000 times, yet the result is less than 20,000."

**Question:** Why can a simple addition produce the wrong result?

**Suggested Answer:** Reading the value, adding 1, and writing it back may not occur atomically. Both threads can read the same stale value and overwrite each other's updates. Proper synchronization or atomic operations are required—not a faster CPU.

### Scenario D: "The webpage is slow, yet my laptop's CPU is only at 15%."

**Question:** Can we conclude the laptop is unrelated or that the server is definitely overloaded?

**Suggested Answer:** No. Low aggregate CPU does not reveal time spent waiting on the network, waiting on I/O, single-core bottlenecks, blocked tasks, or server-side issues. Measure step-by-step timings and inspect logs/evidence before concluding.

## 11. Core Terminology to Remember

| Term | Brief Meaning |
| --- | --- |
| **Bit / byte** | Binary information units; one byte typically consists of eight bits |
| **CPU / ISA** | Processor executing machine instructions / specification of instructions and architectural rules |
| **RAM / cache / SSD** | Working memory / fast-access buffer memory / long-term persistent storage |
| **Kernel / system call** | Operating system core / interface passing program requests to kernel services |
| **Process / thread** | Managed program execution instance with resources / execution stream within a process |
| **Runtime / library** | Component supporting a program at run time / reusable functional code |
| **Execution environment** | Set of conditions, dependencies, configuration, and resources when a program runs |
| **VM / container** | Environment with a guest OS / isolated process group sharing the host kernel in typical containers |

Try explaining a familiar operation—such as opening an image from disk and sending it over the network—using the keywords **file → kernel → storage device → RAM → CPU → application → socket → network card**. If you can explain which component is responsible at each step and what kinds of errors can occur, you have the initial mental model needed to study digital logic, CPUs, compilers, operating systems, storage, networking, virtualization, and distributed systems in depth.
