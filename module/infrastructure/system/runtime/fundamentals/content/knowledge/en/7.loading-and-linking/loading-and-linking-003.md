# Mapping Executables and Libraries into the Address Space

An executable file sitting on disk is not yet a running program. For the CPU or execution engine to use it, the environment must **bring the required contents into an address space**, configure how code and data regions are accessed, and connect the components the program depends on. That process involves **loading** and **linking**.

When a program uses shared libraries, loading also includes mapping those libraries into the process's address space and resolving references between the program and the libraries. Exact steps depend on the operating system, file format, architecture, and execution model.

Within **RUNTIME_FUNDAMENTALS**, this covers the runtime of programs and software in general, **not tied to a specific programming language**. It focuses on how an executable file and its libraries become usable address regions, and what conditions the environment guarantees before the program runs.

## 1. Loading and Linking Are Two Related Tasks

### 1.1. Loading

**Loading** is the process of preparing an executable artifact so that it can execute in a specific environment. For a process running under an operating system, the loader typically reads format metadata, creates or sets up an address space, maps required regions, prepares initial data, and transfers control to the appropriate entry point.

Loading does not necessarily mean **copying the entire file from disk into RAM immediately**. Many systems map file regions into virtual address space; data pages may only be brought into RAM when the program accesses them for the first time.

### 1.2. Linking

**Linking** is the process of connecting program components and resolving references between them. One component may call functions, read data, or use symbols provided by another component. Linking determines which definition a reference points to and how the necessary addresses or information are established.

Linking can happen at multiple times:

- **At build time:** the linker combines object files and libraries to produce the final product.
- **At load time:** the loader or dynamic linker locates libraries, maps them, and handles required references before the program starts.
- **At run time:** the program may request loading additional modules or libraries on demand; the system performs dynamic linking for the newly loaded component.

Therefore, *loading* and *linking* are not two names for the same operation. A program may already be linked at build time yet still require loading and mapping at launch. Conversely, some linking work only completes once the loader knows the actual addresses of components in the process.

### 1.3. High-Level Overview

~~~text
Executable file ────┐
                    │
Shared library ────┐│
                   ├┴─► Loader / Dynamic linker
Dependent library ─┘              │
                                  ▼
                        Process address space
                        ├─ application code and data regions
                        ├─ library code and data regions
                        ├─ heap, stack, and runtime regions
                        └─ other mapped regions
                                  │
                                  ▼
                          Jump to entry point
                                  │
                                  ▼
                            Program runs
~~~

The diagram illustrates a native application running under an operating system that supports shared libraries. A bare-metal program, bytecode virtual machine, or other executable format may follow a different loading and linking chain.

## 2. Process Address Space

### 2.1. Why Is an Address Space Needed?

The CPU executes instructions and accesses data using addresses. A process needs an address layout so its code can reference:

- The application's own machine code.
- Constants and initialized data.
- Zero-filled data regions.
- Loaded libraries and modules.
- Heap, stack, and runtime data.
- Other files or memory regions mapped on demand.

In an operating system with virtual memory management, a process typically sees its **own virtual address space**. The OS and MMU map virtual pages to physical pages or corresponding data sources while enforcing access permissions.

~~~text
Process virtual address space (illustrative)

High addresses
┌───────────────────────────────────────────┐
│ Thread stacks                             │
├───────────────────────────────────────────┤
│ Shared library mapping region             │
│ lib A: code / read-only data / data       │
│ lib B: code / read-only data / data       │
├───────────────────────────────────────────┤
│ Other mapped files or memory regions      │
├───────────────────────────────────────────┤
│ Heap                                      │
├───────────────────────────────────────────┤
│ Main program DATA / BSS                   │
├───────────────────────────────────────────┤
│ Main program RODATA                       │
├───────────────────────────────────────────┤
│ Main program TEXT / CODE                  │
└───────────────────────────────────────────┘
Low addresses
~~~

This is a conceptual diagram, not a mandatory layout. Region positions and ordering vary by OS, architecture, loader, ASLR, artifact type, and allocation strategy. Stacks may sit elsewhere; libraries may map to different regions; the heap does not necessarily sit directly above BSS.

