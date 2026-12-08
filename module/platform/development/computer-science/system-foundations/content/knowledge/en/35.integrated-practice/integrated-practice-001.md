# Tracing a Program from Compilation and Linking to the Address Space

When running a C program, the CPU does not directly read the lines of source code that a programmer writes. Source code is preprocessed, compiled, and assembled into object files; the linker combines these files and libraries into an executable file; the operating system together with the dynamic loader sets up the program in the virtual address space of a process. Each stage produces a different form of data and leaves behind inspectable artifacts.

This integrated practice belongs to the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, connecting knowledge about machine instruction representation, CPU, memory, storage, networking, and operating systems. We will build a small C program on Linux, trace the artifacts from source code to the ELF file, and then observe the memory regions while the program is running. The goal is to be able to explain at which stage an address or an error appears and why.

## 1. Objectives and Model to Follow

After completing this practice, the learner can:

- Distinguish preprocessing, compilation, assembly, and linking through the inputs and outputs of each step.
- Read symbol tables and relocations to explain how object files reference one another.
- Distinguish sections in a file from segments that the operating system maps into memory.
- Trace how the kernel and dynamic linker load a program, load libraries, and initialize a process.
- Identify code, data, heap, stack, and library regions in the virtual address space.
- Use command-line tools to isolate build errors, linking errors, and program loading errors.

We use Linux with GCC, binutils, and the ELF format. The commands can be run on a real Linux machine or a Linux environment such as WSL. Section names, disassembly instructions, and ABI details may vary by architecture; examples of specific relocations should be understood according to the toolchain that produced the file.

```mermaid
flowchart TD
    A["C source code and headers"] --> B["Preprocessing"]
    B --> C["Compilation to assembly code"]
    C --> D["Assembly to object files"]
    D --> E["Linking object files and libraries"]
    E --> F["ELF executable"]
    F --> G["Kernel creates process image and maps segments"]
    G --> H["Dynamic linker loads libraries and resolves relocations"]
    H --> I["Runtime startup then calls main"]
    I --> J["CPU executes in virtual address space"]
```

This is the typical model for a dynamically linked native C program. Some toolchains integrate the assembler; statically linked programs do not need a dynamic linker to load shared libraries; programs using bytecode or JIT have a different execution chain.

## 2. Creating a Sample Program with Multiple Translation Units

The program has three files. `math_ops.h` declares the `add` function; `math_ops.c` defines the function; `main.c` calls that function and prints the addresses of several objects located in different memory regions.

**File `math_ops.h`:**

```c
#ifndef MATH_OPS_H
#define MATH_OPS_H

int add(int left, int right);

#endif
```

**File `math_ops.c`:**

```c
#include "math_ops.h"

int add(int left, int right) {
    return left + right;
}
```

**File `main.c`:**

```c
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "math_ops.h"

int global_initialized = 42;
int global_zero;
static const char label[] = "address-space-demo";

int main(void) {
    int local = 7;
    int *heap_value = malloc(sizeof *heap_value);

    if (heap_value == NULL) {
        perror("malloc");
        return 1;
    }

    *heap_value = 35;

    printf("PID=%ld\n", (long)getpid());
    printf("label=%s\n", label);
    printf("result=%d\n", add(global_initialized, *heap_value));
    printf("&global_initialized=%p\n", (void *)&global_initialized);
    printf("&global_zero=%p\n", (void *)&global_zero);
    printf("&local=%p\n", (void *)&local);
    printf("heap_value=%p\n", (void *)heap_value);
    fflush(stdout);

    puts("Press Enter to exit...");
    (void)getchar();

    free(heap_value);
    return 0;
}
```

The two global variables help observe initialized data and zero-initialized data. `label` is a read-only character array. `local` is an automatic variable inside the function; `heap_value` is a local pointer, while the memory region it points to is allocated using `malloc`. The program prints its PID and waits for Enter so we have time to inspect the memory map from a second terminal.

The printed addresses are virtual addresses within the current process. Do not expect them to be identical across runs: ASLR, PIE, libraries, the allocator, and the environment can cause the layout to change.

## 3. Tracing Preprocessing, Compilation, and Assembly

Run the following commands in the directory containing the three source files. You can use a separate build directory to keep source code and build artifacts separated.

```bash
mkdir -p build-trace
cp main.c math_ops.c math_ops.h build-trace/
cd build-trace
```

The following commands assume the three source files have been copied into `build-trace`; if you want to work directly in the directory containing the source code, skip all three directory preparation commands and run the build commands there.

### Step 1: preprocessing

```bash
gcc -E main.c -o main.i
```

