# Program Loaders, Dynamic Libraries, and Dependency Resolution Timing

## Why Do Programs Need a Loader and Libraries?

A compiled executable is not guaranteed to run immediately. When a user asks the operating system to run a program, the system must read the file format, create an address space, map code and data into memory, prepare the stack, set up startup parameters, and connect the program to the libraries it depends on.

A program may use code from the standard library, graphics libraries, networking libraries, or application-provided components. If library code is statically linked, required code is typically placed into the executable at link time. If dynamic libraries are used, the program retains references to those libraries, and the system must locate, load, map, and resolve those references when the program is loaded or during execution.

The **program loader** is the system component responsible for bringing a program into an executable state. For dynamically linked programs, the **dynamic linker** also locates dependent libraries, processes relocations, and binds symbol references. On some operating systems, this work is handled by a user-space component after the kernel initializes the process; on other platforms, responsibilities may be divided differently.

This topic distinguishes three stages that are frequently confused:

- **Compile time:** the compiler translates source code into machine code or object code.
- **Link time:** the linker combines object files, libraries, and symbol information to produce an executable or shared library.
- **Load time and run time:** the loader/dynamic linker maps the program and libraries into the address space and resolves remaining dependencies; some libraries may be loaded later on application demand.

In the COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS module, this topic connects compilers, executable formats, virtual memory, processes, and the operating system. Program loading relies on page mapping and memory permissions; dynamic linking relies on library search paths, ABIs, and symbol resolution mechanisms; and library management impacts portability, performance, updatability, and security.

## Distinguishing Compiler, Linker, and Loader

Three components participate at different stages:

| Component | Primary Timing | Work Performed |
|---|---|---|
| Compiler | Compile time | Parses source code, checks types, optimizes, and generates object code |
| Static linker | Link time | Combines object files, static libraries, resolves symbols, and generates executable/shared object |
| Program loader | At launch | Creates process, maps segments, and prepares execution context |
| Dynamic linker/loader | Load time or run time | Loads shared libraries, processes relocations, and resolves dynamic symbols |

For example, C source code calls `printf`. The compiler generates the call and reference metadata for the `printf` symbol in the object file. The linker decides how that reference is resolved: it may pull code from a static library or record a dependency on the dynamic C library. At runtime, the loader and dynamic linker ensure executable code can call the right address for `printf`.

The compiler does not load programs into RAM. The linker does not manage running processes. The loader does not recompile source code. Each component handles a distinct part of the execution chain.

## Executables, Object Files, and Shared Libraries

### Object Files

After compilation, the compiler typically creates an object file containing machine code, data, a symbol table, relocation information, and metadata. An object file can hold unresolved references because symbol definitions lie in other object files or libraries.

On Linux and many Unix-like systems, the common format is **ELF (Executable and Linkable Format)**. ELF can describe relocatable object files, executables, shared objects, and core dumps.

On Windows, the common executable format is **PE/COFF (Portable Executable / Common Object File Format)**. macOS uses **Mach-O**. The formats differ in header structure, symbol tables, relocations, and loading mechanics, yet all describe code, data, and dependencies.

### Static Libraries and Shared Libraries

| Type | Linux/Unix-like | Windows | Characteristics |
|---|---|---|---|
| Static library | Typically `.a` | `.lib` as static library | Object code is pulled into the executable by the linker |
| Dynamic library | Typically `.so` | `.dll` | Mapped into the process by the loader as needed |
| Import library | May not need a separate file | `.lib` as import library | Helps the linker record references to a DLL |

A file extension alone is not enough to conclude whether a `.lib` file on Windows is a static library or an import library; one must inspect its contents and how it was built.

### Static Linking

With static linking, the linker extracts needed objects from a static library and places them into the executable. The program does not need to load that static library file itself at runtime.

Advantages:

- reduces reliance on finding the exact shared library version on the target machine;
- more convenient deployment in certain environments;
- enables better cross-module optimization when the linker has sufficient information and is configured appropriately.

Limitations:

- executables are generally larger;
- if a library receives a security patch, each statically linked executable may need to be rebuilt and redeployed;
- other dynamic dependencies may still remain, such as the dynamic loader or system libraries depending on the build;
- can increase copies of library code in memory when multiple programs use the same library.

Static linking does not automatically make an entire program independent of the OS. An executable can statically link an application library while still requiring a platform runtime or system calls.

### Dynamic Linking

