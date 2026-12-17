# Source Code, Intermediate Representation, Bytecode, and Machine Code

## 1. Why Does a Program Have Multiple Forms of "Code"?

A program can be described as human-readable text, transformed into one or more representations meant for tools, packaged into files for distribution, and finally executed as machine instructions on a CPU. These forms express the same program behavior, yet **differ in purpose, the person or component that processes them, and their degree of platform coupling**.

In the **Code and Artifacts** chapter of the **RUNTIME_FUNDAMENTALS** module, we explore four foundational concepts: **source code**, **intermediate representation (IR)**, **bytecode**, and **machine code**. This knowledge covers the **runtime of programs and software in general, independent of programming language**. A system may use one of these forms, a combination of several, or a specialized pipeline; one should not treat the way a single language operates as a rule for all software.

An important distinction is **code** versus **artifact**:

- **Code** is a representation of a program's instructions, operations, or logic. Code may appear as characters, in-memory data structures, or byte sequences.
- **Artifact** is a concrete output of building, compiling, linking, or packaging: source files, object files, executables, bytecode packages, libraries, resources, symbol maps, etc. An artifact may contain code, data, or both.
- **Execution** is the activity that causes represented operations to produce actual behavior. A CPU only executes **machine instructions of the ISA that the CPU supports**; when a system says it is "running bytecode" or "running source code", there is always software or an execution mechanism that ultimately uses machine instructions on hardware.

### Quick-Look Table

| Form | Primary Goal | Direct Processor or Consumer | Platform Dependency |
|---|---|---|---|
| **Source code** | Express intent and algorithms for developers and processing tools | Parser, compiler, interpreter, analysis tools | Can be independent or depend on APIs, libraries, environment |
| **IR** | Representation suited for analyzing, optimizing, and transforming code | Compiler passes, optimizer, backend | Depends on design: some IRs are close to source code, others close to machine instructions |
| **Bytecode** | Instruction representation for a defined virtual machine or execution model | Compatible interpreter, VM, JIT compiler, or AOT compiler | Usually abstracts away the CPU, yet still depends on specification and runtime |
| **Machine code** | Binary instructions understood directly by the CPU | CPU core supporting that ISA | Tied to ISA and hardware features; products using machine code are also constrained by ABI/OS |

**There is no mandatory order** of "source → IR → bytecode → machine code" for every program. Bytecode can be a specialized form of IR, or be further compiled into machine code; a compiler can also emit machine code directly from IR without generating bytecode. These relationships will be analyzed in each section.

## 2. Source Code: Expressing a Program Before Execution

### 2.1. What Is Source Code?

**Source code** is content used to describe a program's logic or behavior in the syntax of a programming language, a domain-specific language, or another input notation. Source code is usually text, though some environments store or edit program structures in their own ways. The example below is **language-independent pseudocode**:

~~~text
function calculate_total(a, b):
    total = a + b
    return total
~~~

In this form, humans can easily recognize the function name, parameters, and intent to add two values. However, the CPU does not inherently understand the words "function", "total", or indentation syntax; they need to be understood and carried out by a tool, or converted into an executable form.

A text file in a project is not necessarily **executable source code**. It may simply be documentation, a template, configuration, or data. Conversely, a system may **generate source code** from a high-level description, and the generated code is still source code to the subsequent compilation stage. How a file is used in the pipeline matters more than its filename extension.

### 2.2. Information That Can Exist in Source Code

Source code may contain readable names, comments, module structure, type information, high-level expressions, error-handling constructs, or business-domain rules. When transformed into lower-level forms, some information meant only for reading and building the program may be stripped or transformed. For instance, a programmer's variable names may not exist in their original form inside an optimized executable.

This does not mean compilation tools always discard all high-level information. They can also generate **debug symbols**, **source maps**, or metadata that maps running code back to source locations. Which information is preserved depends on the tools and build configuration.

### 2.3. How Does "Running Source Code" Actually Happen?

When a user launches a source code file using a tool, there are several possibilities:

1. The tool **parses and executes** parts or constructs of the program using an interpreter.
2. The tool **translates to IR/bytecode** and executes the new representation using an interpreter or VM.
3. The tool **compiles to machine code** before starting the main work, or compiles needed parts while running.
4. The tool **combines** several of the above approaches depending on the code segment.

