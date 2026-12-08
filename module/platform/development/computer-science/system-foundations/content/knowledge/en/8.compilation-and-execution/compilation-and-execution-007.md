# ABI, Data Layout, and Compatibility Between Compiled Components

## Why Can Two Compiled Programs Still Be Incompatible?

A program can compile cleanly yet still fail to link with a library, fail to load on an operating system, or misbehave when calling another component. The cause usually lies in the binary contract that the components must follow.

During compilation, the compiler converts source code into machine code and object metadata. The linker combines object files and libraries; the dynamic loader loads the executable along with required libraries when the program starts. At every step, components must agree on how functions, data, symbols, addresses, registers, and calling conventions are represented.

The **Application Programming Interface (API)** describes the contract at the source-code level: function names, parameter types, return types, and usage rules. The **Application Binary Interface (ABI)** describes the contract at the binary level: how functions receive arguments, return results, lay out data in memory, name compiled symbols, link, handle exceptions, and interact with the runtime or operating system.

Two libraries can provide identical APIs yet have different ABIs. In that case, application source code can be recompiled against the new library, but an existing executable cannot necessarily use the new library without rebuilding.

This lesson belongs to the compilation and execution track of COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS. It connects source code, compiler, linker, loader, CPU architecture, and the operating system to explain why compiled components must adhere to a shared binary contract.

## What Does an ABI Include?

An ABI is not a single rule. It is a collection of conventions enabling compiled code to interoperate.

| ABI Component | Contract to Agree Upon | Consequence of Incompatibility |
|---|---|---|
| Calling convention | Whether arguments sit in registers or on the stack; which registers must be preserved; how results are returned | Function reads wrong arguments, corrupts registers or stack |
| Data types and sizes | Widths of integers, pointers, enums, booleans, and platform-specific types | Misreads/miswrites bytes or misinterprets values |
| Struct layout | Field order, padding, alignment, packing, bitfields | Fields sit at wrong offsets, overwriting data |
| Symbols and name mangling | Symbol names searched by the linker | Undefined symbol or calling the wrong function |
| Object format and relocation | ELF, PE/COFF, Mach-O; how symbols and relocations are represented | Linker/loader cannot read or properly process objects |
| Dynamic linking | SONAME, import/export, symbol versioning, search paths | Library not found or wrong version loaded |
| Exceptions and stack unwinding | Unwind metadata, exception runtime, rules for propagating exceptions across module boundaries | Crash, terminate, or corrupted stack unwinding |
| Runtime and resource management | Allocators, TLS, vtables, RTTI, ownership, and callbacks | Freeing with the wrong allocator, corrupted objects, or teardown crashes |
| OS conventions | System call ABI, TLS, signals, process startup, and kernel-user structures | Cannot run properly on target OS or environment |

A given system may define its ABI across multiple layers. For instance, on x86-64 Linux, the System V AMD64 ABI specifies calling conventions and many binary details; ELF specifies the object and executable format; and the Linux user-space ABI specifies how programs interact with the kernel. An executable generally must satisfy all relevant contracts.

### ABI Is Not Synonymous with API or Network Protocol

An API is a programming interface; an ABI is a machine-level interface. A network protocol is a contract for exchanging bytes between processes over a transport channel. The three concepts are related yet distinct in scope.

Examples:

- Two C++ modules sharing a header may agree on the API, yet still be incompatible if they differ in compiler ABI or standard library ABI.
- Two processes may use the same source-level API while exchanging data via JSON or Protocol Buffers; the serialization format is the wire data contract.
- Two ABI-compatible libraries can be swapped without recompiling the application, provided other conditions such as symbol versions, dependencies, and observable behavior are also met.

### Source Compatibility vs. Binary Compatibility

- **Source compatibility:** older source code still compiles against the new header/API.
- **Binary compatibility:** already-compiled executables or libraries continue linking and running against the new component without rebuilding.
- **Backward compatibility:** a newer version continues supporting older clients or binaries.
- **Forward compatibility:** an older component can work with clients or data from a newer version within designed bounds.
- **Behavioral compatibility:** observable behavior still meets the contract, even when API and ABI remain intact.

A change can preserve source compatibility while breaking binary compatibility. For instance, adding a field at the end of a public struct may allow old source code to recompile cleanly, yet an older executable still allocates the struct at the old size. If the new library writes to the newly added field, it may write past the client's allocated memory.

## Calling Conventions: How Two Sides Agree on Function Calls

A calling convention specifies how the caller and callee coordinate. The compiler relies on this convention when generating machine code for call sites and function bodies.

A calling convention typically defines:

- which arguments are passed in registers and which on the stack;
- whether the return value sits in a register or caller-provided memory;
- which registers the caller must preserve and which the callee must restore;
- which direction the stack grows and its required byte alignment;
- who is responsible for cleaning up stack arguments if used;
- how structs, vectors, floating-point values, variadic arguments, and large values are passed;
- how member functions, callbacks, and specially linked functions are invoked.

