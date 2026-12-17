# The Role of the Loader and Linker in the Execution Chain

A program may already be compiled into machine code and still not be ready to run. The required pieces of code may reside in different files; references between functions and data need to be connected properly; the program must be placed into an appropriate address space; dependent libraries must be located; and addresses that require adjustment must be processed. The **linker** and the **loader** handle different parts of that chain.

This lesson belongs to the **Loading and Linking** chapter of **RUNTIME_FUNDAMENTALS**: studying the runtime of programs and software in general, independent of any specific programming language. We examine the artifact creation phase, pre-execution preparation, and loading components at run time. Specific mechanisms vary by operating system, binary format, architecture, and execution environment model.

## Learning Objectives

After this lesson, learners can:

1. Distinguish the roles of the static linker, loader, and dynamic linker.
2. Explain why code and data files need to be laid out, have references resolved, and undergo relocation.
3. Describe the chain from object files to a loaded program image that begins execution.
4. Distinguish static linking, dynamic linking, on-demand loading, and lazy binding.
5. Identify the responsibilities of the operating system, host, runtime, loader, and build tools.
6. Diagnose errors by the exact stage: code generation, linking, loading, dynamic linking, initialization, or runtime processing.

## 1. Why Are Loading and Linking Needed?

A program is usually not created as a single block of code. Code may be split into multiple units; each unit references functions or data defined in other units. Besides project-authored code, a program may use platform libraries or shared components.

For example, a file-processing application may depend on:

- A module containing logic for reading and validating data.
- A shared library for handling formats.
- System libraries for opening files, allocating memory, or writing logs.
- A runtime or host mechanism for initialization and lifecycle management.
- Additional components loaded only when a specific feature is invoked.

If these references are unresolved, the program may contain locations whose final target addresses are unknown. If the code and data regions are not placed into memory, the CPU does not yet have an appropriate state to execute them.

**Linking** resolves relationships between code and data units, either at build time or at run time. **Loading** prepares a program image or module in an execution environment so that it can be used. The two tasks are closely related, but not synonymous.

### 1.1. General Chain

```mermaid
flowchart TD
    A["Source code / program description"] --> B["Compilation or code generation"]
    B --> C["Object files / modules"]
    C --> D["Static linker"]
    D --> E["Executable or library artifact"]
    E --> F["Environment loader"]
    F --> G["Map code and data into execution context"]
    G --> H["Dynamic linker if needed"]
    H --> I["Initialize runtime and components"]
    I --> J["Transfer control to program logic"]
    J --> K["Execute and possibly load more components"]
```

The diagram is a reference model for programs with a code generation and loading phase. Some environments change the order, merge roles, or omit certain steps. For example, firmware may place an image at a fixed address; a virtual machine may load bytecode modules; an application may load plugins lazily while running.

### 1.2. Terms to Keep Distinct

| Term | Primary Role | Typical Timing |
| --- | --- | --- |
| **Compiler / code generator** | Converts program representation into object code, machine code, or intermediate code. | Build phase or at run time with JIT. |
| **Object file / input module** | Contains code, data, and information needed for further linking or loading. | After code generation, before creating the final image. |
| **Static linker** | Combines input units, resolves symbols, and produces a linked image. | Usually during the build phase. |
| **Loader** | Brings a program/module image into the execution environment and sets up the necessary context. | At launch or when loading a module. |
| **Dynamic linker** | Loads shared libraries, resolves dynamic references, and applies required adjustments. | At launch or during run time. |
| **Runtime / host** | Provides services and manages execution state according to the platform model. | Before and during run time. |

A system may integrate the loader and dynamic linker within the same component. Tool names may also vary. What matters is distinguishing **the work performed**, rather than relying solely on process or file names.

## 2. What Does the Static Linker Do?

A *static linker* typically takes input object files and libraries and combines them into an executable file or another library. It processes references that can be determined at link time, arranges code/data regions, and generates information for the loading environment to use.

### 2.1. Object Files and Unresolved References

An object file may contain:

- Bytes of machine code and data.
- A *symbol table* describing named functions, variables, or entities.
- *Relocation records* indicating locations that need adjustment.
- Information about architecture, format, and linking attributes.
- Additional metadata for debugging or tooling.

