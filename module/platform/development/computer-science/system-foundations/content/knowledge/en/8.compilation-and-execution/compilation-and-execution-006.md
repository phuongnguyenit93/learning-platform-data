# Code, Data, BSS, Heap, and Stack Regions in a Process Image

When a program is run, the operating system creates a **process** and sets up a virtual address space so the program can execute. Within that space, machine code, global variables, uninitialized data, dynamically allocated memory, and the function call stack play distinct roles. These regions are commonly called **text/code, data, BSS, heap, and stack**.

Understanding this layout explains many phenomena in systems programming: why global variables persist for the lifetime of a process, why local variables typically disappear when a function returns, why `malloc` requires `free`, why stack overflow happens, and why two processes running the same program still have separate virtual addresses.

This article belongs to the **Compilation and Execution** chapter of the computer science system foundations track. Learners will connect the compiler, linker, and loader stages to the process image; distinguish ELF sections from memory segments; identify code, data, BSS, heap, stack, and memory mappings; and inspect them using Linux tools.

## 1. What Is a Process Image?

A **process image** is a general term for the contents and memory mappings a process uses while running. It typically includes:

- Executable machine code of the program.
- Global and static data.
- The heap region for dynamic allocation.
- Each thread's stack.
- Shared libraries mapped into the address space.
- Other mapped regions such as file mappings, anonymous mappings, and vDSO.

Each process has its own virtual address space. A virtual address in process A does not inherently point to the same physical data as an address with the same numeric value in process B. The CPU's memory management unit and the OS page tables map virtual addresses to physical pages or appropriate backing storage.

~~~mermaid
flowchart TB
    PROC["Process"] --> VM["Virtual address space"]
    VM --> CODE["Code / text region"]
    VM --> RODATA["Read-only data / rodata"]
    VM --> DATA["Data and BSS"]
    VM --> HEAP["Heap"]
    VM --> MAP["Memory mappings and libraries"]
    VM --> STACK["Thread stacks"]
    VM --> KERNEL["Kernel region: protected space"]
~~~

The diagram only illustrates logical region categories. Actual positions and address ordering depend on architecture, operating system, ABI, linker, loader, ASLR, and how the program allocates memory.

## 2. From Source Code to Process Image

To understand the memory regions, look back at the path of a program:

1. The **Compiler** translates source code into machine code and sections in an object file.
2. The **Assembler** produces an object file, typically in ELF format on Linux.
3. The **Linker** combines object files, libraries, and relocation information to produce an executable or shared library.
4. The OS **Loader** reads the executable, maps required segments, prepares the initial stack, and transfers control to the entry point.
5. The program's runtime may further initialize libraries, static variables, and call `main`.

~~~mermaid
flowchart LR
    SRC["C source code"] --> COMP["Compiler"]
    COMP --> OBJ["Object file: ELF sections"]
    OBJ --> LINK["Linker"]
    LINK --> EXE["Executable: ELF segments"]
    EXE --> LOAD["Kernel loader / dynamic linker"]
    LOAD --> IMAGE["Process image in virtual address space"]
    IMAGE --> RUN["Execution"]
~~~

The text, data, and BSS regions relate directly to how the compiler and linker organize the executable. The heap and stack are primarily set up or expanded at runtime.

## 3. Virtual Address Space and Page Access Permissions

The CPU generates virtual addresses when executing load, store, or instruction-fetch instructions. The MMU and page tables translate those addresses to physical addresses while checking access permissions such as read, write, and execute.

Mappings typically carry permissions:

- **R (read):** reading is allowed.
- **W (write):** writing is allowed.
- **X (execute):** instruction fetch for execution is allowed.

Common examples:

| Region | Typical Permissions | Reason |
|---|---|---|
| Text / code | R-X | Read and execute instructions; typically not writable |
| Rodata | R-- | Read-only constants and literals |
| Data / BSS | RW- | Mutable global/static variables |
| Heap | RW- | Dynamically allocated objects |
| Stack | RW- | Call frames and automatic thread-local data |