If caller and callee use different conventions, one side may read arguments from the wrong registers, corrupt the stack, or misinterpret the return value.

### Example: System V AMD64 Convention on x86-64 Linux

For ordinary integer/pointer functions, the first six integer or pointer arguments are typically passed in registers:

| Argument Index | Register |
|---|---|
| 1 | RDI |
| 2 | RSI |
| 3 | RDX |
| 4 | RCX |
| 5 | R8 |
| 6 | R9 |
| Subsequent | Stack per ABI rules |

Integer/pointer return values typically reside in `RAX`; floating-point results typically use `XMM0`. Actual rules also depend on argument types and classification. Structs may be split across registers or passed via memory depending on size and ABI classification.

Some registers are caller-saved (caller must save if still needed after the call), while others are callee-saved (callee must restore as specified). The stack pointer must meet alignment at ABI-defined points; on System V AMD64, the stack is 16-byte aligned at call boundaries per ABI rules, accounting for the return address pushed onto the stack.

These registers and rules apply specifically to System V AMD64. Windows x64, AArch64, and other ABIs use different register assignments, shadow space, alignment, and preservation rules. Do not generalize this register table to all CPUs or operating systems.

### Caller and Callee Coordination

Suppose the source code is:

~~~c
long add(long left, long right)
{
    return left + right;
}
~~~

The compiler can emit code for the caller to place `left` and `right` in ABI registers and jump to the function address. The callee reads the corresponding registers, computes the sum, and places the result in the ABI-designated return location.

If the caller's object file was compiled under one ABI and the callee's under another, both sides may share the symbol name `add` while interpreting registers differently. The linker may fail to detect this mismatch because symbol resolution generally does not verify every function's calling convention.

### Stack Frames and Alignment

Functions typically use the stack to hold the return address, local variables, saved registers, and temporary data. Compilers can build stack frames or optimize away the frame pointer; exact shapes are not uniform.

Alignment requires an object's address to be divisible by a specific value. For example, an 8-byte type may require an 8-byte aligned address. Alignment helps the CPU access data efficiently and meets architectural constraints. Certain vector or atomic instructions impose strict alignment requirements.

Casting a pointer to an unaligned address can invoke undefined behavior in C/C++, slow down execution, or raise a fault depending on architecture and emitted instructions. Do not assume all architectures handle unaligned accesses identically.

### Variadic Functions

Functions accepting a variable number of arguments, such as `printf`, follow special rules. Caller and callee must agree on how typed arguments are passed and how the variable argument list is traversed. Variadic functions generally lack sufficient runtime type information to catch every invalid call automatically.

For example, `printf("%d", value)` expects an argument matching `%d`. Passing an incompatible type can cause the function to read the wrong register or stack slot and trigger undefined behavior. The ABI defines how data is passed; the format string remains part of the function's API contract.

## Data Layout in Memory

The ABI specifies the size, alignment, and offsets of fields in structs, unions, and other data types. The compiler may insert padding bytes between fields or at the end of a struct to satisfy alignment. Padding carries no application meaning, yet affects `sizeof`, `offsetof`, struct passing, and binary formats if a program writes a struct directly to a file or network socket.

### Padding Example

~~~c
#include <stdint.h>
#include <stddef.h>

struct Record {
    uint8_t  kind;
    uint32_t count;
    double   value;
};
~~~

On a common ABI with 4-byte `uint32_t` alignment and 8-byte `double` alignment, the layout may be:

| Component | Example Offset | Size |
|---|---:|---:|
| `kind` | 0 | 1 byte |
| Padding | 1 | 3 bytes |
| `count` | 4 | 4 bytes |
| `value` | 8 | 8 bytes |
| Total struct size | 0–15 | 16 bytes |

`sizeof(struct Record)` is typically 16 on the assumed ABI. This is an illustrative example, not a universal guarantee across all compilers, architectures, or packing flags. The platform ABI governs actual alignment and layout.

You can inspect offsets and sizes using `sizeof` and `offsetof`:

~~~c
#include <stdio.h>
#include <stddef.h>
#include <stdint.h>

struct Record {
    uint8_t  kind;
    uint32_t count;
    double   value;
};

int main(void)
{
    printf("sizeof(Record) = %zu\n", sizeof(struct Record));
    printf("kind           = %zu\n", offsetof(struct Record, kind));
    printf("count          = %zu\n", offsetof(struct Record, count));
    printf("value          = %zu\n", offsetof(struct Record, value));
    return 0;
}
~~~

When two modules are built under the same ABI with the same struct definition, the compiler usually produces consistent layouts. However, if one side uses `#pragma pack`, different compiler flags, a different header version, or a different ABI, offsets can diverge. As a result, one side reads a field at an offset where the other stored a different field.

### Field Order, Alignment, and Packed Structs

