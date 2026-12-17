# Passing Arguments, Returning Values, and Data Layout Across Boundaries

When one component calls a function in another module, a separately compiled library, a plugin, or another runtime, both sides must agree on how the call is represented at the machine level. The caller must know where arguments go; the receiver must know how to read them; both must understand return values, struct layout, data type sizes, alignment, memory ownership, and lifetime. If the two sides interpret these differently, the program may compile cleanly yet still read wrong data, corrupt the stack, or release resources improperly.

The **ABI (Application Binary Interface)** is the set of binary conventions allowing compiled components to interact. This lesson focuses on three especially critical parts of an ABI: **passing arguments**, **returning values**, and **data layout** across module, library, language, or runtime boundaries.

This lesson belongs to the **ABI and Interoperability** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope is the runtime of **programs and software in general**, not tied to any specific programming language. Examples use common function-call models and data structures; specific rules depend on CPU, operating system, compiler, ABI, object format, and runtime.

## 1. Where Do Binary Boundaries Appear?

A program can be split into multiple independently built components:

- An executable calling a shared library.
- One module calling a function in another module.
- A plugin loaded into a host process.
- A component written in one language calling a library written in another.
- A runtime calling a native function, or vice versa.
- A process communicating with the kernel via the system-call ABI.
- A native component invoking a callback provided by another component.

In every case, both sides must agree on how information is passed. Using the same compiler, language, or source-level API is still not enough by itself to guarantee ABI compatibility.

For example, the caller may place the first argument in a register, while the callee reads it from the stack. Or both sides call a structure `Point`, yet one orders fields differently, uses different padding, or applies different alignment. The result is misinterpreted data.

## 2. What Is an ABI?

An **ABI (Application Binary Interface)** defines how compiled components interact at the binary level. An ABI may cover:

- Calling convention: how arguments are passed and values returned.
- Register usage: which registers hold arguments and results, and which must be preserved.
- Stack layout and stack alignment.
- Data type representation: size and representation of types.
- Aggregate layout: field placement, padding, and alignment of structs/records.
- Symbol naming and name mangling.
- Linkage, symbol visibility, and dynamic linking rules.
- Exception/unwind conventions.
- Thread-local storage and certain other runtime rules.
- Conventions for interacting with the operating system, including the system-call ABI at the kernel boundary.

An ABI is not a single universal standard across all systems. It is a concrete contract for a specific platform, architecture, and build environment.

### 2.1. ABI Differs from API

An **API (Application Programming Interface)** is the interface at the source or programming level: function names, parameters, data types, behavior, and contract used by programmers.

An **ABI** is the binary convention allowing compiled code to execute that communication.

| Aspect | API | ABI |
| --- | --- | --- |
| Description level | Source-level or logical interface | Binary-level interface |
| Direct consumer | Programmers and compilers | Compilers, linkers, loaders, runtimes, and machine code |
| Example | A function taking an integer and returning a result | Which register holds the integer, where the result is returned |
| Change impact | May require editing and recompiling source | May render old binaries incompatible |
| Scope | Names, types, semantics, and contracts | Calling convention, layout, symbols, unwinding, and binary rules |

An API can keep the same function name while the ABI changes. For instance, a library might change how a struct is passed or change a field's size; the source code still looks similar, yet older binaries can no longer invoke it correctly.

Conversely, an ABI can remain stable while the high-level API is extended with new functions.

### 2.2. ABI Differs from ISA

An **ISA (Instruction Set Architecture)** specifies CPU instructions, architectural registers, memory access types, and machine behaviors software can depend upon.

The ABI builds upon the ISA but answers a different question: how software components coordinate calls to each other.

Two systems can share the same ISA yet have different ABIs. A single CPU can run different operating systems or binary environments with distinct calling conventions and object formats.

## 3. What Is a Calling Convention?

A **calling convention** is the part of the ABI specifying how caller and callee exchange arguments, results, and execution state during a function call.

It typically determines:

- Whether arguments are passed via registers or stack.
- Order of argument allocation.
- Which registers carry integer, pointer, and floating-point arguments.
- Which registers the caller must preserve.
- Which registers the callee must preserve.
- Stack alignment before and during the call.
- How values are returned.
- How variadic arguments are handled.
- Who adjusts the stack after the call.
- Rules for hidden parameters or return buffers.

Two functions with the same name and parameter types at the source level but different calling conventions cannot call each other directly.

### 3.1. Caller and Callee

- **Caller:** the component performing the call.
- **Callee:** the function or component being called.

A function call requires a shared contract:

1. Caller prepares arguments per convention.
2. Caller transfers control to callee.
3. Callee reads arguments from expected locations and types.
4. Callee performs the work.
5. Callee places the result per convention.
6. Control returns to caller.
7. Caller resumes and consumes the result.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant A as ABI contract
    participant F as Callee
    C->>A: Prepare arguments per calling convention
    A->>F: Pass registers / stack / memory
    F->>F: Read arguments and execute
    F->>A: Place return value per ABI
    A->>C: Return control and result
    C->>C: Resume execution
~~~

If caller and callee do not follow the same contract, bugs can occur even when each side compiles successfully on its own.

