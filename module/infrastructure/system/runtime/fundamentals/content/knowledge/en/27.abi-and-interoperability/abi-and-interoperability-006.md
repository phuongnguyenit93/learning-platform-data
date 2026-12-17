# Interacting with External Code via Foreign Function Interfaces

A program sometimes needs to invoke functionality provided by another library, a native module, the operating system, or a component written in a different technology. The runtime must pass the call across a boundary that both sides understand: how the function name is located, where arguments are placed, what layout data has, who owns memory, and how errors are returned.

This mechanism is commonly called a **Foreign Function Interface (FFI)**. FFI enables software to call functions or exchange data with code compiled for a different environment. For the call to work, both sides must follow a compatible **Application Binary Interface (ABI)**. The ABI defines binary-level details such as calling conventions, symbols, data layout, alignment, result passing, and linking rules.

FFI is not merely "calling a function in another language." It is a contract between two components that may differ in compiler, runtime, memory management, error model, and lifecycle. A call with a mismatched type or ownership assumption can corrupt memory, hang the process, or introduce bugs appearing only on a specific architecture.

This lesson belongs to the **ABI and Interoperability** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, independent of any specific programming language. The focus is on understanding FFI boundaries, ABI contracts, and designing safe cross-component communication.

## Learning Objectives

After this lesson, the learner will be able to:

1. Distinguish API, ABI, FFI, and library linking mechanisms.
2. Explain how symbols and calling conventions enable both sides to locate and call the right function.
3. Identify differences in data types, sizes, layouts, and alignments at the ABI boundary.
4. Describe marshalling and data conversion between two representation models.
5. Design ownership, lifetime, and cross-boundary memory allocation/deallocation rules.
6. Handle errors, exceptions, callbacks, and multi-threaded interactions across FFI.
7. Evaluate binary compatibility, versioning, and cross-platform portability.
8. Recognize security risks when passing pointers, buffers, and untrusted data.
9. Organize wrappers to isolate ABI differences from application logic.
10. Test FFI across multiple architectures, compilers, library versions, and error paths.

## 1. API, ABI, and FFI

These three terms are related but describe different layers.

- **API (Application Programming Interface):** the programming-level contract visible to the caller, including operation names, parameters, data types, and behavioral semantics.
- **ABI (Application Binary Interface):** the binary-level contract between compiled components, including symbols, calling conventions, data layouts, register/stack usage, alignment, and result-return rules.
- **FFI (Foreign Function Interface):** the mechanism enabling a component to call or exchange data with code outside the current programming environment, relying on an ABI supported by both sides.

### 1.1. Example of the Three Contract Layers

Suppose a library provides a checksum calculation operation:

| Layer | Question |
| --- | --- |
| API | Which byte region and length does the function accept, and what does the returned checksum mean? |
| ABI | Under which symbol is the function address exported, are arguments in registers or on the stack, and by what rules is the result returned? |
| FFI | How does the caller's runtime map the call and data to the library's ABI? |

Two libraries may provide nearly identical APIs yet have different ABIs. Conversely, two sides can use compatible ABIs even if their languages or compilers differ.

### 1.2. Why Are Similar APIs Not Enough?

A function might be described as taking an integer and returning an integer. Yet if one side treats integer as 32-bit while the other treats it as 64-bit, or the two sides use different argument-passing conventions, the call may fail.

Similarly, both sides might call a field `length` yet place it at different struct offsets due to padding or alignment. Identical field names do not guarantee identical binary layouts.

### 1.3. An ABI Boundary Is a Concrete Contract

A well-defined ABI boundary must explicitly specify:
- Symbols and export/import mechanisms.
- Calling convention.
- Sizes and signedness of data types.
- Structure layout, alignment, and packing.
- Representation of strings, arrays, and buffers.
- Ownership and lifetime of pointers/handles.
- Error reporting conventions.
- Callback, threading, and reentrancy rules.
- Versioning and compatibility.

If any of these rules is unclear, both sides may compile cleanly yet misbehave at runtime.

## 2. Lifecycle of an FFI Call

An FFI call typically proceeds through these steps:
1. The runtime locates the symbol or uses a provided function pointer.
2. The wrapper converts data into the ABI representation expected by the library.
3. The caller prepares arguments following the calling convention.
4. The CPU transfers control to external code.
5. The external function reads arguments and performs the work.
6. A result or error code is returned.
7. The wrapper converts the result back into the caller's data types.
8. Ownership and temporary resources are handled per contract.

```mermaid
sequenceDiagram
    participant A as Application / Runtime
    participant W as FFI wrapper
    participant L as External library
    A->>W: Call high-level operation
    W->>W: Validate and marshal arguments
    W->>L: Call per ABI
    L->>L: Execute function
    L-->>W: Result / error code
    W->>W: Convert and validate result
    W-->>A: Return high-level result
```