Even in the first case, the CPU still executes the machine instructions of **the interpreter itself**, and the interpreter implements the semantics of the constructs in the source code. Therefore, "running source code directly" is a phrase from the **user's perspective**, not a statement that the CPU reads text characters and treats them as machine instructions.

## 3. IR: Intermediate Representation for Analyzing and Transforming Programs

### 3.1. Where Does IR Sit in the Pipeline?

**Intermediate representation (IR)** is a program representation used by a compiler or processing tool between transformation steps. Many compilers neither optimize directly on source-code characters nor rush to emit machine instructions. They use IR to reflect key operations in a more convenient structure.

For example, an addition in source pseudocode:

~~~text
total = a + b
~~~

Can be transformed into a **hypothetical IR**:

~~~text
v1 = READ a
v2 = READ b
v3 = ADD_INTEGER v1, v2
WRITE total, v3
~~~

This is **not a standard IR syntax** of any specific tool. It only illustrates breaking a high-level expression into operations that a compiler can easily analyze. A real compiler might choose a graph, three-address code, SSA, expression trees, or another representation; it might also omit READ/WRITE steps if values already reside in an internal storage form.

### 3.2. What Is IR Designed For?

Depending on the tool, IR helps:

- **Normalize** diverse constructs into a smaller set of operations with fewer variants.
- **Analyze control flow**: conditional branches, loops, entry and exit points.
- **Analyze data flow**: where values are produced, where they are used, and whether a computation is still needed.
- **Optimize**: constant folding, dead code elimination, branch simplification, call inlining, or loop optimization when valid.
- **Decouple frontend and backend**: the frontend handles input semantics; the backend selects instructions and conventions for the target architecture.
- **Serve as input for other steps**: static analysis, verification, measurement, program instrumentation, or code generation for multiple architectures.

Optimization example on a hypothetical IR:

~~~text
Before:
    v1 = MUL_INTEGER 6, 7
    v2 = ADD_INTEGER v1, 5
    RESULT v2

After constant folding (if semantics allow):
    RESULT 47
~~~

This is an example of **constant folding**: precomputing an expression when values and operation rules are already determined. For operations with overflow, exceptions, or side effects, the compiler must preserve the system's exact semantics; it cannot arbitrarily replace any expression with a number.

### 3.3. High-Level IR and Low-Level IR

Not all IRs share the same level of abstraction:

| Characteristic | Relatively High-Level IR | Relatively Low-Level IR |
|---|---|---|
| Typical constructs | Functions, branches, loops, types, or domain operations | Simple operations, load/store, virtual registers, ISA-adjacent instructions |
| Purpose | Semantic analysis and program-level optimization | Preparing register allocation, instruction selection, and machine code generation |
| Target dependence | May not yet be tied to a specific CPU | Often carries more target-architecture information |

A pipeline may use multiple IR layers to progressively reduce abstraction (**lowering**). Not every layer is written to a file; many IRs exist only in the memory of the compiler process. When IR is serialized to a file, that file becomes **a build artifact** that can be stored, transferred, or inspected.

### 3.4. Is IR Bytecode?

**Not by default.** "IR" refers to an **intermediate role** during code processing; "bytecode" usually refers to a **specific instruction representation** meant for a virtual machine or compatible execution engine. A bytecode format **can simultaneously be an IR** if a compiler uses it as an intermediate form. However, many tree, graph, or SSA IRs are not bytecode; conversely, bytecode distributed as a final product for a VM may not be an intermediate form in the project's organization.

Therefore, a more accurate question is: **what is this representation used for, and who is responsible for processing it?**

## 4. Bytecode: Instructions for a Virtual Execution Model

### 4.1. What Is Bytecode?

**Bytecode** is a representation consisting of encoded directives following a convention that a **virtual machine (VM)**, interpreter, or subsequent compiler can understand. The name "bytecode" originates from instruction models encoded in bytes, though actual instruction lengths and formats need not be one byte per instruction.

Instead of instructions like "add x86-64 registers", bytecode may define abstract operations like "load constant", "read local variable", "add two integers", or "call function". The **virtual instruction set** and its format are defined by a bytecode system; a physical CPU does not automatically understand that instruction set.

### 4.2. Stack-Based Bytecode Example

Suppose a **hypothetical** virtual machine has an *operand stack* and the following instructions:

~~~text
LOAD_LOCAL a       ; push value of variable a onto operand stack
LOAD_LOCAL b       ; push value of variable b onto operand stack
ADD_INT            ; pop top two elements, add them, and push result
STORE_LOCAL total  ; pop top element, store into total
~~~

The progression can be illustrated as:

| Instruction | Operand stack after instruction |
|---|---|
| Initially | Empty |
| LOAD_LOCAL a | [a] |
| LOAD_LOCAL b | [a, b] |
| ADD_INT | [a + b] |
| STORE_LOCAL total | Empty; variable total receives the result |

These are **illustrative opcodes, not belonging to a specific VM or bytecode standard**. When the virtual machine executes `ADD_INT`, it uses the runtime's own machine instructions to fetch operands, perform addition according to language/VM rules, and store the new state.

Not all bytecode uses an operand stack. Some virtual machines use a **register-based VM**: instructions directly specify source and destination locations, such as a hypothetical instruction `ADD_INT r3, r1, r2`. These "virtual registers" **are not necessarily physical CPU registers**; the interpreter or JIT is responsible for mapping them during execution.

### 4.3. Ways to Execute Bytecode

| Approach | What Happens |
|---|---|
| **Bytecode interpretation** | The interpreter/VM reads each virtual instruction or group of instructions and carries them out using the interpreter's machine code |
| **JIT (just-in-time compilation)** | While the program is running, the runtime converts part of the bytecode/IR into machine code and executes the generated code |
| **AOT (ahead-of-time compilation)** | A compiler converts bytecode into machine code before the corresponding program segment is run |
| **Hybrid** | The runtime starts with interpretation, passes hot segments to JIT, or uses parts that were AOT compiled |

Key takeaway: bytecode **does not equate to interpretation**. It is a **form of representation**; interpretation, JIT, and AOT are **ways of processing that representation and choosing when conversion happens**.

### 4.4. Is Bytecode Portable?

A bytecode format defined independently of any ISA can allow the same artifact to run on multiple devices **if** each device has a compatible runtime. This portability comes from the **bytecode specification and how the runtime implements it on each platform**, not from the filename extension itself.

Runnability also depends on:

- The bytecode version and instruction set supported by the VM.
- The libraries, system APIs, permissions, and resources the program requires.
- Compatibility when bytecode references libraries containing native code.
- The program's assumptions about the operating system, data layout, or environment.

Bytecode defined only for **an internal VM** might not work on another VM, even if both are called "virtual machines". "Portable" must always be paired with the question: **portable across which compatible environments?**

## 5. Machine Code: Instructions the CPU Understands per ISA

### 5.1. Characteristics of Machine Code

**Machine code** is a sequence of binary instructions encoded according to an **instruction set architecture (ISA)**. ISAs such as x86-64, AArch64, and RISC-V specify the instruction set, architectural registers, and execution semantics supported by a corresponding processor.

To illustrate, the same integer addition can have different assembly syntax:

~~~asm
; x86-64, Intel syntax: add ebx to eax, result goes into eax
add eax, ebx

; AArch64: compute x1 + x2 and write result to x0
add x0, x1, x2
~~~

These two lines are **isolated assembly examples** for two ISAs, not a complete program. **Assembly** is a human-readable symbolic form for machine instructions; **machine code** is how those instructions are actually encoded as bytes. An assembler can convert assembly into corresponding machine code. Differences between two ISAs lie not only in register naming, but also in **opcodes, encoding formats, and architectural rules**.

### 5.2. Is Machine Code Alone Enough to Run a Program?

A sequence of bytes containing valid CPU instructions **is not necessarily a launchable program file**. Operating systems typically require packaging information: code and data regions, an entry point, access permissions, linking information, library dependencies, and a format recognized by the loader.

Distinctions:

| Artifact | Description | Can Be Launched Directly? |
|---|---|---|
| **Object file** | Contains machine code, data, symbols, and linking metadata; references are often not yet fully resolved | Typically **not yet** |
| **Executable** | Packaged so the target environment's loader can load it and begin execution | **Yes**, if format/ISA/ABI match and dependencies are satisfied |
| **Shared library** | Shared code/data linked or loaded by another program | Typically **not** launched as a standalone application |
| **Raw machine code** | Raw machine instruction bytes without executable structure | Cannot by default be handed to an OS loader to run |

