# ABI Is the Binary Contract Between Execution Components

A program is typically assembled from multiple components: executables, shared libraries, plugins, extension modules, runtimes, drivers, or components developed by another team. Components may be compiled separately, built with different toolchains, or updated at different times. For them to call one another and exchange data correctly, they must agree on how calls and data are represented at the binary level. That contract is called the **Application Binary Interface (ABI)**.

An ABI specifies the details that compiled code must agree upon when interacting: how arguments are passed, how results are returned, how data is laid out in memory, symbol names, how functions are located and linked, resource management rules, and certain conventions regarding errors or unwinding. If two components do not adhere to the same ABI, they may compile successfully on their own yet still call the wrong function, read the wrong data, corrupt the stack, or fail to load a module.

In the **RUNTIME_FUNDAMENTALS** module, an ABI is treated as the binary contract of programs and software in general, independent of any specific programming language. The C ABI, C++ ABI, system-call ABI, or a platform ABI are concrete examples; they illustrate different contract choices rather than limiting the ABI concept to a single language.

## 1. What Is an ABI?

### 1.1. A Contract at the Binary Boundary

An **ABI** describes how compiled components interact at runtime. It answers questions such as:

- How is a function called?
- Are arguments placed in registers, on the stack, or in which memory region?
- Where and in what format is the return value placed?
- What are the size, alignment, and layout of data types?
- Which symbol name represents a function in the binary?
- How does another component locate and link to that symbol?
- Who owns a memory region or handle passed across the boundary?
- How are errors, exceptions, or unwind states propagated across the boundary?

~~~text
Compiled Component A
        │
        │ calls + binary data
        ▼
================ ABI boundary ================
        │
        ▼
Compiled Component B

Both sides must understand the same conventions at the boundary.
~~~

An ABI is not merely a list of function names. It also encompasses the representations and rules that caller and callee must mutually understand for a call to be meaningful.

### 1.2. ABIs Appear at Many Boundaries

An ABI may be used between:

- An executable and a shared library.
- Two independently compiled libraries.
- An application and a plugin.
- A runtime and a native module.
- A user-space process and the kernel across the system-call interface.
- Two components in an embedded system.
- Two dynamically loaded modules within the same process.

Not every software boundary is an ABI. Communication over HTTP or a message broker is typically a message-level protocol; it may use a stable data format without necessarily sharing a calling convention or direct memory layout.

### 1.3. An ABI Is Required for Binaries to Interoperate

Suppose a library provides a function that takes two arguments and returns a structure. If the caller thinks the first argument is in register A, while the callee expects it on the stack, the callee will read the wrong data. If the caller thinks the returned structure is written into a caller-allocated buffer while the callee returns it via registers, the two sides will misinterpret the result.

Two components may share the same function name and business intent yet still be incompatible if their binary conventions differ.

## 2. Distinguishing ABI, API, Protocol, and ISA

### 2.1. API: Contract at the Usage Level

An **API (Application Programming Interface)** describes how a component is used at the programming level: operation names, parameters, visible data types, input preconditions, results, and errors.

The API is typically what the source code author sees. An API can remain unchanged while the ABI changes due to the compiler, platform, or build configuration.

### 2.2. ABI: Contract at the Binary Level

An ABI describes how calls and data are represented in a binary. It includes details that compiled caller/callee code must agree on, even when source code does not directly express those details.

~~~text
Source code
   │ uses
   ▼
API contract
   │ transformed by compiler/runtime into
   ▼
Binary call + data layout
   │ conforms to
   ▼
ABI contract
~~~

### 2.3. Protocol: Message Exchange Contract

A **Protocol** specifies how parties exchange messages, framing, encoding, ordering, acknowledgements, timeouts, and errors. Protocols are typically used across process, machine, or service boundaries.

A protocol can exist independently of each process's ABI. A client on one architecture and a server on another can still communicate if both understand the protocol, even though their internal ABIs differ.

### 2.4. ISA: Processor Instruction Set

An **Instruction Set Architecture (ISA)** specifies the instruction set, architectural registers, and machine behaviors that software may rely on when running on a processor. An ABI typically builds upon an ISA, but is not synonymous with the ISA.

For example, the same ISA can have multiple different ABIs regarding calling conventions or linking rules. Conversely, a single protocol can connect machines using completely different ISAs.

### 2.5. Comparison Table

