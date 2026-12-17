# Relocation and Resolving Usable Runtime Addresses

## 1. Why Must Addresses Be Redetermined?

Program code is usually generated before knowing exactly where it will reside in memory when running. During compilation or packaging, tools may know the relative position of a function or data region inside an artifact, yet not know the actual address the system will assign to the program. At load time, the operating system, firmware, or loader may place parts of the program at a location different from what was initially assumed.

For code to still reference functions, data, and dependencies properly, the system needs **relocation** and **address resolution**. This is a core part of loading and linking, applicable to programs and software in general, independent of any specific programming language.

This lesson belongs to the **Loading and Linking** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language** module. Runtime here refers to the mechanisms enabling software execution in general. Depending on the architecture, loading and relocation may be carried out cooperatively by the linker, loader, dynamic linker, firmware, bootloader, or runtime components.

After this lesson, learners can:

- Distinguish file offsets, relative artifact offsets, virtual addresses, and physical addresses.
- Explain why an artifact may need relocation when placed into memory.
- Read the general meaning of a relocation entry and target address calculation.
- Distinguish relocation from symbol resolution and static/dynamic linking.
- Explain the role of load bias, position-independent code, and ASLR.
- Identify addressing issues across native programs, shared libraries, and embedded firmware.

## 2. Address Types That Must Not Be Confused

A number called an "address" can belong to different spaces. Before computing a relocation, determine which scope that address belongs to.

| Address / Location Type | Meaning | Conceptual Example |
| --- | --- | --- |
| **File offset** | Byte position counted from the start of the artifact file. | Code content starts at byte N of the file. |
| **Section offset** | Relative position inside a section or logical region of the artifact. | A function starts 0x120 bytes from the start of the code region. |
| **Link-model address** | Address or position the linker uses according to the expected layout of the program image. | A symbol is placed at linked address 0x401200. |
| **Runtime virtual address** | Address that code inside a process or execution environment uses for access. | A code region is mapped at 0x7A... in the process address space. |
| **Physical address** | Location in physical memory or hardware address domain after address translation, if the architecture translates addresses. | Physical RAM page that a virtual address maps to. |
| **Device / MMIO address** | Address in a device-mapped domain used to communicate with peripherals. | Control register range of a device controller. |

These values are not interchangeable. A file offset is not a RAM address; a virtual address does not necessarily equal a physical address; a function's address inside an object file may only be a relative position requiring further processing by the linker or loader.

### Mapping Example

Suppose a piece of code sits at offset 0x400 in a file. When loading, the loader maps the corresponding segment into the address space starting at 0x50000000. If the segment's content begins at file offset 0x200 and is mapped at virtual address 0x50000000, then the byte at file offset 0x400 corresponds to virtual address:

[
0x50000000 + (0x400 - 0x200) = 0x50000200
]

This is only a simple example to illustrate converting from file offset to virtual address. Real files can have multiple segments, regions occupying zero bytes in the file yet needing allocation at run time, page alignment, and more complex mapping rules.

## 3. What Is Relocation?

**Relocation** is the process of adjusting address references in code or data so they continue pointing to the right targets after components are placed at their actual locations. Depending on the model, this may take place:

- During linking to produce the final executable file.
- When the loader loads a program into memory.
- When the dynamic linker loads dependent libraries.
- When the runtime creates or loads an additional module while the program runs.
- When a bootloader copies firmware from storage to RAM or places a program image at a different address.

For example, a piece of code needs to call a function inside a library. When creating the object file, the function's address may be unknown. Tools record information about the location needing patching and the target symbol to reference. Once the linker or loader knows the actual position of the function, it calculates the appropriate value and updates the content at that location.

**Relocation is not simply adding a number to every address.** The calculation depends on reference type, CPU architecture, artifact format, linking mode, and target address. There are absolute references, position-relative references, indirect table references, and many specialized forms.

## 4. Why Does an Artifact Not Always Know Final Addresses?

When code is generated, many placement decisions are not yet finalized:

1. **Modules are not yet combined:** one object file may reference a function or data residing in another object file.
2. **Libraries are not yet selected or loaded:** function addresses depend on actual library versions and locations.
3. **Load location is unknown:** the operating system may assign a different address range across runs.
4. **Environment-dependent memory layout:** a program may run in a process, container, virtual machine, firmware, or specific RAM region.
5. **Protection and alignment:** memory regions must respect page boundaries, read/write/execute permissions, and architectural constraints.

Therefore, artifacts may contain **placeholder addresses, relative positions, unresolved symbols, and relocation records**. This information helps the linker/loader complete references at the appropriate stage.

## 5. What Information Does a Relocation Entry Contain?

A relocation entry is a record describing a location to process and how to determine the value there. Actual field names and formats vary across file formats and architectures, but conceptually they usually require:

| Component | Meaning |
| --- | --- |
| **Relocation place** | Offset or address of the field in code/data to be updated. |
| **Relocation type** | Calculation rule, field width, encoding, and interpretation of the result. |
| **Target symbol** | Function, variable, data region, or object the reference should point to, if any. |
| **Addend** | Additional adjustment value stored in the record or directly inside the field to patch. |
| **Link/load context** | Information needed to compute the final address, such as symbol address, load position, or image base. |

A record may describe a reference to an external symbol, or merely adjust an internal address when the entire image is shifted elsewhere. Some formats store the addend separately; some encode the addend inside the bytes at the relocation site. Do not assume all relocation records share the same structure.

### General Formulas

Let:

- (S): actual resolved address of the target symbol.
- (A): addend, i.e., the extra adjustment value.
- (P): address of the location to patch according to the relocation convention.
- (B): displacement of the program image relative to its expected base address.

A simple absolute reference might require:

[
V = S + A
]

A position-relative reference might require a value of the form:

[
V = S + A - P
]

With base-relative relocation, an internal address may be adjusted by:

[
V_{runtime} = V_{preferred} + B
]

These formulas **model the idea**, rather than serving as a universal formula table for every architecture. A specific relocation type may define P as the field address, the next instruction's address, or a custom convention; the result may need scaling, bit-shifting, overflow checking, or splitting across multiple instruction fields. For real implementations, always follow the corresponding ABI, format, and CPU documentation.

## 6. Simple Relocation Calculation Examples

Suppose a program image is designed with an expected base address of 0x10000000. An internal data item has expected address 0x10001200. At run time, however, the loader places the image at base 0x30000000.

Image displacement:

[
B = 0x30000000 - 0x10000000 = 0x20000000
]

New address of the data:

[
V_{runtime} = 0x10001200 + 0x20000000 = 0x30001200
]

If an absolute address field in the image must point to that data, the loader or relocation mechanism must update the field according to the appropriate rule.

Another example: an instruction at address 0x30000100 needs to reference a target at 0x30000240. If the reference type is PC-relative and the illustrative convention uses the field address as P, the offset is:

[
V = 0x30000240 - 0x30000100 = 0x140
]

The CPU or instruction format may encode this offset in bytes, words, signed fields, or another representation. The example shows the benefit of relative references: if both the instruction and target shift by the same amount, the offset stays unchanged.

## 7. Symbol Resolution Differs from Relocation

These two tasks often happen close together yet answer two different questions:

- **Symbol resolution:** which concrete definition does a name or identifier referenced by code map to?
- **Relocation:** at the reference site, what address value or offset must be written to reach the right target?

For example, a module references the symbol "write_log". The linker finds the definition of this symbol in a library. That is symbol resolution. Once the function's address or access mechanism is known, the linker/loader updates the reference in code or an indirect table. That is relocation.

~~~mermaid
flowchart TD
    A["Module with incomplete reference"]
    B["Symbol resolution<br/>Find matching definition"]
    C["Determine target address / access location"]
    D["Apply relocation<br/>Compute and write reference value"]
    E["Code / data ready for runtime use"]
    A --> B --> C --> D --> E
~~~

In some designs, relocation can occur without looking up symbols, such as simply adding the load bias to internal references. Conversely, finding a symbol definition does not mean every reference has already had its final value written.

## 8. How Do Static Linking and Dynamic Linking Affect This?

### 8.1. Static Linking

With **static linking**, required components are combined into the final program image during build/link. The linker can resolve many symbols and relocations when creating the image. At run time, the loader still must load the image into memory, establish mappings, and possibly handle remaining adjustments depending on the format and loading model.

This does not mean physical or virtual addresses are always fixed. A statically linked image can still be loaded at a different address if designed to support relocation or suitable relative references.

### 8.2. Dynamic Linking

With **dynamic linking**, some libraries or symbols are determined when the program loads or during run time. The dynamic linker/loader finds compatible libraries, maps them into the address space, and processes required references.

General process:

1. Loader reads dependency information from the program image.
2. Locates libraries per search rules and environment policies.
3. Loads/maps libraries and their dependencies.
4. Identifies needed symbols per precedence/visibility rules.
5. Applies relocations or sets up indirection mechanisms so code reaches targets.
6. Completes required initialization and transfers control to the program.

Some systems use **lazy binding**: resolving certain function references only on first call; others resolve eagerly at load time. This policy affects when missing-symbol errors appear and startup time.