Common formats include **ELF** on many Unix/Linux systems, **PE/COFF** on Windows, and **Mach-O** in the Apple ecosystem. Having the same ISA **does not guarantee** a binary works on every operating system: beyond CPU architecture, an artifact also depends on **ABI**, libraries, OS interfaces, and loading mechanisms.

The **ABI (application binary interface)** specifies critical binary contracts such as how arguments are passed in function calls, register preservation rules, data layout, and linking conventions. If two pieces of code use the same ISA but incompatible ABIs, cross-calling between them can fail even though the CPU understands the instructions.

### 5.3. When Is Machine Code Generated?

- **AOT:** generated by a compiler/assembler before the code segment needs to run. The output can be stored in an object file, executable, or shared library.
- **JIT:** generated while the program is running, typically placed in managed executable memory regions with appropriate permissions.
- **Machine code of an interpreter/VM:** also generated ahead of time or JIT-compiled depending on how the runtime itself is distributed; it implements the semantics of the application's source code/bytecode.

"Native code" describes **machine code targeted at the destination hardware environment**; it does not uniquely specify when the code is generated. JIT-generated code can also be native machine code.

## 6. Comparing the Four Forms on the Same Computation

Consider a common intent: **take two integers, add them, and store the result**. Below are four views of the same task, simplified to clarify their roles:

### Step 1 — Source Code (Pseudocode)

~~~text
total = a + b
~~~

At this level, the program states **what it wants to compute**, without specifying which CPU, which registers, or which binary encoding sequence to use.

### Step 2 — A Hypothetical IR

~~~text
v0 = GET_VALUE a
v1 = GET_VALUE b
v2 = ADD_INT v0, v1
SET_VALUE total, v2
~~~

IR expresses data flow as analyzable steps. The compiler can optimize, alter, or eliminate steps when it can prove semantics remain unchanged.

### Step 3 — A Hypothetical Bytecode for a Stack VM

~~~text
LOAD_LOCAL a
LOAD_LOCAL b
ADD_INT
STORE_LOCAL total
~~~

The VM can **interpret** these directives, or another compiler can translate them into machine code. The `ADD_INT` instruction is a **virtual instruction** in this example, not a specific CPU opcode.

### Step 4 — Pseudo-Assembly Close to Machine Code

~~~asm
LOAD  R1, [a]
LOAD  R2, [b]
ADD   R3, R1, R2
STORE [total], R3
~~~

The symbols `LOAD`, `STORE`, `R1`–`R3` here are **pseudo-assembly**; the syntax is not universally valid across CPUs. A compiler emitting real machine code must select instructions, registers, and conventions according to the **target ISA/ABI**. Each instruction is encoded into bytes that a compatible CPU can decode.

**Caveat about the example:** these four snippets share only **the same high-level intent**; they do not prove that every addition in every system has these exact steps. An optimizer might keep all values in registers, precompute a constant result, or eliminate memory writes altogether. Furthermore, overflow semantics, data types, and side effects must be preserved per the language/runtime contract.

### What Is Preserved and What Changes?

| Property | Source Code | IR | Bytecode | Machine Code |
|---|---|---|---|---|
| Human-readable variable names | Usually present | May remain or be replaced by temporary names | May become an index/slot or metadata | Not required to remain |
| High-level expression structure | Present | May be lowered into smaller operations | Depends on the virtual instruction set | Typically lowered into concrete instructions |
| Target CPU | May be unspecified | May be unspecified or partially specified | Usually follows VM; exceptions exist | Must match ISA |
| Direct CPU execution | No | Not in the usual IR sense | No, unless specialized hardware support exists | Yes, if CPU supports ISA and runtime conditions match |
| Further processing needed | Parser/compiler/interpreter | Optimizer/backend/interpreter depending on system | Interpreter/JIT/AOT/VM | Loading, mapping, runtime management, then execution |

## 7. Common Execution Pipelines

The model below emphasizes **selectable paths**:

~~~mermaid
flowchart TB
    S["Source code"] --> C["Frontend: parsing, translation"]
    C --> IR["IR (may have multiple layers)"]
    IR --> AOT["AOT backend"]
    AOT --> OBJ["Native object / executable"]
    OBJ --> OS["OS loader"]
    OS --> CPU["CPU executes machine code"]

    C --> BC["VM bytecode"]
    BC --> INT["Interpreter / VM"]
    INT --> CPU
    BC --> JIT["JIT: emit machine code at runtime"]
    JIT --> CPU
    BC --> AOTBC["AOT: compile bytecode to machine code before running"]
    AOTBC --> OBJ
