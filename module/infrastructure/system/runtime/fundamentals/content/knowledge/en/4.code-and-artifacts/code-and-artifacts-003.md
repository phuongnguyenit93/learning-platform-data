# Instructions, Data, Symbols, and Metadata in Program Artifacts

## 1. What Does a Program Artifact Contain?

In the **RUNTIME_FUNDAMENTALS** module, we examine the runtime of **programs and software in general**, independent of any specific programming language. To understand how a program is loaded and executed, we must first understand what the execution environment receives: the **program artifact**.

A program artifact is a product created or packaged during building, distribution, or deployment of software. It may be an unlinked object file, executable, library, intermediate code, script, a multi-file package, or a deployment image. Different artifact types have different structures and levels of completeness; **not every artifact can be run directly**.

For example:

- An **object file** contains code and references awaiting resolution during linking.
- A **native executable** contains information for a matching loader to prepare a process and transfer control to an entry point.
- An **intermediate-code module** contains directives that the corresponding virtual machine or execution engine must understand.
- A **script** contains source code for an interpreter or execution environment to process.
- A **software package** may contain code, libraries, resources, and a descriptor file; the package itself often needs an install or extraction step before running.

Regardless of the format it is saved in, we can typically analyze an artifact's contents across four groups of information:

1. **Instructions:** describe the operations to be performed.
2. **Data:** values, constants, storage regions, or resources used by the program.
3. **Symbols:** names or identifiers used to refer to entities such as functions, variables, and entry points.
4. **Metadata:** information describing how to interpret, link, load, verify, or organize the artifact.

These four groups are closely related yet **not identical**. A function name may appear in a symbol table while the function's machine instructions reside in another region; a library import table may be metadata guiding symbol resolution; data described in a file does not necessarily keep the same address when the program runs.

### Learning Objectives

After this lesson, learners can:

- Distinguish instructions, data, symbols, and metadata by their **roles** in an artifact.
- Explain how these groups of information are used during **linking, loading, and execution**.
- Recognize the difference between **contents on disk** and **runtime state in memory**.
- Analyze a hypothetical artifact without tying conclusions to a fixed language, operating system, or file format.

## 2. The Four Groups of Information Seen Through a Common Example

Suppose there is a program that takes a product quantity, multiplies it by a fixed unit price, and prints the result. Conceptually, a corresponding artifact might contain:

| Group | Illustrative Contents | Role |
| --- | --- | --- |
| **Instructions** | Read quantity; load unit price; multiply; call print function | Define processing steps. |
| **Data** | Default unit price, error messages, factor tables | Provide values or resources needed. |
| **Symbols** | Entry point name, print function name, unit price region name | Enable tools and components to reference entities. |
| **Metadata** | Artifact type, target architecture, region info, dependency list | Enable tools or environments to know how to read and prepare the artifact. |

The following diagram is a **logical model**, not a mandatory layout of any file format:

~~~text
                  PROGRAM ARTIFACT
       +--------------------------------------+
       | INSTRUCTIONS      | DATA             |
       | processing ops    | values, regions  |
       +-------------------+------------------+
       | SYMBOLS           | METADATA         |
       | names/references  | specs, directives|
       +-------------------+------------------+
                         |
               Tool / loader /
             execution environment
                         |
                         v
                 RUNNING PROGRAM
~~~

Some formats separate these groups into distinct regions; some place multiple content types together in one region; some use hierarchical structures or multiple files. An artifact with its debugging symbol table stripped can still run if the information required for loading and linking remains intact.

## 3. Instructions: Describing What Must Be Done

**Instructions** are units describing execution actions at a specific level of representation. However, one should not equate all forms of instructions with CPU machine instructions.

### 3.1. Instructions Can Exist at Multiple Representation Levels

| Representation Form | Who or What Understands It? | Conceptual Example |
| --- | --- | --- |
| **Source code** | Interpreter or parsing/compiling tool | Sum expression, loop statement, function call. |
| **Intermediate representation** | Compiler, optimizer, or specialized execution engine | Addition, conditional branch, operations on virtual values. |
| **Bytecode / VM code** | Virtual machine or engine supporting that format | Load value, multiply, call an abstract function. |
| **Native machine instructions** | CPU with matching instruction set | Read register/memory, perform arithmetic, jump to address. |

