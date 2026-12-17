# Code Regions, Initialized Data, and Uninitialized Data

## Learning Objectives

In the **Code and Artifacts** chapter of **RUNTIME_FUNDAMENTALS — Language-Independent Understanding of Runtime**, this lesson helps you:

1. Distinguish **executable code**, **data with initial values**, and **data without initial payload stored in the file**.
2. Understand what the names **.text**, **.rodata**, **.data**, and **.bss** typically represent in some native file formats, while recognizing that these names **are not a universal standard for every runtime**.
3. Explain the path from a **program artifact** on storage to the **address regions** prepared at runtime.
4. Distinguish static data regions from the **stack**, **heap**, dynamic mappings, per-thread data, and code generated at runtime.
5. Analyze implications for file size, memory, startup time, access permissions, and troubleshooting.

> **Scope:** Runtime here refers to the runtime of **programs and software in general**, not tied to any specific programming language. Discussions of sections, segments, and data-region names represent a **common model in native programs**; they are just one way of realizing code and data inside an execution environment.

## 1. Why Separate Code and Data?

For a program to work, the system needs to know **which instructions may be executed**, **which values must be available at startup**, and **which storage regions must be prepared without copying all contents from the file**. Separating these content types enables build tools and the loading environment to:

- Organize distributable contents inside an **artifact** such as an executable, library, firmware, or bytecode package.
- Place code and data into regions with appropriate **access permissions**: execute, read, write.
- Allocate required memory and initialize state before running the program.
- Allow multiple runs or multiple processes to have shared and private regions according to platform capabilities.
- Avoid storing large blocks of identical default values unnecessarily in distribution files.

Still, **not every program has the four sections .text/.rodata/.data/.bss**. An interpreted program may consist solely of text or bytecode; firmware may be organized by flash/RAM addresses; a JIT engine may emit additional machine code after the program starts. One must learn the **role of each region type** before memorizing names from a particular file format.

## 2. Three Core Groups and the Accompanying Constant Region

| Content Type | Conceptual Meaning | Example | Common Convention in Some Native Files |
| --- | --- | --- | --- |
| **Code region** | Instructions or operation representations for the execution component to process | Machine instructions of a compute function; interrupt handler snippet | **.text** section or equivalent code region |
| **Read-only data** | Values readable but unmodifiable through that mapping | Fixed lookup tables, certain constant strings | **.rodata**, data merged with code, or another region |
| **Initialized data** | Storage region whose initial values are prepared from info inside the artifact | Counter starting at 7; pre-populated configuration table | **.data**, initialized TLS data, or equivalent region |
| **Data uninitialized in file** | Region needing space at runtime yet typically not carrying a full block of initial bytes in the file | Large static buffer, static variable defaulting to 0 per platform rules | **.bss**, **.tbss**, zero-fill region, or equivalent |

In the table above, **"uninitialized in file" does not mean "random garbage values at runtime"**. On platforms and storage models specifying **zero-initialization** for static variables, the loader or startup code must ensure the relevant region appears as zero values before program use. Conversely, an allocation region not initialized by another mechanism **cannot by default be read assuming zeros**.

### Language-Neutral Example

Read the following description as **pseudocode** to analyze roles; it makes no commitment regarding which sections a specific compiler will emit:

~~~text
function process(input_num):
    temp_val = input_num * 2
    return temp_val + counter

fixed_constant: LABEL_TABLE = ["OK", "WARN", "ERROR"]
static_var: counter = 7
static_var: buffer[1_000_000]    // defaults to zero if environment specifies

at runtime:
    new_region = dynamic_allocate(4096)
~~~

A reasonable analysis:

- **Behavior of `process`** is represented as machine instructions, bytecode, or another instruction form; if native machine code exists, instructions typically reside in the code region.
- **`LABEL_TABLE`** may be represented in read-only data, inside code, inside a runtime-managed object store, or constructed dynamically.
- **`counter = 7`** is a classic example of initialized data preserved across the artifact.
- **`buffer`** may reside in a zero-fill region similar to **.bss**, if statically allocated and platform rules guarantee an initial value of 0.
- **`temp_val`** may live on the stack, in a register, or not even occupy a separate memory slot after optimization.
- **`new_region`** allocated at runtime may belong to the heap or another allocator; it **does not become .bss** merely because it initially holds no useful data.