## 4. Passing Arguments via Registers

Many ABIs pass the first several arguments in registers to reduce memory operations and speed up calls.

Illustrative example:

~~~text
function calculate(a, b, c)

Caller:
    register R1 = a
    register R2 = b
    register R3 = c
    call calculate

Callee:
    a = R1
    b = R2
    c = R3
~~~

This is only a hypothetical model. Real ABIs may use separate register groups for integers, pointers, and floating-point arguments; the number of register-passed arguments also varies.

### 4.1. Register Groups by Data Type

Some ABIs classify arguments by register class:

- Integer registers for integers, enums, or pointers.
- Floating-point/vector registers for floating-point numbers and vectors.
- Stack or memory area for arguments that no longer fit in registers.
- Dedicated registers or slots for hidden arguments per ABI rules.

A struct may be classified into one or more register classes depending on size and layout. One cannot assume every struct is always passed as a pointer.

### 4.2. Why Argument Ordering Matters

Caller and callee must agree on allocation order. If the caller puts the first argument in register A while the callee reads register B, values will be swapped or misread.

Some ABIs have independent allocation rules for integer and floating-point arguments; others use combined rules. When arguments are complex or exceed available registers, fallback rules onto the stack must also match.

## 5. Passing Arguments via the Stack

When registers are insufficient or the ABI specifies an argument belongs on the stack, the caller places the data in the stack area according to the agreed layout.

~~~text
Higher addresses
+---------------------------+
| argument N                |
+---------------------------+
| argument N-1              |
+---------------------------+
| ...                       |
+---------------------------+
| argument 2                |
+---------------------------+
| argument 1                |
+---------------------------+
| return address / frame    |
+---------------------------+
Lower addresses
~~~

This diagram illustrates just one layout. Whether the stack grows from high to low addresses or vice versa, and the placement of return addresses, frame pointers, spill slots, and argument areas depend on the architecture and ABI.

### 5.1. Stack Alignment

An ABI may require the stack pointer to be aligned to a specific boundary at the call site or callee entry. Alignment enables efficient memory accesses and satisfies CPU instruction constraints.

If the caller misaligns the stack:

- The callee may read data from wrong offsets.
- Vector instructions or memory operations may fault on some architectures.
- Stack unwinding or debuggers may misinterpret frames.
- Compiler-generated code may fail its assumptions.

### 5.2. Stack Frame

A **stack frame** is the stack state region associated with a single function invocation. It may contain:

- Local variables that must reside on the stack.
- Saved registers.
- Spill slots when registers are scarce.
- Stack canaries or protection data.
- Temporary values.
- Outgoing arguments for subsequent calls.
- Information for unwinding/debugging depending on the ABI.

Not every function needs a frame pointer or an identical stack frame. Compilers can optimize, inline functions, or keep variables completely in registers.

## 6. Caller-Saved and Callee-Saved Registers

ABIs typically divide registers into two groups by preservation responsibility:

- **Caller-saved (volatile):** the caller must save them if needed after the call; the callee may overwrite them.
- **Callee-saved (nonvolatile):** if used by the callee, the callee must restore their original values before returning.

~~~text
Caller:
    keep value in caller-saved register if needed
    save it before call
    call function
    restore/use saved value

Callee:
    save any callee-saved register it modifies
    perform work
    restore saved register
    return
~~~

The group names can be misleading. Caller-saved does not mean the caller must always save every register; it only saves values it needs to preserve across the call. Likewise, callee-saved does not mean the callee must save every register; it only saves registers in that group that it actually modifies.

### 6.1. Why This Rule Matters

If the callee overwrites a register the ABI requires it to preserve, the caller may get back corrupted state. If the callee violates stack or register preservation, bugs may appear only when optimizations change register allocation.

## 7. Returning Values from Functions

The ABI also specifies how the callee returns results:

- An integer or pointer may sit in a result register.
- Floating-point values may use a register from a separate class.
- Certain small types may be returned directly in one or more registers.
- Large aggregates may be returned via caller-allocated memory.
- Some ABIs use a hidden return pointer or `sret` parameter.

Example:

~~~text
result = calculate(a, b)

Callee:
    compute result
    place result in ABI-defined return register
    return

Caller:
    read ABI-defined return register
~~~

One cannot deduce where the result lives solely from source-level types. One must know the specific ABI and data types.

### 7.1. Hidden Return Parameter

A large struct or aggregate unsuitable for register return can be written into memory allocated by the caller. The caller passes that memory address to the callee via a hidden parameter.

~~~text
Caller:
    allocate result_storage
    call function(hidden_result_pointer, explicit_arguments...)

Callee:
    write result fields into result_storage
    return status or control
~~~

At the source level, the function may look like it returns a struct. At the binary level, the ABI may represent the call as a function taking an extra hidden pointer.

Hidden parameter placement, auxiliary return values, and register rules depend on the ABI.

### 7.2. Returning Multiple Values

A source-level API may return multiple results via tuples, records, or objects. The ABI may represent them via multiple registers, an aggregate, caller-provided memory, or output pointer parameters.

Therefore, one should not assume a tuple always maps to a fixed binary passing convention.

