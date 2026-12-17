# Relationship Between Artifact Contents, Target Architecture, and Runtime Environment

A program file can be built cleanly, copied intact to another machine, yet still **fail to run on that machine**. The reason need not be an algorithmic bug. The file's contents might describe instructions for a different processor, use a format the operating system does not recognize, require an uninstalled execution engine, or depend on services absent in the new environment.

To analyze such cases, distinguish three tightly linked factors:

1. **Artifact contents:** the actual bytes, structures, instructions, data, and metadata produced or distributed.
2. **Target architecture/platform:** the set of capabilities and conventions an artifact was designed to use, especially machine instruction set, binary interface, and product format.
3. **Runtime environment:** the actual hardware, operating system or firmware, loader, execution engine, libraries, configuration, and permissions where the program operates.

Within the scope of **RUNTIME_FUNDAMENTALS**, this relationship applies to **programs and software in general**, **not tied to any specific programming language**. We need to understand **what an artifact requires** and **whether the environment can meet those requirements**, rather than relying solely on filenames or extensions.

## 1. What Does a Software Artifact Contain?

### 1.1. An Artifact Is a Stored or Distributed Product

A **software artifact** is a concrete output of development, building, packaging, or distribution: executable, library, bytecode, distributed executable source code, installer package, container image, data, or configuration. Not every artifact can be executed directly.

| Artifact Type | Typical Contents | What Is Needed to Use It |
|---|---|---|
| **Machine-code executable** | Machine instructions, data, symbol tables or link info, format and architecture metadata | Compatible loader, capability to execute relevant instruction set, and required dependencies |
| **Precompiled library** | Machine code or intermediate code plus usage interface | Calling program, linking/loading mechanism, compatible binary conventions |
| **Bytecode / intermediate code** | Instructions for a defined virtual machine or execution model | Corresponding execution engine, interpreter, or compiler |
| **Scripts / text code files** | Text expressing instructions or program structure | Interpreter, compiler, or processor supporting the format and semantics |
| **App package / installer** | One or more executable components, libraries, resources, and metadata | Install, extract, load, or launch mechanism; sometimes requires picking platform variants |
| **Container image** | Layered filesystem, metadata, packaged program and dependencies | Compatible container platform, OS kernel and architecture capable of running internal components |
| **Data / config resources** | Images, templates, data tables, connection config, parameters | Program or tool capable of reading and interpreting the exact format |

A file named **program**, **app**, or **main** does not tell you what kind of artifact it is. Renaming a file extension does not turn bytecode into machine code or turn an executable for one platform into an executable for another.

### 1.2. Separate Three Layers of Information in an Artifact

For an executable artifact, envision:

~~~text
┌──────────────────────────────────────────────────────────────┐
│ ARTIFACT                                                     │
├──────────────────────────────────────────────────────────────┤
│ 1. Program contents                                          │
│    Machine code / bytecode / source text, data and constants │
├──────────────────────────────────────────────────────────────┤
│ 2. Structure and descriptive info                            │
│    Format, entry point, segments, dependency tables, metadata│
├──────────────────────────────────────────────────────────────┤
│ 3. Bundled components (if any)                               │
│    Libraries, resources, default config, helper files        │
└──────────────────────────────────────────────────────────────┘
           │
           ▼
Environment must recognize, load, and execute contents properly,
while supplying capabilities requested by the artifact.
~~~

Not every format organizes into three physical regions as drawn. The diagram highlights three **kinds of information** to look for. A binary file may embed a dynamic loader path and library list; a text code file may contain no CPU architecture info; an app bundle may keep libraries in separate files.

Key insight: **instruction code is only one part of runnability**. Info on how to load, interfaces the code calls, data to open, and execute permissions can all shape the outcome.

## 2. Target Architecture Consists of Multiple Requirement Layers

The term **target architecture** often evokes the CPU, yet when building or distributing a program, *target* can encompass a broader combination. Clarify which layer is being referenced.

### 2.1. ISA: The Processor's Machine Instruction Set

**Instruction Set Architecture (ISA)** specifies the machine instructions a processor can execute, along with rules on registers, instruction encoding, and behavior. Common ISA families include **x86-64**, **AArch64 (ARM64)**, and **RISC-V**. A file containing machine instructions for one ISA generally **cannot be directly executed by a CPU using another ISA as though the instructions were equivalent**.

Points to distinguish:

- **ISA** is the instruction interface observed by software.
- **Microarchitecture** is how a specific processor implements the ISA; two CPUs can implement the same ISA yet differ in pipelines, caches, and performance.
- **CPU extensions/features** are capabilities added beyond the baseline of an ISA family. A program requiring an extension instruction unsupported by the running CPU can still fault, even when both are called "x86-64."