A compiler may eliminate variables, merge constants, regenerate data, or move state into registers. Thus, the classification table describes **common understandings**, not a strict one-to-one contract mapping source declarations to file sections.

## 3. From Artifact on Disk to Program Image in Memory

Two objects must be distinguished:

- **Artifact in storage (file/image):** holds actual distributed bytes, metadata, symbol tables if any, descriptions of regions to load, and auxiliary info.
- **Runtime memory image:** active address regions when the program runs, including mapped or loaded contents, zero-fill regions, stack, heap, and regions created later.

Illustrative example for a native program with static initialization info:

~~~mermaid
flowchart LR
    subgraph F["Stored artifact"]
        FT["Pre-built code<br/>instruction bytes"]
        FR["Read-only data<br/>pre-built values"]
        FD["Initialized data<br/>initial bytes"]
        FB["Zero-fill region descriptor<br/>size + attributes"]
    end
    subgraph M["Runtime address space"]
        MT["Code region<br/>typically read + execute"]
        MR["Read-only data region"]
        MD["Writable data region<br/>with initial values"]
        MB["Writable data region<br/>prepared per init rules"]
    end
    FT --> MT
    FR --> MR
    FD --> MD
    FB -. "reserve region / zero-fill" .-> MB
~~~

Connections only describe **content and purpose relationships**. On operating systems with virtual memory, code and data regions may be **file-mapped** and demand-paged, without necessarily copying everything into RAM right at startup. On embedded systems, code may execute directly from flash (*execute in place*) or be copied to RAM. Zero-fill regions may rely on a shared zero page and allocate private physical pages only upon write.

### Distinguishing Sections, Segments, and Address Regions

| Concept | Role | What to Remember |
| --- | --- | --- |
| **Section** | Unit organizing content and metadata typically used by linker/debugger | May have names like **.text**, **.data**, **.bss** in ELF; other formats use different names and layouts. |
| **Loadable segment / region** | Describes byte sets and addresses the loader must set up at runtime | A single segment may span **multiple sections**; permissions and loading rules typically apply at segment/region level. |
| **Runtime address region** | An address range the program may access under granted permissions | May arise from file mapping, anonymous mapping, allocator, stack, JIT, or device; need not have a corresponding section in the file. |
| **Memory page** | Unit of mapping/protection/management in paged systems | Need not align with section boundaries; data may occupy physical memory only when needed. |

Particularly in **ELF**, the section table serves tool organization/inspection, while **program headers** describe how segments are loaded. When analyzing what appears in memory at runtime, do not infer solely from section names: inspect **load descriptors** and loader mechanisms. Formats like **PE**, **Mach-O**, or firmware packages have their own terms and rules.

## 4. Code Region: Holding Executable Operations

In native programs, the code region typically contains **instruction bytes that the CPU can decode and execute**. Some formats place code in a section named **.text**; the portion actually mapped at runtime generally carries **read and execute** permissions per platform protection mechanisms.

Notes:

1. **Code does not equate to source code.** Source code may be compiled, linked, optimized, or converted to intermediate forms before execution.
2. **Not every executed operation comes from the file's .text.** An interpreter can execute programs represented as bytecode or instruction trees; a JIT engine can place newly emitted machine code into dynamically allocated memory.
3. **Code may be shared under suitable conditions.** Multiple processes can map read-only code pages from the same file; however, sharing mechanisms, relocations, and system policies govern reality.
4. **Execute permission is a protection attribute, not the sole identifier of meaning.** A region containing bytes resembling machine instructions might not be permitted to execute; a region with execute permission does not guarantee every byte is a valid instruction.

### Typical Access Permissions

| Region Type | Desired Permissions | Why |
| --- | --- | --- |
| Stable native code | **R-X**: read and execute, no write | Reduces risk of modifying code while running. |
| Read-only data | **R--**: read, no write, no execute | Preserves constants and reduces exploitation surface. |
| Mutable data | **RW-**: read/write, no execute | Allows state updates while preventing executing data as code. |

These permissions are merely **common patterns**, subject to hardware, ABI, linker, loader, and protection policies. Some embedded systems lack full hardware permission enforcement; some environments have trampolines, relocations, or special execution mechanisms. JIT engines typically need a workflow allowing **writing new code and then executing it**; how permissions are switched or dual-mapped depends on the system. One should not conclude all code pages are always immutable.

## 5. Initialized Data: How Initial Values Are Stored