## 8. Integers, Booleans, Enums, and Type Sizes

Both sides must agree on the size and representation of each data type.

Source-level types like integers, booleans, and enums can have different sizes across compilers, architectures, or build options. For example, a word-sized integer type may differ between 32-bit and 64-bit platforms.

When designing a stable ABI, prefer types with fixed widths or specify clearly:

- Bit width of integers.
- Signed or unsigned.
- Boolean representation.
- Enum size.
- Overflow rules or valid value ranges.
- Type alignment.

### 8.1. Boolean Representation

One side might represent booleans with one byte, while another uses a wider integer or a different convention for `true`. Passing booleans across an ABI without agreement can cause misreads or reading uninitialized bytes.

For a public ABI, specify:

- Field/argument size.
- Exact `false` and `true` values.
- Whether any non-zero value counts as `true` or only a specific value.
- Padding rules if a boolean resides inside a struct.

### 8.2. Enum Representation

An enum may be represented as an integer whose size is chosen by the compiler or build options. Adding enum variants can impact the ABI if size or value range changes.

For long-lived ABIs, fixed-width integers can represent enums along with explicit rules for handling unknown values to support versioning.

## 9. Floating-Point and Vector Arguments

Floating-point values may be passed and returned via separate register classes. Rules depend on the ABI and architecture.

Points to agree on:

- `float` vs. `double`.
- IEEE 754 or platform-defined representation.
- Register class and argument ordering.
- How vector or SIMD aggregates are passed.
- Alignment rules.
- Calling convention for variadic functions.
- Whether floating-point environment state is preserved.

A function taking both integer and floating-point arguments can use two independent register groups. Thus, source-level parameter order does not necessarily map sequentially onto a single register list.

## 10. Struct and Aggregate Layout

**Struct/record layout** is how fields are arranged in a contiguous memory region. The ABI either defines or delegates to the compiler:

- Field order.
- Size of each field.
- Alignment of each field.
- Padding between fields.
- Tail padding at the end of the struct.
- Rules for nested structs.
- Bit-field rules if supported.
- `packed`/`aligned` attribute rules if present.

Example:

~~~c
struct Record {
    char tag;
    int value;
    short flags;
};
~~~

Suppose `char` requires 1 byte, `int` requires 4-byte alignment, and `short` requires 2-byte alignment. One possible layout is:

~~~text
Offset 0: tag        (1 byte)
Offset 1-3: padding  (3 bytes)
Offset 4-7: value    (4 bytes)
Offset 8-9: flags    (2 bytes)
Offset 10-11: tail padding (2 bytes)
Total size: 12 bytes
~~~

This is an illustrative example, not a guaranteed layout across all compilers or ABIs. Another ABI might specify different alignment, packing, or integer widths.

### 10.1. What Is Padding For?

Padding consists of filler bytes inserted so the next field or the entire struct satisfies alignment. Padding does not necessarily contain meaningful data and should not be used to store information.

If one side serializes the raw bytes of a struct including padding, those padding bytes may vary across runs, compilers, or platforms. This can leak uninitialized memory or produce unstable comparisons/hashes.

### 10.2. Struct Size and Array Stride

Struct size typically includes tail padding so every element in an array is properly aligned. In an array, the address of the next element is computed using the struct's stride, not just the sum of meaningful field sizes.

If the two sides disagree on struct size, indexing the second element and beyond will be misaligned.

## 11. Alignment and Padding

**Alignment** requires a value's address to be divisible by a specific boundary. A type may require 1, 2, 4, 8, or another alignment depending on the ABI.

Example:

~~~text
Memory address:
0 1 2 3 4 5 6 7 8 9 10 11

byte field:
[ x ]

integer field requiring 4-byte alignment:
[ padding ][ integer bytes ]
~~~

Alignment can affect:

- Start address of each field.
- Total struct size.
- How aggregates are passed via registers or stack.
- Memory access performance.
- Eligibility for vector or atomic instructions.
- Cross-module compatibility.

### 11.1. Packed Structures

Some compilers allow requesting packed layout to reduce padding. This can be useful when matching binary or device formats, but carries risks:

- Fields may become naturally unaligned.
- CPUs may handle unaligned accesses slowly or reject them.
- Compilers may emit special access code.
- Identical packed declarations do not necessarily have identical semantics across compilers.

Packed layout should not be used as a general solution for a stable ABI without precisely specifying sizes, offsets, and access rules.

## 12. Endianness and Byte Representation

**Endianness** describes the byte order of a multi-byte value in memory.

Example 32-bit value:

~~~text
Value: 0x11223344

Big-endian:
Address +0: 0x11
Address +1: 0x22
Address +2: 0x33
Address +3: 0x44

Little-endian:
Address +0: 0x44
Address +1: 0x33
Address +2: 0x22
Address +3: 0x11
~~~

When two components run in the same process under the same ABI, they generally use the same native representation. However, when data is written to a file, sent over a network, or exchanged between different architectures, endianness must be explicitly specified.

### 12.1. ABI and Wire Formats Are Different

An ABI describes how components interact within a specific binary environment. A wire format or serialization format describes how data is encoded for transmission/storage more independently of the running machine.

