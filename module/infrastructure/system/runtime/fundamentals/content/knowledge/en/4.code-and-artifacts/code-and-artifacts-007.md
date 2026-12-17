# Position-Independent Code, Addresses, and Relocation Information

A compiled program can contain instructions to access data, call functions, and jump to other locations in memory. However, **addresses at code-generation time** may differ from **actual addresses when the code is loaded to run**. How does a program keep working if the operating system places it at a different location than expected, or if the same library is loaded into multiple processes at different addresses?

The answer involves three concepts: **addresses**, **position-independent code** (*PIC*), and **relocation information**. They form the foundation of how program artifacts are linked, loaded, and executed.

This lesson belongs to the **Code and Artifacts** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the **runtime of programs and software in general**, encompassing the mechanisms and conditions supporting program execution; it is not tied exclusively to a single programming language, virtual machine, or file format.

## 1. Why Does the Location of Code in Memory Matter?

Consider a program with two tasks:

1. Read a value stored in a data region.
2. Call a piece of code that processes that value.

To carry this out, machine code must identify the **locations** of the data and target instructions. If code hardcodes address `0x00401000`, yet at runtime the data region lies at `0x70401000`, accessing the old address can yield wrong data or be rejected.

This situation occurs when:

- The operating system arranges the address space differently across runs.
- A shared library is loaded at different addresses across processes.
- An artifact is linked or loaded alongside other components, shifting code and data positions.
- The system enforces **ASLR** (*Address Space Layout Randomization*) to make memory-region locations harder to predict.
- A bootloader or host program places a code block at an address different from the one originally anticipated.

**Core problem:** instructions containing address references must continue pointing to **the right target** even when load locations change. PIC and relocation solve different parts of this problem.

## 2. Distinguishing Address Types and Offsets

Before discussing PIC, we must specify **which space an address belongs to**. The same artifact can have multiple ways of specifying position.

| Concept | Meaning | Example |
| --- | --- | --- |
| **File offset** | Byte position measured from the start of the file on disk | Byte at offset `0x400` in the file |
| **Section/segment offset** | Relative position inside a section or loadable region | Function sits `0x1200` bytes from the start of the code region |
| **Virtual address** | Address used by code inside a process per the system's addressing model | `0x70001200` in process address space |
| **Base address / load base** | Reference anchor used by the loader to determine a region or image's location | `0x70000000` |
| **Relative address or offset** | Offset relative to a reference such as image base, program counter, or a table | `+0x1200` relative to load base |
| **Physical address** | Position in physical memory or hardware address space | Usually not accessed by user-space apps using the same virtual address |
| **Symbol** | Logical name for a function, data item, or link point needing mapping to a concrete location | `process_order`, `config_table` |

Two important notes:

- **File offset does not by default equal virtual address or relative offset when loaded.** File formats may hold headers, alignment padding, and regions not loaded verbatim into memory. The loader relies on format metadata to map regions.
- **Load base is not always the first byte of the file or the first mapped region.** Exact names and arithmetic depend on format and loader conventions; examples below use a simplified hypothetical model to highlight principles.

On an OS with virtual memory, two processes may report the same **virtual address** yet that address maps to different physical pages. Conversely, a shared code page may be mapped into multiple processes at different virtual addresses. When discussing program addresses, one must usually specify **virtual address in which process**.

## 3. What Is Position-Independent Code (PIC)?

**Position-independent code (PIC)** is code generated so it can execute correctly when **the load location of that code block itself changes**, without having to patch instructions directly solely because of that position shift. Its design favors **relative addressing** and suitable indirection mechanisms instead of hardcoding absolute addresses into instructions.

Suppose two code snippets reside in the same image:

```text
At load position A:
  call site      : 0x70000300
  target function: 0x70000900
  distance       : +0x600

At load position B:
  call site      : 0x72000300
  target function: 0x72000900
  distance       : +0x600
```

If both positions shift by `+0x02000000`, **the distance between them remains `0x600`**. A relative jump/call instruction can exploit this property. On architectures where displacement is measured from the end of the instruction, the actual machine encoding also subtracts instruction length; using the instruction **start** above merely illustrates distance invariance.

### 3.1. Techniques Supporting PIC

A system may combine the following techniques depending on CPU architecture and binary format:

- **Program-counter-relative addressing** (*PC-relative addressing*): specifies a target as an offset from the current instruction position or an architecturally defined reference point. When code and target shift together, the offset stays intact.
- **Base register or address anchor**: uses a register or anchor value, accessing data at relative offsets from it.
- **Indirect address table**, often called **GOT** (*Global Offset Table*) in ELF ecosystems: code accesses a table slot in a PIC-compatible way; the table slot holds the actual address of data/functions and can be populated or updated by the loader.
- **Stubs or call-dispatch tables**, such as **PLT** (*Procedure Linkage Table*) in many ELF systems: provides an indirect call path to external functions to support dynamic linking.

These are **typical mechanisms**, not a rule that every PIC implementation has a GOT/PLT. PE, Mach-O, firmware, or custom loaders may use tables, stubs, or link records with different names and organization.

### 3.2. PIC Does Not Mean Every Pointer Is Relative

A data object can hold an **absolute pointer** targeting an actual runtime location. PIC can access this object without modifying instruction code, yet the address inside the object or inside an indirection table still must be computed properly. The loader may apply relocations to **data or address tables**.

Thus, the accurate statement is: **PIC reduces or eliminates the need to modify code instructions when load location changes**. It **does not automatically eliminate all relocations**, all address dependencies, or all runtime linking work.

## 4. What Problem Does Relocation Information Solve?

**Relocation** is the process of adjusting or establishing an address reference once the actual location of an object, symbol, or loaded region is known. **Relocation information** is metadata telling the linker or loader **which reference to process, and by which rule**.

A relocation record typically describes or implies:

- **Relocation site:** location of the data field or instruction part needing an update.
- **Relocation type:** formula or reference kind, such as absolute, PC-relative, or base-relative.
- **Target symbol or region:** entity to address, if the relocation type uses a symbol.
- **Addend:** constant participating in the calculation; some formats store it directly in the record, others read it from the site being patched.

Not every record holds all four fields in the same form. Interpretation depends on **object format, CPU architecture, and the specific relocation type**.

### 4.1. Three Common Formulas

Let:

- `S`: actual address of the target symbol;
- `A`: addend;
- `P`: address of the reference site (*place*) per relocation type rules;
- `B`: load base per format conventions.

Across many formats and architectures, similar calculation types appear:

| Reference Type | Conceptual Formula | Characteristics |
| --- | --- | --- |
| Absolute | `S + A` | Field receives an actual address or a value dependent on an absolute address |
| Place-relative | `S + A - P` | Can stay invariant if `S` and `P` shift together |
| Base-relative | `B + A` | Common when offset inside the image is known and only base needs adding |

**These are illustrative formulas, not a universal spec for every relocation.** A relocation may require bit shifts, width limits, bit masks, splitting across multiple instruction fields, or special handling. Some relocation errors occur when an offset cannot fit within the available field width.

### 4.2. Link-Time Relocation vs. Load-Time Relocation

Two common points in time:

**Static / link-time relocation.** One or more *object files* hold code, data, symbols, and relocation entries. The **linker** decides where sections sit in output, resolves known references, and writes corresponding values. Many relocations complete entirely here and need not be carried to runtime.

**Load / load-time relocation.** When actual positions or symbol addresses are only known upon loading, the **loader** or **dynamic linker** processes remaining relocations before those references are used. Depending on the system, some dynamic linking may finish on first call or at another point while the program runs.

A program using fixed-position code can also rely on relocations to adapt when loaded at another address, though this often requires **patching loaded contents**. PIC prefers keeping machine instructions untouched across base changes; remaining relocations can live in data regions or address tables.

## 5. From Object File to Runtime Memory

A common path for software with a machine-code linking step:

```mermaid
flowchart TD
    A["Source code or program logic"]
    B["Compiler / assembler"]
    C["Object file: code, data, symbols, relocations"]
    D["Linker"]
    E["Executable or library: loadable regions, symbols, remaining relocations"]
    F["Loader / dynamic linker"]
    G["Runtime address space"]
    H["Execution: CPU, memory, OS services"]
    A --> B --> C --> D --> E --> F --> G --> H
    D -.->|"Resolve link-time relocations"| E
    F -.->|"Map regions and resolve remaining relocations"| G
```