Exact permissions depend on the executable, linker script, loader, and protection mechanisms. Modern systems typically enforce the W^X principle: a page should not be simultaneously writable and executable without a specific reason. This reduces the risk of data being modified and then executed as code.

The virtual address space is typically divided into multiple mapped regions rather than a single contiguous range with fixed boundaries. Unmapped gaps can exist between regions.

## 4. Code Region — Text Segment

The **text segment** (typically associated with the `.text` section) contains the program's executable machine code: instructions generated by the compiler for functions, branches, loops, and arithmetic operations.

Source code example:

~~~c
int add(int a, int b) {
    return a + b;
}
~~~

The compiler generates the corresponding instructions. The linker places the code in the `.text` section of the executable or shared library. The loader maps the needed code regions into the process's address space with read and execute permissions.

Common characteristics:

- Holds instructions, not ordinary local variables.
- Physical pages can be shared in read/execute mode among multiple processes running the same executable.
- Typically non-writable to protect code from accidental modification.
- Can span multiple mappings when the program uses shared libraries or dynamically loaded modules.

Machine code does not have to be read entirely into RAM when the process starts. The operating system can use demand paging: pages are brought into physical memory only when accessed by the program.

## 5. Read-Only Data Region — `.rodata`

The `.rodata` section typically holds read-only constant data, such as:

- String literals.
- Constant arrays or lookup tables that do not need modification.
- Certain constants placed into read-only storage by the compiler/linker.

Example:

~~~c
const char greeting[] = "Hello";
const int lookup_table[] = {2, 3, 5, 7, 11};
~~~

In a typical ELF build, these objects may be placed in `.rodata` and mapped read-only. However, exact section placement depends on the compiler, linker, and relocations; C's `const` keyword expresses a restriction on modification through the corresponding access expression, not a universal guarantee that every `const` object always resides in a separate physical read-only section.

String literals in C have static storage duration; modifying the contents of a string literal causes undefined behavior. Therefore, use `const char *` when you only need to read a string.

## 6. Initialized Data Region — `.data`

**.data** typically holds global or static variables with non-zero initializers or initialized data that must be stored in the executable.

Example:

~~~c
int global_count = 12;
static int retry_limit = 5;

void update(void) {
    static int calls = 1;
    calls++;
}
~~~

`global_count` and `retry_limit` have static storage duration. The variable `calls` is a static local variable: its name scope is inside `update`, yet its lifetime spans the entire program run. These variables are typically placed in the initialized data region.

When the loader maps the executable, the initial contents of `.data` are loaded from the file image into the corresponding mapping. Subsequent writes by the program modify the process's private data copy under memory management rules.

## 7. Uninitialized Data Region — `.bss`

**.bss** typically holds global or static variables without explicit initializers, or initialized to zero per language rules and grouped by the linker into a zero-initialized region.

Example:

~~~c
int request_total;
static char cache_state[4096];

void record(void) {
    static unsigned long calls;
    calls++;
}
~~~

Variables with static storage duration are zero-initialized if they lack an initializer. On ELF, `.bss` typically has section type `SHT_NOBITS`: it occupies space in the runtime memory image without storing all those zero bytes inside the executable file.

When the loader creates the mapping, the BSS portion is guaranteed to start with zero values. In ELF program headers, this is typically expressed by a `PT_LOAD` segment having a memory size larger than its file data size:

\[
p\_memsz > p\_filesz.
\]

The difference is zero-filled. Exact representation depends on the linker and loader, but the shared idea is to avoid storing megabytes of zeros in the executable file.

~~~mermaid
flowchart LR
    FILE["Executable on disk"] --> LOAD["PT_LOAD mapping"]
    LOAD --> INIT["File-backed bytes: .data"]
    LOAD --> ZERO["Memory-only portion: zero-fill for .bss"]
    INIT --> RAM["Runtime data image"]
    ZERO --> RAM
~~~

Key distinction:

- `.data`: contains initialized contents that must be loaded from the file.
- `.bss`: requires memory at runtime, yet typically does not need to store the corresponding zero bytes in the file.

