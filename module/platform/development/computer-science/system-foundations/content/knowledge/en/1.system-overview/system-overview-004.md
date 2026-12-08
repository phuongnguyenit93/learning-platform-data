# Journey of a Program: From Source Code to a Running Process

A source code file is not yet a running program. Before the CPU can execute instructions, source code must be processed according to the programming language, translated into machine code, linked with required components, loaded into memory by the operating system, and initialized as a process. Only then does the CPU execute the program's instructions under the management of the operating system.

You can view this journey as a chain of transformations:

**Source code → preprocessing → compilation → assembly → linking → executable → program loading → runtime startup → running process.**

Each stage has its own responsibilities and error classes. Syntax errors usually appear during compilation; missing symbol errors can appear during linking; missing library errors can occur during loading; memory access or logic errors often appear only during execution. Understanding this chain helps learners read error messages, choose the right diagnostic tools, and explain how an application becomes a process scheduled on the CPU.

This lesson uses a C program on Linux/ELF as a running example because every step can be observed clearly with GCC, binutils, and OS interfaces. The general concepts apply across many languages and platforms, even when file names, executable formats, and runtimes differ.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish source code, machine code, object files, executables, and processes.
2. Describe the preprocessing, compilation, assembly, and linking stages.
3. Explain the roles of symbols, relocations, static libraries, and shared libraries.
4. Identify the basic structure of an ELF file and distinguish sections from segments.
5. Describe how the operating system loads a program, sets up its address space, and initializes its stack.
6. Explain the roles of the dynamic linker, runtime startup, and `main`.
7. Trace how a program invokes system calls to use kernel resources.
8. Distinguish an executable file from a process, and describe scheduling and process lifecycles.
9. Use Linux tools to inspect executables and running processes.

## 1. From Source Code to a Running Program

### 1.1. Concepts Not to Confuse

| Concept | What Is It? | Example |
| --- | --- | --- |
| **Source code** | Text written in a programming language | `hello.c`, `main.cpp` |
| **Intermediate representation (IR)** | Intermediate form used by compilers for analysis/optimization | LLVM IR, GIMPLE |
| **Assembly** | Textual form close to architectural machine instructions | `hello.s` |
| **Object file** | Machine code and metadata not necessarily fully linked | `hello.o` |
| **Executable** | Structured file for the OS or runtime to load and run | ELF executable on Linux |
| **Process** | A managed execution instance with state and resources | PID 2450 |
| **Thread** | A schedulable execution unit within a process or runtime model | Application main thread |

An executable file can be run multiple times to create multiple processes. Processes can share the same executable file on disk while having separate states, address spaces, and PIDs. Conversely, a process can create multiple threads to perform tasks within the same address space.

### 1.2. The Overall Picture

~~~mermaid
flowchart TD
    A["Source code .c / .cpp"] --> B["Preprocessing"]
    B --> C["Compilation"]
    C --> D["Assembly"]
    D --> E["Object file .o"]
    E --> F["Linking"]
    F --> G["Executable file"]
    G --> H["Shell / runtime requests execution"]
    H --> I["execve and kernel loader"]
    I --> J["Memory mappings, stack, libraries"]
    J --> K["Runtime startup"]
    K --> L["main()"]
    L --> M["Running process"]
~~~

Tools can combine these steps. For example, `gcc hello.c -o hello` typically invokes the preprocessor, compiler, assembler, and linker in a single run. Understanding each step lets us separate the pipeline when troubleshooting errors or inspecting intermediate outputs.

### 1.3. Compilation vs. Interpretation

Not every language produces a standalone machine-code file in the same way:

- **Native compilation:** source code is compiled into machine code for the target architecture, usually linked into an executable or library.
- **Interpretation:** a runtime reads and executes the program under an interpretation model.
- **Bytecode and virtual machines:** source code is compiled to bytecode; a runtime/VM executes or further compiles it.
- **JIT (Just-in-Time compilation):** parts of code are compiled to machine code while the program runs, often guided by observed runtime behavior.

A Java application is typically compiled to bytecode and loaded/executed by the JVM; JavaScript engines may interpret and JIT-compile; C is typically compiled to native machine code. However, models can mix: runtimes for interpreted languages may still rely on native machine code for libraries or optimized paths.

## 2. Preprocessing

### 2.1. What Does Preprocessing Do?

In C/C++, preprocessing handles directives starting with `#` before the compiler parses the main syntax. Common tasks include:

- Expanding macros with `#define`.
- Inserting header contents via `#include`.
- Selecting compilation branches with `#if`, `#ifdef`, `#ifndef`.
- Handling certain compiler-specific directives such as `#pragma`.

Example:

~~~c
#include <stdio.h>

#define GREETING "Xin chao"

int main(void) {
    printf("%s\n", GREETING);
    return 0;
}
~~~

After preprocessing, header contents are inserted into the translation unit and the macro `GREETING` is replaced with the corresponding string. The output file is usually much larger than the original source because headers can include numerous declarations and nested headers.

### 2.2. Inspecting Preprocessed Output

With GCC:

~~~sh
gcc -E hello.c -o hello.i
~~~

- `-E` stops after preprocessing.
- `hello.i` contains code with macros expanded and headers included.
- The compiler does not generate machine code at this step.

Do not edit preprocessed files directly to change application logic except for experiments. They are useful intermediate artifacts for checking macros, include paths, and conditional branches.

### 2.3. A Header Is Not the Library Itself

A header typically provides function declarations, data types, macros, and interfaces needed at compile time. It does not necessarily contain the actual function implementations.

For example, `stdio.h` declares interfaces such as `printf`; the C library implementation is provided by the library linked into the program. Thus, the compiler finding a header does not guarantee the linker will find the corresponding library.

## 3. Compilation

### 3.1. The Compiler Analyzes and Transforms Code

After preprocessing, the compiler typically performs:

1. **Lexical analysis:** breaks character streams into tokens such as keywords, variable names, operators, and constants.
2. **Parsing:** checks grammatical structure and builds syntax trees.
3. **Semantic analysis:** checks data types, declarations, scoping, and semantic rules.
4. **Intermediate representation:** translates the program into an intermediate form suited for analysis and optimization.
5. **Optimization:** transforms code to reduce work or leverage the target architecture while preserving required semantics.
6. **Code generation:** emits assembly or machine code for the target architecture.

Exact names and order vary across compilers. A compiler may have multiple IRs, multiple optimization passes, and architecture-specific stages.

### 3.2. Example Compilation Errors

~~~c
int main(void) {
    int count = 10
    return count;
}
~~~

The declaration line is missing a semicolon. The compiler reports a syntax error and cannot produce a valid object file. This differs from a linker error failing to find a declared function.

Another example:

~~~c
int main(void) {
    return unknown_function();
}
~~~

Depending on the C standard and compiler mode, the compiler may emit a warning or error about the missing declaration; if it still generates an object file in permissive modes, the linker may later report an undefined symbol definition. In modern C, calling an undeclared function is invalid.

### 3.3. Generating Assembly Code

You can instruct GCC to stop at assembly code:

~~~sh
gcc -S hello.c -o hello.s
~~~

`hello.s` is assembly text matching the architecture and syntax chosen by the compiler. You can see load, store, add, jump, and function-call instructions along with data directives.

Assembly lets you inspect how the compiler translated high-level expressions into machine instructions. However, do not expect every line of C to map to a single assembly line: optimizations may eliminate variables, fold expressions, inline functions, or reorder instructions within allowed bounds.

### 3.4. Optimization and Correctness

Compilers can apply optimization levels such as `-O0`, `-O1`, `-O2`, `-O3`, or custom profiles. Optimizations can:

- Eliminate computations that do not affect results.
- Inline certain functions.
- Optimize loops.
- Allocate variables to registers.
- Reorder instructions when semantics permit.
- Vectorize loops to process multiple elements in a single SIMD instruction.

Optimizations are not allowed to arbitrarily alter language-guaranteed behavior. However, undefined behavior in C/C++ allows compilers to assume that situation never occurs, producing unexpected results if the program violates language rules.

## 4. Assembly

### 4.1. Assembly to Machine Code

The assembler translates assembly into machine code and creates an **object file**. An object file typically contains:

- Machine instruction bytes.
- Static and initialized data.
- A symbol table.
- Relocation records.
- File-format metadata and optional debug information.

On Linux, common object files use the ELF relocatable format (ET_REL). It cannot normally be executed directly as a complete program because final addresses and external symbols still need resolution by the linker.

~~~sh
gcc -c hello.c -o hello.o
file hello.o
readelf -h hello.o
~~~

The `-c` flag compiles and assembles without linking into an executable.

### 4.2. What Is a Symbol?

A **symbol** is a name representing an entity in a program, such as:

- Function `main`.
- Function `printf` referenced from a library.
- A global variable.
- An object or function defined in another object file.

A symbol can be defined in the current object, declared as needing resolution elsewhere, or hidden/stripped according to linkage rules. The linker uses symbol tables to match references with their definitions.

### 4.3. Relocation

When the assembler creates an object file, it may not yet know the final address of a function or variable in the executable. It leaves **relocation** entries so the linker or dynamic loader can patch references once final locations are known.