Depending on the platform, loading is handled by the OS, a user-space loader, firmware, or a host program. Not every system has an assembler, linker, or object files matching this exact diagram. The **underlying model** remains: artifacts carry references needing binding to actual locations, and a component must process those references when needed.

### Roles to Distinguish

| Component | Typical Responsibility | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **Compiler / assembler** | Generate machine representations and references needing resolution | Does not necessarily know final addresses of all symbols |
| **Object file** | Store code, data, symbols, and unresolved relocations | Not equivalent to a running process |
| **Linker** | Combine units, lay out regions, resolve known references | Does not always know actual runtime load location when ASLR is active |
| **Executable / shared library** | Artifact carrying metadata guiding loading and linking | Does not guarantee all runtime dependencies exist |
| **Loader / dynamic linker** | Map memory regions, process needed relocations and symbols, prepare control transfer | Does not make semantically buggy code correct |
| **Runtime / execution environment** | Provide context for loaded code to run: addresses, permissions, libraries, resources | Not identical solely to a linker or loader |

Across ELF, PE/COFF, or Mach-O, section names, symbol tables, and relocation representations vary. Also distinguish **sections meant for organization/linking** from **segments or loadable mappings**: they relate, yet are not one-to-one equivalents.

## 6. Numerical Example: The Same Image at Two Load Bases

Suppose an image has **data at relative offset `0x1240`** from the load base. A program references this data. We need not pick a specific CPU architecture or file format to calculate conceptual addresses:

| Run | Load Base `B` | Offset `R` | Virtual Address `B + R` |
| --- | --- | --- | --- |
| Run A | `0x70000000` | `0x1240` | `0x70001240` |
| Run B | `0x72000000` | `0x1240` | `0x72001240` |

What stays constant is **offset `0x1240`**, whereas virtual addresses change because the load base changes.

### Case 1: Relative Access Inside the Image

If code can locate the data using an appropriate relative offset (e.g., PC-relative or base-register-relative), the exact same instruction bytes work at both bases. The loader does not need to patch that instruction.

### Case 2: A Data Slot Holding an Absolute Address

Suppose the image has a slot `pointer_slot` that must hold the **absolute virtual address of that data**. When the image is loaded, the loader must compute `B + 0x1240` and populate this slot if the output could not hold the right address for that run ahead of time.

```text
Image has:
  data offset           = 0x1240
  pointer_slot          = [needs real address]
  relocation            = "write base + 0x1240 into pointer_slot"

Run A: pointer_slot -> 0x70001240
Run B: pointer_slot -> 0x72001240
```

In both cases, **instruction bytes can stay unchanged**, while a data slot or address table entry must take different values. This is an essential understanding of the relationship between **PIC** and **dynamic relocation**.

### Case 3: Reference to a Symbol in Another Library

Suppose the program calls a function residing in a separately loaded library. The distance between the program and the library **is not necessarily fixed** when each image is placed at a different base. The system can use an address table or stub placed inside the calling module; the dynamic linker resolves the target library function's position and writes the appropriate address into the table.

Do not infer that every cross-module call must use the exact same table style or resolve symbols at the exact same moment. Details depend on the platform's dynamic linking mechanism.

## 7. Distinguishing PIC, PIE, Relocation, and ASLR

Four closely related terms answer different questions:

| Term | Core Question | Meaning |
| --- | --- | --- |
| **PIC** | Does code run correctly even if its load position changes? | Way of generating **code** that limits dependence on its own absolute addresses |
| **PIE** (*Position-Independent Executable*) | Is the executable built to load at varying bases? | Kind of **executable artifact** capable of being placed at varying load locations |
| **Relocation** | Which references must be resolved or patched when laying out code? | Metadata and mechanism for computing/filling address values |
| **ASLR** | Does the system vary memory-region locations across runs? | Technique randomizing address-space layout when supported and enabled |

Practical relationships:

- **Shared libraries** are typically built with code supporting loading at arbitrary locations. This facilitates sharing code page contents and avoids patching instructions per load.
- **PIE executables** typically use PIC techniques or equivalents so the loader can place the image at varying bases. Actual randomization still depends on OS policy and configuration.
- **ASLR does not equate to PIC.** ASLR is an address-layout policy; PIC/PIE and relocation are mechanisms making artifacts compatible with that layout.
- **PIC does not mean "zero relocations."** A PIC image can still carry relocations in address tables, data regions, or other metadata.
- **Having relocations does not automatically make code PIC.** If the loader must patch instruction bytes due to an absolute reference, the image may run after patching, yet the code itself was position-dependent before patching.

