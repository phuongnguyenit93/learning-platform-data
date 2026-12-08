# From Source Code Through Compilation, Linking, and Loading to Running a Program

When writing `printf("Xin chào\n");` and clicking **Run**, we see a few lines appear and easily think the computer has "understood C code". In reality, human-written source code goes through many steps before the CPU executes machine instructions. A compiler checks and transforms the program, a linker combines components, the OS together with a loader sets up a process, runtime libraries initialize the environment, and finally the CPU executes instructions in coordination with memory, the OS, and I/O devices.

Not every language follows **the exact same single path**. A Java program typically goes through bytecode and the JVM; Python on CPython compiles source code into internal bytecode and runs it inside a runtime; JavaScript can be optimized by an engine using multiple techniques. Nevertheless, the concepts **code translation, dependency resolution, loading into memory, and execution** help explain how systems work.

In the **Computers and Execution** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, this lesson connects bit-level representation, algorithms, functions, memory, operating systems, networking, and databases to how a program actually runs. The central example is a C program on a Unix-like system using a standard C toolchain; differences on other platforms are explicitly marked so an illustrative workflow is not mistaken for a mandatory rule on every machine.

## Learning objectives

After this lesson, you will be able to:

1. Draw the chain **source code → preprocessing → compilation → assembly → object file → linking → executable → loading → running**.
2. Distinguish **source file**, **translation unit**, **assembly code**, **object file**, **library**, **executable**, and **process**.
3. Explain the roles of **symbols**, **definitions vs. references**, **relocation**, static linking, and dynamic linking.
4. Understand the differences among **executable format**, **machine code/ISA**, **ABI**, **OS**, and runtime.
5. Describe how the OS/loader creates a **virtual address space**, maps segments, and transfers control to the program entry point.
6. Explain why `main` is usually **not the very first instruction** of the entire process and the role of runtime startup code.
7. Connect the CPU **fetch–decode–execute** loop to function calls, memory accesses, system calls, and I/O.
8. Identify errors at each stage: **syntax/type errors, undefined references, library loading errors, runtime errors**, plus how to diagnose them.
9. Compare execution paths of **C/C++, Python, Java, and JavaScript** without forcing one rigid model onto all of them.
10. Grasp principles of testing, reproducible builds, platform portability, security, and performance analysis in a development workflow.

## 1. The big picture: from text to CPU activity

A typical path for a **C program compiled to a native executable**:

```mermaid
flowchart TD
    A["Source .c + header .h"] --> B["Preprocessing: includes, macros, conditionals"]
    B --> C["Compilation: parse, check, optimize, emit assembly"]
    C --> D["Assembly: assembly → object .o"]
    D --> E["Linking: merge objects, resolve symbols/relocations"]
    L["Libraries and startup code"] --> E
    E --> F["Executable / artifact"]
    F --> G["OS + loader: create address space, map segments"]
    G --> H["Runtime startup → main"]
    H --> I["CPU runs instructions, calls OS for I/O"]
```

Tools such as `cc`, `gcc`, `clang`, or IDEs typically act as a **driver**: invoking multiple stages behind the scenes from one command. Thus a single "Compile & Run" action may preprocess, compile, assemble, link, and launch without displaying each step.

### 1.1. Inputs, outputs, and responsibilities table

| Stage | Typical input | Typical output | Question resolved |
| --- | --- | --- | --- |
| Preprocessing | `.c` and `.h` | Expanded source code | Which lines/macros actually enter compilation? |
| Compilation | Preprocessed translation unit | Assembly or intermediate form | How are syntax, types, and semantics checked/lowered? |
| Assembly | Assembly | Object `.o` / `.obj` | How are machine code and symbol/relocation info represented? |
| Linking | Multiple objects, libraries, startup code | Executable or shared library | Where do calls to code in other units connect? |
| Loading | Executable, runtime dependencies | Process address space | Which code/data regions are mapped, and where does execution start? |
| Execution | CPU state, memory, environment | Results, I/O effects, exit status | Which instructions execute and what effects occur? |

File extensions, internal steps, and intermediate file creation **are not fixed by the C language standard**. A toolchain may merge stages, keep intermediate representations in memory, or emit machine code directly. The table shows a common **explanatory** pipeline, not a requirement that every compiler emit `.s` files.

### 1.2. Easily confused entities

**Source code** is input data to translation tools. An **executable file** is a structured artifact, typically holding machine code and metadata. A **process** is a live execution instance with state, resources, and an OS-managed address space. One executable can launch **multiple separate processes**; deleting the executable file does not immediately kill processes already running it.

## 2. Running example: a C program computing learning progress

We separate calculating the completion ratio from printing the result. Suppose the app has three **code files described in the lesson**; these are examples only, not a request to create extra files in a workspace.

### 2.1. Interface declaration — `progress.h`

```c
#ifndef PROGRESS_H
#define PROGRESS_H

/* Return 1 if data is valid, writing ratio [0,1] into *out.
   Return 0 if total == 0, completed > total, or out == NULL. */
int completion_ratio(unsigned completed, unsigned total, double *out);

#endif
```

A **header** lets source files share consistent type and function declarations. The `#ifndef` and `#define` pair is an **include guard**, preventing duplicate-declaration errors when a header is included multiple times within one translation unit.

### 2.2. Function definition — `progress.c`

```c
#include "progress.h"

int completion_ratio(unsigned completed, unsigned total, double *out) {
    if (out == 0 || total == 0 || completed > total) {
        return 0;
    }

    *out = (double)completed / (double)total;
    return 1;
}
```

This function knows nothing about HTTP, databases, or presentation. It implements a small mathematical contract: if `0 ≤ completed ≤ total` and `total > 0`, the result lies in `[0,1]`. Type casts prevent integer division truncation.

### 2.3. Call site in the app — `main.c`

```c
#include <stdio.h>
#include "progress.h"

int main(void) {
    double ratio = 0.0;

    if (!completion_ratio(3u, 4u, &ratio)) {
        fputs("Invalid progress\n", stderr);
        return 1;
    }

    printf("Progress: %.1f%%\n", ratio * 100.0);
    return 0;
}
```

Expected output in a standard C environment:

```text
Progress: 75.0%
```

The program keeps **pure business-like logic** in `progress.c`, **I/O** in `main.c`, and a **shared contract** in `progress.h`. Putting the definition in a separate file clearly highlights the role of the **linker**.

### 2.4. Illustrative build commands on Unix-like systems with a compatible C toolchain

```bash
# Each line below illustrates one step; no need to run while reading.
cc -std=c11 -Wall -Wextra -Wpedantic -O0 -g -c progress.c -o progress.o
cc -std=c11 -Wall -Wextra -Wpedantic -O0 -g -c main.c -o main.o
cc main.o progress.o -o progress
./progress
```

The two commands with `-c` produce object files **not yet standalone executables**. The third combines them into a program and typically pulls in startup components and required libraries for the environment. `./progress` is the **execution** step, not compilation.

On Windows, object/executable extensions and command invocations differ, such as `.obj` and `.exe`; do not copy Unix commands verbatim and expect them to run everywhere.

## 3. Preprocessing: `#include`, macros, and conditional compilation

In standard C pipelines, the **preprocessor** handles directives starting with `#` before the compiler parses full C syntax.

Familiar directives:

- `#include`: inserts header contents per header search rules.
- `#define`: defines macros and macro constants.
- `#if`, `#ifdef`, `#ifndef`, `#else`, `#endif`: selects code included in compilation.
- `#error`: emits an intentional diagnostic when configuration is invalid.

### 3.1. `#include` is not linking machine code

```c
#include <stdio.h>
#include "progress.h"
```

Header `stdio.h` primarily supplies I/O declarations; it does not **copy the entire implementation of `printf`** into the program. Locating and connecting the library implementation belongs to later stages of the toolchain, linker, loader, and runtime.

Similarly, `#include "progress.h"` informs the compiler of `completion_ratio`'s signature; by itself it does not put **the function body from `progress.c`** into `main.c`. Building a working executable also requires compiling and linking that definition.