An interpreter may read source code directly or convert it to another form before running. A virtual machine may interpret intermediate code, compile it to machine code at runtime, or combine techniques. **Execution method depends on the environment, and cannot be inferred from the filename extension alone.**

### 3.2. Instructions Need Context to Be Meaningful

A byte sequence can only be interpreted as machine instructions when the corresponding **architecture and execution mode** are known. For bytecode, one must know the **virtual machine instruction set specification**. The very same byte sequence can mean something else—or be completely invalid—in a different context.

In an instruction stream, information can typically include:

- **Opcode:** perform addition, copy, compare, branch, call procedure…
- **Operands:** registers, immediate values, indices, locations, or references.
- **Control-flow info:** jump to another branch, call and return, terminate.

Pseudocode showing intent, not simulating a specific CPU's syntax:

~~~text
LOAD quantity
LOAD unitPrice
MULTIPLY
CALL printNumber
RETURN
~~~

To run, the system must know how these names or operands map to concrete data and call targets. This is the intersection of **instructions, data, and symbols**.

### 3.3. Instruction Location in a File Differs From Runtime Address

Instructions may be stored at an **offset in a file**, then mapped or copied to an **address in a process's address space**. Actual addresses can be affected by memory layout, relocation, protection mechanisms, or load-location randomization.

One should not assume the Nth byte in a file automatically corresponds to address N in RAM. Some directives also use relative addresses, table indices, or references requiring later resolution.

## 4. Data: What the Program Uses or Produces

**Data in an artifact** consists of values or storage-region descriptions needed for the program to operate. Data may be used directly while running, initialized into memory, loaded on demand, or read as resources.

### 4.1. Common Types of Data

| Type | Example | Typical Usage |
| --- | --- | --- |
| **Constants / literals** | Unit price, message strings, lookup tables | Reside inside instruction code or a separate data region, depending on build. |
| **Data with initial values** | Counter initialized to 0 or default config | Copied/mapped into memory and may change at runtime. |
| **Region descriptions without stored bytes** | Work buffer of defined size | Loader/runtime can create an initialized region by convention without storing all bytes in the file. |
| **Bundled resources** | Images, report templates, text, encoding tables | Can be accessed via resource API or loaded on demand. |
| **Runtime-support tables** | Lookup tables, dispatch tables, type descriptors | Assist code or runtime in executing operations. |

In some native formats, one commonly encounters concepts such as **code region**, **read-only data**, **initialized data**, and **regions allocated in memory upon loading without storing full corresponding bytes in the file**. These names and boundaries are **not rules applying to every format**.

### 4.2. Data on Disk Differs From Runtime State

Consider a variable initialized to 5 and incremented during execution:

~~~text
In artifact:
    initialCounter = 5

When process starts:
    counter = 5

After three increments:
    counter = 8
~~~

The value 8 is **runtime state**, not automatically written back into the artifact. If the program needs to persist this value across runs, it must use a durable storage mechanism or an appropriate external state store.

In a typical program, **stack**, **heap**, I/O buffers, and objects newly created at runtime reside in the execution process's memory; they do not need to exist verbatim as data in the input file. An artifact can contain rules to initialize these regions without holding the state of individual runs.

### 4.3. Data Representation Can Be Platform-Dependent

When interpreting binary data, one may need to know:

- Size and type of values: integer, floating-point, pointer, string…
- **Byte order (endianness)** for multi-byte values.
- **Alignment** rules and data-structure layout.
- Text encoding, string termination, or length prefixing.
- Format version, path conventions, and resource references.

For example, the following byte sequence is merely **two bytes of data** without context:

~~~text
12 34
~~~

If it represents a 16-bit integer, big-endian interpretation differs from little-endian interpretation. One should not deduce a value solely from how bytes are displayed. If it is text or instruction code, the interpretation is completely different again.

## 5. Symbols: Names for Linking Entities

