# Static Linking, Dynamic Linking, and Shared Libraries

## 1. Why Do Programs Need to Link Libraries?

A program rarely implements every piece of functionality from scratch. When it needs to read files, process strings, encrypt data, or communicate over a network, the program can call functions already provided by libraries. Libraries promote code reuse, reduce development effort, and establish common interfaces between software components.

Source code calling a library function is not enough to produce a runnable program. The compiler can translate each source file into an object file, yet function calls and global variables still need to be connected to their corresponding definitions. The process of combining object files and libraries to create a program or another library is called **linking**.

There are two common approaches:

- **Static linking:** required code from the library is placed into the output executable or library during linking.
- **Dynamic linking:** the program keeps references to shared libraries; the loader and dynamic linker locate, map, and connect those libraries when the program is loaded or at runtime.

A shared library is a way of distributing code that multiple programs can use. Dynamic linking typically uses shared libraries, though the two terms are not strictly synonymous: "dynamic linking" describes how dependencies are resolved at load/runtime, whereas "shared library" describes a library format shareable across programs.

## 2. From Source Code to Executable

### 2.1. Compilation and Linking Steps

A typical native build pipeline includes:

1. **Preprocessing:** handles directives such as includes, macros, and conditional compilation.
2. **Compilation:** translates source code into machine code or an intermediate form, typically producing assembly or object files.
3. **Assembling:** converts assembly into object files containing machine code, data, a symbol table, and relocation information.
4. **Linking:** combines object files and libraries, resolves symbols, and applies relocations to produce an executable or library.
5. **Loading:** the operating system creates a process, maps required segments into the address space, and transfers control to the program entry point.

Diagram:

    Source A         Source B
        |                |
        v                v
    Compiler         Compiler
        |                |
        v                v
    A.o / A.obj      B.o / B.obj
        \                /
         \              /
          v            v
            Linker + Libraries
                    |
                    v
              Executable
                    |
                    v
             Loader / OS
                    |
                    v
               Process

An object file typically contains sections such as machine instructions, initialized data, uninitialized data, a symbol table, and relocation information. The linker uses this information to determine final addresses for functions and variables.

### 2.2. Symbols and Symbol Resolution

A **symbol** is a name the compiler and linker use to represent a function, variable, or linkable object. For example, one source file may call `calculate_total()`, while the function definition resides in another object file.

During linking, the linker performs **symbol resolution**:

- Finding definitions for referenced symbols.
- Identifying which symbols are exported so other components can use them.
- Checking for unresolved references.
- Handling cases with multiple definitions or conflicts according to format and language rules.

If a symbol is called without a matching definition in the provided object files or libraries, the linker typically reports an unresolved/undefined reference error. If there are conflicting definitions, the linker may report a multiple definition error or apply platform-specific rules.

### 2.3. Relocation

An object file does not yet know the exact final addresses of every code and data block in the program. A function call instruction may need the target function's address; an instruction accessing a global variable needs the data address. **Relocation** is the process of adjusting reference sites once the linker or loader knows the appropriate addresses.

With static linking, the linker typically applies many relocations before producing the executable. With shared libraries, some relocations may be processed at load time or runtime, depending on file format and linking mechanism.

Common binary formats include ELF on many Unix-like systems, PE/COFF on Windows, and Mach-O on macOS. Specific structures differ, but all need metadata for the linker and loader to connect code with data, symbols, and libraries.

## 3. Static Linking

### 3.1. How It Works

With static linking, the linker extracts needed code and data from object files or static libraries and places them into the output. On Unix-like systems, static libraries commonly use the `.a` extension; on Windows, `.lib` is commonly used for static libraries, though `.lib` can also be an import library used with a DLL.

A static library is typically a collection of object files packaged in an archive. The linker locates needed symbols and pulls in appropriate object members to satisfy references. Depending on the linker and build options, unused object members or sections may be discarded; one should not assume every byte in an archive is included in the executable.

Example with GCC:

```sh
gcc -c main.c -o main.o
gcc -c math_utils.c -o math_utils.o
ar rcs libmath_utils.a math_utils.o
gcc main.o -L. -lmath_utils -o app
```

The final command tells the linker to look for `libmath_utils.a` in the current directory. If the static library is chosen, needed object members are combined into `app`.