Placing fields with larger alignment first can reduce padding. However, reordering fields in a public struct is an ABI break because field offsets change. Reorder fields only when you control all consumers and can rebuild them.

C provides `_Alignof` in corresponding standards; C++ provides `alignof`. An object's address must satisfy its type's alignment requirement. Compilers insert struct padding so fields begin at valid offsets and total struct size is typically a multiple of its largest field alignment.

Some compilers support `#pragma pack` or the `packed` attribute to reduce padding. These are compiler extensions, not portable standard C syntax. Fields may sit at unaligned offsets. On some architectures, direct access may be slow or invalid; the compiler may emit special access code. Packed structs are useful when describing specified binary layouts, though when decoding byte buffers, it is generally safer to validate lengths and copy or decode field by field.

Compiler flags can also affect the ABI: `-fshort-enums` can alter enum size, `-fpack-struct` alters field alignment, target options such as `-mabi` select binary conventions, and GCC's `-fabi-version` controls certain C++ ABI choices. Do not mix object files built with incompatible flags inside the same library.

### Unions, Bitfields, and Flexible Array Members

A `union` lets multiple members share storage. Union size is large enough to hold its largest member per ABI alignment rules. Both sides must agree on which member is active and how to interpret its bytes.

Bitfields such as `unsigned mode : 3;` have implementation- and ABI-dependent bit allocation: bit ordering within storage units, unit selection, padding, and signedness can vary. Avoid bitfields as a portable binary interchange format without a specific ABI specification.

A flexible array member at the end of a struct, such as `uint8_t data[];`, allows allocating a struct together with a variable-length payload. The header layout's ABI must still match; allocation code must add sizes while checking for overflow. Do not assume `sizeof(struct)` includes the payload.

### Enums, Booleans, Pointers, and Type Sizes

Not all types share the same size across platforms:

- `char` has size 1 byte by C definition, yet the number of bits per byte and signedness of plain `char` can be implementation-defined.
- `int`, `long`, and `long long` have minimum size requirements per the standard; the concrete ABI sets actual sizes.
- `size_t` represents object sizes and typically matches pointer width on common ABIs, though one should not assume all integer types have fixed widths.
- Enum size and representation in C can be implementation-defined; C++ can specify an underlying type for `enum class`.
- Pointers depend on architecture and ABI; pointers cannot be assumed to be fixed 32-bit integers.
- `wchar_t`, `time_t`, `off_t`, and OS typedefs can differ across platforms or build configurations.

Two common 64-bit data models:

| Data Model | `int` | `long` | Pointer | Common Examples |
|---|---:|---:|---:|---|
| LP64 | 32-bit | 64-bit | 64-bit | 64-bit Linux/Unix |
| LLP64 | 32-bit | 32-bit | 64-bit | 64-bit Windows |

Thus, a struct containing a `long` field can differ in size between 64-bit Linux and 64-bit Windows even though both use 64-bit pointers. When an ABI must span platforms, choose fixed-width types such as `uint32_t` and `int64_t` for fixed-size fields; use `size_t` or pointer-sized integers only when the contract intentionally tracks address width.

### Endianness

Endianness defines the byte order of multi-byte values in memory:

- Little-endian: the least significant byte resides at the lowest address.
- Big-endian: the most significant byte resides at the lowest address.

The 32-bit value `0x12345678` is stored as distinct bytes:

| Increasing Address | Little-Endian | Big-Endian |
|---|---|---|
| byte 0 | `0x78` | `0x12` |
| byte 1 | `0x56` | `0x34` |
| byte 2 | `0x34` | `0x56` |
| byte 3 | `0x12` | `0x78` |

Within a single process, native modules typically run on the same CPU and share native endianness. However, when writing raw structs to files, sharing memory with a device, or sending bytes over a network, endianness becomes part of the data format. Internet protocols typically specify network byte order as big-endian for multi-byte numeric fields; convert using appropriate functions such as `htonl`/`ntohl` where supported.

Do not send `sizeof(struct)` raw bytes directly over a socket assuming the receiver shares an identical layout. Serialize each field explicitly according to a defined wire format, validate lengths, and convert byte order explicitly.

## Symbols, Object Files, and Linking

The compiler typically emits object files containing machine code, data, symbols, and relocations. The linker combines object files and libraries, resolves references among symbols, and produces an executable or shared library.

A symbol is the name the toolchain uses to reference a function, variable, or exported entity. An object file might define a symbol for `calculate` and carry an unresolved reference to `log_message`. The linker locates the matching definition in another object file or library.

Binary symbol names do not necessarily match source-level names. In C++, the compiler typically performs name mangling to encode namespaces, class names, function names, and parameter types into the symbol. This permits multiple overloaded functions with the same source name to have distinct symbols.

~~~cpp
namespace math {
    int add(int left, int right);
    double add(double left, double right);
}
~~~

