# Binary Incompatibility When Changing Architectures or Contracts

## 1. Why Can Two Components That "Understand the API" Still Fail to Run Together?

Two software components can agree on the business meaning of a function yet still fail to call one another at the binary level. One side may pass arguments in registers while the other reads them from the stack; one side may expect a structure's first field at offset 8 while the other puts it at offset 4; one generates machine code for one CPU architecture while the other runs on a different architecture. In such cases, source code or API documentation may appear compatible, yet the produced binaries no longer follow the same contract.

An **ABI (Application Binary Interface)** is the set of binary-level conventions allowing compiled components to interact. An ABI can specify calling conventions, argument passing and value return rules, data layouts, alignment, symbol naming, object formats, linking/loading rules, exceptions/unwinding, TLS, and platform-dependent details.

**Binary incompatibility** occurs when a binary built against one contract no longer matches the component, runtime, library, operating system, or architecture with which it interacts. Either changing machine architecture or changing the ABI contract can trigger failures, even if source code has not changed.

This lesson belongs to the **ABI and Interoperability** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring program and software runtimes in general, independent of any programming language. The focus is on understanding why binaries depend on architecture and ABI, recognizing breaking changes, and choosing approaches for versioning, packaging, rebuilding, or building stable boundaries.

| Term | Meaning |
|---|---|
| **API** | Source-level contract or logical interface used by callers |
| **ABI** | Binary-level contract among caller, callee, runtime, libraries, and OS |
| **ISA** | Instruction set a CPU can execute |
| **Calling convention** | Rules for passing arguments, returning results, using registers and stack, and preserving state |
| **Data layout** | How fields are arranged in memory, including offsets, size, and alignment |
| **Object format** | Format of object, executable, and shared library files |
| **Symbol** | Identifier name of a function or data at the linker/loader level |
| **Binary compatibility** | Ability of an already-built binary to continue interacting/running correctly with a newer environment or component |
| **Wire protocol** | Contract representing data exchanged across processes/machines, independent of RAM layout if designed properly |
| **Rebuild** | Recompiling a binary from source for a new target ABI/architecture |

**An ABI is not an ISA.** An ISA describes which instructions the CPU understands; an ABI describes the conventions under which binaries use instructions and exchange data. Two CPUs can share an ISA while using different ABIs; one ABI can have variants across OSes, compilers, or deployment targets.

## 2. Distinguishing API, ABI, ISA, and Wire Protocols

Four related concepts answer distinct questions:

| Concept | Question | Example |
|---|---|---|
| **API** | How does a developer write source code calling a component? | Function `open_resource(path)` and public parameter types |
| **ABI** | How do binaries invoke functions, pass data, and link symbols? | Register/stack conventions, struct layout, symbol naming |
| **ISA** | Which instructions does the CPU execute? | x86-64, AArch64, RISC-V |
| **Wire protocol** | How do processes/machines encode and exchange messages? | Header length, field encoding, byte order, version |

An API can stay identical while the ABI changes if the compiler alters struct passing or layouts. An ABI can stay identical while internal implementation is optimized. A wire protocol can remain compatible across two different architectures if data is serialized in a format independent of memory layout.

### 2.1. Source Compatibility Is Not Binary Compatibility

A change might prevent old source from compiling while old binaries continue running against the new library if the ABI was preserved. Conversely, source code may still compile after a compiler upgrade while the new binary becomes incompatible with old plugins if the ABI changed.

### 2.2. A Stable API Does Not Guarantee a Stable ABI

A library may keep function names and API documentation unchanged yet alter:

- Calling convention.
- Sizes or layouts of public data types.
- How structs are passed by value.
- Symbol mangling.
- Exception mechanisms or runtime type information.
- Symbol versions or runtime dependencies.

Therefore, assessing compatibility requires verifying the binary contract, not merely comparing headers or API docs.

### 2.3. A Stable ABI Does Not Guarantee a Stable Wire Protocol

Two processes using the same ABI can still send incompatible messages if schemas or encodings change. Conversely, two processes on different architectures and ABIs can communicate over a compatible wire protocol. Never rely on RAM struct layouts as a default wire format.

## 3. CPU Architecture and Generated Binaries

### 3.1. ISA Determines Executable Instructions

Compilers or assemblers emit instructions for a target architecture. Binaries contain instructions the target CPU must understand. A binary built for one ISA does not automatically run on another ISA.