For example, object A calls `calculate` defined in object B. When assembling object A, the final address of `calculate` may be unknown. The linker combines both objects, locates the symbol, and applies relocations so the call instruction targets the right address.

Relocation is also critical for PIE executables and shared libraries because they can be loaded at different addresses across runs.

## 5. Linking

### 5.1. What Does the Linker Do?

The **linker** combines object files and libraries into an executable or a new library. Common tasks include:

- Merging corresponding sections.
- Finding and resolving symbols across multiple objects.
- Processing relocations.
- Creating segments and metadata needed by the loader.
- Recording the entry point and library dependencies.
- Applying choices such as static linking, dynamic linking, and PIE.

Example program spanning two files:

~~~c
/* main.c */
#include <stdio.h>

int add(int a, int b);

int main(void) {
    printf("%d\n", add(4, 5));
    return 0;
}
~~~

~~~c
/* math.c */
int add(int a, int b) {
    return a + b;
}
~~~

Compile separately and link:

~~~sh
gcc -c main.c -o main.o
gcc -c math.c -o math.o
gcc main.o math.o -o calculator
./calculator
~~~

Output:

~~~text
9
~~~

If `math.o` is omitted from the link command, the linker will not find the definition of `add` and will typically report an undefined reference error.

### 5.2. Static Libraries

A static library is typically a packaged collection of object files, such as `.a` archives on Linux. The linker extracts the needed objects from the library and embeds the relevant code into the executable.

Advantages:

- No need to locate the matching shared library at runtime for statically linked code.
- Easier deployment in environments with restricted runtime libraries.
- Library code versions are fixed into the executable at link time.

Limitations:

- Executables are typically larger.
- If a library is updated, statically linked programs generally must be rebuilt to receive fixes.
- Multiple executables may duplicate copies of the same library code.

Fully static linking with every system component is not always straightforward; some libraries or features may still depend on the runtime environment.

### 5.3. Shared Libraries

A shared (dynamic) library is loaded and used while a program runs. On Linux they are commonly `.so`; on Windows `.dll`; on macOS `.dylib`.

Advantages:

- Multiple processes can share library code pages in RAM.
- Libraries can be updated independently of executables when ABI compatibility is preserved.
- Executables are typically smaller than when embedding all library code.

Limitations:

- Compatible libraries and versions must be found at runtime.
- ABI changes or missing libraries can prevent the program from starting.
- Loading, relocation, and symbol resolution carry startup/runtime overhead.

### 5.4. Dynamic Linker/Loader

For dynamically linked ELF executables, the file typically has a `PT_INTERP` entry specifying the path to the dynamic linker/loader, such as glibc's loader on Linux. When the kernel loads the executable, it can load this loader; the loader then locates shared libraries, maps them, processes relocations, and prepares control transfer to the program.

Distinguish between:

- **Static linker:** runs during the build, producing an executable or library from objects and libraries.
- **Dynamic linker/loader:** runs at program startup, loading shared libraries and resolving needed dynamic bindings.

The word "linker" is sometimes used for both, yet they operate in different stages.

### 5.5. Inspecting Library Dependencies

On Linux:

~~~sh
readelf -d calculator
~~~

You can view dynamic entries such as `NEEDED`, showing which libraries the executable requires. To see the interpreter path:

~~~sh
readelf -l calculator
~~~

Look for the `INTERP` segment. The `ldd` tool is also commonly used to print resolved shared libraries on a system, though `ldd` should not be run on untrusted executables; depending on platform and implementation, inspection can trigger code execution. For untrusted files, prefer reading metadata with `readelf` or appropriate static analysis tools.

## 6. ELF Executables on Linux

### 6.1. What Is ELF?

**ELF (Executable and Linkable Format)** is the standard binary format on Linux for executables, object files, shared libraries, and core dumps.

The ELF header reports information such as:

- File type: relocatable, executable, shared object, or core.
- Target architecture and 32/64-bit class.
- Endianness.
- Entry point.
- Offset and size of the program header table.
- Offset and size of the section header table.

Inspect the ELF header with:

~~~sh
readelf -h calculator
~~~

Not all platforms use ELF. Windows typically uses PE/COFF; macOS uses Mach-O. Concepts like objects, symbols, segments, relocations, and loaders still appear under corresponding names and formats.

### 6.2. How Do Sections Differ from Segments?

This is a key distinction when reading ELF files:

- **Sections** serve the linking and analysis view: `.text`, `.rodata`, `.data`, `.bss`, symbol tables, relocations, and debug information.
- **Segments** serve the program-loading view: program headers describe regions to map into memory along with access permissions and sizes.

One segment can contain multiple sections. The kernel loader relies primarily on program headers—especially `PT_LOAD` segments—to map an executable into an address space. Do not assume the kernel loads each section individually.

