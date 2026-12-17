# Program Entry Points and Loader Information

When a user launches an application, the system must answer two different questions: **what code gets prepared to run?** and **where does execution begin?** A file containing only machine-code bytes is not enough to resolve both questions. The loader needs to know which format the file uses, which parts must be mapped into memory, what the program depends on, and which address is used to transfer control.

This lesson belongs to the **Code and Artifacts** chapter of **RUNTIME_FUNDAMENTALS**, aimed at understanding the runtime of programs and software **in general, independent of programming language**. We trace from the artifact on disk to the running program while distinguishing **binary-level entry point**, **runtime initialization code**, and **business-logic starting point**. Exact names and mechanisms vary by operating system, file format, and execution environment.

## Learning Objectives

After this lesson, learners can:

1. Explain what a program *entry point* is and distinguish it from the application's main handler function.
2. Describe the loader's functions and the binary information it may require.
3. Distinguish file offsets, relative addresses, virtual addresses inside a process, and the starting execution position.
4. Interpret the roles of memory mapping, dynamic linking, relocation, initialization, and control transfer.
5. Compare how entry points are represented across machine-code systems, firmware, interpreted programs, and other execution environments.
6. Diagnose several errors occurring **before main application code begins running**.

## 1. What Is a Program Entry Point?

An **entry point** is the location or rule determining where a component begins executing when the environment transfers control to it. Depending on the layer under examination, the entry point may be an **instruction address**, a **conventionally invoked function**, a **lifecycle method**, or a **launch command**.

In common machine-code execution models, the entry point of an *executable image* is typically described by binary metadata or determined by platform convention. The CPU executes machine instructions starting from the address configured in the execution context; the CPU itself does not search for a function with a business-meaningful name.

A program can have multiple locations called an entry point depending on perspective:

| Observation Layer | What the Entry Point May Be | Who Triggers It? |
| --- | --- | --- |
| Binary artifact | Instruction address indicated by metadata. | Loader or binary launch mechanism. |
| Runtime initialization | Code setting up the environment for the app. | Startup code, dynamic loader, or runtime mechanism. |
| Application | Main function, handler, event loop, or work intake point. | Runtime or startup code once preparation completes. |
| Library / plugin | Initialization function, exported function, or contracted callback. | Host application, loader, or framework. |
| Managed service | Run command, handler, or work unit. | Orchestrator, hosting service, or host application. |

**Always ask: entry point of which component, at which boundary?** An executable can have a single binary entry address per format, yet the program may still have hundreds of request-handler functions invoked after initialization.

### 1.1. The Entry Point Is Not Necessarily the Main Function

In many systems, build tools emit startup code to set up execution state before calling the application's main function (often named `main` in some environments). The binary-level entry address can therefore point to **startup code**, not directly to the main function written by the developer.

Conceptual flow example:

```text
System accepts request to run program
    |
    v
Loader prepares program image and context
    |
    v
Startup code at binary entry point
    |
    +--> Set up required runtime state
    +--> Initialize components, data, or libraries
    |
    v
Invoke main handler / application controller
    |
    v
Process work
    |
    v
Return result for exit code or host environment
```

This is only a typical flow. Some event-driven programs lack a single main business handler; some are invoked directly by a host, while others start in firmware at a pre-agreed address.

### 1.2. Entry Point Does Not Imply Readiness

**Starting execution** and **being ready to serve** are two distinct milestones.

A server may have executed millions of instructions past its entry point yet still not have finished reading config, connecting dependencies, or opening a network port. *Readiness* signals require their own convention; one cannot rely solely on a process existing or the CPU reaching the entry point to conclude a service is ready.

Likewise, a program can fail before reaching the application's entry point because the file is rejected, a library is missing, or dynamic loader initialization fails.

## 2. What Is a Loader and Why Does It Need Metadata?

A **loader** is the mechanism that prepares a program image or module so it can be executed in the target environment. On machines with an OS, this is typically handled cooperatively by OS kernel components, a user-space loader, and runtime mechanisms. In embedded systems, firmware or a bootloader may perform a corresponding role.