Both overloads share the source name `add`, yet the compiler emits distinct symbols. Name mangling rules depend on compiler and platform ABI. GCC and Clang on many Unix systems typically follow the Itanium C++ ABI; MSVC uses its own convention. One cannot assume C++ symbols from one toolchain are compatible with another toolchain.

### C Linkage and `extern "C"`

C++ allows declaring functions with C language linkage:

~~~cpp
extern "C" int plugin_init(int version);
~~~

This requests C-style symbol linkage, avoiding C++ name mangling for that function. It is a common technique for building more stable plugin interfaces or FFI boundaries.

However, `extern "C"` does not automatically make an entire ABI portable. Calling conventions, type sizes, struct layouts, symbol visibility, exceptions, allocators, and ownership rules must still align. Nor should one pass C++ classes, templates, STL containers, or exceptions across a C linkage boundary expecting different compilers to understand them identically.

### Object Formats and Relocations

Operating systems and toolchains use different object formats:

- ELF is common on Linux and many Unix systems.
- PE/COFF is used on Windows for objects, executables, and DLLs.
- Mach-O is used on macOS and Apple operating systems.

Relocations provide information for the linker or loader to patch reference addresses when combining objects or loading a program. For shared libraries, actual addresses may be determined only when the loader places the library in the process's address space. Position-independent code (PIC) allows library code to execute even as load addresses vary.

If an object file has the wrong format or architecture, the linker typically reports an invalid file format or incompatible architecture error. If a symbol is missing, the error may be `undefined reference` at link time or `undefined symbol` at load/run time.

### Inspecting Symbols and Object Files

On Linux, common tools include:

~~~bash
file app
readelf -h app
readelf -Ws libexample.so
nm -D --defined-only libexample.so
objdump -T libexample.so
~~~

- `file` identifies format and architecture.
- `readelf -h` displays the ELF header, class, endianness, and machine.
- `readelf -Ws` lists ELF symbols.
- `nm -D` inspects the dynamic symbol table.
- `objdump -T` displays dynamic symbols and related metadata.

On Windows you can use `dumpbin /EXPORTS` and `/DEPENDENTS`; on macOS you can use `otool` and `nm`.

## Static Linking and Dynamic Linking

Static linking embeds needed library code into the executable at link time. The executable typically has fewer runtime dependencies on that shared library, though the file can be larger and library patches generally require relinking or re-releasing the executable.

Dynamic linking lets the executable reference a shared library loaded at runtime. Multiple processes can share library code pages in RAM; libraries can be updated independently if ABI compatibility is maintained and the loader finds a matching version.

| Criterion | Static Linking | Dynamic Linking |
|---|---|---|
| Library component | Code embedded into executable at link time | Library loaded at runtime |
| Executable size | Usually larger | Usually smaller |
| Library updates | Usually requires relinking/re-releasing executable | Can update library independently if ABI-compatible |
| Runtime dependencies | Fewer shared library dependencies | Must locate the right shared library |
| Code sharing in RAM | Executables may carry private code copies | Can share code pages of the same library |
| Risk | Old binaries may retain vulnerable library code | Swapping an ABI-incompatible library can break the program |

Static linking does not eliminate all dependencies: executables can still depend on the kernel ABI, devices, configuration, or other libraries unless fully statically linked. Dynamic linking does not automatically make software safer either; update benefits depend on versioning and deployment discipline.

### Shared Libraries on Linux: SONAME

A shared library typically has a versioned real filename, for example:

~~~text
libexample.so.2.4.1
~~~

It may have symbolic links:

~~~text
libexample.so.2 -> libexample.so.2.4.1
libexample.so -> libexample.so.2
~~~

- `libexample.so.2.4.1` is the concrete library file.
- `libexample.so.2` is typically the SONAME recorded as a dependency by executables.
- `libexample.so` is typically used when linking from source and belongs to development packages.

The SONAME indicates the major ABI version of the library under release policies. When making an ABI-incompatible change, developers typically increment the major SONAME so older executables do not accidentally load a newer ABI-incompatible library.

SONAME alone does not prove two library releases are compatible. Maintainers must enforce ABI rules and test changes; a library can still break ABI while keeping the same SONAME if release hygiene fails.

### How Does the Dynamic Loader Find Libraries?

An ELF executable can list dependencies in its dynamic section. The loader searches for shared libraries according to platform rules, considering `RPATH`/`RUNPATH`, environment variables such as `LD_LIBRARY_PATH`, the linker cache, and default directories. Exact ordering and details depend on loader, ELF tags, secure-execution mode, and system configuration.

~~~bash
readelf -d ./app
ldd ./app
ldconfig -p
~~~

`readelf -d` inspects the dynamic section and dependencies. `ldd` shows the libraries the loader expects to use in the current environment; run `ldd` only on trusted binaries because some implementations can execute code within the binary. `ldconfig -p` inspects the system-managed library cache.