A **symbol** is a name or identifier attached to an entity during compilation, linking, loading, debugging, or execution. That entity may be a function, variable, data object, module, data type, or a special system-specific point.

Crucially: **a symbol is usually a way to name/refer to an entity, not the instruction code or data of that entity itself**.

### 5.1. Declaration/Definition and Reference

Suppose there are two components:

~~~text
Component A:
    FUNCTION calculateTotal
        CALL formatResult

Component B:
    FUNCTION formatResult
        ...
~~~

Component A **references** the symbol `formatResult`; Component B **defines** it. If a tool or environment supports linking between the two components, it must determine which definition in B matches A's reference.

A symbol record may describe:

| Attribute | Meaning |
| --- | --- |
| **Name/identifier** | Name for tools or other components to reference. |
| **Kind** | E.g., function, data object, region, or other symbol type. |
| **Scope/visibility** | Whether the symbol is internal-only or usable from other components. |
| **Definition status** | Defined within the artifact or an unresolved reference needing resolution. |
| **Location/relative value** | Offset, index, relative location, or info for address determination. |
| **Size or version** | Some formats record extra metadata for checking or linking. |

These attributes are **possibilities that may appear**, not a mandatory schema for every symbol table. Some names may also be mangled or encoded according to build-tool rules.

### 5.2. Symbols for Linking Differ From Symbols for Debugging

Not all names in source code survive into the final artifact:

- Names needed for **static or dynamic linking** may have to be retained in an appropriate structure to resolve references.
- Local variable names, source-level function names, and line-number information may be stored in **debug info**, or stripped in release builds.
- Optimizers can merge, inline, relocate, or eliminate some entities; a source-level name does not necessarily correspond to a distinct code block at runtime.

**Stripping debug names** does not necessarily break a program's ability to run. Conversely, removing data that the loader or dynamic linking mechanism actually needs can prevent the artifact from running. One must distinguish symbol kinds and their roles.

### 5.3. Symbols and Relocation

An intermediate artifact may contain a call instruction to a function whose final address is not yet known:

~~~text
Artifact A:
    CALL <undetermined_address>
    Symbol reference: formatResult
    Site to patch: address field of CALL

Artifact B:
    Symbol definition: formatResult
    Relative location: offset 0x120
~~~

The **linking or loading** process can resolve the reference and update the site needing patching. Information describing **where to patch, the address calculation type, and the target symbol** is commonly called **relocation information**.

Not all linking must patch instruction bytes directly; some systems use address tables, trampolines/entries, indices, or lazy resolution mechanisms. The core idea is **turning an abstract reference into a usable target in the execution environment**.

## 6. Metadata: How to Read, Verify, and Prepare an Artifact

**Metadata** is information describing the artifact itself, its components, or the conditions for using it. Metadata does not have to be a separate file; it can reside in headers, tables, manifests, annotations, module descriptors, or accompanying databases.

Common metadata groups:

| Group | Example Contents | Who Typically Uses It? |
| --- | --- | --- |
| **Format and version** | Magic identifier, version, field sizes, table of contents | Format readers, inspection tools. |
| **Target platform** | Architecture, instruction type, OS or VM environment, calling conventions | Linker, loader, runtime. |
| **Layout** | Sub-regions/files, offsets, sizes, alignment, expected permissions | Loader or execution engine. |
| **Entry points** | Entry point, initialization entries, list of modules to load | Loader and initialization mechanism. |
| **Dependencies** | Required libraries, imported modules, versions, service names | Linker/loader or packaging system. |
| **Linking** | Symbol tables, import/export tables, relocation info | Linker, loader, module resolver. |
| **Runtime support** | Exception handling tables, object descriptors, memory management info | Certain runtimes or execution engines. |
| **Diagnostics** | Source lines, function locations, optimization mapping info | Debuggers, crash analyzers. |
| **Integrity and provenance** | Hashes, digital signatures, build info | Verification tools, distribution and loading policies. |

### 6.1. Metadata Can Determine Loadability

A loader may use metadata to confirm an artifact is in a supported format, determine which regions to map into memory, set up access permissions, and locate the entry point. A virtual machine may need information on modules, data types, imports/exports, or instruction-set version.