Command-line library order can matter with traditional linkers: a library usually needs to appear after the object files or libraries that reference its symbols. Modern linkers may offer group options or other mechanisms, but understanding dependency order remains essential when troubleshooting undefined reference errors.

### 3.2. Characteristics of Statically Linked Executables

After successful static linking, required library code typically resides inside the executable itself. At runtime, the program does not need to find that original static library file to resolve the statically linked symbols.

This simplifies deployment with respect to library dependencies, though it does not mean the executable is completely independent of its environment. The program may still depend on the kernel, system calls, devices, configuration, external data, certificates, plugins, or other dynamic components.

### 3.3. Advantages

- **More predictable deployment:** linked library code lives inside the executable, reducing reliance on the target machine having the exact library version installed.
- **Fewer missing-library errors at runtime:** statically linked symbols do not require the loader to search for the corresponding library.
- **Build-time version control:** the library code version is selected when building the executable.
- **Suitable for minimal environments:** some CLI tools, recovery utilities, or embedded software seek to minimize runtime dependencies.
- **Potentially simpler call paths:** dynamic symbol lookup is not needed for statically linked functions, though compilers/linkers can optimize both styles.

### 3.4. Disadvantages

- **Larger executables:** required library code is embedded into each executable. If multiple programs use the same library, code may be duplicated across files.
- **Library updates require rebuilding:** when a library receives security patches or bug fixes, statically linked executables generally must be relinked and redeployed to receive the new code.
- **Higher storage usage and potential memory pressure:** separate programs may carry separate copies of library code; the operating system cannot always share them as effectively as the code pages of a single shared library.
- **Harder independent updates:** operators cannot simply swap a single shared library to update all compatible programs.
- **Potential licensing or build configuration issues:** distributing library code inside executables must comply with the library's license and technical requirements.

Static linking does not inherently make files huge or slow. Linkers can strip unused sections, compilers can perform interprocedural optimizations in certain configurations, and actual overhead depends on library size and implementation.

## 4. Dynamic Linking

### 4.1. How It Works

With dynamic linking, the executable stores metadata about required libraries and the symbols the program uses. When the program starts, the loader or dynamic linker finds the libraries, maps them into the address space, and resolves necessary references.

On Linux, shared libraries commonly use `.so`; on macOS, `.dylib` or frameworks; on Windows, `.dll`. Naming and search mechanisms vary by operating system.

For example, a program can be linked against a shared library:

```sh
gcc main.o -L. -lmath_utils -Wl,-rpath,'$ORIGIN' -o app
```

If the linker selects the shared library `libmath_utils.so`, the executable records the corresponding dependency metadata. Depending on configuration, the `rpath` in the example helps the loader find the library in the directory next to the executable on ELF systems supporting `$ORIGIN`.

### 4.2. Role of the Loader and Dynamic Linker

When the operating system creates a process, the loader and dynamic linker coordinate to:

1. Read the executable format and identify segments to map.
2. Locate dependent libraries according to platform rules.
3. Map the executable and shared libraries into the address space.
4. Perform required relocations.
5. Resolve dynamic symbols and set up tables/thunks for calls.
6. Run library initialization routines according to runtime rules.
7. Transfer control to the program entry point.

Not all platforms execute all steps in the exact same order or in the exact same component. On some systems, the kernel loader and a user-space dynamic linker split responsibilities.

### 4.3. Load-Time Linking vs. Runtime Loading

Two scenarios should be distinguished:

- **Load-time dynamic linking:** the program declares library dependencies; those libraries are located and linked when the executable starts.
- **Runtime/dynamic loading:** the program explicitly requests loading a library or module on demand, such as a plugin.

On POSIX, APIs such as `dlopen()`, `dlsym()`, and `dlclose()` load libraries, locate symbols, and decrement handle references. On Windows, APIs such as `LoadLibrary()`, `GetProcAddress()`, and `FreeLibrary()` serve similar purposes.

Runtime loading lets applications load plugins only when a feature is used, but requires handling missing files, version mismatches, missing symbols, or incompatible modules.

### 4.4. Lazy Binding and Eager Binding

Some platforms support **lazy binding**: deferring resolution of certain function symbols until the first time the function is called. This mechanism can reduce startup work if many library functions are never invoked.