~~~

This diagram **illustrates possibilities**, rather than asserting every piece of software uses every node. An interpreter can read source code directly, a backend can emit machine code without bytecode, a VM can execute code in an environment that does not use an OS loader as drawn, and a system can use both AOT and JIT.

### 7.1. AOT Pipeline Producing a Native Executable

~~~text
Source → Parser/Compiler → IR (if any) → Machine code/Object
                                              ↓
                                          Linker
                                              ↓
                                        Executable
                                              ↓
                                       OS loader → CPU
~~~

The key focus is that **machine code generation is completed before running**. At launch, the OS loader and runtime components prepare the address space, libraries, and resources. AOT does not mean no runtime is needed.

### 7.2. Direct or Bytecode Interpretation Pipeline

~~~text
Source ──→ Interpreter ───────────────┐
                                     ├──→ Interpreter's machine code runs on CPU
Source → Compiler → Bytecode → VM ───┘
~~~

In this form, the interpreter/VM is responsible for "reading an abstract operation and implementing it using the runtime's own machine instructions." The CPU does not read bytecode as hardware instructions.

### 7.3. JIT Pipeline

~~~text
Source / IR / Bytecode
          ↓
     Runtime/JIT
          ↓
Machine code generated at runtime
          ↓
         CPU
~~~

JIT can specialize or optimize frequently executed segments based on observations made during execution, in exchange for the cost of code generation and code management. Not every JIT system has to start from bytecode, and not every runtime with a JIT compiles every piece of code.

### 7.4. A System Can Contain Multiple Forms Simultaneously

An application can be distributed as **bytecode**, use a **native library** for I/O, run an **interpreter** at startup, and then **JIT-compile** hot functions. Within the same process, bytecode, internal IR, machine code in shared libraries, JIT-generated machine code, plus data and metadata can all coexist.

Therefore, the question "what code form does the application run?" should be made concrete: **"which component, at which stage, is represented and executed in which form?"**

## 8. Files, Modules, and Artifacts: How Is Code Packaged?

A software product contains more than instruction sequences. The build stage can emit multiple **artifacts** with distinct roles:

| Artifact | May Contain | Common Purpose |
|---|---|---|
| **Source file** | Program text, comments, declarations | Editing, review, input to compiler/interpreter |
| **Saved IR/bitcode file** | Serialized internal representation and metadata | Cross-pass optimization, transfer between tools, or further compilation |
| **Bytecode file** | VM directives, constant pool, metadata, symbol indices | Distribution or loading into a VM, inspection/further compilation |
| **Object file** | Machine code, data, symbols, relocations | Input for linker |
| **Static library/archive** | Multiple object files or linking units | Code reuse at link time |
| **Shared library** | Native code/data plus symbol import/export info | Sharing or dynamic loading at runtime |
| **Executable** | Machine code, loader metadata, dependency info | Input file for loading/launching |
| **Debug symbols / source maps** | Mapping from addresses/instructions to function names, source lines | Debugging, stack trace analysis, profiling |
| **Deployment package/archive** | Binaries, bytecode, manifest, libraries, resources | Installing, distributing, or running the application |

**Filename extensions do not determine an artifact's nature.** Two files with the same extension can still target different architectures, format versions, or environments. When verification is needed, an appropriate tool must inspect the file's **actual header, structure, and metadata**.

### 8.1. Modules and Libraries Are Not Identical to a Single Code Form

"Module" may refer to a way of splitting source code into parts, a namespace/import unit in a runtime, or a formatted artifact unit. "Library" may be a collection of source code, bytecode, object files, or linked machine code. **Structural software naming** and **code representation form** are two orthogonal dimensions of classification.

For example, a library providing data encryption functionality may be released as **source code**, a **static library**, or a **shared library**, depending on the platform and deployment model. One should not equate "library" with a single executable file.

### 8.2. What Does the Linker Do With Object Files?

Once machine code has been emitted into object files, many referenced addresses may **not yet be fully resolved**. The linker combines units, resolves symbols, and performs or prepares position adjustments (**relocations**). Part of dynamic linking work may be completed by the loader/dynamic linker at runtime.

This explains why **having machine code does not guarantee having an executable**. Alongside instruction bytes, the system also needs an appropriate file structure and dependency relationships resolved according to the platform's mechanisms.