### 3.2. Macros are text/token transformations under preprocessing rules

```c
#define COURSE_LIMIT 100

int is_valid_score(int score) {
    return score >= 0 && score <= COURSE_LIMIT;
}
```

Macros can shorten code or select build variants, yet **lack normal function semantics**. A parameterized macro can evaluate an argument expression multiple times if written carelessly; where suitable, a function or `const`/`enum` is clearer and safer.

### 3.3. Conditional compilation

```c
#ifdef ENABLE_VERBOSE_LOG
    puts("Progress calculation started");
#endif
```

The inner code is present or absent from the translation unit depending on macro configuration. This differs from a C `if` statement, which exists semantically in the program and is evaluated conditionally at runtime, even though compilers can optimize away branches whose outcomes are statically known.

### 3.4. Inspecting preprocessed output

Illustrative command with a compiler supporting the flag:

```bash
cc -E main.c -o main.i
```

File `main.i` can be long because it holds declarations from headers and line-marker directives. It is an **intermediate output**, not an executable. Never manually expand all includes in a real project just to run a program.

## 4. Compilation: from language structure to target instructions

A compiler does far more than swap each keyword for one CPU instruction. A conceptual pipeline:

```mermaid
flowchart LR
    A["Preprocessed tokens"] --> B["Parsing"]
    B --> C["Syntax tree / internal representation"]
    C --> D["Semantic, type, name analysis"]
    D --> E["Intermediate Representation (IR)"]
    E --> F["Valid optimizations"]
    F --> G["Target code / assembly generation"]
```

Real compilers may reorder, repeat, or merge stages differently. In particular, compilers can emit object files directly without writing an intermediate assembly file.

### 4.1. Syntax and semantic analysis

Syntax error example:

```c
/* INVALID example — for error analysis only:
int main(void) {
    return 0
}
*/
```

A missing semicolon violates C syntax, so the compiler rejects it during translation.

Type error example:

```c
/* INVALID example:
int number = "hello";
*/
```

This is a type-incompatible assignment in normal contexts; the compiler must diagnose constraint violations per the standard, though whether compilation continues after warnings/errors depends on the tool and flags.

### 4.2. The compiler does not yet need every function's implementation

In `main.c`, the header declares:

```c
int completion_ratio(unsigned completed, unsigned total, double *out);
```

The compiler can verify argument count and types at the call site **without seeing the function body**. It emits a **symbol reference** for the linker to resolve later.

Hence C code can **compile each file successfully** yet **fail to link** if no valid definition exists elsewhere.

### 4.3. Optimizations do not automatically fix bad algorithms

The compiler can fold arithmetic, remove dead code, inline functions, or pick faster CPU instructions within language rules and selected modes.

Yet if an algorithm performs linear searches inside a nested loop with `O(n^2)` complexity, raising optimization flags is not guaranteed to turn it into `O(n)`. Performance depends on both **data structures/algorithms** and **generated machine code**.

### 4.4. Viewing illustrative assembly

```bash
cc -std=c11 -O0 -S progress.c -o progress.s
```

Contents of `progress.s` depend on **CPU architecture, ABI, compiler version, OS, and optimization flags**. Do not study one assembly output and assume it is the sole mandatory translation of C code.

## 5. Assembly: from assembly text to object files

An **assembler** translates assembly into machine code and required metadata structures of an *object file*.

Illustrative command:

```bash
cc -c progress.s -o progress.o
```

In a supporting toolchain pipeline, `progress.o` may contain:

| Component | Meaning |
| --- | --- |
| `.text` | Compiled instruction code (per target format) |
| `.rodata` | Constant or read-only data, per toolchain organization |
| `.data` | Initialized static/global data per format layout |
| `.bss` | Zero-initialized or uninitialized static/global data per convention |
| Symbol table | Names defined or still referenced for the linker to inspect |
| Relocation entries | Locations needing adjustment once final layout/addresses are known |
| Debug information | Optional metadata assisting debuggers when requested |

Section names in this table follow **common ELF/toolchain conventions**, not mandatory object layouts on PE/COFF or Mach-O. Compilers may place constants and variables in different sections depending on the target.

### 5.1. An object file cannot yet be loaded and run as a complete program

Object `progress.o` holds the definition of `completion_ratio`, yet lacks startup code and a process entry point. It may also contain unresolved references. **Do not run `./progress.o` like `./progress`.**

### 5.2. The unknown-address problem

When compiling `main.c` separately, the compiler/assembler usually does not know where `completion_ratio` will sit in the final artifact. It emits a reference with metadata so the linker can **patch the address or update access encoding** in the next stage.

That is the crucial role of **relocation**, analyzed below.

## 6. Translation units and separate compilation

In C, after preprocessing, each source input forms a **translation unit** per language rules. The two files `main.c` and `progress.c` are typically compiled **independently** into two object files.

```text
main.c + progress.h    ──> main.o
progress.c + progress.h ─> progress.o

main.o + progress.o + runtime objects/libraries ──> progress
```

### 6.1. Why use headers?

A header states the contract of **identical function signatures** for both call sites and definitions. If a caller thinks a function takes two `double`s while the definition expects three parameters differently, the program may fail to compile, link incompatibly, or misbehave at runtime depending on the case.

**Consistent declarations and compiler type-checking at source boundaries** reduce ABI risks, though C still leaves boundaries across languages or native libraries unchecked if declarations mismatch.

### 6.2. Do not `#include` a `.c` file just to skip the linker

`#include "progress.c"` can textually merge source into one translation unit at preprocessing time. Though occasionally used in deliberate special builds, it is **not a good default organization** for multi-module projects: it risks duplicate definitions when files are also compiled separately, blurs build boundaries, and complicates maintenance.

### 6.3. Separate compilation enables incremental builds

If only `progress.c` changes, a properly configured build system only recompiles its object file and re-links. If `progress.h` changes, both translation units including that header must recompile to reflect the updated contract.

This is a practical reason we need **source dependency tracking**: incremental builds are reliable only if the build system knows which files depend on which headers.

## 7. Symbols: which names are defined, which are still pending?

**Symbols** in linking represent entities like functions or objects that can be referenced across compiled components.

In our example:

- `progress.o` provides the **symbol definition** `completion_ratio`.
- `main.o` contains an **unresolved reference** to `completion_ratio`.
- `printf`/`fputs` are supplied by appropriate C runtime library components.

### 7.1. Definitions and declarations are not the same

```c
/* Declaration: states the function exists. */
int compute(int x);

/* Definition: provides the function body. */
int compute(int x) {
    return x * 2;
}
```

A declaration may appear in many places per language rules. For a function with **external linkage**, incompatible or duplicate definitions across translation units can trigger linker errors or violate program rules.

### 7.2. Undefined reference is the classic link error

If `main.o` compiles cleanly yet `progress.o` is omitted from linking:

```bash
cc main.o -o progress
```

the linker typically reports an error like:

```text
undefined reference to 'completion_ratio'
```

Exact wording varies by platform/toolchain. It indicates a symbol needed to construct the artifact had no valid definition among the linked objects/libraries, **not** that syntax in `main.c` was necessarily wrong.

### 7.3. Multiple definition

If two objects both supply strong disallowed definitions of the same external symbol, the linker can report **multiple definition / duplicate symbol**. A classic mistake is placing a **global variable definition** directly inside a header included by multiple C files, instead of using an `extern` declaration in the header and one single definition in one source file.

```c
/* global.h — declaration only. */
extern unsigned total_lessons;

/* global.c — single definition site. */
unsigned total_lessons = 0;
```

Symbol mechanics involve many details such as local/global, strong/weak, visibility, and format-specific rules. For beginners, the essential step is **distinguishing where a symbol is defined from where it is referenced**.

## 8. Relocation: when final addresses are unknown at compile time

Suppose `main.o` contains a call to `completion_ratio` whose final position in the executable is not yet determined. The assembler emits a **relocation entry** stating "the instruction or data field at this offset must be adjusted once the symbol's location is known".

The linker lays out code/data segments and applies those relocations.