## 8. Heap — Dynamic Allocation Region

The **heap** is the memory region a program uses to create objects with dynamically managed lifetimes. In C, common APIs are:

- `malloc(size)`: requests an allocation of at least `size` bytes.
- `calloc(count, size)`: allocates an array and zero-initializes its bytes.
- `realloc(ptr, size)`: resizes an allocated region; the new region may reside at a different address.
- `free(ptr)`: returns an allocated region to the allocator.

Example:

~~~c
#include <stdlib.h>

int main(void) {
    int *values = malloc(100 * sizeof(*values));
    if (values == NULL) {
        return 1;
    }

    values[0] = 42;
    free(values);
    return 0;
}
~~~

An address returned by `malloc` remains usable after the allocating function returns, as long as the memory has not been freed or invalidated by `realloc`. The heap is suitable for data that must outlive a stack frame, whose size is known only at runtime, or that needs to be shared across functions with clear ownership.

### Is the Heap Always a Single Contiguous Region?

In simplified diagrams, the heap is often drawn as a region growing upward from the data segment toward higher addresses. On Linux, an allocator may use `brk`/`sbrk` to extend the data segment while also using `mmap` for separate regions, especially for large allocations or across multiple arenas.

Therefore, do not assume every `malloc` draws a contiguous slice from a single heap. The heap allocator manages blocks and metadata; some regions may be returned to the kernel while others are retained for reuse.

### Common Heap Errors

- **Memory leak:** losing all references to allocated memory without freeing it.
- **Use-after-free:** accessing memory after it has been freed.
- **Double free:** freeing the same region multiple times.
- **Buffer overflow:** writing past the bounds of an allocated block.
- **Heap fragmentation:** free memory split into small pieces hard to coalesce into large blocks.

Heap ownership must be explicit: which component allocates, which component frees, and how long pointers remain valid.

## 9. Stack — Automatic Storage and Function Calls

The **stack** is typically used to store function call state. Each time a function is called, the compiler may create a **stack frame** containing items such as:

- Return address to resume after the function finishes.
- Registers saved/restored per the calling convention.
- Parameters or local variables that must reside on the stack.
- Temporary storage or spill slots when registers are insufficient.

Example:

~~~c
int sum(int a, int b) {
    int result = a + b;
    return result;
}
~~~

When `sum` is called, a frame can be established according to the architecture's ABI. When the function returns, the stack pointer is adjusted to reclaim the frame. Not every local variable necessarily lives on the stack: the compiler can keep variables in registers, eliminate unused variables, or optimize away the entire frame.

On many common architectures, the stack grows toward lower addresses when frames are pushed, though growth direction is an ABI/architectural property rather than a mandatory rule across all systems.

## 10. Stack Frames and Recursion

Each recursive call creates a new invocation with its own state. Example:

~~~c
int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
~~~

`factorial(4)` creates the call chain `factorial(4)`, `factorial(3)`, `factorial(2)`, `factorial(1)`. Frames must retain the necessary state so that as the deepest call returns, the program can continue computing the outer calls.

~~~mermaid
flowchart TB
    F4["factorial(4)"] --> F3["factorial(3)"]
    F3 --> F2["factorial(2)"]
    F2 --> F1["factorial(1)"]
    F1 --> R1["return 1"]
    R1 --> R2["2 * 1 = 2"]
    R2 --> R3["3 * 2 = 6"]
    R3 --> R4["4 * 6 = 24"]
~~~

If recursion is too deep or frames are too large, the stack can exceed its mapping/stack limit and cause a stack overflow or memory access fault. Maximum depth depends on frame size, stack limit, architecture, compiler, and runtime.

## 11. Per-Thread Stacks

A multithreaded process typically has:

- A shared virtual address space.
- Code, data, BSS, and heap regions shared among threads.
- A separate stack for each thread.
- A separate set of registers and execution state per thread.