`-E` tells GCC to run only the preprocessor. The `main.i` file is still C code, but header contents have been expanded, macros have been substituted, and preprocessing branches have been selected. The source location line directives inserted by GCC preserve mapping information back to the original source file and line numbers for subsequent stages.

You can search for the `add` call and the declaration from the header in the preprocessed file:

```bash
grep -n "int add" main.i
grep -n "global_initialized" main.i
```

Headers do not become a separate object file. Each `.c` file is preprocessed into an independent translation unit; therefore `main.c` and `math_ops.c` usually produce two separate object files.

### Step 2: compilation to assembly code

```bash
gcc -S -O0 -g main.i -o main.s
```

`-S` tells the compiler to stop after generating assembly code. `-O0` disables most optimizations to make the example easy to follow; `-g` requests debugging information. Open `main.s` to view labels, mnemonics, and assembler directives. Register names and instructions depend on the CPU architecture.

The compiler performs syntax parsing, semantic checking, converts the program through intermediate representations, optimizes according to options, and generates code for the target. For architectures with different ABIs, parameter passing, register saving, and data layout may differ.

### Step 3: assembly into object files

```bash
gcc -c -O0 -g main.s -o main.o
gcc -c -O0 -g math_ops.c -o math_ops.o
```

The first command assembles `main.s`; the second lets GCC perform preprocessing, compilation, and assembly on `math_ops.c` and stop before linking. The `-c` option means create an object file without creating the final executable.

An object file typically contains machine code and data in sections such as `.text`, `.rodata`, `.data`, `.bss`; a symbol table; relocation entries; and possibly debugging information. References to functions or variables in other files may still be unresolved.

In practice, the three steps above for each source file can be shortened to a single command:

```bash
gcc -O0 -g -c main.c -o main.o
gcc -O0 -g -c math_ops.c -o math_ops.o
```

The GCC driver automatically invokes the necessary stages. To see the subcommands it executes, use `-v` or `-###`.

## 4. Observing Symbols and Relocations Before Linking

The linker needs to know which symbols an object file defines and which symbols it references. `nm` and `readelf` help inspect this information.

```bash
nm -C main.o
nm -C math_ops.o
nm -u main.o
readelf -s main.o
readelf -r main.o
```

In `main.o`, `add` usually appears as an undefined symbol in this file, typically marked `U` (undefined) by `nm`. In `math_ops.o`, `add` is a symbol defined in the code region, usually marked with type `T`. Symbols such as `printf`, `malloc`, `free`, or `getpid` may also appear as undefined in `main.o`; they will be provided by the corresponding runtime library.

A relocation entry marks a location in code or data where the address cannot yet be filled in accurately when creating the object file alone. When the linker lays out the input sections, it resolves symbols and computes the values to write into the relocation sites. The relocation type name, such as `R_X86_64_PLT32` on some x86-64 builds, depends on the architecture, ABI, compiler, and linker; a specific name should not be treated as a universal rule across all machines.

You can view machine code alongside relocations with:

```bash
objdump -dr main.o
```

Here, `-d` disassembles the code and `-r` displays related relocations. If you see a function call with a relocation attached to `add`, that is evidence that the target address will be resolved during the linking stage.

## 5. Linking into an Executable File

Combine the two object files:

```bash
gcc -O0 -g main.o math_ops.o -Wl,-Map=demo.map -o demo
```

GCC invokes the linker along with the appropriate startup files and runtime libraries. `-Wl,-Map=demo.map` passes an option to the linker to generate a link map; `demo.map` lets you observe how input sections are merged and laid out.

The linker performs the following main tasks:

1. Collects the specified object files and libraries.
2. Resolves symbol references, such as matching the call to `add` in `main.o` with its definition in `math_ops.o`.
3. Merges corresponding sections, lays them out in the output file, and processes relocations.
4. Builds the executable structure according to the target format, including headers, program headers, and library dependency information if dynamically linked.

With the command above, `demo` is typically a dynamically linked ELF executable. On many modern Linux distributions, GCC creates PIE by default; therefore the ELF header may record type `DYN` even though the file is a PIE executable program. Use `file` together with `readelf -h` to identify it rather than inferring from a single field alone.

### Static Linking and Dynamic Linking

When statically linking, the linker includes the required code from static libraries directly into the output artifact. When dynamically linking, the executable records the required shared libraries; the dynamic loader finds and maps them when the program runs.

You can create a shared library from `math_ops.c`:

```bash
gcc -fPIC -shared math_ops.c -o libmath_ops.so
gcc -O0 -g main.c -L. -lmath_ops -Wl,-rpath,'$ORIGIN' -o demo_shared
```