An FFI may be implemented via auto-generated wrapper code, binding declarations, native stubs, function pointers, or runtime mechanisms. Regardless of implementation, the ABI contract must remain exact.

## 3. Symbols and Function Linking

To call a library function, the caller must find the address of the corresponding executable code. This process usually relies on symbols.

### 3.1. What Is a Symbol?

A symbol is a name or identifier at the object-file/shared-library level representing an exported function, variable, or entity. Linkers or dynamic loaders use symbols to connect caller references to implementations.

A symbol may:
- Be publicly exported.
- Be visible only internally within a module.
- Be renamed by name mangling.
- Carry a version or namespace per platform rules.
- Not exist in the current build.

### 3.2. Static Linking and Dynamic Linking

- **Static linking:** library code or needed portions are linked into the executable artifact at build time.
- **Dynamic linking:** the program depends on shared libraries loaded and bound at runtime or during startup.

Dynamic loading allows locating a library by path or name, then looking up symbols and obtaining function pointers. It is flexible but adds failure modes: missing library, wrong architecture, missing symbol, incompatible version, or missing dependencies.

### 3.3. Name Mangling

Some compilation environments transform function names into binary symbols encoding overload info, namespaces, parameter types, or compiler rules. This mechanism is called **name mangling**.

If two compilers use different mangling rules, callers may fail to find symbols even when source function names match. A stable ABI typically exports controlled symbol names, such as a C-style function set or a versioned function pointer table.

### 3.4. Symbol Visibility

Exporting only necessary symbols helps:
- Shrink the public ABI surface.
- Prevent name collisions.
- Keep internal implementations free to change.
- Prevent accidental dependencies on private symbols.

Once a symbol is treated as part of a public ABI, renaming it or changing its signature can break previously compiled callers.

### 3.5. Dynamic Loading and Function Pointers

A program may load a library and retrieve a function address by symbol. A function pointer is valid only while:
- The library remains loaded.
- The symbol matches the expected version.
- The function pointer type matches the ABI.
- The calling convention matches.
- It is not called after the module has unloaded.

If a function pointer remains stored in a callback or task after the library unloads, calling it may jump into invalid unmapped code.

## 4. Calling Convention

The **calling convention** defines how caller and callee coordinate at the machine level:
- Whether arguments are passed in registers or on the stack.
- Which registers carry arguments and results.
- Which registers caller/callee must preserve.
- How the stack is aligned.
- Who cleans up stack space used for arguments.
- How structs, vectors, or large values are passed.
- How results are returned.

### 4.1. Why Is Calling Convention Important?

Two sides may agree a function takes three arguments yet disagree on where they reside. The caller places arguments by one rule; the callee reads by another. The result can be garbage values, stack corruption, or crashes.

### 4.2. Registers and Stack

The CPU architecture and platform ABI dictate which arguments go into registers, which sit on the stack, and what happens when registers run out. Some data types follow special rules, such as floating-point, vector, or struct types.

One should not deduce the calling convention solely from the CPU architecture. One CPU can have multiple ABIs or calling conventions.

### 4.3. Stack Alignment and Register Preservation

The callee may assume the stack is aligned to a specific boundary. If the caller violates that, machine instructions or compiler-generated code may access misaligned addresses.

The ABI also specifies which registers must remain unchanged after a call. If either side fails to preserve the right registers, caller state can be corrupted.

### 4.4. Variadic Functions

Functions accepting a variable number of arguments (variadic) usually require special rules so caller and callee agree on passing and decoding arguments. Data types may undergo default promotions or ABI-specific rules.

Variadic interfaces are difficult to type-check at compile time and error-prone via FFI. When designing a stable ABI, prefer functions with explicit argument counts and types, or pass a versioned/sized struct.

### 4.5. Struct Returns and Aggregate Passing

Structs or aggregates may be passed directly in registers, on the stack, or via a hidden caller-allocated pointer. Handling depends on the ABI, size, alignment, and field types.

An FFI declaration with the wrong struct-return rule can shift subsequent arguments and cause misreads even in simple functions.

## 5. Data Types at the ABI Boundary

Not all runtime data types have stable binary representations or are compatible with other runtimes. Use types whose sizes and semantics are clearly defined in the ABI.

### 5.1. Size and Signedness

Types such as `int`, `long`, `size_t`, and pointer-sized integers can differ in width across platforms or ABIs. A 64-bit value on the caller side cannot automatically be passed to a 32-bit parameter on the callee side without conversion rules.

Clearly specify:
- Bit width.
- Signed vs. unsigned.
- Valid value range.
- Overflow rules.
- Types used for lengths and indices.

Illustrative example using fixed-width types:

```text
function process_bytes(
    data_pointer,
    byte_count_u64
) -> status_i32
```