```mermaid
flowchart LR
    A["main.o: reference to completion_ratio"] --> C["Linker: build symbol table, lay out output"]
    B["progress.o: definition of completion_ratio"] --> C
    C --> D["Apply relocations / build dynamic metadata as needed"]
    D --> E["Executable or shared object"]
```

### 8.1. Addresses can be relative, absolute, or indirect via tables

Depending on **ISA, instruction type, ABI, and object format**, resolving a reference may produce:

- An absolute address value.
- A PC-relative offset.
- An indirect lookup via an address table or stub.
- A relocation left for the **dynamic loader** at load time or runtime.

Hence never claim "the linker replaces every function name with one fixed absolute address"; with **PIE, shared libraries, and ASLR**, many actual addresses only exist once the process is loaded.

### 8.2. Symbol names do not necessarily remain intact in the final executable

An artifact can be **stripped**, optimized, or reordered; debug symbol info also differs from dynamic-linking symbol tables. A compiler can inline a function so no separate machine call corresponds to a source call.

However, in terms of **program semantics**, the call must still produce equivalent effects within permitted compiler optimizations.

## 9. The linker: assembling components into a final product

The **linker** takes object files and related libraries to produce an **executable**, **shared library**, or other linked output. Typical tasks include:

1. Identifying defined symbols and unresolved references.
2. Selecting needed library members per linking rules.
3. Laying out output sections/segments.
4. Applying or generating **relocation** metadata.
5. Emitting dynamic tables, entry point info, and required format headers.
6. Diagnosing missing symbols, duplicate definitions, and compatibility errors.

### 9.1. Objects and static libraries

A **static library** on Unix is typically a `.a` archive holding object files. The linker pulls required members from the archive per toolchain rules. This distributes reusable code without passing individual `.o` files separately.

Illustrative commands creating and linking an archive from an object:

```bash
ar rcs libprogress.a progress.o
cc main.o ./libprogress.a -o progress
```

**Note:** linking a static library does not mean the entire program is "100% statically linked"; other runtime libraries may still be dynamically linked.

### 9.2. Dynamic libraries

**Shared libraries / dynamic libraries** hold code loadable and shareable via OS/loader mechanisms, such as `.so` on ELF systems, `.dll` on Windows, `.dylib` on Mach-O.

With dynamic linking, the executable records metadata about **required libraries** and symbols to resolve. Certain addresses may be resolved **at load time** or **at runtime**, depending on platform, link flags, and eager/lazy binding strategies.

### 9.3. Static vs. dynamic linking comparison table

| Aspect | Static linking (statically linked parts) | Dynamic linking |
| --- | --- | --- |
| Library code | Copied into final artifact at link time | References external shared libraries loaded separately |
| Runtime dependencies | Fewer external library file dependencies | Requires matching ABI/version shared libraries present |
| Artifact size | Often larger due to embedded library code | Often smaller due to shared external libraries |
| Library updates | Usually requires rebuilding/redeploying artifacts | External library can be updated if ABI stays compatible |
| Memory across processes | Depends on page sharing and packaging | OS can share read-only code pages across processes |
| Portability | Still depends on ISA, OS, ABI, and system services | Also depends on finding and loading compatible libraries |

Do not conclude "static linking is always faster", "dynamic is always smaller", or "static is always safer". Each choice trades off startup, updates, licensing, security, footprint, compatibility, and deployment.

### 9.4. Linking is only part of dependency resolution

Even after linking succeeds, a dynamically linked program can fail at **load time** if a library file is missing, wrong architecture, lacks compatible symbols/versions, or fails search-path policies. This happens **after build**, before normal business logic starts.

## 10. Executables: structured files, not just "a stream of instructions"

A native executable typically contains:

- Machine code for the target ISA.
- Static data and initialization info for data regions.
- Metadata telling the loader which regions to map with which permissions.
- Entry point info, dynamic library dependencies, relocations, and format-specific tables.

### 10.1. Three common format families

| Typical environment | Common format | Notes |
| --- | --- | --- |
| Linux / many Unix-like platforms | **ELF** | Has ELF header, program headers, sections... |
| Windows | **PE/COFF** | Typically used for `.exe` executables and DLLs |
| macOS/iOS | **Mach-O** | Can bundle multiple architecture slices in certain artifacts |

Filename `progress` does not need a `.exe` suffix on Linux to be recognized as an executable under file permissions and format checks. Conversely, a `.exe` file on Linux **does not become** a native Linux executable automatically.

### 10.2. Sections and segments serve different roles

In ELF, **sections** organize code/data for the linker and analysis tools; **program headers / segments** instruct the loader how to map runtime contents for a process.

```text
Object:  .text  .rodata  .data  .bss  relocations  symbols
                     │
                     ▼
               Linker processes
                     │
                     ▼
ELF executable: program headers specify LOAD regions,
                permissions, file/memory sizes,
                entry point, and dependency metadata.
```

One section does not strictly correspond 1:1 to one segment: multiple sections can be packed into one segment. The loader **does not even strictly need section headers to run** an ELF executable.

### 10.3. Files on disk differ from the process image in memory

An executable holds instructions to construct the process memory image. `.bss` data typically occupies **more memory at runtime than bytes stored in the file** because zero-initialized regions do not need raw zero bytes stored on disk.

The OS can map the file and demand-load pages **on access**, instead of copying the entire executable straight into one RAM array with a single simple read.

## 11. Loader and operating system: creating a process to run

A valid executable file is not yet a running process. The OS must establish the execution environment.

On Linux, a process can invoke `execve` via the system interface to **replace the current program image with a new program** (when successful). Typing `./progress` in a shell normally triggers process creation/management and file execution via shell/OS mechanisms.

### 11.1. The fork/exec/wait concept

On many Unix-like systems, a shell may follow a model like:

```text
Running shell
    |
    | fork / posix_spawn or equivalent mechanism
    v
Child process
    |
    | execve("./progress", argv, envp)
    v
Program image of progress set up
    |
    | runtime startup, main(), exit
    v
Shell retrieves exit status via wait or equivalent
```

This is a **common model**, not a rule that every shell literally calls `fork` followed by `execve`. Some shells or runtimes use `posix_spawn`, other optimizations, or direct `exec` in special cases.

### 11.2. What the OS/loader typically prepares

- Verifies format, permissions, and executability per OS policy.
- Sets up the program's **virtual address space**.
- Maps code/data segments with appropriate access permissions.
- Allocates or prepares the **stack** and initialized data.
- Supplies command-line arguments, environment variables, and auxiliary info.
- Arranges loading of required shared libraries per platform model.
- Sets the **program counter** to the appropriate entry point and initializes required registers.

On dynamically linked Linux ELF executables, a **dynamic loader/interpreter** named in binary metadata finishes loading libraries and relocations after the kernel's initial setup. Hence do not lump all of this into a single component called "the kernel loader".

### 11.3. Not every resource starts from scratch

After a successful `execve`, the process has a new code/data image, yet some process attributes and file descriptors can be **inherited or preserved** per OS rules and flags; descriptors marked **close-on-exec** are closed. This matters when a shell wires up stdin/stdout/stderr for pipes or I/O redirection.

### 11.4. The loader can fail before `main`

For example, an executable requires a missing or wrong-architecture shared library. The dynamic loader can report an error and abort the process **before `main` is ever called**. Debugging such failures requires inspecting dependency metadata and load paths, not staring at the division formula in `progress.c`.

## 12. Virtual address space: what memory does a process see?

The OS and hardware manage **virtual addresses** and map them to physical memory or suitable backing stores. A process need not know the exact physical RAM address of any byte it touches.

Conceptual layout for a native process:

```text
Higher virtual addresses
┌──────────────────────────────┐
│ Thread stack                 │
├──────────────────────────────┤
│ Mapped regions / shared libs │
├──────────────────────────────┤
│ Heap and dynamic allocations │
├──────────────────────────────┤
│ Static data .data / .bss     │
├──────────────────────────────┤
│ Code and read-only data      │
└──────────────────────────────┘
Lower virtual addresses
```

