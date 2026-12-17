# Object Files, Executables, and Shared Libraries

When building a program, source code usually does not turn straight into a running process. Between writing code and operating system execution, there can be multiple **artifacts**: object files containing incompletely linked machine code, executables prepared for launch, libraries providing shared code, and auxiliary files. Understanding the purpose of each artifact helps answer very practical questions: Why can a single file compile successfully yet still fail to run? Why does an executable exist yet the system still reports a missing library? Why does replacing a library make an application stop working?

This lesson belongs to the **Code and Artifacts** chapter of the **RUNTIME_FUNDAMENTALS — Language-Independent Understanding of Runtime** module. Within the module's scope, *runtime* refers to the mechanisms that help **programs and software in general** execute, not merely the runtime of one specific language. The examples below primarily follow the path of **native** programs because these three artifact types are clearly manifested there. When needed, the lesson also contrasts with programs using bytecode, interpreters, and application virtual machines, so a common workflow is not mistaken for a rule governing all software.

After this lesson, you will be able to:

- Distinguish **object files**, **executables**, and **shared libraries** by contents, purpose, and time of use.
- Explain the work of a **compiler**, **linker**, and **loader**.
- Identify **symbols**, **unresolved references**, **relocations**, and **dynamic dependencies**.
- Understand why software must match **CPU architecture, file format, ABI, operating system, and library versions**.
- Classify common errors across the build, program loading, and execution stages.

## 1. The Big Picture: From Source Code to a Running Program

A common path when creating native software:

```mermaid
flowchart TD
    S["Source code and build config"] --> C["Compile / assemble"]
    C --> O1["Object file A"]
    C --> O2["Object file B"]
    O1 --> L["Link (linker)"]
    O2 --> L
    ST["Static library or library info"] --> L
    L --> E["Executable"]
    L --> SH["Shared library built by project"]
    E --> OS["Loader and OS environment"]
    DEP["Shared libraries needed at runtime"] --> OS
    OS --> P["Running process"]
```

This is a **conceptual diagram**, not a requirement that every project pass through these exact steps. A program may be compiled directly in memory, executed by an interpreter, use intermediate code, or load additional code at runtime. Even in native systems, a linker can accept multiple precompiled objects; shared libraries are also typically produced by a separate linking pass.

The key point is three distinct activities:

1. **Code generation:** translating or representing program operations into a form an execution engine can understand.
2. **Connecting parts:** resolving relationships among code units, data, and libraries to produce an artifact suitable for loading or execution.
3. **Launching:** the operating system and runtime components prepare the process, memory, and dependent libraries, then transfer control to the code to run.

### 1.1. Quick Distinction Table

| Artifact | Primary Role | What Does It Usually Contain? | Can It Run on Its Own as a Program? |
|---|---|---|---|
| **Object file** | Intermediate output unit of compilation/assembly, intended for linking | Machine code, data, symbols, and relocation information | **Typically no**; lacks complete structure and dependencies for standalone launch |
| **Executable** | Input for the program launch mechanism | Code, data, entry point, loading metadata, and dependency info if needed | **Yes**, when compatible with the environment and launch conditions are met |
| **Shared library** | Provides functionality for one or more programs, linked/loaded dynamically | Code, data, exported symbols, loading metadata, and library dependencies | **Not a standalone program in normal cases**; exceptions exist where certain formats support direct execution |

**Filename extensions do not determine essence.** Across different systems and tools, object files commonly have `.o` or `.obj` extensions; shared libraries may use `.so`, `.dll`, or `.dylib`; executables may have `.exe` or no extension at all. To determine with certainty, one must inspect the **internal format**, artifact type, and the purpose for which the operating system or tool processes it.

## 2. Object Files: Generated Code Not Yet Fully Linked

### 2.1. Why Are Object Files Needed?

A project may have multiple code units:

```text
main_unit  → defines main program; calls process_data()
process    → defines process_data(); calls write_log()
logger     → defines write_log()
```

The compiler can process each unit separately, producing object files:

```text
main_unit.obj   ─┐
process.obj     ─┼─→ link → executable_program
logger.obj      ─┘
```