`-fPIC` generates position-independent code suitable for a shared object; `-shared` creates a shared library. `-L.` adds the current directory to the library search path at link time; `-lmath_ops` selects the library with base name `math_ops`. `-rpath,'$ORIGIN'` embeds a runtime search path relative to the directory containing the executable so the loader can find `libmath_ops.so` in the same directory. Single quotes keep `$ORIGIN` intact so the dynamic linker interprets it at runtime in Bash-style shells.

Check dependencies:

```bash
readelf -d demo_shared
ldd ./demo_shared
```

In the dynamic section, `DT_NEEDED` lists the required libraries. `ldd` displays the libraries that the current environment resolves. Only use `ldd` on programs you built yourself or from trusted sources; when analyzing unfamiliar files, prefer reading metadata with `readelf`.

You can try static linking if the toolchain has the necessary static libraries installed:

```bash
gcc -static -O0 -g main.c math_ops.c -o demo_static
```

This command may fail if the system lacks static library packages. A statically linked executable generally does not need a dynamic linker to load shared libraries, but it still depends on the kernel, architecture, and required system resources.

## 6. Reading ELF Structure: Sections and Segments

After linking, inspect the file format and structure:

```bash
file demo
readelf -h demo
readelf -S demo
readelf -l demo
readelf -d demo
size -A demo
```

These commands provide different layers of information:

| Tool/flag | Information to look for |
|---|---|
| `file` | Format, architecture, executable or shared object, and whether it is PIE |
| `readelf -h` | ELF class, endianness, machine, file type, and entry point |
| `readelf -S` | Sections such as `.text`, `.rodata`, `.data`, `.bss`, `.symtab`, and `.debug_*` |
| `readelf -l` | Program headers and segments relevant to the loader |
| `readelf -d` | Dynamic section, `NEEDED` libraries, RPATH/RUNPATH if present |
| `size -A` | Section sizes as presented by the tool |

**Sections and segments serve two different purposes.** Sections organize content for the linker, symbols, and development tools. Segments describe the regions that the operating system needs to map when loading. A `PT_LOAD` segment can contain multiple sections; not every section is mapped at runtime—for instance, some symbol or debug sections may not be needed for execution.

Common sections:

- `.text`: machine instructions of the program.
- `.rodata`: read-only data such as constant strings.
- `.data`: global or static variables initialized with non-zero values.
- `.bss`: region for global or static variables not explicitly initialized or initialized to 0. In ELF, this section is usually `SHT_NOBITS`, so there is no need to store all zero bytes in the file.
- `.symtab`, `.strtab`: symbol table and symbol name strings, usually used for linking and analysis; can be removed when stripped.
- `.debug_*`: debugging information when built with `-g` and not yet stripped.

Notable program headers:

- `PT_LOAD`: region to map into the address space. Permissions `R`, `W`, `E` describe read, write, and execute permissions.
- `PT_INTERP`: name of the ELF interpreter, usually the dynamic linker on dynamically linked systems.
- `PT_DYNAMIC`: information for the dynamic linker to process dependencies, symbols, and dynamic relocations.
- `PT_GNU_STACK`: stack attributes, commonly used to indicate whether the stack is permitted to be executable.
- `PT_GNU_RELRO`: region that can be made read-only after completing certain relocations.

For `PT_LOAD`, compare `FileSiz` and `MemSiz` in `readelf -l`. If `MemSiz` is larger than `FileSiz`, the difference is set up as additional memory, typically serving `.bss`, and initialized to 0. Thus, the program gets a zero-initialized data region without storing a mass of zero bytes in the executable.

## 7. From `execve` to `main`

When the user types `./demo`, the shell typically creates a child process (for example via `fork` or an equivalent mechanism), and then the child process calls `execve`. `execve` replaces the current program image with the new program; the child process's PID is preserved across this operation. The kernel checks the executable, format, and architecture, and then sets up the new process image.

For a dynamically linked ELF, the general flow is as follows:

1. The kernel reads the ELF header and program headers to determine the entry point, `PT_LOAD` segments, and `PT_INTERP`.
2. The kernel maps the executable's segments into the virtual address space with appropriate permissions. File mapping typically uses demand paging: a page may only be read from the file when the CPU accesses it for the first time and triggers a page fault.
3. If `PT_INTERP` is present, the kernel maps the specified dynamic linker and transfers initial control to the dynamic linker's entry point.
4. The dynamic linker loads the required shared libraries, resolves symbols and dynamic relocations, and performs necessary runtime initialization steps.
5. C runtime startup code (typically going through `_start`) prepares the environment, calls appropriate initialization functions, and finally calls `main`.