Examples:

- x86-64 binaries contain x86-64 architecture instructions.
- AArch64 binaries contain 64-bit ARM architecture instructions.
- RISC-V binaries depend on the base ISA and selected extensions.

A CPU of a different architecture may not understand instructions in a binary. Separate binary builds, a translation/emulation layer, or a runtime executing an intermediate format is required.

### 3.2. Same Architecture Family Can Still Have Different Features

Two CPUs sharing a base ISA may support different extension sets. A binary built requiring newer SIMD or instruction extensions may hit illegal instruction faults on machines lacking those features.

Widely distributed applications may:

- Build for a lowest-common-denominator baseline ISA.
- Probe CPU features and select an appropriate implementation.
- Bundle multiple code paths or multiple binaries.
- Use dynamic dispatch based on feature detection.

Do not assume every CPU carrying the same architecture name supports the same extensions.

### 3.3. Word Size and Pointer Width

32-bit and 64-bit architectures typically differ in pointer size and may differ in platform-dependent primitive widths. This impacts:

- Size of structs containing pointers.
- Offsets of subsequent fields.
- Integer sizes used to hold addresses.
- Calling conventions and value return mechanisms.
- Address space size.
- Binary interfaces with system libraries.

Do not truncate 64-bit pointers to 32 bits or serialize memory addresses to reuse across processes or architectures.

## 4. Endianness, Alignment, and Data Layout

### 4.1. Endianness

Endianness defines the byte order of multi-byte values in memory:

~~~text
Value 0x12345678

Big-endian:
    12 34 56 78

Little-endian:
    78 56 34 12
~~~

If two binaries exchange raw memory or write structs directly to files, endianness differences cause misinterpretation. Wire protocols should define an explicit byte order, such as network byte order, instead of relying on native representations.

### 4.2. Alignment

A CPU/ABI may require data types to reside at addresses divisible by an alignment value. Compilers may insert padding between fields or at the end of structs to meet these requirements.

~~~text
struct Example:
    uint8  kind
    uint64 value
    uint16 flags
~~~

The layout may include padding between `kind` and `value`, as well as tail padding. Exact sizes and offsets depend on ABI, compiler options, packing directives, and alignment rules.

### 4.3. Changing Fields Can Change Layout

Adding fields, reordering fields, changing types, or altering packing can change:

- Struct `sizeof`.
- Struct `alignof`.
- Field offsets.
- Whether the struct passes in registers or on the stack.
- How callers allocate and callees read memory.

An older binary may allocate an object under the old layout while a newer library reads using the new layout, leading to misread fields or out-of-bounds accesses.

### 4.4. Padding Is Not Stable Data Space

Padding may contain indeterminate bytes or vary across compilers and builds. Do not compare structs via raw byte comparisons unless padding is normalized; nor write raw structs as a durable storage format.

## 5. Calling Conventions: Caller and Callee Must Agree

The calling convention defines how a function is called at the machine level:

- Which registers or stack locations hold arguments.
- Whether return values reside in registers or caller-allocated memory.
- Which registers are caller-saved vs. callee-saved.
- Stack alignment and stack-frame management rules.
- How structs, vectors, floating-point, and variadic arguments are passed.
- How return addresses, unwind metadata, and exception propagation work.

### 5.1. How Mismatches Cause Failures

Suppose the caller puts the first argument in register A, while the callee reads it from register B. Both binaries may be valid individually, yet when combined, the callee receives garbage values.

Another mismatch happens when the caller expects the callee to preserve register X, yet the callee overwrites it. The caller keeps using the stale value in X and produces wrong results in an unrelated place.

### 5.2. Return Values and Hidden Parameters

Some ABIs return small structs in registers and large structs via caller-allocated memory passed with an extra hidden pointer. If caller and callee disagree on the rule, stack/register state shifts and results become invalid.

### 5.3. Variadic Functions

Functions accepting variable argument counts may use special rules for register and stack arguments, especially for floating-point values. If caller and callee disagree on the variadic ABI, data can be misread even when argument types look right superficially.

### 5.4. Calling Conventions Can Be Part of the Public API

Plugin libraries, callbacks, or FFI interfaces must publish exact calling conventions. Never assume one compiler's default convention matches another compiler's or the OS convention.

## 6. Platform-Dependent Data Types and Layouts

Some types have ABI-dependent sizes or representations:

| Type/Property | Why It May Differ |
|---|---|
| Pointer/reference | Depends on address width and ABI |
| `long` or native integer types | Size depends on platform data model |
| `size_t` | Designed to represent sizes/lengths matching the address space |
| Enum | Size may depend on compiler options/ABI |
| `bool` | Representation and alignment depend on ABI/language contract |
| Floating-point | Passing rules, alignment, representation, and calling conventions |
| Vector/SIMD types | Specialized alignment and register-class requirements |
| Function pointers | Representation/calling conventions may differ from data pointers |

### 6.1. ILP32, LP64, and LLP64 Data Models

Systems commonly use these data models:

| Data Model | `int` | `long` | Pointer |
|---|---:|---:|---:|
| **ILP32** | 32-bit | 32-bit | 32-bit |
| **LP64** | 32-bit | 64-bit | 64-bit |
| **LLP64** | 32-bit | 32-bit | 64-bit |

This table shows common models, not universal rules across all platforms. Code assuming `long` always equals pointer width may work on one system and break on another. Use fixed-width types for data with fixed contracts and suitable native types for API-specific sizes/addresses.

### 6.2. Floating-Point ABI

An ABI may stipulate whether floating-point arguments travel in floating-point registers or general-purpose registers, how results return, alignment, and how vector types behave. Two components compiled with different floating-point ABIs may fail to call each other even on the same ISA.

### 6.3. Bit-Fields and Enums

Bit-field layouts, signedness, enum widths, and packing can depend on compiler and ABI. When such types appear in public binary interfaces, specify them explicitly or avoid exposing them across stable boundaries.

## 7. Symbol Naming, Object Formats, and Linkers

### 7.1. Symbols Connect Binaries

Object files and shared libraries contain symbols so linkers/loaders locate functions or data. If symbol names, visibility, or versions change, consumer binaries may fail to find expected symbols.

### 7.2. Name Mangling

Some languages or compilers encode function names, namespaces, overloads, and parameter types into symbol names. Mangling rules can vary across compilers or ABI versions. Two functions with identical source names can still have different symbol names.

A boundary using the C ABI is often chosen to avoid C++ or other language name mangling, yet calling conventions, type layouts, and symbol exports must still match.

### 7.3. Object Formats

Executables and shared libraries use formats such as ELF, PE/COFF, or Mach-O. The OS loader must understand the format, relocations, symbol tables, and metadata.

A binary targeting the right ISA with the wrong object format or OS ABI still cannot be loaded directly by the loader.

### 7.4. Dynamic Linking and Symbol Versioning

Programs often link dynamically to shared libraries. When the runtime loader resolves dependencies, it must find the right library and symbols matching the binary's version/contract requirements.

Removing a symbol, changing its version, altering visibility, or changing a function's ABI can prevent older programs from loading or cause runtime failures. Symbol versioning helps maintain multiple contract versions in some systems, though it must be managed intentionally.

## 8. Shared Libraries: Which Changes Break Old Binaries?

A shared library can modify internal implementations while keeping its ABI, yet the following changes typically risk breaking compatibility:

- Removing or renaming an exported symbol.
- Changing binary-level signatures.
- Changing the calling convention.
- Changing layouts of public types.
- Changing size/alignment of caller-allocated structs.
- Changing memory ownership or deallocation rules.
- Changing exception/unwinding semantics across the boundary.
- Changing dependencies or minimum runtime/OS versions.

### 8.1. Adding New Functions Is Usually Lower Risk

Adding new symbols without altering old symbols or contracts typically preserves binary compatibility for old consumers. Still verify symbol tables, versioning, loader behavior, and dependencies.

### 8.2. Changing Implementations Does Not Automatically Break the ABI

Algorithms, internal data structures, or cache management can change without altering the ABI if external layouts and contracts remain untouched. That is why opaque handles are valuable: consumers do not depend on internal structures.

### 8.3. Semantics Are Also Part of the Contract

A change that leaves calling conventions intact can still break real-world compatibility if the function changes ownership, thread safety, callback timing, or lifetime rules. While ABI refers to the binary contract, proper interoperability also requires stable semantics.

## 9. Structs, Classes, Vtables, and Callbacks

### 9.1. Public Structs

If callers allocate structs and pass pointers to a library, both sides must agree on size, alignment, and field offsets. Appending a field at the end of a struct is not automatically safe: older callers allocate shorter structs while newer libraries read the new field out of bounds.

