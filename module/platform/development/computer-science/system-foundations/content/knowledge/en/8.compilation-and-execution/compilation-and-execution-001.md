# Compilation, Assembly, Linking, Loading, and Intermediate Artifacts

A program written in a high-level programming language cannot be executed directly by the CPU. Before running, the source code typically goes through several stages: preprocessing, compilation, assembly, linking, and loading. Each stage transforms the program into a more suitable form, checks a specific set of conditions, and may produce intermediate files.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this topic connects knowledge of binary representation and the CPU with memory, processes, and the operating system. Understanding the toolchain that produces a program allows learners to explain why an error appears at compile time, at link time, or only at launch; and to understand how an executable file is brought into a process's address space.

## 1. The Big Picture

For an ahead-of-time compiled C program, the typical processing flow is:

```mermaid
flowchart LR
    A["Source code .c and headers .h"] --> B["Preprocessing"]
    B --> C["Compilation: parsing, optimization, code generation"]
    C --> D["Assembly"]
    D --> E["Object files .o / .obj"]
    E --> F["Linking with object files and libraries"]
    F --> G["Executable or library"]
    G --> H["Operating system loader"]
    H --> I["Process address space"]
```

The stages have distinct responsibilities:

| Stage | Typical Input | Primary Output | Responsibility |
|---|---|---|---|
| Preprocessing | Source code and headers | Expanded source code | Processes preprocessor directives, macros, and conditionally selected code blocks |
| Compilation | Preprocessed source code | Assembly code or intermediate representation | Performs syntactic parsing, semantic checking, optimization, and code generation for the target architecture |
| Assembly | Assembly code | Object file | Encodes machine instructions and generates information about symbols, data regions, and locations needing adjustment |
| Linking | Object files and libraries | Executable or library | Combines code units, resolves symbols, and handles addresses/relocations |
| Loading | Executable and required libraries | Process set up to begin execution | Maps the program into virtual memory, prepares the runtime environment, and transfers control |

This is a conceptual model. A compiler driver such as `gcc` or `clang` may invoke multiple subprograms while hiding them behind a single command. Some compilers integrate an assembler or generate object files directly, so users do not necessarily see every intermediate file. Systems using virtual machines or just-in-time (JIT) compilation have different execution pipelines; the end of this article distinguishes those cases.

## 2. Preprocessing: Preparing the Translation Unit

Before the compiler analyzes C code, the preprocessor handles directives starting with `#`. Common operations include:

- Expanding `#include` with the contents of the included file.
- Substituting macros declared with `#define`.
- Selecting or excluding code blocks based on conditions such as `#if`, `#ifdef`, and `#ifndef`.
- Handling other directives such as `#undef`, `#pragma`, and `#line` according to the rules of the language and compiler.

Example:

```c
#include <stdio.h>
#define DEFAULT_PORT 8080

int main(void) {
    printf("Port: %d\n", DEFAULT_PORT);
    return 0;
}
```

After preprocessing, the header contents are expanded into the translation unit and `DEFAULT_PORT` is replaced with `8080`. With GCC or Clang, you can inspect the output using:

```bash
gcc -E main.c -o main.i
```

A `.i` file is typically preprocessed C code. A header file `.h` is usually not compiled into a separate object file; its contents are brought into the translation unit via `#include`. Therefore, modifying a header can require recompiling multiple source files.

Preprocessing does not fully check the meaning of the program. For example, a macro may expand into a syntactically invalid expression; that error is typically caught in the subsequent parsing step. An invalid include path, on the other hand, can cause preprocessing to stop immediately with a header-not-found error.

## 3. Compilation: From High-Level Language to Target Code

The compiler takes a preprocessed translation unit and converts it into a form suitable for the target architecture. This work typically consists of the following steps:

1. **Lexical and syntactic analysis:** recognizes tokens, expression structures, statements, declarations, and program blocks.
2. **Semantic analysis:** checks data types, name scopes, function call rules, and language constraints.
3. **Intermediate representation (IR) generation:** converts the program into a structure easier to analyze and transform than the original source code.
4. **Optimization:** performs semantics-preserving transformations under the language's assumptions, such as eliminating redundant computations, constant propagation, or simplifying control flow.
5. **Code generation:** selects instructions, registers, and memory access patterns according to the target platform's instruction set, calling convention, and ABI.

A compiler can be organized into a front end that understands the source language, an optimizer operating on the IR, and a back end that generates code for a specific architecture. This organization allows multiple languages to share a single back end or a single language to be compiled for multiple architectures.

With GCC or Clang, the `-S` option stops after generating assembly code:

```bash
gcc -S main.c -o main.s
```