~~~mermaid
flowchart TB
    PROCESS["Single process / address space"]
    PROCESS --> SHARED["Code + Data + BSS + Heap + shared mappings"]
    PROCESS --> T1["Thread 1"]
    PROCESS --> T2["Thread 2"]
    PROCESS --> T3["Thread 3"]
    T1 --> S1["Stack 1"]
    T2 --> S2["Stack 2"]
    T3 --> S3["Stack 3"]
~~~

Threads can access the same heap and global variables. This enables efficient data sharing, yet creates race conditions if multiple threads read/write without synchronization.

Each thread needs its own stack because threads have independent call chains, local state, and return addresses. A new thread's stack is typically allocated and mapped separately by the runtime; the OS or thread library may place a guard page to detect stack overflow.

## 12. Initial Stack at Program Startup

When the kernel launches an executable, the main thread's initial stack typically holds information for runtime initialization:

- `argc`: count of command-line arguments.
- `argv`: array of pointers to argument strings.
- `envp`: array of pointers to environment strings.
- Auxiliary vector (`auxv`): values supporting the runtime, such as page size, entry point, or vDSO information.

At the C level, `main` typically receives `argc` and `argv`. Environment variables can be accessed via `environ` or `getenv`. The runtime sets up necessary components before calling `main`.

Do not assume the initial stack has the same byte layout across all ABIs. Ordering, padding, alignment, and auxiliary vector entries are defined by the architecture and ABI.

## 13. Which Variables Go Where?

The table below shows typical placement in a C program compiled under a common ELF model:

| Declaration | Storage Duration | Typical Region | Notes |
|---|---|---|---|
| Compiled function | Lifetime of code mapping | `.text` | Machine instructions |
| String literal | Static storage duration | `.rodata` | Must not be modified |
| Initialized global | Static storage duration | `.data` | Initial content loaded from file |
| Uninitialized global | Static storage duration | `.bss` | Zero-initialized |
| Initialized static local | Static storage duration | `.data` or suitable data region | Name scope is inside the function |
| Uninitialized static local | Static storage duration | `.bss` or zero-initialized region | Not recreated on each call |
| Automatic local variable | Automatic storage duration | Register or stack frame | Compiler may optimize |
| `malloc` object | Dynamic storage duration | Heap allocator or separate mapping | Must manage lifetime |
| `thread_local` variable | Thread storage duration | TLS area (`.tdata`/`.tbss` or TLS mapping) | Each thread has its own copy |

You cannot determine the exact section from a single declaration line across all builds. Compiler optimizations, linker behavior, relocations, LTO, ABI, and usage patterns can alter placement or eliminate the object as a distinct memory location.

## 14. C Example Observing Region Addresses

The following program declares global, static, const, local, and dynamically allocated objects. It prints their addresses so learners can observe address groupings on a live machine.

~~~c
#include <stdio.h>
#include <stdlib.h>

int initialized_global = 42;
int zero_initialized_global;
static int initialized_static = 7;
static int zero_initialized_static;
const char read_only_text[] = "read only data";

static void show_static_local(void) {
    static int call_count;
    call_count++;
    printf("static local:       %p, value=%d\n",
           (void *)&call_count, call_count);
}

int main(void) {
    int automatic_local = 10;
    int *heap_value = malloc(sizeof(*heap_value));
    if (heap_value == NULL) {
        perror("malloc");
        return 1;
    }
    *heap_value = 99;

    printf("initialized global: %p, value=%d\n",
           (void *)&initialized_global, initialized_global);
    printf("zero global:        %p, value=%d\n",
           (void *)&zero_initialized_global,
           zero_initialized_global);
    printf("initialized static: %p, value=%d\n",
           (void *)&initialized_static, initialized_static);
    printf("zero static:        %p, value=%d\n",
           (void *)&zero_initialized_static,
           zero_initialized_static);
    printf("rodata array:       %p, text=%s\n",
           (void *)read_only_text, read_only_text);
    printf("automatic local:    %p, value=%d\n",
           (void *)&automatic_local, automatic_local);
    printf("heap allocation:    %p, value=%d\n",
           (void *)heap_value, *heap_value);

    show_static_local();
    show_static_local();

    free(heap_value);
    return 0;
}
~~~