## 9. From Artifact to Runtime: Who Executes What Exactly?

Suppose a user launches an application. Let us separate the layers:

1. **The launcher / OS loader** accepts a compatible artifact and prepares the address space, code and data regions, libraries, stack, access permissions, and initial state.
2. If the artifact contains a **native executable**, the CPU executes the mapped machine code along with library and operating system machine instructions as needed.
3. If the artifact is **bytecode or source code for a runtime**, another executable is typically launched first to realize the interpreter/VM. The CPU executes the interpreter/VM's machine code; the application program is interpreted or compiled according to that runtime's model.
4. If the runtime has a **JIT**, new machine code can be emitted and placed in appropriate memory regions for the CPU to execute; it is simultaneously subject to memory protection rules and code-lifecycle management.
5. In every case, the program still needs runtime resources: **CPU, registers, RAM/cache, I/O, threads/processes**, and system-specific memory, error, and synchronization management mechanisms.

Loading an artifact file into RAM does not automatically turn every byte of it into "running instructions." A file may contain **headers, code, data, metadata, or debug information**. Only valid code regions executed by the corresponding CPU/runtime mechanism form the instruction execution path.

### Is Machine Code Guaranteed to Be Safe or Correct?

No. The fact that a CPU understands machine instructions **does not mean** the program is bug-free, cannot access unauthorized resources, or cannot violate environmental constraints. Access permissions, memory protection, process isolation, and runtime checks still need to be enforced.

Similarly, bytecode **is not automatically safe** merely because it uses a VM. Some VMs have *bytecode verification*, managed memory models, and sandboxes, yet **safety guarantees depend on the specification, implementation, and granted permissions**. A VM can still call native code or access I/O if the platform permits it.

## 10. Portability, Compatibility, and Performance

### 10.1. Representation Portability Does Not Equate to Application Portability

| What You Want to Move | Conditions Worth Checking |
|---|---|
| **Source code** to another system | Are the language/tooling, libraries, APIs, data assumptions, and OS supported? |
| **IR** to another compiler | Are the IR format, version, and semantics supported and compatible? |
| **Bytecode** to another VM | Does the VM understand the format, version, instructions, and libraries required by the bytecode? |
| **Machine code** to another machine | Are the ISA and CPU extensions compatible? If executable, do ABI, OS, loader, and libraries match? |

For example, even among **x86-64** executables, a Windows build may still fail to run directly on Linux because of differences in **executable format, ABI, APIs, and loader**. Even with "CPU-independent" bytecode, a file only runs on VMs that implement the compatible specification and version.

### 10.2. Does Code Form Determine Whether a Program Is Fast or Slow?

**This cannot be inferred directly from the name of the code form alone.** Some tendencies may appear:

- **AOT machine code** can reduce compilation work at startup, yet still incurs allocation overhead, I/O, OS interactions, and hardware limits.
- **Interpreters** must perform extra dispatch work for abstract instruction semantics; in exchange, they can simplify startup and support dynamic features.
- **JIT** can leverage runtime measurements and optimize hot paths; in return, it consumes time and memory to generate, store, and manage machine code.
- **Bytecode/IR** can be heavily or poorly optimized depending on the tool. Merely "having bytecode" does not indicate whether the CPU ends up executing fewer instructions.

An application can also be bottlenecked by **network, disk, memory, synchronization locks, or algorithms**, rather than its code-processing mechanism. When comparing, one must measure the actual **workload**, runtime version, startup conditions, runtime duration, memory usage, and hardware.

## 11. Recognizing Code Forms in Practice

Let us analyze three scenarios, all **independent of any specific programming language**.

### Scenario A — Compiler Releases Executables for Two Architectures

A product is developed from the same source logic, then built in two versions: for **Linux x86-64** and **Linux AArch64**.

~~~mermaid
flowchart TD
    S["Application source code"] --> C["Compiler + IR + optimization"]
    C --> X["Emit x86-64 object/machine code"]
    C --> A["Emit AArch64 object/machine code"]
    X --> LX["Link ELF x86-64 executable"]
    A --> LA["Link ELF AArch64 executable"]
    LX --> RX["Linux x86-64 loader + CPU"]
    LA --> RA["Linux ARM64 loader + CPU"]
~~~

This is an example of **AOT machine code generation**. Both executables can perform the same logic yet **contain different machine instructions**. If the build also emits object files or debug symbols, those are also artifacts of the product, though not necessarily launched directly by the user.