This is a **conceptual teaching diagram, not a fixed address map**. Actual placement of stacks, heap, libraries, mmap regions, and program code depends on OS, architecture, ASLR, executable type, and configuration. The heap need not be one contiguous block, per-thread stacks live elsewhere, and mappings need not follow this drawing order.

### 12.1. Page permissions and memory protection

Virtual memory pages carry permissions such as read, write, and execute. Modern systems avoid giving data pages execute permission when unnecessary; features like **NX/DEP** help mitigate certain exploitation vectors.

Marking a region "read-only" or "executable" is a mapping-level policy that does not alter the mathematical meaning of addition. Yet it dictates **whether the CPU is permitted to access it in that manner**.

### 12.2. ASLR and runtime addresses

**Address Space Layout Randomization (ASLR)** randomizes locations of eligible address-space regions between runs as configured. **PIE (Position-Independent Executable)** allows executable code to load at varying addresses on supporting platforms.

ASLR complicates exploitation techniques relying on predictable addresses, yet **does not fix use-after-free or out-of-bounds write bugs**; it is a mitigation, not proof of program safety.

### 12.3. Demand paging

The OS may load data pages into RAM only when the process touches them, handling page faults to wire up pages on demand. **A page fault does not automatically mean a program error**: valid faults are resolved transparently by the OS, while invalid accesses trigger error notifications or process termination.

## 13. Program entry point: from `_start` to `main`

For C running in a typical Unix-like environment, **`main` is the C-language entry point of a hosted program**, yet usually **not the very first entry point the OS/loader jumps to**.

A simplified model:

```mermaid
flowchart TD
    A["OS/dynamic loader transfers control"] --> B["Runtime startup / entry stub"]
    B --> C["Initialize C env, libraries, platform constructors"]
    C --> D["Call main(argc, argv) or valid variant"]
    D --> E["main returns int or program calls exit"]
    E --> F["Runtime teardown and return status to OS"]
```

On many systems, startup code carries a symbol like `_start` and relies on **C runtime (CRT)** components and the C library. Exact symbol names, sequence, and interfaces **are not all dictated by the C standard**, and bare-metal systems follow different models.

### 13.1. Role of `argc` and `argv`

A program can receive argument strings at launch:

```c
#include <stdio.h>

int main(int argc, char *argv[]) {
    printf("So doi so: %d\n", argc);
    if (argc > 1) {
        printf("Doi so dau: %s\n", argv[1]);
    }
    return 0;
}
```

In standard hosted C, `argc` includes the program name/invocation slot per startup conventions, and `argv[argc]` is guaranteed by the standard to be a null pointer. Never trust `argv[0]` as a reliable absolute path or authorization source.

### 13.2. Environment variables

A shell or parent process can pass environment variables to a child process. The C standard library provides APIs such as `getenv` to read them.

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    const char *mode = getenv("APP_MODE");
    puts(mode != NULL ? mode : "default");
    return 0;
}
```

Environment variables can convey configuration, yet **must not be trusted unconditionally**. Never log secrets from them, and never rely on environment values in place of access-control checks.

### 13.3. Returning from `main` and process termination

`return 0;` from `main` in a hosted environment terminates the program with success status per C rules. Non-zero values typically signal failure to the caller, though how shells/OSes represent exit status has platform-specific limits and conventions.

Runtime cleanup such as flushing buffered I/O or running registered exit handlers depends on how the program exits. Abnormal termination, low-level OS exit APIs, or forced kills may skip cleanup performed by a normal `return`.

## 14. How does the CPU execute machine code?

Once the loader and runtime set up initial state, the CPU executes **instructions of the target Instruction Set Architecture (ISA)**. A simple teaching model:

1. **Fetch:** get the instruction pointed to by the program counter.
2. **Decode:** identify which operation and operands the instruction specifies.
3. **Execute:** perform computation, access data, alter control flow, or coordinate other execution units.
4. **Retire/commit:** modern architectures publish results under rules preserving observable state.

```mermaid
flowchart LR
    A["PC: instruction location"] --> B["Fetch"]
    B --> C["Decode"]
    C --> D["Execute / memory access"]
    D --> E["Update architectural state"]
    E --> A
```

This is a **logical model**, omitting modern CPU pipelines, caches, speculative execution, out-of-order execution, and multiple instructions in flight simultaneously.

### 14.1. ISA differs from programming languages

An addition in C need not correspond to **one** add instruction in the executable; the compiler can fold, drop, inline, or expand it into multiple instructions during optimization.

Machine code generated for **x86-64** will not run natively on an **ARM64** CPU without an appropriate translation/emulation layer. The same source code can be **recompiled** for multiple ISAs if it and its dependencies adhere to proper portability rules.

### 14.2. CPU caches are not another RAM

CPUs typically use **caches** and a memory hierarchy to speed up accesses when data patterns cooperate. Latency gaps between registers, caches, and main memory can make algorithms with identical Big-O perform very differently.

A loop scanning a contiguous array exploits spatial locality in memory; a pointer-scattered linked structure may stall waiting on memory far more often. This connects **data structures** directly to **hardware execution**.

### 14.3. Control transfer on function calls

At the machine level, calling a function involves a **calling convention**: how arguments pass, how registers/stack are used, where return addresses live, and how values return. Exact details are governed by **ISA/ABI and compiler**.

`main` calling `completion_ratio` does not mean the CPU inherently understands "calling a C function". It executes machine instructions and state conventions allowing the two code pieces to cooperate.

## 15. System calls: from user programs to OS services

Programs cannot touch every device directly the way they read an array in RAM. Operations like **reading files, sending data over sockets, spawning processes, and requesting memory** use interfaces provided by the operating system.

### 15.1. Function calls vs. system calls

- **Function call:** transfers control via standard call mechanics, potentially staying entirely in user space.
- **System call:** requests a kernel function through a **privileged interface** defined by the OS/ISA.
- **Library wrapper:** a library function may invoke a system call, or work entirely in user space, or batch multiple calls.

Hence `printf` **does not necessarily issue a system call for every character**. It uses standard I/O buffering; data can be accumulated and written to a file descriptor in bulk when appropriate.

### 15.2. Illustrative path of `printf`

```text
main() calls printf("Progress: 75.0%\n")
    |
    v
C library formats data and may buffer stdout
    |
    v
An appropriate write operation goes to stdout/file descriptor
    |
    v
Kernel handles request per target type and permissions
    |
    +--> Terminal / file / pipe / other device
```

Depending on buffer state and environment, output may flush at a newline on a terminal, when the buffer fills, or on normal exit. **Do not rely on `printf` as proof a syscall executed immediately.**

### 15.3. `stdout` and `stderr`

`stdout` normally carries program output; `stderr` carries diagnostics/errors. A shell can **redirect** the two streams separately:

```bash
./progress > result.txt 2> errors.txt
```

Redirection is set up by the shell/OS without altering the ratio computation. Here `result.txt` and `errors.txt` are purely illustrative filenames for the command, not files to create in this task.

### 15.4. The operating system does not fix logic bugs

The kernel enforces permissions and resource limits, yet if a program computes `3 / 4` using integer division and prints `0`, the OS cannot magically guess business logic wanted **75%**. Computational correctness remains the responsibility of algorithms and proper data types.

## 16. Runtime: the support layer between user code and execution environment

**Runtime** is an umbrella term for components and services supporting program execution. Across ecosystems, its scope varies widely:

- For hosted C, it may include **startup code, C library, allocator support, extension-based exception support, and dynamic libraries**.
- For C++, it adds object construction/destruction, exception handling, and RTTI depending on config.
- For Python, an interpreter like CPython manages the object model, module imports, bytecode, and services.
- For Java, the JVM provides class loading, verification, memory management, GC, threading, and runtime optimizations.
- For JavaScript, engines and the **host environment** (browser or Node.js) supply distinct support layers.

### 16.1. Runtime does not always mean garbage collector

C programs typically lack automatic GC for `malloc`, yet still rely on runtime components and the standard library. Conversely, a GC runtime does not prevent OS resource leaks or retaining objects indefinitely in caches.

### 16.2. Runtimes and libraries can span multiple artifacts

Part of a runtime may be statically linked into an executable; another part may load via shared libraries. "Not seeing a separate runtime file" does not prove no runtime exists.

### 16.3. Not every program has `main`

Bare-metal embedded firmware, kernel modules, host-driven callback apps, libraries, and WebAssembly modules may have different entry conventions. This lesson uses `main` because it clearly explains the **common hosted C model**, not a universal mold for all computing environments.

## 17. Dynamic linking at load time: finding libraries and resolving symbols

For a dynamically linked executable, building may succeed yet the program still needs the **dynamic loader** to locate required shared libraries at launch.

Illustrative pipeline:

```mermaid
flowchart TD
    A["Executable with dependency metadata"] --> B["OS creates process / dynamic loader"]
    B --> C{"Compatible libraries found?"}
    C -- "No" --> D["Load error, never enters main"]
    C -- "Yes" --> E["Map libraries and process relocations/binding"]
    E --> F["Run library initializers"]
    F --> G["Transfer to startup/main"]