Do not fix every error by indiscriminately adding directories to `LD_LIBRARY_PATH`. A misplaced search path priority can cause a program to load a same-named library with the wrong ABI. For packaged applications, manage runtime dependencies and library paths deliberately.

### Symbol Versioning

Some ABIs, notably ELF on GNU/Linux, support symbol versioning. A shared library can export distinct versions of a symbol to stay compatible with previously linked executables.

For example, an older executable might request `function@LIBEXAMPLE_1.0`, while a newer executable requests `function@LIBEXAMPLE_2.0`. The library can provide both versions if maintainers keep them. This is a useful mechanism for system libraries, though it does not replace ABI testing and explicit versioning policies.

## C++ ABI and Library Boundaries

C++ introduces features that make its ABI more complex than a simple set of C functions: overloads, templates, class layout, virtual dispatch, RTTI, exceptions, name mangling, and the standard library.

### Class Layout and Vtables

A class can have base classes, members, virtual functions, virtual inheritance, and padding. The ABI defines object layout, subobject offsets, virtual table (vtable) representation, virtual call dispatch, and base/derived pointer adjustments.

~~~cpp
class Base {
public:
    virtual int value() const;
    int id;
};

class Derived : public Base {
public:
    int value() const override;
    double score;
};
~~~

A `Derived` object can contain the `Base` subobject, its own fields, and metadata required for virtual dispatch under the ABI. If two modules disagree on layout or vtable format, virtual calls may jump to wrong addresses or read wrong fields.

Do not treat C++ class layout as a stable binary data format across compilers. For durable plugin ABIs, prefer opaque handles and C functions instead of requiring plugins to allocate or directly access internal classes.

### Templates and Inline Functions

Templates are typically instantiated on the consumer side. Inline functions may be inlined directly into callers by the compiler. Consequently, changing a template or inline function in a header can leave previously built modules running old logic while new modules use the new logic.

A library can preserve the ABI of exported symbols while still changing behavior when clients rebuild with updated headers. To manage this, clearly distinguish header-only APIs from binary interfaces supplied by the library.

### Exceptions, RTTI, and the Standard Library

Throwing C++ exceptions across shared library boundaries requires both sides to agree on the exception ABI, runtime, unwind metadata, and type-information management. If compilers or runtimes differ, stack unwinding may be unsafe.

Types such as `std::string`, `std::vector`, `std::map`, `std::function`, or smart pointers depend on the ABI of the standard library, allocator, and compiler. In GNU `libstdc++`, the dual-ABI option once produced two ABIs for certain types, visible in symbol names containing `std::__cxx11`. Two sides can use identical source-level types yet fail to link if built with different ABI choices.

Avoid passing STL containers, exceptions, or runtime-allocated objects across plugin boundaries unless compiler, standard library, runtime, and allocator are strictly controlled on all sides.

### Allocators and Ownership

A common ABI bug happens when one module allocates memory and another frees it using a different allocator. Two runtimes may use distinct heaps, metadata, or alignment rules. Calling `free` or `delete` on the wrong side can cause heap corruption, crashes, or memory leaks.

A safe plugin rule is that whichever component allocates an object should provide the corresponding deallocation function. For example, if a library provides `engine_create`, it should also provide `engine_destroy`. Clients should not directly call `delete` on internal library objects.

Similarly, define explicitly who owns buffers, callback contexts, and object handles; when data becomes invalid; whether callbacks can be invoked concurrently; and whether teardown functions can be called from other threads. Ambiguous ownership is an API flaw, and across binary boundaries it becomes a real ABI hazard.

## Designing Stable ABIs with C Interfaces

C ABIs are commonly used as boundaries across languages and compilers because they are simpler than C++ ABIs. Nevertheless, a durable C ABI must still specify data types, layouts, calling conventions, symbol exports, ownership, and versioning.

### Prefer Opaque Handles

Rather than exposing the library's internal struct layout to clients, declare an incomplete type:

~~~c
#include <stdint.h>

struct engine;

int32_t engine_create(struct engine **out_engine);
int32_t engine_process(struct engine *engine,
                       const uint8_t *input,
                       uint32_t input_size);
void engine_destroy(struct engine *engine);
~~~

The client holds only a pointer to `struct engine` and never accesses internal fields. The library allocates, manages, and frees the object itself. Internal layout can evolve without making clients dependent on field offsets.

The contract should explicitly state:

- `engine_create` returns a library-owned handle and `engine_destroy` must be called to free it;
- `input` is borrowed only for the duration of `engine_process`, if that is the chosen rule;
- which error codes functions may return and how to query error details;
- whether functions are thread-safe or require external locking;
- whether handles may be used after destruction;
- whether the library retains input pointers or invokes callbacks asynchronously.

This example uses `uint8_t` and `uint32_t` to fix data widths. Buffer size is bounded by `uint32_t` per contract; handling larger buffers would require redesigning the length type or adding a new versioned function. Do not pass C++ structs or STL types across this interface.