When compiling `main_unit`, the tool does not necessarily know what address the final machine code for `process_data` will occupy. It can record a **symbol reference** to `process_data` for the linker to resolve later. Consequently, each unit can be built separately and then combined. This mechanism supports modularization, code reuse, and incremental builds when only some units change.

Not every object file is produced from a single source file: a compilation unit may combine multiple sources, or a tool may generate one or more objects from different inputs. The core idea is **a code unit used as input for linking**.

### 2.2. What Is Typically Inside?

A *relocatable* native object file typically contains logical parts such as the following. Exact section names depend on the format and toolchain:

| Component | Typical Contents | Purpose |
|---|---|---|
| **Instruction code** | Machine instructions of functions or procedures | Placed into executable memory regions in the final artifact |
| **Initialized data** | Variables or structures with initial values | Placed into data regions of the final artifact |
| **Read-only data** | Constants, data tables, fixed strings | Can be mapped with appropriate permissions |
| **Uninitialized data** | Requests to reserve space upon load/run | Typically does not need to store all zero bytes directly in the file |
| **Symbol table** | Names or identifiers of functions, variables, objects; defined vs. referenced status | Helps the linker match providers and consumers of symbols |
| **Relocation information** | Locations in code/data needing adjustment once final layout or addresses are known | Allows connecting code units in a new layout |
| **Debug information** (if present) | Mapping between machine instructions, source locations, names, or data types | Assists debuggers and diagnostics; may be stored separately |

Sometimes a format uses region names like `.text`, `.data`, `.rodata`, and `.bss`. Those names are **not a universal mandatory interface** across all platforms. An object file can also contain intermediate code instead of final target machine instructions, depending on the tool and build workflow.

### 2.3. Defined Symbols and Missing Symbols

A *symbol* is an identifier tools use to connect parts of a program. Consider a conceptual example:

```text
Object file A:
    defines: start
    references: compute_sum

Object file B:
    defines: compute_sum
    references: write_log

Object file C:
    defines: write_log
```

In each individual file, some references still lack a complete destination. When linking, the linker searches for matching definitions for references, checks visibility and validity rules, and generates the needed mappings.

Two common failure modes:

- **Symbol not found:** code A requires `compute_sum`, but no input provides a matching definition. The linker may report an error equivalent to *undefined symbol/reference*.
- **Multiple conflicting definitions:** inputs contain symbols that must not duplicate under linking rules. The linker may report *duplicate symbol/multiple definition*.

Not all symbols have the same linking scope. Many formats and tools distinguish internal symbols, exported symbols, and symbols with differing precedence rules. Some references are also intentionally left for the **dynamic loader** to resolve later.

### 2.4. What Is Relocation?

Suppose at compile time the tool knows it needs to call `compute_sum` but does not yet know at which address that function's code will reside in the output file or in memory at runtime. It can leave a location needing adjustment along with info about the symbol and adjustment type.

```mermaid
flowchart LR
    A["Object A: call site not yet fully resolved"] --> L["Linker: determines layout and symbols"]
    B["Object B: function definition"] --> L
    L --> C["Linked artifact: reference resolved or saved for loader"]
```

Updating a reference or address to match the new layout is called **relocation**. Relocation can occur **at link time**, **at load time**, or through platform-supported mechanisms; one should not assume all addresses are fixed at build time.

**Key takeaway:** an object file is not useless because it cannot run directly. It is valuable as a **program fragment carrying information for assembly into a whole**.

## 3. Executables: Artifacts for Launching a Program

### 3.1. What Makes an Executable Different From an Object File?

After linking objects and dependencies in an appropriate way, the tool can produce an **executable**. For a native program, the artifact typically supplies the loader with the information needed to construct a valid execution space:

- Machine architecture and file format.
- Code/data regions to map into memory along with access permissions.
- Program-level entry point (*entry point*).
- Dependency information for libraries using dynamic linking, if any.
- Metadata supporting relocation, protection, and other platform-specific loading behaviors.

An executable **does not have to contain all the code for every feature**. Some functionality may already be merged directly into it, while other functionality will be provided by shared libraries at launch or while the program runs.

### 3.2. The Entry Point Is Not Necessarily the Source Code's "main" Function

