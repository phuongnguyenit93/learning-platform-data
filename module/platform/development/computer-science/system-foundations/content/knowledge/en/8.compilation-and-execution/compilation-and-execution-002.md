# Object Files, Executables, and Conceptual Overview of ELF and PE Formats

When a program is compiled, the output is not necessarily a file that can run immediately. The compiler typically produces object files containing machine code and information for linking; the linker combines these parts into an executable or library; then the operating system and program loader bring the necessary contents into the process's address space. Object files and executables are therefore two distinct artifacts in the build and execution lifecycle of a program.

On Unix-like systems, the ELF (*Executable and Linkable Format*) describes object files, executables, shared libraries, and certain core files. On Windows, executable images and DLL libraries commonly use the PE (*Portable Executable*) format; object files use the COFF format from the same structural family and are fed into the linker. These formats provide information that allows linking tools and loaders to understand the program's machine code, data, symbols, addresses, and dependencies.

Understanding ELF and PE helps connect compilation concepts with the operating system, virtual memory, libraries, access permissions, and debugging. When a program fails to link, cannot locate a library, or fails to launch, the root cause often lies in a specific step along the file-creation, linking, or loading pipeline.

## 1. From Source Code to a Running Program

A program typically passes through multiple stages before the CPU executes machine instructions. Tool names and step counts can vary by language, operating system, and toolchain, but the common conceptual flow is as follows:

~~~mermaid
flowchart LR
    SRC["Source code"] --> PRE["Preprocessing"]
    PRE --> COMP["Compilation"]
    COMP --> ASM["Assembly code"]
    ASM --> AS["Assembly"]
    AS --> OBJ["Object files"]
    OBJ --> LINK["Linking"]
    LIB["Libraries and other object files"] --> LINK
    LINK --> EXE["Executable / library"]
    EXE --> LOAD["Operating system loader"]
    LOAD --> PROC["Process address space"]
    PROC --> CPU["CPU execution"]
~~~

### Compilation and Assembly

The compiler parses source code, performs semantic checks, optimizes, and generates code for the target architecture. Depending on the toolchain, the intermediate output may be assembly code, machine code, or another intermediate representation. The assembler translates assembly code into machine code and creates an object file.

An object file typically contains code and data regions, a symbol table, relocation information, and metadata for the linker. An object file does not necessarily have final addresses for every function or variable. For example, a function in file A calls a function defined in file B; when file A is created, the assembler may only know the symbol name without knowing the final address of the function in B.

### Linking

The linker combines object files and libraries to resolve references among components. It locates symbol definitions, checks for unresolved symbols, arranges code and data regions, processes relocations, and produces an output in a format supported by the target operating system and architecture.

Linking commonly happens in two ways:

- **Static linking:** required code from libraries is embedded into the output file. The file is typically larger, but reduces dependence on locating the corresponding dynamic library at runtime. Updating the library generally requires rebuilding the program to pick up the new code.
- **Dynamic linking:** the executable retains information about the required libraries. At runtime, the dynamic loader or OS loader maps the libraries into the process and resolves necessary references. This allows library code sharing and independent library updates, but introduces dependencies on versions, search paths, and environment configuration.

### Loading and Execution

The program loader reads the file format, verifies required information, sets up the address space, maps code and data regions, prepares the stack, heap, and initial state, and transfers control to the program entry point. For dynamically linked programs, the loader also coordinates with the dynamic linker to load libraries and complete dynamic references.

An executable is therefore not simply a byte sequence copied verbatim into RAM. The loader interprets metadata to determine which regions to map, which access permissions apply, how relative addresses are computed, and which dependencies must be handled.

## 2. How Do Object Files and Executables Differ?

An *object file* and an *executable file* may both contain machine code, but they serve different stages.

| Characteristic | Object File | Executable File |
|---|---|---|
| Purpose | Input to the linker or binary processing tools. | Input to the loader to create a process or run the program. |
| Addresses | Many symbols and data sections still require relocation. | Regions are organized according to loading rules; has an entry point or appropriate startup metadata. |
| Symbols | Typically contains defined symbols and unresolved symbols. | May have stripped many symbols unnecessary for execution, though it can still retain symbol/debug information. |
| Dependencies | May reference other object files and libraries. | May be statically linked or declare dynamic libraries to load. |
| Usage | Not typically executed directly by the OS as a complete program. | Recognized and loaded by the loader if the architecture, OS, and permissions match. |