### 2.2. Virtual Addresses Are Not Fixed Physical Locations

A virtual address used by a program does not necessarily correspond to a fixed RAM address. The MMU translates addresses via page tables; a page may be resident in RAM, backed by a file, shared, or not yet brought into physical memory.

~~~text
Process instruction accesses virtual address
                  │
                  ▼
         MMU looks up page table
                  │
          ┌───────┴────────┐
          │                │
     Page present     Page not present
          │                │
          ▼                ▼
     Access RAM        Page fault
                           │
                           ▼
                  OS locates backing source
                  (file, zero-fill, swap...)
                           │
                           ▼
                  Load/map page and resume
~~~

A **page fault** is not always a fatal error. It can be a normal mechanism when a program accesses a page not yet loaded into RAM or requiring a new mapping setup. If an address is invalid or permissions are violated, the OS may raise a fault and terminate the process.

### 2.3. Multiple Processes Can Map the Same Library

Two processes can use the same shared library simultaneously. Each process may see the library at a different virtual address, yet read-only code pages can be shared by the OS in RAM when contents match and policy permits.

Data pages that require modification are typically mapped privately or use **copy-on-write**: initially they may reference the same page; when one process writes to that page, the system creates a private copy so changes do not affect other processes.

This reduces duplicate loading of library code, though it does not mean every byte of a library is always shared. Data pages, initialization state, relocations, and security policies may require private copies for certain regions.

## 3. How Is an Executable File Mapped?

### 3.1. The Loader Reads the File Structure

An executable file typically contains or references metadata about:

- Architecture and format type.
- Data regions that need loading or mapping.
- Expected virtual addresses or layout rules.
- Size of data present in the file and size of the region needed at run time.
- Read, write, and execute permissions for each region.
- Entry point or information about the next loader.
- Library list and linking data, if supported by the format.

The loader checks the format and identifies regions that can be brought into the address space. If the format or architecture is unsupported, the process may fail before any application code executes.

### 3.2. Loadable Segments and Sections

In some formats, notably ELF, it is important to distinguish:

- **Section:** groups content by role during compilation and linking, such as code, data, symbol tables, or debug info.
- **Segment:** describes a region that the loader can map into the address space at run time, specifying offset, virtual address, size, and permissions.

The loader primarily cares about **loadable segments**. Multiple sections may be grouped into a single segment. Sections meant for linking tools are not necessarily mapped into the running process; debug data can typically remain outside loaded regions.

Corresponding names and structures vary across formats. Not every format uses the exact section/segment terminology of ELF.

### 3.3. File Offsets, Virtual Addresses, and Region Sizes

A loadable segment typically has attributes similar to:

| Attribute | Meaning |
|---|---|
| File offset | Starting position of the corresponding content in the file. |
| Virtual address | Expected virtual address of the region in the process, before or per relocation adjustment rules. |
| File size | Number of bytes actually present in the file for that segment. |
| Memory size | Number of bytes the region must occupy in the address space at run time. |
| Flags / permissions | Expected access permissions, typically read, write, execute. |
| Alignment | Alignment requirement when mapping or loading. |

Illustrative example of a data segment:

~~~text
Segment info
  file offset    = 0x2000
  virtual addr   = 0x600000
  file size      = 0x0800
  memory size    = 0x1000
  permission     = read + write

Content in file: 0x0800 bytes
Address region at run time: 0x1000 bytes

First 0x0800 bytes: sourced from file
Remaining 0x0800 bytes: zero-filled
~~~

This is an arithmetic example explaining size relationships, not fixed values of any specific format. Memory size exceeding file size is commonly used to reserve space for zero-initialized data such as BSS.

### 3.4. Page Alignment

Virtual memory systems typically map in **pages**, not arbitrary byte ranges. Hence the loader must respect segment alignment and page size requirements. A region may be rounded up to page boundaries; leading or trailing parts of a page may contain bytes belonging to adjacent regions as allowed by the format and loader.