Suppose module A calls the function `parse_record`, while the function definition resides in module B. When generating code for A, the tool might not yet know the final address of that function. It records a reference and metadata so that the linker can find the appropriate definition later.

```text
Module A                         Module B
+----------------------+         +----------------------+
| function process()   |         | function parse_record()|
|   calls parse_record | ------> |   definition body    |
| unresolved reference |         | provided symbol      |
+----------------------+         +----------------------+
             \                       /
              \                     /
               v                   v
                      Linker
                        |
                        v
          Linked image with references
          resolved according to rules
```

The example above only illustrates the relationship between two modules. In practice, a symbol may be provided by multiple libraries; the linker must apply scoping, precedence, versioning, and compatibility rules.

### 2.2. Symbols and Symbol Resolution

A **symbol** is a name or identifier representing an entity such as a function, variable, data item, or location in an image. A symbol may have attributes such as:

- Name or identifier.
- Entity type, such as a function or data object.
- Linkage scope: local, public, or according to a specific convention.
- Defining module or referencing module.
- Relative value/location and size if applicable.
- Version information or platform attributes when supported by the format.

When resolving a reference, the linker searches for an appropriate definition according to system rules. If no valid definition exists, linking may fail. If multiple incompatible or conflicting definitions exist, the outcome depends on tool and format rules.

**A function name in source code is not an address the CPU uses directly.** During the linking phase, the name may be mapped to an address or another reference mechanism. During execution, the CPU operates on instructions and address state, rather than looking up function names like a human reading source code.

### 2.3. Relocation

**Relocation** is the process of adjusting address references once the final location of code or data has been determined.

For example, an instruction in module A needs to call a function in module B. If B's address is only known after modules are laid out, the linker updates the corresponding reference field. With dynamic linking, some adjustments may be left for the dynamic linker at load time or run time.

Illustrative arithmetic model:

```text
Base address of target module: 0x500000
Offset of target function:     0x001240
Hypothetical target address:   0x501240
```

The values above merely illustrate the calculation. The actual formula depends on the relocation type, ISA, format, reference kind (absolute or relative), and addressing rules. Not every relocation record is simply adding a base address.

### 2.4. Creating the Executable Image

After combining inputs and resolving resolvable references, the linker can produce:

- An executable file with an entry point and loading metadata.
- A static library to be combined into another image.
- A shared library with a symbol table and dynamic linking information.
- A relocatable image or position-independent image depending on platform characteristics.

The linker may also eliminate unreferenced code, arrange sections, optimize, or apply symbol export/hiding rules. These choices affect size, compatibility, and how other components use the image.

## 3. What Does the Loader Do?

A **loader** prepares an accepted artifact so that it can execute in the target environment. On an operating system, this may include creating a process, setting up an address space, and mapping the required regions. In an embedded system, firmware may copy or map the image into a designated memory location. In a virtual machine, a loader may parse a module and prepare data structures needed by the VM.

### 3.1. Typical Responsibilities

Depending on the platform, a loader may:

1. Receive the artifact and identify its format/version.
2. Check architecture, permissions, policies, and structural limits.
3. Identify code regions, data regions, uninitialized regions, and their attributes.
4. Allocate or map regions into the appropriate address space.
5. Set read/write/execute permissions for each region.
6. Prepare the stack, arguments, environment variables, and initial state according to ABI or host conventions.
7. Pass information to the dynamic linker if shared dependencies exist.
8. Set the entry point or invoke subsequent initialization mechanisms.

Not every loader performs all of these tasks. In a system with a kernel, part of the work may reside in the kernel and part in a user-space dynamic linker. In a bare-metal environment, the bootloader and startup code may carry out multiple tasks together.

### 3.2. Memory Mapping

An executable file is usually not placed into memory as an undifferentiated sequence of bytes. Regions can have different roles and permissions:

| Region | Typical Content | Usually Required Permissions |
| --- | --- | --- |
| Code (*text/code*) | Machine instructions. | Read and execute; typically does not need write at run time. |
| Initialized data | Global variables or data with initial values. | Read/write depending on content. |
| Uninitialized data | Region needing allocation and initialization by convention. | Usually read/write. |
| Stack | Thread arguments, local variables, function call state. | Read/write; execute permission depends on policy. |
| Heap | Dynamically allocated region while the program runs. | Read/write; execute permission is typically restricted. |
| Library regions | Code and data of shared components. | Per attributes of each region. |

These regions are a conceptual model. A platform may arrange them differently, split them into multiple segments, or use *demand paging*. Mapping a region does not mean all data pages are read from storage into physical RAM immediately.

### 3.3. File Addresses, Virtual Addresses, and Physical Addresses

The loader must interpret addresses according to the format's rules:

- **File offset:** byte position within the file.
- **RVA or relative offset:** position relative to the image base or a region per the format.
- **Virtual address:** address within the address space of a process/context.
- **Physical address:** location in physical memory, typically managed through an address translation mechanism.

These address types are not interchangeable. Mapping tables specify which bytes in the file are placed into which address range. When an image is loaded at a different base, relocation or position-independent code may be required.

### 3.4. Access Permissions and Artifact Validation

The loader must not blindly trust every metadata field. It must validate sizes, offsets, referenced regions, alignment, and permissions so they do not exceed bounds or create invalid mappings. Policies such as NX/DEP or W^X help separate data from executable code when supported by the platform.

A file having a valid signature marker is not enough to prove its structure is valid or trustworthy. Verifying signatures, provenance, and execution policy is the responsibility of a trust system when implemented; merely having a signature metadata field does not mean the signature has been verified.

## 4. Dynamic Linker and Shared Libraries

When a program uses shared libraries, some references may remain unresolved during static linking. The **dynamic linker** or an equivalent component continues the work at load time or run time.

### 4.1. Dynamic Linking Flow

```mermaid
flowchart TD
    A["Loader prepares main image"] --> B["Identify shared dependencies"]
    B --> C{"Compatible component found?"}
    C -->|No| X["Load / link error"]
    C -->|Yes| D["Load or map library"]
    D --> E["Resolve symbols and versions"]
    E --> F["Apply required relocations"]
    F --> G["Initialize modules per rules"]
    G --> H["Transfer to application startup code"]
    X --> Z["Launch incomplete"]
```

The exact order depends on the platform. Some systems launch a dynamic linker as a separate executable image to prepare libraries before transferring to the program. Other systems integrate that work into the loader or host.

### 4.2. Dependency Search

The dynamic linker needs to locate referenced components. Search rules may consider:

- Paths or identifiers recorded in the artifact.
- System directories or configured installation locations.
- Application/host path lists.
- Library version and architecture.
- Isolation, sandbox, or deployment environment policies.
- Platform-specific search rules.

A dependency with the same name but the wrong architecture, ABI, or version may be incompatible. Finding a file does not mean it has been successfully loaded.

The dynamic search path is also part of the security surface. If someone else can place a forged library into a prioritized location, the application may load the wrong component. Deployment systems should manage paths, write permissions, and library provenance under trust policies.

### 4.3. Symbol and Version Resolution

When an image references a symbol provided by a library, the dynamic linker locates a definition according to platform rules. Some systems support symbol versioning so multiple interface versions can coexist. If a library has the right name but does not provide the required symbol/version, linking may fail.

Reference forms may include:

- References to functions called from code.
- References to shared data.
- Import tables or intermediate jump tables.
- References to thread-local storage (TLS) or specialized structures.

One must not assume all references are resolved in the same way; the ABI and format specify these details.

### 4.4. *Lazy Binding*

Some environments can defer resolving certain function references until the first time they are used. The first call may pass through an intermediate mechanism to look up the target address and then save the result for subsequent calls.

A benefit can be avoiding immediate resolution for functions that are never called. Conversely, a missing-symbol error might only appear when the corresponding code path is executed, rather than at launch. Not all platforms use lazy binding, and it may be disabled or altered by security configurations.

### 4.5. *On-Demand Loading*

On-demand loading is a broader concept than lazy binding. An application may only load a plugin or library when a user activates a feature. Such loading can entail code mapping, symbol resolution, module initialization, and callback registration.

Therefore, distinguish:

- **Lazy binding:** deferring resolution of certain references already belonging to an image/library.
- **Dynamic loading:** loading additional modules during run time on request.
- **Demand paging:** bringing memory pages into RAM when accessed.

These three mechanisms can coexist, yet solve different problems.

## 5. Static Linking and Dynamic Linking

Static and dynamic linking are two choices regarding when and how dependencies are distributed. They are not synonymous with having or not having a loader.

| Criterion | Static Linking | Dynamic Linking |
| --- | --- | --- |
| Dependent components | Required code is typically included in the image at build time. | Part of dependencies are referenced for the environment to locate and load separately. |
| Resolution timing | Primarily during build linking. | Partially at load time or run time. |
| Deployment file | May be larger due to containing combined library code. | May be smaller; requires compatible shared libraries. |
| Library updates | Usually requires rebuilding the image containing statically linked code. | Shared libraries can be updated per compatibility and deployment policies. |
| Memory reuse | Each image may contain a copy of the library code. | Multiple processes can share library code pages if supported by the system. |
| Compatibility risk | Artifact contains linked code version, though still depends on platform/ABI. | Must find the right library, symbols, version, and ABI at load time. |
| Common errors | Missing definition at link time, wrong architecture or configuration. | Missing library, wrong version, missing symbol, relocation error, or loading wrong component. |

**Static linking does not eliminate loading.** A statically linked executable image still must be placed into memory, with its stack and initial state set up. **Dynamic linking also does not mean there is no static linker:** application code may still be linked from object files, while certain libraries are resolved at run time.

## 6. Timeline: Build Time, Link Time, Load Time, and Run Time

A common confusion is calling all code-related work "at run time." Let us separate by timing:

| Phase | Activity | Typically Involved Components |
| --- | --- | --- |
| **Build/compile time** | Produces object files or intermediate code; emits references and metadata. | Compiler, assembler, code generator, packaging tools. |
| **Static link time** | Combines object files, resolves known symbols, creates image and load tables. | Static linker. |
| **Load time** | Validates image, maps regions, sets up context and required dependencies. | OS loader, firmware, host, dynamic linker. |
| **Startup time** | Runs startup code and initializes runtime/components. | Startup code, runtime, application, libraries. |
| **Run time** | Performs work; may load modules or link more when needed. | Application, runtime, host, dynamic loader. |

Boundaries are not always absolute. JIT can generate machine code at run time; plugins can be loaded after startup; a dynamic linker can resolve some references lazily. Therefore, when saying "link time," clarify whether it refers to static linking before deployment or dynamic linking at load/run time.

## 7. Execution Chain from the Perspective of Participating Parties

No single component controls the entire process. The following table separates responsibilities by task.

| Component | Typically Handled Work | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| Compilation/code-gen tools | Produces input code and metadata suitable for the target. | Does not guarantee deployment libraries always exist. |
| Static linker | Combines modules, resolves static references, creates image. | Does not itself create processes or allocate runtime address space. |
| OS/host/firmware loader | Checks and prepares the image in the environment, sets up context. | Does not fix program logic bugs or guarantee all business dependencies work. |
| Dynamic linker | Loads shared libraries, resolves dynamic references and relocations. | Does not guarantee library interfaces are semantically compatible. |
| Supporting runtime | Sets up and provides management mechanisms at run time. | Does not replace the loader or OS responsibilities across all platforms. |
| Application | Initializes and executes business logic. | Does not strictly control permissions, resources, or when the system grants CPU. |
| Deployment/orchestration system | Provides configuration, versions, permissions, and environment. | Does not guarantee the application honors contracts without checks/observability. |

One component may hold multiple roles. For example, firmware in a small system may load an image, resolve some references, and transfer control. In common operating systems, the kernel loader and dynamic linker are often separated along privilege and responsibility boundaries.

### 7.1. Illustrative Sequence Diagram

```mermaid
sequenceDiagram
    participant B as Build tools
    participant S as Static linker
    participant O as OS / host
    participant L as Loader / dynamic linker
    participant R as Supporting runtime
    participant A as Application
    B->>S: Object files and input libraries
    S->>S: Resolve static symbols, relocations
    S-->>B: Executable / library image
    B-->>O: Deploy artifact
    O->>L: Request image load
    L->>L: Validate, map, and find dependencies
    L->>L: Resolve dynamic references if needed
    L->>R: Transfer to startup code
    R->>A: Initialize and invoke application logic
    A-->>O: Status or results per interface
```