If metadata is corrupt, missing, or incompatible, **the instruction bytes may still be intact, yet the artifact cannot be used properly**.

However, do not assume every piece of metadata recorded is checked by every loader. The level of validation depends on specification, implementation, configuration, and platform policy.

### 6.2. Metadata Does Not Create Environmental Capabilities

A manifest stating a program needs a specific library, device permission, or runtime version **only describes a requirement**. The execution environment still must meet that requirement.

For example: a software package declares it needs a log collector. That does not make the log collector exist or remain available. Likewise, an "execute permission" field in a format cannot bypass the actual permissions and policies of the operating system.

### 6.3. Hashes, Checksums, and Digital Signatures Differ

- **Checksums** are typically used to detect data corruption under a chosen scheme.
- **Cryptographic hash values** can help verify integrity when a trusted reference value is known beforehand.
- **Digital signatures** can support verifying signer provenance and integrity when trusted keys and a proper verification process are present.

One cannot conclude "an artifact is safe" merely because its metadata includes a checksum string or signature field. Tamper resistance and trustworthiness depend on verification mechanisms, key management, and acceptance policies.

## 7. Logical Structure Differs From Physical Layout

Many executable formats use **tool-facing descriptive regions** and **regions prepared at load time**. Learners should distinguish these concepts rather than mechanically applying one file diagram to every system.

| Concept | Purpose | Key Note |
| --- | --- | --- |
| **Logical section** | Groups info with the same role such as instructions, data, symbols, relocations, debug | Mainly serves organization and tools; some sections do not need to be loaded into memory at runtime. |
| **Loadable segment/region** | Describes which file bytes and addresses the loader must set up at runtime | One segment may contain **multiple sections**; permissions and load rules are usually evaluated at segment/region level. |
| **File offset** | Byte position inside the stored artifact | Not a process memory address. |
| **Runtime address or location** | Where content appears when the program runs | Can depend on load location, relocation, and platform. |
| **Memory-only region** | Extra memory for the program, e.g., regions not needing full byte storage in the file | Do not equate file size with total memory used by the program. |

Illustrative diagram:

~~~text
          ARTIFACT FILE                      WHEN LOADED
  +---------------------------+       +--------------------------+
  | Header / descriptor table | ----> | Loader reads, validates, |
  +---------------------------+       | and prepares environment |
  | Instruction bytes         | ----> +--------------------------+
  | Initial data              | ----> | Code / data regions      |
  +---------------------------+       | in process memory        |
  | Symbols / relocations     | - - > | References resolved      |
  | Supporting metadata       |       | if needed                |
  +---------------------------+       +--------------------------+
  | Debug / extra data        |       | Heap / stack / regions   |
  | (may not be loaded)       |       | created at runtime       |
  +---------------------------+       +--------------------------+
~~~

Dashed lines in the diagram indicate reference relationships: some metadata is used during linking before running, some right at load time, and some is completely unnecessary for execution. **Actual layouts depend on the specific artifact format and system.**

## 8. How Do the Four Groups Participate in Building and Running?

A common workflow for an ahead-of-time compiled program might look like:

~~~text
Source code and resources
          |
          v
Compile / assemble / translate
          |
          v
Intermediate artifact
  - instructions or intermediate code
  - data / symbol info
  - references and metadata
          |
          v
Link / package (if needed)
          |
          v
Distributable / executable artifact
          |
          v
Loader or execution engine
  - check format and dependencies
  - lay out code and data
  - resolve required references
          |
          v
Initialize runtime and execute program
~~~

Not every piece of software goes through every step. A script may be read directly by an execution engine; an intermediate-code module may be compiled at runtime; a native program may statically link most dependencies yet still need OS services at runtime.

### 8.1. Who Uses Which Information, and When?