### Do Not Propagate Exceptions Across C Boundaries

If the internal implementation uses C++, C-exported functions should catch exceptions and translate them into error codes:

~~~cpp
#include <stdint.h>
#include <new>

extern "C" int32_t engine_process(
    engine *handle,
    const uint8_t *input,
    uint32_t input_size)
{
    try {
        return handle->process(input, input_size);
    } catch (const std::bad_alloc &) {
        return ERROR_NO_MEMORY;
    } catch (...) {
        return ERROR_INTERNAL;
    }
}
~~~

This is a skeleton example assuming `engine` and error codes are defined in the implementation. Validate handles, pointers, sizes, and state before use. All exceptions must be caught inside the module before returning across a C ABI. Error codes must be stably defined and not depend on unspecified enum layouts.

### Size- and Version-Tagged Structs

When passing many options, you can use a struct with `size` and `version` fields:

~~~c
#include <stdint.h>

struct engine_options_v1 {
    uint32_t size;
    uint32_t version;
    uint32_t worker_count;
    uint32_t flags;
    uint64_t timeout_ns;
};

int32_t engine_create_with_options(
    const struct engine_options_v1 *options,
    struct engine **out_engine);
~~~

The client initializes `size` to `sizeof(struct engine_options_v1)` and `version` to `1`. The library validates the pointer, minimum size, and supported version, and reads only fields within the valid region reported by the client.

If a later version appends fields at the end, the newer library can read them when `size` is large enough; for older clients, it uses defaults. If the library writes data into a client-allocated struct, it must respect the client-provided `size` and not write out of bounds. Document clearly which fields are mandatory, which have defaults, and how unsupported versions are handled.

The size/version pattern helps only when both sides enforce size checks. It does not magically make arbitrary struct edits compatible. Never insert fields in the middle, change types of existing fields, or alter alignment of a public struct if preserving the old ABI.

### Ownership and Buffer Conventions

A stable binary API must clearly define:

| Resource | Questions to Answer |
|---|---|
| Handle | Who creates and destroys it? Can handles be copied? |
| Input buffer | Does the library borrow it during the call or retain it after return? |
| Output buffer | Who allocates and frees it? Is there a dedicated release function? |
| String | Is encoding UTF-8 or something else? Is it null-terminated? |
| Callback | Can it run concurrently, after the original call returns, or from another thread? |
| Error | Fixed error codes, error objects, or detail query functions? |
| Thread safety | Which functions are safe for concurrent calls on the same handle? |
| Version | How to query runtime version and supported capabilities? |

If a library returns a pointer to an internal buffer, specify how long that pointer remains valid. A subsequent call might overwrite the buffer; a client holding the pointer too long could read stale data.

### Controlled Symbol Exports

A library should export only symbols belonging to its public ABI. Internal symbols can be given hidden visibility or filtered via export maps/definition files. This reduces the ABI surface to maintain and avoids accidentally turning internal helpers into long-term contracts.

On Windows, DLLs commonly control exports via `__declspec(dllexport)` or `.def` files; clients link against import libraries or load dynamically. On ELF, visibility attributes or version scripts can be used. On Mach-O, the linker provides options to control symbol exports. Syntax and tools vary, yet the goal is identical: keep the public surface explicit.

## FFI: Calling Across Language Boundaries

A Foreign Function Interface (FFI) allows one language to call functions or access data defined in another language. FFI is safe only when both sides agree on the ABI and type marshaling.

Examples:

- Python uses `ctypes` or `cffi` to call C shared libraries.
- Rust uses `extern "C"` and `#[repr(C)]` to interoperate with a C ABI.
- Java offers JNI or the Foreign Function and Memory API to invoke native code.
- C# provides P/Invoke to call functions in DLLs or shared libraries.
- C/C++ can call libraries written in Rust, Go, or other languages if those libraries expose a compatible C ABI.

Do not treat any language's default internal ABI as stable. For instance, Rust's default ABI is not a long-term compatibility contract; for standard native interop, declare a C ABI and matching layout. In Rust, `repr(C)` governs C-compatible layout on marked types, while `extern "C"` governs function calling convention. Both must be applied appropriately.

FFI must also respect lifetimes, ownership, thread affinity, exceptions/panics, and callbacks. An ABI-valid pointer can still point to freed memory; FFI cannot automatically enforce every safety invariant of the source language.

## Versioning and ABI Evolution

A library needs a clear policy on which changes are allowed in patch, minor, and major releases. Semantic Versioning is a useful convention, but is meaningful only when maintainers clearly specify which ABI guarantees are upheld.

### Changes That Commonly Break ABI

The following changes carry a high risk of breaking binary compatibility:

- changing calling conventions or how arguments/results are passed;
- changing exported return types or parameter types;
- changing symbol names or name mangling;
- removing public symbols or changing visibility;
- changing offsets, alignment, size, or field order of public structs/classes;
- adding fields to a struct allocated directly by older clients, especially when the library writes to the new fields;
- changing class layout, base classes, virtual functions, or vtables;
- changing underlying enum types or sizes;
- changing exception ABI, allocators, or runtime ownership;
- changing major SONAME or requiring incompatible runtime dependencies.

Even if a change leaves symbol names unchanged, it can still break the ABI. The linker generally checks names and partial metadata, not full agreement on argument interpretation or object layout.

### Changes That Can Preserve ABI Under Proper Design

Certain changes can stay compatible if anticipated by the initial design:

- adding new symbols without deleting or changing existing symbols;
- adding a new API instead of mutating an old signature;
- appending fields to a versioned struct when both sides enforce size/version checks;
- adding enum values if the ABI and clients handle unknown values gracefully;
- modifying internal implementation without altering the observable contract;
- optimizing code or refactoring private structures not exposed in the public ABI.

No universal checklist applies to every platform. For example, appending a field to a struct may be compatible in a specific versioned protocol, yet incompatible if the struct is passed by value, embedded in another struct, or allocated by old clients at the old size while the new library writes the entire struct.

### Shared Library Versioning

On Linux, projects can use SONAME to denote the major ABI and maintain matching runtime symlinks. Build systems like CMake can declare `VERSION` and `SOVERSION` for shared libraries; exact packaging depends on project and distribution.

A simple policy:

- patch releases fix bugs while preserving ABI;
- minor releases add new symbols/APIs without breaking existing ABI;
- major releases may break ABI and bump the major SONAME.

A policy has value only when verified. Do not bump version numbers merely to satisfy release checklists; run actual ABI comparisons and test against clients compiled from earlier releases.

### Plugin ABIs

Applications supporting plugins often outlive a single compiler or runtime version. A plugin interface should therefore be designed as a public contract:

- use C linkage and fixed-width types;
- use opaque handles instead of public class layouts;
- export a stable entry point to retrieve an API table;
- include version and size fields in the API table;
- provide create/destroy functions within the same module;
- define callbacks, thread safety, ownership, and shutdown order;
- never let exceptions or panics cross the boundary;
- specify host-plugin compatibility policies.

If the host unloads a plugin while plugin callbacks or objects are still active, the process may jump into unmapped code. APIs must therefore unregister callbacks, wait for active tasks to finish, and destroy objects before unloading.

## Testing and Checking ABI in Release Workflows

Source-level tests cannot catch every ABI break. A library might build cleanly against updated headers yet crash older executables at runtime. Combine symbol checks, ABI diffs, and running binaries built from prior versions.

### Verification Workflow

1. Archive public headers, shared libraries, and build artifacts of the previous release.
2. Build the new release with the target architecture, toolchain, and configuration.
3. Compare exported symbols, symbol versions, SONAME, and dependencies.
4. Run an ABI diff tool to detect changes in types, fields, function signatures, and symbols.
5. Link a new client against the new library to verify source/API compatibility.
6. Run a client compiled from the old release against the new library to verify backward binary compatibility.
7. Test FFI/plugins using clients built with supported toolchains.
8. Run tests across supported architectures, operating systems, and data models.
9. Verify ownership, allocators, callbacks, exception boundaries, and unload/reload cycles.
10. Release only once ABI changes have been classified, documented, and properly versioned.

### Linux Tools

| Tool | Purpose |
|---|---|
| `file` | Identifies binary architecture and format |
| `readelf` | Inspects ELF headers, sections, symbols, relocations, and dynamic section |
| `nm` | Lists symbols in object files or libraries |
| `objdump` | Displays disassembly, symbols, and object metadata |
| `ldd` | Displays shared library dependencies the loader expects to use |
| `abidiff` | Compares ABIs between two ELF library/executable versions in the libabigail ecosystem |
| `abi-dumper` and `abi-compliance-checker` | Generates and compares ABI reports in certain Linux workflows |

Example binary and symbol checks:

~~~bash
file ./app
readelf -h ./app
readelf -d ./app
nm -D --defined-only libexample.so
readelf -Ws libexample.so
~~~

With libabigail installed, you can compare two library versions:

~~~bash
abidiff old/libexample.so new/libexample.so
~~~

Tool outputs must be interpreted alongside the project's ABI policy. Tools can detect type or symbol changes within available metadata, yet do not prove application logic is correct, catch every ownership bug, or replace runtime testing.

### Build-Time Layout Checks

For public structs, static assertions can catch unintended layout changes:

~~~c
#include <stddef.h>
#include <stdint.h>

struct packet_header {
    uint16_t type;
    uint16_t flags;
    uint32_t length;
};

_Static_assert(sizeof(struct packet_header) == 8,
               "packet_header ABI size changed");
_Static_assert(offsetof(struct packet_header, length) == 4,
               "packet_header ABI offset changed");
~~~