A native program typically has an entry point defined by the executable format and loading mechanism. The code at that address may belong to a **startup/runtime library**, responsible for setting up the execution context, preparing arguments, and performing initialization before invoking the application's main logic.

Therefore, distinguish between:

1. **Executable-level entry point:** the address or mechanism the loader uses to transfer control.
2. **Application logic entry point:** the main function or task the developer considers the application's start.

The two points may be directly related, yet do not have to coincide. For a program managed by an interpreter or application VM, the launch process may pass through that host program before application code executes.

### 3.3. File Existence Does Not Mean Runnability

A file with valid executable structure can still fail to launch because of:

- Mismatch with the **CPU architecture** or **executable format** supported by the operating system.
- Missing execute permissions or denial by security policy.
- Missing loader/interpreter declared in metadata.
- Dependent libraries cannot be found, or libraries are found whose versions/symbols are incompatible.
- Missing configuration, resources, device permissions, or other operational conditions.

Even a `.exe` filename extension does not prove it can launch on any machine. Compatibility must be checked **by actual format, architecture, operating system, and dependencies**.

### 3.4. "Executable" Can Be Used in Two Senses

In this lesson, a **native executable** primarily refers to a binary format understood by the operating system/loader. Yet in daily operations, people also call **scripts** or **program packages containing bytecode** "executable" things.

For instance, a script may be launched via an interpreter; an intermediate-code package may be loaded and executed by an application virtual machine. In such cases, the file containing application code **is not necessarily a native executable** as in the table at the start of this lesson. One must ask: *who reads the file, who interprets or executes its contents, and which mechanism creates the initial process?*

## 4. Shared Libraries: Code Loaded and Used by Other Programs

### 4.1. Function and Nature

A **shared library** (sometimes called a *dynamic library*) is an artifact providing code and/or data for another program or library to use via the platform's dynamic loading/linking mechanism.

For example, two programs need the same image processing functionality:

```text
Image Processor A ──┐
                    ├──► shared image-processing library
Image Processor B ──┘
```

Both programs can be built to **depend** on that library instead of each program embedding a full copy of the library code into its own executable. At runtime, the operating system or dynamic loader can map appropriate code pages according to the platform's memory-sharing mechanism. This **can reduce duplication of some code pages**, yet does not imply all data or all library state is shared across processes.

Shared libraries typically expose **exported symbols** to consumers, such as functions or variables, following format and ABI rules. They can also depend on other shared libraries.

### 4.2. Differences From Static Libraries

To understand shared libraries, one must know a similarly named artifact with a different mechanism: the **static library**. A static library is typically an **archive of object files** from which the linker selects and merges needed parts into the output.

| Aspect | Static Library | Shared Library |
|---|---|---|
| When code is taken | Typically during the link/build step | Can be loaded at launch or explicitly loaded at runtime |
| Where code lives in output | Selected parts usually become part of the linked artifact | Kept in a separate library artifact and linked/loaded dynamically |
| Updating library after build | Typically requires relinking the application to include new code | Library can be replaced independently if compatibility is maintained and deployment rules are followed |
| Runtime dependency | Does not need the static library archive file itself to execute; app may still dynamically depend on other components | Library must be available via search/load mechanism, unless supported otherwise by tooling/platform |
| Impact on size and memory | May increase code embedded in outputs when used by multiple programs | Enables sharing code pages and avoiding duplicating some components; requires metadata/dynamic loading overhead |
| Version risk | Library code is bound at build time | Can encounter library lookup errors, ABI changes, or version conflicts at runtime |

These statements reflect **common tendencies**, not guarantees: a linker may eliminate unused code, merge identical parts, or use specialized packaging.

Some common filename suffixes:

| Format Ecosystem | Object File | Executable | Static Library | Shared Library |
|---|---|---|---|---|
| ELF common on Linux and some Unix-likes | `.o` | Often no suffix | `.a` | `.so` and versioned names |
| PE/COFF common on Windows | `.obj` | `.exe` | `.lib` | `.dll` |
| Mach-O common on macOS | `.o` | Often no suffix | `.a` | `.dylib` |