The loader cannot arbitrarily assume the first byte of the file is always the first instruction to run. An executable may hold headers, code segments, initial data, mapping descriptors, library references, and initialization info.

**Loader metadata** is information describing the artifact's structure and how to prepare it to run. Depending on format and platform, metadata may include:

| Info Group | Question Answered | Typical Usage |
| --- | --- | --- |
| Format identifier and version | What file type is this, and is it supported? | Validate and choose how to read the file. |
| CPU architecture / ISA | Which architecture is the machine code for? | Reject wrong-architecture builds or select compatible mechanism. |
| Image type and traits | Is the file a program, library, relocatable image, or other? | Determine loading workflow. |
| Entry point | Where should control be transferred? | Set the execution address at the right time. |
| Memory layout | Which bytes must appear in which memory regions? | Map code, data, and uninitialized regions. |
| Sizes, alignment, region permissions | How much to allocate, how to page-align, where to permit R/W/X? | Build a valid address space and protect memory regions. |
| Linking and dependencies | Which modules, symbol names, or tables for linking? | Load libraries and resolve required references. |
| Relocations | Which addresses must adjust when load location changes? | Support placing the image appropriately, including under ASLR. |
| Special initialization | Any TLS config, constructors, callbacks, or init routines? | Prepare state before or during control transfer. |
| Safety / trust mechanisms | Any check info, signatures, or policy requirements used by the platform? | Inform allow/run decisions when corresponding policies apply. |

Not every format contains all the above groups. A simple ROM image might rely on fixed addresses, while modern executables usually have more intricate structures.

### 2.1. Metadata Differs From Code and Business Data

One can picture a program file conceptually as:

```text
+-------------------------------------------------------+
| Header: identifier, architecture, image type, entry   |
+-------------------------------------------------------+
| Mapping descriptors: location, size, perms, alignment |
+-------------------------------------------------------+
| Machine code bytes and initialized data               |
+-------------------------------------------------------+
| Linking, import/export, relocation info (if any)      |
+-------------------------------------------------------+
| Auxiliary info for tools (if any)                     |
+-------------------------------------------------------+
```

This diagram is a **conceptual illustration**, not an actual byte layout of any specific binary format. Metadata tables can reside in various spots, interleave, or point across different regions.

**Machine code** supplies instructions the CPU can execute. **Metadata** tells tools and environments how to load, protect, link, and launch that code. **Business data** is data the program needs to solve its problem; this data does not itself explain how to run the artifact.

### 2.2. Who Reads and Uses Metadata?

No single component reads all metadata alone:

- The launch-request mechanism may check file permissions and format.
- The image loader may read mapping descriptor tables to create memory regions.
- The dynamic loader/linker may read dependency, symbol, and relocation tables.
- The runtime may use thread-init, thread-local data, or callback info.
- Analysis and debug tools may use symbol tables, source lines, and extra sections that the loader **does not need** to execute.

Thus, saying "the executable contains a symbol table" does not mean the loader strictly needs every symbol table to run the program. Some info serves only linking or debugging, and some formats separate load-time info from tool info.

## 3. Entry Addresses: File Offset, Virtual Address, and Relative Address

An important confusion is treating every number representing a position in a file or program as the same kind of address.

| Concept | Meaning | Correct Understanding |
| --- | --- | --- |
| *File offset* | Byte position in the stored file. | Used to find content inside the file; not directly an address the CPU executes. |
| *Virtual address* (VA) | Address inside the virtual address space of the process/context. | Used by the CPU and memory-management mechanism during execution and data access. |
| *Relative virtual address* (RVA) | Offset from a base address of the loaded image, per format convention. | Can be added to an appropriate base address to obtain a VA. |
| *Entry address* | Address to transfer control to when starting the image or a phase. | Must be interpreted according to format, image type, and loading mechanism. |
| Physical address | Corresponding hardware memory resource address. | Not necessarily equal to VA and usually not chosen by user applications. |