This is a conceptual signature: a pointer to data, an unsigned 64-bit length, and a signed 32-bit status code. Actual type names must map to ABI types supported by the platform.

### 5.2. Booleans

A boolean may be represented as one byte, one word, or an integer type with true/false conventions. Some ABIs require `false` to be 0 and `true` to have a specific representation; do not assume all runtimes share the same layout.

At an FFI boundary, fixed-width integers or well-defined ABI boolean types can be used.

### 5.3. Enums

An enum in one environment may use a platform-dependent size or depend on compiler options. When an enum crosses an ABI, specify its underlying representation and valid values. Do not add new enum variants without checking how old callers handle unknown values.

### 5.4. Floating-Point

The ABI specifies how floating-point numbers are passed and returned, yet both sides must still agree on:
- Representation format.
- Precision.
- NaN and infinity handling.
- Rounding behavior across transformations.
- Alignment and register class.

If data requires financial precision or standardized formatting, do not assume floats on both sides share identical semantics in all operations.

### 5.5. Pointers and Integers

A pointer is an address within a single process's address space. Pointers must not be treated as integers to be persisted long-term, sent over networks, or shared across independent processes. Pointer width can differ between 32-bit and 64-bit architectures; pointers also have distinct alignment and lifetime rules.

Opaque handles are generally safer than exposing an object's internal layout to callers.

## 6. Struct Layout, Alignment, and Padding

When passing structs across FFI, both sides must agree on:
- Field order.
- Size of each field.
- Alignment of each field.
- Padding between fields.
- Packing rules.
- Struct alignment and total size.
- Rules for future struct extension.

### 6.1. Padding

Compilers may insert padding bytes to align fields per ABI requirements. Thus, total struct size does not necessarily equal the sum of field sizes.

```text
struct Example:
    field_a: uint8
    field_b: uint32
```

If `field_b` requires 4-byte alignment, the compiler may insert padding after `field_a`. Caller and callee must share a compatible layout; offsets cannot be guessed merely by summing field widths.

### 6.2. Packing

Some compilers or declarations allow changing packing/alignment. Different packing rules between two sides cause field offset mismatches. Packed structs can also cause unaligned accesses, harming performance or violating hardware requirements.

Do not enable packing arbitrarily just to shrink structs. Packing rules must be explicitly agreed upon in the ABI.

### 6.3. Versioned Structs

One way to evolve an ABI is adding size/version fields:
- The caller passes the struct size it knows.
- The callee reads only fields within the region supplied by the caller.
- New fields take default values when older callers omit them.
- Reserved fields have explicit usage rules.

```text
struct Options:
    struct_size: uint32
    version: uint32
    flags: uint64
    reserved: uint64
```

This mechanism is safe only when both sides agree on offsets, alignment, and size/version handling. Never read past the memory allocated by the caller.

### 6.4. Opaque Structs

If callers do not need to inspect internal fields, expose an opaque handle rather than the full struct. Callers merely store and pass the handle back through API functions.

This lets the library change internal layout without breaking the ABI, provided handle creation, usage, and destruction remain compatible.

## 7. Strings, Arrays, and Buffers

Strings and arrays commonly cause bugs because two runtimes may represent them differently.

### 7.1. NUL-Terminated Strings

Some ABIs use byte strings terminated by a NUL byte. Callers must ensure:
- The buffer has a terminator.
- Encoding is agreed upon.
- No pointer to a temporary expired string is passed.
- The callee does not read past the terminator.
- Embedded NULs are handled per contract.

NUL-terminated strings lack an explicit length; if data is untrusted or may contain NUL bytes, a pointer + length pair is usually clearer.

### 7.2. Pointer and Length

A buffer is often represented by a pointer plus length. The contract must define:
- Is length measured in bytes, code units, or elements?
- Can the pointer be null when length is 0?
- May the buffer be mutated?
- Does the callee retain the pointer after returning?
- Are there alignment requirements?
- Who is responsible for allocating and freeing?

```text
function transform(
    input_pointer,
    input_length,
    output_pointer,
    output_capacity,
    output_length_pointer
) -> status
```

This is a conceptual interface pattern. Caller-allocated output buffers clarify ownership, though behavior when capacity is insufficient must be defined.

### 7.3. Arrays and Slices

A slice is typically a pointer + length, sometimes with capacity or stride. Do not pass a high-level array object directly unless its layout is guaranteed by the ABI.

For multi-dimensional arrays or non-contiguous data, specify:
- Row-major vs. column-major.
- Stride in bytes or elements.
- Alignment.
- Size along each dimension.
- Whether non-contiguous memory is allowed.

### 7.4. Encoding

Both sides must agree on encoding and error handling:
- UTF-8.
- UTF-16.
- UTF-32.
- Protocol-specific byte encodings.
- Strings restricted to ASCII or a limited character set.

Do not assume `char` is always a Unicode character or a single code point. String byte length differs from code point or grapheme count.