| Concept | Primary Question | Typical Scope |
|---|---|---|
| API | How does source code use the component? | Programming interface |
| ABI | How do binaries invoke each other and exchange data? | Boundary between compiled components |
| Protocol | Under what rules do parties exchange messages? | Communication boundary, often across processes/network |
| ISA | Which instructions does the CPU understand and execute? | Hardware and machine code |

A system can keep its API stable while breaking its ABI; keep its internal ABI while changing its protocol; or run the same protocol across multiple different ISAs and ABIs.

## 3. Common Components of an ABI

An ABI of a platform or ecosystem may define several groups of rules:

1. Calling convention: argument passing, return values, and caller/callee rules.
2. Register and stack usage: which registers are used, preserved, or clobbered.
3. Data representation: size, alignment, byte order, and layout.
4. Symbol naming: symbol names, mangling, and visibility.
5. Linking/loading: symbol resolution, relocation, and module loading.
6. Runtime support: thread-local storage, exceptions/unwinding, or required metadata.
7. Resource ownership: lifetime and deallocation rules for objects across the boundary.
8. Error boundary: error codes, exceptions, or permitted error-reporting mechanisms.
9. Platform assumptions: architecture, operating system, object format, and versioning.

Not every ABI specifies every detail to the same degree. One must identify the specific ABI in use and the scope of its guarantees.

## 4. Calling Convention

### 4.1. What Is a Calling Convention?

A **calling convention** is the set of rules determining how caller and callee coordinate during a function call. It typically specifies:

- Whether arguments are passed in registers, on the stack, or in memory.
- Which argument goes into which location.
- Where the return value is placed.
- Which registers the caller must preserve itself.
- Which registers the callee must keep intact.
- How the stack is aligned.
- Who is responsible for cleaning up the stack space used for arguments.
- How complex arguments or large structures are passed.

### 4.2. Caller and Callee

- **Caller:** the component making the call.
- **Callee:** the component being called.

Both sides must agree on the same calling convention. If caller and callee use different rules, arguments may be misread, registers corrupted, or the stack misaligned.

~~~text
Caller
  │
  ├─ prepare arguments per convention
  ├─ set up stack/registers
  └─ transfer control
          │
          ▼
       Callee
  ├─ read arguments from expected locations
  ├─ perform work
  ├─ obey register preservation rules
  └─ place result per convention
          │
          ▼
Caller resumes
~~~

### 4.3. Passing Arguments via Registers

Some arguments may be placed in registers in an order specified by the ABI. This reduces stack memory accesses and is generally efficient for common calls.

However, the number and types of registers used depend on the ABI, ISA, and argument types. Once argument registers are exhausted, the remaining values may be placed on the stack or in memory according to the rules.

### 4.4. Passing Arguments via the Stack

Arguments may be placed in a stack frame or memory region prepared by the caller. The ABI defines the order, alignment, and offsets from which the callee must read.

A stack frame may also contain:

- Return address or control information.
- Saved registers.
- Local variables.
- Spill slots.
- Metadata for debugging or unwinding.

Exact details depend on the convention and architecture.

### 4.5. Return Values

A return value may be placed in one or more registers. Large structures may be returned via caller-allocated memory, via a hidden parameter, or through another mechanism.

Therefore, the return type is part of the ABI. Changing from a scalar to a structure, altering a structure's layout, or changing the return mechanism can render older compiled callers incompatible.

### 4.6. Caller-Saved and Callee-Saved Registers

A convention typically divides registers into two groups:

- **Caller-saved:** the caller must save the value if it needs it after the call; the callee is free to overwrite it.
- **Callee-saved:** the callee must restore the original value before returning if it modifies the register.

If either side misunderstands register classes, data live across a call may be overwritten. These bugs can be very hard to diagnose because they may only surface when the compiler or optimizer allocates registers differently.

### 4.7. Stack Alignment

An ABI may require the stack pointer to be aligned to a specific boundary at the call site or at function entry. A callee may execute instructions or memory operations that assume that alignment.

If the caller violates this requirement, failures can manifest as crashes, corrupted data, or bugs occurring only on certain CPUs or builds.

### 4.8. Variadic Functions and Variable Arguments

Some ABIs separately define how to call functions accepting a variable number of arguments. Caller and callee must agree on argument classification rules, metadata, and how to access them.

One should not assume a variadic function can accept arbitrary data types without a convention. If the actual types and how the callee reads them do not match, the result may be invalid.

## 5. Data Representation and Layout

### 5.1. Data Types Must Have a Consistent Representation

When a component passes data across an ABI, both sides must agree on:

- Type size.
- Alignment.
- Signedness or value representation.
- Byte order.
- Structure layout.
- Padding rules.
- Pointer and handle representation.
- Representation of enums, booleans, and special values.

Identical type names do not guarantee identical representation across all ABIs.

### 5.2. Data Type Size

The size of a type may depend on the platform or ABI. For example, an integer type may be machine-word-sized in one ABI but fixed-size in another.

If two components disagree on size, they may under-read bytes, over-read bytes, or misinterpret subsequent fields.

For long-lived data or data exchanged over a network, fixed-size formats are usually easier to control than directly using platform-dependent types.

### 5.3. Alignment

**Alignment** is the memory placement requirement for a value or object. A type may require its address to be divisible by a specific number of bytes.

Alignment affects:

- Access performance.
- How the compiler lays out fields.
- How objects are passed in registers or on the stack.
- Validity of load/store operations on certain architectures.

Both components must agree on alignment and must not arbitrarily assume every address is valid for every type.

### 5.4. Padding in Structures

A compiler may insert padding bytes between fields or at the end of a structure to satisfy alignment. Therefore, the total size of a structure is not necessarily equal to the sum of its fields' sizes.

~~~text
Illustrative example of a record:

Offset 0       1       2       3       4       5       6       7
       [ field A ][ padding ][       field B       ]

Actual layout depends on types, alignment, and ABI.
~~~

If one component assumes `field B` starts at offset 1 while the other places it at offset 4, reads and writes will be wrong.

### 5.5. Byte Order (Endianness)

**Endianness** describes the byte ordering of a multi-byte value in memory or a representation format. ABIs and formats may specify little-endian, big-endian, or another specific rule.

One should not directly copy in-memory structures to a file or network and assume every machine will interpret them the same way. Exchanged data needs an explicitly defined byte order.

### 5.6. Enums and Booleans

An ABI needs rules for the size and representation of enums and booleans. If two sides choose different sizes, subsequent fields may shift offsets. If one side accepts more boolean values than the other's contract allows, data may be interpreted differently.

At a stable boundary, well-defined representations should be used instead of relying on undocumented compiler defaults.

### 5.7. Pointers and Address Size

Pointers typically carry meaning only within the address space of a single process. Their size and representation depend on the architecture/ABI. One cannot take a pointer in one process and use it as a valid address in another process.

Pointers are also not a durable storage format. Do not write raw pointers to a file or send them over a network to be reused in another run.

### 5.8. Do Not Use Raw Memory Layout as a Wire Format

An in-memory structure may contain padding, pointers, ABI-dependent enums, or internal values. Directly writing the structure's bytes to a network or file makes the format dependent on the build and platform.

A wire format needs an explicit schema or encoding: field IDs, lengths, byte order, version, validation, and compatibility rules.

## 6. Symbol Naming, Mangling, and Visibility

### 6.1. What Is a Symbol?

A binary may contain symbols to identify functions, variables, or objects that a linker/loader needs to locate. Symbols allow object files and libraries to reference each other.

### 6.2. Name Mangling

Some ecosystems transform function or component names into symbol names containing additional information such as namespace, parameter types, or overloads. This process is commonly called **name mangling**.

Two compilers or two ABI versions may produce different symbol names for the same source-level intent. In that case, the linker may fail to find the symbol or link to the wrong interface.

### 6.3. C Linkage and Stable Symbol Names

Some ABIs provide ways to declare symbols with simpler or more stable naming rules, commonly used as a boundary across ecosystems. The C ABI is a common example, though it still depends on the specific platform, compiler target, and calling convention.

One should not conclude that merely using C linkage makes all data types, ownership, exceptions, and versions automatically compatible. The boundary must still use types and rules supported by the ABI.

### 6.4. Symbol Visibility

A binary may contain internal symbols and exported symbols. Visibility determines which symbols can be found by other modules during linking or dynamic loading.

Exporting too many symbols increases the risk of name collisions and turns internal implementations into unintended dependencies. A well-managed ABI typically exposes only the necessary set of symbols.

### 6.5. Symbol Versioning

Some systems support attaching versions to symbols or using version scripts/metadata to manage multiple interface versions. This can help a library maintain compatibility with older callers while offering newer interfaces.

Symbol versioning does not automatically guarantee compatible business semantics; it is only one part of a binary interface management strategy.

## 7. Linking, Loading, and Relocation

### 7.1. Linking

**Linking** combines object files or symbol references to produce an executable or library. The linker needs to know where symbols are defined and how to resolve references.