### 3.1. Illustrative Example With Relative Addresses

Suppose a binary format **specifies the entry point as an RVA** and the loader places the image at virtual base address `0x400000`. Metadata indicates the entry point has RVA `0x1200`. Then:

```text
ImageBase = 0x400000
EntryRVA  = 0x001200
EntryVA   = ImageBase + EntryRVA = 0x401200
```

If the same image is placed at base `0x70000000` and the format/relocation mechanism allows it, the corresponding entry point becomes:

```text
EntryVA = 0x70000000 + 0x1200 = 0x70001200
```

These values are **hypothetical arithmetic examples**, not representing any specific file or OS. The formula applies only when metadata truly uses RVA representation. It must not be applied blindly to every format or entry-point field.

Suppose the corresponding instruction byte lies at file offset `0x800`. Then `0x800` is the location to read bytes from the file, while `0x401200` is the location the CPU can execute after the loader establishes the mapping. The relationship between the two values is defined by mapping descriptor tables; **one cannot arbitrarily assume file offset equals RVA or VA**.

### 3.2. Relocation and Randomized Layout

A program may use fixed addresses by design or be loaded at varying addresses. A mechanism such as **ASLR** (*address space layout randomization*) alters the placement of some memory regions to make predicting code and data locations harder. When load positions change, code and data must have an appropriate form, or address references must be adjusted via **relocation**.

There is a difference between:

- **Position-independent code**: emitted in a way that limits dependence on fixed load addresses.
- **Relocatable artifact**: holds rules or records so the system can patch references when loaded elsewhere.
- **Locating the first instruction**: finding the actual entry-point address after the image and needed components are laid out.

A program may use multiple of these mechanisms. **ASLR does not mean the CPU discovers the entry-point address on its own**; the loading environment must configure the proper execution address for the running context.

## 4. Typical Launch Workflow of an Executable

Consider the common case: an OS managing processes executes a binary file targeting the destination CPU.

```mermaid
flowchart TD
    A["Receive launch request"] --> B["Check path, permissions, format, architecture"]
    B --> C{"Accept artifact?"}
    C -->|No| X["Report error before program runs"]
    C -->|Yes| D["Create process context and address space"]
    D --> E["Map code and data regions per metadata"]
    E --> F["Prepare libraries / dynamic linking if needed"]
    F --> G["Set up stack, arguments, initial state"]
    G --> H["Transfer control to startup code / dynamic loader"]
    H --> I["Initialize runtime mechanisms"]
    I --> J["Call application logic entry point"]
    J --> K["Run work"]
```

This diagram reflects **responsibilities**, rather than enforcing a single micro-order across all systems. On some platforms, steps interleave; a dynamic loader may run before the application image's entry point and resolve linking afterward. Module initializers, thread-local data regions, or callbacks may trigger at specific milestones.

### 4.1. Validating the Artifact Before Granting Execution

Checks can include verifying the file exists, the requester has permission, headers are well-formed, architecture matches, tables stay within file bounds, and security policies are satisfied.

If an error occurs here, **there is no reason to expect logs from the application's main function**. What needs diagnosing is the behavior of the loader and launch environment.

Depending on the platform, opening and validating the file may occur together with process creation, not necessarily as two separately observable operations.

### 4.2. Mapping Code and Data

A program image may contain regions requiring different permissions:

- **Executable code** is typically mapped with execute permission, and usually without write permission at runtime.
- **Initialized data** is mapped or copied for the program to use.
- **Uninitialized data** can be allocated memory and given initial values per format convention, without occupying full size in the file.
- **Stack and auxiliary regions** are prepared per environment convention, without appearing verbatim inside the executable.

Some systems use *demand paging*, so mapping a region does not mean all code and data bytes have already been read from disk into physical RAM. First access can trigger a page fault handled validly by the system.

### 4.3. Dynamic Linking and Dependencies