A segment might need to be mapped starting from a page beginning earlier than its logical file offset, with an intra-page offset applied. Executable formats typically enforce rules so file offsets and virtual addresses remain compatible with alignment requirements.

Do not confuse **segment size** with **number of physical pages already loaded**. The address range may be established while some pages are brought into RAM only on demand.

### 3.5. File-Backed Mapping and Zero-Fill

For regions backed by data in the file, the system can map pages from file contents. When a page is accessed, the corresponding data is read into physical memory via paging.

For region portions required in memory without corresponding bytes in the file, the loader or OS can provide **zero-fill** space. This is commonly used for BSS or uninitialized data sections.

~~~text
Region required in memory
┌──────────────────────────┬──────────────────────────┐
│ Bytes sourced from file  │ Zero-fill extension      │
│ file-backed              │ no bytes stored in file  │
└──────────────────────────┴──────────────────────────┘
       file size                    memory size - file size
~~~

Zero-fill may be implemented via a shared zero page, freshly zeroed pages on demand, or an equivalent mechanism. Implementation details need not be identical; the essential contract is that the program sees the initial values mandated by the format and ABI.

## 4. Access Permissions of Mapped Regions

During mapping, the loader and OS configure appropriate access permissions for each region:

| Typical Region | Common Permissions | Purpose |
|---|---|---|
| TEXT / CODE | Read + Execute | Read and execute instructions. |
| RODATA | Read | Read constants and immutable data. |
| DATA / BSS | Read + Write | Read and modify data state. |
| Stack | Read + Write, usually not Execute | Store call frames and temporary data. |
| Heap | Read + Write, usually not Execute | Dynamic data allocation. |

These are common conventions; some platforms or formats apply different details. Some protection mechanisms further subdivide permissions by page, memory region, or privilege mode.

**Data regions should not have execute permission unless necessary**, nor should code regions be arbitrarily writable. Setting permissions this way supports the W^X (write xor execute) principle, helping mitigate attacks that write data and then execute it as code.

When the dynamic linker must write relocated addresses into certain regions, the system may temporarily grant write permission during relocation and then lock it per policy. Mechanisms like RELRO on certain platforms illustrate how linking data is protected after initialization completes.

## 5. Loading Shared Libraries into a Process

### 5.1. A Library Is a Loadable Artifact

A *shared library* is a software component built so multiple programs can use it without embedding all of the library's code into each executable file. It typically contains code, data, symbol information, and linking metadata.

A program can declare dependencies on specific libraries. At launch, the loader or dynamic linker identifies required libraries, locates them per platform rules, and maps corresponding regions into the process's address space.

~~~text
                 Process address space
┌───────────────────────────────────────────────────┐
│ Main application                                  │
│   CODE | RODATA | DATA                            │
├───────────────────────────────────────────────────┤
│ Library A                                         │
│   CODE | RODATA | DATA                            │
├───────────────────────────────────────────────────┤
│ Library B                                         │
│   CODE | RODATA | DATA                            │
├───────────────────────────────────────────────────┤
│ Loader / runtime data / heap / stack / mappings   │
└───────────────────────────────────────────────────┘
~~~

Regions in the diagram do not have to be contiguous. Each library may consist of multiple segments mapped at different addresses and may itself depend on other libraries.

### 5.2. Library Dependencies Can Pull in Other Dependencies

For example, an application depends on library A; library A depends on library B. When loading A, the linker may need to find and load B before initialization finishes.

~~~text
Application
   │
   ▼
Library A
   │
   ├────────► Library B
   │
   └────────► Library C
                 │
                 ▼
             Library D
~~~

Real dependency graphs can be more complex and may contain multiple paths reaching the same library. The linker must handle duplicate dependencies, cycles, or version conflicts according to platform rules.

If a required library is missing, no compatible version is found, or architecture/ABI mismatches, the process may fail to start. Merely having a valid main executable file in the right format is not sufficient.

### 5.3. Why Can Library Code Be Shared?