| Criterion | Static Linking | Dynamic Linking |
| --- | --- | --- |
| Component combination timing | Primarily during build/link. | Partially at load time or run time. |
| Shared libraries | Required content is typically placed into final image per config. | Libraries can be mapped and shared across multiple processes. |
| Runtime environment dependencies | May reduce some external library dependencies, yet still depends on OS/ABI/resources. | Must locate compatible libraries and resolve symbols. |
| Address placement | May still need load-time relocation if the image supports it. | Libraries typically must be placed at actual locations and have references adjusted properly. |
| Common failures | Missing components at build time, incompatible relocations, or incompatible format. | Missing library/symbol, incompatible version, or relocation failure. |

Do not interpret "static" as zero work at run time, or "dynamic" as looking up every address again on every call. Actual behavior depends on format and system.

## 9. Position-Independent Code, Load Bias, and ASLR

If a program were always loaded at a fixed address, absolute references could be precomputed for that address. Modern operating systems, however, typically want to place program images at varying addresses, such as to use address space flexibly or support protection.

### 9.1. Load Bias

**Load bias** is the displacement between the address an image was linked at or initially assumed and its actual mapped location in the process. When an image loads shifted from its expected location, required relocations can use this displacement to adjust internal references.

Load bias is not always a simple single addition for every address. Segments may have distinct mapping, alignment, and address relationships; exact definitions are governed by format and loader.

### 9.2. Position-Independent Code

**Position-independent code (PIC)** is structured to run at varying locations without patching every code reference with absolute addresses. It commonly uses relative references, computed bases, or indirect tables to access data/functions.

PIC is useful for shared libraries because the same code content can be mapped at different addresses across multiple processes. Still, PIC does not eliminate every relocation: references to global data, dependent libraries, runtime structures, or indirect tables may still need setup at load time.

### 9.3. ASLR

**Address Space Layout Randomization (ASLR)** is a technique that varies the mapped location of regions in the address space across runs or per system policy to make address prediction harder. ASLR can apply to the program image, libraries, stack, heap, or other regions depending on the platform.

For an image to be placed at varying addresses, it must support suitable referencing/relocation mechanisms. For example, PIE executables or PIC code can support loading at shifting addresses. An image containing fixed absolute references without appropriate relocation metadata might not be relocatable to arbitrary positions.

ASLR is a risk-reduction layer, not encryption or a guarantee against exploitation. Nor does it replace memory permission checks, control-flow integrity, or safe library management.

## 10. Indirect Tables and Resolution on Use

Not every function call or data access must patch machine instructions directly on every occurrence. Some systems use **indirect tables** to store target addresses. Calling code reads a slot in the table; the loader or dynamic linker updates that slot when the proper address is known.

~~~mermaid
flowchart LR
    A["Application code<br/>calls via indirect reference"]
    B["Address table<br/>GOT or equivalent structure"]
    C["Function in loaded library"]
    A -->|"Reads address from table"| B
    B -->|"Transfers to target"| C
    L["Loader / dynamic linker"] -->|"Initializes or updates"| B
~~~

In some system families, the **GOT (Global Offset Table)** stores addresses needed for accessing dynamic data/functions; the **PLT (Procedure Linkage Table)** assists forwarding function calls via dynamic linking. These are names from specific designs, not mandatory components of every runtime or format.

When using lazy binding, a table entry may initially point to a resolution path. The first call triggers the dynamic linker to find the function address and update the corresponding entry; subsequent calls can go straight to the target. Specific mechanics depend on ABI, loader, and security policy.

## 11. Relocation in Embedded Programs and Firmware

In embedded devices, target addresses may be dictated by chip memory maps and hardware design. Firmware is often linked for a specific flash or memory region. However, some bootloaders copy images into RAM, boot multiple images, or place firmware at a location different from its initial linked address.

For example, firmware stored in flash that needs to execute from RAM for performance or hardware requirements:

1. Bootloader locates the firmware image and checks load conditions.
2. Contents of certain regions are copied from flash to RAM.
3. If the execution address differs from the linked address, the bootloader or startup code applies the relocation table per image format.
4. Sets up the stack, initialized data, uninitialized data, and interrupt vectors as required.
5. Transfers control to the firmware entry point.

Not all firmware requires relocation. If an image always runs at its exact linked address and has no other position-dependent references, this step may be unnecessary. If a CPU lacks an MMU, that does not prevent firmware from using relocation; it merely means runtime addresses map to physical/device memory maps rather than a process virtual address space.

### Peripheral Addresses Are Unlike Software Module Addresses

A device register may be mapped at a fixed hardware address. That address is usually dictated by chip architecture or board configuration. Relocating program code does not automatically change the physical address of the register. Firmware must use the right device map; if the platform has another mapping mechanism, it must configure it per hardware documentation.

## 12. When Relocation Happens and Related Memory Permissions

Relocation may require writing to fields in code or data regions. This creates a coordination requirement with memory protection:

- During loading, the loader may need to update certain relocation fields.
- Once updates complete, code regions can be set to appropriate read/execute permissions.
- Data regions can be set read/write; read-only data can be protected read-only.
- Dynamically generated code needs a dedicated workflow to transition regions from writable to executable if W^X policy is enforced.

Do not assume the loader is always allowed to write to every code page, or that every platform uses the same permission sequence. Execution must conform to format, OS, CPU, and security policy. Systems with specialized relocation mechanisms can avoid modifying code pages directly, such as by using relative references or indirect tables.

## 13. Common Errors When Loading and Resolving Addresses

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Referenced function or data not found | Undefined symbol, missing library, wrong version, or wrong resolution scope. | Dependency list, symbol tables, search order, and library versions. |
| Post-load address points to wrong target | Load bias, addend, relocation type, or base address miscalculated. | Relocation records, actual load address, ABI conventions, and segment map. |
| Image works at one address but fails at another | Code still contains unhandled absolute references or lacks arbitrary-base support. | PIC/PIE settings, remaining relocations, and ASLR config. |
| Library loads but function call fails | Wrong symbol resolved, incompatible ABI, or lazy binding fails on first call. | Version, symbol type, resolution rules, and binding timing. |
| Memory access fault after relocation | Wrong address field, unmapped target region, or improper region permissions. | Accessed address, page permissions, relocation type, and protection ordering. |
| Firmware behaves wrongly after copying to RAM | Image linked for another address, missing/wrong relocation table, or startup did not set up memory regions. | Flash/RAM map, link vs. run addresses, relocation table, and startup code. |
| Fails only on one CPU architecture | Differences in address width, endianness, instruction encoding, alignment, or supported relocation types. | Target architecture, ABI, toolchain, and artifact format. |

A single wrong address can make a program read wrong data, call the wrong function, or trigger a memory protection fault. When diagnosing, record **link address, load address, reference site address, relocation type, and target symbol** instead of looking only at the final crash message.

## 14. Thinking Workflow When Analyzing an Address Reference

When encountering an address that must be resolved at run time, answer sequentially:

1. **Where is the reference located?** In code, data, an indirect table, a relocation table, or loader metadata?
2. **What is the target?** An internal symbol, library function/component, data, device region, or absolute address?
3. **Which coordinate space is the address currently in?** File offset, section offset, link address, virtual address, or physical address?
4. **Who has the information to resolve it?** Static linker, loader, dynamic linker, runtime, bootloader, or firmware?
5. **When is it resolved?** At build time, load time, library load time, or first use?
6. **What needs patching?** An absolute field, relative offset, indirect table slot, or overall load bias?
7. **Does the memory region have the right permissions?** Is the loader allowed to write the relocation? Can the CPU read or execute after completion?

This sequence separates missing-symbol errors from address-calculation errors, and loading errors from memory-access errors, as well as artifact defects from runtime environment defects.

## 15. Self-Check Scenarios

**Scenario A — Image loaded with shifted base.** A program was linked for 0x10000000, yet the loader places it at 0x30000000. An internal absolute reference needs adjustment per relocation metadata. The conceptual shift is 0x20000000. Must every reference simply add this number? **No.** Only relocation types with corresponding rules apply that adjustment; relative references may stay unchanged.

**Scenario B — Calling a library function.** Code references a symbol without yet knowing which library will provide it. What is the step of finding the definition? **Symbol resolution.** Once the location or access mechanism is known, writing the appropriate address/offset is relocation.

**Scenario C — Shared library in two processes.** The same library is mapped at two different virtual addresses. Can code use relative references to work at both locations? **Yes, if the code and linking mechanism are designed to be position-independent.** Other references may still require relocations or indirect tables.

**Scenario D — ASLR enabled.** An artifact contains fixed absolute addresses without suitable relocations. Can the image be arbitrarily moved to another location? **Not by default.** The image must support relocations or position-independent referencing; otherwise addresses will break.

**Scenario E — Firmware copied from flash to RAM.** Execution address differs from link address. Which component can perform relocation? **The bootloader or firmware startup/runtime**, depending on image design and platform. A multitasking OS is not required.

**Scenario F — Target found yet still crashes.** Symbol resolution succeeded. Does that guarantee the call will work? **No.** Address, offset, memory permissions, ABI, initialization state, and compatibility must still be valid.

## 16. Takeaways

**Symbol resolution** identifies which component a reference refers to. **Relocation** computes and updates address or offset values so references work at their actual locations. This work can happen during linking, loading, library loading, or while the runtime operates.

To understand an address, first determine which space it belongs to: file offset, relative offset, link address, virtual address, or physical address. Then identify load bias, relocation type, target symbol, resolution timing, and memory permissions. This approach applies to local programs, servers, embedded environments, and software in general, independent of programming language.