**Note on `.lib` on Windows:** the same suffix can represent either a **static library** or an **import library** used to link against a dynamic library. One must examine the file's contents and purpose rather than inferring the mechanism from the extension.

### 4.3. Dynamic Linking: Before Run or During Run?

Two common ways shared libraries are used:

**Dependencies declared at link time:** during build, the linker records relevant info in the output artifact; when the program starts, the dynamic loader locates and loads dependencies according to platform rules. Some environments resolve a portion of symbols immediately upon loading, while others support deferring some resolution until use.

**Explicit loading while the program is already running:** the application requests loading a library or plugin by name/path via a corresponding API, then looks up needed symbols. If the library is absent or fails to meet the contract, the application may receive an error at this point rather than at startup.

```mermaid
flowchart TD
    E["Executable"] --> START["Initialize process / load declared dependencies"]
    D["Available shared libraries"] --> START
    START --> RUN["Application code running"]
    RUN --> Q{"Optional plugin needed?"}
    Q -- "Yes" --> LOAD["Request library load at runtime"]
    LOAD --> RES{"Load and symbol lookup succeeded?"}
    RES -- "Yes" --> CALL["Call plugin functionality"]
    RES -- "No" --> ERR["Handle error and choose fallback"]
    Q -- "No" --> CONT["Continue processing"]
```

This distinction helps explain why an application **can start up yet fail with a missing plugin error only when a specific feature is used**.

### 4.4. Shared Library Does Not Mean All State Is Shared

The name "shared" typically refers to the ability to **use the same artifact and potentially share mapped code pages**. Variable state, heap, open files, and per-process resources still follow separate ownership rules. Normally, Process A and Process B loading the same library does not mean internal variables or heaps of the two processes automatically become shared memory.

If an application needs to share **data between processes**, that is a separate problem: an appropriate IPC or shared-memory mechanism must be designed. Sharing a library should not be treated as a state-transfer solution.

## 5. The Linker: Assembling Pieces Into an Artifact

A **linker** is a tool or component that connects objects and libraries according to the contract of the target format and environment. There are multiple types of linkers and linking times, but in a typical native workflow it handles:

1. **Gathering inputs:** object files, static library archives, and information for using dynamic libraries.
2. **Symbol resolution:** locating providers for references needing linking, applying visibility, precedence rules, and tool-specific conflict handling.
3. **Arranging contents:** constructing the layout of code, data, and structures in the output file.
4. **Handling relocations:** adjusting known references or emitting entries for the dynamic loader to process later.
5. **Writing the output artifact:** which may be an executable, shared library, or a linked intermediate form.

### 5.1. Example From Three Object Files

Suppose a document-management program consists of:

```text
app.o:
    defines: entry_start
    needs: read_document, write_log

document.o:
    defines: read_document
    needs: decrypt

logger.o:
    defines: write_log
```

A shared library named `libcodec` provides `decrypt`. The linker can combine `app.o`, `document.o`, `logger.o` and record dynamic dependency information for `libcodec`. After linking, the program may still need this library at runtime.

A common point of confusion:

- **A successful build** confirms the linker produced valid output given the inputs and rules used.
- **A successful launch** also requires the loader to find a compatible library on the **running machine**, along with OS conditions and permissions.

If the library does not exist on the target machine, the application may fail to start even though the executable itself was completely unchanged.

### 5.2. Not Every Reference Needs to Be Resolved at Build Time

A dynamically linked artifact can retain symbol/dependency information for the loader to process according to system mechanisms. A plugin-based application may know only the **expected interface and symbol names**, deferring the choice of concrete plugin until runtime. This enables flexible configuration and extensibility, while introducing the possibility of **late** failures.

Therefore, distinguish:

- **Link-time error:** missing definition or symbol conflict that the linker is required to resolve.
- **Load-time error:** inability to locate/load a library, unsatisfied dependency, or incompatibility under platform rules.
- **Call-time error:** the library loads, yet a specific API/plugin is missing, or functionality fails at execution.

## 6. Loader and Runtime: From File on Disk to Process

An executable is **stored data**; a process is **an execution instance with live state**. Going from file to process requires the OS loader, execution-support components, and an application runtime if the architecture demands one.