With dynamic linking, the executable keeps dependency metadata and references to symbols in shared libraries. At runtime, the dynamic linker locates the library, maps it into the address space, and processes required relocations.

Advantages:

- multiple processes can share read-only code pages of the same library in RAM;
- updating a shared library can fix bugs across multiple applications without relinking each one, provided ABI compatibility is preserved;
- executables are typically smaller;
- libraries can be replaced or loaded on demand.

A running process generally continues using previously mapped library pages. After updating a library file on disk, new processes typically receive the new version; existing processes typically must be restarted to load the update.

Limitations:

- the program depends on compatible libraries being available on the target machine;
- locating libraries and resolving symbols can increase startup or first-call time;
- version conflicts and ABI mismatches can prevent the program from running;
- incorrect or unsafe library search paths can introduce security risks.

Dynamic linking promotes code reuse, but requires strict version management and deployment environment control.

## Timing of Dependency Resolution

An important question is: **when does the system determine which symbols or libraries will be used?** There are several distinct points in time.

| Timing | Work Resolved | Example |
|---|---|---|
| Compile time | Checks declarations, types, and emits references in object files | Compiler sees `printf` declared in header |
| Link time | Combines objects, locates libraries, and records dependencies | Linker records `DT_NEEDED` for a shared object |
| Load time | Finds and loads needed libraries, processes startup relocations | Dynamic linker loads `libc` before `main` runs |
| First-call / lazy binding | Resolves function address the first time the function is called | PLT/GOT dispatches the call through the resolver |
| Run-time explicit loading | Loads a library or plugin upon application request | `dlopen()` or `LoadLibrary()` |

These timings can be altered via linker flags, loader configuration, and application APIs. Not all symbols are lazily resolved; many data relocations and startup-critical relocations must be processed before normal program execution begins.

## Loading an ELF Executable on Linux

### Role of the Kernel and Dynamic Linker

On Linux, when a process calls `execve()`, the kernel reads the executable and identifies its format. For dynamic ELF executables, the ELF header may contain a special segment named **PT_INTERP**. This segment specifies the path to the dynamic linker, such as an `ld-linux` path matching the architecture and system.

A high-level sequence:

1. A process calls `execve()` with the executable path and environment.
2. The kernel validates the executable, creates a new address space, and maps the program's `PT_LOAD` segments.
3. If the executable has `PT_INTERP`, the kernel maps the specified dynamic linker and transfers control to the linker's entry point.
4. The dynamic linker reads dynamic metadata such as `DT_NEEDED`, locates, and maps dependent shared libraries.
5. The dynamic linker processes relocations and sets up structures such as GOT/PLT as needed.
6. Library and program initialization functions are executed according to ABI/runtime rules.
7. Control eventually reaches the executable's startup code, which calls `main()`.

~~~mermaid
sequenceDiagram
    participant App as Process calling execve
    participant K as Linux kernel
    participant L as Dynamic linker
    participant Lib as Shared libraries
    participant Main as Startup code / main
    App->>K: execve(executable)
    K->>K: Create address space, map PT_LOAD
    K->>L: Transfer control via PT_INTERP
    L->>Lib: Locate and map DT_NEEDED
    Lib-->>L: Shared objects ready
    L->>L: Relocations and symbol binding
    L->>Main: Run initialization then jump to entry
    Main->>Main: Runtime startup calls main()
~~~

This is a conceptual model. Exact details of initialization order, TLS, relocations, and startup depend on ABI, linker, libc, and executable type. For statically linked executables, there is typically no dynamic linker specified via `PT_INTERP`; the runtime initializes differently.

### ELF Segments and Memory Mapping

ELF has two main views:

- **Sections:** useful for linkers and analysis tools, such as `.text`, `.data`, `.bss`, `.dynsym`, `.dynstr`, `.rela.dyn`, and `.rela.plt`.
- **Segments:** oriented toward the loader, describing regions to map into memory, such as `PT_LOAD`, `PT_INTERP`, `PT_DYNAMIC`, `PT_TLS`, and `PT_GNU_STACK`.

The loader relies primarily on program headers to know which regions to map, with what permissions, and which interpreter to run. Not every section is loaded as a separate region; multiple sections share a single segment.

Common regions:

| Region | Content | Typical Permissions |
|---|---|---|
| `.text` | Machine instructions | Read and execute |
| `.rodata` | Read-only constants | Read |
| `.data` | Initialized global variables | Read/write |
| `.bss` | Zero-initialized global variables | Read/write, typically zeroed upon loading |
| `.dynamic` | Metadata for dynamic linker | Used to find dependencies and linking info |
| `.dynsym` / `.dynstr` | Dynamic symbols and symbol names | Data supporting symbol resolution |
| `.got` / `.plt` | Address tables and call stubs | Supports dynamic linking |

The kernel typically maps segments at page granularity and uses demand paging. Thus, "loading a program" does not necessarily mean reading the entire executable and libraries into RAM immediately. A page may only be read from the file when the process accesses it for the first time.

### Initial Stack and Auxiliary Vector

When creating a new process, the kernel prepares the initial stack for the program. On Linux, this region holds arguments `argc`/`argv`, environment variables `envp`, and a structure called the **auxiliary vector (auxv)**. Auxv passes information to startup code and the dynamic linker, such as page size, program headers address, executable entry point, interpreter load address, and random bytes for security purposes.

The dynamic linker uses this startup information to determine where segments were mapped and complete loading. Afterward, the program's runtime finishes initializing the C/C++ environment and calls `main()`. Exact auxv fields and startup behavior depend on architecture, ABI, and runtime.

### ASLR and Load Bias

**Address Space Layout Randomization (ASLR)** varies the mapped locations of memory regions across runs to make addresses harder to predict. Shared libraries and PIE executables can typically be mapped at varying addresses.

Because actual runtime addresses can differ from addresses assumed at link time, the loader applies **relocations** to adjust references. With position-independent shared objects, many references are designed to work at varying load addresses without modifying every machine instruction.

## Relocations and Symbol Resolution

### What Is a Symbol?

A symbol is a name used to represent a function, variable, or object during compilation and linking. For example, `calculate_total` may be defined in one object file and called from another.

The symbol table stores information such as name, type, linkage scope, section, and associated value or index. In executables or shared libraries, the dynamic symbol table retains symbols needed for dynamic linking.

Common linkage types:

- **Local symbol:** meaningful only within the object/module containing it.
- **Global symbol:** can be referenced from other objects/modules.
- **Weak symbol:** has lower priority than a strong symbol under certain resolution rules; exact handling depends on format and ABI.
- **Undefined symbol:** referenced here, while its definition lies elsewhere and must be found by the linker or loader.

### What Is Relocation?

The compiler usually does not know the final addresses of all functions and variables. The linker or dynamic linker must patch reference sites so they point to the right addresses. Metadata describing where to patch and how to compute the value is called a **relocation entry**.

For example, an object file contains a call to `external_func` without knowing where the function will reside. A relocation record indicates the location to update and the address calculation type. The static linker may resolve it at link time; the dynamic linker handles remaining relocations when loading shared objects.

In ELF, a relocation may contain an offset, relocation type, symbol index, and addend. Relocation types differ by architecture; for instance, x86-64 defines `R_X86_64_RELATIVE`, `R_X86_64_GLOB_DAT`, `R_X86_64_JUMP_SLOT`, and many others.

### Symbol Lookup

When resolving a dynamic reference, the loader searches for the symbol among shared objects in the lookup scope. Search scope and precedence depend on the ELF ABI, dependency order, visibility, symbol versioning, and loader configuration.

If a needed symbol is not found, the loader may abort startup with an undefined symbol error or raise an error when lazy binding occurs on the first call. If multiple libraries define the same symbol, lookup rules and symbol interposition determine which definition is used.

Visibility can restrict whether a symbol is externally visible:

- **default visibility:** the symbol can participate in dynamic resolution under normal rules.
- **hidden visibility:** the symbol is not exported for other objects to resolve as a public symbol.

Restricting public symbols reduces name collisions and can aid optimization.

## Eager Binding and Lazy Binding

### Eager Binding — Early Resolution

With eager binding, dynamically linked symbols are resolved during loading before the program starts executing application code. This makes missing-symbol errors appear early at startup, rather than only when a rarely used function is invoked.

On ELF/glibc, eager binding can be requested via linker options such as `-Wl,-z,now` or the environment variable `LD_BIND_NOW=1`. Exact flags and scope depend on toolchain/loader.

Advantages:

- detects certain missing-symbol errors right at startup;
- avoids resolver overhead on the first function call;
- can be combined with full RELRO to protect the GOT region after relocations complete.