If an artifact depends on other modules, the dynamic loader or corresponding mechanism may need to:

1. Identify dependency names or identifiers.
2. Locate matching versions per rules and configuration.
3. Load or map modules into the address space.
4. Resolve required symbol references or import tables.
5. Apply appropriate relocations.
6. Run initialization procedures required by the platform contract.

Not every symbol has to be resolved upfront at launch; some environments support **lazy binding** or on-demand resolution. Conversely, missing a mandatory dependency can cause launch to fail before business logic begins.

### 4.4. Context Setup and Control Transfer

An execution context needs suitable initial state, such as instruction pointer, registers, stack pointer, arguments, and ABI-mandated info. When the environment transfers control, the CPU executes machine instructions at the configured location.

**Transferring control does not automatically mean jumping straight to `main`**. For an image using a dynamic loader, the CPU may start running dynamic loader code; that code eventually transfers to the program's startup code, which in turn may call the application's main point.

### 4.5. Completion and Returning Control

Entry point and exit point are related yet distinct contracts. When the main function returns, startup code or the runtime can perform teardown and pass an exit status to the system. A process can also terminate via explicit exit call, unrecoverable error, or external termination.

One cannot assume all cleanup routines will run if a process is forcefully killed, loses power, or its environment is destroyed.

## 5. Selected Artifact Formats and How They Represent Entry Points

There is no universal executable binary format for every system. The table below gives representative examples focusing on **metadata semantics**, without requiring memorization of header byte offsets.

| Environment / Artifact | How Entry Point or Start Condition Is Represented | Related Loading Information |
| --- | --- | --- |
| **ELF** on many Unix-like systems | Header has an `e_entry` field representing entry address per ELF rules; when a dynamic interpreter is present, the system may transfer control to it first. | Program headers, `PT_LOAD` segments, `PT_INTERP` interpreter info (if any), dynamic and relocation info. |
| **PE** in typical Windows environments | `AddressOfEntryPoint` is an RVA to the image's entry point per PE rules; actual address depends on load base. | PE headers, section table, imports, base relocations, subsystem requirements, etc. |
| **Mach-O** on systems using this format | Load commands, such as `LC_MAIN` in some executables, describe start info per platform rules. | Segments, load commands, dynamic linker, and dependent libraries. |
| **Firmware / bare-metal images** | May rely on a vector table, reset address, or fixed processor/board convention. | Memory map, boot region, hardware initialization rules. |
| **Virtual machine or WebAssembly modules** | May have an init function, start-time execution rules, or host-callable functions. | Virtual-environment metadata, imports/exports, types, memory, and function tables. |
| **Scripts handed to an interpreter** | Program start is defined by interpreter/host rules, not a native instruction address inside the script itself. | Script file, interpreter configuration, and invocation mechanism. |

**Note on ELF:** When analyzing execution, separate the program image's `e_entry` from the dynamic interpreter/linker's actual start point if that mechanism is used. `PT_LOAD` describes loadable regions. **Program headers** serve execution more directly than **section headers**; section headers may primarily serve linking and analysis tools and in some cases are unnecessary for runtime loading.

**Note on PE:** `AddressOfEntryPoint` is not a file offset. It is a relative value per PE conventions and must be interpreted alongside the image base. The entry point may point into build-tool-supplied startup code.

**Note on Mach-O:** Load commands are where critical descriptions for loading, linking, and entry points live; do not carry ELF or PE header field rules over to Mach-O.

**Note on firmware:** Some CPUs boot from a location or vector specified by the architecture/firmware. Thus, the starting point may be dictated by **hardware and memory layout**, rather than an OS-style executable entry-point field.

### 5.1. Shared Libraries Are Not Like Standalone Programs

A dynamic library can contain multiple *exported* functions and initialization routines. Yet that does not mean a user can launch the library as a standalone program, nor that every exported function is a process entry point.

Distinguish:

- **Program binary entry point:** where the launch chain of a program image begins.
- **Module initialization point:** code invoked when a module is loaded/initialized per environment rules.
- **Exported function:** interface for another component to call when needed.
- **Callback / handler:** code invoked by a host or dispatcher when an event occurs.

A plugin might lack a "main function" and wait for the host application to call registration hooks. A library can be loaded successfully without any of its handler functions having been called yet.

### 5.2. Launch Commands in Containers Are Another Kind of Entry Point

In container environments, a config field commonly called `ENTRYPOINT` may specify the **command and arguments** to run when the container starts. This is a container-management convention, not an instruction address the CPU receives in its program counter register.

Conceptual path:

```text
Container config: run program X with arguments Y
    -> container engine creates suitable process
    -> OS processes file X by format and permissions
    -> loader prepares executable image
    -> CPU runs machine code at appropriate entry point
```

These "entry point" layers coexist yet sit at **different levels of abstraction**. This is why one should not use the same term to deduce lower-level details without clarifying which layer is being discussed.

## 6. Role of Build Tools and Linker

An artifact can be built from multiple code and data components. Build tools along with the **linker** can arrange parts, resolve known references, choose the binary entry point, and generate metadata for the loader to finish the rest.

Consider three moments in time:

| Moment | Example Work | Result |
| --- | --- | --- |
| **Build creation** | Emit machine code, lay out parts, create symbol/relocation tables, set entry-point field. | Artifact recognizable by the loader. |
| **Loading** | Choose addresses, map memory regions, load libraries, resolve needed dependencies, set up context. | Program image ready for control transfer under defined conditions. |
| **Running** | Run startup code, initialize runtime, call application logic, potentially load additional modules on demand. | Application behavior and environment interaction. |

Not all linking finishes before running. When a program loads plugins or libraries while active, part of loading and linking happens later.

### 6.1. Symbols and Entry Points

A **symbol** is a name or identifier describing the location of a function, data, or entity for linking and tooling. Some systems have special symbol names for startup code, yet **the CPU does not run a program by looking up symbol names**. The CPU executes based on address state and machine instructions.

The binary entry point may be derived from a symbol name during linking, then written as an address per format convention. At runtime, the loader may not need that original symbol name.

Having the main function name appear in source code, a library, or a symbol table **is not enough** to determine the first instruction address the CPU will execute.

### 6.2. Static Linking and Dynamic Linking

- **Static linking:** many dependent components are incorporated into the final artifact during build. This can reduce certain external requirements at runtime, though the program itself still needs a compatible execution environment.
- **Dynamic linking:** the artifact keeps references that the loading environment or runtime must resolve against other modules. It can reduce code duplication and enable sharing/updating dependencies per system policy, while introducing compatibility and library-search requirements.

"Statically linked" does not mean no loader is needed; nor does "dynamically linked" mean all linking must occur before the CPU executes any instruction. The exact sequence depends on format and platform.

## 7. What Does Startup Code Typically Do Before the Application Runs?

On many platforms, binary- and runtime-level startup code performs tasks that business logic cannot simply assume are already done. For example:

1. Receive or process launch arguments and environment info supplied by the system.
2. Establish state required by the ABI and runtime.
3. Prepare state of libraries, allocators, or supporting services if any.
4. Initialize data or components with rules requiring initialization before the application logic point.
5. Prepare error-handling mechanisms, event loops, or callback registration per contract.
6. Call the application's main point, or yield control to the host environment.
7. Receive results, run appropriate teardown routines, and pass exit status.

**Not every runtime performs all of these tasks**, and the order of some stages is governed by ABI, platform, or program design. In particular, library initialization routines may run before the business entry point is called; avoid making arbitrary assumptions about ordering across modules not guaranteed by contract.

### 7.1. When an Application Lacks a Single Entry Point

Some execution styles have multiple points called by a host:

- **Event-loop applications:** after initialization, primary behavior is triggered by user or I/O events.
- **Request-handling services:** have startup code, after which multiple handlers are called per request.
- **Plugins:** depend on the host application's contract and callback functions.
- **Managed short-lived tasks:** the host may locate and invoke a handler when work arrives.
- **Dynamically loaded modules:** only start executing logic upon receiving calls per an agreed interface.

Hence, "the program's entry point" must be phrased at the right level: **process start**, **module start**, or **request start**.

## 8. Loaders and Safety Requirements

Metadata is not merely a layout guide; trusting and misinterpreting it can directly affect safe execution. A loading system must apply validation rules suited to the format and environment.

### 8.1. Structural Validation

Questions that need checking inside the loader and related tools:

- Do headers match a supported format and version?
- Are offsets, sizes, and reference tables within valid bounds without integer overflow?
- Do regions requesting mapping have valid sizes, alignment, and permissions?
- Is the interpreted entry-point address valid per format rules?
- Do libraries and linking mechanisms satisfy the program image's requirements?
- Do trust policies, signature checks, or execute permissions **when implemented** allow running?

A file having identifying "magic bytes" **is not enough** to prove all contents are valid or safe. Conversely, some platforms allow running artifacts without traditional executable file headers via interpretation mechanisms or firmware conventions.

### 8.2. Memory Permissions and Entry Addresses

Loaders can enforce separate memory permissions between code and data regions. Policies such as non-executable data pages (*NX/DEP*) or restricting pages that are simultaneously writable and executable (*W^X*) help mitigate certain exploit paths. Effectiveness depends on hardware, OS, and configuration.

A "mathematically right" entry address that lands inside a non-executable region still will not ensure the program starts cleanly. Likewise, dynamic dependency resolution can alter execution flow or attack surface if library search paths are poorly managed.

### 8.3. Metadata Is Input Data, Not Proof of Trust

The loader must treat information read from a file as untrusted input requiring checks. Digital signatures or provenance checks may apply depending on the platform, yet **the existence of a signature-describing field does not mean the file has been verified by the system**.

Defining who supplies the artifact, who has permission to modify it, and which policy decides whether it runs is part of the deployment contract, extending beyond the mere meaning of an entry-point address.

## 9. Failure Diagnosis: Has the Program Reached the Entry Point Yet?

When a program produces no output, the first question should be **which stage execution reached**. Never assume the bug sits in the main function.

| Symptom | Related Possibilities | Conceptual Check |
| --- | --- | --- |
| File not recognized by system as executable. | Wrong format, wrong architecture, missing permissions, or launch preconditions. | Check file type, architecture, system policy, and launch-command errors. |
| Missing module or dependent library reported. | Dynamic loader cannot find compatible component or version. | Check dependencies, search rules, and compatibility. |
| Fails immediately at launch with no app logs. | Rejected at load, relocation error, runtime init, or callback failure. | Separate system/loader logs from app logs; find earliest event. |
| Illegal instruction error. | CPU lacks ISA feature; control flow jumped wrongly; code corrupted. | Check build target, CPU features, and fault address. |
| Memory access violation during startup. | Invalid mapping, permissions, address, or init code. | Identify memory region and executing instruction location. |
| Process exists yet does not serve requests. | Still initializing, waiting on dependencies, stuck at a step, or not yet reporting ready. | Check initialization state and readiness signals. |
| Runs on machine A but not machine B. | Different architecture, ABI, loader, libraries, config, or security policy. | Compare the artifact's compatibility contract against both environments. |
| Plugin callable yet does nothing immediately upon load. | Plugin runs only when host invokes callbacks; lacks auto business entry point. | Review init contract and host call hooks. |

Errors can occur at multiple layers. For instance, "entry point not found" might refer to **an exported symbol/function a host looks up**, distinct from an **executable image entry-point address error**. Message text and emitting source matter greatly.

### 9.1. Layer-by-Layer Inspection Workflow