| Common Section | Contents |
| --- | --- |
| `.text` | Machine instructions |
| `.rodata` | Read-only data such as string literals |
| `.data` | Initialized global/static variables |
| `.bss` | Uninitialized or zero-initialized global/static variables |
| `.symtab` | Full symbol table if retained |
| `.strtab` | Symbol name strings |
| `.debug_*` | Debug info if generated by the build |

`.bss` normally does not store all those zero bytes in the file. Section/segment metadata states the allocation size needed; the loader ensures the corresponding memory is zero-initialized per format rules.

### 6.3. Segment Permissions

Mapped segments typically carry permissions such as:

- Read (R): readable.
- Write (W): writable.
- Execute (X): executable as instructions.

Permission separation reduces the risk of data being executed as code or code being modified unintentionally. Code regions are typically mapped read/execute, while data regions are read/write and non-executable. Exact policies depend on the executable, loader, kernel, and architecture.

## 7. The Operating System Loads the Program

### 7.1. The Shell Requests Command Execution

When a user enters:

~~~sh
./calculator 12 30
~~~

The shell parses the command, separates the program name and arguments, locates the executable via path or `PATH` if no explicit path is given, and asks the operating system to run it.

A typical shell may create a child process via `fork` or an equivalent mechanism, and the child calls `execve` to replace its current image with the new program. The parent shell normally waits for the child to finish for foreground commands; for background commands, the shell can continue accepting other commands.

Not every shell command spawns a new process. Built-in commands like `cd` are usually executed directly inside the shell process because changing a child process's working directory would not change the parent shell's directory.

### 7.2. What Does `execve` Do?

On Unix/Linux, `execve(path, argv, envp)` asks the kernel to replace the running program in the calling process with a new program.

Key points:

- `execve` generally does not create a new PID; the calling process keeps its PID.
- The old address space is replaced with the new image if exec succeeds.
- The kernel checks execute permissions and file format.
- The kernel sets up required mappings, the initial stack, and startup info passed to the program.
- Descriptors marked close-on-exec are closed; other descriptors may remain open according to rules.
- If exec succeeds, control never returns to instructions after the exec call in the old image.

If the shell forked a child process and the child called `execve`, the child's PID stays the same across the image replacement. That is why the process ID shown by process tools matches the child created before the new program ran.

### 7.3. The Kernel Maps the Executable into Memory

For an ELF executable, the kernel reads the ELF header and program headers to identify segments to load. `PT_LOAD` regions are mapped into the virtual address space with appropriate permissions. Some pages may be loaded using demand paging: they are only brought into physical RAM when accessed by the process.

The kernel also sets up:

- The initial stack containing command-line arguments, environment variables, and the auxiliary vector.
- Zero-initialized data regions where a segment's memory size exceeds its file size.
- The entry point to begin execution.
- Initial process and thread state.
- The dynamic linker if the executable specifies `PT_INTERP`.

The entire executable is not necessarily read into RAM immediately at startup. Memory mapping and demand paging allow the system to load pages on demand.

### 7.4. Initial Stack, `argv`, and `envp`

A C program receives arguments via:

~~~c
int main(int argc, char *argv[])
~~~

- `argc`: number of elements in the argument array.
- `argv`: array of pointers to argument strings; `argv[0]` is usually the name/path used to invoke the program.
- Environment variables are passed via the process environment and can be accessed with `getenv` or via `envp` in some runtime interfaces.

The kernel prepares the initial strings and pointers on the stack following the platform ABI. The C runtime sets up required structures before calling `main`.

## 8. Process Address Space

### 8.1. Common Memory Regions

A native process typically has several mapped regions:

~~~text
Virtual address space of a process (conceptual model)

High addresses
┌──────────────────────────────────────┐
│ Main thread stack                    │
│ argv, envp, and call frames          │
├──────────────────────────────────────┤
│ mmap region / shared libraries       │
│ dynamic linker and other mappings    │
├──────────────────────────────────────┤
│ Heap                                 │
│ dynamic allocations, e.g. malloc     │
├──────────────────────────────────────┤
│ BSS                                  │
│ uninitialized global/static vars     │
├──────────────────────────────────────┤
│ Data                                 │
│ initialized global/static vars       │
├──────────────────────────────────────┤
│ Text / code                          │
│ program machine instructions         │
└──────────────────────────────────────┘
Low addresses
~~~

This diagram is not to scale, and exact ordering can vary by architecture, ABI, ASLR, linker, and runtime. The stack usually grows toward lower addresses on many common architectures; the heap has its own management and is not always a single simple contiguous region.

### 8.2. ASLR