**Eager binding** resolves required symbols earlier, typically during loading. This can increase startup time, yet detects dependency errors sooner and avoids lookup overhead on the first call.

Exact behavior and control flags depend on OS, binary format, linker, and loader. Lazy binding is not always enabled and does not apply uniformly to every relocation type.

## 5. Shared Libraries

### 5.1. Sharing Code Across Multiple Processes

A shared library is a compiled code module that can be loaded and used by multiple processes. Each process has its own address space, yet the operating system can map the same read-only code pages of the library into multiple processes.

For example, if multiple applications use the standard C library, the operating system can keep the library's code pages in RAM and map them into many processes. This avoids keeping a separate physical copy of the code for each process in many cases.

One should not assume all data in a library is shared. Writable data regions typically maintain per-process state or use copy-on-write. Code can be physically shared while modified global data remains isolated per process semantics.

### 5.2. Position-Independent Code (PIC)

Shared libraries are typically built as **position-independent code (PIC)** or an equivalent mechanism so they can be mapped at different addresses without directly modifying every code instruction.

On ELF, PIC may use the Global Offset Table (GOT) and Procedure Linkage Table (PLT) to access data or call functions via reference entries adjusted at load time or runtime. Specific structures depend on CPU architecture and build tools.

PIC supports Address Space Layout Randomization (ASLR), because a library can be placed at different addresses across runs and still operate correctly under relocation rules.

### 5.3. Benefits

- **Memory savings:** shared code pages can be mapped by multiple processes.
- **Smaller executables:** programs store references to libraries rather than containing full library code.
- **Independent updates:** compatible library versions can be swapped without rebuilding every program, within ABI limits.
- **Reuse and modularity:** multiple applications can use the same implementation.
- **Plugin support:** applications can load modules on demand.

### 5.4. Drawbacks

- **Runtime dependencies:** if a library is missing or the loader picks the wrong version, the program may fail to start.
- **ABI compatibility:** a library changing its binary interface can break existing applications.
- **Startup and symbol resolution overhead:** the loader must locate, map, and link libraries.
- **Risk of loading the wrong library:** unsafe search path configuration can cause an application to load untrusted code.
- **Complex version management:** multiple applications may require different versions or ABIs.

## 6. Comparing Static Linking and Dynamic Linking

| Criterion | Static Linking | Dynamic Linking |
|---|---|---|
| Time of library connection | Primarily at build/link time | At load time or runtime |
| Library code in executable | Needed portions are typically embedded | Usually only references and dependency metadata |
| Runtime dependencies | Fewer dependencies on the linked shared libraries | Needs compatible libraries locatable by the loader |
| Executable size | Usually larger | Usually smaller |
| Sharing code pages across processes | Less favorable with code copies inside each executable | Can share read-only code pages |
| Library updates | Typically requires relinking and redeploying the executable | Libraries can be updated independently if ABI-compatible |
| Deployment complexity | Easier to bundle library code | Must manage search paths, versions, and dependencies |
| Runtime plugins | Not a natural mechanism | Supports dynamic module loading |
| Compatibility risk | Version is baked into the build, though other dependencies remain | Can encounter missing symbol or ABI incompatibility errors |

One should not judge total memory usage from file size alone. A dynamically linked application may require mapping many libraries; a static application may contain more code, yet not every page is read into RAM immediately. Measure under actual workloads and account for how the loader and OS manage memory.

## 7. Symbols, ABI, and Version Compatibility

### 7.1. API and ABI

**API (Application Programming Interface)** is the source-level interface: function names, parameters, data types, and usage rules visible to programmers.

**ABI (Application Binary Interface)** is the binary-level interface: calling conventions, parameter passing, return conventions, type layouts, symbol names, linking rules, and binary compatibility details.

Two library versions can keep a similar API while breaking ABI if they alter struct layouts, calling conventions, or exported symbols. Conversely, a library can alter internal implementation details while preserving ABI compatibility.

### 7.2. Symbol Versioning

Some systems support attaching versions to symbols so an executable requests the exact binary interface version it was built against. On ELF, symbol versioning can allow multiple versions of a symbol to coexist inside one shared library, depending on tooling and release practices.

If a library drops a symbol needed by an application, the loader or dynamic linker may report an error at startup or during symbol resolution. If the symbol exists but its ABI changed incompatibly, the program may crash at runtime or misbehave.