The `.s` file contains mnemonics and assembly directives, such as `mov`, `add`, labels, and directives declaring data regions. It lets humans inspect the generated code, though it is not the final executable format.

The output depends on the target architecture and compiler options. Code for x86-64 cannot natively run on ARM64; parameter-passing conventions, data type layouts, and object formats can also differ. Options such as `-O0`, `-O2`, or `-g` affect optimization and debugging information. Optimization can make machine code harder to map line-by-line back to source code, but that does not mean the program is allowed to alter its results under the language's semantics.

## 4. Assembly: Encoding Machine Instructions and Creating Object Files

The assembler translates assembly code into machine code. It processes mnemonics, operands, labels, and assembler directives. The result is typically an object file containing machine code, data, and metadata needed for linking or debugging.

An object file typically contains the following components:

- **Sections:** regions such as `.text` for code, `.data` for initialized data, and `.bss` for uninitialized or zero-initialized static/global data. Exact names and organization depend on the file format.
- **Symbol table:** describes defined or referenced symbols, such as function names and global variables.
- **Relocation entries:** indicate locations where an address or value needs to be adjusted once the linker knows the final layout.
- **Debug information:** information mapping machine code back to source code, variable names, and data types when requested.

With GCC or Clang, you can request an object file using `-c`:

```bash
gcc -c main.c -o main.o
```

The compiler driver typically runs preprocessing, compilation, and assembly, then stops before linking. If you already have an assembly file, you can invoke the assembler directly or use the driver to invoke it:

```bash
gcc -c main.s -o main.o
```

A `.o` file (on many Unix-like systems) or `.obj` file (commonly on Windows) is not necessarily a standalone runnable program. An object file may reference a function located in another file, such as `add`, whose final address is not yet determined. Symbol and relocation information enable the linker to complete that resolution.

Not every toolchain produces a visible `.s` file. Some compilers use an integrated assembler and generate `.o` directly; this does not eliminate the assembly role in the processing model.

## 5. Linking: Combining Code Units into a Product

A program can be split across multiple source files to organize code, reuse libraries, and reduce recompilation time. After each translation unit is turned into an object file, the linker combines them along with any required libraries.

Key responsibilities of the linker include:

1. **Symbol resolution:** finding matching definitions for external references. For example, `main.o` calls `add`, while `math_ops.o` defines `add`.
2. **Combining and laying out sections:** merging code and data regions from multiple inputs according to the file format rules and the corresponding linker script or configuration.
3. **Processing relocations:** filling in or adjusting addresses at locations marked in the object files.
4. **Generating the output structure:** writing headers, program/section tables, library import information, and metadata needed by the loader or other tools.

There are two common ways to link libraries:

| Linking Type | How It Works | Characteristics |
|---|---|---|
| Static linking | The linker extracts needed code parts from a static library and embeds them into the linked output | The output carries the selected library code; the file can be larger, and updating the library generally requires relinking |
| Dynamic linking | The program references a shared library; the library is mapped and linked at load time or runtime | Multiple processes can share the library's code pages; the program depends on a compatible library being present in the runtime environment |

On Unix-like systems, static libraries typically have the `.a` extension, while shared libraries typically have `.so` (Linux) or `.dylib` (macOS). On Windows, the corresponding common formats are `.lib` and `.dll`; the role of a `.lib` file depends on whether it is a static library or an import library for a DLL.

A static library is typically an archive containing multiple object files. The linker extracts only the needed members according to references and linking rules. With some linkers, the order of libraries on the command line matters: the object referencing a symbol should generally appear before the archive defining that symbol.

Example command linking two object files with GCC:

```bash
gcc main.o math_ops.o -o demo
```

This command invokes the linker along with the startup files and runtime libraries appropriate for the toolchain. Consequently, invoking `ld` directly usually requires the user to manually specify many additional components that the compiler driver already configures.

### Static Linking and Dynamic Linking in Practice

With static linking, library code is placed into the output file at build time. This reduces reliance on finding the exact shared library version at runtime, though it does not automatically make the program safe or completely standalone: the program can still depend on the operating system, runtime, data, or external services.

With dynamic linking, the executable records the required libraries and information for the dynamic loader to locate them. This makes it easier to update shared libraries and saves physical memory when multiple processes map the corresponding code pages. In return, a missing library, wrong version, or ABI incompatibility can prevent the program from launching.

Some toolchains support **Link Time Optimization (LTO)**. When the build preserves an appropriate intermediate representation, the linker can coordinate optimizations across multiple translation-unit boundaries. Thus, the boundary between compilation and linking can be more flexible than the simplified model above.

## 6. Loading: Bringing the Program into the Process Address Space