**ASLR (Address Space Layout Randomization)** randomizes certain memory region locations when a program is loaded, such as the stack, mmap region, libraries, and PIE executables. The goal is to make it harder for attackers to guess exact addresses of code or data.

ASLR does not replace bounds checking, memory-safe programming, or other protections. It is an exploitation-mitigation layer; effectiveness depends on entropy, configuration, executable type, and whether address leaks occur.

### 8.3. Heap and Stack Are Different

- **Stack:** typically holds call frames, local variables tied to call lifetimes, and return addresses. Allocation and deallocation usually happen automatically per function-call rules.
- **Heap:** used for dynamically allocated objects; the program or allocator manages lifetimes via APIs such as `malloc`/`free`.

Not every local variable necessarily lives on the stack: the compiler can keep values in registers or optimize them away. Similarly, the heap can span multiple regions managed by an allocator rather than a single mapping.

## 9. Dynamic Loader and Runtime Startup

### 9.1. The Dynamic Loader Runs Before `main`

For dynamically linked executables, the kernel loads the dynamic linker specified in `PT_INTERP`. The dynamic linker can:

1. Read the list of required libraries.
2. Locate libraries using system search rules.
3. Map shared libraries into the address space.
4. Perform relocations and symbol resolution.
5. Prepare required runtime structures.
6. Transfer control to the program's entry point.

Mechanisms like lazy binding or immediate binding affect when certain symbols are resolved. Details depend on the ABI, linker, loader, and configuration.

### 9.2. Why Is `main` Not the First Instruction?

In a native C program on Linux, the executable's entry point is typically a symbol such as `_start`, not `main`. Startup code from the C runtime (CRT) sets up the execution environment, runs platform-specific library initializers and global constructors, and then calls `main`.

When `main` returns, the runtime normally converts its return value into the process exit code and invokes appropriate termination routines. Thus, `main` is the C-language entry point written by the developer, while `_start` is the executable/ABI-level entry point.

~~~text
Kernel loads executable
        │
        ▼
Dynamic linker (if needed)
        │
        ▼
Entry point: _start
        │
        ▼
C runtime startup
        │
        ├── prepares runtime environment
        ├── runs required initializers
        ▼
      main()
        │
        ▼
  return / exit()
        │
        ▼
Kernel reclaims resources
~~~

Executables written in other languages may use different entry points and runtime startups. For instance, the JVM initializes its runtime and class loaders before calling a Java application's `main` method.

## 10. While the Program Runs: CPU, Libraries, and Kernel

### 10.1. The CPU Executes Machine Instructions

Once the runtime transfers control to the program, the CPU runs the fetch-decode-execute cycle per its architecture. The program counter (instruction pointer) tracks the next instruction; registers hold operands and temporary state.

Instructions can:

- Perform arithmetic/logic operations in the ALU.
- Read or write memory through caches and the MMU.
- Branch or call functions.
- Execute special instructions to trap into the kernel or handle interrupts.

Machine code runs directly on the CPU; the OS does not interpret C lines one by one once a native program is loaded.

### 10.2. User Mode and Kernel Mode

Ordinary applications run in **user mode**, where hardware and memory access is restricted. The kernel runs in **kernel mode** with higher privileges to manage memory, processes, devices, and system resources.

When a program needs to read a file, create a socket, or request memory from the kernel, it uses a system call or a runtime API that triggers a system call. The CPU switches to privileged mode per architectural rules; the kernel validates arguments, performs the operation, and returns results.

~~~mermaid
sequenceDiagram
    participant App as Application (user mode)
    participant Lib as Library / runtime
    participant Kernel as Kernel (kernel mode)
    participant Dev as Device / filesystem
    App->>Lib: call data-read API
    Lib->>Kernel: read system call
    Kernel->>Kernel: validate descriptor and permissions
    Kernel->>Dev: request data if needed
    Dev-->>Kernel: data / status
    Kernel-->>Lib: return byte count or error
    Lib-->>App: return API result
~~~

Not every library call produces a system call. For instance, string operations or math can run purely in user space. An API like `printf` may format and buffer data in user space before calling `write` to push data down to the kernel.

### 10.3. File Descriptors and Resources

On Unix/Linux, processes use file descriptors to reference open files, pipes, sockets, and certain I/O objects. Common standard descriptors:

- 0: standard input (stdin).
- 1: standard output (stdout).
- 2: standard error (stderr).

When a program calls `open`, the kernel creates or locates the corresponding open object and returns a descriptor. On `read` or `write`, the kernel uses the descriptor to look up the object and verify permissions. Descriptors belong to the process's table; underlying kernel objects can be referenced by multiple descriptors or processes per OS rules.