**Initialized data** consists of values specified by the program or environment to be present in a data region before relevant processing uses them. In typical native organization, **.data** holds **writable** static data with non-zero initial bytes (or other values needing storage); the loader or startup code ensures the address region receives the correct initial values.

Hypothetical example:

~~~text
Info in artifact:
  location: counter
  size: 4 bytes
  initial_value: 07 00 00 00   (illustrating little-endian representation)

When starting execution:
  counter holds numeric value 7
  application may change it to 8, 9, ...
~~~

In firmware systems, initial bytes may be stored in ROM/flash and **copied to RAM** at startup. In programs on an OS with virtual memory, contents may be mapped from the file and subsequently become **process-private** data upon write, via mechanisms such as copy-on-write.

**"Having an initial value"** does not always equate to **"having the entire value ready as fixed bytes on disk"**:

- Pointer addresses may require **relocation** at load time.
- Some objects require **dynamic initialization** via code running during startup after basic memory regions are set up.
- The compiler or linker may merge constants, replace a variable with a constant, or place objects in another region for optimization.
- Compressed data in firmware may need decompression before use.

Therefore, distinguish **program-semantic initial value**, **bytes stored in the artifact**, and **actual initialization operations at runtime**.

## 6. Uninitialized Data: Understanding Zero-Fill Regions and .bss Properly

In many native ecosystems, **BSS** typically refers to static storage that **has a size yet does not need to carry a full block of initial bytes in the file**. For example, a 1 MiB static buffer defaulting to 0 can be described by **size** and address, while 1 MiB of zero bytes need not appear verbatim inside the executable.

~~~text
Artifact / metadata:
    Zero-fill region: size = 1 MiB
    Does not contain 1 MiB of zero data as a literal payload

Runtime context:
    Address region corresponding to 1 MiB exists
    Contents hold value 0 before application uses it,
    IF the system's initialization rules require so
~~~

A bare-metal program may perform initialization in **startup code**: clearing the RAM region dedicated to BSS per the linker script. An OS loader may allocate/map zero-fill pages. In ELF, content absent from the file is often represented by a **NOBITS** section and loadable segment size fields; **p_memsz** can exceed **p_filesz**, reflecting the extra memory to set up. Do not turn this detail into an absolute rule for every format or loading style.

### "Uninitialized" Is a Misleading Term

| Case | What Can Be Inferred? | What Cannot Be Inferred? |
| --- | --- | --- |
| Static region in BSS/zero-fill per ABI | Typically must hold value 0 before application code uses it. | "Reads random garbage bytes" or "no memory allocated". |
| Local variable or uninitialized dynamic allocation | Must check environment rules and allocator API contract; may lack valid value. | Cannot assume it is 0 merely because it was not assigned in source code. |
| Static variable explicitly initialized to 0 | May be placed into BSS to avoid storing zero bytes in the file. | Cannot assert it definitely resides in **.data** just because source code has `= 0`. |
| Static region with constructor or runtime value logic | Final content may be ready only after dynamic init phase. | Cannot rely on a section label to conclude it already holds final values right after loading. |

**BSS is not a kind of heap.** It describes a storage region defined by the artifact and initialization environment, typically for objects with **static lifetime**. The heap is typically managed by an allocator while the program runs, with lifetimes and sizes controlled by dynamic operations.

### Does BSS Actually Save RAM?

BSS mainly helps **reduce bytes needing storage in the artifact** and avoids loading zero data from the file. A 1 MiB BSS region still requires **corresponding address space** at runtime; it may demand up to 1 MiB of physical memory as individual pages are written, depending on the system. With demand paging, declaring the region does not necessarily consume every physical byte of RAM immediately.

Therefore, do not conflate three metrics:

- **File size:** number of bytes of the artifact stored/distributed.
- **Address-space size:** span of address space the running process may use.
- **Resident physical memory:** number of physical pages actually present at a given moment, also subject to page sharing, page faults, copy-on-write, and platform.

## 7. Other Regions Coexisting While a Program Runs

To avoid mistaking `.data` or `.bss` for a program's entire memory, view a broader **map of roles**:

~~~mermaid
flowchart TB
    A["Executable / library / firmware"]
    B["Loaded or mapped code region"]
    C["Read-only / initialized data"]
    D["Zero-fill / static storage region"]
    E["Stack, registers, per-thread context"]
    F["Heap / allocator / dynamic regions"]
    G["Additional mappings<br/>dynamic libraries, buffers, devices"]
    H["Runtime-generated code or data<br/>JIT / engine / cache, if any"]
    A --> B
    A --> C
    A --> D
    B --> E
    C --> E
    D --> E
    E --> F
    F --> G
    G --> H