| Stage / Component | Instructions | Data | Symbols | Metadata |
| --- | --- | --- | --- | --- |
| **Build tools** | Generate, optimize, encode | Lay out initial values or resources | Create definitions/references | Record format, target info, layout |
| **Linker** | Arrange or patch references when needed | Merge/lay out regions | Resolve definitions and references | Use relocation, import/export, and format info |
| **Loader** | Bring required contents into execution environment | Prepare initial data and memory regions | Resolve remaining references if mechanism requires | Check artifact type, loadable regions, dependencies, entry point |
| **Runtime / execution engine** | Execute or convert appropriate instructions | Read, create, and mutate state | May use symbols for calling, lookup, reflection | May use type descriptors, exception tables, memory management info |
| **Debugging tools** | Decode and track code locations | Inspect state at runtime | Map entity names | Read source-line maps, type info, and build traces |

The word **loader** here denotes the component responsible for bringing an artifact into an executable state. In a concrete system, it may belong to the operating system, a virtual machine, an interpreter, or an application's module-loading mechanism.

### 8.2. When Can Symbols Be Resolved?

- **Before running:** the linker can resolve most references while producing an executable.
- **At load time:** a loader or dynamic linker can locate libraries and resolve function/data names.
- **During runtime:** some systems load modules on demand, link lazily, or look up entities by name.

These three options have different costs and failure modes. For example, a missing library can stop a program from starting, or cause only a specific feature to fail when first used; that depends on the loading mechanism and dependency-resolution timing.

## 9. End-to-End Example: A Total-Price Calculator

Suppose a program needs to compute **subtotal = quantity × unitPrice** and call a number-printing feature. The program can be split into two components:

~~~text
COMPONENT total:
    DATA unitPrice = 100

    FUNCTION main(quantity):
        price = READ unitPrice
        result = MULTIPLY quantity, price
        CALL outputNumber(result)
        RETURN

COMPONENT output:
    FUNCTION outputNumber(number):
        ... how to send result to device or I/O service ...
~~~

*Everything above is language-neutral pseudocode; names, syntax, and the tables below are for illustration only.*

### 9.1. Possible Contents in an Intermediate Artifact

| Field | Example | Explanation |
| --- | --- | --- |
| Code region | LOAD, MULTIPLY, CALL, RETURN | Operations represented as instructions in the target instruction set. |
| Data region | unitPrice = 100 | Value used when initializing the program. |
| Defined symbols | main, unitPrice | Entities residing in the current component. |
| Symbols undefined here | outputNumber | Reference to another component. |
| Relocation info | Operand location of CALL needing resolution | Directive to construct a valid call target. |
| Metadata | Artifact format, version, target platform, region table | Helps tools read and process contents properly. |

Do not assume the name **main** is mandatory as the entry point of every program. The entry point name is dictated by the startup model and system format; in many environments initialization code also runs before calling application logic.

### 9.2. Linking and Loading

A plausible processing flow:

1. The linker locates the definition of **outputNumber** or retains a reference to be resolved at load time.
2. It combines or arranges code regions, required data, and related metadata.
3. An executable artifact is produced with appropriate loading info and entry point.
4. When the program is opened, the loader validates format, target architecture, and required dependencies.
5. The loader or runtime prepares memory regions, applies address adjustments if needed, and transfers control into the startup sequence.
6. The program reads the unit price, computes, and uses the output functionality.

During this process:

- **Instructions** govern arithmetic and calls.
- **Data** supplies the initial unit price value.
- **Symbols** help locate functions and data locations while linking is still required.
- **Metadata** indicates how to interpret and prepare the components.

If the output library is incompatible, the multiplication in code can be completely valid yet the program still fails to load or output results. This illustrates that **having valid instructions is not enough to produce a runnable program**.

## 10. Artifact Types Organize the Four Groups Differently