### 7.5. Endianness and Serialized Data

Within a single process on one architecture, the ABI typically defines scalar representation per platform. However, if buffers are persisted, sent over a network, or exchanged across different architectures, use a serialization format with explicit endianness and versioning.

A function call ABI does not replace protocol serialization.

## 8. Marshalling and Data Conversion

**Marshalling** is the process of converting data from the caller's representation model into the form expected by the callee; **unmarshalling** converts results back.

### 8.1. When Is Marshalling Needed?

- High-level strings must be converted to byte buffers and lengths.
- Objects must be converted to opaque handles.
- Arrays must be converted to pointers + counts.
- Booleans/enums must be normalized to ABI representations.
- Structs must conform to ABI layout.
- Data must undergo encoding conversion.
- Callbacks must be converted to function pointers and context pointers.

### 8.2. Copy or Borrow?

A wrapper may:
- Copy data into a dedicated ABI buffer.
- Borrow an existing buffer for the call's duration.
- Pin or retain a buffer to prevent relocation/reclamation.
- Transfer ownership to the library.
- Return a handle to library-owned data.

Each approach carries distinct costs and lifetime contracts. Copying is simple but consumes time/memory; borrowing is faster yet requires buffer stability; ownership transfer requires clear deallocation rules.

### 8.3. Cost of the FFI Boundary

An FFI call can incur overhead for:
- Type conversion and data validation.
- Copying/marshalling payloads.
- Pinning or retaining objects.
- Converting string encodings.
- Creating wrappers/handles.
- Locking or synchronizing between two runtimes.
- Switching thread or scheduler contexts.

For small functions called very frequently, boundary overhead can outweigh the work inside. Batching multiple items into one call can reduce this, though latency and error granularity trade-offs must be weighed.

### 8.4. Batching Across FFI

Instead of calling a foreign function per item, a wrapper can submit an array or batch:
- Reduces boundary crossings.
- Amortizes repetitive type conversion overhead.
- Increases opportunities for vectorized processing on the callee side.

In return, batching requires rules for partial failures, ordering, maximum batch size, and identifying which items failed.

## 9. Cross-Boundary Ownership and Lifetime

Ownership rules are one of the most critical parts of FFI. Two runtimes may use different allocators, garbage collectors, or resource managers. One side should not free resources allocated by the other unless the ABI specifies compatible allocators.

### 9.1. Common Ownership Models

- **Caller-owned:** caller allocates and keeps ownership; callee borrows only for the call's duration.
- **Callee-owned:** callee creates the data; caller uses it per API and must call a matching release function.
- **Ownership transfer:** caller transfers ownership to callee or vice versa.
- **Shared/borrowed:** multiple parties access within a controlled lifetime, possibly needing reference counting or handles.
- **Opaque handle:** caller does not manage layout and only holds a token/handle operated through the API.

### 9.2. Allocator Boundary

Do not allocate in one runtime and free with another runtime's allocator without a compatible contract. Two allocators may differ in metadata, heaps, alignment, or block management.

A safe pattern has the library provide matching create and destroy functions:

```text
handle = library_create(options)

if handle is valid:
    library_use(handle)
    library_destroy(handle)
```

If a library returns buffers it allocates itself, it should supply a matching release function or let the caller supply output buffers.

### 9.3. Pointer Lifetimes

A pointer is valid only while the memory remains allocated and unmoved/unreclaimed. Specify whether it is:
- Used only while the function is executing.
- Retained until a callback completes.
- Retained until the handle is released.
- Prohibited from use after close/destroy.
- Mutable by the callee.

Never return a pointer to a stack variable or temporary buffer for the caller to use after the function returns.

### 9.4. Garbage-Collected Runtimes

If the caller uses a garbage collector, passing raw pointers to a native library can lead to objects being moved or collected if the runtime does not know they are borrowed. Pinning, native allocations, stable handles, or contracted reference-retaining regions are required.

Conversely, a native library must not retain pointers to GC-managed objects past the end of the pin/borrow scope.

### 9.5. Reference Counting and Handles

Reference counting can share lifetimes, yet must avoid:
- Double releases.
- Reference leaks.
- Unreclaimed cycles.
- Releases while callbacks are still running.
- Calling functions on destroyed handles.

Opaque handles with explicit retain/release APIs are generally easier to control than sharing internal objects directly across two runtimes.

## 10. Error Handling Across FFI

Errors must be represented in ways both sides understand. Never assume one runtime's exceptions or unwinding mechanism can traverse another runtime.

### 10.1. Status Codes

An ABI may return a status code and write results via output parameters. The caller checks the status before using outputs.

```text
status = library_operation(input, output)

if status == STATUS_OK:
    consume(output)
else:
    translate_status_to_runtime_error(status)
```