This is a logical diagram; it does not imply that the application sends results directly to the kernel or that every system has those exact separate processes. It shows how work is divided across the build phase, loading environment, and execution components.

## 8. Execution Models That Do Not Always Use Native Linkers/Loaders

Loading and linking concepts are broader than a single native file format. However, names and loaded objects differ.

### 8.1. Virtual Machine or Bytecode Modules

A host or virtual machine may load an intermediate code module, verify structure/types, resolve imports, allocate memory or function tables, and then execute. The VM may interpret or compile the module into machine code. The loader in this case does not necessarily map a native file directly into CPU address space.

### 8.2. Architecture Emulation

An emulation environment may load a file built for a different architecture, decode instructions, and simulate guest CPU state. In that case, the physical CPU executes the emulator's code; the emulator interprets or translates guest machine code. One must not deduce that a guest image executes directly merely because it has an executable format.

### 8.3. Firmware and Bare-Metal

In a system without a multitasking operating system, a bootloader may read an image from a device, verify and copy it into a fixed memory region, set up the stack or vectors, and jump to the start point. Some images are linked at fixed addresses and thus do not need a dynamic linker. Yet conditions on placement, memory maps, and device initialization remain part of the loading contract.

### 8.4. Containers

Containers typically isolate processes sharing a host kernel. A container manager specifies the command, arguments, environment variables, and configuration; the operating system then handles the executable through its loader mechanism. A container does not automatically replace a binary loader, nor does it necessarily interpret the application's machine code.

## 9. End-to-End Example: Linking and Loading an Application

Suppose an application `reporter` uses two components: `formatlib` for formatting and a system library for writing files. Application code is split into two object files. Let us trace the steps:

### 9.1. Creation and Linking Phase

1. Tooling generates code for `reporter_main` and `reporter_format`.
2. The main object file contains a reference to a formatting function.
3. The static linker combines the two application object files, resolving internal references.
4. If `formatlib` is dynamically linked, the final image retains dependency information and necessary references.
5. The image is packaged according to the target environment's format and ABI.

If `reporter_format` does not provide the referenced function or the symbol is hidden out of scope, an error may appear during static linking. If a dynamic dependency is missing, the error may only appear at load time.

### 9.2. Loading and Initialization Phase

1. A user or orchestrator requests running `reporter`.
2. The loader validates format, architecture, permissions, and image structure.
3. Code/data regions are mapped; the dynamic linker searches for `formatlib`.
4. The dynamic linker checks architecture/ABI and resolves references.
5. Startup code and runtime set up initial state.
6. The application begins processing files.

### 9.3. Error Variants

| Change | Likely Failure Phase | Responsibilities to Check |
| --- | --- | --- |
| Object file references a function undefined in link inputs. | Static link time. | Modules, symbol tables, scope, and linker configuration. |
| Main image is valid but dynamic library is not deployed. | Load/dynamic link time. | Dependency list and search environment. |
| Library has the right name but wrong ABI or missing versioned symbol. | Dynamic link time. | Version, architecture, ABI, and symbol version. |
| Address needs relocation but image or loader fails rules. | Link/load time. | Relocation type, image base, and metadata. |
| Loaded successfully but fails to open input file. | Run time, after the application receives control. | Access permissions and I/O handling logic. |

The table helps separate **image creation errors**, **loading errors**, and **business logic errors**. Error messages may be emitted by tools, loaders, dynamic linkers, or the application; identifying the source is essential for choosing proper evidence.

## 10. Diagnosing Issues by Phase

When a program does not run, do not start by assuming "the source code has a bug." Identify the earliest phase where the execution chain cannot proceed.