The downside is that startup time can increase because the loader must process even functions the application never calls.

### Lazy Binding — Resolution on First Call

Lazy binding defers resolution of some function calls until the function is called for the first time. The common ELF implementation uses the **Procedure Linkage Table (PLT)** and **Global Offset Table (GOT)**.

High-level sequence:

1. A function call goes through a PLT entry.
2. On the first call, the GOT slot does not yet hold the final function address and routes to the dynamic linker's resolver.
3. The resolver finds the symbol, applies lookup rules, and writes the target address into the GOT slot.
4. Control transfers to the function in the shared library.
5. Subsequent calls can jump directly via the address stored in the GOT.

~~~mermaid
flowchart TD
    A["Application calls function foo"] --> B["PLT entry"]
    B --> C{"Is GOT slot resolved?"}
    C -->|"No"| D["Dynamic linker resolver"]
    D --> E["Locate symbol foo"]
    E --> F["Write address of foo into GOT"]
    F --> G["Jump to foo in shared library"]
    C -->|"Yes"| G
~~~

Lazy binding reduces startup work if many functions are never invoked. In return, the first call incurs extra resolution overhead and missing-symbol errors may surface only at that moment. Not every relocation type supports lazy binding; the mechanism applies primarily to function calls via the PLT.

### RELRO and Protecting the GOT

**RELRO (Relocation Read-Only)** enables the loader to mark certain relocation data regions as read-only after completing necessary steps. Partial RELRO protects part of the relocation structures; full RELRO combines RELRO with eager binding so the GOT can be protected once required symbols are resolved.

With GNU linkers, a common configuration is:

~~~bash
gcc app.c -Wl,-z,relro,-z,now -o app
~~~

Full RELRO reduces the ability of an attacker to overwrite addresses in the GOT while the program runs. In return, eager binding may increase startup time. Actual effectiveness depends on linker, loader, and build options.

### Comparison

| Criterion | Eager Binding | Lazy Binding |
|---|---|---|
| Resolution timing | At load time before entering app code | When the function symbol is first called |
| Startup time | Can be longer | Can be shorter |
| First call | No lazy resolver overhead | Can take extra time |
| Missing-symbol detection | Usually earlier | Can be delayed until call time |
| GOT after resolution | Can be protected early | Some slots must remain writable at runtime |

## GOT, PLT, and Position-Independent Code

### Global Offset Table

The **GOT (Global Offset Table)** is a table holding addresses or values needed for position-independent code to access data and functions at addresses that may vary. Instead of embedding fixed absolute addresses in machine instructions, instructions can read addresses from the GOT.

### Procedure Linkage Table

The **PLT (Procedure Linkage Table)** contains stubs for calling functions in shared libraries. Under lazy binding, a PLT entry first routes through the resolver; once the GOT slot is updated, subsequent calls go straight to the resolved function.

Not all architectures or toolchains construct PLT/GOT identically. This is a common ELF model on Linux.

### Position-Independent Code

**Position-Independent Code (PIC)** is code that runs correctly when mapped at varying addresses. Shared libraries are typically compiled with `-fPIC` so they can be shared across processes and support ASLR.

PIE (Position-Independent Executable) executables can also be mapped at randomized addresses. Compilers/linkers typically support this with flags such as `-fPIE` and `-pie`.

PIC/PIE does not eliminate all relocations. The loader may still need to process certain data or symbol relocations, but the code design reduces the need to patch instructions and enables sharing read-only code pages.

## Shared Library Lookup Paths on Linux

### DT_NEEDED and SONAME

When dynamically linking, an executable usually records metadata about required libraries in the dynamic section. In ELF, each direct dependency is commonly represented by a **DT_NEEDED** entry containing the library name.

Shared libraries typically declare a **SONAME (shared object name)** representing the ABI name the executable depends on. For example, a library may have the real file `libsample.so.1.4.2`, a SONAME of `libsample.so.1`, and a development symlink `libsample.so` pointing to the appropriate version.

Example structure:

~~~text
libsample.so       -> libsample.so.1
libsample.so.1     -> libsample.so.1.4.2
libsample.so.1.4.2
~~~

An executable linked against SONAME `libsample.so.1` can continue running with ABI-compatible updates within the same major version. If developers break the ABI, the library should change its SONAME so older applications do not accidentally load an incompatible version.

### Search Path on glibc/Linux