Linking can happen via:

- **Static linking:** library code or data is included directly into the binary at build time.
- **Dynamic linking:** the binary references libraries that are loaded and bound at runtime or according to loader mechanisms.

### 7.2. Loading

The **loader** maps an executable or module into the address space, sets up memory regions, and prepares the module for execution. When dynamic libraries are used, the loader may need to locate libraries, verify formats, resolve symbols, and initialize runtime state.

### 7.3. Relocation

A binary may contain references to addresses or symbols whose final locations are unknown at build time. **Relocation** adjusts those references once the linker or loader determines the appropriate locations.

If the binary, object format, architecture, or relocation convention does not match, the module may fail to link or load.

### 7.4. ABI and Object File Format

A platform's ABI is typically tied to object/executable formats, symbol conventions, and how the loader handles modules. An object file format describes file structure; an ABI describes how components interact. They are closely related, but they are not the same concept.

### 7.5. Static Linking Does Not Eliminate All Compatibility Issues

Static linking reduces runtime dependencies on dynamic libraries, yet the binary must still match the ISA, OS interface, runtime support, and other libraries. A statically linked binary will not automatically run on every operating system or architecture.

## 8. Ownership and Lifetime Across the ABI Boundary

### 8.1. Who Allocates and Who Frees?

When one component returns a pointer or handle to another component, it must be defined:

- Who allocates the resource?
- Who owns the resource after the call?
- Who is permitted to free it?
- How long does the resource live?
- May a reference be retained after the function returns?
- Is ownership transferred or only temporarily borrowed?

If the caller frees with a different allocator than the one that allocated, or frees twice, the program may crash or corrupt the heap.

### 8.2. Do Not Pass Implicit Ownership

A pointer may be:

- Borrowed pointer: usable only within a specified duration.
- Owned pointer: the recipient is responsible for freeing it per the contract.
- Shared reference: multiple parties hold it under a lifetime management mechanism.
- Opaque handle: a value passed back only to the corresponding API, without internal interpretation.

The ABI must document this meaning. Binary-level data types alone are usually insufficient to convey ownership.

### 8.3. Allocator Boundary

Two modules may use different allocators, different heaps, or different runtimes. Allocating in module A and freeing in module B is safe only if the ABI explicitly specifies compatible allocators or provides a deallocation function supplied by the owning module.

A common pattern is:

~~~text
Module A:
  object = create_object()
  return opaque_handle

Module B:
  use_handle(handle)
  release_object(handle)   // calls back into A's API
~~~

The component that creates the resource provides the destruction operation to ensure deallocation occurs in the correct management domain.

### 8.4. Strings and Buffers

Strings passed across an ABI must specify:

- Encoding.
- Whether there is a null terminator.
- Whether length is measured in bytes or characters.
- Who allocates and who frees.
- Whether the buffer may be mutated.
- Whether the reference remains valid after the function returns.

For binary buffers, an explicit length should be passed and bounds checked. Size should not be inferred from a terminator if the data may contain zero bytes.

### 8.5. Callbacks and Lifetime

If module A registers a callback provided by module B, the ABI must specify:

- Which threads may invoke the callback.
- Whether the callback may run synchronously during registration or only later.
- Whether the callback may be invoked multiple times.
- Who holds the context pointer.
- How unregistration works.
- What happens if the module is unloaded while a callback is still pending.

Lacking lifetime rules can lead to callbacks executing into unloaded code or accessing freed contexts.

## 9. Exceptions, Errors, and Stack Unwinding

### 9.1. Exceptions Are Not Automatically Compatible Across ABIs

Exception mechanisms can depend on the compiler, runtime, metadata, and unwind conventions. Two modules using different runtimes or exception ABIs cannot necessarily throw and catch exceptions safely across the boundary.

An ABI may define how to unwind the stack, yet that does not mean every exception type is compatible across every compiler.

### 9.2. Stack Unwinding

When an exception-style error propagates back up the stack, the runtime may need to:

- Identify the current frame.
- Locate unwind metadata.
- Restore registers and stack state.
- Run cleanup/destructors per the rules.
- Find a matching handler.

If metadata or calling conventions mismatch, unwinding may fail or corrupt state.

### 9.3. Error Codes Are a Simpler Boundary in Many Cases

A stable ABI may use error codes, status values, or result structures with defined layouts. This avoids relying on whether exceptions can cross the boundary.

Conceptual example:

~~~text
status = perform_operation(input, output)

if status == SUCCESS:
    consume(output)