### 6.1. Conceptual Step-by-Step Launch

1. A user or management service requests launching a file.
2. The OS checks permissions, recognizes a supported format and architecture, and prepares a new process or execution environment.
3. The loader maps code/data regions into the **virtual address space**, setting access permissions and initial information. Data is not necessarily read entirely into RAM immediately; many systems load on demand.
4. If the artifact requires dynamic libraries, the loading mechanism resolves dependencies and maps them, handling symbols and relocations per platform rules.
5. Necessary startup/runtime code executes, potentially initializing data structures, thread information, memory regions, and application components.
6. Control transfers to main logic. While running, the program may continue allocating memory, spawning threads, or explicitly loading additional libraries.
7. Upon normal exit, application and runtime code may perform cleanup; the OS reclaims process resources managed under its contract.

```text
File on storage system
        │  run request
        ▼
Loader / kernel checks and sets up
        │
        ├─► Map code and data
        ├─► Locate / load dependent libraries
        ├─► Process needed relocation entries
        └─► Prepare initial state
        ▼
Startup code / application runtime
        ▼
Program logic and system calls
        ▼
Process exits / resources released
```

This diagram does not impose a rigid sequence on all platforms. Steps may happen earlier, later, or interleaved; some programs use no shared libraries, while others use an interpreter or application virtual machine.

### 6.2. Load-Time Relocation and Memory Placement

An executable/library does not need to be mapped at the same memory address on every run. Mechanisms such as **position-independent code** (PIC) and address space layout randomization (*ASLR*) support or require appropriate referencing methods. The loader may perform certain relocations during mapping or rely on indirection mechanisms to locate addresses.

What to remember at a foundational level is that **addresses stored in a file, runtime virtual addresses, and physical data locations are distinct concepts**. Details of address tables, call-forwarding tables, and relocation schemes are determined by the format, ABI, and toolchain.

### 6.3. Who Decides Where Libraries Are Searched?

Dynamic library lookup rules depend on the operating system, loader, file type, and deployment configuration. Typically involved factors:

- Library name and identity recorded in the dependent file's metadata.
- Search paths configured at build time or runtime.
- System directories, application directories, and package/installation mechanisms.
- Security policies and file access permissions.
- Versioned names, compatibility relationships, and dependencies of that library itself.

An identical library name **does not guarantee identical contents** across two machines. Nor should one assume all operating systems use the same search order. In real deployments, one must consult the rules of the specific platform and loader in use.

## 7. API, ABI, and Binary Format: Why "Having the Function" Is Not Enough

Two components can describe the same functionality yet remain incompatible at the binary level.

### 7.1. API and ABI Are Different

- **API** (*Application Programming Interface*) is the programming contract: operation names, parameter meanings, outputs, expected behavior, and how the application invokes functionality at source or interface level.
- **ABI** (*Application Binary Interface*) is the interaction contract at the compiled-code level, encompassing rules governing how binary components communicate with one another.

An ABI may specify or be affected by:

| ABI Component | Question It Helps Answer |
|---|---|
| Architecture and instruction set | Which CPU can execute these instructions? |
| Calling convention | In which registers or memory locations are arguments placed, and where is the return value? |
| Data layout | What are the sizes, alignments, and in-memory representations of structures? |
| Symbol names and export style | Under what names and rules does the artifact provide symbols? |
| System and library interfaces | By what conventions does binary code interact with the OS, loader, and runtime components? |
| Exception or special state rules | How can state be propagated or restored across library boundaries? |

Two library versions can preserve the **source-level API** while changing an ABI detail that breaks previously compiled programs. Conversely, a library can sometimes maintain an ABI long enough for old programs to keep running without rebuilding.

### 7.2. Distinguishing Three Types of Incompatibility

**Architecture incompatibility:** the file contains instructions meant for a different CPU or execution mode than the target environment.

**Format/platform incompatibility:** the operating system does not recognize, support, or provide a suitable loader for the artifact type. For instance, one cannot infer that Mach-O, ELF, and PE/COFF files are directly interchangeable merely because all contain machine code.

**ABI/library incompatibility:** CPU and format may match, yet calling conventions, symbol names, data layouts, or dependency versions mismatch.