```

### 17.1. Library search rules depend on OS and configuration

On common ELF systems, executable/shared-object metadata and dynamic loader settings govern library search paths. On Windows, DLL search rules and security policies follow a different model. On macOS, Mach-O loading and library install names/references work differently again.

Therefore, **no single environment variable or system directory works identically on every OS**.

### 17.2. Eager and lazy binding

Some dynamic linking resolves function addresses immediately at load time; other setups defer resolution until the function is first called (*lazy binding*), depending on flags and loader behavior.

Common ELF structures like **GOT** (*Global Offset Table*) and **PLT** (*Procedure Linkage Table*) frequently appear in dynamic-linking explanations on certain architectures, though not every binary or dynamic call uses that exact layout.

The essential takeaway is: **final addresses can be determined later than static linking**, and symbol resolution carries its own costs and failure modes.

### 17.3. API compatibility does not guarantee ABI compatibility

A newer library can keep identical function names in headers while changing struct layouts, type sizes, or calling conventions. That creates **ABI incompatibility**.

If an executable was built against the old ABI, merely swapping the library file with an ABI-incompatible version can cause load errors or runtime corruption, even though recompiling source against the new library succeeds.

### 17.4. Library search paths are a security concern

If the loader is tricked into loading a library controlled by an attacker, untrusted code executes inside the process. Never fix "library not found" errors by blindly adding download folders or altering search paths in privileged environments.

In operations, tightly control **library sources, directory permissions, versions, load paths, and artifact integrity**.

## 18. ABI: the contract at the machine-code boundary

**ABI — Application Binary Interface** is the set of conventions allowing compiled binary components to interoperate. At the source level, a programmer sees:

```c
int completion_ratio(unsigned completed, unsigned total, double *out);
```

Yet at the machine level, caller and callee must agree on:

- Which arguments pass in **registers** vs. on the **stack**.
- Where return values are placed.
- Which registers must be **preserved** across calls.
- Sizes, alignment, and layout of data types.
- Representation of pointers and composite types.
- Symbol naming rules, library linkage, and unwind info if needed.

### 18.1. ISA and ABI differ

The **ISA** defines instructions and architectural state understood by the CPU. The **ABI** defines how software components cooperate on a specific platform.

Two operating systems running on the same x86-64 CPU can still have **different ABIs**. Thus a native executable built for Linux x86-64 does not run natively on Windows x86-64, even though the CPU executes similar instructions.

### 18.2. C function interfaces and FFI

When Python calls a C library via FFI, or a Java runtime calls native code via its bridge, the boundary layer must match types, ownership, and ABI. Identical function names do not mean you can pass an arbitrary Python object as a valid C pointer.

Key distinctions:

| In source code | At the binary boundary |
| --- | --- |
| `double` in C | Floating-point representation and passing rules per ABI |
| `struct` | Layout, alignment, padding, field offsets |
| Pointer | Valid address and access permissions inside process |
| Array | Usually requires explicit size and lifetime contract |
| String | Encoding, length or terminator, ownership |

### 18.3. "Compiles cleanly" does not mean "runtime compatible"

If parts of a system are compiled with different compilers or settings, verify whether they share a **common ABI**. This matters especially for C/C++ extensions, packaging, native libraries, OS upgrades, and versioning.

## 19. Portability and cross-compilation

**Cross-compilation** builds artifacts for a platform **different from the machine running the compiler**. For instance, an x86-64 build environment can build software for an ARM64 device given a suitable target toolchain and libraries.

### 19.1. Host, build, and target

In toolchain terminology:

- **Build machine:** the machine executing the build steps.
- **Host machine:** the machine that will run the built program (or built tool).
- **Target machine:** for compilers and code generators, the machine/ISA for which code is generated.

These terms have subtle nuances when **building a compiler** versus **building an application with a compiler**. For beginners, the practical question is: *where will this artifact run, and on which ISA/OS/ABI?*

### 19.2. Why naming the CPU alone is insufficient

Running a program requires matching multiple factors:

| Factor | Examples of what to check |
| --- | --- |
| ISA/architecture | x86-64, ARM64, RISC-V; required instruction extensions |
| OS | Linux, Windows, macOS, or bare-metal environment |
| ABI | Calling conventions, object and library formats |
| Runtime | C library, loader, JVM/Python/Node.js versions if required |
| Native libraries | Matching architecture and system dependencies |
| Permissions and config | File/network permissions, working loader |

A valid ARM64 Linux ELF file will not run natively on an x86-64 CPU merely because both run Linux. Recompilation or **emulation / binary translation** is required, each with trade-offs.

### 19.3. Portable source code can still hide bad assumptions

A C program might assume `sizeof(long) == 8` or assume network byte order matches CPU endianness. Those assumptions are not universal across platforms.

When serializing data for storage or networks:

- Specify exact **field widths** and byte order at protocol boundaries.
- Use appropriate semantic types and bounds checks.
- Read/write according to explicit formats rather than dumping an ABI-dependent `struct` directly as a universal wire format.

This bridges **information representation** and **running code across heterogeneous machines**.

## 20. Source code does not always become a native executable upfront

Some systems compile to intermediate representations or let a runtime do significant translation/execution after launch.

### 20.1. CPython: Python source and internal bytecode

A common path:

```mermaid
flowchart LR
    A[".py"] --> B["CPython Parser/Compiler"]
    B --> C["Bytecode/Code object"]
    C --> D["CPython Evaluator"]
    D --> E["Object operations, libraries, native code as needed"]
    E --> F["OS / CPU"]
```

Normally, a user runs:

```bash
python main.py
```

Here `main.py` **need not be linked by a C linker** like `main.o + progress.o` earlier. The Python interpreter/runtime **is already a native executable** built by appropriate toolchains; it reads/compiles/executes user code per CPython's model.

**Python bytecode is not CPU machine code**, and cache files like `.pyc` depend on internal runtime compatibility rules; they are not a universal VM distribution format across Python versions.

### 20.2. Java: bytecode and the JVM

In a typical Java pipeline:

```text
Main.java
    ↓ javac
Main.class — Java bytecode
    ↓ java / JVM
Load and verify class, link per JVM model
    ↓
Interpret and/or JIT, optimize at runtime
    ↓
CPU instructions, I/O, and OS services
```

Illustrative commands:

```bash
javac Main.java
java Main
```

**Linking in the JVM** differs from static linking of C objects: in the JVM model, loading and linking classes covers verification, preparation, and resolution per JVM specs/runtime.

### 20.3. JavaScript: engines and host environments

JavaScript can run in a browser engine or in Node.js. Beyond core JavaScript semantics, the host supplies **environment-specific** APIs.

```javascript
function completionRatio(done, total) {
  if (total === 0 || done < 0 || done > total) {
    throw new RangeError("Invalid progress");
  }
  return done / total;
}