else:
    handle_status(status)
~~~

If a result structure is used, its version, size, output ownership, and error representation must be specified.

### 9.4. Do Not Let Exceptions Cross Unsupported Boundaries

If the contract does not permit exceptions to cross the ABI boundary, the component must catch errors on its own side and translate them into error codes or error objects according to the defined protocol.

This is especially important when interoperating across different runtimes, compilers, or languages.

## 10. Runtime Support and Hidden State

### 10.1. An ABI May Require Runtime Metadata

Some features require auxiliary runtime data:

- Exception/unwind metadata.
- Thread-local storage (TLS).
- Type information or runtime type metadata.
- Vtables or dispatch tables.
- Initialization/finalization hooks.
- Stack protectors or security metadata.
- Module registration.

If a component is built with different runtime support assumptions, loading or calling it may fail even when the primary symbols exist.

### 10.2. Thread-Local Storage

TLS gives each thread its own instance of state. The ABI and loader/runtime must coordinate to allocate, initialize, and reclaim a module's TLS region.

If a module is loaded dynamically after threads already exist, the runtime must support updating TLS according to the contract. One should not assume every loader supports every dynamic TLS model.

### 10.3. Global Initialization and Finalization

A module may need to run initialization functions before use and finalization functions upon unload or process exit. Ordering across multiple modules may depend on the loader/runtime and should be specified.

If a module uses a global object before it is initialized, or unloads while other components still reference it, lifetime bugs can occur.

### 10.4. Vtables and Runtime Type Metadata

In some ecosystems, polymorphic objects have dispatch tables or metadata generated by the compiler/runtime. The layout and rules of these structures may depend on the ABI.

One should not assume vtable layout is a stable interface across different compilers or versions unless the ABI guarantees it.

## 11. FFI and Interoperability Across Ecosystems

### 11.1. What Is FFI?

A **Foreign Function Interface (FFI)** is a mechanism enabling a component to call functions or access data provided by another ecosystem. FFI typically relies on a common ABI or an adapter layer that translates between two conventions.

Examples:

- A high-level runtime calling a native library.
- A native module invoking an application-provided callback.
- A plugin written with another toolchain exporting a set of functions following a defined ABI.
- An application calling a system library via bindings.

### 11.2. The C ABI Is Commonly Used as a Boundary

The C ABI is widely used because many compilers and runtimes can interoperate using a relatively simple set of types and rules. However, "using the C ABI" still requires specifying:

- Platform and architecture.
- Specific calling convention.
- Integer types and widths.
- Structure layouts.
- Symbol/export rules.
- Ownership and error handling.
- Library version.

One should not pass complex implementation-dependent types directly across the boundary merely because a function is exported with C linkage.

### 11.3. Opaque Handles

A common FFI design uses opaque handles: external callers hold only an identifier value without seeing internal layout.

~~~text
Public ABI:
  create() -> Handle
  operate(Handle, Input) -> Status
  destroy(Handle) -> Status

Private implementation:
  internal structure may change
~~~

Opaque handles let the provider change internal structures without forcing callers to know the layout. Callers may only use the handle through published functions.

### 11.4. Adapters and Marshalling

When two sides use different representations, an adapter layer can translate:

- Data types.
- Encodings.
- Error representations.
- Ownership.
- Calling conventions.
- Thread/executor contexts.

The process of packing and converting data is commonly called marshalling/unmarshalling. An adapter decouples the internal ABI from the public interface, but must also validate sizes, lifetimes, and conversion errors.

### 11.5. Smaller Boundaries Are Easier to Stabilize

A public ABI should limit the number of types and operations it must support. A small set of functions, opaque handles, fixed-size types, and error codes are usually easier to maintain than exposing entire internal structures.

## 12. ABI Compatibility and Versioning

### 12.1. What Is Binary Compatibility?

Two versions of a component have **binary compatibility** when a binary built against one version of the contract can continue linking and running properly with the other version within the supported scope.

Binary compatibility differs from source compatibility. Source code may still compile after an API change, yet older binaries may no longer call the new interface correctly.

### 12.2. Changes That Can Break an ABI

Examples:

- Changing the calling convention.
- Changing parameter order or types.
- Changing the return type or return mechanism.
- Changing the size/layout/alignment of a public structure.
- Changing enum representations.
- Changing symbol names or visibility.
- Removing a symbol still used by callers.
- Changing the ownership or lifetime contract.
- Changing exception/unwind behavior.
- Changing runtime support requirements.