Clearly define:
- Success value.
- Error categories.
- Whether errors are retryable.
- Whether outputs are valid on failure.
- Where detailed error information is retrieved.
- Whether there is an error object or message buffer.

### 10.2. Error Codes and Thread-Local Error State

Some APIs return error codes directly; others store them in thread-local state or a context. If the caller invokes another function before reading the error state, error details may be overwritten.

Wrappers should read and translate errors immediately per the API contract, without intervening unrelated operations.

### 10.3. Exceptions Should Not Arbitrarily Cross an ABI Boundary

Exceptions, stack unwinding, and destructor semantics can depend on runtime and compiler. Allowing exceptions to cross an unspecified ABI can corrupt the stack or leave cleanup inconsistent.

A stable boundary usually catches errors on the originating side and translates them into status codes, error handles, or error callbacks per contract.

### 10.4. Errors Inside Callbacks

When a caller-supplied callback is invoked from the library, define how the callback reports errors. Do not let exceptions from a callback unwind through library code unless supported by the ABI. The wrapper can catch errors at the callback boundary, record state, and return an error code per protocol.

### 10.5. Partial Success

A batch function may process part of the input and then fail. The ABI must specify:
- Is the count of processed elements returned?
- Are per-element results provided?
- Are already-processed items rolled back?
- Can the remainder be retried?
- How is side-effect ordering guaranteed?

Do not assume a failure status means no side effects occurred.

## 11. Callbacks, Threads, and Reentrancy

FFI is not limited to calls from caller into library. A library can call back into application-registered callbacks.

### 11.1. Callback Function Pointers

A callback typically comprises:
- A function pointer.
- A context/user-data pointer.
- Calling rules and calling convention.
- Callback lifetime rules.
- Execution thread rules.
- Unregistration rules.
- Error reporting and cancellation conventions.

The context pointer lets multiple registrations reuse the same callback function while preserving separate state.

### 11.2. Callbacks May Run on Different Threads

A library may invoke callbacks:
- Synchronously inside the registration or current API call.
- On an internal worker thread.
- On the library's event loop.
- On a caller-designated thread.
- After an asynchronous operation completes.

The caller must know where callbacks run. If a runtime enforces thread affinity, the callback may need to dispatch back onto the appropriate thread/event loop before touching that runtime's objects.

### 11.3. Reentrancy

A callback may call back into the library while the library is still executing an operation. This is **reentrancy**. If the library holds locks or is in an intermediate state, nested calls can deadlock or break invariants.

The contract must clarify:
- Can callbacks run synchronously?
- May they call back into APIs of the same library?
- Can callbacks nest?
- Can callbacks execute concurrently?
- Are any locks held while invoking callbacks?

### 11.4. Callback Lifetime and Unregistration

Unregistering a callback does not necessarily mean active callbacks have finished. If the caller frees the context immediately after unregistering while a callback is in flight, the library may access freed memory.

A safe protocol may:
1. Prevent new callbacks from being scheduled.
2. Unregister.
3. Wait for active callbacks to complete or receive drain confirmation.
4. Free the context and function pointer wrapper.

### 11.5. Callbacks and Cancellation

If a callback represents I/O or job completion, cancellation can race with the callback. Define whether callbacks can still arrive after cancellation and which state is terminal. Request IDs/generations help discard stale callbacks.

## 12. Thread Safety and Synchronizing Two Runtimes

When two components access shared state or call into each other from multiple threads, ABI thread safety must be defined.

### 12.1. Thread-Safe Does Not Mean Everything Is Safe

A library may let multiple threads call independent functions while disallowing:
- Concurrent use of the same handle.
- Calling destroy while an operation is running.
- Nested callback invocations.
- Mutating configuration while requests are in flight.
- Accessing the same buffer from multiple threads.

ABI/API documentation must explicitly state supported concurrency levels.

### 12.2. Thread Affinity

Some runtime objects may only be touched on the thread or event loop that created them. If a library invokes a callback on an internal thread, the wrapper must marshal the callback onto the owning thread before operating on those objects.

### 12.3. Lock Boundaries

If the caller holds a lock while calling a foreign function, and the library calls a callback back into the caller, the callback may attempt to acquire the same lock. This creates deadlock or reentrancy bugs.

Define lock ordering and avoid invoking callbacks while holding internal locks when possible. If unavoidable, explicitly document callback constraints.

### 12.4. Blocking Behavior

A foreign function may block for a long time even behind a simple-looking API. The wrapper must know:
- Is the function blocking?
- Are timeouts/cancellation supported?
- Can it be called from an event loop thread?
- Is a worker pool required?
- Does it hold locks or resources while waiting?

## 13. ABI Compatibility and Versioning

An ABI may be consumed by previously built binaries. Therefore, small implementation changes can sometimes break compatibility without changing the source-level API.

### 13.1. Changes Prone to Breaking an ABI