```mermaid
flowchart TD
    A["No application behavior observed"] --> B{"Does system accept artifact?"}
    B -->|No| C["Check format, ISA, permissions, policies"]
    B -->|Yes| D{"Did mapping and linking succeed?"}
    D -->|No| E["Check loadable regions, libraries, relocations"]
    D -->|Yes| F{"Did runtime initialization succeed?"}
    F -->|No| G["Check startup code, constructors, config"]
    F -->|Yes| H{"Has app logic received control?"}
    H -->|No| I["Check activation/handler/host conditions"]
    H -->|Yes| J["Check business logic and runtime dependencies"]
```

This workflow helps select the right source of evidence. If the loader rejects the file, adding more logs in the main function will yield nothing because execution never reaches there.

## 10. End-to-End Example: A File-Processing Program

Suppose an artifact is designed to take an input path, validate data, and output a report. Build tools produce an executable and attach metadata so the loader recognizes it. On an OS supporting that format, a typical run proceeds:

1. User requests launch, passing an input file path.
2. System mechanisms check the executable and launch conditions.
3. The loader reads segment descriptors, maps code and data, prepares dependencies.
4. The system sets up the running context and transfers control per entry-point rules.
5. Startup code and runtime establish required state and call processing logic.
6. Application checks data, computes, and creates the report via system services.
7. Application or runtime passes an exit status to the calling environment.

Three variants illustrate different failure boundaries:

**Variant A: wrong architecture.** A user brings a file built for one ISA to a machine supporting only another ISA. The system may reject the image at the recognition/load step or select a compatibility layer if supported by the environment. Business logic cannot fix an architecture mismatch before running.

**Variant B: missing required library.** The main image matches the architecture yet references a dynamic module absent in the environment. An error may appear during load/link before processing logic is called. Fixing the input data file path will not solve that linking error.

**Variant C: read permission denied on data.** The loader loads the image successfully, startup code and app logic have run. When opening the input file, the system returns an access-denied error. This is an error **during request processing**, not an entry-point or binary-metadata error.

| Condition | Loader Succeeded? | Reaches App Code? | Remediation Focus |
| --- | --- | --- | --- |
| Image mismatches ISA, no compatibility layer | Usually no | No | Produce suitable build or pick supported environment. |
| Mandatory dynamic dependency unresolvable before launch | Incomplete | Usually no | Ensure compatible dependencies/ABI and search policy. |
| Input file lacks read permission | Potentially yes | Potentially yes | Check permissions and app I/O error handling. |
| App still initializing | Potentially yes | Startup code ran | Identify readiness condition and init milestone. |

When saying "the loader succeeded," specify the level: reading headers, mapping image, completing linking, or transferring control. Different systems may report errors at different moments.

## 11. Guidelines for Specifying and Testing Entry Points

A good deployment specification should give enough info for others to run the artifact and understand failure outputs. Practical questions:

1. **What kind of artifact is it?** Executable program, library, VM module, firmware, script, or run-command config?
2. **Who launches it?** OS, firmware, host, orchestrator, or user?
3. **What are the compatibility requirements?** ISA, ABI, system version, libraries, permissions, hardware features.
4. **At which layer is the entry point?** Binary address, main handler, callback, or run command?
5. **Who performs initialization and when is it considered ready?** Runtime, dynamic linker, host, or application?
6. **Where does the system report errors before and after the entry point?** Error codes, loader messages, startup logs, service status.
7. **What is the success signal?** Process created, init completed, request finished, or durable data written?

### 11.1. Basic Test Cases

| Scenario | What to Observe |
| --- | --- |
| Artifact with valid format, architecture, and dependencies | System transfers control cleanly and program runs per contract. |
| Artifact with wrong architecture | Compatibility error caught or compatibility mechanism triggered per policy, without arbitrarily interpreting foreign bytes. |
| File missing/corrupting critical metadata | Loader rejects safely and reports appropriate error. |
| Missing required library | Error reported from corresponding link/load stage. |
| Invalid entry point or memory region | No execution outside permitted bounds; error reported per platform mechanism. |
| Artifact needing relocation loaded at non-preferred address | Loader performs valid relocation or rejects per contract. |
| Runtime initialization fails | Application not marked ready when initialization has not succeeded. |
| Callback-only plugin | Behavior triggers when host calls proper interface, not assumed to self-run. |