These assertions must be scoped to the target ABI. When building across architectures with differing layouts, use target-specific assertions or per-ABI tests. Do not force one platform's layout onto every platform unless the contract requires it.

## Common Compatibility Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `undefined reference` at link time | Missing symbol, mangling mismatch, library not linked | `nm`, `readelf -Ws`, linkage, and library order |
| `undefined symbol` at runtime | Shared library lacks a symbol required by the executable | `readelf -d`, `readelf -Ws`, SONAME, and library version |
| `wrong ELF class` or wrong machine | Mixing 32/64-bit binaries or incompatible architectures | `file`, ELF header, compiler target |
| Function call succeeds but arguments are wrong | Calling convention or parameter type mismatch | Headers, compiler flags, ABI target, and disassembly |
| Struct fields hold nonsensical values | Offset, padding, packing, or type size mismatch | `sizeof`, `offsetof`, alignment, and headers on both sides |
| Crash on `free`/`delete` | Memory allocated and freed by different allocators/runtimes | Ownership contract and destroy/release functions |
| Crash on virtual call | Class layout, vtable, or compiler ABI mismatch | Compiler, standard library, class hierarchy, and symbols |
| Exception calls `terminate` | Incompatible exception/unwind runtime or exception crossing boundary | Catch exceptions inside module, check runtime and unwind metadata |
| Plugin fails to load | Wrong exported symbol, object format, architecture, or dependencies | `file`, `readelf`, loader logs, and symbol tables |
| Runs on build machine but fails elsewhere | Loader resolves a different library, SONAME/dependency, or OS ABI mismatch | `ldd`, search paths, package versions, and runtime environment |

### Example: Library Upgrade Breaking Old Clients

Suppose version 1 defines a public struct:

~~~c
struct image_info {
    uint32_t width;
    uint32_t height;
};
~~~

An old client compiles and allocates exactly 8 bytes for the struct. Version 2 adds a field:

~~~c
struct image_info {
    uint32_t width;
    uint32_t height;
    uint64_t stride;
};
~~~

Client source code rebuilt against the new header works fine. However, the old executable still allocates only 8 bytes. If the version 2 library writes `stride` into the struct without knowing the size supplied by the client, it writes past the allocation and can corrupt adjacent data.

Safer designs:

- use opaque handles and getter functions so clients do not depend on layout;
- preserve `struct v1` and introduce `struct v2` with a new API;
- use `size`/`version` fields and read/write only the agreed portion;
- provide create/destroy functions and copy data into caller-supplied buffers with explicit capacity.

This is why header changes and ABI changes must be evaluated separately. Rebuilding everything from source can mask compatibility breaks that users of precompiled binaries still hit.

## Compatibility Scope: CPU, OS, and Runtime

An ABI is tied to a specific combination of CPU architecture, operating system, object format, calling convention, compiler ABI, and runtime. A Linux x86-64 shared library cannot natively be loaded on Windows x64 or Linux AArch64 merely because the source code is identical.

When distributing binaries, specify:

- minimum CPU architecture and instruction set extensions;
- operating system and system ABI version;
- object format and dynamic loader;
- calling convention and data model;
- compiler runtime and standard library versions;
- shared library dependencies and symbol versions;
- alignment, endianness, and CPU feature requirements;
- support policy for older client versions.

Cross-compilation builds binaries for a target different from the host. The compiler, linker, and sysroot must all describe the target ABI. Mixing host headers or linking host libraries can yield a build that compiles cleanly yet fails on the target device.

Containers do not automatically solve every ABI issue. Containers typically share the host kernel; an image carries its own user-space libraries, yet must still match the CPU architecture, kernel ABI, and host interfaces the application relies on. An x86-64 image does not run natively on an ARM64 CPU without matching binaries or an emulation/translation layer.

## Key Takeaways

An ABI is the binary contract between compiled components. It encompasses calling conventions, data types, layout and alignment, symbol naming, object formats, linking, runtime, exceptions, and OS conventions. Matching APIs do not guarantee matching ABIs; a clean build does not guarantee old binaries will work with a new library.

Struct layout depends on padding, alignment, data model, and ABI. Pointers, `long`, enums, bitfields, and endianness cannot be assumed identical across platforms. Never send raw native structs over a network as a portable wire format; serialize according to an explicit specification.

Dynamic linking enables library sharing and updates, yet requires disciplined management of SONAMEs, symbol versions, and dependencies. C++ ABIs further depend on name mangling, class layout, vtables, exceptions, the standard library, and allocators. For plugins or FFI, C interfaces, opaque handles, fixed-width types, explicit ownership, and size/version-tagged structs generally create more durable boundaries.

To preserve binary compatibility, run ABI diffs, verify symbol exports, check layouts and loader dependencies, and test older executables against the newer library. Specify target CPU, OS, compiler ABI, and runtime prior to release. Versioning is an engineering commitment verified by tools and tests, not merely a version number.