Compatibility at one layer does not prove compatibility at remaining layers. A shared file with the right name and architecture can still lack a symbol, have a mismatched interface, or require a different underlying library.

### 7.3. Common Formats

| Format | Commonly Seen On | Role for This Lesson |
|---|---|---|
| **ELF** (*Executable and Linkable Format*) | Linux and many Unix-like systems | Can represent object files, executables, or shared objects; uses metadata for linker/loader to understand sections and loadable regions |
| **PE/COFF** (*Portable Executable / Common Object File Format*) | Windows | COFF commonly appears in object files; PE in executables and DLLs |
| **Mach-O** | macOS and systems in the Apple ecosystem | Format for object files, executables, and dynamic libraries, with its own load structures |

All these formats have mechanisms to represent code, data, and metadata for tools, yet **do not share a common byte layout or set of loading rules**. An OS having tools to inspect another format does not mean its kernel can directly execute that format.

## 8. Dependency Relationships Between Object Files, Executables, and Libraries

Consider a hypothetical program `report_gen` needing file processing and report export functionality:

```text
Source code:
  main        handles application lifecycle
  transform   transforms data
  output      creates output file

Compiled artifacts:
  main.o
  transform.o
  output.o

Linked output:
  report_gen           (native executable)
      ├── code segments from main.o, transform.o, output.o
      └── dynamically depends on libcompress

At runtime:
  loader locates compatible libcompress
  app starts, reads input, processes, calls library, writes result
```

Three scenarios show failures at different stages:

**Scenario A — Missing object at link time:** code in `main.o` calls `transform_data`, but the linker is not given `transform.o` or any library defining the corresponding function. The build may halt before creating an executable.

**Scenario B — Missing shared library at launch:** building on the dev machine succeeds because `libcompress` is present. Copying only `report_gen` to a target machine without a compatible library causes the loader to report a missing library before the process reaches main logic.

**Scenario C — Wrong library version:** the target machine has a `libcompress` of the right name, but it lacks a symbol required by the executable or changed its ABI. The program may fail at load time, symbol resolution time, or when calling the feature, depending on the mechanism.

From this example, remember:

```text
Missing required object/definition    → typically a LINK issue
Missing required library at launch    → typically a LOAD issue
Mismatched interface/ABI or bad op    → can be a LOAD/RUN issue
```

## 9. Operational Perspective: Packaging, Deployment, and Updates

### 9.1. Simply Copying the Executable Does Not Always Work

To move an application to another machine, one must know:

1. Which **OS/CPU/ABI** was the executable built for?
2. Which **shared libraries** and versions must be present at launch?
3. By which **names/paths** are they located?
4. Which **configuration files, data, permissions, devices, and services** are required?
5. Does the application **load plugins or additional libraries while running**?

A deployment package may contain the executable, private libraries, configuration, and static resources. Another approach is using an OS package manager; or packaging the user environment in a container image. Every approach must clearly identify dependencies **inside the package** versus **provided by the environment**.

### 9.2. Containers and VMs Do Not Eliminate Compatibility Requirements

In a VM, the application uses the **guest OS** along with libraries/runtimes installed inside the guest. Placing an executable inside a VM does not automatically make it compatible with every CPU or guest OS.

In a container, an image can bundle the executable and user-space libraries, yet the process still relies on the **host environment's kernel running the container**. Under the standard model, an image does not supply a separate new kernel per container. Thus, a program with all the right shared libraries that uses a system call unsupported by the actual kernel can still fail.

**Static linking also does not guarantee running everywhere.** It can eliminate certain dynamic library dependencies, yet the program still depends on CPU architecture, OS/kernel contracts, permissions, configuration, and required system features.

### 9.3. Updating Shared Libraries and Backward Compatibility

A shared library can be updated without rebuilding every program using it **if** the required contracts remain compatible and deployment procedures are sound. Risks typically arise when:

- Removing or renaming a previously exported symbol.
- Changing calling conventions or structure layouts used by older programs.
- Changing behavior that programs rely on.
- Changing underlying libraries, paths, identity, or version-selection rules.