| Artifact Type | Instructions/Code | Data | Symbols | Metadata and Run Conditions |
| --- | --- | --- | --- | --- |
| **Unlinked object file** | Generated code or intermediate code | Constants, data regions | Typically contains definitions and unresolved references | May include relocation info; usually not directly runnable yet. |
| **Native executable** | Target-architecture machine instructions | Initial values, resources | May retain partial symbol info, especially for dynamic linking | Has loading info, entry point, and format-specific dependencies. |
| **Library** | Code provided for other components or loader use | May contain state/constants | Usually has suitable export/import mechanisms | Usually does not operate as a standalone program. |
| **Bytecode/VM module** | Directives of a virtual execution environment | Constants, object descriptors | May use names, indices, or import/export tables | Requires an engine understanding the exact instruction set and module version. |
| **Distributed script/source** | Source-level expressions and statements | Literals, resource files | Function, variable, module names in text/structural form | May need manifests, dependencies, and a compatible interpreter. |
| **Distribution package** | May contain multiple code/artifact types | Config, images, data | May reside inside sub-artifacts | Manifest, version, dependencies, install info, or signatures. |

These are **common patterns**, not a prescriptive list of fields each type must have. For example, a package might contain only resources; a module might carry precompiled machine code alongside intermediate code in the same system.

### Compatibility Examples

- A **native** artifact for architecture A is not guaranteed to run on architecture B merely because both systems have RAM and a processor.
- A **bytecode** artifact can be more portable across CPU architectures when compatible execution engines exist, yet still depends on versions, APIs, and environment services.
- A **script** can be human-readable text yet still fail to run if an interpreter or library is missing.
- A **package** may extract cleanly without guaranteeing that the artifacts inside can execute under current permissions and dependencies.

**Portability is a property of the entire execution contract**, not solely a property of the byte format.

## 11. Limits and Conditions an Artifact Cannot Resolve Alone

### 11.1. Architecture, ABI, and Platform Interfaces

An artifact may require compatibility at multiple levels:

1. **Architecture/instruction set:** machine instructions or virtual instruction set understood properly by the environment.
2. **Binary convention (ABI), if applicable:** how arguments are passed, results returned, registers used, data laid out, and functions called across component boundaries.
3. **Loading format:** the loader understands the artifact's structure and data regions.
4. **Runtime APIs/services:** calls and dependencies have matching versions, behavior, and permissions.
5. **Environment policies:** file, network, device permissions and protection mechanisms allow needed operations.

Missing one mandatory condition can cause loading or execution to fail. Two artifacts using the same CPU instruction set do not necessarily use the same ABI or OS APIs.

### 11.2. Permissions and Security

A region marked "for code" in metadata does not automatically guarantee safe contents. A region requesting read/write/execute permissions remains subject to enforcement by memory and OS policies. A format can supply info to **request** protection, yet the outcome depends on the enforcer.

Similarly, symbols and metadata can expose function names, dependencies, or internal structures. Stripping debug info sometimes reduces exposed detail, yet **is not a security mechanism sufficient to replace access controls, provenance verification, or code auditing**.

### 11.3. Versioning and Dependency Changes

If an artifact calls an external library, compatibility depends on the contract between both sides. A function name appearing in both places does not guarantee matching parameter formats, data types, or business behavior.

Therefore, version metadata, ABI conventions, and dependency-resolution mechanisms complement one another. Actual compatibility must be verified rather than assuming "finding the name" suffices.

## 12. How to Inspect an Artifact in Practice

When examining an unfamiliar artifact, one can ask sequentially:

| Question | What to Determine |
| --- | --- |
| **What kind of artifact is this?** | Executable, library, object, bytecode, script, or package? |
| **Who will read/load it?** | OS loader, virtual machine, interpreter, another program, or deployment tool? |
| **What form are the instructions in?** | Machine instructions, intermediate code, source code, or a mix? |
| **What data is already in the file?** | Constants, initial values, resources, allocation-region descriptors? |
| **Are there unresolved references?** | Imported functions/variables, modules, libraries, relocation tables, or names to look up? |
| **What does metadata require?** | Format, version, architecture, entry point, layout, dependencies, permissions? |
| **What appears only at runtime?** | Stack, heap, runtime state, connections, buffers, or dynamically generated code? |

The example below is a **hypothetical summary from an analysis tool**, not standard output of a specific format:

~~~text
Artifact type: Executable
Target: Architecture-X / Runtime-Environment-Y
Entry: start

Regions:
    code          8192 bytes
    constants      512 bytes
    initialized    256 bytes
    runtime-memory 1024 bytes  (does not occupy full space on disk)