Therefore, `main` is usually not the entry point that the kernel reads directly from the ELF header. The entry point field in a C program's ELF typically points to runtime startup code. For a statically linked executable, there is no need to load a dynamic linker via `PT_INTERP`, but runtime startup code still performs the necessary steps before calling `main`.

### Mapping a file does not mean reading the entire file into RAM

The kernel sets up virtual address regions backed by the file's segments. When the process accesses a page not yet in RAM, the page fault mechanism may cause the kernel to read the corresponding page from the file or allocate a new page. Multiple processes can map read-only code pages of a shared library and share physical pages; each process still maintains its own virtual address space and private data through memory protection mechanisms.

Virtual addresses are translated by the CPU through paging and page tables managed by the kernel. A pointer in a program is a process virtual address; it is not a physical address and cannot be used directly to infer the data's location in RAM.

## 8. Observing the Address Space While the Program Is Running

Run the program:

```bash
./demo
```

The program prints its PID, computation result, and object addresses, then waits for Enter. While the program is waiting, open a second terminal and replace `<PID>` with the printed PID number:

```bash
cat /proc/<PID>/maps
grep -E 'demo|libc|ld-linux|heap|stack|vdso|vvar' /proc/<PID>/maps
pmap -x <PID>
```

`/proc/<PID>/maps` describes the process's virtual address regions. Each line typically includes the address range, access permissions, file offset, device, inode, and file path or region label.

| Indicator in the map | Typical role |
|---|---|
| Path to `demo` with `r-xp` permissions | Segment containing readable and executable code |
| Path to `demo` with `r--p` permissions | Read-only segment, may contain constant data or metadata requiring mapping |
| Path to `demo` with `rw-p` permissions | Writable data segment, containing initialized data and `.bss`-related region |
| `[heap]` | Traditional heap region managed via `brk` on Linux |
| `[stack]` | Main stack of the initial thread |
| Paths to `libc.so`, `ld-linux`, and other `.so` files | Mapped shared libraries |
| `[vdso]`, `[vvar]` | Special regions provided by the kernel to support certain operations between user space and kernel |

Compare the addresses printed by the program:

- `&global_initialized` and `&global_zero` typically reside in the writable data region of the executable.
- `label` resides in the read-only data region; it can be observed in the `.rodata` section and corresponding segment.
- `&local` is the address of a local variable, typically located on the stack of the running thread.
- `heap_value` is the address of the region allocated by `malloc`; for small allocations this region is usually in the heap, though the allocator may use separate `mmap` mappings, so not every allocation appears under the `[heap]` line.

Permissions `r`, `w`, `x` correspond to read, write, and execute; the `p` suffix indicates a private mapping. Specific address ranges and locations vary by architecture, kernel, loader, libraries, and ASLR. Therefore, use the map of the specific running process being observed to draw conclusions.

Press Enter in the first terminal for the program to exit. Once the process has exited, `/proc/<PID>/maps` no longer exists.

### Observing with GDB

If GDB is installed, you can stop at `main` and inspect addresses along with memory mappings:

```bash
gdb ./demo
```

Inside GDB:

```gdb
start
next
next
next
next
info proc mappings
p &global_initialized
p &global_zero
p &local
p heap_value
x/12i $pc
continue
```

`start` stops at the beginning of `main`; the four `next` commands in the example step through variable declaration, heap allocation, pointer check, and value assignment. The `p` commands print addresses or variable values. `info proc mappings` displays mappings on Linux systems; `x/12i $pc` inspects machine instructions starting at the program counter. Variable information depends on building with `-g` and the optimization level.

## 9. ASLR and PIE: Why Do Addresses Change?

ASLR (Address Space Layout Randomization) randomizes the placement of several regions in the address space across runs, making it harder to predict addresses when exploiting memory bugs. PIE (Position Independent Executable) allows an executable to be mapped at a variable base address.

Run the program several times and compare the addresses. On modern Linux, if the executable is PIE, the base address of the program's segments usually changes under ASLR. Addresses of shared libraries, the stack, and other mapped regions also usually change. Values observed in one run are meaningful only within that process's address space.

Check PIE and ELF type:

```bash
file demo
readelf -h demo
```

You can create a non-PIE build for comparison on GCC/Linux:

```bash
gcc -O0 -g -fno-pie -no-pie main.c math_ops.c -o demo_nonpie
```

In a non-PIE executable, the addresses of the executable's own code and data usually have a more fixed layout; the stack, heap, and shared libraries may still be subject to ASLR. Do not use non-PIE results to infer that addresses are always fixed on all systems.

## 10. Using Artifacts to Distinguish Errors at Each Stage