Many platforms provide library versioning or versioned naming schemes to manage dependencies. However, **version numbers do not replace checking actual ABI and behavioral compatibility**.

A safe deployment process should test programs against the intended library version, verify dynamic dependencies, and support rollback plans when an update causes failures.

## 10. Classifying Errors by Stage

| Stage | Typical Symptoms | What to Inspect |
|---|---|---|
| **Compile/assemble** | Syntax errors, type errors, tool config issues; object not created | Inputs, compiler flags, declared headers/libraries, tool versions |
| **Link** | Undefined symbol, duplicate definition, missing object/library, invalid object format | Object list, link order/rules if applicable, exported symbols, architecture and format |
| **Executable load** | File exists yet won't run; wrong format/architecture, missing loader or permissions | File type, CPU, permissions, interpreter/loader, OS configuration |
| **Dynamic library load** | Missing library, missing symbol, version conflict, or indirect dependency fails to load | Search paths, dependency list, ABI, versions, permissions of each library |
| **Execution** | Hang, crash, wrong result, memory error, I/O error, or newly invoked plugin fails | Application runtime, call path, resources, data, OS limits, and dynamic-loading API |
| **Termination** | Unflushed data, unreleased resources, inconsistent state | Close/flush routines, error handling, transactions, and persistence policy |

A subtle detail: a "file not found" message does not always mean **the main executable file** does not exist. In some systems, the cause may be a missing declared interpreter/loader or a required dependency. Therefore, inspect **the entire loading path**.

### 10.1. Checklist for a "Won't Run" Error

When receiving a binary from another environment, ask sequentially:

1. **What kind of file is this?** Object, executable, shared library, script, or data package?
2. **Which format and architecture?** ELF/PE/Mach-O or other; do CPU and execution mode match?
3. **Are launch permissions and environment sufficient?** Execute permission, path, loader, interpreter, and OS policies?
4. **Which libraries does the file require?** Are direct and indirect libraries present with matching format and version/ABI?
5. **When does it fail?** At link time, load time, first call to an API/plugin, or after processing data?
6. **What do logs and debug info show?** Error codes, symbols, call stack if available, environment variables, selected library paths?

Tools for inspecting headers, symbol tables, dependencies, or debug info **differ by platform**. Checking file type and dependency lists is usually far more useful than repeatedly re-running an app without knowing which step failed.

### 10.2. Using Symbol Tables and Metadata to Ask the Right Questions

When inspecting output from object/executable analysis tools, look for:

- **Defined symbols:** what does the artifact provide?
- **Undefined symbols:** what code is the artifact expecting from other inputs or the dynamic loader?
- **Library dependencies:** which libraries does the file demand at runtime?
- **Architecture and format:** were the inputs built for the same target environment?
- **Debug information:** is enough present to attribute an error to a relevant code unit or address?

Not every artifact retains full symbol names for debugging. *Stripping* can remove much metadata unnecessary for running; not seeing function names in a tool does not mean the program lacks corresponding machine code.

## 11. Safety When Loading Code and Libraries

Loading a library of unknown origin can cause the program to execute **that library's code with the privileges granted to the process**. The risk is not only incompatibility, but also loading the wrong file, using a replaced file, or receiving an untrusted build.

Operational principles:

- Verify **artifact provenance** and integrity/signature checks when provided by the environment.
- Control **library search paths** to avoid accidentally prioritizing a same-named file from an untrusted location.
- Manage versions and both **direct and transitive dependencies**; a single library name does not reveal the entire chain of code that will be loaded.
- Grant only **necessary privileges** to the application process. A loaded library does not inherently have a privilege domain separate from the application.
- Test library and plugin updates in a representative environment before production rollout.