### 9.2. Class Layout and Vtables

In some object-oriented language ABIs, classes carry vtable pointers, base-class subobjects, virtual base metadata, and compiler-laid-out fields. Adding virtual methods or changing inheritance can alter vtable layouts and slot indices.

Older binary consumers calling slots by the old layout may invoke the wrong function when a newer library alters the vtable. Details depend on the language/compiler ABI.

### 9.3. Callbacks and Function Pointers

Callbacks must agree on:

- Function signature and calling convention.
- Context/user-data pointer type.
- Thread/execution context invoking the callback.
- Synchronous vs. asynchronous callback invocation.
- Context lifetime and unregistration timing.
- Error/exception rules across the callback boundary.

If one side destroys the context while the other still holds the callback, failures can happen even when the function pointer points to valid code.

### 9.4. Do Not Let Exceptions Arbitrarily Cross ABI Boundaries

Exception propagation across binary boundaries depends on runtimes, compiler ABIs, and unwind metadata. If two components lack a shared contract, stack unwinding may malfunction. Stable boundaries catch exceptions inside the owning runtime and translate them into defined error codes/results.

## 10. Memory Ownership and Allocator Compatibility

An ABI contract must clarify who allocates and who frees memory:

- Caller allocates; callee only writes into the buffer.
- Callee creates objects and supplies matching destroy functions.
- Both sides share an agreed allocator/runtime.
- Objects stay opaque and are accessed only through APIs.

### 10.1. Why Allocating on One Side and Freeing on the Other Is Dangerous

Two modules may use different allocators, different heaps, or different runtimes. If module A allocates an object and module B frees it with an incompatible allocator, heap metadata can be corrupted.

### 10.2. Paired Create/Destroy APIs

A boundary may expose:

~~~text
library_create(options) -> handle
library_use(handle, ...)
library_destroy(handle)
~~~

Opaque handles let the library own internal layouts and allocators. Consumers do not manually `free` library-allocated memory; they call the library's destroy function.

### 10.3. Ownership Must Cover Callbacks and Buffers

Beyond primary objects, define who owns buffers, strings, callback contexts, error objects, and returned memory. If a buffer is valid only during a callback, consumers must not retain its pointer afterward.

## 11. Changing Architectures: Same Source, Different Binaries

When moving from one architecture or ABI to another, source code typically needs rebuilding:

~~~text
Source code
    |
    +--> Compiler target A --> Binary A
    |
    +--> Compiler target B --> Binary B
~~~

Binary A does not turn into Binary B on its own. Rebuilding may require:

- Compiler/toolchain supporting the new target.
- Target headers and system libraries.
- Dependencies built for the right architecture.
- Matching linker and object format.
- Matching runtime/OS ABI.
- Testing on target hardware or emulators.

### 11.1. Cross-Compilation

A cross-compiler runs on a host machine while producing binaries for a different target machine. Distinguish build, host, and target machines according to toolchain roles. A successful build does not prove the binary runs on target if sysroot, ABI, or dependencies are wrong.

### 11.2. Fat Binaries and Multi-Architecture Packages

Some platforms support bundling multiple architecture slices in one package or executable container. The loader picks the matching slice. Packages still require valid metadata, compatible dependencies, and per-target testing.

### 11.3. Emulation and Binary Translation

Emulators or translation layers can run binaries of another ISA by simulating/translating instructions and portions of the ABI environment. They do not guarantee compatibility for every binary: system calls, device interfaces, CPU features, timing, and binary dependencies can still differ.

## 12. OS ABI and System-Call Boundaries

Binaries interact not only with libraries, but also with the operating system:

- System call numbers and calling conventions.
- Passing pointers/structures across the kernel boundary.
- System interface data types and alignments.
- Signal, thread, TLS, and process startup conventions.
- Executable loader and dynamic linker behavior.

A binary may match the ISA yet fail to run on another OS because system-call interfaces, object formats, or runtime dependencies are incompatible.

### 12.1. User-Space ABI vs. Kernel ABI

The ABI between an application and shared libraries in user space is not necessarily identical to the system-call ABI. Changing internal kernel functions does not necessarily break user-space ABI if the kernel preserves its system-call contract. Conversely, incompatible changes to a public system call or structure can break binaries.

### 12.2. Syscalls Are Not Portable APIs