Some instructions may be usable only at high privilege levels. Hence, **ISA compatibility does not automatically mean an application is allowed to run every instruction**; platform privilege and protection mechanisms also apply.

### 2.2. ABI: Binary-Level Interaction Conventions

**Application Binary Interface (ABI)** describes rules enabling compiled components to interact properly, for example:

- How arguments and return values pass via registers or memory.
- Which registers must be preserved across function calls.
- Data layout, memory alignment, and representation of certain value types.
- Symbol naming and binary linking rules.
- Interface for calling into the OS or baseline libraries, depending on ABI scope.

Two files can share the **same ISA** yet remain **ABI-incompatible**. Combining them or running in a mismatched platform can fail at loading/linking, or cause broken behavior when passing data and calling functions.

There is no **single universal ABI** for every program using a CPU family. The ABI depends on operating system, build tools, architecture, and conventions of participating components.

### 2.3. File Format and Loading Mechanism

To execute machine code, the environment usually needs to read a format understood by the **loader**, for instance:

| Common Format | Typical Usage Context | Notes |
|---|---|---|
| **ELF** | Many Unix-like systems, Linux, and embedded environments | An ELF file can still target different ISAs, ABIs, or environments. |
| **PE** | Windows platforms | Identical filename extension does not guarantee all PE builds run on the same CPU or OS version. |
| **Mach-O** | Apple systems | Can hold code for a specific architecture or participate in a multi-architecture fat package. |
| **Raw binary / firmware image** | Some embedded systems or specialized boot stages | Often needs a mechanism knowing exact addresses and load steps; may lack metadata for an OS to auto-run. |

These are **examples of format families**, not a one-to-one mapping between formats and operating systems. One platform may support multiple formats or compatibility layers, and the same format may be used across multiple environments.

Machine instructions may match the ISA yet the file still fail to load because **format**, **entry point**, **segment layout**, **requested loader**, or **linking rules** are incompatible.

### 2.4. The Concept of "Target" When Building

In the build workflow, distinguish:

| Term | Meaning |
|---|---|
| **Build machine / build host** | Machine running tools that create the product. |
| **Target architecture / target platform** | Architecture and platform the product is built to run on. |
| **Runtime host** | Actual machine or environment where the artifact is executed. |

An x86-64 build machine can generate machine code for ARM64 via **cross-compilation**. That does not mean the x86-64 CPU can directly run the newly created ARM64 file. It only means **build tools emitted code for a target different from the build host**.

Conversely, CPU-ISA-independent bytecode can be produced on many machine types and then executed by a **suitable engine** on different platforms. That independence remains conditional: engine version, supported features, and external services must satisfy program needs.

## 3. What Must the Runtime Environment Provide?

A helpful mental model views the runtime environment as a stack of layers with distinct jobs:

~~~text
                         PROGRAM / ARTIFACT
                                   │
                 ┌─────────────────┴─────────────────┐
                 │                                   │
         Native machine code             Bytecode / text code
                 │                                   │
       Loader and linker                   Supporting engine
       matching format                    (VM / interpreter /
                 │                         compiler if needed)
                 └─────────────────┬─────────────────┘
                                   │
                     Libraries, APIs, config,
                     data, and access permissions
                                   │
                         Operating system /
                         firmware (if any)
                                   │
                     Hardware or virtualized
                       platform provided
~~~

Layers are drawn by **function**, not as a mandatory layout for every system. Native machine code can also be emitted from bytecode at runtime. A bare-metal system may omit an OS; an execution engine may be embedded inside the app; virtualization may place another layer beneath the OS.

Conditions that must typically be met include:

1. **Recognition:** environment knows the artifact's format and which loader or engine to use.
2. **Instruction execution:** hardware or an emulation/compilation tool can carry out required instructions.
3. **Interface compatibility:** ABI, APIs, and linking or data conventions meet requirements.
4. **Dependency availability:** matching libraries, services, execution engine, data files, and versions exist.
5. **Operational readiness:** permissions, configuration, devices, memory, and resources match workload needs.

These are **coordinating conditions**, not a list of five steps always occurring sequentially. Some conditions are checked before startup; some surface only after the program runs and hits a specific code path.

## 4. Three Paths From Artifact to Execution

### 4.1. Path A: Machine Code Built for a Specific Target

~~~text
Source code / program representation
             │
       Compiler or machine-code
         generation tool
             │
             ▼
    Machine-code artifact with:
    ISA + ABI + format + dependencies
             │
             ▼
    Target platform accepts and loads
             │
             ▼
    CPU executes machine instructions