Imports:
    outputNumber  from library-Z

Exports:
    start

Debug information: absent
~~~

What **can** be concluded:

- The artifact describes code, data, and a memory region to prepare.
- It requires an environment matching the target info.
- There is an external reference to **outputNumber** needing resolution via the system's mechanism.
- No debug info appears in this summary.

What **cannot** yet be concluded:

- The program definitely runs on the current machine.
- Dependent libraries already exist and are compatible.
- Runtime memory regions always sit at fixed addresses.
- The program will be safe, functionally correct, or error-free.
- Lack of debug info means it cannot execute.

For real analysis, an appropriate tool must understand the artifact format and read info in the right platform context. Printing strings from a binary file does not replace decoding headers, section tables, or instructions per specification.

## 13. Common Misconceptions

**Misconception 1 — "An artifact is just a sequence of CPU instructions."**  
Many artifacts also contain data, linking structures, and metadata; some contain only intermediate code or source code.

**Misconception 2 — "Every byte in a file is loaded and executed."**  
Some bytes are data, some are descriptors or debug info; some regions need not be loaded. A file may also contain compression or packaging structures.

**Misconception 3 — "Function names are always in the executable and the CPU uses those names to call functions."**  
Names may be stripped or resolved before running. CPUs typically execute via instruction opcodes and appropriate operands, not source-level function names.

**Misconception 4 — "File offset equals RAM address."**  
Storage offset, relative position, and process memory address are distinct concepts; some systems also randomize load locations.

**Misconception 5 — "Data mutated at runtime automatically updates the program file."**  
Process state is generally separate from artifact bytes. Persisting data across runs requires an explicit storage mechanism.

**Misconception 6 — "Having enough symbols means no more linking is needed."**  
References must be resolved to the right target, convention, and time. A name in a table does not guarantee a compatible definition exists.

**Misconception 7 — "Having a signature or checksum field means the artifact is trustworthy."**  
This information holds value only under the corresponding verification mechanism, trust anchor, and policy.

**Misconception 8 — "File format determines all runtime behavior."**  
The format provides information to read and prepare code; actual behavior also depends on the execution engine, OS, libraries, resources, and runtime state.

## 14. Self-Check

**Scenario A.** An object file has a call to functionality in another file. The function name and a record describing the site needing adjustment reside in this file. How do the four information groups relate?

**Suggested answer:** instructions contain the call operation, the symbol identifies the call target, relocation info describes the site and adjustment rule, and the target component must be resolved at link or load time.

**Scenario B.** A program starts with a counter at 0 and increments it to 1. When reopening the executable file, must the counter be 1?

**Suggested answer:** no. The counter value 1 may exist only in the memory state of that run. The program file typically retains its initial value unless the application explicitly writes to persistent storage.

**Scenario C.** Two machines share the same CPU architecture, yet one reports it cannot load an artifact. Where might the cause lie?

**Suggested answer:** check loading format, ABI, OS/APIs, runtime version, dependent libraries, and execute permissions. Same CPU architecture alone does not guarantee compatibility.

**Scenario D.** A release build has no local variable names in debug info yet runs normally. Is this contradictory?

**Suggested answer:** no. Many symbols used for tooling and debugging can be stripped without affecting the information truly needed for linking, loading, and execution.

## 15. Core Takeaways

In a program artifact:

- **Instructions** describe operations to execute.
- **Data** provides values, initial content, or resources to operate on.
- **Symbols** name and connect references to entities.
- **Metadata** describes how to organize, interpret, link, load, verify, and use the artifact.

These are **four information roles**, not four file regions that are always present or always separate. Code, data, and metadata are processed at various times; symbols may be resolved before running, at load time, or at runtime. Artifact structure is input for tools and execution environments, whereas **runtime state** also includes memory, resources, and conditions arising during execution.

Clearly distinguishing these four groups helps explain why a file containing valid code can still fail to run, why linking differs from loading, why file addresses differ from memory addresses, and why runtime behavior cannot be fully deduced from an artifact alone. These principles apply to software in general, **independent of programming language**.