| Symptom | Possible Cause | Evidence to Inspect |
| --- | --- | --- |
| Cannot produce executable file | Compilation error or tool misconfiguration. | Compiler/code generator output. |
| Undefined/unresolved symbol error during build | Missing definition or misconfigured link options. | List of object files/libraries, symbol tables, linker options. |
| File rejected for launch | Wrong format, architecture, permissions, or policy. | Header/metadata, errors from OS or host. |
| Shared library not found | Missing dependency or unsuitable search path. | Dependency metadata and environment configuration. |
| Library found but missing symbol | Wrong version or incompatible interface. | Symbol table, symbol version, ABI. |
| Relocation error or invalid address | Reference cannot be adjusted or invalid image layout. | Relocation records, base addresses, image attributes. |
| Error in startup code | Runtime, TLS, constructor, or configuration initialization failed. | Startup events and stack trace if available. |
| Error after application is already running | Business logic, data, permissions, or runtime dependencies. | Logs, traces, job state, and input data. |

### 10.1. Diagnostic Flow

```mermaid
flowchart TD
    A["Program does not run as expected"] --> B{"Executable image produced?"}
    B -->|No| C["Check compiler and static linker"]
    B -->|Yes| D{"Loader accepts and maps image?"}
    D -->|No| E["Check format, ISA, permissions, metadata"]
    D -->|Yes| F{"Dynamic dependencies resolved?"}
    F -->|No| G["Check libraries, symbols, versions, relocations"]
    F -->|Yes| H{"Runtime initialization succeeded?"}
    H -->|No| I["Check startup and module initialization"]
    H -->|Yes| J["Check application behavior and runtime dependencies"]
```

Not every system provides logs at every step. You may need to combine tool messages, system error codes, artifact metadata, traces, and process observation. Absence of application logs does not prove the application ran and then failed; it may never have received control.

### 10.2. Questions to Answer Before Making Changes

- Did the error appear at build time, deployment, launch, or after processing began?
- Is the artifact an executable, shared library, plugin, bytecode module, or firmware image?
- Do architecture, ABI, format, and dependency versions match?
- Which symbol is unresolved? At which stage is that reference resolved?
- Has the loader mapped the image and set permissions?
- Is the dynamic linker finding the right library and right version?
- Can it be reproduced with a minimal image and a deterministic environment?

Avoid randomly modifying library paths or copying arbitrary libraries into system directories. You must identify which component is required, a trusted source, and compatibility rules before changing the environment.

## 11. Security and Reliability Issues

Loaders and linkers sit at the boundary between artifacts and the execution environment, so flaws here can affect the entire process.

### 11.1. Validating Untrusted Metadata

Files can contain invalid sizes, offsets, entry counts, and references. Loading tools must check bounds, integer overflows, alignment, and relationships between tables. Never access regions past the file size simply because metadata declares it.

### 11.2. Managing Library Paths

If untrusted parties can write to prioritized search directories, a program may load a forged library. Deployment environments should control write permissions, provenance, and search configurations. For sensitive applications, library loading policies may need to restrict paths or authenticate components.

### 11.3. Memory Permissions

Separating code and data regions with appropriate permissions helps mitigate certain exploit classes. Code regions typically only need read/execute; data typically needs read/write without execute. Some runtimes generate code dynamically; in such cases granting permissions must comply with platform security mechanisms.

### 11.4. Versioning and Reproducibility

A dynamically linked image may behave differently if the environment finds a different library version. For repeatable deployments, manage versions, supply sources, ABI, and search configurations. Merely noting a library name in documentation is usually insufficient to specify an environment accurately.

## 12. Decision Matrix: Which Component Handles What?

| Task | Static linker | Loader | Dynamic linker | Runtime/host |
| --- | --- | --- | --- | --- |
| Combine object files | Primary | No | No | May orchestrate tools |
| Resolve references between object files at build time | Primary | No | No | No |
| Produce executable image and link metadata | Primary | No | No | No |
| Validate image at launch | Uncommon | Primary or coordinated | May validate libraries | Host may pre-validate |
| Map code/data regions into context | No | Primary | May request/coordinate library mapping | May provide API or manage modules |
| Load shared libraries | Uncommon | May coordinate | Primary in many systems | Host may manage plugins |
| Resolve dynamic symbols | No | No or integrated | Primary | VM/host has own rules |
| Set up initial state | No | Primary or coordinated | May prepare partially | Runtime/host completes its part |
| Allocate objects and manage runtime tasks | No | No | Not primary role | Runtime/application |
| Load plugins while application is running | No | May provide mechanism | May participate | Application/host decides when |