### 10.4. Buffered I/O

`printf` belongs to the C library. It can write data into a user-space buffer and only call `write` when the buffer fills, when flushed, or when the program exits normally. Therefore, one `printf` call does not necessarily correspond to one `write` system call.

This matters when observing with `strace`: syscall counts can be smaller than library call counts. If a program terminates abnormally, data sitting in user-space buffers may never be flushed.

## 11. How Are Processes Scheduled?

### 11.1. Processes Do Not Monopolize the CPU Continuously

The OS manages many processes and threads with a finite number of CPU cores. The **scheduler** decides which thread runs on which core and for how long.

Process/thread states are commonly summarized as:

- **Running:** currently executing on a CPU.
- **Runnable/Ready:** ready to run, waiting to be assigned a CPU.
- **Blocked/Waiting:** waiting for I/O, an event, or a resource.
- **Stopped:** paused by an OS mechanism.
- **Zombie (on Unix/Linux):** terminated, yet retaining exit status until collected by the parent process.

Exact state names and models vary by OS. On Linux, `ps` displays states like R, S, D, T, Z by its conventions.

### 11.2. Context Switch

When switching the CPU from one thread to another, the kernel saves necessary state of the current thread and restores state of the next thread. This operation is a **context switch**.

Saved state may include:

- CPU registers and instruction pointer.
- Stack pointer.
- Scheduling metadata.
- Address space and protection state.
- Floating-point/SIMD state when needed.

Context switches have costs: kernel time, cache/TLB impacts, and loss of locality. More threads do not automatically make a program faster; too many runnable threads can increase CPU contention and switching overhead.

### 11.3. When Does a Process Wait?

A process or thread can become blocked when:

- Waiting to read data from disk or network.
- Waiting on a mutex or condition variable.
- Waiting for a child process to exit.
- Waiting on a timer or event.
- Waiting for a buffer or resource not yet ready.

When the event completes, the kernel moves the thread back to runnable. The scheduler assigns a CPU when appropriate. This is how the OS shares CPUs across programs while they wait on I/O or coordinate.

## 12. Process Lifecycle

A common lifecycle on Unix/Linux:

~~~text
Shell / parent process
       │
       ├── fork() or posix_spawn()
       │       │
       │       ▼
       │    Child process
       │       │
       │       ├── execve() loads new program
       │       │
       │       ▼
       │    Running / Runnable
       │       │
       │       ├── wait for I/O / event ──> Blocked
       │       │                              │
       │       │                              └── event done ──> Runnable
       │       │
       │       ├── exit
       │       ▼
       │    Exit / Zombie (temporary)
       │       │
       └── wait()/waitpid() reaps status
               │
               ▼
          Resources reclaimed
~~~

Key points to remember:

- `fork` creates a child process on Unix/Linux; `execve` replaces the program image in the calling process.
- A process can terminate normally with an exit code or due to a signal/error.
- The parent process can use `wait`/`waitpid` to reap the child's exit status.
- The kernel reclaims most resources upon termination; the zombie state keeps minimal metadata until reaped.
- On Windows, process creation and lifecycle APIs follow their own model; do not apply fork/exec terminology verbatim to every platform.

## 13. End-to-End Practical Example

### 13.1. C Source Code

Save the following into `hello.c`:

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int initialized_global = 42;
int zero_initialized_global;

int main(int argc, char *argv[]) {
    int local_value = 7;
    int *heap_value = malloc(sizeof(*heap_value));

    if (heap_value == NULL) {
        perror("malloc");
        return 1;
    }

    *heap_value = 99;

    printf("PID: %ld\n", (long)getpid());
    printf("argc: %d\n", argc);
    printf("argv[0]: %s\n", argc > 0 ? argv[0] : "(none)");
    printf("HOME: %s\n", getenv("HOME") ? getenv("HOME") : "(unset)");

    printf("global: %p\n", (void *)&initialized_global);
    printf("bss:    %p\n", (void *)&zero_initialized_global);
    printf("local:  %p\n", (void *)&local_value);
    printf("heap:   %p\n", (void *)heap_value);

    free(heap_value);
    return 0;
}
~~~

This program demonstrates PID, command-line arguments, environment variables, and several variable addresses. Printed addresses change between runs when ASLR is enabled; layout also depends on compiler and architecture. Do not infer a fixed layout for all processes from these values.

### 13.2. Separating Build Stages

~~~sh
# 1. Preprocessing
gcc -E hello.c -o hello.i

# 2. Compilation to assembly
gcc -S hello.c -o hello.s

# 3. Assembly to object
gcc -c hello.c -o hello.o

# 4. Linking to executable
gcc hello.o -o hello

