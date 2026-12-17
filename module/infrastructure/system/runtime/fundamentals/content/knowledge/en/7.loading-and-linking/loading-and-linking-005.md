# Symbol Tables, Symbol Lookup, and Reference Resolution

## 1. Why Does a Program Need Symbol Tables and Reference Resolution?

A program is usually divided into multiple code files, modules, object files, and libraries. When one part of code calls a function or accesses data provided by another part, it must know **the address or how to locate the referenced component**. Yet final addresses are typically unknown when the compiler produces individual object files. The linker and loader must combine code pieces, find matching definitions, and compute the necessary addresses.

That is the role of **symbols**, **symbol tables**, **symbol lookup**, and **symbol resolution**. This lesson belongs to the **Loading and Linking** chapter of **RUNTIME_FUNDAMENTALS**; the scope is the runtime of programs and software in general, independent of programming language.

Example of a module using a logging function provided by a library:

~~~text
Module A:
    process request
    call write_log(message)

Module B (library):
    define write_log(message)
~~~

When compiling Module A alone, the compiler may know the name `write_log` and the calling convention, yet not know the final address of the code defining that function. A's object file can record an **unresolved reference**. The linker or dynamic loader will find a matching definition, determine how to link it, and update the required address information.

General workflow:

~~~mermaid
flowchart TD
    A["Compiler / assembler produces object file"] --> B["Symbol table + relocation entries"]
    B --> C["Linker collects definitions and references"]
    C --> D["Symbol lookup: find matching definition"]
    D --> E{"Resolved?"}
    E -->|"No"| X["Report link error or leave reference for runtime"]
    E -->|"Yes"| F["Compute address / offset and apply relocation"]
    F --> G["Executable or shared library"]
    G --> H["Loader / dynamic linker"]
    H --> I["Load libraries, look up, and process remaining relocations"]
    I --> J["Code can call or access reference"]
~~~

This is a conceptual model. Some references are completely resolved at build time, some are handled at load time, and some lookups occur while the program is running. Not every symbol survives into the final executable; some symbols are needed only in object files or for debugging.

## 2. What Is a Symbol?

A **symbol** is a name or identifier that build tools or the runtime use to represent an entity in a program. In linker context, a symbol commonly represents:

- A function or starting point of a code block.
- A variable or data region.
- An object, constant, or data exported from a module.
- An entry point, label, or special section that tools need to reference.
- An entity imported from another library without a definition in the current module.

Symbol names can often resemble function or variable names in source code, though they do not always match human-readable names. Compilers can transform names (**name mangling**), create internal symbols, add prefixes/suffixes, or emit symbols for runtime support.

### 2.1. Definitions and References

Two fundamental concepts:

- **Symbol definition:** a module provides the entity corresponding to a symbol, such as holding the code for function `write_log`.
- **Symbol reference:** a module needs to use that entity, such as containing a call to `write_log` without holding its definition.

Simulated example:

~~~text
object_A:
    UNDEFINED: write_log
    REFERENCE: call write_log

object_B:
    DEFINITION: write_log
    ADDRESS: code region of function write_log
~~~

If the linker finds a suitable definition among provided object files or libraries, it can resolve the reference. If not, depending on linking mode and platform, the linker may fail immediately or record metadata for the dynamic linker to handle at run time.

**Having a symbol does not mean a function/variable is currently loaded in RAM.** A symbol may exist only as metadata in an object file; a symbol may be removed by optimization or stripping; a dynamic symbol may be retained to support runtime linking.

### 2.2. A Symbol Is Not an Address

A symbol is **an identifier and metadata about an entity**. An address is a concrete position in an address space. A symbol can be described by a section and offset before the linker knows its final address.

Example:

~~~text
Symbol name: process_record
Section:     .text
Offset:      0x120
~~~

The value `0x120` here is a relative offset inside the section, not the final virtual address the CPU will jump to. Once the linker arranges sections and the loader maps the image, the actual address can be determined by combining the base address with the offset and relocation rules.

## 3. What Information Does a Symbol Table Store?

A **symbol table** is a data structure in an object file, executable, or shared library describing symbols that tools need to know about. Depending on file format and symbol kind, an entry may contain:

| Field | Meaning |
|---|---|
| **Name** | Name or identifier of the symbol |
| **Value** | Value associated with the symbol, typically an address or offset per format rules |
| **Size** | Size of the entity if defined |
| **Type** | Classification such as function, object/data, section, file, or special type |
| **Binding** | Linkage scope such as local, global, or weak in formats that support it |
| **Visibility** | Specifies from which scopes the symbol can be seen or looked up |
| **Section index** | Section containing the definition, or a special state if not in a regular section |
| **Version / auxiliary metadata** | Extra information distinguishing symbol version or semantics per format |