The table describes typical responsibilities; on a specific platform, multiple roles may be integrated or divided differently. When analyzing a real system, identify **the component performing the action** rather than deducing a mandatory architecture from this table.

## 13. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "The linker and the loader are the same tool." | They may be integrated, but their jobs differ: linking connects references; loading prepares the image in the environment. |
| "Once linked, no loader is needed." | A linked image still must be loaded, mapped, and have its context set up before execution. |
| "The loader always resolves all symbols." | Some references are already handled by the static linker; the dynamic linker resolves the rest according to rules. |
| "Dynamic linking means all libraries are loaded immediately at launch." | There may be lazy binding or on-demand dynamic loading. |
| "Having a library with the same name means compatibility." | Architecture, ABI, version, symbols, and platform rules must match. |
| "Relocation is always adding the base address." | The formula depends on relocation type and ISA. |
| "Static linking makes a program completely standalone." | It still requires an environment, loader or startup mechanism, permissions, and system services. |
| "The CPU reads the symbol table to find functions." | Linking/loading tools process symbols; the CPU executes instructions at established addresses. |
| "Successful loading means the application is ready." | Startup code and runtime/application initialization may still be incomplete. |
| "A missing library error is a logic bug in the main function." | It usually occurs before that logic receives control. |

## 14. Self-Check Exercises

### Exercise 1. Distinguishing Static Linker and Loader

A team produced an executable file, but the system reports it cannot be loaded due to the wrong architecture.

- Which part of the work did the linker complete?
- Why does producing a file not guarantee it can run?
- Which component must check architecture compatibility?

**Hint:** the static linker can build an image based on the chosen target, while the loader/execution environment checks executability on the target platform. Cross-check ISA, format, and compatibility conditions.

### Exercise 2. Missing Symbol

An application launches but reports a missing symbol in a shared library.

- At which phase can this error appear?
- How should name, version, and ABI be checked?
- If the reference uses lazy binding, how might the timing of seeing the error change?

**Hint:** the error typically relates to dynamic linking. Depending on the mechanism, it may appear at launch or the first time the code path calling the symbol is executed.

### Exercise 3. Addresses Requiring Relocation

An image is built so it can be loaded at multiple base addresses. Explain why relocation or position-independent code is needed, and what can happen if relocation metadata is wrong.

**Hint:** address references in code/data must match actual locations. Wrong metadata can cause references to point incorrectly, launch failures, or subsequent access errors.

### Exercise 4. Late-Loaded Plugin

An application runs normally until a user enables the report export feature; at that point a plugin is loaded and a missing-library error occurs.

- Why did the error not appear when the application launched?
- Who decides when the plugin is loaded?
- Which events should be observed?

**Hint:** the application/host may only invoke dynamic loading when the feature is used. Monitor load requests, plugin name, dependencies, symbol resolution results, and initialization.

### Exercise 5. Isolating the Error Source

An application loaded successfully, but opening a data file is denied due to permissions.

- Do the loader and linker necessarily have a bug?
- Which phase is this error in?
- Which components need to handle and report it?

**Hint:** if the image and dependencies loaded successfully, the error belongs to runtime operations. The application must handle I/O errors per contract; the OS enforces permission checks.

## Takeaways

- The **linker** combines code/data units and resolves references; the **loader** prepares a program image in the execution environment.
- The **static linker** typically works at build time; the **dynamic linker** resolves shared dependencies at load time or run time.
- A **symbol** is an identifier for a function/data; **relocation** adjusts references according to actual placement and architecture rules.
- The loader may validate artifacts, map memory regions, set permissions, stack, arguments, and entry point; exact responsibilities depend on the platform.
- **Static linking does not eliminate the loader**; **dynamic linking does not mean every reference is resolved immediately**.
- When diagnosing, determine whether the error belongs to code generation, static linking, loading, dynamic linking, initialization, or runtime processing.
- These concepts belong to **the runtime of programs and software in general**, not tied exclusively to one programming language.