One should not send raw bytes of a native struct over a network and assume the receiving machine shares the same:

- Endianness.
- Field offsets.
- Padding.
- Pointer size.
- Integer sizes.
- Compiler layout.

For network communication or long-lived files, use a serialization format with a schema or explicit byte-level rules.

## 13. Pointers, References, and Indirect Data

Pointers are typically passed as address values per the ABI. Yet an address only has meaning within the address space to which it belongs.

A pointer does not self-describe:

- Memory region size.
- Actual data type.
- Ownership.
- Lifetime.
- Read/write permissions.
- Alignment.
- Data encoding.
- How to deallocate.

If an API accepts a pointer to a buffer, both sides must agree at minimum on:

- Who allocates the buffer?
- Who is responsible for freeing it?
- Is the buffer writable?
- Is the size passed separately or inferred from the data?
- Can the buffer be retained after the function returns?
- Can asynchronous callbacks be invoked with that buffer?

### 13.1. Pointers Cannot Be Used Directly Across Processes

An address in process A does not mean the same address points to the same data in process B. Sharing data across processes requires shared memory mappings, IPC, transferable handles, or serialization.

Raw pointers must not be sent over sockets or saved to files expecting another process to dereference them.

### 13.2. Buffer Pointer and Length

A common interface passes a pointer-and-length pair:

~~~c
int process_bytes(const unsigned char *data, size_t length);
~~~

The contract must define:

- Can `data` be null when `length` is 0?
- Does the function only read or can it modify the buffer?
- Does the function retain the pointer after returning?
- Is `length` in bytes or elements?
- Is there a maximum limit?
- Does the function return the number of bytes processed?

A pointer/length pair is usually clearer than assuming buffers are always null-terminated, especially for binary data.

## 14. Strings and Encodings Across an ABI

Strings are a common source of interoperability bugs because systems can differ in:

- Encoding: UTF-8, UTF-16, locale-specific, or other encodings.
- Code-unit width.
- Null termination.
- Length measured in bytes, code units, or characters.
- Buffer ownership and lifetime.
- Whether embedded nulls are permitted.

For example, an API using null-terminated byte strings is not equivalent to an API using a pointer plus byte length. Likewise, a Unicode string does not necessarily use one byte per character.

### 14.1. Defining a String Contract

A public ABI should clearly state:

- Specific encoding.
- Whether a terminator is present.
- In which units length is measured.
- Who allocates and who frees.
- Whether data may contain null bytes.
- Whether the buffer may be retained after the call.
- Behavior when data is invalid.

One should not simply write type "string" without stating encoding and ownership.

## 15. Data Ownership and Lifetime

Two sides can agree on how to pass pointers yet still be incompatible if they disagree on lifetimes.

Common models:

- **Borrowed input:** callee only reads or uses it during the call; does not retain the pointer after returning.
- **Mutable borrowed buffer:** callee may modify the buffer within specified bounds.
- **Transferred ownership:** caller transfers ownership to callee; callee is responsible for release.
- **Caller-allocated output:** caller allocates memory, callee writes the result into it.
- **Callee-allocated output:** callee allocates and provides a corresponding release function.
- **Retained asynchronous buffer:** callee holds the buffer until callback/completion occurs.

### 15.1. Allocator Boundary

One should not assume memory allocated by one runtime or allocator can be safely freed by another allocator. Both sides may use different heaps, metadata, alignments, or runtime rules.

A stable ABI design can:

- Have the allocating component provide the corresponding release function.
- Have the caller supply the output buffer.
- Use opaque handles to hide internal structures.
- Transfer ownership explicitly through dedicated APIs.

~~~c
void *library_create(void);
void library_destroy(void *object);
~~~

In this example, the library is responsible for creating and destroying objects using its own allocator. The caller does not manually free them with an arbitrary allocator.

### 15.2. Asynchronous Lifetime

If the callee retains a pointer to process after the function returns, the caller must ensure the memory stays alive until completion or confirmed cancellation. The ABI must describe when the buffer may be reused or freed.

A common bug is passing the address of a local variable, returning from the function, and having an asynchronous worker still access that pointer. That is a lifetime bug even when the calling convention is completely accurate.

## 16. Variadic Functions and Variable Arguments

A variadic function accepts a varying number or types of arguments. This requires special ABI rules so caller and callee interpret the argument list identically.

Example:

~~~c
int log_message(const char *format, ...);
~~~

The ABI must determine:

- How fixed arguments and variable arguments are passed.
- Integer promotion or default argument promotion rules.
- Which register class holds floating-point arguments.
- How the callee accesses subsequent arguments.
- Whether metadata or register save areas are used.

### 16.1. Why Variadics Are Error-Prone

If the format expects an integer while the caller passes a floating-point number, the callee may read the wrong register or stack slot. Compilers do not always have enough information to catch mismatches across a binary boundary.

For FFI or public ABIs, prefer functions with explicit parameters or passing a well-defined struct rather than relying on variadics unnecessarily.

## 17. Callbacks and Function Pointers

A component may accept a function pointer or callback to call back into caller code.

~~~c
typedef void (*completion_callback)(
    void *context,
    int status,
    const unsigned char *data,
    size_t length
);
~~~