Compile and run:

~~~bash
gcc -Wall -Wextra -O0 -g memory_layout.c -o memory_layout
./memory_layout
~~~

Printed addresses will vary across runs and systems. ASLR can randomize mapping positions; the allocator and compiler also influence addresses. The goal is to recognize variable groups and lifetimes, not memorize fixed addresses.

At the C standard level, the compiler is allowed to optimize and is not required to give every variable a distinct physical memory location. Using `-O0` makes observation simpler, yet still does not turn a specific layout into a language guarantee.

## 15. ELF Sections and Program Segments Are Not the Same

A common point of confusion is **sections** vs. **segments** in ELF:

- **Sections** serve the compiler, assembler, linker, and analysis tools. Examples include `.text`, `.rodata`, `.data`, `.bss`, `.symtab`, and `.strtab`.
- **Program segments** describe regions the loader needs to map when creating a process. `PT_LOAD` segments typically group multiple sections into a single mapping with matching permissions.

An ELF executable has two important tables:

- Section Header Table: describes sections for linking and inspection.
- Program Header Table: describes segments and how the loader constructs memory mappings.

~~~mermaid
flowchart TD
    ELF["ELF executable"]
    ELF --> SEC["Section Header Table"]
    ELF --> PH["Program Header Table"]
    SEC --> TEXT[".text"]
    SEC --> ROD[".rodata"]
    SEC --> DATA[".data"]
    SEC --> BSS[".bss"]
    PH --> LOAD1["PT_LOAD: R-X"]
    PH --> LOAD2["PT_LOAD: R--"]
    PH --> LOAD3["PT_LOAD: RW-"]
    TEXT --> LOAD1
    ROD --> LOAD2
    DATA --> LOAD3
    BSS --> LOAD3
~~~

A single `PT_LOAD` can contain multiple sections. For example, `.data` and `.bss` typically belong to one read/write segment in which `.bss` forms the zero-filled memory-only tail. The loader relies on program headers to build mappings; the section header table is not a direct map of runtime regions.

## 16. Shared Libraries and Memory Mappings

When a program is dynamically linked, the loader can map shared libraries such as `libc` into the address space. Library code typically shares physical pages across processes when read-only/executable; each process's writable data is managed privately via copy-on-write and private mappings.

Other mappings can originate from:

- `mmap()` mapping a file into the address space.
- Anonymous mappings not backed directly by an ordinary file.
- Shared memory regions used for inter-process data exchange.
- `vDSO`, a kernel-provided region allowing certain operations to run efficiently via mapped user-space code.
- Thread-local storage (TLS) for per-thread data.

Thus, a process's address space does not consist solely of the five regions text, data, BSS, heap, and stack. Those five form a helpful foundational model; a modern process typically contains many additional mappings.

## 17. ASLR and Varying Addresses Across Runs

**Address Space Layout Randomization (ASLR)** randomizes the locations of memory regions such as the stack, heap, shared libraries, and the base address of a PIE executable. The goal is to make it harder for attackers to predict addresses when exploiting memory bugs.

Consequences:

- Addresses of heap or stack variables can change across runs.
- Shared libraries can be mapped at different locations.
- PIE executables can have different base addresses.
- Distances and unmapped gaps between regions can vary.

ASLR does not replace memory safety. Out-of-bounds, use-after-free, or stack overflow bugs can still occur; ASLR is only one mitigation layer reducing exploitability.

## 18. `fork()`, Copy-on-Write, and `exec()`

When a process calls `fork()`, the child process initially gets a logical address space nearly identical to the parent's. Operating systems typically use **copy-on-write (COW)** to avoid copying every page immediately:

1. Parent and child initially reference the same physical pages.
2. Mappings are marked to intercept writes.
3. When either side writes to a COW page, the kernel creates a private copy for that side.
4. Subsequent modifications do not alter the other process's private pages.