Some changes may not break the ABI if the interface is designed to hide internal details, though they must be checked against the actual contract.

### 12.3. Potentially Compatible Changes

Strategies that help keep an ABI stable:

- Keep opaque handles instead of public structures.
- Add new functions without altering old functions.
- Use structures with size/version fields.
- Add fields according to defined reserved/extension rules.
- Keep old symbols as compatibility wrappers.
- Provide capability/version query functions.

Not every field addition is compatible. If caller and callee disagree on the size or alignment of a structure passed by value, the change can break the ABI.

### 12.4. Explicit Versioning

An ABI can be managed using:

- Major ABI version.
- Versioned symbols.
- Version fields in handshakes or structures.
- Capability negotiation.
- Minimum/maximum supported versions.
- SONAME or equivalent platform metadata.

Versioning is only useful when permitted changes and backward compatibility policies are clearly defined.

### 12.5. Compatibility Matrix

A library or plugin may publish a matrix:

| Caller Build | Provider ABI | Expected Outcome |
|---|---|---|
| Built for ABI v1 | Provider supports v1 | Compatible per contract |
| Built for ABI v1 | Provider supports only incompatible v2 | Refuse load or require adapter |
| Built for ABI v2 | Provider supports v1 and v2 | Use v2 if negotiation succeeds |
| Built for ABI v2 | Provider supports v1 | Reject or fall back per policy |

The loader should not be left to guess compatibility solely from filenames or symbol existence.

## 13. Plugins and Dynamic Modules

### 13.1. Plugins Require a Stable ABI

Applications often load plugins after startup. Plugins may be built separately and updated independently, so a public ABI is needed:

- Entry point for querying version/capabilities.
- Rules for creating and destroying plugin instances.
- Exported function table or symbols.
- Ownership rules for objects/handles.
- Error representation.
- Threading and callback rules.
- Shutdown/unload contract.

### 13.2. Version Handshake

Before using a plugin, the host can query:

1. ABI version.
2. Supported capabilities.
3. Size and version of the interface table.
4. Required/optional features.
5. Destruction and shutdown rules.

If incompatible, the host should reject loading or use a compatibility adapter. Do not call functions simply because a symbol with the same name was found.

### 13.3. Safe Unloading

Do not unload a module while:

- Threads are still executing module code.
- Module callbacks remain queued.
- Objects created by the module are still in use.
- Module TLS or destructors still need to run.
- Function pointers into the module are still stored elsewhere.

A safe unload protocol typically stops accepting new work, drains callbacks/tasks, destroys objects, releases resources, and only then unloads the binary.

### 13.4. An ABI Is Not a Sandbox

An ABI specifies how components interact at the binary level; it does not isolate a plugin's privileges. A plugin running in the same process can usually access memory and resources with the process's permissions. If a plugin is untrusted, process isolation, a sandbox, or a controlled IPC protocol is required.

## 14. ABI Between User Space and Kernel

### 14.1. System-Call ABI

Applications routinely ask the kernel to perform operations such as reading/writing, creating processes, or managing memory via system calls. This boundary has its own ABI:

- System call numbers.
- Argument passing conventions.
- Registers or memory regions used for exchange.
- How results and errors are returned.
- Compatibility rules by architecture and operating system.

### 14.2. Wrappers Do Not Change the Nature of the Boundary

System libraries may offer friendlier wrappers for applications, but ultimately they must adhere to the system-call ABI when forwarding requests down to the kernel.

### 14.3. Kernel ABI and User-Space ABI Have Different Scopes

Some platforms maintain stability policies for parts of the user-space ABI, whereas other internal interfaces may not carry the same guarantee. Internal kernel symbols or structures should not be treated as a public ABI.

### 14.4. Drivers and System Modules

Drivers or kernel modules may need to match the kernel version, data structures, and calling conventions. A module built for a different kernel may fail to load or cause errors if internal interfaces change.

## 15. ABIs and Protocols Across Process/Network Boundaries

### 15.1. Do Not Pass Pointers Directly Across Processes

Two processes have separate address spaces. A pointer in process A is not a valid address in process B. When communicating over IPC, send serialized data or use a shared-memory mechanism with offset/handle conventions and synchronization.

### 15.2. Shared Memory Still Needs an ABI-Like Layout

If two processes access the same shared memory region, they must agree on:

- Record layout.
- Size and alignment.
- Byte order.
- Offsets instead of absolute pointers if mapping addresses can differ.
- Structure version.
- Atomic operations and memory ordering.
- Ownership and lifetime of the memory region.