A linked executable is still data stored on a storage device. To run it, the operating system creates a process and sets up a virtual address space for the program. The loader coordinates with memory management and, if needed, the dynamic loader to prepare the code and libraries.

At a high level, the loading process includes:

1. Validating the file format and target architecture; identifying the regions to bring into the address space.
2. Mapping the necessary file segments into virtual memory with appropriate access permissions. Operating systems typically use file mapping rather than reading the entire program into RAM immediately; pages can be loaded on demand.
3. Setting up data regions, zero-initialized regions, the initial stack, and startup information such as command-line arguments and environment variables.
4. For dynamically linked programs, locating and mapping shared libraries, resolving dynamic references, and performing necessary relocations.
5. Running runtime initialization code, then transferring control to the program entry point according to the platform convention.

On Linux using the ELF format, the kernel reads the program headers to determine which segments to map. If the file specifies an ELF interpreter via `PT_INTERP`, the kernel also launches the specified dynamic linker; this component loads shared libraries and handles dynamic linking. Only after runtime initialization (typically starting at `_start`) does the program reach C's `main` function. Thus, `main` is usually not the direct entry point that the kernel jumps to.

Windows uses the PE format and has its own loading mechanism, import tables, and relocation rules. macOS uses Mach-O and its corresponding loading mechanism. Structural details differ, but the shared goal is to set up code, data, libraries, and initial state so the CPU can execute the program inside a process.

Segment mapping is also tied to memory permissions. Code regions typically have read and execute permissions, whereas data regions typically have read/write permissions. This layout supports the operating system's memory protection mechanisms. Techniques such as ASLR can cause mapped addresses to vary between runs, so actual addresses are not necessarily fixed across every launch.

## 7. Intermediate Artifacts and How to Inspect Them

File extensions help identify file types, but they do not always guarantee the internal format. You should also check the toolchain and platform that produced the file.

| Artifact | Example Names | Meaning |
|---|---|---|
| Source code | `main.c`, `math_ops.cpp` | Content written by the programmer |
| Header | `math_ops.h` | Declarations brought into a translation unit via include |
| Preprocessed code | `main.i` | Output after expanding includes, macros, and preprocessor conditionals |
| Assembly code | `main.s` | Textual form close to machine instructions and assembler directives |
| Object file | `main.o`, `main.obj` | Machine code and metadata that may still contain unresolved references/relocations |
| Static library | `libmath_ops.a`, `math_ops.lib` | Collection of object code for the linker to select and include in the linked output |
| Shared library | `libmath_ops.so`, `math_ops.dll` | Code that can be loaded and shared at runtime; naming and mechanisms depend on the platform |
| Executable | `demo`, `demo.exe` | Linked output structured for the operating system to load |
| Debug information | DWARF inside file or `.pdb`, `.dSYM` | Maps machine code back to source files, lines, variables, and data types |
| Link map | `demo.map` | Information about section layout, symbols, and addresses after linking |

Some useful commands on Linux and Unix-like systems:

```bash
file demo                 # Identify file format and architecture
nm main.o                 # Inspect symbols in an object file
readelf -h -S -l demo     # Inspect ELF headers, sections, and program headers
objdump -d demo           # Disassemble machine code
ldd demo                  # Inspect dynamic libraries resolved by the system for demo
```

These commands are not cross-platform tools. `readelf` and `objdump` are typically used for ELF, while PE and Mach-O have their own inspection toolsets. You should not run `ldd` on an untrusted executable; when you only need to inspect metadata, use an appropriate format analysis tool.

## 8. End-to-End Example: Compiling a Two-Source-File Program

Suppose a program consists of the following three files:

`math_ops.h` declares the function:

```c
int add(int a, int b);
```

`math_ops.c` defines the function:

```c
#include "math_ops.h"

int add(int a, int b) {
    return a + b;
}
```

`main.c` calls the declared function:

```c
#include <stdio.h>
#include "math_ops.h"

int main(void) {
    int result = add(19, 23);
    printf("Result: %d\n", result);
    return 0;
}
```

You can observe each stage on `main.c` as follows:

```bash
# 1. Preprocess main.c and write output to main.i
gcc -E main.c -o main.i

# 2. Compile preprocessed code into assembly code
gcc -S main.i -o main.s

# 3. Assemble into an object file
gcc -c main.s -o main.o

# 4. Compile and assemble the other source unit
gcc -c math_ops.c -o math_ops.o

# 5. Link the two object files into a program
gcc main.o math_ops.o -o demo

# 6. Run the program
./demo
```

The output is `Result: 42`. In practice, steps 1 through 3 can be shortened to `gcc -c main.c -o main.o`; the driver automatically performs preprocessing, compilation, and assembly. We separate the commands here to clearly observe each artifact.