A library can also be an output of the linker. A static library is typically a collection of object files packaged so the linker can extract needed pieces. A dynamic library is an image that can be mapped into a process's address space and provide symbols to other programs.

File extensions such as `.o`, `.obj`, `.a`, `.lib`, `.so`, `.dll`, or `.exe` are common conventions, not absolute proof of contents. One must inspect the binary structure and internal metadata to know what format a file actually uses and which architecture it was built for.

## 3. Shared Binary Concepts

Before examining ELF and PE, it is necessary to understand several concepts that executable formats commonly represent.

### Header and Metadata

The header contains information that helps tools interpret the rest of the file. Depending on the format, the header may describe CPU architecture, file type, structure sizes, table locations, entry point, expected base address, and loading characteristics.

Metadata is data describing other data. For example, a table can specify at which byte in the file a code segment begins, which virtual address it should be mapped to, how large it is, and whether it is readable, writable, or executable.

### Section and Segment

These two concepts are frequently confused:

- A **Section** is a unit for organizing content from the perspective of the linker and analysis tools. For example, code may reside in `.text`, read-only data in `.rodata`, and writable data in `.data`.
- A **Segment** is a unit describing a region to be loaded or mapped from the perspective of the loader. One segment can contain contents from multiple sections.

In ELF, the section header table describes sections; the program header table describes segments that the loader cares about. For an ELF executable, the loader primarily relies on program headers to map regions into memory. Not every ELF file needs a section header table at runtime.

PE organizes content into sections in a section table. The Windows loader uses header and section information to map regions into memory according to each section's attributes. Terminology and structural details differ from ELF, so sections of the two formats should not be treated as identical structures.

### File Offset, Virtual Address, and Physical Address

A byte in a file has a **file offset**: its position measured from the beginning of the file. Once loaded, that byte can appear at an address in the process's virtual address space. The CPU generates virtual addresses; memory management hardware and the OS coordinate to map them to physical pages as needed.

Three concepts to distinguish:

| Concept | Meaning |
|---|---|
| File offset | Byte position within the file on a storage device. |
| Virtual address (VA) | Address within a process's address space. |
| Physical address | Location address in physical memory after address translation. |

An address recorded in a file does not necessarily equal the runtime address. The loader may map a region at a different address, especially when using ASLR (*Address Space Layout Randomization*). A format must define rules to relate file locations to virtual addresses and handle address-dependent references.

### Symbol and Relocation

A **Symbol** is a name representing an entity such as a function, variable, or data object. During compilation, one file may reference a symbol defined in another file. The linker needs to find that symbol's address and update locations in code or data that point to it.

**Relocation** is information describing a location that needs adjustment and how to compute the new value. For example, a function call instruction may contain a relative address field; the linker or loader computes the offset from the instruction's location to the target function and writes the appropriate value. There are many relocation types depending on architecture, format, and linking type.

### Code and Data Regions

Common regions in a program:

| Region | Typical Content | Runtime Characteristics |
|---|---|---|
| `.text` | Machine instructions. | Typically readable and executable, not writable. |
| `.rodata` | Constants and read-only strings. | Typically read-only. |
| `.data` | Initialized global or static variables. | Readable and writable. |
| `.bss` | Uninitialized or zero-initialized global or static variables. | Readable and writable; memory is allocated and zero-initialized upon loading. |

Section names are common conventions; not every format or file must have all of these names. Some sections serve only the linker or debugging and do not need to be mapped into memory when the program runs.

## 4. What Is ELF?

ELF (*Executable and Linkable Format*) is a common binary format on Linux and many Unix-like systems. ELF is used for object files, executables, shared libraries, and core files that capture process state upon failure.

ELF can hold code for many architectures. Identification fields and headers indicate whether the file is built for 32-bit or 64-bit ELF class, byte order, machine architecture, and file type. The loader must verify this information before loading.

### ELF File Types

The `e_type` field in the ELF header distinguishes several main types:

| Value | Name | Meaning |
|---|---|---|
| `ET_REL` | Relocatable file | Object file requiring linker layout and relocation processing. |
| `ET_EXEC` | Executable file | Executable file using a traditional fixed-address model. |
| `ET_DYN` | Shared object | Typically a shared library; also used for PIE executables that can be loaded at varying addresses. |
| `ET_CORE` | Core file | Snapshot of process state for fault analysis. |

One cannot conclude that every `ET_DYN` is a library. A PIE (*Position Independent Executable*) typically also uses `ET_DYN` so it can be loaded at varying base addresses. One must examine additional metadata and how the file is used.

### Overall Structure of ELF

An ELF file typically has an ELF header, section contents, and optionally a program header table:

~~~text
+------------------------------+
| ELF Header                   |
| - magic, class, endianness    |
| - machine, type, entry point |
| - offsets and table sizes    |
+------------------------------+
| Program Header Table         |
| - segments for loading       |
+------------------------------+
| Section contents             |
| - .text, .rodata, .data      |
| - .bss metadata, symbols     |
| - relocation, debug, etc.    |
+------------------------------+
| Section Header Table         |
| - describes sections         |
+------------------------------+
~~~

This diagram shows only conceptual relationships. Actual positions and ordering of tables, sections, and data regions depend on the file. Some files have had their section header table stripped or have layouts different from this illustration.

### ELF Header

The ELF header sits at the start of the file and enables tools to identify the format. Important fields include:

- `e_ident`: identifies ELF, 32/64-bit class, byte order, and version.
- `e_type`: file type such as `ET_REL`, `ET_EXEC`, or `ET_DYN`.
- `e_machine`: target architecture, such as x86-64 or AArch64.
- `e_entry`: entry point address when loaded according to the corresponding rules.
- `e_phoff` and `e_phnum`: location and count of program headers.
- `e_shoff` and `e_shnum`: location and count of section headers.

The entry point is not necessarily the `main` function in source code. For typical C/C++ programs, the ELF-level entry point is usually runtime startup code; this code prepares the environment before calling `main`.

### Section Header Table

The section header table describes sections and their attributes. A section header typically provides the section name via a string table, section type, flags, virtual address if applicable, file offset, size, and link information to other sections.

Common sections:

| Section | Role |
|---|---|
| `.text` | Machine code. |
| `.rodata` | Read-only data. |
| `.data` | Initialized writable data. |
| `.bss` | Describes uninitialized data region; typically does not occupy corresponding bytes in the file. |
| `.symtab` | Symbol table typically used for linking and analysis. |
| `.strtab` | Symbol name strings. |
| `.dynsym` | Symbol table needed for dynamic linking. |
| `.dynstr` | Name strings associated with dynamic symbols. |
| `.rela.*` or `.rel.*` | Relocation information. |
| `.dynamic` | Information for dynamic linking. |
| `.debug_*` | Debugging information, typically not needed for normal execution. |

Section names may vary or be omitted. A stripped file may no longer have normal symbols and debug information, yet still run if metadata required by the loader remains intact.

### Program Header Table and Segments

The program header table describes segments. Each program header indicates the segment type, access permissions, file location, virtual address, file data size, and memory size after loading.

Some program header types:

| Type | Role |
|---|---|
| `PT_LOAD` | Describes a region to map into the process address space. |
| `PT_INTERP` | Specifies the path to the dynamic linker if the program requires one. |
| `PT_DYNAMIC` | Contains information for dynamic linking. |
| `PT_NOTE` | Contains notes or supplementary metadata. |
| `PT_TLS` | Describes the data region used for thread-local storage. |
| `PT_GNU_STACK` | In the GNU ecosystem, carries stack attribute information, such as whether the stack requires execution permission. |

For `PT_LOAD`, `p_offset` is the starting position in the file, `p_vaddr` is the target virtual address under the ELF model, `p_filesz` is the number of bytes present in the file, and `p_memsz` is the required memory size. If `p_memsz` is greater than `p_filesz`, the remainder is zero-initialized; this is a common way to represent regions like `.bss`.