This is a form of binary contract between processes, even though it is not a conventional calling convention.

### 15.3. Network Protocols Need a Wire Format

When data crosses a network, both sides typically use an explicit wire format instead of copying native layouts. The wire format must specify encoding, field lengths, version, optional fields, errors, and framing.

A protocol can span multiple architectures, OSes, and ABIs because each side translates between its internal representation and the wire format.

### 15.4. Do Not Confuse ABI with Serialization

An ABI describes binary interaction between components within a compatible execution environment. Serialization describes how data is encoded into a storable or transmittable representation. They may share some layout concepts, but their goals and scopes differ.

## 16. Diagnosing ABI Errors

### 16.1. Link-Time Errors

Symptoms:

- Undefined symbol.
- Symbol not exported.
- Incompatible symbol version.
- Object format or architecture mismatch.
- Library not found.

Inspection areas:

- Mangled symbol name.
- Visibility/export table.
- Library search paths.
- Architecture and object format.
- ABI version and dependency metadata.

### 16.2. Load-Time Errors

Symptoms:

- Loader rejects the module.
- Dependencies cannot be resolved.
- Relocation fails.
- Missing runtime support or symbol version.
- Module initialization fails.

Inspection areas:

- Runtime/OS version.
- Dependency tree.
- Binary metadata.
- Symbol tables and relocations.
- Entry point and initialization contract.

### 16.3. Runtime Errors Due to Mismatch

Symptoms may include:

- Misread arguments.
- Anomalous return values.
- Stack corruption.
- Crash on return or unwind.
- Heap corruption on deallocation.
- Misaligned or shifted structure fields.
- Callbacks invoking an unloaded module.

These bugs do not necessarily manifest right at the mismatched call. A mismatch can corrupt state and only surface in a later operation.

### 16.4. Do Not Conclude ABI Mismatch Solely from a Crash

A crash can result from logic bugs, corrupted data, races, use-after-free, resource exhaustion, or runtime bugs. ABI mismatch is a hypothesis that requires evidence:

- Which ABI target were caller and callee built for?
- Do symbols and calling conventions match?
- Do public data layouts match?
- Is ownership handled properly?
- Are compiler/runtime versions compatible?
- Does the crash behavior change when swapping modules or build flags?

### 16.5. Supporting Tools

Depending on the platform, you can use:

- Symbol inspection tools to inspect symbol names and visibility.
- Binary/object inspection tools to inspect architecture, sections, and metadata.
- Dependency inspection tools to check loaded libraries.
- ABI diff tools to compare symbols and public type layouts.
- Debuggers and crash dumps to inspect stack/registers.
- Build metadata to verify compiler, target, and flags.

Tools only provide evidence. Conclusions must still be cross-checked against the ABI contract and actual binaries.

## 17. Comprehensive Example: Host Loading a Plugin

A host application needs to load a third-party built plugin. The two components are compiled independently yet must interact in the same process.

### 17.1. Public Interface

~~~text
Plugin ABI:
  query_interface(requested_version) -> InterfaceInfo
  create(context) -> Handle
  execute(handle, input_buffer, output_buffer) -> Status
  destroy(handle) -> Status
~~~

The interface uses opaque handles, buffers with explicit lengths, and status codes. The host does not read the plugin's internal structures.

### 17.2. Version Handshake

The host loads the module and locates the entry point. Before calling other operations, the host queries which ABI versions and capabilities the plugin supports. If the version is incompatible, the host refuses to load or selects an adapter.

### 17.3. Data Exchange

The host allocates buffers and passes pointers along with lengths per the ABI. The plugin may only access within the specified length bounds and duration. If the plugin needs to retain data after the function returns, it must copy it or follow a defined ownership mechanism.

### 17.4. Error Reporting

The plugin returns a status code and may populate error details into a sized/versioned output structure. Internal plugin exceptions do not cross the boundary if the ABI does not support them.

### 17.5. Unloading

The host stops submitting new work, waits for running tasks, cancels callbacks, calls destroy on all handles, and only then unloads the module. If function pointers or callbacks pointing into the module remain, unloading can cause faults when they are later invoked.

This example shows that a stable ABI is more than picking a calling convention. It also requires versioning, ownership, error handling, and a lifecycle procedure.

## 18. Principles for Designing a Stable ABI