Applications should generally use OS APIs or runtime wrappers rather than hardcoding syscall numbers/structures unless writing low-level code. Wrappers abstract some OS version and architecture differences, yet carry contracts of their own.

## 13. FFI and Cross-Runtime Boundaries

A Foreign Function Interface (FFI) lets components built in different languages/runtimes call each other. FFI usually builds on a common ABI, such as a C-compatible interface or another protocol.

### 13.1. What FFI Must Align On

- Calling convention.
- Explicit-width integer types.
- Pointers/references and ownership.
- String encodings and lengths.
- Struct layouts and alignments.
- Callback signatures and lifetimes.
- Error/status representations.
- Threading and synchronization.
- Preventing exceptions from crossing boundaries unless runtimes share an unwind contract.

### 13.2. The C ABI Is Commonly Used as a Boundary

The C ABI is widely used as a binary boundary across toolchains because its conventions are relatively simple and supported by many runtimes. Yet "using the C ABI" does not solve everything automatically: compiler targets, data layouts, calling conventions, ownership, versioning, and semantics must still be agreed upon.

### 13.3. Converting Types at the Boundary

Do not pass complex objects with one runtime's internal layout directly into another runtime. Instead, convert to fixed-width scalars, opaque handles, or well-defined wire-like structures.

## 14. Binary Compatibility Across Plugins and Extensions

Plugins are typically loaded dynamically into a host process. Both sides must match not only on ABI, but also on lifecycle:

- Plugin entry points and exported symbols.
- ABI version required by the plugin.
- Size/version of function tables.
- Whether host and plugin share a runtime or run separate ones.
- Memory ownership and allocators.
- Callback threading and reentrancy.
- Unloading behavior and resource cleanup.
- CPU features and minimum OS versions.

### 14.1. Version Handshakes

The host can query the plugin's ABI version or capabilities before calling other entry points. If incompatible, the host refuses to load or selects an appropriate adapter.

### 14.2. Capability Negotiation

Rather than comparing only a single integer version, both sides can negotiate a capability set: whether the plugin supports async callbacks, compression, streaming, or specific feature versions. Capabilities must be stably defined and have fallback rules.

### 14.3. Do Not Unload While Callbacks Are Active

If a host unloads a plugin while workers or callbacks still execute plugin code, the process can jump into unmapped memory. A shutdown protocol is required: stop accepting new work, cancel/complete callbacks, wait for in-flight calls to finish, and only then unload.

## 15. Binary Compatibility vs. Wire Compatibility

These two compatibility forms serve different boundaries:

| Property | Binary Compatibility | Wire Compatibility |
|---|---|---|
| Boundary | Within same process or between binaries/libraries via ABI | Across processes/machines via exchanged data |
| Dependencies | ISA, OS ABI, calling convention, layout, symbols | Encoding, field schema, framing, version |
| Pointers | May appear internally but bound to address space | Raw pointers must not be transmitted |
| Endianness | May follow native representation | Must be specified in wire format |
| Rebuild | May be required if ABI/architecture changes | Not required if wire contract holds |
| Example | Plugin and host in same process | Client/server over RPC |

An application may replace an in-process plugin ABI with a process boundary over IPC/RPC to decouple runtimes from binary dependencies. The trade-off adds serialization, protocol versioning, authentication, latency, and failure handling.

### 15.1. Never Serialize Raw Memory Layouts

Dumping raw struct bytes carries machine-specific padding, pointers, enum widths, and endianness. When read on another architecture or version, the data may lose meaning.

Wire formats should encode fields with explicit types and byte orders, include lengths/versions, and omit process-local memory addresses.

## 16. Classifying Changes by Compatibility Risk

| Change | ABI Risk | Reason |
|---|---|---|
| Changing internal implementation, keeping public layout/symbols | Lower | Callers do not rely on internals |
| Adding new exported functions | Usually low for old consumers | Old symbols remain intact; still check dependencies |
| Removing/renaming symbols | High | Old binaries fail to resolve symbols |
| Changing calling convention | Very high | Caller/callee pass data differently |
| Changing struct fields or packing | High | Offsets/size/alignment may change |
| Adding fields to public structs | Potentially high | Older callers allocate older sizes |
| Changing return or parameter types | High | Register/stack/hidden return conventions may change |
| Changing allocator ownership | High | Sides may free on wrong heaps |
| Changing C++ class/vtable layout | High | Slot indices and object layouts may shift |
| Changing ISA target | Very high for existing binaries | CPU/loader cannot execute binary |
| Changing endianness/data model | High if raw representations used | Byte order and type widths differ |
| Changing wire fields with backward-compatible rules | Depends on schema | Old consumers can skip new fields or fail on required ones |