Not every format has these exact fields or uses the same names. This is a general view; formats such as ELF, PE/COFF, and Mach-O each have their own structures and rules.

### 3.1. Local, Global, and Weak Symbols

In many object file systems, symbols can be categorized by **binding**:

| Binding | General Meaning | Example Scenario |
|---|---|---|
| **Local** | Meaningful only within a specific object/module; not used as a global definition to resolve references from other objects | Internal helper function inside an object file |
| **Global/strong** | Definition usable to resolve references from other modules | API function provided by a library |
| **Weak** | Definition with special precedence or handling rules compared to a strong symbol | Default implementation replaceable by a strong definition in models supporting weak symbols |

Rules for selecting among multiple definitions depend on format, linker, and build options. In some models, duplicate strong definitions cause an error; a weak one may be overridden by a strong one. **Do not assume weak/strong rules are identical across all platforms or symbol kinds.**

### 3.2. Exported and Imported Symbols

At library boundaries:

- **Exported symbol:** a symbol a module/library publishes so other components can link to it.
- **Imported symbol:** a symbol an executable or module needs to obtain from another module.

A library may contain thousands of internal functions while exporting only a small API surface. Limiting exports reduces name collisions, stabilizes the public ABI, and avoids exposing implementation details.

Example:

~~~text
Library Report:
    EXPORT: create_report
    EXPORT: close_report
    INTERNAL: parse_header
    INTERNAL: allocate_buffer

Application:
    IMPORT: create_report
    IMPORT: close_report
~~~

`parse_header` and `allocate_buffer` may still exist as symbols inside object files, yet not be published as dynamic APIs for external applications.

## 4. Common Types of Symbol Tables and Symbol Metadata

### 4.1. Symbol Table for Linking

During build, object files usually hold definitions and references so the linker can:

- Locate symbol definitions across object files.
- Detect undefined symbols or duplicate definitions.
- Combine sections and compute addresses/offsets.
- Apply relocations.
- Decide which code/data to keep based on optimization flags and link mode.

After linking, some symbol metadata meant solely for the static linker may no longer be needed for normal loading.

### 4.2. Dynamic Symbol Table

A dynamically linked executable or shared library can keep a **dynamic symbol table** or equivalent import/export structures. The loader/dynamic linker uses this information to:

- Find symbols required by dependent libraries.
- Identify symbols published by the current module.
- Resolve references across shared libraries.
- Process dynamic relocations or update function/data address tables.

In ELF, common names are `.symtab` and `.dynsym`; `.dynsym` holds the subset of symbols needed for dynamic linking, whereas `.symtab` can hold richer information for linkers or other tools. These section names and details are **ELF-specific** and do not apply verbatim to PE/COFF or Mach-O.

### 4.3. Debug Symbols

**Debug symbols** provide information mapping machine addresses/instructions back to function names, variables, data types, source lines, and structures for debuggers. They can be stored separately, split out from the executable or shared library.

Do not confuse:

- **Dynamic symbols:** serve dynamic linking/loading.
- **Debug symbols:** serve debugging, stack trace analysis, and profiling.
- **Static/linker symbols:** serve linking or object-level inspection.

A binary stripped of debug symbols can still run normally and retain sufficient dynamic linking metadata. Conversely, having debug symbols does not guarantee all dynamic references have been resolved.

### 4.4. Export Tables and Import Tables in Other Formats

The symbol concept exists across formats, though representations vary:

| Format | Common Structures | Purpose |
|---|---|---|
| **ELF** | `.symtab`, `.dynsym`, hash tables, relocation sections | Symbols for linker, dynamic linker, and tools |
| **PE/COFF** | COFF symbol information, export directory, import directory, import address table | Linking object files, identifying APIs exported/imported from DLLs |
| **Mach-O** | Symbol table, dynamic symbol table, bind/rebase information, export trie in variants | Linking and loading in the Apple ecosystem |

Names and details vary across format versions, architectures, and toolchains. The key takeaway is that **the same reference resolution problem can be represented by different structures**.

## 5. Symbol Lookup: Where Does the Linker Find Definitions?

### 5.1. Searching Within Object Files

When statically linking or linking object files directly, the linker gathers definitions and references from input object files. If object file A references `write_log` and object file B defines `write_log`, the linker can connect them.