Segment permissions typically represent read, write, and execute capabilities. Separating executable code from writable data allows enforcing the principle that code pages need not be writable and data pages need not be executable. The loader and virtual memory mechanism establish appropriate page permissions when mapping.

### Dynamic Linking in ELF

A dynamically linked ELF program typically contains information in `.dynamic` and related structures so the loader knows which libraries are needed, where to find symbols, and which relocations to process. `PT_INTERP` may point to a dynamic linker, such as a path to a dynamic loader for a specific architecture and environment.

The dynamic linker loads dependent libraries, maps their segments, resolves symbols, and performs necessary relocations. Some function references may be resolved lazily (*lazy binding*) through the PLT (*Procedure Linkage Table*) and GOT (*Global Offset Table*); other configurations may require eager resolution. Details depend on architecture, ABI, and link options.

A program can link successfully yet fail to run if a required library does not exist, has the wrong architecture, is ABI-incompatible, or cannot be located according to loader rules. This is a loading or dynamic-linking error, not necessarily a syntax or compilation error.

## 5. What Is PE?

PE (*Portable Executable*) is the executable image format used on Windows for programs and libraries such as EXEs and DLLs. This format family is based on the COFF (*Common Object File Format*) structure; COFF object files are also used as inputs to the linker.

PE supports information about architecture, sections, entry point, base address, imports, exports, relocations, resources, exceptions, and other data tables required by the loader or system tools.

### Overall Structure of PE

A typical PE file has the following conceptual layout:

~~~text
+----------------------------------+
| DOS Header                       |
| - begins with MZ                 |
| - e_lfanew points to PE header   |
+----------------------------------+
| DOS Stub                         |
+----------------------------------+
| PE Signature: "PE\0\0"           |
+----------------------------------+
| COFF File Header                 |
| - machine, section count, flags |
+----------------------------------+
| Optional Header                  |
| - PE32 or PE32+                  |
| - entry point, image base        |
| - alignments, image size         |
| - data directories               |
+----------------------------------+
| Section Table                    |
+----------------------------------+
| Section Data                     |
| - .text, .rdata, .data, etc.     |
+----------------------------------+
~~~

This is a conceptual diagram; exact sizes and offsets depend on whether the format is PE32 or PE32+, the number of sections, and header fields. The `e_lfanew` field in the DOS header gives the starting offset of the PE signature and subsequent headers.

### DOS Header and PE Signature

A PE file typically starts with the two identifying bytes `MZ`. The DOS header has an `e_lfanew` field pointing to the PE signature. The DOS stub may contain a message or very simple compatibility code for legacy DOS environments; modern Windows operating systems use the PE header to process executable images.

The PE signature is the byte sequence `PE` followed by two zero bytes. It helps tools locate the PE header. If the signature or offset is invalid, the file may be rejected or treated as corrupted.

### COFF File Header

The COFF header describes basic image metadata, including:

- `Machine`: target architecture, such as AMD64 or ARM64.
- `NumberOfSections`: number of sections in the section table.
- `TimeDateStamp`: timestamp field in the COFF format; interpretation may depend on the tool that generated the file.
- `SizeOfOptionalHeader`: size of the optional header.
- `Characteristics`: flags describing file attributes.

### Optional Header

The name "optional header" can be misleading: for typical PE executable images, this part is crucial and generally required for the loader to know how to load the image. It has two main forms:

- `PE32`, typically used for 32-bit images.
- `PE32+`, typically used for 64-bit images.

Notable fields:

| Field | Role |
|---|---|
| `AddressOfEntryPoint` | RVA of the entry point within the image. |
| `ImageBase` | Preferred base address at which the image wishes to be loaded. |
| `SectionAlignment` | Alignment of sections in memory. |
| `FileAlignment` | Alignment of section data within the file. |
| `SizeOfImage` | Overall size of the image after mapping into memory. |
| `SizeOfHeaders` | Size of headers counted within the image. |
| `Subsystem` | Type of system environment the image targets, such as Windows GUI or console. |
| `DllCharacteristics` | Flags related to loading and protection attributes, depending on version and tools. |

### RVA, VA, and ImageBase

PE uses **RVA** (*Relative Virtual Address*) to represent an address relative to `ImageBase`. The actual virtual address when an image is loaded is typically computed as:

~~~text
VA = ActualLoadBase + RVA
~~~

`ActualLoadBase` can equal `ImageBase` if the preferred location is free and loading policy allows it. If the image is loaded elsewhere, the loader may need to apply base relocations if the image carries appropriate relocation information. ASLR can cause the load address to vary to make predicting addresses harder.

An RVA is not a file offset. To locate the corresponding byte in the file, tools must identify the section containing that RVA and convert using `VirtualAddress` and `PointerToRawData` along with section sizes. Headers and data not stored as raw bytes in the file may need special handling.

### Section Table and Common Sections

The section table describes each section, typically including name, `VirtualSize`, `VirtualAddress`, `SizeOfRawData`, `PointerToRawData`, flags, and relocation/line-number info if present.

| Common Section | Typical Content |
|---|---|
| `.text` | Executable machine code. |
| `.rdata` | Read-only data, constants, and certain tables. |
| `.data` | Writable initialized data. |
| `.bss` | Uninitialized data or region to allocate at runtime; exact representation depends on tools. |
| `.idata` | Import data describing libraries and symbols to import. |
| `.edata` | Export data provided by a DLL. |
| `.rsrc` | Resources such as icons, dialogs, strings, or UI data. |
| `.reloc` | Base relocation information. |

Section names are common conventions. They may differ, be merged, or be renamed; the loader relies on metadata and section flags rather than human-readable names alone.

### Data Directories, Imports, and Exports

The optional header contains data directories pointing to important structures inside the image. Directories can describe imports, exports, resources, exceptions, security, base relocations, TLS, and other tables.

The **Import table** indicates which libraries the image uses and which functions or symbols from those libraries. The Windows loader loads the required DLLs and populates the resolved function addresses into the Import Address Table (IAT). Program code can call through the address slots in the IAT.

The **Export table** describes the functions or symbols a DLL provides to other images. Import/export linking allows a program to use functionality from a DLL without copying the entire library code into the EXE.

If a DLL cannot be found, has the wrong architecture, or lacks a required symbol, the process can fail to load. Thus, a structurally valid EXE may still fail to run because dynamic dependencies are not satisfied.

## 6. Comparing ELF and PE

ELF and PE serve the same goal of describing code, data, symbols, relocations, and how to load a program, but organize data according to different rules.

| Aspect | ELF | PE |
|---|---|---|
| Common environments | Linux and many Unix-like systems. | Windows. |
| Format family | ELF for objects, executables, shared objects, and core dumps. | PE for EXEs, DLLs; COFF objects serve as same-family link inputs. |
| File header identification | Magic bytes `0x7F`, `E`, `L`, `F`. | Typically starts with `MZ`, then has PE signature at the offset indicated by `e_lfanew`. |
| Architecture info | ELF header, `e_machine`, and class. | COFF `Machine` field and PE32/PE32+. |
| Linker organization | Section header table, symbol table, relocation sections. | COFF symbols/relocations in objects; section table and directories in PE images. |
| Primary loading unit | Program headers describing segments, especially `PT_LOAD`. | PE headers, section table, and section attributes. |
| Addressing | Virtual addresses and relocations per ELF ABI; `ET_DYN` commonly supports flexible loading. | RVAs relative to `ImageBase`; base relocations when needed. |
| Dynamic linking | Dynamic section, symbol tables, relocations, PLT/GOT, and dynamic linker. | Import/export directories, IAT, and DLL loader. |
| Debug information | Can use DWARF in `.debug_*` sections. | Typically uses CodeView/PDB and related debug info. |

One should not directly compare an ELF section to a PE section and conclude they have identical roles. ELF clearly distinguishes sections for the linker and segments for the loader; PE uses a section table along with directories and attributes to drive image mapping. Proper comparison requires examining specific functions such as machine code, read-only data, imports, or relocations.

## 7. What Happens When the Loader Creates a Process?

The loader performs many tasks in coordination with the operating system and virtual memory. The following steps are a conceptual model; exact ordering and details differ among ELF/Linux, PE/Windows, and other environments.