~~~

Example: a tool is built into an executable for **Linux on x86-64**. Moved to a **Windows on x86-64** machine, the CPU family may match, yet file format, ABI, and system interfaces are not automatically compatible. Moved to **Linux on ARM64**, an ISA difference is also added.

This is why saying "the new machine also has a 64-bit CPU" **is insufficient** to assert a file can run. 64-bit address width does not substitute for **ISA family**, format, and ABI.

### 4.2. Path B: Bytecode and an Intermediate Execution Engine

~~~text
Source code / program representation
             │
       Emit bytecode or IR
             │
             ▼
  Artifact in virtual instruction set
             │
             ▼
       Matching execution engine
         ├─ interpret instructions
         ├─ compile to machine code before run
         └─ emit or optimize machine code at runtime
             │
             ▼
     Program runs on current environment
~~~

**Bytecode is not necessarily CPU machine code.** The execution engine understands its semantics and realizes those semantics via mechanisms on the running machine. Hence a bytecode format can support multiple CPU architectures **if a compatible engine exists on each platform**.

Still, the same bytecode can fail elsewhere due to **VM version incompatibility**, **platform-specific API requirements**, missing **libraries**, or assumptions about **paths, devices, permissions, or configuration**. Never equate "bytecode" with "runs everywhere."

### 4.3. Path C: Text-Form Code Processed by Tools

A text-form artifact can be read by an interpreter or compiler at launch time:

~~~text
Text file holding program description
             │
             ▼
      Appropriate processor
    (parser, interpreter, or compiler)
             │
             ▼
    Execute program operations
             │
             ▼
    Use libraries, APIs, system resources
~~~

Text files typically **do not directly embed CPU instructions to execute**, yet **the file's processor** is software that must itself match the runtime environment. The program itself may also invoke architecture-dependent native components or OS-specific APIs.

If the system cannot find the needed processor, the program fails to start even when text contents are completely valid. Conversely, having the right processor version does not guarantee runtime dependencies and resources are complete.

## 5. Example Matrix: Same Artifact, Different Outcomes

| Artifact or Assumption | Runtime Environment | Possible Outcome and Reason |
|---|---|---|
| Native file for Linux x86-64 | Linux x86-64 supporting matching ABI and dependencies | **Can run**, if format, libraries, permissions, and resources match. |
| Same Linux x86-64 native file | Standard Windows x86-64 without compatibility layer | **Usually fails directly**: same CPU family, yet interfaces and loading mechanisms differ. |
| Same Linux x86-64 native file | Linux ARM64 without emulation or translation | **Cannot run directly** due to different ISA. |
| Native ARM64 file requiring extended CPU feature | ARM64 machine lacking that feature | May **fail on certain instructions**, despite same ISA family. |
| Bytecode for required VM version | Machine with supporting engine and dependencies | **Can run** even if machine CPU ISA differs from build machine. |
| Same bytecode | Machine with engine version lacking required opcodes/features | **May be rejected or fail** at verification, loading, or execution. |
| Text code file | Machine lacking suitable processor | **Cannot execute as intended** without installing/supplying matching tool. |
| Container image holding x86-64 native file | ARM64 host with container engine only, no matching emulation | **Cannot automatically run** x86-64 machine code merely by placing it in a container. |

Each outcome states **a likelihood given the stated conditions**, not a rigid prediction for an arbitrary machine. Compatibility layers, emulators, binary translators, virtual machines, or multi-arch packages can alter real-world cases. When present, explicitly state **which component provides the compatibility**.

## 6. Artifacts and Dependencies: How Far Does Packaging Reach?

### 6.1. Static Linking vs. Dynamic Linking

A native program can use functionality from libraries. In a simple model:

- **Static linking:** needed library code is merged into the executable product during a build stage.
- **Dynamic linking:** the artifact retains info to load or link matching libraries at launch or while operating.

Static linking can reduce separate library installs, yet **does not automatically make a file independent of ISA, ABI, OS, devices, or configuration**. Nor does it necessarily embed every dependency; an app may still need data files, network services, system permissions, or components loaded dynamically later.

Dynamic linking enables library sharing and independent updates, bringing requirements on **versions**, **ABI**, load locations, and compatibility. Even with identical library names, changing binary interfaces or API behavior can cause failures.

### 6.2. Dependencies Are Not Only Libraries

Consider a program tasked with generating reports. It may need:

| Dependency | Example | Potential Failure |
|---|---|---|
| Execution engine | Matching interpreter or VM | Runtime not found, bytecode unsupported |
| Code components | Libraries, modules, plugins | Missing library, ABI mismatch, module fails to load |
| Data | Report templates, lookup tables, config | Cannot open file, data format differs from expected |
| Services | Databases, APIs, DNS | Connection failed, incompatible protocol |
| Permissions | Read directory, write output, use device | Access denied |
| Resources | RAM, disk space, network sockets | Out of memory, disk full, quota exceeded |
| Environment | Config variables, timezone, locale, paths | Misreads data or yields inconsistent results |

Therefore, "copied all executable files" and "fully deployed a working program" are two distinct claims.

### 6.3. Multi-Arch Images, Containers, and Virtual Machines

**Multi-architecture packages** can store multiple machine-code variants, such as one x86-64 variant and one ARM64 variant. The installer or loader picks the variant matching the target. Multi-arch support comes from **supplying sufficient variants or a translation layer**, not from machine-code bytes changing meaning on their own.

**Containers** typically package a program with dependencies inside a filesystem, yet still depend on the host OS mechanism or virtualization layer and the execution architecture of programs inside the image. They solve part of distribution/environment consistency without eliminating all platform requirements.

**System virtual machines** can carry a guest OS and emulate or virtualize hardware. If the physical system must run artifacts targeting another ISA, an appropriate emulation/translation mechanism is usually needed; saying "virtual machine" alone is insufficient to conclude cross-architecture support.

## 7. From Build Host to Runtime Host: Cross-Architecture Example

Suppose a team uses an **x86-64 build machine** to build a data-collection app for an **ARM64 device running Linux**.

~~~text
BUILD MACHINE                                TARGET DEVICE
x86-64 CPU / build machine OS                ARM64 CPU / Linux
         │                                           ▲
         ▼                                           │
Cross-compile toolchain                              │
Target: ARM64 + Linux + matching ABI                 │
         │                                           │
         ▼                                           │
ARM64 native artifact ─── distribute / install ──────┘
                                                │
                                     Loader reads artifact
                                                │
                                     ARM64 CPU runs code
                                                │
                                     App uses APIs,
                                     libraries, data
~~~

For the product to run cleanly, all must align:

1. Toolchain emits code for **ARM64 ISA** and CPU features supported by the device.
2. Executable format and **ABI** match the target Linux platform.
3. Linked libraries and components are compatible; if dynamically linked, the environment supplies needed versions.
4. OS and device grant permissions, interfaces, and resources used by the program.
5. Artifact is distributed properly and launched via the right mechanism.

If a teammate tests **that ARM64 file on the x86-64 build machine**, one cannot expect it to work out of the box. It requires a target device, an emulation/translation environment, or a separate x86-64 build.

If the product is **bytecode for a VM** instead of native machine code, the artifact build targets the **VM's instruction set/version**. Then both the x86-64 machine and the ARM64 device need **compatible execution engines**, and APIs/dependencies used by the app must exist in both environments.

### Changing the File Without Changing Source Code Can Still Alter Runtime Requirements

Suppose the same source code and algorithm are built into three products:

~~~text
                          SAME PROGRAM LOGIC
                                   │
                ┌──────────────────┼──────────────────┐
                │                  │                  │
             Build A            Build B            Build C
                │                  │                  │
                ▼                  ▼                  ▼
          Native x86-64      Native ARM64       Bytecode VM
            Linux              Linux             version N
                │                  │                  │
                ▼                  ▼                  ▼
         Loader/ABI and     Loader/ABI and     VM engine,
         x86-64 CPU         ARM64 CPU          libraries/APIs
~~~

**Compatibility attaches to the actual delivered product**, not merely to source code or project name. Changing compiler flags, toolchain versions, or linked libraries can cause a new artifact to require capabilities an older environment lacks.

## 8. Diagnosing Failures at the Right Layer

### 8.1. Symptoms and Inspection Questions

| Symptom | Layer to Check First | Guiding Question |
|---|---|---|
| System reports file is unrecognized for execution | Format / loader / ISA | What artifact type is this? Do loader and OS support its format and ISA? |
| Program or launcher processor not found | Invocation mechanism and execution engine | Is path right? Is an interpreter/VM needed? Does specified loader exist? |
| Missing library or unresolved symbol | Linking and dependencies | Do libraries match architecture, ABI, version, and search location? |
| Runs up to an operation then hits illegal instruction | ISA/CPU capability or corrupted code | Does CPU support instruction/extension? Did it jump wrongly into data or corrupt code? |
| Access denied | Permissions and environment policy | Does runner have permissions on needed files, devices, resources? |
| Starts cleanly yet cannot reach services | Operational dependencies | Are address, config, network, credentials, and protocol valid? |
| Same file works on machine A yet fails on machine B | Actual environment differences | Do architecture, OS, ABI, libraries, CPU features, config, or resources differ? |