One should not confuse "dynamically loaded library" with "code running in a sandbox." Security boundaries depend on processes, the operating system, isolation mechanisms, and actual permission configurations; **dynamic linking by itself does not create a separate security boundary**.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Successfully compiling one file means having a complete program." | It may only have produced an object containing references needing linking; many steps remain before launch. |
| "An object file is just an executable with a different extension." | Objects carry metadata and references for the linker, lacking a standalone launch contract. |
| "Linker and loader are the same thing." | A linker combines and resolves relationships among artifacts; a loader prepares code and dependencies for execution in a running environment. |
| "Shared library means all processes share one heap." | Code pages/artifacts may be shared; data and heap generally still belong to separate process spaces. |
| "Having the shared library on disk is enough." | Architecture, format, search path, version, ABI, and dependency chains must also match. |
| "Static libraries always make files huge and dynamic libraries always save memory." | Actual size and efficiency depend on the linker, code used, memory mapping, and runtime behavior. |
| "Renaming `.o` to `.exe` will make it run." | Operating systems rely on structure, format, and launch contracts, not merely filename extensions. |
| "Building an executable means it runs on every OS." | It must match OS, format, CPU, ABI, permissions, and runtime dependencies. |
| "Static linking means no runtime is needed." | The program still has execution mechanisms, memory management, kernel interaction, and error handling; only library dependency form differs. |
| "Updating a DLL/`.so` never requires rebuilding the application." | That holds only when compatibility contracts are preserved per platform mechanisms. |

## 13. Worked Case Studies

### Case 1: Object Has Definition Yet Linker Still Reports Missing Symbol

A project builds `main.o` and `math.o`. `math.o` contains a function `main.o` needs, but the linking step receives only `main.o`.

**Question:** Which stage does this error belong to, and what needs fixing?

**Answer:** This is a **linking** error. Check the linker's input list and add the object or library providing the symbol, then verify format/architecture and appropriate symbol export rules.

### Case 2: Runs on Development Machine, Fails on Deployment Machine

An executable dynamically depends on a data-conversion library. The dev machine has a compatible version; the deployment machine lacks the library file in locations searched by the loader.

**Question:** Will recompiling all application code automatically solve the problem?

**Answer:** Not necessarily, and it is usually **off target**. First ensure the compatible library is deployed and discoverable per platform mechanisms, or adjust packaging/linking strategy appropriately.

### Case 3: Plugin Loads Successfully Yet Function Call Fails

An application explicitly loads a plugin. Filename and architecture are right, yet the plugin version does not export the symbol the application requests.

**Question:** Missing file, wrong API, or wrong ABI?

**Answer:** The file was found and loaded; the immediate issue lies in the **plugin's symbol/interface contract**. Compare supported interfaces and versions; inspect ABI details if the symbol exists yet calls remain incompatible.

### Case 4: Two Processes Load the Same Library

Two programs on one machine load the same dynamic library, each maintaining its own counter updated when calling a library function.

**Question:** Does the count in Program A automatically appear in Program B?

**Answer:** **Normally no.** Even though some code pages may be shared, the two processes have separate address spaces and state. Sharing data requires an explicitly designed IPC or shared-memory mechanism.

### Case 5: Container Image Has All Libraries Yet Executable Fails to Run

An image provides all user-space libraries the application needs, yet the executable was built for a different CPU architecture than the container's host platform.

**Question:** Will merely adding another shared library make it run?

**Answer:** That does not solve **CPU architecture differences**. One must produce a build matching the target platform or use a supported emulation/translation mechanism, while also checking OS/kernel and ABI compatibility.

## 14. Summary

The three key artifacts answer three different questions:

- **Object file:** *Which code/data unit has been generated to feed into the linking step, and what references still need resolution?*
- **Executable:** *Which artifact provides the structure and entry point for the environment to launch a program?*
- **Shared library:** *Which functionality is kept in a separate artifact to be loaded and used dynamically when programs need it?*

The three infrastructure components also have distinct responsibilities: the **compiler** produces code/objects, the **linker** connects pieces into an appropriate artifact, and the **loader and runtime mechanisms** turn those artifacts into actual activity in a running environment. When an application malfunctions, accurate diagnosis starts by pinning the failure to **compiling**, **linking**, **loading**, or **executing**, and then checking format, CPU architecture, ABI, library dependencies, and OS configuration accordingly.

The core lesson of **RUNTIME_FUNDAMENTALS** is understanding that code stored on disk, artifacts produced by the build process, and a live process in memory **are not the same thing**. They connect through concrete contracts of build tools, the operating system, loaders, and application runtimes, regardless of which language the program was written in.