Before linking, you can use `nm` to inspect the relationship between the two object files:

```bash
nm main.o
nm math_ops.o
```

In `main.o`, the symbol `add` typically appears as undefined in that file (an external reference symbol). In `math_ops.o`, `add` is defined. The linker matches these two pieces of information, locates the code for `add`, and processes the associated relocations. If `math_ops.o` is omitted from the link command, a common error is `undefined reference to 'add'`.

You can ask the driver to retain intermediate files for inspection:

```bash
gcc -save-temps -c main.c -o main.o
```

Generated options and filenames may vary across versions or toolchains. Use `gcc -v` to view the subcommands invoked by the driver during a build.

### Trying Static Library Linking

You can package `math_ops.o` into a static library and then link `main.o` against that library:

```bash
ar rcs libmath_ops.a math_ops.o
gcc main.o -L. -lmath_ops -o demo_static
```

`-L.` adds the current directory to the library search path, and `-lmath_ops` instructs the linker to search for a library with base name `math_ops` according to platform conventions. On Linux, the linker typically searches for `libmath_ops.so` or `libmath_ops.a` depending on mode and available files. Placing `-lmath_ops` after `main.o` allows the linker to see the reference to `add` before scanning the archive.

## 9. Distinguishing Errors by Stage

Identifying the exact stage where an error occurs helps narrow down the root cause faster.

| Symptom | Typically Associated Stage | What to Check |
|---|---|---|
| `fatal error: ... file not found` | Preprocessing | Check header name, include directories, and `-I` options |
| `expected ';'` or type errors | Compilation | Check syntax, declarations, types, and name scopes in source code |
| `undefined reference to ...` | Linking | Check whether the object file defining the symbol is included or the library is specified properly |
| `multiple definition of ...` | Linking | Find duplicate definitions; check how definitions are placed in headers and translation units |
| `cannot find -l...` | Linking | Check library name, `-L` search paths, architecture, and library variants |
| `error while loading shared libraries` | Loading or runtime dynamic linking | Check shared libraries, search paths, and ABI versions |
| `Exec format error` or architecture mismatch | Loading | Check file format, CPU architecture, and execution environment |

Not every message points to a single cause. For instance, a function declaration that mismatches its definition might produce a warning at compile time and then lead to a link error. Reading the entire first diagnostic message is more helpful than looking only at the last error.

## 10. Toolchain Variations

The preprocessing → compilation → assembly → linking → loading pipeline clearly describes how many native C/C++ programs are built, but it is not a mandatory workflow for all languages.

- **Integrated assemblers:** Clang or other toolchains may integrate the assembler, producing object files without writing assembly code to disk. Intermediate artifacts can still exist in memory or as IR.
- **Intermediate code and virtual machines:** Java typically compiles source code into bytecode in `.class` files or `.jar` packages; the JVM loads bytecode, verifies it, and may JIT-compile parts of it into machine code at runtime. The .NET platform likewise has its own intermediate language and runtime.
- **Interpreted or JIT languages:** some environments parse and execute directly, compile parts at runtime, or combine multiple strategies. One should not assume there is always a `.o` file and a native executable.
- **Cross-compilation:** the build machine and target machine may have different architectures. The compiler, assembler, and linker must produce output for the target; a successful build does not prove the current host can load that output.
- **Incremental builds:** build systems track dependencies among source files, headers, libraries, and outputs. When a header changes, translation units depending on it may need recompilation; if only one source file changes, unrelated object files are typically reused and the linker re-runs to create the new output.

Output also depends on compiler version, build flags, libraries, target ABI, and environment. Two builds from the same source code can produce different files if those factors change. Therefore, when reproducing build errors, record the build command and relevant configuration rather than saving only the source code.

## 11. Connecting to CPU, Memory, and Operating System

The toolchain explains how a programming-language description becomes instructions that a CPU can execute. The compiler selects instructions according to the instruction set and ABI; the assembler encodes instructions; the linker combines code and completes references; the loader sets up memory mappings and process state. Each layer relies on the contract of the layer below, such as object formats, calling conventions, executable formats, and library loading interfaces.

Object files and executables also illustrate the relationship between storage and memory. Code and data are organized into sections/segments; at runtime, the operating system maps those regions into virtual address space. The CPU accesses virtual addresses through hardware and OS address translation mechanisms. With shared libraries, multiple processes can map the same read-only code pages while each process retains its own data state and address space according to system rules.

When debugging, ask yourself three questions: **has the code been compiled properly**, **have all symbols and libraries been linked**, and **can the operating system load the right format along with the program's dependencies**. These three questions correspond to the three boundaries that most commonly cause confusion between compilation, linking, and execution.