Both sides must agree on:

- Calling convention of the callback.
- Argument types and order.
- How results are returned.
- Which thread is allowed to invoke the callback.
- Whether the callback may be invoked synchronously or asynchronously.
- Whether it may be called multiple times.
- Who owns the context pointer.
- When callback registration expires.
- How to unregister and wait for running callbacks.

### 17.1. Calling Convention of Callbacks

A function pointer is not just a code address. When invoking that address, the caller must follow the calling convention the target function was compiled to accept.

If the callback is declared with convention A while the host calls it with convention B, the stack or register state may be corrupted. Some platforms provide a default convention; others require specifying the convention explicitly in declarations or FFI metadata.

### 17.2. Reentrancy and Concurrency

A callback may be invoked while the host holds locks or updates state. If the callback calls back into the host, it can trigger reentrancy or deadlock.

If callbacks run concurrently across multiple workers, the context and state accessed by the callback must be synchronized. The ABI contract should specify thread affinity, serialization, and callback cancellation rules.

## 18. Exceptions and Error Propagation Across an ABI

Exception mechanisms typically depend on the compiler, runtime, and ABI. Throwing an exception from one runtime across a module built with a different runtime can be incompatible.

Components may differ in:

- Exception object layout.
- Type metadata.
- Stack unwinding format.
- Personality routines or exception runtimes.
- Destructor/cleanup semantics.
- Runtime library versions.
- Error-code representations.

### 18.1. Do Not Let Exceptions Cross Boundaries Unless Guaranteed by the ABI

A pragmatic rule for cross-language ABIs is to catch exceptions on the originating side and convert them into error codes, status objects, or error structures according to a shared contract.

~~~text
foreign_api_call():
    try:
        perform_internal_operation()
        return STATUS_OK
    catch internal_exception:
        store_or_translate_error()
        return STATUS_FAILURE
~~~

Pseudocode illustrates the concept. Actual exception catching and error translation must use mechanisms appropriate to the source runtime.

### 18.2. Error Codes Also Need a Contract

When using error codes, define:

- Value range.
- Success value.
- Error values.
- Where detailed error info is retrieved.
- Whether errors are retryable.
- Who owns any error object.
- Whether the last error is stored in thread-local state.

One side should not assume every non-zero value is an error if the other side uses different enum or status code conventions.

## 19. Name Mangling and Symbol Linkage

Source-level function names may be transformed by the compiler into symbol names in object files. This process is commonly called **name mangling**.

Compilers may encode:

- Namespace or module names.
- Class/type names.
- Parameter lists.
- Overload signatures.
- Template/generic instantiations.
- Specific ABI versions or conventions.

A library can export symbols with different names across compilers or languages.

### 19.1. Stable External Symbols

To expose an easily interoperable ABI, many libraries choose a stable set of exported symbols, typically using simple naming conventions and avoiding dependence on internal compiler details.

A C-compatible interface is a popular choice for FFI because symbol rules and data types are relatively straightforward to describe. However, the "C ABI" still depends on the platform and does not by itself solve ownership, string encoding, or lifetimes.

## 20. FFI: Foreign Function Interface

An **FFI (Foreign Function Interface)** is a mechanism allowing a component to call functions or exchange data with components built in another language/runtime.

FFI typically requires:

- Declaring the external function's ABI.
- Mapping data types between the two sides.
- Converting strings and buffers.
- Managing ownership and lifetimes.
- Translating errors or exceptions.
- Creating wrappers for callbacks.
- Handling thread/runtime initialization.
- Ensuring symbols are exported and locatable by the loader.

~~~mermaid
flowchart LR
    A["Runtime / Language A"] --> W["FFI wrapper / marshaling"]
    W --> B["ABI boundary"]
    B --> N["Native library / Runtime B"]
    N --> B
    B --> W
    W --> A
~~~

FFI does not make two runtimes automatically compatible. It is a translation layer helping both sides conform to a concrete binary contract.

### 20.1. Marshaling

**Marshaling** is the process of converting data from one side's representation into the representation expected by the other side.

Examples:

- Runtime A's string object is encoded into a UTF-8 buffer.
- A managed array is pinned or copied to a native buffer.
- An enum is converted to a fixed-width integer.
- An error object is translated into a status code and message.
- A native callback is wrapped into a delegate or function object.

Marshaling may copy data, allocate memory, and incur overhead. It is necessary to understand whether data is copied or shared, and who is responsible for lifetime.

### 20.2. Pinning and Moving Garbage Collectors

If a runtime uses a moving garbage collector, objects may be relocated during collection. Native code holding a raw pointer to a managed object may see that pointer go stale if the object is not pinned or accessed via a safe handle.

Runtimes offer various mechanisms:

- Pinning the object for the duration of native access.
- Using handles that the runtime updates when objects move.
- Copying data into a native buffer.
- Using memory regions not managed by the GC.

Raw pointers to managed objects should not be held asynchronously unless the runtime guarantees stable lifetimes and addresses.

## 21. Nested Struct and Array Layouts

A struct can contain other structs, arrays, or unions. The layout of nested fields depends on the alignment and padding rules of each constituent type.