console.log(completionRatio(3, 4)); // 0.75
```

An engine may employ multi-tier parsing, compilation, and optimization. Do not claim **JavaScript is always interpreted line by line** or **every engine must JIT identically**.

### 20.4. One language can have multiple implementations

Python has multiple implementations; Java supports ahead-of-time compilation in certain toolchains; JavaScript engines use diverse strategies. Hence **compiler/interpreter/JIT are properties of a specific implementation pipeline**, not immutable labels of a language name.

## 21. AOT, bytecode, JIT, and WebAssembly

Translation can occur at different stages:

| Mechanism | Typical timing and output form | Trade-off |
| --- | --- | --- |
| **AOT (Ahead-of-Time)** | Compiled before running the work | Cuts runtime compilation cost, yet artifacts tie to target platform/format |
| **Bytecode VM** | Executes intermediate representation via VM | Portable across compatible VMs, incurs runtime overhead |
| **JIT (Just-in-Time)** | Generates/optimizes machine code while running | Optimizes using runtime profiles, yet spends CPU/RAM compiling |
| **Interpretation** | Evaluates a representation directly in runtime | Simple distribution in some models, runtime cost depends on implementation |

### 21.1. "JIT is faster" is an unqualified claim

JIT can speed up hot code after warm-up, yet pays costs in **startup, profiling, code-cache memory, and deoptimization**. For very short-lived tools or resource-constrained environments, AOT or interpretation can fit better depending on task.

### 21.2. WebAssembly is an example of hosted intermediate code

**WebAssembly (Wasm)** is a binary format and execution model designed to run on compatible engines/runtimes. Source code from various languages can compile to Wasm modules with supporting toolchains.

However, a Wasm module **does not automatically have access to files, networks, or arbitrary OS APIs**. Capabilities come from the **host** and explicitly granted interfaces, such as browser APIs or WASI environments.

### 21.3. Intermediate representations do not eliminate machine code

Ultimately, the CPU still executes instructions of the ISA supported by hardware or an emulator. VMs, interpreters, and JITs are software execution layers; hardware still processes **machine code and data**.

## 22. Build systems: managing dependency graphs, not just calling the compiler

A small project can run a few `cc` commands manually. With hundreds of modules, tests, and target configs, you must track **which artifacts depend on which sources**, when to rebuild, and how to transform source into deliverables.

### 22.1. Illustrative build graph

```mermaid
flowchart BT
    H["progress.h"] --> M["main.o"]
    H --> P["progress.o"]
    A["main.c"] --> M
    B["progress.c"] --> P
    M --> E["Executable progress"]
    P --> E
    E --> T["Run integration tests"]
```

When editing `progress.h`, both `main.o` and `progress.o` may need rebuilding. When editing only `progress.c`, usually only `progress.o` rebuilds and re-links, provided other inputs stay unchanged.

### 22.2. A simple illustrative Makefile

```make
CC = cc
CFLAGS = -std=c11 -Wall -Wextra -Wpedantic -O0 -g

progress: main.o progress.o
	$(CC) main.o progress.o -o progress

main.o: main.c progress.h
	$(CC) $(CFLAGS) -c main.c -o main.o

progress.o: progress.c progress.h
	$(CC) $(CFLAGS) -c progress.c -o progress.o

clean:
	rm -f main.o progress.o progress
```

In traditional Makefiles, **recipe command lines require literal TAB characters**, not leading spaces. This is a constrained Make syntax example; it is not the only build workflow and omits cross-platform configs, tests, installation, and packaging.

### 22.3. Build systems do not replace compilers/linkers

Make, CMake, Ninja, and similar build tools orchestrate **compilation and linking tools**. An error "cannot find `progress.h`" is an include-path configuration issue; a missing symbol error may mean a target forgot to include `progress.o`.

In Java/Python/JavaScript ecosystems, build tools and package managers play different roles; do not force the C object-file model onto every ecosystem.

### 22.4. Reproducible builds

Two builds of identical source code can still produce different artifacts if:

- Compiler/linker or system library versions differ.
- Optimization/target/ABI flags differ.
- Macros, environment variables, paths, or build timestamps get embedded in output.
- Network dependencies change versions or upstream sources.
- Code generation or input ordering is non-deterministic.

Therefore, **reproducible builds** require controlling inputs, toolchains, dependencies, and configuration — not just saving one copy of source code.

## 23. Debuggers, symbols, and pipeline inspection tools

Inspection tools depend on executable format and platform. Below are **example commands for learning concepts**, not required to run in a workspace while reading.

### 23.1. Common tools on Linux/ELF

```bash
# Identify file type via magic/metadata.
file ./progress

# Inspect ELF header and program headers.
readelf -h ./progress
readelf -l ./progress

# Inspect dynamic linking metadata when present.
readelf -d ./progress

# Inspect symbols in object files.
nm main.o
nm progress.o

# Disassemble machine code in executable.
objdump -d ./progress
```

Appropriate tools must be installed. On Windows/PE or macOS/Mach-O, different tools or variants provide analogous inspection. `readelf` is not a universal analyzer for every binary format.

### 23.2. Distinguishing definitions and references in `nm`

In typical ELF `nm` output:

- Symbols marked `T` usually indicate a symbol defined in the code section per tool classification.
- Symbols marked `U` usually indicate an **undefined** symbol in the object needing linker resolution.

Exact letters depend on toolchain, visibility, symbol kind, and format; do not rely on a tiny letter legend alone to analyze complex objects.

### 23.3. Debuggers and source-line info

Compiling with `-g` adds debug metadata mapping machine instructions back to source locations. Debuggers like GDB/LLDB can set breakpoints and inspect stacks and variables.

At high optimization levels, compilers may inline, reorder, or eliminate intermediate variables; thus debugger state may not map one-to-one to C lines in the file.

### 23.4. Observing system calls

On Linux, a tool like `strace` can inspect process system calls:

```bash
strace -o trace.log ./progress
```

This is an illustrative command; in real usage, **logs may capture paths, arguments, and sensitive data**. Tracing also adds overhead and alters timing.

### 23.5. Caution with untrusted binaries

Some tools inspect metadata without executing code; however, certain dependency checks, hooks, or debuggers may invoke the loader or run code. **Never execute an untrusted binary just to "check which libraries it misses".** Prefer static analysis tools and properly isolated sandboxes.

## 24. Fault diagnosis: identifying the right stage

Different stages produce characteristic failure modes.

| Symptom | Suspected stage | Where to investigate |
| --- | --- | --- |
| `expected ';'` or invalid token | Preprocessing/compilation | Source syntax and macro expansions |
| Incompatible argument types | Semantic analysis | Declarations, definitions, includes, types |
| `undefined reference to completion_ratio` | Linking | Is `progress.o`/library defining the function included? |
| `multiple definition` / duplicate symbol | Linking | Was a global definition placed wrongly in a header? |
| `cannot find -l...` | Linking | Library search paths and target-matching library files |
| Shared library missing / bad ELF interpreter | Loading | Dependency metadata, loader, architecture, search path |
| `Exec format error` | Loading/OS | Format, ISA, artifact compatibility |
| `Permission denied` on launch | OS | File permissions, filesystem mount, execution policy |
| Segmentation fault / access violation | Runtime | Memory accesses, lifetimes, ABI, input data |
| Wrong progress ratio returned | Logic/runtime | Division types, boundary conditions, business data |
| `printf` output delayed | Runtime I/O | stdout buffering, redirection, flushing |
| API connection timeout | Network I/O | DNS, connectivity, server, timeouts, network permissions |

A **runtime error** does not prove the compiler is buggy. Conversely, clean compilation does not prove a program is free of logic bugs or memory safety errors.

### 24.1. A simple triage strategy

When tools report an error, check in order:

1. Were `.o` files generated?
2. Did the linker produce an executable?
3. Did the OS recognize and load the executable?
4. Did runtime startup reach application logic or fail earlier?
5. Once running, does the bug belong to **data, algorithm, I/O, or access permissions**?

Do not edit business logic to fix a loader missing a shared library; do not install new libraries to fix integer-division truncation.

## 25. End-to-end verification of our example

With `progress.h`, `progress.c`, and `main.c`, we can build a prediction table **before running**:

| Step | What to verify | Expectation |
| --- | --- | --- |
| Preprocess `main.c` | Declaration `completion_ratio` from header | Present in expanded unit after include |
| Compile `main.c` | Body of `completion_ratio` | **Not needed** here |
| Create `main.o` | Reference to `completion_ratio` | May remain unresolved |
| Compile `progress.c` | Definition of `completion_ratio` | Present inside its object |
| Link both objects | Resolve reference | Matching definition found |
| Load executable | Set up run environment | Valid format and dependencies |
| Startup | Call `main` | Progress function invoked from `main` |
| Compute | `(double)3 / (double)4` | `0.75` |
| Format | `ratio * 100` and `%.1f%%` | `Progress: 75.0%` |
| Exit | `return 0` | Success per program convention |

### 25.1. Intentional experiments

**Change A:** omit `progress.o` from the link command. Prediction: **undefined reference** link error, not wrong runtime math.

**Change B:** switch division to integer division and cast to `double` *after dividing*. Prediction: for 3 and 4, output wrongly becomes `0.0`. This is a **logic/arithmetic type bug**, not a linker issue.

**Change C:** pass `completed=5` and `total=4`. `completion_ratio` returns 0, the error branch prints a message, and `main` exits with code 1. This tests **runtime business contract enforcement**.

**Change D:** build an executable for a different OS/ISA and try running it natively on the current machine. Prediction: rejected by OS loader or requires compatibility/emulation; error lies in **execution platform**, not necessarily C syntax.

### 25.2. Why keep stages mentally independent?

If there is only one **Run** button, learners may wrongly assume:

- Compiler checked the function call, so the linker will definitely find it.
- Linker produced a file, so the OS will definitely load it.
- OS loaded it, so `main` will definitely run to the end.
- `main` returned 0, so business output is definitely right.

None of those four statements is a guarantee. They are **distinct verification layers**, each needing checks/observations matching its own contract.

## 26. Performance: not just compiler optimizations

A program incurs multiple classes of cost:

1. **Build time:** preprocessing, compilation, linking.
2. **Startup time:** OS/loader, library loading, runtime initialization.
3. **CPU time:** executing arithmetic and control instructions.
4. **Memory cost:** code, data, stack, heap, cache footprint.
5. **I/O wait:** waiting on files, network, DB, or devices.

### 26.1. Build cost differs from runtime cost

Higher optimization levels can increase **compile time** while producing faster machine code for certain workloads. A JIT program needs runtime warm-up. A native binary may start quickly yet still spend most time waiting on the network.

Never judge "language speed" by lumping compiler time into algorithm time when benchmarking long-running service throughput; conversely, do not ignore startup time for short-lived CLI commands invoked thousands of times.

### 26.2. Big-O and constant factors

If every progress lookup linearly scans a list of `n` lessons for an ID, worst-case time for `m` lookups can reach `O(mn)`. Switching to a suitable lookup structure like a hash map/set cuts average work drastically, trading extra memory and data maintenance.

Compilers optimize generated instructions, yet choosing the **right algorithm and data structure** usually determines asymptotic growth.

### 26.3. I/O and DB can dominate

Computing a completion ratio is tiny, yet querying a DB 100 times for 100 lessons costs far more than fetching data in a batch or tailored query.

To cut API latency, decompose it:

```text
Total response time
  = application processing time
  + I/O/DB/network wait time
  + queueing, scheduling, and other delays