When a dependency name contains no slashes, the glibc dynamic linker searches for the library using configured sources. Exact ordering may depend on ELF tags, secure-execution mode, caches, and system configuration. A common conceptual order is:

1. `DT_RPATH` of the executable/dependency if there is no corresponding `DT_RUNPATH`;
2. the `LD_LIBRARY_PATH` environment variable, unless stripped in secure-execution mode;
3. `DT_RUNPATH` of the object containing the direct dependency;
4. the cache generated by `ldconfig`, typically `/etc/ld.so.cache`;
5. default system directories according to architecture and configuration.

This describes common glibc/Linux behavior; other loaders may have different orders and rules. `DT_RPATH` propagates down the dependency tree differently from `DT_RUNPATH`; `RUNPATH` typically applies only to direct dependencies of the object declaring it.

If a dependency name contains `/`, the loader may treat it as a direct path rather than searching directory lists.

### LD_LIBRARY_PATH

`LD_LIBRARY_PATH` allows adding library search directories at runtime. Example:

~~~bash
LD_LIBRARY_PATH=/opt/myapp/lib ./myapp
~~~

This is useful for testing or deploying a self-contained application in its own directory. However, if a directory in the environment variable is writable by untrusted users, an attacker can place a fake shared library to be loaded instead of the intended one.

In secure-execution mode, such as certain cases where an executable has set-user-ID or file capabilities, glibc ignores or filters sensitive loader environment variables. One should not rely on environment variables to configure libraries for privileged programs.

### RPATH, RUNPATH, and $ORIGIN

The linker can embed library search paths into an executable or shared library. `$ORIGIN` typically expands to the directory containing the ELF object being evaluated, allowing applications to use relative directory layouts:

~~~text
myapp/
  bin/myapp
  lib/libsample.so.1
~~~

You can link with a relative RUNPATH using an option like:

~~~bash
gcc app.c -L./lib -lsample -Wl,-rpath,'$ORIGIN/../lib' -o myapp
~~~

This command is an example for GCC and common ELF linkers. Single quotes prevent the shell from expanding `$ORIGIN`; the dynamic linker processes that token. Check the output with `readelf` because toolchains may emit `DT_RUNPATH` or `DT_RPATH` depending on linker and flags.

Do not embed paths pointing to directories writable by untrusted users. A `RUNPATH` pointing to a world-writable shared directory can create a library hijacking risk.

### ldconfig and the Library Cache

On many glibc-based Linux systems, `ldconfig` scans configured library directories, updates appropriate symlinks, and builds `/etc/ld.so.cache`. When installing system libraries, package managers typically integrate this step.

Administrators can declare additional library directories in system configuration according to distribution conventions and run `ldconfig`. Do not arbitrarily edit the cache or symlinks manually if a package manager manages those libraries.

## ABI, Library Versioning, and Compatibility

### API and ABI

**API (Application Programming Interface)** describes the source-level interface: function names, parameters, data types, and usage contracts.

**ABI (Application Binary Interface)** describes binary-level conventions, such as:

- how arguments are passed via registers or the stack;
- how return values are passed;
- symbol naming rules (name mangling);
- struct/class layout and alignment;
- calling conventions;
- object, relocation, and symbol formats;
- exception handling, TLS, and runtime rules.

Two library versions with identical APIs can still be ABI-incompatible if data layouts, calling conventions, or symbol rules change. Conversely, a library can change internal implementation while preserving ABI compatibility.

### SONAME and Symbol Versioning

SONAME helps an executable record the ABI family it requires. Symbol versioning allows a single shared library to provide multiple versions of the same symbol or mark the ABI version an executable requires.

For example, C++ libraries may produce errors like `GLIBCXX_3.4.xx not found` when a program requires a symbol version not provided by the installed `libstdc++`. This error does not necessarily mean the entire library is missing; the library may be found, but lack the needed symbol version.

Do not simply create a fake symlink to alias a new library name to an old one. A symlink does not make an incompatible ABI compatible. The proper fix is to install the right library version, rebuild the application against the target ABI, or package the proper runtime dependency.

### Dependency Graph and Transitive Dependencies

An executable may depend directly on `libA`, while `libA` depends on `libB` and `libC`. This forms a dependency graph. The loader must find and load required dependencies per platform rules, including transitive dependencies.

A program might find `libA` yet still fail because `libB` is missing or a symbol needed from `libC` is absent. Checking only the list of direct libraries is therefore insufficient; one must inspect the full dependency tree and symbol versions.