### 7.3. Semantic Compatibility

Even when the ABI does not change, semantic changes can still cause applications to behave differently. For example, a function retains the same signature while changing timeout handling, result ordering, or error policy. Binary compatibility therefore does not replace behavioral testing and vendor compatibility commitments.

### 7.4. Semantic Versioning Does Not Automatically Guarantee ABI

A library may use `MAJOR.MINOR.PATCH` versioning, yet version-bumping rules are meaningful only if the project enforces a clear policy. One cannot infer that every minor update preserves ABI unless the provider commits to it.

## 8. Runtime Library Lookup and Dependency Errors

### 8.1. Runtime Search Paths

The loader must find the shared libraries requested by an executable. Platforms have their own search rules:

- On Linux/ELF, library lookup can involve `RPATH`/`RUNPATH`, environment variables such as `LD_LIBRARY_PATH`, the loader cache, and system directories.
- On Windows, DLL search order considers locations such as the application directory, system directories, and configured paths; exact order depends on APIs and security modes.
- On macOS, install names, rpath, and `dyld` search mechanisms govern how dylibs/frameworks are located.

One should not assume library search paths follow the same ordering across platforms.

### 8.2. Common Errors

- **Library not found:** the loader cannot locate a requested library.
- **Undefined symbol:** the library is found, but lacks a symbol required by the executable or another library.
- **Wrong architecture:** binary or library does not match the running CPU architecture or format.
- **ABI mismatch:** the symbol may exist, but binary conventions are incompatible.
- **Dependency conflict:** two components require incompatible versions or symbols.
- **Unsafe search path:** the program loads a library from a location controllable by an attacker.

Diagnostic tools include `ldd` on Linux to show ELF execution dependencies; `otool -L` on macOS to list linked libraries; and `dumpbin /DEPENDENTS` on Windows to display DLL dependencies. Use platform-appropriate tools and exercise caution before running analysis tools on untrusted binaries.

### 8.3. Dependency Hell

**Dependency hell** occurs when applications or libraries have conflicting dependency requirements, making them difficult to install or upgrade together. For example, application A needs an older ABI of library X, while application B needs a newer incompatible version.

Ways to mitigate the problem include:

- Managing versions and ABIs with clear policies.
- Packaging libraries alongside the application in a private directory when appropriate.
- Using package managers or containers to isolate environments.
- Naming libraries by ABI version when the platform supports it.
- Testing upgrades and backward compatibility.
- Avoiding uncontrolled replacement of system libraries with custom builds.

## 9. Practical Example in C

Suppose we have a simple library:

```c
/* math_utils.h */
#ifndef MATH_UTILS_H
#define MATH_UTILS_H

int add(int a, int b);

#endif
```

```c
/* math_utils.c */
#include "math_utils.h"

int add(int a, int b) {
    return a + b;
}
```

An application using the library:

```c
/* main.c */
#include <stdio.h>
#include "math_utils.h"

int main(void) {
    printf("%d\n", add(20, 22));
    return 0;
}
```

### 9.1. Creating a Static Library

On Linux with GCC:

```sh
gcc -c math_utils.c -o math_utils.o
ar rcs libmath_utils.a math_utils.o
gcc main.c -L. -lmath_utils -o app_static
./app_static
```

The linker extracts the needed object member from `libmath_utils.a` and embeds the `add` function's code into the executable. Once built, `app_static` can be deployed without needing the original archive file to resolve this function at runtime.

### 9.2. Creating a Shared Library

```sh
gcc -fPIC -c math_utils.c -o math_utils.o
gcc -shared -o libmath_utils.so math_utils.o
gcc main.c -L. -lmath_utils -Wl,-rpath,'$ORIGIN' -o app_dynamic
./app_dynamic
```

The `-fPIC` option generates code suitable for inclusion in a shared library on supported platforms. `-shared` creates a shared library. The `rpath` in the example helps the loader find the library in the same directory as the executable on ELF systems supporting that syntax.

Without appropriate library lookup configuration, the program may link successfully yet fail to run because the loader cannot find `libmath_utils.so`. This is an important distinction: the linker locates libraries at build time; the loader locates dependencies at runtime.

### 9.3. Loading Plugins at Runtime