~~~mermaid
flowchart TD
    A["Object A: undefined write_log"] --> L["Static linker"]
    B["Object B: definition write_log"] --> L
    C["Object C: definition parse_record"] --> L
    L --> Q{"Valid matching definition?"}
    Q -->|"Yes"| R["Bind reference to definition"]
    Q -->|"No"| E["Report unresolved symbol or handle per options"]
    R --> O["Executable / library"]
~~~

Which object files the linker sees depends on the **input list**, order and rules for processing archive libraries, symbol visibility, versioning, and link options.

### 5.2. Searching Within Static Libraries / Archives

A static library is typically an archive containing multiple object files. The linker can use the archive's **symbol index** to find which object file can satisfy a needed symbol. In many toolchains, an archive member is pulled in when it resolves an unsatisfied reference; exact rules and library-order effects depend on the linker.

Conceptual example:

~~~text
Application.o needs: create_report

libreport.a:
    report_api.o    defines create_report
    report_parse.o  defines parse_header
    report_format.o defines format_output
~~~

If `report_api.o` is pulled in, it may introduce new references to `parse_header` and `format_output`; the linker continues looking for required definitions. Not every object file in the archive is necessarily included in the executable.

This is why **the order of passing static libraries** can affect results in some linkers: a library appearing before a reference is discovered might not be rescanned automatically, depending on the mechanism. Some linkers offer group options or alternative archive-handling modes to resolve circular dependencies.

### 5.3. Searching Within Shared Libraries at Load Time

With dynamic linking, the executable usually contains information on required shared libraries and imported symbols. At launch, the dynamic linker:

1. Finds libraries according to platform search mechanisms.
2. Loads/maps libraries and transitive dependencies.
3. Builds the symbol search scope per dynamic linking rules.
4. Finds a matching definition for each imported symbol.
5. Processes relocations and updates reference sites.

**Search order and symbol scope are not identical across all operating systems.** In ELF, dependency order may involve the executable, preloads, dependency graph, visibility, and namespaces; Windows has its own DLL search and import rules; Mach-O uses dyld mechanisms and corresponding metadata. You cannot deduce universal rules merely from a library name.

## 6. Reference Resolution (Symbol Resolution)

### 6.1. What Is Resolution?

**Symbol resolution** is the process of determining which definition satisfies a reference. This process typically involves:

- Identifying the symbol name or identifier after name-transformation steps.
- Determining the search scope and modules allowed to provide definitions.
- Applying rules for binding, visibility, version, and symbol type.
- Selecting a valid definition or reporting an error if none is found.
- Recording the relationship between the reference site and the chosen symbol so relocation can use it.

**Lookup** is the operation of searching for candidates; **resolution** is the outcome establishing how the reference is satisfied. In documentation and tools, the two terms are sometimes used near-synonymously, yet distinguishing them as above clarifies the pipeline.

### 6.2. Search Outcome Cases

| Case | Possible Behavior |
| --- | --- |
| Single matching definition | Reference is bound to that definition |
| No definition | Linker reports unresolved/undefined symbol, or defers to run time if model allows |
| Multiple duplicate strong definitions | Often reports multiple definition error in many static linking models |
| Both weak and strong definitions | Linker/format precedence rules determine the outcome |
| Hidden/private symbol | Cannot be looked up from external scopes per visibility rules |
| Symbols with different versions | Linker may require exact version or apply compatibility rules |
| Module not yet loaded | Dynamic lookup may require loading the module first or searching within current scope |

A symbol with the same name **does not guarantee the same ABI or semantics**. If a new library shares a function name yet changes calling convention, data layout, or behavior, lookup can succeed while still causing runtime failures.

## 7. Name Mangling, Namespaces, and Symbol Versioning

### 7.1. Why Can Names in Symbol Tables Look Hard to Read?

Many systems allow multiple functions or entities with identical source names across different namespaces, modules, parameter types, or signatures. The toolchain may encode distinguishing details into a **mangled name**.

Simulated example:

~~~text
Source code name: calculate(int)
Mangled symbol:   _Z9calculatei
~~~

This is merely an example following one specific name-mangling convention, not a universal name. Some ABIs use other encodings; some functions are exported with C names or unmangled names to facilitate cross-toolchain interoperability.

### 7.2. Visibility and Symbol Scope

Visibility governs where a symbol can be seen or used for resolution:

- **Default/public:** can be exported or looked up from appropriate scopes.
- **Hidden/internal:** cannot be looked up from external modules per format rules.
- **Protected or other variants:** may alter how internal vs. external references are resolved, depending on the platform.
- **Local/private:** meaningful only within the corresponding module/object file.

Restricting visibility can reduce name collisions, narrow the public binary API, enable optimizations, and clarify module boundaries. However, configuration must be set appropriately if an application intends to look up symbols by name at run time.

### 7.3. Symbol Versioning

Libraries updated over time may retain multiple API or ABI versions. Some platforms allow attaching a **version** to symbols so an executable can request a specific version. This helps distinguish same-named definitions and supports compatibility under platform rules.

Versioning does not automatically make any two ABIs compatible. It only supplies metadata and version selection mechanisms; library authors must still uphold compatibility contracts and testing.

## 8. From Symbol to Address: Relocation

### 8.1. Why Is Relocation Needed?

When a compiler creates an individual object file, it typically does not know:

- Where the linker will place the object's sections.
- At what address the loader will map a dynamic library.
- The final address of functions/data defined in other objects.
- Whether a call instruction needs an absolute address, PC-relative offset, or indirection mechanism.

Thus an object file can contain **relocation entries**: information telling the linker/loader which location needs adjustment, which calculation rule to apply, and which symbol is involved.

A conceptual relocation entry may hold:

| Component | Meaning |
|---|---|
| **Offset/location** | Position inside the section to update |
| **Relocation type** | Calculation rule for the value to write, per ISA/ABI |
| **Symbol reference** | Symbol this site references |
| **Addend** | Additional value to add if required by the relocation type |

### 8.2. Simple Relocation Calculation Example

Suppose an instruction needs to reference symbol `target`, and the architecture uses a **PC-relative offset**. If the target address is `S`, relative reference origin is `P`, and addend is `A`, an illustrative value has the form:

\[
R = S + A - P
\]

Where:

- \(S\): resolved symbol address.
- \(A\): addend per relocation type.
- \(P\): address of the relocation site or reference origin per relocation convention.
- \(R\): value written into the instruction or data field per ISA/ABI rules.

**Exact formulas depend on relocation type and architecture.** Some types use base addresses, symbol sizes, GOT entries, PLT stubs, or other calculations. The example above merely illustrates why linkers/loaders need both symbol addresses and reference locations.

### 8.3. Link-Time Relocation vs. Load-Time Relocation

| Kind | Who Handles It? | When? |
|---|---|---|
| **Static/link-time relocation** | Static linker | When combining object files, before creating executable/library |
| **Dynamic/load-time relocation** | Dynamic linker/loader | When loading executable or shared library, once mapped addresses are known |
| **Runtime fixup/dynamic lookup** | Runtime or loader API | When the program requests loading a module, looking up a symbol, or resolving a late reference |

Using absolute addresses can conflict with ASLR or loading libraries at changing base addresses. Relocations and indirection mechanisms adjust references to actual addresses without assuming every module always loads at the exact same location.

## 9. Indirection Mechanisms for Function Calls: GOT, PLT, and Equivalents

Some ABIs and executable formats use tables or stubs to support references to dynamic symbols.

### 9.1. General Idea

Rather than hardcoding function addresses into every call site, code can go through an **indirect address slot** or **stub**. The dynamic linker updates that address slot upon resolving the symbol; subsequent calls follow the established path.

~~~mermaid
flowchart LR
    C["Calling code"] --> P["Stub / PLT entry if present"]
    P --> G["Indirect address slot / GOT if present"]
    G --> F["Function address in shared library"]
    L["Dynamic linker"] -->|"Updates address slot"| G
~~~

The diagram shows **one common implementation style**; not every platform has a PLT/GOT.

### 9.2. PLT and GOT in ELF

In many ELF environments:

- **PLT (Procedure Linkage Table)** provides entries/stubs for dynamically linked function calls.
- **GOT (Global Offset Table)** provides address slots used to access dynamic symbols or data.
- The dynamic linker can update a GOT entry after finding a matching symbol.

With **lazy binding**, resolving certain function calls can be deferred until the first call. The initial entry routes control to a resolver; after resolution, the address slot is updated so subsequent calls proceed more directly. With **eager binding/now**, the linker processes those references earlier during loading.

Lazy binding can reduce initial work if a function is never called, yet shifts error risk to the first call and complicates the first-call path. Eager binding detects errors earlier at the expense of higher startup work.

**PLT/GOT is terminology specific to common ELF ABIs.** PE/COFF has the Import Address Table and corresponding import mechanisms; Mach-O has bind/rebase and dyld mechanisms. Do not use PLT/GOT as generic names for every loader.