```

This is a simple breakdown; in asynchronous systems, intervals can **overlap**, so independent span measurements cannot always be added verbatim. Measure along the request's actual critical path.

### 26.4. Debug builds vs. optimized builds

Flags `-O0 -g` in the example aid learning and debugging; release builds use different options. Some **undefined behavior** bugs in C/C++ manifest differently between debug and optimized builds.

**Never rely on observed UB behavior in one build to claim code is valid.** Eliminate UB and use memory-safety sanitizers when appropriate.

## 27. Security from source code to running process

Every pipeline stage introduces a distinct class of risks:

| Stage | Example risks | Appropriate countermeasures |
| --- | --- | --- |
| Source & dependencies | Malicious code, spoofed packages | Code review, trusted sources, dependency management |
| Build | Untrusted build scripts, tampered toolchain | Least privilege, controlled build env, provenance |
| Link | Linking wrong library version or source | Explicit library selection rules and versioning |
| Load | Library search path hijacking | Permissions, safe load configs, trusted artifacts |
| Native execution | UAF, out-of-bounds writes, code exploits | Memory-safe design, hardening flags, sanitizers, updates |
| Runtime and OS | Overly broad file/network permissions | Least privilege, appropriate sandboxing |
| I/O and data | Untrusted input data | Validation, authorization, resource limits, encryption |

### 27.1. Mitigations are not substitutes for checks

- **ASLR/PIE** randomizes runtime address layouts.
- **NX/DEP** restricts executing unauthorized data pages.
- **Stack canaries** detect certain stack corruption patterns.
- **RELRO** on ELF helps protect certain relocation tables once initialized.
- **Code signing** on supporting platforms verifies artifact origin/integrity per policy.

No single mitigation eliminates logic flaws, UAF, SQL injection, or broken authorization. Apply defense in depth and test actual execution flows.

### 27.2. Build and run should have separate privileges

A CI pipeline running compilers and build scripts executes dependency code. Therefore, never expose production secrets to build jobs running untrusted code.

Production executables should run with minimal necessary privileges, not administrative rights by default. This is an operational decision spanning **the entire lifecycle from source to process**.

## 28. Common confusions

| Confusion | More accurate understanding |
| --- | --- |
| "`cc main.c` compiles in one single step" | Driver can invoke multiple stages including linking |
| "`#include` inserts all compiled library code" | Headers normally provide declarations; definitions come from objects/libraries |
| "Having a `.o` file means you can run it" | Relocatable objects normally need linking and runtime startup |
| "Compiler sees every function across all files" | Independent compilation leaves external references for the linker |
| "Linker just concatenates files end-to-end" | It resolves symbols, relocations, segment layout, and metadata |
| "Successful link guarantees all libraries exist at runtime" | Dynamic loader can still hit missing/incompatible dependencies |
| "Static linking means zero OS dependency" | Still depends on ISA, ABI, OS, and compatible runtime services |
| "Function addresses are always fixed in the file" | PIE/ASLR/dynamic relocations determine runtime placement |
| "`main` is the first CPU instruction executed in a process" | Loader/startup/runtime usually run before `main` |
| "Executable file and process are the same" | File is an artifact; process is a stateful running instance |
| "ELF sections are segments" | Sections and segments serve linker vs. loader roles |
| "Page fault always means a crash bug" | OS resolves valid faults when demand-paging |
| "CPU directly understands Python/C syntax" | CPU executes ISA; compilers/runtimes transform or interpret code |
| "JavaScript is always interpreted line by line" | Engines use multi-tier compilation and optimization |
| "JVM means completely platform-independent" | Requires a compatible JVM and environment dependencies |
| "`printf` = immediate system call" | stdio buffers and flushes according to stream rules |
| "Same CPU means the same binary runs" | OS, ABI, loader, and libraries must also match |
| "`-O3` always makes every program faster" | Depends on workload, compiler, code size, and conditions |
| "Zero compiler errors means the program is correct" | Logic bugs, UB, memory errors, and I/O failures can remain |

## 29. Self-study exercises with suggested answers

### Exercise 1 — Correct pipeline ordering

Given stages: **loading**, **compilation**, **execution**, **linking**, **assembly**, **preprocessing**. Order them for a typical native C pipeline.

**Answer:** preprocessing → compilation → assembly → linking → loading → execution. Tools may merge or hide steps; this sequence is the conceptual diagram.

### Exercise 2 — Headers and source files

`main.c` includes `progress.h` and calls `completion_ratio`. Why does compiling and linking `main.c` alone hit `undefined reference`?

**Answer:** headers hold **declarations**, not the definition inside `progress.c`. The linker requires an object/library containing the function definition.

### Exercise 3 — The `-c` flag