1. **Image identification and validation:** determine format, architecture, file type, execution permissions, and necessary header fields.
2. **Address space creation:** establish a new virtual address space for the process, including regions for the program image, libraries, stack, heap, and other management regions.
3. **Mapping the program image:** map ELF segments or PE sections into virtual addresses, configuring read/write/execute permissions and required alignment.
4. **Preparing initialized data:** file-backed data is mapped or loaded; uninitialized regions are allocated and initialized per format rules.
5. **Handling addresses and libraries:** apply relocations when needed, load dependent libraries, and resolve dynamic symbols.
6. **Setting up the initial environment:** prepare the stack, command-line arguments, environment variables, runtime initialization data, and structures needed by the program.
7. **Transferring to the entry point:** initialize CPU state and transfer control to the appropriate entry point.

### Mapping Files into Memory

Operating systems typically use virtual memory to map file regions into the process's address space. As a result, the entire file does not necessarily need to be read into RAM immediately. Pages can be loaded as the process accesses them (*demand paging*), depending on OS policy and memory region type.

A code region can be mapped read-only and executable; a data region can be mapped read/write but non-executable. Pages can be shared across multiple processes if they map the same library or unmodified code. When a process writes to a page using copy-on-write, the operating system can create a private copy for that process.

Page permissions are part of memory protection. NX/DEP helps prevent executing code from regions not marked executable. ASLR varies the load locations of regions to reduce address predictability. These mechanisms help mitigate exploitation risk, but do not replace input validation, access control, or fixing software bugs.

### Entry Point and the `main` Function

The entry point declared in file metadata is the address to which the loading process transfers control according to platform rules. In many C/C++ programs, the entry point typically belongs to runtime startup code. The runtime sets up the library environment, handles global initialization, and then calls `main`. When `main` returns, the runtime may perform cleanup and pass the return value as the process exit status.

Therefore, the entry point in ELF or PE should not be assumed to simply be the address of the `main` function in source code. The compiler, runtime, and linker jointly determine the concrete startup sequence.

## 8. Dynamic Linking and Library Management

Dynamic linking allows multiple programs to share libraries in memory and enables updating a library without repackaging all library code into every program. However, the program must locate the right library and the binary interface must be compatible.

### How Are Libraries Found?

Library search rules depend on the operating system, format, loader, configuration, and environment. Factors may include paths embedded in the file, system directories, library caches, environment variables, manifests, or platform-specific search mechanisms.

Privileged applications should not rely on the current working directory or an uncontrolled environment variable to locate critical libraries. If an attacker can place a malicious library in a prioritized location, the program could load unintended code.

### ABI Compatibility

An ABI (*Application Binary Interface*) defines how compiled components interact at the binary level, including calling conventions, parameter passing, data layout, symbol names, exception handling, and related rules. Two libraries with the same function names in source code can still be ABI-incompatible if they differ in architecture, calling convention, symbol version, or data type layout.

Errors such as missing symbols, mismatched symbol versions, wrong-architecture DLLs, or incompatible runtimes typically appear during linking or dynamic loading. They should be distinguished from logic errors occurring after the program has started running.

## 9. Inspecting and Analyzing Files

Binary analysis tools can inspect metadata without executing the file. Appropriate tools depend on the operating system and format.

### On Linux and Unix-like Systems

~~~bash
file program
readelf -h program
readelf -S program
readelf -l program
readelf -d program
readelf -Ws program
objdump -x program
~~~

Conceptual meaning:

- `file` identifies the file type based on its contents.
- `readelf -h` displays the ELF header.
- `readelf -S` lists sections.
- `readelf -l` displays program headers and segments.
- `readelf -d` displays dynamic linking information.
- `readelf -Ws` displays the symbol table.
- `objdump` can display headers, sections, and disassembly depending on options.

### On Windows

Tools such as `dumpbin`, `link`, and PE analysis tools in the Windows SDK or Visual Studio can display headers, sections, imports, exports, and symbols. Example:

~~~powershell
dumpbin /headers program.exe
dumpbin /sections program.exe
dumpbin /imports program.exe
dumpbin /exports library.dll
~~~

These commands are examples for environments with the corresponding tools installed. Option names and outputs may vary by tool version.

### Reading Results by Question