~~~c
struct Header {
    unsigned int type;
    unsigned short version;
};

struct Message {
    struct Header header;
    unsigned int length;
    unsigned char payload[16];
};
~~~

Both sides must agree on:

- Layout of `Header`.
- Alignment of `Header` inside `Message`.
- Offset of `length`.
- Size of `payload`.
- Tail padding of `Message`.
- Whether packed attributes apply.

If one field changes size, offsets of subsequent fields may shift. An older binary may misread fields or access beyond allocated memory.

### 21.1. Flexible Arrays and Variable-Sized Data

Some ABIs use a fixed header followed by a variable-sized data region. In such cases, the contract must define how to compute total size, payload alignment, and length limits.

One should not simply pass a pointer to a header and assume the receiver knows the payload length if no length is supplied or contracted.

## 22. Opaque Handles and Durable ABIs

One way to reduce dependence on internal layout is using **opaque handles**. The caller holds only an identifier or pointer that must not be dereferenced directly; the library maintains the real structure internally.

~~~c
typedef struct Engine Engine;

Engine *engine_create(void);
int engine_run(Engine *engine);
void engine_destroy(Engine *engine);
~~~

The caller knows `Engine` is a handle type without knowing its internal fields. The library can modify internal structures without changing the public ABI, provided function contracts and handle representation remain compatible.

### 22.1. Why Are Opaque Handles Useful?

- Hides internal layout.
- Reduces the risk of struct changes breaking binaries.
- Controls ownership and lifetime through the API.
- Allows adding internal fields without modifying public headers.
- Allows validating handles before operating on them.

Opaque handles still require clear rules on nullability, invalid handles, thread safety, ownership, destruction, and version compatibility.

## 23. ABI Versioning and Compatibility

An ABI used by multiple binaries needs a versioning strategy. Changes to layout or calling conventions can prevent older binaries from working.

Changes that can break an ABI:

- Changing the calling convention.
- Changing field sizes or signedness.
- Inserting a field into the middle of a public struct.
- Changing alignment or packing.
- Changing how aggregates are returned.
- Changing symbol names or visibility.
- Changing the exception/unwind contract.
- Changing ownership or lifetimes relied upon by binaries.
- Changing enum or boolean representations.

### 23.1. Is Appending a Field to the End of a Struct Always Compatible?

Not always. If an older caller allocates a struct at the old size while a newer callee reads the new field, the callee may read out of bounds. If the callee writes a larger struct into an old buffer, it can overflow.

Safer extension designs can use:

- Structs with a leading size/version field.
- Callers passing the struct size.
- APIs with create/update functions instead of shared layouts.
- Reserved fields with explicit rules.
- Opaque handles and accessor functions.

### 23.2. Size-Versioned Structures

A common pattern:

~~~c
struct Options {
    unsigned int struct_size;
    unsigned int flags;
    unsigned int timeout_ms;
};
~~~

The caller sets `struct_size` to the size of the version it knows. The callee reads only fields within the portion supplied by the caller, per the defined contract.

This pattern requires explicit rules for missing fields, reserved fields, and future versions. Simply adding `struct_size` without defining interpretation rules does not automatically create compatibility.

## 24. ABI Compatibility, Source Compatibility, and Behavioral Compatibility

Three types of compatibility must be distinguished:

| Type | Meaning | Examples of Impacting Changes |
| --- | --- | --- |
| **Source compatibility** | Old source still compiles against new API | Removing function names, changing parameter types, changing overloads |
| **ABI compatibility** | Old binaries still interact properly with new components | Changing calling convention, layout, or symbols |
| **Behavioral compatibility** | Observable behavior still satisfies the old contract | Changing error semantics, threading, or ownership |

A change can keep source compatibility while breaking the ABI. A change that keeps the ABI can still break behavioral compatibility if the library alters function semantics.

## 25. Serialization Is Not an ABI

Two concepts often confused:

- **ABI layout:** how data is represented in memory so compiled binaries on a platform can interact.
- **Serialization format:** how data is encoded into a byte stream for storage or transmission according to a schema/format.

| Aspect | Native ABI Layout | Serialization Format |
| --- | --- | --- |
| Scope | Binary components within a compatible environment | Storage or cross-system communication |
| Pointers | May appear, meaningful only in the matching address space | Raw pointers should not be stored |
| Padding | May exist per ABI | Typically omitted unless specified by format |
| Endianness | Follows platform/ABI | Should be explicitly defined |
| Versioning | Per ABI contract | Per schema/protocol version |
| Lifetime | Process/runtime memory lifetime | Stored/transmitted data lifecycle |

A native struct can be serialized into JSON, CBOR, Protocol Buffers, or another binary format, but serialization must separately define how fields are encoded. A memory dump of a struct should not be treated as a stable wire format.

## 26. System-Call ABI and Function ABI

ABIs also appear at the application-kernel boundary. A system-call ABI specifies how a program requests kernel services, which does not necessarily match the normal user-space function calling convention.

A system call may use:

- Dedicated system call numbers.
- Specific registers holding the operation number.
- Different registers for arguments.
- CPU-specific privilege-transition instructions.
- Distinct error-return conventions.