- Changing symbols or name mangling.
- Changing calling conventions.
- Changing parameter or return types.
- Changing struct size/alignment.
- Adding/removing fields in ways that alter layout.
- Changing enum representations.
- Changing ownership or lifetimes.
- Changing callback/threading semantics.
- Changing error codes or error-return rules.
- Changing allocation/deallocation mechanisms.

### 13.2. Semantic Compatibility

A binary may still load and invoke functions while behavior has changed. For example, previously a caller could retain a pointer until release, whereas now the library permits use only during the call. This is a breaking contract change even though symbols and signatures are unchanged.

### 13.3. Versioning Strategies

An ABI can use:
- Shared library versioning.
- Version fields in structs/options.
- Symbol versioning.
- Capability queries.
- Sized/versioned function tables.
- New APIs with new symbols instead of altering old signatures.
- Reserved fields for controlled extension.

Do not rely solely on version numbers; define behavior when caller and callee versions differ.

### 13.4. Capability Negotiation

Callers can query which features a library supports instead of inferring from version strings. For instance:
- Are asynchronous operations supported?
- Are callbacks on caller threads supported?
- Is the new data format supported?
- What batch size limits apply?

Capability queries allow incremental evolution without forcing simultaneous upgrades across all parties.

### 13.5. ABI Stability and Implementation Flexibility

The larger the public ABI, the harder it is to evolve the library. Keeping structs opaque, exporting minimal symbols, and using handles and versioned options give implementations room to evolve while preserving binary contracts.

## 14. Wrappers and Safe FFI Architecture

The entire application should not depend directly on a foreign library's ABI details. A wrapper establishes a clean boundary:
- Validating input data.
- Converting types.
- Managing ownership.
- Normalizing errors.
- Dispatching callbacks to the right execution context.
- Managing versions/capabilities.
- Tracking resources and cleanup.

### 14.1. Thin Wrappers and Safe Wrappers

A **thin wrapper** maps almost directly to ABI functions. It helps when minimal overhead is required, though callers must fully understand all rules.

A **safe wrapper** exposes a higher-level API hiding pointers, handles, and lifetimes. It may copy data, hold references, pin buffers, or use automatic cleanup mechanisms to protect callers.

Safe wrappers may add overhead; the goal is reducing risk and centralizing checks in one place.

### 14.2. Separate ABI Types from Domain Types

Do not use internal library structs directly as domain types throughout the application. Translate them into runtime domain objects at the boundary.

This ensures:
- ABI changes do not ripple across the entire application.
- Data is validated immediately at the boundary.
- Errors and unknown enums are normalized.
- Ownership stays controlled.
- Wrappers can be tested independently of the real library.

### 14.3. Handle-Based Interfaces

An API using opaque handles might conceptually look like:

```text
status = engine_create(options, &engine_handle)
status = engine_execute(engine_handle, request, &result)
engine_destroy(engine_handle)
```

Callers do not know the engine's layout. The library manages internal state and validates handles on each operation.

### 14.4. Limiting Crossing Frequency

If a logical operation involves thousands of tiny FFI calls, boundary overhead can become significant. Mitigations include:
- Creating batch APIs.
- Passing arrays/segments.
- Keeping handles alive longer instead of repeatedly creating/destroying them.
- Performing multiple steps on the library side.
- Using asynchronous operations when wait times are high.

However, large batches require clear partial-result reporting, cancellation, and memory limits.

## 15. Security at the FFI Boundary

FFI often bridges code with different trust levels or management models. This boundary must be treated as a perimeter receiving potentially invalid data and calls.

### 15.1. Validate All Parameters

Verify:
- Null pointers and alignment.
- Lengths/capacities and overflow during size calculations.
- Out-of-range enums/flags.
- Destroyed handles or handles not belonging to the library.
- Sufficient buffer capacity.
- String encoding and terminators.
- Struct version/size.
- Whether callback/context are still valid.
- Caller permissions for requested resources.

Never trust input merely because it comes from an "internal" component; memory corruption bugs or untrusted plugins can produce malformed inputs.

### 15.2. Prevent Integer Overflow

When computing `count * element_size`, multiplication can overflow before capacity checks run. Check bounds prior to multiplying or use checked arithmetic.

### 15.3. Pointers Cannot Be Fully Validated

A non-null address does not prove a memory region is valid, large enough, or still alive. Rely on ownership contracts, OS protections, and wrapper-controlled buffer origins. An arbitrary raw pointer cannot be made safe by a null check alone.

### 15.4. An ABI Boundary Is Not a Sandbox

Calling a native library in the same process typically provides no sandbox. Foreign code can access the process address space and crash the entire process. When isolating untrusted code or high-risk plugins, a process boundary or sandbox is more appropriate than direct FFI.

### 15.5. Validate Symbols and Loaded Libraries