# 5. Run with arguments
./hello first second
~~~

The GCC driver selects the appropriate compiler, assembler, and linker. `.i`, `.s`, and `.o` files let you inspect each intermediate artifact. For regular builds, a single command works:

~~~sh
gcc -Wall -Wextra -O2 hello.c -o hello
~~~

### 13.3. Inspecting Format and Symbols

~~~sh
file hello
readelf -h hello
readelf -l hello
readelf -S hello
readelf -d hello
nm hello
objdump -d hello
~~~

- `file`: identifies file type, architecture, and key traits.
- `readelf -h`: prints the ELF header.
- `readelf -l`: inspects program headers/segments.
- `readelf -S`: inspects section headers.
- `readelf -d`: inspects the dynamic section if present.
- `nm`: lists symbols based on retained information.
- `objdump -d`: disassembles machine code into assembly.

Stripped executables may lack full symbol/debug information; `nm` output can therefore be smaller than on object files.

### 13.4. Observing System Calls

On Linux, `strace` traces system calls made by a program:

~~~sh
strace -f -e trace=execve,openat,mmap,brk,read,write,close ./hello first
~~~

You can observe activities such as:

- `execve`: loads the program image.
- `openat`: opens files, such as shared libraries or configs.
- `mmap`: maps memory regions, libraries, or files.
- `brk`: adjusts part of the traditional heap region on Linux.
- `read`/`write`: reads/writes via the kernel.
- `close`: closes descriptors.

Not every heap allocation calls `brk`; allocators may use `mmap` or reuse existing regions. Nor does every library call trigger a system call.

### 13.5. Inspecting a Running Process

To keep a process alive long enough to inspect, you can add a brief sleep to the example or run a test program with a wait loop. Then run:

~~~sh
ps -o pid,ppid,stat,comm,args -p 12345
cat /proc/12345/status
cat /proc/12345/cmdline
cat /proc/12345/maps
readlink /proc/12345/exe
~~~

Replace `12345` with the actual PID.

- `status`: state, PID/PPID, thread count, and memory info.
- `cmdline`: launch arguments separated by NUL bytes.
- `maps`: virtual address regions and mapping permissions.
- `exe`: link to the executable used by the process.

The `/proc` interface is Linux-specific. Read permissions on some files may be restricted by user, namespace, or security policy.

## 14. Common Errors by Stage

| Stage | Symptom | Possible Cause | What to Check |
| --- | --- | --- | --- |
| Preprocessing | `fatal error: header.h: No such file` | Missing header or wrong include path | Check packages/headers and `-I` flags |
| Compilation | Syntax error, type error | Invalid syntax or data types | Read the first error line and check declarations |
| Assembly | Unsupported instruction/architecture | Assembly mismatches target or assembler | Check compiler target and toolchain |
| Linking | `undefined reference` | Missing symbol definition or library | Check objects, library order, and linker flags |
| Loading | `No such file or directory` even when executable exists | Possibly missing dynamic loader in `PT_INTERP` | Run `readelf -l` to check interpreter |
| Library Loading | `error while loading shared libraries` | Missing or unlocated shared library | Check `NEEDED`, library paths, and versions |
| Runtime Startup | Crash before `main` | Runtime, constructor, loader, or env config | Use debugger or loader logging |
| Execution | Segmentation fault | Invalid memory access, use-after-free, stack overflow | Debugger, core dump, sanitizers |
| I/O | Permission denied or read/write error | Permissions, descriptor, filesystem, or device | Check `errno`, permissions, and kernel logs |
| Performance | Low CPU yet program runs slowly | Waiting on I/O, locks, scheduler, or network | Measure wait time, system calls, and profile |

A "No such file or directory" message when launching an executable does not necessarily mean the executable itself is missing. For dynamically linked ELF files, the kernel may be unable to locate the interpreter named in `PT_INTERP`. This illustrates how reading executable metadata saves diagnostic time.

## 15. Differences Across Platforms and Languages

The Linux/C build and load pipeline clarifies core concepts, though each ecosystem organizes details differently:

| Platform / Language | Artifact or Intermediate Code | Runtime / Loader |
| --- | --- | --- |
| C/C++ on Linux | ELF object, ELF executable, shared object | Kernel ELF loader, dynamic linker, C/C++ runtime |
| Windows native | COFF object, PE executable/DLL | Windows loader and corresponding runtime |
| macOS native | Mach-O object/executable/dylib | dyld and runtime |
| Java | Bytecode in class/JAR | JVM, class loader, JIT |
| .NET | IL in assemblies | CLR, JIT, or AOT mechanisms |
| Python | Source code and bytecode depending on version/runtime | Python interpreter and native runtime |