These scenarios test the contract of the system being studied, without requiring running broken files in production. Testing loaders or untrusted metadata should occur in an appropriately isolated environment.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "The entry point is always the `main` function." | Binary entry point is often startup code; app logic is invoked at the proper phase and may lack a single main function. |
| "The first byte of the file is the first instruction." | Files have headers and auxiliary data; the loader uses metadata to know which segments to map and where to begin. |
| "Entry point address is the byte count from the start of the file." | Depends on format: may be VA, RVA, region-relative offset, or another convention. |
| "The CPU reads the executable itself and knows dependent libraries." | The CPU executes instructions; OS/firmware software mechanisms perform loading, linking, and state setup. |
| "Once a process exists, the service is ready." | The process may still be in startup or waiting on dependencies. |
| "All data in the file must be read into RAM before running." | Some environments use demand mapping and bring pages into RAM only upon use. |
| "Having ELF/PE/Mach-O format is enough to run on any OS." | Compatibility also depends on ISA, ABI, loader, dependencies, permissions, and configuration. |
| "Every library has an entry point like a standalone program." | A library can have init code and multiple exported functions, invoked per the host environment's contract. |
| "Container `ENTRYPOINT` is the CPU's first instruction address." | That is typically a container-level launch command config; the binary entry point sits at the executable level. |
| "A signed artifact means it has been verified." | Verification depends on actual platform authentication mechanisms and policies. |

## 13. Thought Exercises

**Scenario 1.** An executable was built for the same CPU family as the target machine, yet at runtime it reports a library not found. A learner claims the CPU does not understand the machine code.

- Identify which step likely failed and what evidence to gather.
- Explain why ISA compatibility does not guarantee launchability.

**Hint:** Check messages from the loading environment, library name and version, search rules, and ABI. The error can occur during dynamic loading/linking even when the CPU supports the main machine code's ISA.

**Scenario 2.** An image descriptor records the entry point as RVA `0x1800` and the image is loaded at base address `0x500000`. Someone thinks the CPU starts running at address `0x1800`.

- Assuming the format uses RVA, calculate the corresponding VA.
- State conditions under which the calculated number alone is insufficient to assert the program runs cleanly.

**Hint:** VA equals `0x501800`. Proper mapping, execute permissions, matching architecture, linking/initialization, and proper control transfer are still needed. This is not the default for formats that do not use RVA.

**Scenario 3.** A service already has a running process, yet readiness checks still report not ready.

- Show why this is not necessarily an entry-point failure.
- Propose milestones to distinguish during observation.

**Hint:** Distinguish process created, loader finished, startup code ran, runtime/application initializing, dependencies ready, and service starting to accept work.

**Scenario 4.** A plugin has three exported functions yet executes no code immediately upon loading. A user concludes the artifact lacks an entry point.

**Hint:** One must know the host's contract. Exported functions may serve as valid entry calls when triggered by the host. There need not be a process entry point like a standalone executable.

## Takeaways

- **Entry point** is the rule determining where a component begins execution; one must specify whether at the binary, runtime, application, module, or host layer.
- The **loader** uses artifact info to recognize, map, link, establish run conditions, and transfer control properly.
- **Binary metadata** can include ISA, memory layout, permissions, dependencies, relocations, and entry point; each format has its own rules.
- **File offset, RVA, and VA are different**; addresses used by the CPU at runtime must be interpreted per the actual mapping mechanism.
- **Binary entry point is not identical to the main handler function**, nor does it mean the application is ready to serve.
- **Errors can appear before application logic begins**: diagnose sequentially across artifact recognition, loading, linking, initialization, and business processing.
- This knowledge belongs to **the runtime of programs and software in general**, unbound to any individual programming language.