When analyzing a file, ask targeted questions:

- Which architecture was the file built for, and is it 32-bit or 64-bit?
- Is it an object, executable, shared library, or another file type?
- Where is the entry point?
- Which code and data regions exist?
- Which segments or sections are writable or executable?
- Which libraries does the file depend on?
- Are there unresolved symbols or relocations to process?
- Does the format contain debug metadata?
- Why might the loader reject the file?

One should not conclude a file is safe merely because its header is valid or antivirus does not warn about it. Format analysis tells how a file is structured and loaded; it does not prove the code inside is benign.

## 10. Common Errors in Compilation, Linking, and Loading

| Symptom | Potentially Involved Stage | What to Check |
|---|---|---|
| `Undefined reference` or `unresolved external symbol` | Linking | Check input object files/libraries, symbol names, link order, and architecture. |
| `Wrong format` or `bad executable format` | Identification/loading | Check magic bytes, file type, architecture, and target OS. |
| `Cannot open shared object` or `DLL not found` | Dynamic loading | Check dependencies, search paths, and environment configuration. |
| `Symbol not found` or `entry point not found` | Dynamic linking | Check library version, exports/imports, and ABI. |
| `Permission denied` | Filesystem permissions or execution policy | Check file permissions, mount options, security policies, and execution location. |
| `Segmentation fault` or `access violation` after starting | Execution | Analyze accessed address, page permissions, pointers, stack, and memory errors. |

A single error can surface at multiple stages. For example, a wrong-architecture library might be rejected by the linker at build time or by the loader at runtime. Determine when the error message appears before choosing a remediation path.

## 11. Security Principles Related to Executables

Binary formats and program loading are also part of the attack surface. Key principles to consider:

- **Provenance and integrity:** install programs only from trusted sources; verify signatures or hashes according to proper procedures. A hash only confirms content matches a reference value; digital signatures further help verify the signer if the trust chain is properly established.
- **Software dependencies:** track dynamic libraries, versions, sources, and patch updates. An application can have safe proprietary code yet still carry risk from dependent libraries.
- **Loading and execution permissions:** restrict who can install, replace, or configure library paths; avoid allowing privileged applications to load code from directories writable by untrusted users.
- **Runtime least privilege:** run processes with minimal privileges so a bug in the application does not automatically grant system-wide administrative access.
- **Memory protections:** leverage ASLR, NX/DEP, stack protection, and suitable platform mitigations. These are mitigation layers and do not eliminate the need for safe coding.
- **Debug information:** consider separating symbols and debug data from public deployment packages when they expose internal details, while storing them securely for diagnostics.

## 12. Check Your Understanding

Try answering the following questions:

1. Why can an object file contain unresolved symbol references?
2. What tasks does the linker perform to create an executable from multiple object files?
3. Compare static linking and dynamic linking in terms of file size, dependencies, and library updates.
4. Why does ELF have both a section header table and a program header table? Which table does the loader care about when mapping a program?
5. What does `PT_LOAD` represent? Why can `p_memsz` be larger than `p_filesz`?
6. Is `ET_DYN` always a shared library, or what other type of program can it be?
7. In PE, how does an RVA differ from a file offset and a VA?
8. What role does the Import Address Table play when a program uses a DLL?
9. Why does the entry point not necessarily coincide with the `main` function?
10. Why might a structurally valid PE file still fail to run?

If you can explain the relationships among object files, linkers, executables, loaders, virtual addresses, and dynamic libraries, you have grasped the core chain from build artifacts to a running process.

## Conclusion

Object files are intermediate artifacts containing machine code, data, symbols, and relocations so the linker can combine components. Executables describe programs in a way the loader can validate, map into an address space, and launch. Static linking embeds library code into the output image; dynamic linking relies on the loader to locate and connect libraries at runtime.

ELF and PE address common needs with their own structures. ELF uses sections for organization and linking, and program headers to describe loaded segments; PE uses headers, a section table, and data directories to describe the image, imports, exports, and relocations. By understanding file offsets, RVAs, virtual addresses, symbols, and relocations, learners can inspect binary metadata, diagnose linking/loading failures, and better understand how the operating system turns a file on disk into a process executed by the CPU.