Library code is typically mapped with read and execute permissions. If multiple processes use the same compatible version, the OS can share physical pages holding the library code instead of keeping multiple copies.

Data regions may require per-process copies, especially when relocations or mutable global data are involved. Copy-on-write can defer creating a private copy until a process actually writes.

Therefore, a shared library is **a shared artifact that may share part of its physical pages**, but does not imply all library state is shared across every process.

## 6. How Does the Dynamic Linker Resolve References?

### 6.1. Symbols and References

When a component calls a function or accesses data provided by a library, compiled code might not know the final address of that definition yet. Instead, it retains a *symbol reference* or relocation information so the linker can determine the actual location.

A symbol typically has a name, type, visibility scope, and defining-component info. Conceptual example:

~~~text
Application requires symbol: calculate_total

Library A provides:
  calculate_total  → relative location inside library

Dynamic linker:
  finds matching definition
  determines library address after mapping
  completes reference per linking rules
~~~

The symbol name in the example only illustrates the idea. Lookup rules may depend on library ordering, symbol scope, versioning, visibility, and platform-specific mechanisms.

### 6.2. Relocation: Adjusting Addresses

**Relocation** is the process of adjusting address references in code or data so they match where the component was actually loaded. When a library or program is placed at a base address different from its expected address, certain address values must be adjusted.

Conceptual example:

~~~text
Relative address inside library: offset = 0x1200
Base address once mapped:        base   = 0x70000000

Address to reference:
base + offset = 0x70001200
~~~

This addition illustrates a simple relative reference. Real relocations come in many kinds: absolute, relative, PC-relative, GOT/PLT, or architecture-specific forms. Not every relocation is simply adding a base to an offset.

### 6.3. Load-Time Dynamic Linking vs. First-Call Binding

Some systems resolve all required references **immediately when the program launches** (*eager binding*). Other systems may defer part of function address lookup until the function is first called (*lazy binding*).

~~~text
Eager binding
  Load program
      → load libraries
      → resolve references
      → run application logic

Lazy binding (if supported/configured)
  Load program
      → prepare lookup mechanism
      → run application logic
      → first call to library function
      → dynamic linker looks up and updates call target
      → subsequent calls use established target
~~~

Lazy binding can reduce startup work if certain functions are never called, but adds work on first call and can affect error observability. Not every platform supports or enables this mechanism; security policies and linking modes may mandate early resolution.

### 6.4. The Dynamic Linker Does More Than Find Library Files

Beyond locating files, the dynamic linker may need to:

- Verify library format, architecture, and ABI.
- Load the library's own dependencies.
- Construct the symbol lookup scope.
- Handle symbol versions or compatibility rules.
- Apply relocations.
- Set up indirect call tables or linking data regions.
- Execute library initialization steps per convention.

A library file can be found and still be unusable due to missing symbols, ABI version mismatch, invalid relocations, or unloadable dependencies of its own.

## 7. Static Linking, Dynamic Linking, and Runtime Module Loading

| Organization | When Are Components Connected? | Characteristics |
|---|---|---|
| **Static linking** | Primarily during build phase | Needed code from libraries is combined into the final artifact; reduces runtime shared library dependencies at launch, though artifacts may be larger. |
| **Dynamic linking** | At load time or per dynamic linking mechanism | Executable references external libraries; enables code sharing and independent library updates, though libraries must be found and compatible at run time. |
| **Runtime loading / plugin loading** | While the program is already running | Application requests loading additional modules or libraries on demand; requires lifecycle, symbol, and module state management. |

Static linking does not eliminate all loader work: the resulting file still must be loaded, mapped, and placed into an address space. Dynamic linking also does not mean every function is looked up again on every call; once a reference is resolved, calls can use the established address.

### 7.1. On-Demand Module Loading

An application may load a plugin only when a user opens a feature:

~~~text
Application starts
       │
       ▼
Loads only core libraries
       │
       ▼
User selects extension feature
       │
       ▼
Application requests plugin load
       │
       ▼
Loader maps module
       │
       ▼
Dynamic linker handles symbols / relocations
       │
       ▼