These are **diagnostic leads**, not single-cause assertions. For example, an "illegal instruction" error can stem from an unsupported opcode **or** a memory bug causing control flow to jump to non-instruction bytes.

### 8.2. Ordered Inspection Workflow

When handed an artifact that fails to run, proceed as follows:

**Step 1 — Identify what the artifact actually is.** Inspect format and metadata with platform-appropriate tools; determine whether it is machine code, bytecode, text, library, package, or data. Never conclude from filename alone.

**Step 2 — Determine artifact requirements.** For native: inspect ISA, CPU feature level, ABI, format, and dependencies. For bytecode or text: identify required execution engine, version, APIs, and libraries.

**Step 3 — Characterize the available environment.** Note CPU/ISA and extensions, OS/firmware, loader, execution engines, libraries, permissions, config, resources, and services.

**Step 4 — Compare layer by layer.** If ISA differs, obtain a matching build or translation layer. If ABI/format differs, get a platform-matched product or compatibility layer. If runtime/libraries are missing, supply compatible versions. If permissions or data are missing, resolve corresponding operational conditions.

**Step 5 — Verify with a controlled run.** Capture actual errors and logs. After modifying environment or artifact, retest relevant features; merely launching cleanly does not prove every code path is compatible.

~~~text
       ARTIFACT FAILS TO RUN
                  │
                  ▼
       Right type / format?
             │           │
            No          Yes
             │           ▼
        Inspect      Compatible loader
        input        or runtime present?
                         │        │
                        No       Yes
                         │        ▼
                    Provide    Matching ISA/ABI/
                    processor  version/APIs?
                                  │       │
                                 No      Yes
                                  │       ▼
                             Pick right  Check libraries,
                             target /    config, perms,
                             translator  resources, data
                                             │
                                             ▼
                                    Run and observe errors
~~~

**Note:** Branches depict a practical inspection order, not mutually exclusive conditions. A product can simultaneously have the wrong ISA and missing libraries; fixing one condition may not yet suffice.

## 9. Self-Check Questions

### Question 1. Does having the same 64-bit CPU guarantee sharing executables?

**Answer:** No. One must check ISA family, CPU features, file format, ABI, OS, loader, and dependencies. "64-bit" describes only one aspect of a platform.

### Question 2. Why can an x86-64 build machine produce applications for ARM64?

**Answer:** Cross-compilation tools can **emit code targeting an architecture** different from the one the tool runs on. The build machine need not execute the resulting ARM64 artifact directly.

### Question 3. Is bytecode produced on machine A guaranteed to run on machine B?

**Answer:** Not necessarily. Machine B must have an execution engine supporting that bytecode format/version, plus APIs, libraries, and operational conditions requested by the program.

### Question 4. Does static linking let a native file run on every OS?

**Answer:** No. Static linking can embed library code inside the executable, yet does not remove ISA, ABI, loader format, permission, or remaining dependency requirements.

### Question 5. An x86-64 native file is placed inside a container image and moved to an ARM64 host. Does the container automatically translate instructions?

**Answer:** No. One must select a matching ARM64 variant or supply appropriate translation/emulation. Containers do not alter the meaning of machine code inside.

### Question 6. An app opens cleanly yet crashes when using report export. What does that indicate?

**Answer:** Conditions for **startup** may have been met, yet another execution path still lacks data files, permissions, libraries, services, or runtime features. Inspect dependencies of the failing execution path.

## 10. Mental Summary

The relationship can be remembered as a **condition formula**, not an arithmetic equation:

~~~text
Program can operate
          ⇐
Artifact is recognized and has matching execution mechanism
          +
Architecture/instruction set and interfaces are supported
          +
Libraries, APIs, data, permissions, and resources satisfy needs
~~~

The symbol above means **relevant conditions must be satisfied**, not that satisfying them guarantees logic-bug-free execution. Target architecture states which capabilities the artifact aims at; runtime environment states which capabilities **actually exist**. The artifact itself stores instructions, structure, and requirements bridging those two sides.

When asked "which machines does this file run on?", split it into three concrete questions: **What does the file actually contain? What target was it built for? Which conditions does the machine under test provide?** This analysis works for machine code, bytecode, text code, libraries, container images, and many other software forms without relying on a specific programming language.