~~~

The arrows represent **relationships during loading and running**, not a mandatory address order or allocation sequence. In practice, stack, heap, and library mappings can lie at widely separated address ranges, be arranged differently across runs, or change over time.

| Region / State Source | Typical Characteristics | Relationship to Code, Initialized Data, BSS |
| --- | --- | --- |
| **Stack** | Call frame info, temporaries, and thread state per model | Not the **.bss** section; not every local variable lives on the stack. |
| **CPU registers** | State and operands actively processed by CPU | May hold values loaded from code/data regions or computed results. |
| **Heap / allocator** | Blocks allocated and freed on demand at runtime | Resources expand/shrink independently of static BSS; zero-default rules depend on API. |
| **Thread-local storage (TLS)** | Each thread holds its own copy of certain values | May have regions akin to **.tdata** (initialized) and **.tbss** (zero-fill), if platform supports. |
| **Libraries and file mappings** | Additional loaded/mapped content, shared or private | Each module may have its own code, data, and zero-fill regions. |
| **Engine-managed data** | Object heap, metadata tables, bytecode, VM caches | Depends on engine; does not necessarily map to application `.data`/`.bss`. |
| **JIT-emitted code region** | Machine code generated after execution starts | Can live in dynamically allocated regions; need not preexist as a `.text` section on disk. |

**There is no universal address ordering** such as "code then .data then .bss then heap then stack." Layout also depends on virtual addressing, ASLR, linker, loader, ABI, CPU, and OS, or an embedded device's linker script.

## 8. Initialization Stages to Distinguish

A common way to view a program's lifecycle:

~~~mermaid
flowchart LR
    S["Source / program description"]
    C["Create artifact<br/>compile, package, or equivalent"]
    L["Link / lay out regions<br/>if applicable"]
    I["Deployment-ready artifact"]
    P["Load / map / prepare memory regions"]
    Z["Required static init<br/>copy data, zero-fill"]
    R["Dynamic / runtime init<br/>if any"]
    E["Execute application behavior"]
    S --> C --> L --> I --> P --> Z --> R --> E
~~~

This is an **illustrative** flow for one class of compiled programs. Interpreted programs may skip machine-code linking; programs preloaded in ROM undergo different preparation; initialization can proceed incrementally on demand.

| Stage | Kinds of Work That May Occur | Misconceptions to Avoid |
| --- | --- | --- |
| **Artifact / build** | Turn source into machine code, bytecode; define symbols, lay out sections | A value in source code does not imply a separate data block exists in the file. |
| **Linking** | Merge modules, resolve symbols, choose relative addresses, emit load metadata | Relocations may still await the loader. |
| **Loading or bootstrap** | Create mappings/regions, assign permissions, process relocations, prepare data | May be demand loading; does not necessarily copy the whole file. |
| **Static initialization** | Ensure data regions hold specified values, perform zero-fill | May be done by loader, kernel, firmware startup, or cooperatively. |
| **Dynamic initialization** | Run object-creation code, establish connections, prepare tables/systems | Can incur costs and errors only at runtime; cannot be deduced from `.data` size. |
| **Running and dynamic allocation** | Create stack frames, allocate heap, open libraries, emit JIT code | Later memory usage can far exceed what the initial image describes. |

Exact ordering among initialization steps depends on the platform. A runtime may perform *lazy initialization* when a feature is first used; objects with circular dependencies or multi-threading must obey specific rules.

## 9. Comparison Problem: File Size vs. Memory

Suppose two programs both declare a 2 MiB static data region and require it to hold valid contents when starting execution.

**Case A:** under the platform contract, this region defaults to all zeros. Tools can represent it with **zero-fill** metadata akin to `.bss`: a 2 MiB region descriptor instead of 2 MiB of zero bytes in the artifact.

**Case B:** this region contains a 2 MiB table of predetermined bytes that are not simply a uniform default value. Tools may need to distribute that initial data, placing it in an initialized region like `.data` or `.rodata`, or storing it compressed to decode at startup.