~~~mermaid
flowchart TD
    FORK["fork()"] --> SHARED["Parent and child share initial pages"]
    SHARED --> WRITE["One process writes to a page"]
    WRITE --> FAULT["COW protection page fault"]
    FAULT --> COPY["Kernel allocates a page copy"]
    COPY --> PRIVATE["Writing process gets a private page"]
~~~

`exec()` replaces the current process image with a new program. Old image mappings are replaced; the process continues with a new image, new stack, and new entry point. File descriptors without the close-on-exec flag are normally preserved across `exec` per POSIX rules.

## 19. Heap and Stack: Lifecycle Comparison

| Criterion | Heap | Stack |
|---|---|---|
| Purpose | Dynamically allocated objects | Function call state and automatic data |
| Management | `malloc`/`calloc`/`realloc`/`free` or another allocator | Follows calling convention and ABI |
| Lifetime | Until invalidated by `free`/`realloc`; allocator may retain blocks for reuse | Tied to execution scope/frame |
| Size | Flexible, bounded by resources and process limits | Limited per thread/OS/runtime |
| Sharing across threads | Shareable within the same process | Each thread has its own stack |
| Typical errors | Leaks, use-after-free, fragmentation, overflow | Stack overflow, dangling pointer to local |

Do not treat the heap as "infinite memory" or the stack as "tiny fixed memory." Both have limits and costs; the heap requires lifetime management, and the stack requires controlling call depth and frame sizes.

## 20. Dangling Pointers and Variable Lifetime

A pointer is valid only while the object it points to still exists and the memory remains accessible.

Invalid example:

~~~c
int *bad_pointer(void) {
    int local = 42;
    return &local; /* Returns address of a local variable about to end its lifetime */
}
~~~

When `bad_pointer` returns, `local`'s lifetime ends. The returned pointer is no longer valid to dereference; using it causes undefined behavior.

A valid pattern when the caller is responsible for freeing:

~~~c
#include <stdlib.h>

int *make_value(void) {
    int *value = malloc(sizeof(*value));
    if (value == NULL) {
        return NULL;
    }
    *value = 42;
    return value;
}
~~~

The caller must call `free` exactly once when the object is no longer needed. Another option is for the caller to pass a caller-owned buffer into the function to avoid dynamic allocation.

## 21. Inspecting Sections and Segments with ELF Tools

On Linux, after compiling `memory_layout`:

~~~bash
size memory_layout
readelf -S memory_layout
readelf -l memory_layout
nm -S --size-sort memory_layout
objdump -h memory_layout
~~~

Meaning:

- `size` summarizes text, data, and BSS sizes as defined by the tool.
- `readelf -S` displays section headers, including `.text`, `.rodata`, `.data`, and `.bss` if present.
- `readelf -l` displays program headers and the `PT_LOAD` segments used by the loader.
- `nm -S` lists symbols with sizes; `B`/`b` typically denotes BSS data, `D`/`d` initialized data, and `T`/`t` code, though letters depend on symbol type and format.
- `objdump -h` displays section headers.

A stripped executable may no longer carry a complete symbol table. That does not mean the code or data is absent; only metadata used by analysis tools was removed.

## 22. Inspecting Mappings of a Running Process

You can run a program long enough to inspect its memory map. For example, add a `sleep` at the end of the program or run a test app waiting for input, then view:

~~~bash
cat /proc/<PID>/maps
~~~

Replace `<PID>` with the actual process ID. Each line typically shows:

- Virtual address range.
- Access permissions such as `r-xp` or `rw-p`.
- Offset within the mapped file.
- Device and inode.
- Path of the mapped file, if any.

Example format:

~~~text
55a100000000-55a100001000 r--p 00000000 ... /path/memory_layout
55a100001000-55a100002000 r-xp 00001000 ... /path/memory_layout
55a100002000-55a100003000 r--p 00002000 ... /path/memory_layout
55a100003000-55a100004000 rw-p 00002000 ... /path/memory_layout
55a120000000-55a120021000 rw-p 00000000 00:00 0 [heap]
7ffd...-7ffd... rw-p 00000000 00:00 0 [stack]
~~~