Even when two languages produce native code, ABIs, calling conventions, object formats, exception handling, and runtime startup can differ. Thus, tools like `readelf` apply only to ELF; PE or Mach-O require their own tools.

## 16. Self-Check Exercises

### Exercise 1: Distinguishing Files and Processes

A `server` file is launched twice. Can two processes run from the same file? Do they share the same PID?

**Hint:** Two processes can run from the same executable on disk. Each process has its own PID and separate execution state.

### Exercise 2: Pinpointing the Error Stage

The compiler generated `main.o`, yet the link step reports `undefined reference to calculate`. Which stage failed and what should be checked?

**Hint:** Linking error. Check the object/library containing `calculate`, symbol naming, linkage, and whether the linker command includes that object/library.

### Exercise 3: Headers vs. Libraries

The compiler finds `stdio.h`, yet the linker cannot find a custom library. Why is there no contradiction?

**Hint:** Headers supply declarations for the compiler to check calls; libraries hold implementations for the linker to bind. The two file types are searched via different paths and mechanisms.

### Exercise 4: Is `main` the Entry Point?

Why does a C program typically begin execution at `_start` before calling `main`?

**Hint:** Runtime startup must set up the environment, run initializers, and prepare arguments before transferring control to `main`.

### Exercise 5: Sections and Segments

Is `.text` a section or a segment? Which structure does the kernel ELF loader typically use to know what regions to map?

**Hint:** `.text` is a section. Loaders typically rely on program headers and `PT_LOAD` segments to map executables.

### Exercise 6: Static and Dynamic Linking

A dynamically linked program fails to run because a shared library is missing. Why can a statically linked program avoid that library-lookup failure for statically linked code?

**Hint:** Required library code was embedded into the executable at build time. However, a "static" program may still depend on certain runtime components or external resources depending on configuration.

### Exercise 7: `execve` and PID

A child process successfully calls `execve`. Does its PID change? How does its address space change?

**Hint:** The PID typically remains unchanged; the program image and address space are replaced with the new executable. Descriptors without close-on-exec may remain open.

### Exercise 8: System Calls

A program calls `printf` ten times, yet `strace` shows only one `write` system call. How can this be explained?

**Hint:** `printf` can buffer output in user space; multiple calls are batched before the library invokes `write`.

### Exercise 9: Addresses Changing Between Runs

The same executable prints different function or variable addresses across two runs. What causes can explain this?

**Hint:** ASLR and PIE can randomize mapping locations. Runtime, loader, and memory layout also affect addresses.

### Exercise 10: Slow Program with Low CPU Usage

What causes can make a process take a long time while CPU utilization stays low?

**Hint:** The process may be blocked waiting on I/O, network, locks, or events; it may also be throttled by external resources. Inspect process state, system calls, wait times, and profiles.

## 17. Core Terminology

| Term | Meaning |
| --- | --- |
| **Source code** | Human-written code in a programming language |
| **Preprocessor** | Component handling macros and includes in C/C++ |
| **Compiler** | Component analyzing, optimizing, and lowering source code |
| **Assembler** | Translates assembly into machine code / objects |
| **Object file** | File holding machine code, data, symbols, and relocations not yet fully linked |
| **Linker** | Combines objects and libraries, resolving symbols and relocations |
| **Static library** | Library of objects linked into an executable at build time |
| **Shared library** | Library loaded and shared at runtime |
| **Dynamic linker/loader** | Component loading shared libraries and resolving dynamic bindings at runtime |
| **ELF** | Executable/object/shared-library format common on Linux |
| **Section / segment** | Organizational unit for linking/debugging / mapping unit for loading |
| **Symbol** | Name representing a function, variable, or linkable entity |
| **Relocation** | Metadata for patching address/symbol references during linking or loading |
| **Entry point / `_start`** | Executable/ABI-level starting point |
| **Runtime** | Environment supporting a program while running |
| **System call** | Interface requesting a service from the kernel |
| **Process / thread** | Managed execution instance / execution unit within a process |
| **Context switch** | Switching the CPU from one thread to another |
| **ASLR** | Randomizing memory region locations to reduce address predictability |
| **Demand paging** | Loading pages into RAM only when accessed |

A program only becomes a running process after multiple layers cooperate: the compiler generates valid code, the linker resolves references, the executable format describes loading, the kernel sets up the address space and process state, the runtime prepares the environment, and the CPU executes instructions. When the program needs files, networking, or system resources, it passes through APIs and system calls to ask the kernel. Understanding each boundary lets us pinpoint whether a bug occurs at build time, load time, or runtime, and makes clear why **an executable file is an artifact on disk while a process is a live execution managed by the operating system**.