| Observation | Case A: Zero-Fill | Case B: Pre-Populated Data |
| --- | --- | --- |
| How much data payload might the artifact need? | Potentially very little; mostly size metadata | Potentially many bytes or a compressed/indirect representation |
| Logical address range at runtime? | May require 2 MiB | May also require 2 MiB |
| Physical RAM allocated immediately upfront? | **Uncertain:** depends on paging and access mechanism | **Uncertain:** depends on demand mapping/loading, sharing, and access |
| Might permissions differ? | Typically writable if a static buffer | May be read-only or writable depending on semantics |
| Which starts up faster? | Cannot conclude from section name alone | Must measure I/O, zero-fill, decompression, page faults, and init steps |

The goal of this comparison is to prevent reasoning like: "Small file ⇒ uses little RAM" or "Large .bss ⇒ large executable too." **Size on disk, address space size, and actively used RAM are distinct quantities.**

## 10. Analyzing Within a Specific Environment

In real investigations, first identify the **artifact form** and **loading model**. The following questions apply across languages and platforms:

1. **What artifact is this?** Native executable, library, firmware, bytecode, interpreted source, or hybrid?
2. **Which format does the platform use?** ELF, PE, Mach-O, firmware image, VM package, or custom format?
3. **Where are code/data regions described?** Sections, segments, module metadata, linker script, engine heap, or another mapping?
4. **Which bytes are actually stored and which are only described?** Are there zero-fill regions, compressed resources, relocations, runtime-generated data?
5. **Who prepares initial content?** Loader, kernel, firmware startup code, library, or runtime engine?
6. **What are the region permissions?** Readable, writable, executable, or shareable?
7. **How long does data live and who owns it?** Static per module, per thread, per call, dynamically allocated, or runtime cache?
8. **What are the measurable signals?** File size, image size, virtual memory, resident memory, page faults, initialization overhead?

### When Native File Analysis Tools Are Available

On systems using **ELF**, format-inspection tools can typically reveal:

- **Section headers:** name, type, size, flags, link address, and file offset.
- **Program headers:** loadable segments, intended permissions, size in file vs. size required in memory.
- **Symbol table / map file:** where symbols are placed, if the file retains this metadata and is unstripped.
- **Process memory map:** which address ranges are actually mapped at runtime, with what permissions, and backed by which files.

Example **ELF reference commands**—not universal commands for every OS or every format:

~~~sh
readelf -S path/to/program     # section headers
readelf -l path/to/program     # program headers / loadable segments
size path/to/program          # summary of certain section types per tool
~~~

These commands only read artifact info. Output varies by toolchain, architecture, format, and stripping level. Do not use **the sum `.text + .data + .bss`** as an accurate measure of total runtime memory consumption: it omits stack, heap, dynamic libraries, runtime-created regions, paging, and shared regions.

When these tools are unavailable, use equivalents for the target format or loader/firmware configuration, then cross-check against allocation maps and actual memory maps.

## 11. Misleading Scenarios During Diagnosis

### Scenario A: Small Program File Yet Process Uses Lots of Memory

A service has a relatively small executable yet keeps a huge data cache while running. The cause may lie in the **heap**, memory mappings, dynamic libraries, or engine-managed memory. One cannot extrapolate directly from `.data` and `.bss` sizes in the file to explain total process footprint.

**How to analyze:** correlate memory by mapping/allocator region, process stats, cache lifecycle, and resources allocated by libraries or runtime.

### Scenario B: Executable Does Not Grow When Increasing a Static Buffer

Firmware declares a larger static buffer defaulting to 0. The file containing code and initialized data may barely grow because the buffer is described as **zero-fill**. However, **RAM or address-space requirements** may grow and prevent a low-RAM device from running.

**How to analyze:** examine the linker map or memory-usage report, actual RAM regions reserved for data and stack/heap—not just file size.

### Scenario C: `.text` Region Unchanged Yet CPU Executes New Code

An engine with JIT generates machine code from bytecode or intermediate representation. The new code may live in regions **dynamically allocated at runtime**. One cannot conclude all CPU-executed code resides in the application's original `.text`.

**How to analyze:** look for executable mappings, engine metadata, compilation events, and memory protection mechanisms.

### Scenario D: Reading an "Uninitialized Variable" Yields 0 on One Machine and Something Else on Another

One must determine **what storage category the variable belongs to**. If it is a static region guaranteed zero-initialized by the platform, a non-zero value before valid code alters it warrants investigation. If it is a dynamic allocation or local variable without valid initialization, one must not rely on one run's coincidental behavior to infer it will always be 0.