Does `cc -c main.c -o main.o` produce a runnable executable right away?

**Answer:** it typically produces relocatable object `main.o`, not a complete executable; linking with definitions and appropriate runtime is still required.

### Exercise 4 — Compile error or link error?

One C file misses a `;`. Another project has valid syntax yet two external definitions of the same function. Identify the suspected stage for each.

**Answer:** missing `;` is a syntax error at compilation; duplicate definitions are typically caught by the linker when combining objects.

### Exercise 5 — Distinguishing `.text` and `.bss`

Why can a program with a large zero-initialized global array consume more RAM at runtime than corresponding bytes stored inside the executable file?

**Answer:** regions like `.bss` are described by size and zero-initialized in the process image, avoiding storing raw zero bytes inside the file.

### Exercise 6 — Relocation

The compiler compiling `main.c` does not yet know where `completion_ratio` sits in the final output. What connects the call?

**Answer:** symbols and relocation metadata resolved by the linker when laying out the output; dynamic addresses may also be resolved by the loader per platform mechanisms.

### Exercise 7 — Files and processes

One `./progress` file is launched three times independently. How many source executable files exist and how many active processes can exist?

**Answer:** typically one executable artifact can spawn **three separate processes** if all three run concurrently; each has its own OS state and virtual address space.

### Exercise 8 — `main` is not the first entry point

Why might a debugger show startup/runtime code before entering `main`?

**Answer:** the loader transfers control to the entry point and startup code to initialize the C environment, libraries, and arguments before invoking `main`.

### Exercise 9 — Shared library errors

An executable linked cleanly on machine A, yet machine B reports a missing shared library at launch. Does that prove `main` is buggy?

**Answer:** no. This is a dependency/loader/ABI issue at load time. Inspect library metadata, search paths, versions, and architecture.

### Exercise 10 — ABI and ISA

Two machines both use x86-64; one runs Windows, one runs Linux. Can every native executable from the first run directly on the second?

**Answer:** no. Beyond ISA, executable format, ABI, OS, loader, and libraries must match.

### Exercise 11 — Python and compilers

When running `python main.py` on CPython, does the CPU read Python syntax directly as machine instructions?

**Answer:** no. CPython parses/compiles source into internal representations like bytecode and executes it via the runtime; the runtime itself runs as platform machine code.

### Exercise 12 — Java and bytecode

`javac` emits a `.class` file. Is that file always native CPU machine code that runs without a compatible JVM?

**Answer:** no. `.class` holds bytecode and metadata for the JVM model; it requires an appropriate runtime environment or a supporting ahead-of-time toolchain.

### Exercise 13 — System call or function call?

Does `printf` automatically mean one system call per printed character? Why?

**Answer:** no. `printf` is a stdio library function that buffers and batches output before invoking OS write calls.

### Exercise 14 — Header edits

Both `main.c` and `progress.c` include `progress.h`. If a function signature in the header changes, why must the build system rebuild both objects?

**Answer:** both translation units depend on the interface in the header. Reusing an old object risks mismatched type/ABI assumptions.

### Exercise 15 — Algorithmic optimization vs. compiler flags

An app runs `m` linear searches over an `n`-element list, costing `O(mn)`. Will enabling `-O3` turn it into `O(m+n)`?

**Answer:** no. Achieving expected `O(m+n)` with a hash table requires changing the data structure/lookup algorithm, not merely compiler flags.

### Exercise 16 — Separating I/O and logic

A program prints 0% instead of 75% when computing `3/4`, even though the executable loads and runs fine. Where should you look first?

**Answer:** division logic and data types, especially **integer division before casting**. This is a runtime semantic/algorithm bug, not a loader error.

### Exercise 17 — Securing library search paths

Someone suggests fixing a missing library error by adding an untrusted downloads directory to a privileged service's library search path. What is the danger?

**Answer:** the loader could load untrusted code into the process (library hijacking). Verify sources, directory permissions, and deployment config instead.

### Exercise 18 — Choosing inspection tools

A developer wants to know which shared libraries an ELF executable requires, which symbols remain unresolved in an object, and which system calls run at runtime. Name suitable tool classes.

**Hint:** `readelf` or ELF metadata inspectors; `nm` / symbol tools; a system-call tracer such as `strace` on Linux when authorized. Never run an untrusted binary just to inspect dependencies.

### Exercise 19 — Reproducible builds

Two machines check out the same source commit yet produce different binaries. List at least four causes.

**Answer:** compiler/linker versions, build flags, system libraries, dependencies, target ABI, embedded paths/timestamps, build environment, or non-deterministic codegen steps.

### Exercise 20 — Connecting the entire path

For `completion_ratio(3u, 4u, &ratio)` in `main.c`, trace from source files on disk to `Progress: 75.0%` appearing on the terminal, naming the responsible component at each stage.

**Hint:** preprocessor pulls declaration into translation unit → compiler checks call and emits code/reference → assembler emits object → linker resolves definition from `progress.o`, links runtime, builds executable → OS/loader maps segments and loads libraries → startup invokes `main` → CPU executes compiled division → stdio formats percentage → OS writes to stdout/terminal → program exits with status code.

## 30. System checklist: from source to reliable program

1. **Source:** are files, headers, function interfaces, and language rules consistent?
2. **Preprocessing:** do macros, include guards, and build flags select the intended code?
3. **Compilation:** have syntax/type diagnostics, warnings, and language standard versions been reviewed?
4. **Objects:** does each translation unit produce artifacts matching the target/ABI?
5. **Symbols:** do definitions and references share a contract without duplicates or omissions?
6. **Linking:** are objects, libraries, and required runtime code linked properly?
7. **Dynamic linking:** are shared-library dependencies compatible and present in the target environment?
8. **Format:** do ELF, PE, or Mach-O match the target OS/ISA/ABI?
9. **Loader:** are mappings, permissions, and dynamic loading set up validly?
10. **Startup:** do arguments, environment variables, and runtime initializers obey contracts?
11. **Memory:** are stack, heap, data lifetimes, and access permissions verified?
12. **CPU:** do algorithms pick suitable data structures and avoid UB or bad accesses?
13. **I/O:** are buffering, file paths, network connections, and OS errors handled properly?
14. **Security:** are dependencies, builds, loaded libraries, and process privileges verified?
15. **Testing:** have business outputs, edge cases, and failure paths been tested?
16. **Observability:** do debuggers, symbols, logs, metrics, and OS tools aid root-cause analysis?
17. **Reproducibility:** are toolchains, build flags, artifacts, and dependencies recorded?
18. **Portability:** has execution on target machines been tested in real target environments?
19. **Performance:** have build/startup/CPU/I/O been separated and measured on representative workloads?
20. **Maintainability:** when editing a header, library, or runtime, is it clear which modules must rebuild/retest?

## 31. Summary: separating layers to explain programs accurately

**Compilation** lowers source code under language rules; **assembly** creates machine code and object metadata for a target ISA/format; **linking** connects definitions, references, libraries, and relocations; **loading** sets up a live process environment; **runtime/startup** prepares and calls application code; and the **CPU** executes instructions in coordination with **memory and the OS**.

No single stage guarantees a correct program on its own: valid syntax does not prove symbols exist, successful linking does not prove the loader will find libraries, reaching `main` does not prove the algorithm returns right results, and passing on one machine does not guarantee portability, security, or adequate performance.

The cornerstone of computer science thinking is **keeping contracts clear at every layer**: types and semantics at the language level, symbols/ABI at the binary level, memory mappings/permissions at the OS level, and correctness and complexity at the algorithm level. When languages or runtimes change, the technical path varies, yet separating responsibilities continues to guide learning, debugging, and building dependable real-world systems.

**Key takeaway:** **source code is not executed directly by the CPU as plain text**. In common native pipelines, programs traverse **preprocessing → compilation → assembly → linking → loading → execution**; with bytecode, interpreters, and JITs, translation happens at different points. Distinguish **source, object, executable, process, runtime, OS, and ISA**, diagnose faults at the exact right stage, and combine testing, dependency management, memory protection, and performance measurement to build production-grade software.