## 10. Runtime Symbol Lookup

### 10.1. Dynamic Lookup by Name

An application can load plugins or optional libraries after startup. When doing so, it may ask the loader to:

1. Load a module or find an already-loaded module.
2. Look up a symbol by name/identifier within the module's scope.
3. Return an address or handle so the program can call/read per ABI.
4. Unload the module when no longer used, following lifecycle rules.

Specific APIs differ by OS. For example, POSIX provides APIs like `dlopen`/`dlsym`/`dlclose` on supported environments; Windows has `LoadLibrary`/`GetProcAddress`/`FreeLibrary`. These are platform API examples, **not mandatory mechanisms across every runtime**.

### 10.2. Plugin Example

Suppose an application supports a format-processing plugin:

~~~text
Application:
    module = load_library("plugin_csv")
    create = lookup_symbol(module, "create_plugin")
    plugin = create()
    plugin.process(input)
~~~

This is pseudocode. The application must know the **public symbol name**, function ABI, data types passed across module boundaries, memory ownership rules, and error-handling conventions. If the plugin was compiled with a different ABI, lookup may succeed while calling the function still causes crashes or undefined behavior.

### 10.3. Symbol Lookup Is Not General Reflection

Symbol lookup typically searches for an identifier in a module's linking metadata. **Reflection** is a broader concept: the runtime can query types, properties, methods, annotations, or high-level metadata. Some runtimes implement reflection using metadata and symbols, yet the two concepts are not identical.

An executable stripped of symbols can still support reflection if the runtime preserves separate metadata. Conversely, having a symbol table does not mean the runtime has enough information to enumerate every type or field in the application.

## 11. Common Symbol Resolution Errors

| Error / Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| **Undefined/unresolved symbol** | No module provides the definition, missing library, or symbol not exported | Check needed symbol, object/library list, and export table |
| **Multiple definition** | Conflicting multiple strong definitions | Check included objects/archives, binding, and symbol scope |
| **Symbol not found at load time** | Shared library lacks symbol required by executable | Check library version, symbol version, visibility, and ABI |
| **Wrong symbol version** | Name exists but lacks the version required by consumer | Check version metadata and library compatibility |
| **Undefined symbol after loading plugin** | Plugin or dependency does not export required API | Check lookup scope, exports, and load order |
| **Relocation error/overflow** | Incompatible relocation type, distance exceeds range, or wrong format/ISA | Check target architecture, relocation type, linker options |
| **Crash when calling after successful lookup** | Mismatched ABI, signature, calling convention, data, or unloaded module | Check binary contract and handle lifecycle |
| **Wrong library version loaded** | Search mechanism picked a different file than expected | Check search path, environment, loader diagnostics |

A "symbol not found" error does not always occur at the same stage. It may be caught **at link time**, **at load time**, **on first function call** with lazy binding, or **during plugin lookup** at run time.

## 12. Symbol Names, Lookup, and Security Risks

Symbol lookup and library searching are part of the trust boundary. If an application loads libraries from unsafe paths, an attacker can cause the program to load a **forged library** with the same name or providing malicious symbols.

Risks may include:

- **Library search path hijacking:** a library is found in an untrusted location before the expected one.
- **Symbol interposition:** another definition is chosen instead of the intended one, in environments supporting this mechanism.
- **Dependency confusion/version mismatch:** loading the wrong version or a module failing ABI expectations.
- **Uncontrolled plugin loading:** loading untrusted modules with the host process's privileges.
- **Exposing internal symbols:** exporting too many symbols widens the attack surface and creates unintended ABI coupling.

Risk-reduction practices:

1. Use trusted library paths, restrict search paths, and avoid searching directories writable by untrusted users.
2. Restrict the set of exported symbols and define a clear binary API.
3. Verify provenance, signatures, or integrity of plugins if required by the deployment model.
4. Manage versions and ABI; never assume identical symbol names mean compatibility.
5. Unload modules only when no code, callbacks, or objects still depend on them.

## 13. Tools for Inspecting Symbols and Relocations

Tools depend on format and OS. On Linux/ELF, common tools include:

| Tool | Typical Purpose |
|---|---|
| `nm` | List symbols in an object file or binary |
| `readelf -s` | Inspect ELF symbol tables |
| `readelf -r` | Inspect relocation entries |
| `objdump -t` | Display symbol table as supported by format |
| `objdump -R` | Display dynamic relocations where supported |
| `ldd` | Show shared library dependencies in suitable environments; use caution with untrusted binaries |