Actual risk depends on the specific contract, platform, and API usage. Use this table to triage changes—never as a substitute for ABI diffing and integration testing.

## 17. Designing More Stable ABIs

### 17.1. Use Opaque Handles

Instead of exposing internal structs:

~~~text
// Public interface
typedef opaque_handle Resource;

Resource* resource_create(options);
status resource_read(Resource*, buffer, capacity, out_length);
void resource_destroy(Resource*);
~~~

The library keeps control over layout and can change implementations without forcing callers to know internal struct sizes. Still specify handle ownership, thread safety, and lifetime.

### 17.2. Versioned Structs and Size Fields

When public structs are needed, include `struct_size` or `version`:

~~~text
struct Options:
    uint32 struct_size
    uint32 version
    uint32 flags
    uint32 timeout_ms
    // new fields may be appended later
~~~

The library reads only fields within the range declared available by the caller. This supports forward-compatible evolution if field rules, defaults, and sizes are designed upfront. It does not make every change safe; shifting prefix offsets or changing old field semantics still breaks the ABI.

### 17.3. Use Fixed-Width Types

In public interfaces, prefer fixed-width integers when values have fixed contracts. Use native types like `size_t` when the semantics genuinely represent sizes in the process address space and both sides agree on the ABI.

### 17.4. Keep Boundaries Simple

The fewer runtime internals a boundary exposes, the easier it is to maintain:

- Scalars and buffer pointers with explicit lengths.
- Opaque handles.
- Versioned/sized function tables.
- Stable error/status codes.
- Create/use/destroy APIs.
- Keep exceptions and internal runtime objects from crossing the boundary.

### 17.5. Separate ABI Version from Product Version

A product release may add features while keeping the ABI intact. Conversely, a minor patch might accidentally break the ABI through compiler flags or dependency updates. Manage ABI version/compatibility policies independently, backed by build metadata and tests.

## 18. Strategies When an ABI Must Change

When keeping the old ABI is impossible, options include:

1. **Rebuild all consumers:** works when you control both source and deployment together.
2. **Side-by-side versions:** install multiple library versions with distinct SONAMEs/symbol namespaces.
3. **Compatibility shims/adapters:** translate between old ABI and new ABI.
4. **Stable C facade:** maintain a stable C boundary while changing internal implementations.
5. **Process boundaries:** isolate components into separate processes communicating via IPC/RPC.
6. **Emulation/translation:** run binaries from another ISA when supported by the platform.
7. **Multi-architecture packaging:** distribute multiple binary slices across targets.

None of these options is free. Rebuilding requires source/toolchains; side-by-side complicates operations; adapters require maintenance; process boundaries add serialization and failure modes; emulation can reduce performance or lack features.

## 19. Testing and Detecting Binary Incompatibility

### 19.1. ABI Diffing

ABI analysis tools can compare two library versions to flag:

- Removed or changed symbols.
- Changed function signatures.
- Changed struct/class sizes, alignments, or member offsets.
- Changed vtables or inheritance layouts.
- Altered version metadata.

ABI diffs identify potentially breaking changes, though they do not prove full semantic compatibility.

### 19.2. Build Matrix

Testing should cover combinations across:

| Test Dimension | Examples |
|---|---|
| Architecture | x86-64, ARM64, 32-bit targets if still supported |
| OS/ABI | Declared supported operating systems and ABIs |
| Compiler/toolchain | Supported compiler versions |
| Runtime/library | Runtime versions and shared dependencies |
| Consumer version | Old binaries and new binaries |
| Plugin version | New host with old plugins and vice versa |
| CPU features | Baseline and optional extensions |

### 19.3. Bidirectional Upgrade Compatibility Testing

Scenarios to test:

- Old binary with new shared library.
- New binary with old library if policy claims support.
- Old plugin on new host.
- New plugin on old host.
- Binary running on baseline-ISA CPUs only.
- Upgrades/rollbacks while processes actively use the library.
- Error paths, callbacks, and memory cleanup across the boundary.

### 19.4. Inspect Artifact Metadata

Check architecture, object format, ABI tags, minimum OS/runtime version, dynamic dependencies, and CPU feature requirements before deploying. Filenames or extensions are not enough to determine binary targets.