Application invokes plugin interface
~~~

On-demand loading can reduce startup time or memory if modules go unused. However, the program must handle late load failures, incompatible plugin versions, initialization errors, and safe module unloading when none of its code remains in use.

## 8. ASLR and Library Locations Changing Between Runs

### 8.1. Address Space Layout Randomization

**ASLR** is a technique that randomizes certain address region locations at launch to make code, library, stack, or other addresses harder to predict. This helps reduce the reliability of exploits that rely on fixed addresses.

~~~text
Run A                              Run B

Application: 0x00400000            Application: 0x55A00000
Library:     0x70000000            Library:     0x6F200000
Stack:       0x7FFF....            Stack:       0x7FFE....

Addresses are illustrative, not actual address ranges.
~~~

When load locations shift, relocations and code generation must ensure references remain valid. Artifacts supporting relative addressing or *position-independent* execution can be placed at varying base addresses per platform mechanisms.

ASLR cannot automatically fix an artifact with the wrong ISA or ABI; nor does it guarantee all regions are randomized to the same degree. Scope of support depends on OS, format, build options, and configuration.

### 8.2. Why Should Fixed Library Addresses Not Be Assumed?

An application should not hardcode the address of a library function when the official interface provides only symbols or APIs. Addresses can change across runs, library versions, load order, ASLR, or different environments.

The dynamic linker and relocation mechanisms exist partly to handle placement differences. Application code should rely on **published interfaces and linking rules**, not on addresses incidentally observed in a single run.

## 9. On-Demand Paging and Page Faults

### 9.1. Mapping Does Not Mean All Pages Are Already in RAM

After the loader sets up address regions, many pages may still not have been read from the file into RAM. When the CPU accesses a non-resident page, a page fault transfers control to the OS. The OS determines whether the page is valid, and can then load contents from the file, supply a zero page, or fetch data from another backing store.

This is called **demand paging**. It avoids reading the entire artifact at startup, especially for large programs that use only part of their code or data.

### 9.2. Example

An application has three code regions:

- Initialization and UI handling region used immediately.
- Report export region used only when a user selects that feature.
- Large data analysis region used only in certain sessions.

If regions are mapped with demand paging, pages holding unused feature code might not be brought into RAM yet. When the feature is invoked for the first time, a valid page fault triggers loading the page and the program continues.

This differs from **runtime loading of a module**. Demand paging brings pages of an already-mapped region into RAM when needed; runtime loading changes the set of loaded components by adding a new library/module to the process.

### 9.3. Valid Page Faults vs. Access Errors

| Situation | Possible Outcome |
|---|---|
| Page belongs to valid region but is not yet in RAM | OS loads or creates the page and resumes the instruction. |
| Page is valid, first access triggers copy-on-write | OS creates a private copy and lets execution continue. |
| Accessing a region violating write or execute permissions | May be denied due to improper permissions. |
| Accessing an unmapped address or out-of-bounds region | May trigger an access violation and terminate the process. |
| Library not loaded or symbol unlinked | Error typically appears at load/link time or on call, depending on mechanism. |

A page fault is a virtual memory mechanism; a missing library error is a loading and dependency issue. Both may be encountered during startup, yet require different diagnostics.

## 10. Tracing the Entire Process from File to First Instruction

Consider a native program with shared library dependencies:

~~~text
1. OS receives launch request
             │
             ▼
2. Loader checks format and architecture
             │
             ▼
3. Create address space and map main segments
             │
             ▼
4. Identify dynamic linker if artifact requires it
             │
             ▼
5. Dynamic linker locates and maps dependent libraries
             │
             ▼
6. Process required symbols and relocations
             │
             ▼
7. Set page permissions and initialization state
             │
             ▼
8. Prepare stack, arguments, and environment
             │
             ▼
9. Transfer control to entry point / startup code
             │
             ▼
10. Runtime finishes initialization and invokes application logic
~~~

This is a general sequence. Some steps may occur in a different order, handled by the kernel loader, dynamic linker, or startup code; some steps may be deferred until the program uses the corresponding component.