ASLR reduces predictability of fixed addresses in certain attack types, yet **does not guarantee protection against all memory exploits**. Effectiveness depends on entropy, supported regions, and address-leak risks. Reducing relocations that directly modify code pages also typically benefits page sharing and memory protection policies.

## 8. GOT, PLT, and Indirection Tables: When Are Addresses Known?

Consider a program calling function `process_order` located in another library. If the function's address is unknown at compile time, hardcoding an absolute address into the call instruction hinders position independence.

A common mechanism uses an **indirect address table**:

```text
Call instruction / stub in module A
    -> accesses a slot in A's internal table
    -> table slot holds actual address of process_order
    -> transfers control to library B
```

In ELF, two frequently encountered terms are:

- **GOT (Global Offset Table):** holds address slots so PIC code can access data or dynamic-linking targets through an appropriate anchor point.
- **PLT (Procedure Linkage Table):** collection of stubs assisting function calls in some dynamic linking styles; typically works alongside GOT slots.

The loader/dynamic linker may resolve symbols **before the program starts main logic** (*eager binding*) or **when a call is invoked for the first time**, if platform and policy permit (*lazy binding*). Other systems may use mechanisms not named GOT/PLT and different symbol-resolution strategies. Do not apply ELF-specific terms as a universal specification for all software.

**Trade-off:** indirection tables support shifting addresses and minimize code patching, yet can add a table lookup, require protection/control over address slots, and incur symbol-resolution overhead. Mechanisms protecting tables after relocation completes can be used to reduce risk of unauthorized overwrites.

## 9. Code, Data, and Memory Protection Policies

At runtime, the operating system or loader typically assigns regions different permissions:

- **Code regions:** usually need execute and read permissions; avoid write access once loaded.
- **Read-only data:** can store constants and metadata not needing modification during normal execution.
- **Writable data:** stores program state, pointers, and table slots needing updates.
- **Heap/stack and private regions:** serve dynamic allocation and execution per platform policy.

If relocation requires directly modifying code pages, the system may need a special workflow to patch and then re-protect the affected region. Such **text relocations** are usually unfavorable for page sharing and policies restricting writable-and-executable memory. PIC designs aim to keep code regions free from base-dependent patching, though one should not assume all PIC images share identical layouts and memory permissions.

A common protection principle is **W^X**: a memory region is not simultaneously *writable* and *executable*. This is a **security policy**, not the definition of PIC or relocation. A system may need proper loading, relocation, and permission-transition steps to satisfy the policy.

## 10. Cases Without a Mainstream OS or Loader

**Runtime** still matters on firmware, embedded systems, bootloaders, or bare-metal programs running directly on hardware, even without a multitasking OS or ASLR.

An embedded program may:

- Be **linked for fixed addresses**, then flashed into known ROM/RAM regions. Here many references are resolved upfront, and runtime relocation may be unnecessary.
- Be **copied from flash to RAM** or placed in one of several memory regions; a bootloader may rely on relocations or position-independent code to ensure references stay valid.
- Use **fixed vector tables, peripheral addresses, and hardware memory maps**; PIC does not mean every hardware address is replaced with a relative reference.

On some systems, CPU addresses resemble hardware addresses more closely than a process virtual-memory model. Thus, do not mechanically apply `process virtual address = load base + offset` to every device. The essence remains: **address references must remain consistent with where code and data actually live**.

## 11. Diagnosing Address- and Relocation-Related Errors

When a program runs fine in one configuration yet fails when moving machines, changing link options, or enabling ASLR, check these layers:

| Symptom | Possibilities to Investigate | Reasoning Approach |
| --- | --- | --- |
| Linker reports missing symbol | Symbol and link dependencies unresolved | Identify where symbol is declared/provided, library versions, and link rules |
| Linker reports unsuitable relocation | Relocation type unusable for output, site, or field width | Check code-gen mode, object type, PIC/PIE flags, and architecture |
| Runs at fixed address yet fails when loaded at different base | Unhandled absolute reference or missing/invalid relocation record | Inspect address-dependent sites and when relocations apply |
| Dynamic loader cannot load library | Dependency missing, symbol/ABI mismatch, or incompatible format | Pinpoint exact load error, architecture, library path, and version |
| Crash occurs only when ASLR is enabled | Possible fixed-address assumption, memory bug, or bug exposed by layout change | Find actual fault address and root cause; do not blame ASLR itself by default |
| Loader must patch code pages | Text relocation or special loading mode present | Check code/relocation type, protection policy, and page-sharing ability |
| Libraries work individually yet fail together | Symbol collision, ABI mismatch, load-order or state assumptions | Observe which definition a symbol resolves to and interface types/versions |

A practical analysis workflow:

1. **Identify the artifact:** executable or shared library, target architecture, format, PIC/PIE mode, and build version.
2. **Separate file addresses from runtime addresses:** record file offsets, relative offsets, and load base of the exact image inspected.
3. **Identify failing reference type:** absolute, relative, table-indirect, intra-image symbol, or external symbol.
4. **Inspect relevant relocations and symbols:** check site needing patching, relocation type, symbol/addend, and responsible resolver.
5. **Check loader and memory permissions:** verify image loads cleanly, dependencies exist, relocations apply, and regions have valid permissions.
6. **Reproduce with equivalent configuration:** separate artifact issues, linker/loader issues, address-layout assumptions, and program logic bugs.

With ELF, file analysis tools can display **relocations**, **symbols**, and **segments**; with PE/COFF or Mach-O, tools and presentation differ. **Do not guess an error from an isolated hex address**: its meaning depends on format, region, timestamp, and process.

## 12. Common Misconceptions

**"PIC means the program has no absolute addresses."** Incorrect. Programs still need actual addresses to access resources; PIC focuses on how code references those addresses when load position shifts.

**"With PIC, relocations are unnecessary."** Incorrect. PIC may use relocations for data or address tables and still needs external symbol resolution.

**"Relocation happens only at runtime."** Incorrect. Linkers typically resolve many relocations before the program runs; loaders or dynamic linkers handle only remaining references needing late resolution.

**"ASLR automatically makes every program position-independent."** Incorrect. ASLR is a layout policy, while artifact compatibility depends on code style and relocation support.

**"File offset equals virtual address minus load base."** Not always true. Mapping rules from file to memory depend on headers, segments, alignment, regions without file data, and image format.

**"A virtual address has the same meaning in every process."** Incorrect. Addresses must be tied to a specific process and observation time, especially under virtual memory.

**"PIC, PIE, GOT, and PLT are features of a programming language."** Incorrect. They primarily relate to code generation, linking, artifact formats, CPU architecture, and loaders. Components from multiple languages or tools can contribute to the same kind of artifact.

## 13. Self-Check

**Question 1.** The same image is loaded at `0x50000000` and `0x60000000`. A data item at relative offset `0x280` will sit at which virtual address in each case?

**Answer:** Under the `base + offset` model, `0x50000280` and `0x60000280` respectively. Offset stays constant; virtual address changes.

**Question 2.** Two positions inside the same image both shift by `+0x100000` when loaded. Does the distance from one to the other change?

**Answer:** No, if both shift by the same amount and the calculation uses the same reference frame. This is the principle making relative references useful in PIC.

**Question 3.** A library contains PIC yet has relocations updating GOT slots at load time. Is there a contradiction?

**Answer:** No. Machine instructions can stay unchanged across base shifts; address-table slots in data get populated with actual addresses.

**Question 4.** Why does PIE support ASLR for executables?

**Answer:** PIE is a way to build executables loadable at varying bases; ASLR can leverage that capability to vary image placement, depending on platform and policy.

**Question 5.** Does a bare-metal program linked for fixed firmware addresses strictly need PIC and boot-time relocations?

**Answer:** No. When locations and memory maps are fixed, references can be resolved ahead of time. PIC or load-time relocation becomes useful when a program actually needs to run at multiple positions or has unresolved references.

**Takeaway:** **Addresses** identify locations within a specific space; **PIC** lets code operate when load location varies; **relocation** describes how to resolve address-dependent references; **linker and loader** apply those resolutions at appropriate moments. Understanding these four elements enables accurate analysis of program artifacts, shared libraries, and execution environments across platforms.