1. **Keep the boundary small.** Export only genuinely necessary operations.
2. **Use simple, well-defined types.** Prefer types with explicit sizes and representations.
3. **Hide internal structures.** Use opaque handles whenever possible.
4. **Define ownership.** Who allocates, who frees, and what is the lifetime?
5. **Define errors.** Error codes/result structures are generally easier to control than cross-runtime exceptions.
6. **Define strings/buffers.** Encoding, length, mutability, and ownership must be explicit.
7. **Include version and capability negotiation.** Do not guess compatibility from symbol names.
8. **Keep symbols stable.** Manage exports and versioning intentionally.
9. **Define threading.** Where do callbacks run, are calls thread-safe, can they re-enter?
10. **Have a shutdown/unload protocol.** Do not unload while code or data is still in use.
11. **Test binary compatibility.** Test older callers against newer providers across the supported matrix.
12. **Publish targets.** Document supported OS, architecture, ABI version, and toolchain support.

## 19. Checklist for Integrating Two Binaries

Before integrating, verify:

- Same architecture and supported object format?
- Same ABI target or compatible adapter?
- Entry point calling conventions match?
- Argument and return types share the same representation?
- Public structures have the same size, alignment, and field layout?
- Symbols are exported with the exact expected name and version?
- Dynamic dependencies are locatable?
- Ownership and allocator rules are clear?
- Strings, buffers, and pointers have valid lifetimes?
- Errors/exceptions obey the boundary contract?
- Callback and threading contracts are clear?
- Does the module have runtime metadata or TLS that must be supported?
- Does shutdown/unload wait for all references and tasks?
- Tested against actual binary builds in the support matrix?

## 20. Self-Check Questions

**Question 1.** What is an ABI?

**Answer:** An ABI is a binary contract specifying how compiled components call one another and exchange data at runtime.

**Question 2.** How does an ABI differ from an API?

**Answer:** An API describes the interface at the programming/source-code level; an ABI describes representation and interaction rules at the binary level.

**Question 3.** How does an ABI differ from a protocol?

**Answer:** An ABI typically governs calls and binary data between components in a compatible environment; a protocol defines messages and exchange rules between parties, often across processes or networks.

**Question 4.** What does a calling convention specify?

**Answer:** How arguments are passed, how results are returned, how registers are used and preserved, stack layout, and caller/callee responsibilities.

**Question 5.** Why can padding cause an ABI mismatch?

**Answer:** If two sides place fields at different offsets or disagree on structure size, one side will misread data written by the other.

**Question 6.** Why should raw pointers not be sent over a network or between two processes?

**Answer:** Pointers are meaningful only within the current process's address space and are neither a durable nor a portable data format.

**Question 7.** How does name mangling affect linking?

**Answer:** Compilers may generate different symbol names for the same source-level intent; the linker requires actual symbols to match references.

**Question 8.** Why is the allocator boundary important?

**Answer:** Allocating in one runtime/heap and freeing with an incompatible allocator can cause heap corruption or deallocation failures.

**Question 9.** Why should exceptions not cross every ABI boundary?

**Answer:** Exceptions and stack unwinding depend on specific runtime/compiler metadata and ABIs; two sides may be incompatible.

**Question 10.** How do opaque handles stabilize an ABI?

**Answer:** Callers hold only a handle and operate through public functions, without depending on the provider's internal structure layout.

**Question 11.** How does ABI compatibility differ from source compatibility?

**Answer:** Source compatibility means source code can continue compiling; binary compatibility means already-built binaries can continue linking and running properly within the supported scope.

**Question 12.** Why does a plugin need a shutdown protocol before unloading?

**Answer:** Threads, callbacks, objects, or function pointers may still reference code/data in the module. Unloading too early leaves references pointing into freed regions.

## 21. Conceptual Summary

An ABI is the binary contract between execution components. It defines how functions are called, arguments passed, results returned, data laid out, symbols resolved, modules linked, and certain runtime states managed. An ABI differs from an API, a protocol, and an ISA: each addresses a different boundary.

Binaries may compile and link independently yet still be incompatible if calling conventions, data layouts, symbols, ownership, or runtime support differ. ABI errors can manifest anywhere from link/load failures to crashes, stack corruption, heap corruption, or delayed data corruption.

To maintain compatibility, keep boundaries small, use well-defined data representations, opaque handles, explicit ownership/lifetimes, error contracts, versioning, and test callers/providers across the support matrix. For plugins or dynamic modules, manage tasks, callbacks, and resources before unloading. This is the foundation for understanding the ABI as the binary contract between execution components in the runtime of programs and software in general.