Example commands to **inspect a trusted ELF**:

~~~bash
nm -C app
readelf -Ws app
readelf -r app
objdump -T libexample.so
~~~

`-C` in `nm` typically requests demangling symbol names according to supported toolchain rules. Syntax and flags vary across tool versions. On Windows, tools like `dumpbin` inspect exports/imports; in the Apple ecosystem, `nm`, `otool`, and Mach-O tools are used.

**Do not casually run diagnostic commands on untrusted binaries** in sensitive environments. File-analysis tools are themselves software parsing binary inputs; use up-to-date versions and appropriate environments.

## 14. End-to-End Example: From Object File to Dynamic Library Call

Suppose an application has two modules:

~~~text
app.o:
    main_entry:
        call write_log

    undefined symbol:
        write_log

liblog.so:
    exported symbol:
        write_log
~~~

A typical flow:

1. **Compiler/assembler** produces `app.o`, containing a symbol reference to `write_log` and a relocation at the call site.
2. **Static linker** builds the executable and records a dependency on `liblog.so`; if dynamically linked, it may leave the imported symbol for the dynamic linker.
3. At launch, **loader/dynamic linker** locates and loads `liblog.so` and builds the symbol lookup scope.
4. **Symbol lookup** finds exported `write_log` and checks platform compatibility constraints.
5. **Relocation** updates the reference site or indirect table so the call reaches the right address.
6. When the application calls the function, the CPU executes the corresponding instructions; if lazy binding is active, the first call may trigger the resolver before the call path is updated.

~~~mermaid
sequenceDiagram
    participant A as app.o / executable
    participant L as Linker / Loader
    participant S as Symbol table / lookup scope
    participant D as liblog.so
    participant C as CPU
    A->>L: Reference write_log + relocation
    L->>D: Load dependency if needed
    L->>S: Look up symbol write_log
    S-->>L: Definition and symbol metadata
    L->>A: Apply relocation / update indirect slot
    A->>C: Call resolved address
    C->>D: Execute write_log code
~~~

The diagram illustrates one path. Depending on the platform, the static linker may resolve part upfront; the dynamic linker may process at load time or first call; symbol and relocation tables also differ in format.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A symbol is itself a RAM address." | A symbol is an identifier/metadata; the final address may only be determined after link/load. |
| "Every variable and function in source code remains in the symbol table." | Optimization, inlining, visibility, and stripping can remove or transform symbols. |
| "Symbol table and debug symbols are the same thing." | Symbols serving linking differ from debug metadata; they can be stored separately. |
| "Having a symbol name means the module is loaded." | A symbol can exist merely in an object file or metadata on disk. |
| "The linker always resolves every reference before running." | The dynamic linker or runtime can resolve references at load time or run time. |
| "Lookup succeeding means calling the function is safe." | ABI, signature, ownership, and module lifecycle must still match. |
| "All platforms use PLT/GOT." | Those are common mechanisms in certain ELF ABIs; other platforms have their own structures. |
| "Same symbol name means same API version." | Version, ABI, and semantics can differ. |
| "Without a symbol table, a program cannot run." | A binary can strip non-runtime info while retaining necessary import/export metadata. |
| "If the library is on the machine, the loader will definitely find it." | Search path, version, architecture, ABI, and load policies govern the outcome. |

## 16. How to Reason About Symbols Across the Entire Lifecycle

~~~text
  SOURCE / MODULE / OBJECT FILES
               |
       Symbol definitions
       Symbol references
       Relocation entries
               |
        STATIC LINKER
               |
      Lookup + resolution
      Section layout + relocation
               |
   EXECUTABLE / SHARED LIBRARY
               |
       LOADER / DYNAMIC LINKER
               |
  Dependency search + dynamic symbols
       Runtime lookup + relocation
               |
     Valid address / indirect slot
               |
       CPU executes machine code
~~~

When reading a link error, separate three questions: **which symbol is being referenced; which scope is searched to provide the definition; and at which stage is the reference resolved/relocated?** Then check visibility, binding, version, ABI, libraries, and architecture.

The **symbol table** tells tools about named definitions and references; **symbol lookup** searches for candidates within the right scope; **symbol resolution** determines which definition satisfies a reference; **relocation** adjusts addresses or instruction fields so code can call/read the right location. These steps can occur at build time, load time, or run time. Understanding this boundary explains how separate modules become an executable program, independent of any specific programming language.