Therefore, one cannot take standard C function calling rules and assume they represent the system-call ABI. System wrappers are usually responsible for adapting from the API to the system-call convention.

## 27. Cross-Platform ABI

Building the same source code across multiple platforms does not mean the binary ABIs are identical.

Factors that may differ:

- CPU architecture and pointer width.
- Operating system ABI.
- Calling convention.
- Data model (sizes of `long`, pointers, and integers).
- Endianness.
- Object file format.
- Symbol naming and dynamic loader.
- Runtime library and exception model.
- Alignment and aggregate passing rules.

### 27.1. 32-Bit and 64-Bit

Moving from 32-bit to 64-bit can change pointer sizes; certain integer types may also change depending on the data model. Structs containing pointers may change size and field offsets.

One should not use indeterminately sized integers to store pointers or assume every integer is CPU-word-wide. Use pointer-sized or fixed-width types according to the ABI's goals.

### 27.2. Build Flags Can Also Affect the ABI

Certain compiler options can alter layout, packing, enum size, floating-point behavior, or calling conventions. If two modules are compiled with incompatible options, they may violate the same ABI even when running on the same CPU and OS.

## 28. Designing an Interoperable Public ABI

A public ABI should be minimal and explicitly documented.

Useful principles:

- Use types with explicit widths and representations.
- Specify the calling convention.
- Limit exposing internal structs.
- Use opaque handles when implementation hiding is needed.
- Specify pointer, length, ownership, and lifetime rules.
- Specify string encoding.
- Use stable status/error codes.
- Do not let exceptions cross the boundary without a compatible contract.
- Define thread safety and callback contexts.
- Include version/size fields for extensible structures.
- Provide create/destroy functions or allocator pairs.
- Test binary compatibility across versions.

### 28.1. Example of an API with a Clear Contract

~~~c
typedef struct Session Session;

typedef int32_t RuntimeStatus;

RuntimeStatus session_create(
    const uint8_t *config_bytes,
    uint64_t config_length,
    Session **out_session
);

RuntimeStatus session_process(
    Session *session,
    const uint8_t *input,
    uint64_t input_length,
    uint8_t *output,
    uint64_t output_capacity,
    uint64_t *out_written
);

void session_destroy(Session *session);
~~~

This is merely a design example. The ABI documentation must also state:

- Are `config_bytes` and `input` borrowed only during the call or retained?
- Is `output` caller-allocated, and what is the maximum writable limit?
- Is `out_written` updated on error?
- Is `Session` thread-safe?
- Can `session_destroy` run concurrently with `process`?
- Which `RuntimeStatus` values denote success, errors, buffer-too-small, or retry?
- Are null pointers permitted when length is 0?
- Does the ABI structure have a version?

Function declarations do not replace lifetime and semantic contracts.

## 29. Testing ABIs from Both Sides

Source-level testing is insufficient to catch all ABI bugs. The binary interface must be tested using independently built components.

Testing approaches:

- Build the caller with a different compiler or version.
- Build the callee with a different compiler or version.
- Inspect symbol exports and imports.
- Verify struct sizes, alignments, and field offsets.
- Test integer/floating-point arguments and return values.
- Test callbacks in both directions.
- Test error and exception boundaries.
- Test ownership and double-free handling.
- Test 32-bit/64-bit or supported architectures.
- Test old plugins against a new host and vice versa if required by the contract.

### 29.1. Layout Assertions

In native environments, compile-time assertions or runtime tests can verify:

~~~c
static_assert(sizeof(struct Record) == EXPECTED_SIZE);
static_assert(offsetof(struct Record, value) == EXPECTED_VALUE_OFFSET);
~~~

This example is compiler/API-dependent and must use expected values matching the target ABI. Tests only verify the layout of the current build; they must be run on each supported target.

### 29.2. Binary Inspection

Object/binary inspection tools can check:

- Symbol names.
- Exported/imported symbols.
- Calling convention metadata if present.
- Sections and relocations.
- Debug/unwind information.
- Object format and architecture.

Findings must be cross-referenced against the ABI contract and build configuration, rather than concluding compatibility solely because a symbol exists.

## 30. Diagnosing Interoperability Errors

| Symptom | Possible Cause | Inspection Area |
| --- | --- | --- |
| Function is called but arguments are wrong | Calling convention or register/stack assignment differs | Verify ABI declarations on both caller and callee |
| Return value is corrupted | Return register or hidden return pointer mismatch | Check return type and aggregate return rules |
| Struct fields have wrong values | Offsets, padding, alignment, or field widths differ | Check `sizeof`, `alignof`, and field offsets |
| Failure occurs only on 64-bit | Pointer width or data model changed | Check pointer-sized types and layout |
| Callback corrupts the stack | Callback convention mismatch | Check function pointer declaration and calling convention |
| Crash when freeing a buffer | Two runtimes use different allocators or unclear ownership | Identify allocator owner and corresponding release function |
| String is truncated or garbled | Encoding, terminator, or length unit mismatch | Check UTF-8/UTF-16, byte length, and embedded nulls |
| Failure after adding a struct field | Old and new binaries use different layouts | Check version/size contract and ABI compatibility |
| Exception crashes the process | Exception runtime/unwinding incompatible | Catch exceptions at boundary and translate to status |
| Plugin loads but fails when called | Symbol matches, but ABI or runtime dependency is wrong | Check symbols, ABI version, dependencies, and compiler flags |
| Data right on one machine, wrong on another | Endianness, alignment, or data model differs | Check target ABI and serialization format |
| Callback accesses freed data | Asynchronous lifetime is not guaranteed | Check retention, completion, and cancellation contracts |