Dynamic loading must verify library provenance, paths, signatures, or hashes according to the threat model. Avoid loading libraries from attacker-writable directories or relying on uncontrolled search paths.

## 16. Testing and Diagnosing FFI

An FFI layer can work on a developer machine yet fail on another architecture, compiler, or library version. Test at both compile/link time and runtime.

### 16.1. ABI Layout Testing

- Verify `sizeof`/alignment of structs.
- Verify offsets of each field.
- Verify enum and integer widths.
- Verify calling conventions and return types.
- Verify symbol exports/imports.
- Verify version/capability negotiation.

Compile-time static assertions on the native side and layout-comparison tests from the wrapper side can be used.

### 16.2. Ownership Testing

- Caller-owned buffers are not retained after the function returns.
- Callee-owned buffers are released through the right API.
- Double-destroy is handled safely per contract.
- Callback contexts are freed only after callbacks drain.
- Async buffers are reused only after completion.
- Stale or invalid handles are rejected.

### 16.3. Error and Callback Testing

- Foreign functions return each error code.
- Exceptions do not cross the boundary.
- Callbacks raise errors.
- Callbacks execute on different threads.
- Reentrant callbacks.
- Unregistering while callbacks are running.
- Cancellation racing with completion.
- Partial batch failures.
- Library unloading while function pointers remain.

### 16.4. Platform Matrix Testing

Test across supported combinations:
- 32-bit and 64-bit if applicable.
- Target CPU architectures.
- Different operating systems and ABIs.
- Supported compilers/toolchains.
- Debug and optimized builds.
- Compatible library versions.

### 16.5. Diagnostic Tools

Useful tools include:
- Symbol inspection tools.
- Linker diagnostics.
- ABI comparison tools.
- Memory sanitizers or address checkers.
- Crash dumps and stack traces.
- Logging with handle/request IDs.
- Minimal native test harnesses to separate wrapper bugs from application bugs.

When crashing at an FFI boundary, stack traces may point to where corruption was detected rather than where the contract was violated. Inspect both sides and all data crossing the boundary.

## 17. Comprehensive Example: Wrapper Calling an Image Processing Library

Suppose an application needs to call a native library to transform images. The library accepts a pixel buffer, dimensions, and options, returning a status.

### 17.1. Conceptual ABI Contract

```text
status transform_image(
    const byte* input_pixels,
    uint64 input_length,
    uint32 width,
    uint32 height,
    uint32 pixel_format,
    byte* output_pixels,
    uint64 output_capacity,
    uint64* output_length
)
```

The contract must define:
- `pixel_format` is an enum with fixed values.
- Is `input_pixels` read only during the call or retained?
- Is `output_pixels` allocated by the caller or the library?
- When is `output_length` valid?
- May input and output buffers overlap?
- What alignment is required?
- Which status code indicates insufficient buffer capacity?
- Can partial output be written?

### 17.2. High-Level Wrapper

```text
function transform(image):
    validate_dimensions(image)
    input_bytes = encode_pixels(image)
    output_buffer = allocate_expected_capacity(image)

    status, output_length = native_transform(
        input_bytes.pointer,
        input_bytes.length,
        image.width,
        image.height,
        image.format,
        output_buffer.pointer,
        output_buffer.capacity
    )

    if status != STATUS_OK:
        release(output_buffer)
        raise translated_error(status)

    result = decode_pixels(output_buffer[0 : output_length])
    release(output_buffer)
    return result
```

This is illustrative pseudocode. The wrapper validates dimensions, normalizes formats, manages buffers, and translates native statuses into runtime errors. In real implementations, handle overflow when computing capacity, alignment, pinning, and cleanup on all exit paths.

### 17.3. Why Wrappers Are Useful

If the library changes its ABI, only the wrapper needs updating. Application logic continues working with high-level image types and errors without depending directly on native pointers, integer widths, or status codes.

## 18. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Identical APIs mean compatible ABIs." | ABIs also specify symbols, calling conventions, layouts, alignments, and ownership. |
| "FFI only needs to know the function name." | Exact parameter types, return type, calling convention, and lifetimes are needed. |
| "Same CPU architecture always means identical ABI." | One architecture can have multiple ABIs/calling conventions and toolchains. |
| "Structs with the same name and fields share the same layout." | Padding, alignment, packing, and underlying types may differ. |
| "Any non-null pointer is valid." | A pointer may point to wrong, too-short, freed, or inaccessible memory. |
| "Memory can be freed with any allocator." | Allocation and deallocation must follow the same ownership/allocator contract. |
| "The GC automatically keeps objects alive when native code holds raw pointers." | The runtime may not know about native pointers; pinning, handles, or lifetime mechanisms are required. |
| "Exceptions can cross any FFI boundary." | Unwinding depends on ABI/runtime; translate errors into statuses or error objects per contract. |
| "Canceling a callback means it will never run again." | Enqueued or running callbacks may still exist; unregister/drain is required. |
| "Thread-safe means the same handle can be called concurrently." | Thread safety must be defined per handle, operation, and callback. |
| "Function pointers remain usable after unloading a dynamic library." | Function pointers into an unloaded module are no longer valid. |
| "Direct FFI creates a sandbox for plugins." | Native code in the same process can corrupt the entire process; use process/sandbox boundaries for isolation. |
| "Loading a binary means full compatibility." | Semantic contracts around ownership, errors, callbacks, and behavior must also match. |
| "Batching across FFI is always faster." | Batching reduces crossings but can increase latency, memory, and partial-failure complexity. |