## 20. Example: Old Plugin Incompatible with New Host

Suppose host version 2 publishes:

~~~text
struct PluginApi:
    uint32 version
    function initialize
    function process
    function shutdown
~~~

An old plugin was built with a function table containing three fields under ABI version 1. The new host inserts a `configure` field between `initialize` and `process`, calling against the new layout. The old plugin may misread function pointers, jump to wrong addresses, or crash.

Safer design:

- Keep the prefix of the old function table intact.
- Include `struct_size`/ABI version.
- Access fields only when size/version permits.
- Perform an entry-point handshake before calling new functions.
- Use capability negotiation to verify supported features.
- Maintain an adapter for the old ABI during migration if needed.

## 21. Example: Switching Architectures While Keeping Wire Protocols

An x86-64 client and an ARM64 server do not need the same ABI if they communicate via a well-defined network protocol:

~~~text
Request:
    version: uint16, big-endian
    length: uint32, big-endian
    operation: uint16
    payload: encoded fields
~~~

Each side deserializes bytes into its own internal data types. Pointer widths, struct padding, and native endianness are never transmitted directly. Hence, two binaries with different ISAs/ABIs can interoperate as long as they support the same wire protocol version.

The protocol still requires versioning, field compatibility rules, maximum lengths, encodings, and error mappings. Preserving the wire format alone does not guarantee matching business semantics.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Unchanged API guarantees binary compatibility." | The ABI can change even while the source API stays intact. |
| "ABI and ISA are the same." | ISA is CPU instruction set; ABI is binary interaction conventions. |
| "Same x86-64 means identical ABI." | OS, calling conventions, object formats, data models, and toolchains can still differ. |
| "64-bit binaries run on every 64-bit CPU." | ISA extensions, OS ABIs, and loader requirements may differ. |
| "Appending a field to a struct is always compatible." | Older callers may allocate shorter structs; a version/size contract is needed. |
| "Struct layouts match because field names match." | Offsets, padding, alignment, and enum/bitfield representations can differ. |
| "Appending fields to a class does not affect vtables." | Class/virtual layout changes can break ABIs depending on compiler ABI. |
| "The C ABI solves all interoperability issues." | Type widths, ownership, calling conventions, versioning, and semantics still require agreement. |
| "Binaries in the same process can share any pointer." | Pointers only make sense within the right address space and lifetime; layouts/runtimes must still align. |
| "Writing raw structs to files is a wire format." | Padding, pointers, endianness, and layout depend on the ABI. |
| "TCP/RPC requires both sides to share an ABI." | Proper wire protocols allow different architectures/ABIs to interoperate. |
| "Adding new symbols is always harmless." | Usually lower risk, yet symbol versions, loaders, and dependencies must still be checked. |
| "Loading successfully means full compatibility." | Successful loading does not verify semantics, ownership, or callback contracts. |
| "Rebuilding from source is enough." | Correct toolchains, targets, sysroots, dependencies, and target testing are required. |

## 23. How to Reason About Binary Incompatibility

~~~text
          COMPONENT BOUNDARY
                 |
        WHAT CONTRACT IS SHARED?
          /        |         \
        API       ABI     WIRE PROTOCOL
                   |
          ARCHITECTURE / OS
                   |
      CALLING CONVENTION + DATA LAYOUT
                   |
       SYMBOLS / LOADER / OWNERSHIP
                   |
          COMPATIBILITY CHECK
             /          \
          MATCH        MISMATCH
            |             |
         RUN/LOAD      REBUILD / ADAPT /
                       VERSION / ISOLATE
~~~

Binary incompatibility typically emerges when two sides cease agreeing on ISA, OS ABI, calling convention, data layout, symbols, or ownership. Small source edits can alter layouts or symbols; major internal changes can still preserve the ABI when boundaries are designed stably. Wire protocols are a different boundary, letting binaries on distinct architectures communicate provided schemas and encodings are compatible.

When changing architectures or contracts, determine **which binary was built for which target, which ABI version is published, how caller/callee pass data, whether public types have platform-dependent layouts, who owns memory, which symbols/dependencies the loader requires, and whether older consumers must remain supported**. Using ABI diffs, build matrices, version handshakes, and bidirectional upgrade tests surfaces compatibility issues early before deployment, within software runtimes in general and independent of any specific programming language.