### 30.1. Investigation Order

When encountering a boundary error, check layer by layer:

1. Do both binaries have the right architecture and object format?
2. Are symbols exported/imported properly?
3. Do caller and callee use the same calling convention?
4. Are argument registers/stack and stack alignment correct?
5. Do return value rules match?
6. Do struct sizes, alignments, offsets, and type widths match?
7. Are pointers valid in the address space and within their lifetimes?
8. Are ownership and allocators consistent?
9. Do string encodings, error handling, and callback semantics match?
10. Are runtime, exception, and dependency versions compatible?

## 31. Common Misconceptions

**"Same function name and source types mean ABI compatibility."** No. Calling conventions, layouts, symbols, and runtime contracts can still differ.

**"ABI is only how arguments are passed."** No. An ABI also encompasses return values, register preservation, stack rules, data layout, symbols, unwinding, and other conventions.

**"Same CPU architecture means shared ABI."** No. The same ISA can host multiple OS ABIs and calling conventions.

**"Structs with the same fields have the same layout."** No. Padding, alignment, field widths, and packing can differ.

**"Pointers can be sent to another process and dereferenced."** No. Pointers belong to a process's address space; shared memory, handles, or serialization are needed.

**"Memory allocated in one library can always be freed in another."** No. Allocators and ownership must be agreed upon.

**"A string is just a byte array."** No. Encoding, length, terminators, and lifetimes are part of the contract.

**"A callback is just a function address."** No. Callbacks also carry calling conventions, contexts, thread affinity, lifetimes, and concurrency rules.

**"Exceptions can always cross any module boundary."** No. Exception runtimes and unwind ABIs may be incompatible.

**"Appending a field to the end of a struct is always backward compatible."** No. Older callers may allocate smaller memory than newer callees expect.

**"A memory dump of a struct is a stable file format."** No. Native layout is ABI-dependent; serialization requires its own format.

**"Using a C-compatible declaration solves all FFI problems."** No. It only standardizes part of the binary interface; ownership, strings, errors, threads, and lifetimes still require contracts.

## 32. Self-Check Questions

**Scenario 1.** The caller places the first argument in register A, while the callee reads register B. Which class of error is this?

This is a calling convention or ABI argument assignment mismatch. The two sides disagree on where arguments are placed and read.

**Scenario 2.** Two modules declare a struct with three fields, yet one reports 12 bytes and the other reports 16 bytes. Why?

Alignment, padding, field widths, packing, or target data models may differ. Compare actual layouts and ABIs used.

**Scenario 3.** A function returns a large struct. Why might the caller need to pass an extra hidden pointer?

The ABI may use caller-provided return storage. The callee writes the result into that memory instead of returning the entire aggregate in registers.

**Scenario 4.** A library allocates a buffer with its internal allocator, and the caller frees it using its own allocator. What is the risk?

The two allocators may use different metadata and heaps. Releasing via the wrong allocator can cause corruption or crashes. The library should provide a release function or explicit ownership contract.

**Scenario 5.** A callback is registered, and the caller immediately frees the context. Why is this dangerous?

The callback may still be invoked asynchronously and use the context pointer. The caller must keep the context alive until unregistration and completion of all running callbacks.

**Scenario 6.** Why should raw native structs not be transmitted over a network?

Structs may contain padding, pointers, and ABI/endianness-dependent layouts. Wire formats must define encoding, fields, and versions independent of any one machine's memory layout.

**Scenario 7.** An API preserves its headers, yet an old binary crashes after upgrading the shared library. What kind of incompatibility might this be?

It may be ABI incompatibility due to changes in calling convention, layout, symbols, return rules, or runtime contracts even though the source-level API appears unchanged.

**Scenario 8.** A managed runtime uses a moving GC, and a native library retains a raw pointer to a managed object after the call returns. What is the risk?

The GC may relocate the object or end its lifetime per runtime semantics. The native pointer can become invalid; pinning, handles, copying, or runtime-guaranteed lifetime mechanisms are required.

## Summary

An ABI is the binary contract between compiled components. For function calls, both sides must agree on calling conventions, register and stack assignments, stack alignment, register preservation, return conventions, and hidden parameters. For data, both sides must agree on type sizes, alignment, padding, field offsets, endianness, pointer semantics, encodings, and lifetimes.

At module or runtime boundaries, **having the right function address is not enough to ensure proper interoperability**. Ownership, allocators, callbacks, errors/exceptions, thread contexts, and versioning must also be unified. When data crosses processes or networks, use appropriate handles, shared-memory protocols, or serialization instead of relying on raw pointers or native memory layouts. A durable ABI must be documented, tested, and maintained as a public contract between caller and callee.