## 19. Self-Check Exercises

### Exercise 1. API and ABI

Two libraries expose `calculate(value)` with identical API documentation, yet one library uses a different calling convention.

- Why cannot the caller rely solely on function name and meaning?
- Which ABI components must be checked?
- Which part does a wrapper solve?

**Hint:** Check symbols, calling conventions, argument/result types and layouts, registers/stack, and alignment. Wrappers map calls to the proper ABI and normalize data.

### Exercise 2. Struct Layout

A struct contains a byte flag, a 32-bit integer, and a pointer.

- Why might total size not equal the sum of field sizes?
- What happens if caller and callee use different packing?
- How can opaque handles help?

**Hint:** Padding and alignment may be inserted. Wrong offsets cause the callee to read fields incorrectly. Opaque handles avoid publishing internal layouts.

### Exercise 3. Buffer Ownership

A library returns a pointer to a buffer it allocated.

- Which allocator should the caller use to free it?
- What happens if the caller retains the pointer after calling destroy?
- Which API design makes ownership clearer?

**Hint:** Use the library's release function or caller-allocated output buffers. Pointers after destroy can dangle; clearly document owner and lifetime.

### Exercise 4. GC and Native Pointers

A runtime manages objects with a GC, yet a native library retains a raw pointer after the call returns.

- Does the GC know the library holds the pointer?
- When is pinning or a handle needed?
- When must the library stop accessing it?

**Hint:** The GC may be unaware of raw pointers. Pinning/handles or stable native buffers are needed for the full lifetime; release once the operation/callback finishes.

### Exercise 5. Exceptions Across Boundaries

A foreign function invokes an application callback. The callback throws an exception.

- Why should exceptions not unwind arbitrarily through the library?
- How should the wrapper handle it?
- How should errors be reported back to the library?

**Hint:** ABIs/runtimes may have incompatible unwinding. Catch at the callback boundary, record error state, and return a status/callback result per contract.

### Exercise 6. Callbacks and Shutdown

An application unregisters a callback and immediately frees the context. An already-enqueued callback is still waiting to run.

- What race condition occurs?
- What semantics should unregister provide?
- When is it safe to free the context?

**Hint:** The callback may access a freed context. Prevent new callbacks, drain/wait for active callbacks, and free only once no borrowers remain.

### Exercise 7. Versioned Structs

A newer library adds a field to an options struct.

- What bug can older callers trigger if the callee reads the entire new struct?
- How do size/version fields help?
- Why are default rules for missing fields necessary?

**Hint:** The callee may read past the caller's buffer. Size/version indicates what the caller supplied; new fields need default and reserved policies.

### Exercise 8. Dynamic Loading

A plugin loads successfully but lacks an optional symbol; later the plugin is unloaded while callbacks remain registered.

- How should missing symbols be handled?
- Why are function pointers dangerous after unload?
- What steps make unloading safe?

**Hint:** Query capabilities or fall back explicitly. Prevent new callbacks, unregister and drain callbacks, release function pointers/handles, and only then unload the module.

## Takeaways

- An API describes the programming contract; an ABI describes the binary contract; FFI enables calling and exchanging data across that boundary.
- FFI calls require compatible symbols, calling conventions, data types, layouts, and linking rules.
- Sizes, signedness, enum representations, alignments, and padding must be explicitly defined.
- Strings, arrays, and buffers require explicit encodings, lengths, capacities, alignments, and lifetimes.
- Marshalling converts data between models; batching reduces crossings but requires partial-failure handling.
- Ownership must clarify who allocates, who frees, when pointers expire, and which allocator is used.
- GCs do not automatically protect raw pointers held by native code; pinning, handles, or stable buffers are required.
- Exceptions, callbacks, cancellation, and thread affinity need explicit semantics at the boundary.
- Versioning should minimize the public ABI, using opaque handles, size/version fields, and capability negotiation when appropriate.
- In-process FFI is not a sandbox; native code can corrupt the entire process.
- Testing must cover layout, symbols, ownership, callbacks, error paths, compilers, architectures, and library versions.
- These principles apply to **the runtime of programs and software in general**, independent of any specific programming language.