Addresses in this example merely illustrate the format, not fixed locations. Actual mappings may show multiple lines for the executable and libraries; the heap may not appear under a single simple label if the allocator uses `mmap`; stacks of other threads may not be labeled like the main thread's stack.

## 23. Hands-on Exercise

Run on Linux or an environment with GCC/Clang and `binutils`:

1. Create `memory_layout.c` from the example in Section 14.
2. Compile with `-O0 -g` and run at least three times.
3. Record addresses of global, static local, automatic local, rodata array, and heap allocation.
4. Compare addresses across runs; explain the role of ASLR.
5. Use `size` to inspect text/data/BSS.
6. Use `readelf -S` to locate `.text`, `.rodata`, `.data`, and `.bss` sections.
7. Use `readelf -l` to inspect `PT_LOAD` segments and `R`/`W`/`X` permissions.
8. Keep the process running long enough to read `/proc/PID/maps` and identify the executable, heap, stack, and shared libraries.
9. Try changing the size of an uninitialized global array, recompile, and compare BSS size.
10. Try allocating a larger heap buffer, then inspect mappings; do not assume the allocator always uses `brk`.

### Analysis Questions

1. Why does BSS increase runtime memory size without necessarily increasing the executable file size correspondingly?
2. How does a static local variable differ from an automatic local variable in lifetime and storage region?
3. Why might a local variable not appear on the stack in optimized machine code?
4. Why can a heap allocation appear in an anonymous mapping instead of the `[heap]` region?
5. Why can processes running the same executable share code pages while keeping private data?
6. What costs does `fork` save by using copy-on-write?
7. Why does `exec` replace the process image yet potentially preserve certain file descriptors?
8. How do the `.bss` section and a `PT_LOAD` segment relate to each other?

## 24. Common Misconceptions

1. **Assuming every local variable resides on the stack:** the compiler can use registers or optimize variables away.
2. **Assuming static local variables reside on the stack:** they have static storage duration and persist for the lifetime of the program.
3. **Assuming BSS stores all zero bytes in the executable:** BSS is typically a `NOBITS` section and is zero-filled when constructing the memory image.
4. **Assuming the heap is a single contiguous range:** allocators can use `brk`, `mmap`, and multiple arenas.
5. **Assuming each process has separate physical addresses:** processes have separate virtual address spaces; physical pages may be shared.
6. **Assuming the stack always grows downward:** this is common, not a rule across every architecture.
7. **Assuming sections and segments are the same:** sections serve the linker/tools; program segments serve loader mapping.
8. **Assuming `.rodata` always holds every `const` object:** placement depends on compiler, linker, and relocations.
9. **Assuming `free` immediately returns RAM to the OS:** the allocator may retain blocks for reuse.
10. **Assuming ASLR fixes memory safety bugs:** ASLR only makes addresses harder to predict; it does not eliminate bugs.
11. **Assuming code is always loaded completely into RAM at startup:** demand paging can load pages on demand.
12. **Assuming `close` or `exec` immediately makes every shared mapping vanish:** mapping lifetime depends on processes, threads, and remaining references.

## 25. Key Takeaways

A process image is a virtual address space containing mappings that serve a program. Text typically holds machine code with read/execute permissions; rodata holds read-only data; `.data` holds initialized global/static variables; `.bss` holds zero-initialized static data and is typically zero-filled when the loader creates mappings. The heap serves dynamic allocation, while the stack holds function call state with a separate stack per thread.

ELF sections describe how the linker organizes contents; program segments such as `PT_LOAD` describe how the loader maps contents into a process. Heap and stack can change at runtime; libraries, `mmap`, TLS, and vDSO add further mappings. ASLR varies region locations; `fork` can use copy-on-write; `exec` replaces the process image with a new program.

**When analyzing an address or variable, ask what its lifetime is, who owns the memory, which section/segment it belongs to, and what permissions the mapping has.** This connects source code, executable, and memory state during program execution.