## Loading Libraries at Runtime: dlopen and dlsym

### Why Load Libraries Late?

Some applications do not want to load every module at startup. For example:

- an editor loads a plugin only when the user enables it;
- a media application loads a codec only when encountering that format;
- a program has configurable database backends;
- an application supports third-party drivers or extensions.

On Linux/POSIX, the common APIs are `dlopen()`, `dlsym()`, and `dlclose()` from the dynamic loading library.

### dlopen/dlsym Example

~~~c
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>

typedef int (*compute_fn)(int, int);

int main(void) {
    void *handle = dlopen("./plugins/libcompute.so", RTLD_NOW);
    if (handle == NULL) {
        fprintf(stderr, "dlopen: %s\n", dlerror());
        return 1;
    }

    dlerror();
    compute_fn compute = (compute_fn)dlsym(handle, "compute");
    const char *error = dlerror();

    if (error != NULL) {
        fprintf(stderr, "dlsym: %s\n", error);
        dlclose(handle);
        return 1;
    }

    printf("result = %d\n", compute(7, 5));
    dlclose(handle);
    return 0;
}
~~~

You can build this program with:

~~~bash
gcc main.c -o app -ldl
~~~

The example assumes the plugin exports the `compute` symbol with an ABI matching the declared function signature. In C, casting the `void *` returned by `dlsym` to a function pointer is supported under POSIX conventions, though strict C language rules vary across platforms.

`dlopen()` returns a handle or `NULL`. `dlsym()` looks up a symbol within the handle's scope and related dependencies. `dlerror()` provides error diagnostics; clear previous errors before calling `dlsym` and check for errors afterward, because an ABI-valid symbol could have a `NULL` address in special cases.

### RTLD_LAZY and RTLD_NOW

- `RTLD_LAZY`: defers some function symbol resolution until first call, if supported by the loader.
- `RTLD_NOW`: requires resolving necessary symbols before `dlopen()` returns success.

`RTLD_LOCAL` typically keeps symbols of the newly loaded object in local scope; `RTLD_GLOBAL` allows its symbols to participate in resolution for subsequently loaded objects in appropriate scopes. Exact flags and behaviors vary by platform.

### dlclose and Module Lifecycle

`dlclose()` decrements the reference count on a handle. When the relevant count reaches zero, the loader may unload the shared object from the process and run termination hooks according to platform rules. However, one should not assume every object is unmapped immediately; dependencies, other handles, TLS, callbacks, or the runtime may still hold references.

If the application retains function pointers, callbacks, or objects backed by code inside a plugin after `dlclose()`, subsequent calls could jump into unmapped memory. Therefore, unregister callbacks, destroy objects, and ensure no threads are executing inside the plugin before closing the module.

## Dynamic Libraries on Windows

Windows uses the PE format and DLL mechanisms. Executables can declare dependencies in the import table. At launch, the Windows loader finds DLLs, maps images into the process, processes imports and required relocations, and runs initialization steps per platform rules.

Corresponding concepts:

| ELF/Linux | Windows PE |
|---|---|
| Shared object `.so` | Dynamic-link library `.dll` |
| Dynamic linker/loader | Windows loader |
| `DT_NEEDED` | Import table / dependency metadata |
| GOT/PLT | Import Address Table (IAT) and thunk mechanism |
| `dlopen()` | `LoadLibrary()` |
| `dlsym()` | `GetProcAddress()` |
| `dlclose()` | `FreeLibrary()` |
| `RPATH`/`RUNPATH` and `LD_LIBRARY_PATH` | DLL search path and DLL lookup configuration mechanisms |

Windows can load DLLs at startup when imported directly by the executable, or load them later using `LoadLibrary()`. `GetProcAddress()` retrieves an export address by name or ordinal. `FreeLibrary()` decrements the module reference count.

### DLL Search Order

Windows searches for DLLs according to rules depending on version, Safe DLL Search Mode configuration, Known DLLs, packages, application directory, system directories, `PATH`, and path-selection APIs. Do not memorize a simplified list as if every Windows version shares the exact same order.

To reduce DLL search-order hijacking risks:

- prefer loading DLLs by absolute path when the application knows a trusted location;
- use `SetDefaultDllDirectories` and `AddDllDirectory` when appropriate;
- avoid directories writable by untrusted users in search paths;
- avoid placing sensitive DLLs in the current working directory if that directory can be altered;
- verify binary signatures and provenance per deployment policy.