**How to analyze:** check platform rules and allocator API contracts; trace the initialization path rather than applying the label "BSS" to every unassigned region.

### Scenario E: Data Is Visible in `.data` Yet Initial Results Are Wrong After Startup

A bug may occur during **copying from ROM to RAM**, relocation handling, dynamic initialization, or data overwriting. Sections in the file describe required info, while memory contents undergo specific initialization steps.

**How to analyze:** inspect initial data source, load addresses, loader/startup code, relocations, and operations executing before the observation point.

## 12. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| "Every runtime must have .text/.data/.bss." | These are region names common in some native artifacts; interpreted runtimes, VMs, firmware, or other formats have their own organization. |
| ".bss contains garbage data because its name is uninitialized." | For platform-governed zero-fill, contents must be prepared, usually to 0, before use. |
| "Initialized data always lives in .data." | Constants may be in read-only regions; zeros may be in BSS; dynamic values may be computed at runtime; tools may optimize. |
| ".bss uses no RAM." | It usually needs no payload bytes in the file, yet still demands address space and can consume RAM when accessed. |
| "Size of .text + .data + .bss is the process's RAM." | Actual RAM also includes stack, heap, mappings, caches, libraries, shared pages, and runtime structures. |
| "One section always corresponds to one loader-mapped region." | Sections are organizational units; segments or load descriptors determine many actual mapping behaviors. |
| "Machine code must reside in the original file's .text." | JIT, runtime engines, dynamic libraries, and other code regions can participate at runtime. |
| "Having values in the artifact means no initialization is needed." | The loader may still need to set addresses, copy from ROM, decompress, relocate, or run dynamic initializers. |
| "Reading an unassigned local variable gives 0 because of BSS." | Local variables are not the same as static zero-fill regions; environment initialization rules apply. |
| "Section addresses always follow a fixed order." | Layout depends on format, linker, loader, ASLR, mappings, and architecture; there is no universal order. |

## 13. Self-Check Exercises

**Question 1.** An application needs an 8 MiB static buffer whose initial contents are specified as 0. Must the program file grow by 8 MiB?

**Suggested answer:** No. If the format and loading rules support zero-fill/BSS, the artifact can store a size descriptor instead of 8 MiB of zero bytes. However, address space and RAM usage upon access must still be considered.

**Question 2.** Can the `.text` section name alone be used to accurately list every CPU instruction that will run over an application's lifetime?

**Suggested answer:** No. The system may load libraries, use a runtime engine, or emit JIT code; executed code does not necessarily reside solely in the initial artifact's section.

**Question 3.** Why might a static variable initialized to 0 not reside in `.data`?

**Suggested answer:** If tools and loading rules allow representing zero values via zero-fill, the variable can be placed in a BSS-like region to avoid storing zero bytes in the artifact.

**Question 4.** Why can data in the file differ from data observed at the memory address at runtime before application logic begins?

**Suggested answer:** The loader or startup code may copy data, apply relocations, zero-fill, or decompress; dynamic initialization routines may also modify data.

**Question 5.** A program has a small file yet uses lots of RAM. Name at least three sources to check besides `.data` and `.bss`.

**Suggested answer:** Heap/allocator, stack and per-thread data, library mappings, VM/runtime-managed memory, file mappings, caches, or JIT code if any.

**Question 6.** An uninitialized local variable with no valid value is read and gives 0 in a test run. Does this prove it belongs to BSS and is always zero-initialized?

**Suggested answer:** No. One must check the platform's storage and initialization rules. One run's result does not turn an unguaranteed value into an always-true contract.

**Question 7.** In an ELF file, to find the regions actually loaded and their permissions, should you check section headers or program headers first?

**Suggested answer:** **Program headers** are the primary source for understanding loadable segments; section headers are useful for understanding content layout and symbols. Both should be correlated with the runtime memory map.

## 14. Takeaways

**Code regions** hold representations of operations to execute; **initialized data** represents initial state supplied or built from program info; **data uninitialized in the file** is typically a region needed at runtime without storing a full initial byte block in the artifact. In some native formats, **.text**, **.data**, and **.bss** are familiar names for those roles; **.rodata** typically holds read-only data. They are implementation conventions, **not mandatory components of every runtime**.

When analyzing a program, always separate **content on storage**, **established address regions**, and **actual memory used during execution**. After loading, stack, heap, libraries, dynamic mappings, and engine-generated code can make runtime state look very different from the static image of the initial file.