### 10.1. What Can Fail at Each Stage?

| Stage | Error Examples |
|---|---|
| Format verification | Corrupted file, unsupported format, wrong architecture. |
| Address space creation | Insufficient address or memory resources, conflicting mappings. |
| Segment loading | Unreadable file, invalid region, incompatible permissions or alignment. |
| Dynamic linker/library loading | Missing loader, missing library, wrong version or ABI. |
| Symbols/relocations | Missing symbol, conflicting definitions, unsupported relocation. |
| Stack/runtime setup | Invalid stack, bad initialization config, initializer failure. |
| Application execution | Logic bug, missing permissions/resources, or dependency used only on a later branch. |

Not every failure produces a clear user-facing error message. When diagnosing, inspect logs from the loader, dynamic linker, operating system, or corresponding runtime.

## 11. Related Concepts to Distinguish

| Concept | Question It Answers | Distinguished From |
|---|---|---|
| **Loading** | How is a component brought or mapped into the execution environment? | Linking resolves relationships and references between components. |
| **Linking** | How are symbols and references between components connected? | Loading prepares address regions and state for execution. |
| **Mapping** | How does a virtual address region relate to a file, RAM, or data source? | Copying copies bytes; mapping does not necessarily copy immediately. |
| **Relocation** | How are address references adjusted for load location? | Symbol lookup finds definitions; relocation updates references per rules. |
| **Page fault** | Was a page accessed that is not ready or lacks permission? | Missing library is a dependency/library loading error. |
| **Demand paging** | Which pages are brought into RAM only when needed? | Dynamic module loading adds new components to the process. |
| **Dynamic linking** | Are shared libraries and references connected at load time or run time? | Static linking combines library code mainly at build time. |
| **ASLR** | How are address region locations randomized? | Relocation keeps references valid when load placement shifts. |

These concepts often cooperate during a single launch. Understanding each role helps pinpoint whether an error lies in format, addresses, memory pages, library dependencies, or link references.

## 12. Self-Check Questions

**Question 1.** Must the loader copy the entire executable file into RAM before running?

**Answer:** No. Many systems map file regions into the address space and load pages into RAM only when accessed.

**Question 2.** Are section and loadable segment the same concept?

**Answer:** No. Sections typically organize content for build/link tools; segments describe loadable or mappable regions at run time in formats that distinguish the two.

**Question 3.** Why can a region's memory size exceed its file size?

**Answer:** The in-memory region may need extra zero-fill space, such as for BSS data, even though zero bytes are not explicitly stored in the file.

**Question 4.** Does multiple processes using the same library mean all library data is shared?

**Answer:** No. Read-only code pages can be shared; mutable data, relocations, or private state usually require private mappings or copy-on-write.

**Question 5.** What does the dynamic linker do to resolve a symbol?

**Answer:** It finds a matching definition per linking rules, determines the component's post-load location, and applies relocations or corresponding call mechanisms so the reference points to the right place.

**Question 6.** Why does ASLR not automatically break programs when libraries are placed at different addresses?

**Answer:** Artifacts and linkers use relocations or suitable relative referencing to adjust addresses for actual load locations. Code relying on unhandled fixed addresses may be incompatible.

**Question 7.** Is demand paging the same as loading a plugin when a user opens a feature?

**Answer:** No. Demand paging brings pages of already-mapped regions into RAM on access. Loading a plugin adds a new module and performs dynamic linking while the program is running.

## 13. Thinking Summary

Loading prepares address regions and state so an artifact can be executed. Linking connects dependent components and resolves references between a program and its libraries. In systems with virtual memory, the loader typically maps file segments into the process's address space; physical pages can be loaded on demand. The dynamic linker continues by loading libraries, looking up symbols, and applying relocations per platform rules.

Key takeaways are **mapping does not equal copying the whole file to RAM**, **linking does not equal loading**, and **a shared library does not mean all data state is shared**. When a program fails to start, trace format, segments, addresses, permissions, libraries, symbols, and relocations to see which condition was not met.