Delay loading allows deferring the loading of certain DLLs until an imported function is first called. This idea parallels lazy loading, though PE implementation details differ from PLT/GOT on ELF.

## Common Errors When Loading and Linking Libraries

| Message or Symptom | Possible Cause | What to Check |
|---|---|---|
| `cannot open shared object file` | Loader cannot find shared library | Check `DT_NEEDED`, search paths, cache, and architecture |
| `undefined symbol` | Missing symbol or lookup scope lacks a compatible definition | Check symbol table, dependencies, and visibility |
| `version X not found` | Library found, but lacks the required symbol version | Check symbol versions and package version |
| `wrong ELF class` | Mixing incompatible 32-bit and 64-bit binaries | Check ELF class and architecture |
| `Exec format error` | Unsupported executable format or architecture | Check file format, architecture, and execute permissions |
| `DLL not found` | Windows loader cannot find DLL | Check dependencies and DLL search paths |
| `Entry point not found` | DLL does not export the symbol requested by the app | Check export table and DLL version |
| Program runs on build machine but fails elsewhere | Different library environment or ABI | Check runtime dependencies and packaging |

A loader error can happen before `main()` runs. Consequently, application logging may not yet be initialized; the error message may come directly from the dynamic linker or operating system.

## Tools for Inspecting Dependencies on Linux

### readelf

`readelf` reads ELF structures without executing the program:

~~~bash
# View program headers, including PT_INTERP and PT_LOAD
readelf -l ./myapp

# View dynamic section, including NEEDED, RPATH, and RUNPATH
readelf -d ./myapp

# View dynamic symbols
readelf --dyn-syms ./myapp

# View relocations
readelf -r ./myapp
~~~

These commands are useful for determining which interpreter, libraries, and symbols/relocations an executable records.

### objdump

`objdump` can also display metadata and symbol tables:

~~~bash
objdump -p ./myapp
objdump -T ./myapp
~~~

### ldd and Warnings for Untrusted Binaries

`ldd ./myapp` typically shows the shared libraries the loader would use in the current environment. However, do not casually run `ldd` on untrusted executables: depending on implementation and platform history, inspection may trigger code execution. For unfamiliar binaries, prefer `readelf -d` or `objdump -p` to inspect dependency metadata without running the program.

### LD_DEBUG

On glibc, you can enable dynamic linker diagnostic logging:

~~~bash
LD_DEBUG=libs,reloc,bindings ./myapp
~~~

Log categories reveal where the loader searches for libraries, how it processes relocations, and how it binds symbols. Output is very detailed, so enable it only for diagnostics and avoid exposing sensitive logs in production.

## Security of Dynamic Loading

### Library Hijacking

If the loader searches for libraries in a directory writable by untrusted users, an attacker can place a fake library with the same name. When the application launches, the loader may load the fake library ahead of the real one according to search order. This is a form of library hijacking.

On Linux, risks can arise from `LD_LIBRARY_PATH`, `RPATH`/`RUNPATH` pointing to writable directories, or misconfigured packages. On Windows, DLL search-order hijacking can occur if DLLs are searched in untrusted directories.

### LD_PRELOAD and Symbol Interposition

`LD_PRELOAD` lets you ask glibc to load specified shared objects before normal dependencies so symbols in them can take precedence under certain lookup rules. This mechanism is useful for profiling, tracing, function interposition, or testing.

For example, an instrumentation library can wrap `malloc` to count allocations. However, the same mechanism can be abused to intercept or alter program behavior. In secure-execution mode, glibc restricts or ignores sensitive loader environment variables such as `LD_PRELOAD`.

### Secure Deployment Principles

- load libraries only from trusted sources and directories;
- restrict write permissions on directories holding executables and shared libraries;
- control search paths, avoiding current working directories or untrusted temporary directories;
- manage dependencies using controlled package managers or manifests;
- verify signatures/hashes per release procedures;
- maintain consistent ABIs and SONAMEs;
- do not run untrusted plugins inside privileged processes without proper sandboxing or isolation boundaries;
- log loaded library sources and handle dependency errors explicitly.

The dynamic linker runs inside the application's process and typically holds the same privileges as that process. If an application runs with high privileges, loaded libraries can also execute code with high privileges. Controlling library provenance is therefore part of software supply-chain security.