An application might not link directly against plugins. When the user enables a feature, the application calls `dlopen()` to load the module, then uses `dlsym()` to locate an entry point function. This suits plugin architectures, but requires a stable ABI contract, symbol verification, module lifecycle management, and load error handling.

## 10. Library Security and Reliability

Libraries loaded into a process typically run with that process's privileges. If the loader picks up the wrong library or an application loads an untrusted plugin, malicious code can execute in the application's context.

Key principles:

- Use trusted paths and search paths; avoid directories writable by untrusted users in library search paths of privileged applications.
- Keep libraries updated and track dependency vulnerabilities.
- Verify signatures, package provenance, and artifact integrity during deployment.
- Restrict process privileges; avoid running applications with elevated privileges unnecessarily.
- Avoid arbitrarily loading plugins from unverified directories or sources.
- Inventory dependencies to track which libraries are statically embedded and which are dynamically loaded.

Static linking can make patching harder because every executable contains its own copy of the code. Dynamic linking enables centralized library updates, yet introduces risk if a library changes incompatibly or is tampered with. Both approaches require disciplined versioning, build, and deployment processes.

## 11. When to Choose Static Linking vs. Dynamic Linking?

No single choice fits every application. Decisions can be guided by goals:

| Need | Often Suitable Approach | Reason |
|---|---|---|
| Tool deployed to minimal environments | Static or bundling libraries with the app | Reduces reliance on libraries pre-installed on the machine |
| Many apps sharing a large library | Dynamic | Allows sharing code pages and centralized library updates |
| Plugins loaded per feature | Dynamic loading | Loads modules only when needed |
| Freezing library versions per release | Static or bundled dependencies | Reduces unintended library changes |
| Platform libraries needing patches across many apps | Dynamic with stable ABI policy | Updates library without rebuilding every application |
| Container environments needing reproducible artifacts | Static or bundled shared libraries | Controls dependencies inside the image and build |

Some projects combine approaches: statically linking small or tightly controlled libraries, dynamically linking system libraries, or bundling private shared libraries in an application directory. Evaluate artifact size, memory usage, startup speed, updatability, licensing, and attack surface.

## 12. Common Misconceptions

**"Static linking means the program has zero external dependencies."** No. It only bundles the statically linked library code; the program still depends on the kernel, data, devices, configuration, or any remaining dynamic libraries.

**"Dynamic linking always saves RAM."** It can save memory when multiple processes share code pages, but data, relocations, mappings, and workloads still consume memory. Measure in practice.

**"Shared libraries are always shared completely across processes."** Read-only code pages can be shared; writable data typically has private state or uses copy-on-write.

**"A successful build means it will run."** The linker may find the library in the build environment while the loader on the target machine cannot find it or finds an incompatible version.

**"Compatible API guarantees compatible ABI."** No. Struct layout, calling conventions, symbols, or binary data types can change even when source code looks similar.

**"Just bumping the library version avoids conflicts."** Versioning helps only with a compatibility policy and a way for the loader to distinguish ABIs. A version number alone does not guarantee compatible behavior.

**"Dynamic libraries are only loaded when the program calls a function for the first time."** Many dependencies are loaded at startup; lazy binding only defers certain symbol resolution steps. Runtime loading via `dlopen` is a distinct explicit mechanism.

## 13. Connecting to Computer System Foundations

Linking and libraries bridge source code, machine code, and the runtime environment:

- **Compilation:** the compiler creates object files containing machine code, data, symbols, and relocations.
- **ISA and OS:** the executable must match the CPU architecture, ABI, and format supported by the operating system.
- **Memory:** the loader maps segments and shared libraries into the address space; code pages can be shared across processes.
- **Processes:** each process has its own address space even when sharing library code.
- **Storage and deployment:** static libraries live inside the artifact; dynamic libraries must be packaged or installed where the loader can find them.
- **Security:** provenance, library search paths, dependency updates, and plugin loading permissions shape the attack surface.
- **Virtualization and containers:** packaged environments must contain the right shared libraries and ABIs required by the executable.

When a program reports a missing symbol or library not found, identify whether the error happened at build time or runtime; inspect the binary architecture, symbols, ABI, version, and search paths. Understanding the differences among static linking, dynamic linking, and shared libraries explains why an executable can build cleanly on a developer machine yet fail when deployed elsewhere.