A program can fail before the executable is created, when the linker creates the executable, or after the operating system begins loading it. Classifying the stage accurately helps choose the right inspection tool.

| Symptom | Stage | How to isolate |
|---|---|---|
| `fatal error: math_ops.h: No such file or directory` | Preprocessing | Check header path and `-I` options |
| `expected ';'` or type error | Compilation | Check syntax, declarations, types, and name scope |
| `undefined reference to 'add'` | Linking | Check whether `math_ops.o` or the library defining `add` is included in the link command |
| `multiple definition of ...` | Linking | Find duplicate definitions across translation units |
| `cannot find -lmath_ops` | Linking | Check library name, `-L` directories, and library architecture |
| `error while loading shared libraries` | Dynamic loading at runtime | Check `DT_NEEDED`, RUNPATH/RPATH, and libraries available in the environment |
| `Exec format error` or wrong architecture | Loading | Check ELF machine, file format, and system architecture |
| `Segmentation fault` after program starts | Execution | Use GDB, core dump, and mapping info to locate invalid memory access |

You can reproduce a linking error by omitting `math_ops.o`:

```bash
gcc -O0 -g main.o -o demo_missing_symbol
```

The command typically fails with `undefined reference to 'add'`, because `main.o` references the symbol without a corresponding definition among the link inputs. This is a linker error; the kernel does not yet have a valid executable to load.

For dynamic library errors, the executable may have been built successfully yet fail to launch if the dynamic linker cannot find a required library. Inspect dependencies and search paths with `readelf -d`, `ldd` on trusted executables, and environment variables or system loader configuration.

## 11. Extension Exercises

Make the following changes and record before/after observations:

1. Change `global_initialized` from `42` to `0`. Rebuild and compare the variable's section or symbol. The compiler/linker may place zero-initialized variables into `.bss` depending on rules and code generation.
2. Add a large uninitialized global array. Compare the file size using `ls -l demo` and memory region sizes via `size -A` or program headers. `.bss` typically increases `MemSiz` without a corresponding increase in content bytes stored in the file.
3. Create `libmath_ops.so`, link `demo_shared`, and compare `readelf -d` and `/proc/<PID>/maps` between the executable linked directly with `math_ops.o` and the executable using the shared library.
4. Run the program multiple times and record the address of `main` in GDB or the executable's mappings. Explain the roles of PIE and ASLR.
5. Build with `-O2` instead of `-O0`. Compare the assembly code and variable visibility in GDB. Explain why optimization can eliminate variables or change their storage locations.
6. Run `readelf -l demo` and `readelf -S demo`, then identify which sections belong to which `PT_LOAD` segments. Explain why the linker cares about sections while the loader cares about segments.

These exercises only require modifying files in your working directory. Reuse the same build commands to ensure results remain comparable.

## 12. Practice Completion Checklist

The learner has traced the program successfully when able to explain the following points independently:

- [ ] How does `main.i` differ from the original source code after preprocessing?
- [ ] How does `main.s` reflect instruction selection and calling conventions?
- [ ] Why does `main.o` reference `add` without containing that function's definition itself?
- [ ] How does the linker use the symbol table and relocations to produce `demo`?
- [ ] How do the `.text`, `.rodata`, `.data`, `.bss` sections differ from `PT_LOAD` segments?
- [ ] What does `PT_INTERP` indicate about the dynamic loader?
- [ ] Why does the kernel usually transfer control to `_start` instead of `main`?
- [ ] Where do addresses of global variables, local variables, and `malloc` regions appear in the memory map?
- [ ] How do ASLR and PIE change addresses across runs?
- [ ] Which tools distinguish preprocessing, compilation, linking, loading, and execution errors?

## 13. Connecting to Computer Systems Foundations

Practice shows that a program passes through multiple layers of abstraction. The compiler transforms language constructs into instructions according to the CPU instruction set; the assembler encodes instructions and generates metadata; the linker resolves symbols and relocations; the ELF format describes how the program is organized; the kernel and dynamic linker establish the address space; and the MMU and page tables enable the CPU to access virtual memory with proper permissions.

`.i`, `.s`, `.o`, executable, and shared library files are artifacts on storage. When running, they are mapped into regions in the virtual address space; physical pages can be loaded on demand and shared when appropriate. Consequently, build errors, dependency errors, loading errors, and memory access errors are issues at different stages of the same program lifecycle.

When encountering an incident, trace three checkpoints: **which artifact was produced last**, **what the kernel and loader mapped**, and **which address region the CPU was executing in when the error occurred**. Evidence from object files, ELF headers, program headers, dynamic sections, and `/proc/<PID>/maps` turns guesswork into a verifiable diagnostic process.