## End-to-End Example: Building and Running a Shared-Library App

Suppose we have a library providing a function that adds two numbers.

Header file:

~~~c
#ifndef LIBMATHX_H
#define LIBMATHX_H

int add_numbers(int a, int b);

#endif
~~~

Library implementation file:

~~~c
#include "libmathx.h"

int add_numbers(int a, int b) {
    return a + b;
}
~~~

Build the shared library on Linux:

~~~bash
gcc -fPIC -I. -c mathx.c -o mathx.o
gcc -shared -Wl,-soname,libmathx.so.1 -o libmathx.so.1.0 mathx.o
ln -s libmathx.so.1.0 libmathx.so.1
ln -s libmathx.so.1 libmathx.so
~~~

Program using the library:

~~~c
#include <stdio.h>
#include "libmathx.h"

int main(void) {
    printf("%d\n", add_numbers(10, 20));
    return 0;
}
~~~

Link the application with the library:

~~~bash
gcc main.c -I. -L. -lmathx -Wl,-rpath,'$ORIGIN' -o app
~~~

If the library is in the same directory as the executable and `RUNPATH` is configured as shown, you can run:

~~~bash
./app
~~~

Output:

~~~text
30
~~~

You can inspect dependencies and `RUNPATH`:

~~~bash
readelf -d ./app
~~~

This example illustrates:

1. The compiler generates object code for both the library and the application.
2. The linker locates `libmathx.so` in the `-L.` directory at link time and records the necessary dependency/relocations.
3. The loader finds the library at launch time using `RUNPATH` and search path rules.
4. The dynamic linker maps the library, resolves the `add_numbers` symbol, and the program invokes the function.
5. When the library is updated, the application can use the new version provided SONAME and ABI remain compatible.

Note: if only `libmathx.so.1.0` exists without the development symlink `libmathx.so`, the linker may fail to find the library via `-lmathx`; if `libmathx.so.1` is missing at runtime, the loader may report a missing dependency. Link time and load time use names and paths for distinct purposes.

## Common Misconceptions

- "The compiler finds and loads all libraries into RAM." The compiler generates code and references; the linker and loader handle linking/loading steps.
- "Linker and loader are the same component." The linker handles symbols and objects at build time; the loader prepares the process and the dynamic linker resolves runtime dependencies.
- "Dynamic libraries are always loaded when the user calls a function." Dependencies declared via `DT_NEEDED` are generally loaded at startup; only lazy bindings or explicitly loaded libraries are deferred accordingly.
- "The TLB or demand paging determines how libraries are linked." TLB and demand paging are memory mechanisms; the dynamic linker resolves dependencies and symbols.
- "Lazy binding applies to all relocations." Lazy binding typically applies to certain function calls via the PLT; many other relocations are processed at load time.
- "Finding the right filename means the ABI is compatible." The loader also requires matching symbols and symbol versions; a filename or symlink does not guarantee ABI compatibility.
- "RPATH/RUNPATH and LD_LIBRARY_PATH are identical." They differ in configuration source, precedence order, and inheritance rules.
- "ldd is always safe on every executable." For untrusted binaries, use `readelf` or `objdump` to read metadata instead.
- "A shared library only has one copy in RAM." Processes can share physical code pages, yet each process keeps its own mappings and data; writable data is generally not shared like read-only code.
- "Installing a newer library version always fixes old apps." The newer version must maintain a compatible ABI; otherwise, the application needs a matching runtime or a rebuild.

## Key Takeaways

The loader brings an executable into a process's address space and prepares the execution context. With dynamic linking, the dynamic linker locates shared libraries, processes relocations, and resolves symbols according to file-format and OS rules. On Linux/ELF, `PT_INTERP` specifies the dynamic linker; `DT_NEEDED` records dependencies; GOT/PLT support dynamic references; SONAME and symbol versioning help manage ABI compatibility.

Resolution can happen at link time, load time, first call via lazy binding, or runtime via APIs such as `dlopen`/`dlsym`. Library search paths, transitive dependencies, ABI versions, and directory permissions all affect the outcome. On Windows, the PE loader and DLL search path solve the same problem via the import table, IAT, `LoadLibrary`, and `GetProcAddress`.

Understanding dependency resolution timing helps diagnose startup failures, reduce load time, package libraries properly, and prevent library hijacking. A reliable application manages dependencies, ABI, search paths, and shared-library provenance as part of its build and deployment pipeline.