### Scenario B — Distributing Bytecode for a VM

A system translates source code into bytecode, then distributes the bytecode and requires target machines to have a compatible runtime installed.

~~~text
Source → Compiler → Bytecode package
                         |
                         v
                VM on each platform
                         |
              Interpreter / JIT / AOT
                         |
                  Machine code → CPU
~~~

Bytecode is reused across environments when **runtimes support the same specification**. Still, an incompatible native dependency or a missing system API can prevent the application from running.

### Scenario C — A Program Described as "Running From Source"

A user runs a command on a source file and receives output immediately. What is observed **is not enough** to determine whether the system:

- Reads and interprets the source code directly.
- Compiles the source code to bytecode and interprets it.
- Compiles or JITs source/IR into machine code right during execution.

One must inspect technical documentation or how the tool operates to draw conclusions. The run command's name, the file extension, and the "no manual build needed" experience **do not prove** the platform lacks a compilation step.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Source code is what the CPU reads to execute." | The CPU reads ISA **machine instructions**; source code requires an interpreter/compiler or an appropriate conversion mechanism. |
| "IR and bytecode are the same thing." | Bytecode **can** be a type of IR, but many IRs are not bytecode, and bytecode can be a distribution artifact. |
| "Bytecode is always interpreted." | Bytecode can be interpreted, JIT-compiled, or AOT-compiled. |
| "Bytecode is always portable and safe." | Portability/safety depend on VM specification, version, libraries, permissions, and implementation. |
| "Machine code is a single format across all CPUs." | Machine code is tied to a specific ISA; x86-64 and AArch64 have different instruction sets and encodings. |
| "Assembly is the exact byte sequence run on the CPU." | Assembly is a **symbolic form**; an assembler converts valid directives into machine code. |
| "Having machine code in an object file means it can run immediately." | Linker/loader processing, executable structure, and dependencies may still need to be resolved. |
| "Machine code is always generated before running." | A JIT can generate machine code at runtime. |
| "Having a native executable means no runtime is needed." | The program still needs a loader, OS, or services/runtime libraries depending on how it was built. |
| "Decompiling a binary recovers the exact original source code." | It can reconstruct a semantically similar representation, but original structure, names, comments, and many design choices are typically lost. |
| "A file extension is enough to determine the target CPU." | One must inspect headers, file format, metadata, ABI, ISA, and dependencies. |

## 13. Questions to Ask to Understand Any Execution System

When encountering a new software system, instead of merely asking "is it compiled or interpreted?", determine step by step:

1. **What is the tool's input?** Source code, IR, bytecode, a declarative model, or a pre-built artifact?
2. **What transformation steps exist?** Parser, optimizer, compiler, assembler, linker, serializer, or VM loading step?
3. **What code form does each step produce?** In-memory IR, bytecode file, object file, machine code in an executable, or JIT machine code?
4. **Which form is distributed?** Must source code, a VM, libraries, or per-platform artifacts be shipped?
5. **Who executes the instructions?** Does the CPU run application machine code directly, or run the interpreter/VM's machine code to process abstract instructions?
6. **When is machine code generated?** Before deployment, at startup, or after the runtime observes execution behavior?
7. **Which compatibility conditions must be satisfied?** ISA, ABI, OS, bytecode version, VM, APIs, libraries, permissions, and resources?

These questions separate **program representation**, **artifact generation workflow**, and **runtime execution mechanism**.

## 14. Connecting the Big Picture

**Source code** expresses logic in conventions convenient for humans and tools. **IR** provides a medium for compilers to analyze, optimize, and transform code. **Bytecode** defines instructions that a virtual machine or subsequent compilation step can process. **Machine code** consists of binary instructions that a CPU supporting the corresponding ISA can execute.

The key connecting insight is: **each term describes only a kind of representation, and does not by itself dictate the entire path to the CPU**. A program may pass through multiple IRs, skip bytecode altogether, ship AOT machine code, or emit machine code via JIT at runtime. Distributed artifacts may contain code, metadata, and data; the operating system and runtime still need to load them, allocate resources, link dependencies, and orchestrate execution.

Understanding these boundaries helps read software architectures accurately, explain why an artifact is incompatible with a target environment, distinguish build time from run time, and choose deployment strategies without depending on the name of any specific programming language.
