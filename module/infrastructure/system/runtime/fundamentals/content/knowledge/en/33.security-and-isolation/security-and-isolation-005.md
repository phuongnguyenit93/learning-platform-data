# Memory Checking, Bounds Checking, and Type Checking Where Supported

## Learning Objectives

In the **Security and Isolation** chapter of **RUNTIME_FUNDAMENTALS — Understanding runtime independently of programming languages**, this lesson helps you:

1. Understand memory safety and distinguish spatial access violations from using resources after their lifetime ends.
2. Know the role of bounds checking when accessing arrays, slices, buffers, and memory regions.
3. Distinguish compile-time type checking, runtime type checking, and unvalidated type casts.
4. Recognize where data and handles must be checked before use, especially at trust boundaries.
5. Understand the limitations of guard pages, stack canaries, sanitizers, and OS protection mechanisms.
6. Avoid integer overflow, TOCTOU, use-after-free, and inconsistent checks in concurrent environments.
7. Design safe handling when checks fail.
8. Know how to test and observe memory/bounds/type violations during development.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not belonging to a single programming language. Checking capabilities depend on the compiler, runtime, operating system, hardware architecture, and libraries. Some environments automatically check certain conditions; some require explicit checks by the programmer; and in some cases defects are only caught by diagnostic tools or when a violation occurs.

## 1. Why Are Memory, Bounds, and Type Checks Needed?

Programs often receive data from many sources: users, files, the network, devices, message queues, libraries, or other components within the same process. Before using it, a program must verify whether the data and memory region are valid in the current context.

Three related groups of checks:

- **Memory checks:** verify whether an operation accesses a valid memory region that is still within its lifetime.
- **Bounds checks:** verify that indices, offsets, and lengths lie within permitted ranges.
- **Type checks:** verify that a value or object has the type/shape required by the operation.

These checks help prevent or detect errors such as:

- Reading/writing past buffer boundaries.
- Accessing unallocated or already-freed memory.
- Using an object through a mismatched-type pointer/handle.
- Interpreting data with the wrong layout.
- Using miscalculated offsets or lengths.
- Accepting malformed data and turning it into dangerous operations.

~~~mermaid
flowchart TD
    A["Data / handle / memory region"] --> B["Type and structure checks"]
    B --> C["Bounds and size checks"]
    C --> D["Lifetime and access permission checks"]
    D --> E["Execute operation"]
    B -->|Invalid| X["Reject / report error"]
    C -->|Invalid| X
    D -->|Invalid| X
~~~

Not every system performs all three check layers automatically. Know which layers are guaranteed by the compiler/runtime, which must be implemented by the application, and which are only detected by diagnostic tools.

## 2. What Is Memory Safety?

**Memory safety** is the set of guarantees ensuring a program accesses memory only in ways valid for the memory region, access permissions, and object lifetime.

It can be divided into two important dimensions:

### Spatial Safety

Operations must remain within the permitted memory region:

- Array indices are within range.
- Offsets and lengths do not exceed the buffer.
- Pointer arithmetic does not produce addresses outside valid objects.
- Writes do not overflow into adjacent memory regions.

### Temporal Safety

The object must still exist and remain valid at the time of access:

- Do not use pointers after free.
- Do not use handles after close.
- Do not access destroyed objects.
- Do not use buffers after callbacks or I/O have ended the specified lifetime.
- Do not access data concurrently while another thread frees it.

A program may check indices carefully and still have use-after-free bugs. Conversely, a pointer may point to currently allocated memory yet access the wrong offset. Spatial and temporal safety must be considered separately.

## 3. Not Every Memory Error Causes an Immediate Crash

An invalid access can:

- Cause an access violation or segmentation fault in the process.
- Overwrite other data in the same address space.
- Corrupt allocator metadata.
- Alter control data or security state.
- Manifest as an error only on a later request.
- Show no symptoms in test runs yet appear under load or on a different architecture.

Operating systems generally protect boundaries between processes using virtual address spaces and page permissions. That does not mean objects inside a single process are isolated from each other. A buffer overflow can write into other memory that the current process is permitted to access.

Therefore, "did not crash" is not proof that a memory access is valid.

## 4. Bounds Checking

**Bounds checking** verifies that an index or access range lies within permitted limits.

For an array of `length` elements, valid indices are typically:

\[
0 \leq index < length
\]

Example:

~~~text
if index < 0 or index >= length:
    return OUT_OF_RANGE

value = array[index]
~~~

For a buffer of `capacity` bytes, reading `count` bytes starting at `offset` must ensure:

\[
0 \leq offset \leq capacity
\]

\[
0 \leq count \leq capacity - offset
\]

Checking in the form `count <= capacity - offset`, after confirming `offset <= capacity`, prevents `offset + count` from suffering integer overflow before the comparison.

### A Valid Index Does Not Mean Valid Data

Bounds checks only verify that a position lies within a declared range. They do not verify:

- Whether the content at that position has the right format.
- Whether the value lies within the business domain.
- Whether the data still belongs to the right object.
- Whether the buffer is still alive or has been concurrently modified.

Combine with structure, type, and lifetime checks where appropriate.

## 5. Bounds Checks for Strings and Buffers

Strings and buffers have different representations:

- NUL-terminated strings.
- Strings with separately stored length.
- Slices containing a pointer and a length.
- Buffers with capacity and currently used byte count.
- Packets with a header describing payload length.

Never assume every string has a NUL terminator or every buffer has a trustworthy length.

### NUL-Terminated Strings

For NUL-terminated strings, scanning for the terminator must stay within valid memory. If no NUL exists within the permitted region, a string-scanning function can keep reading past the buffer.

### Length-Prefixed Buffers

If a header claims the payload is 1,000 bytes long while the packet actually received only 100 bytes, the program must reject or handle the truncated packet per protocol. Never use an input-supplied length as a basis for access before verifying it matches the actual bytes available.

### Capacity and Length

Distinguish:

- **Capacity:** maximum number of bytes the buffer can hold.
- **Length:** number of bytes currently meaningful or written.

Reading data should normally stay within `length`; writing data must stay within `capacity` and update `length` per contract.

## 6. Avoiding Integer Overflow in Bounds Calculations

Bounds checks can fail if the arithmetic used for the check itself overflows.

Unsafe example:

~~~text
end = offset + count
if end <= capacity:
    access(buffer[offset : end])
~~~

If `offset + count` overflows, `end` may become smaller than the true intended value and the condition still passes.

A safer check:

~~~text
if offset > capacity:
    reject

if count > capacity - offset:
    reject

access(buffer[offset : offset + count])
~~~

For signed integers, check for negative values as well. For unsigned integers, negative values can turn into huge numbers when cast. Do not use casts to turn an invalid value into one that looks valid.

### Checking Before Allocation

If a size is computed from input, such as `element_count * element_size`, check that the multiplication does not overflow before allocating. Otherwise, the program may allocate fewer bytes than expected and then write according to the original element count.

## 7. Type Checking

**Type checking** verifies that a value or object conforms to the type required by an operation.

Type checks can include:

- Whether a value is an integer, string, boolean, or object.
- Whether an object matches the expected class/interface or runtime type.
- Whether data has all required fields with the right field types.
- Whether a pointer/handle represents the object kind the API expects.
- Whether an enum value belongs to the supported set of states.

Type checking helps prevent interpreting data with the wrong structure. However, having the right type does not guarantee business validity or lifetime safety.

For example, a value of integer type can still be negative, too large, or outside the limits permitted by the API.

## 8. Compile-Time and Runtime Type Checking

| Check kind | Timing | General example | Limitations |
| --- | --- | --- | --- |
| **Static/compile-time type check** | Before the program runs | Compiler checks parameter and return types | Does not verify all external data or all runtime errors |
| **Runtime type check** | While the program is running | Checks whether an object implements the matching type/interface | Has overhead and depends on runtime metadata |
| **Schema/shape validation** | When receiving data | Checks fields, field types, and message structure | Requires separate value-domain and size-limit checks |
| **Explicit handle validation** | Before using a resource | Checks handle/state/generation | Does not replace lifetime synchronization with other threads |

Languages with static type systems still need to validate data from files, networks, FFI, or untrusted memory. Languages with runtime type checking can still encounter invalid pointers, expired objects, or well-typed data with invalid domain values.

## 9. Type Casting Is Not Type Validation

A cast may only change how the compiler interprets bits or how a value is viewed in an expression. It does not necessarily check whether the actual object has the right type.

Conceptual example:

~~~text
raw_pointer = receive_external_pointer()
typed_pointer = cast_to_expected_type(raw_pointer)
use(typed_pointer)
~~~

If `raw_pointer` does not point to an object with matching layout and lifetime, casting does not make it valid.

### Downcasting and Runtime Type Metadata

Some runtimes support type-checked conversions from a general type to a specific type (downcast). When the runtime verifies that the object genuinely belongs to the target type, the conversion can fail safely per platform semantics.

Some languages or ABIs do not provide such checks for all pointer kinds. In those cases, tags, discriminators, type descriptors, or explicit contracts between sides are needed.

Never arbitrarily reinterpret raw bytes as an object merely because their sizes match.

## 10. Type Confusion and Misinterpreting Data

**Type confusion** occurs when data or an object is used as a different type from its actual type or the type permitted by the contract.

Examples:

- Reading a byte region according to a struct with a different layout.
- Using a file handle as a socket handle.
- Confusing an object from one API version with an object from another version.
- Trusting an input-provided tag/type field without verifying the corresponding payload.
- Mixing objects created by two incompatible runtimes/allocators.

Consequences can include reading wrong fields, accessing wrong offsets, calling inappropriate function pointers, or bypassing security checks.

### Tagged Data

For data with multiple variants, use a discriminator/tag and corresponding payload:

~~~text
message:
    type = "TEXT"
    payload = ...
~~~

Before interpreting the payload:

1. Verify the tag belongs to the supported set.
2. Check minimum/maximum length.
3. Check layout and schema version.
4. Check required fields.
5. Only then access fields according to the confirmed type.

Do not trust the tag alone without verifying the payload; both must be consistent.

## 11. Checking at Trust Boundaries

A trust boundary is where data or handles pass from a component at one trust level to another.

Examples:

- Network packets entering a process.
- User-supplied files.
- Messages from queues or webhooks.
- IPC between two processes.
- Plugins or third-party libraries.
- Data returned from devices.
- FFI between runtimes or languages.
- Shared memory written by another process.

At this boundary, check:

- Total input size.
- Lengths and offsets.
- Encoding and format.
- Type/tag/version.
- Element counts and nested structure depth.
- Access permissions and handle state.
- Whether values lie within the business domain.

### Validate Once at the Boundary, Yet Protect Internal Invariants

It is unnecessary to repeat every expensive check in every function once data has been parsed into a validated type/structure whose invariants are preserved. However, each API must still uphold its own invariants, especially when accepting raw pointers, handles, indices, or concurrently mutable state.

A useful pattern is parsing untrusted input into a validated structure, after which inner layers accept only structures with clear invariants.

## 12. Memory-Safe Runtimes and Explicit Checks

Some languages/runtimes automatically provide:

- Bounds checking for arrays/slices.
- Dynamic type checking.
- Lifetime or ownership management.
- Garbage collection.
- Null or object-state checks.
- Runtime cast checks.

These mechanisms can prevent certain common bugs, yet do not mean an entire program is completely safe.

Remaining limitations may include:

- Native code or unsafe blocks bypassing protections.
- FFI passing mismatched pointers and lengths.
- Business logic using the wrong index even though the index stays within the buffer.
- Race conditions closing a resource between check and use.
- Well-typed data exceeding quotas or exhausting memory.
- Runtime bugs, native extensions, or device drivers having their own defects.

In environments without automatic bounds checking, programmers must verify before accessing. In environments with automatic checks, understand the exact scope the runtime actually guarantees.

## 13. Pointer Lifetime and Use-After-Free

Bounds checking does not prove a pointer is still valid. A pointer may lie within addresses that once belonged to an object, yet the object has been freed or the memory reused.

~~~text
pointer = allocate(size)
release(pointer)

// No longer valid:
read(pointer)
~~~

Risk-reduction approaches:

- Manage ownership clearly.
- Use references/handles with tracked lifetimes.
- Do not retain borrowed pointers past their lifetime.
- Synchronize release with threads and active callbacks.
- Invalidate handles after release.
- Use sanitizers or memory checkers during development.

### Double Free

If the same memory region is released twice, the allocator may detect it and abort the process, or heap management metadata may become corrupted. Never assume a second free call is safe.

A single clear owner and single release path help avoid this bug. With shared ownership, use an appropriate reference/lifetime mechanism instead of letting multiple places independently free the same pointer.

## 14. Guard Pages and System-Level Protection

The operating system manages access permissions per memory page. A page can be set to disallow reading/writing/executing. Violating access can raise a fault reported by the system to the process.

A **guard page** is a memory page set with protective permissions to detect certain out-of-bounds accesses or touches against a protected boundary.

Applications and runtimes can use guard pages to:

- Detect stack overflow in certain configurations.
- Place protective regions adjacent to allocations or mappings.
- Create inaccessible regions between memory areas.
- Detect accesses crossing a page boundary.

### Guard Pages Have Limitations

Guard pages do not check every index automatically. If an invalid access remains inside a mapped and permitted page, hardware may not raise a fault. Small out-of-bounds errors may also miss the guard page.

Therefore, guard pages are a supplemental detection layer, not a substitute for object/buffer-level bounds checking.

## 15. Stack Canaries and Overflow Detection Mechanisms

A **stack canary** is a check value placed in a stack frame or related area to detect certain kinds of overflow writes that alter protected data before a function returns.

If the canary value changes, the program can detect stack corruption and terminate rather than continue with untrusted state.

Related mechanisms:

- Stack protectors/canaries.
- Guard pages around stacks.
- Address space layout randomization (ASLR).
- Non-executable memory or DEP/NX.
- Platform control-flow protections.

These mechanisms hinder or detect certain classes of exploitation bugs, yet do not prove all memory accesses are valid. For example, canaries do not detect every out-of-bounds read or every heap overflow.

## 16. Sanitizers and Memory Checking Tools

During development, instrumentation can be enabled to detect bugs while the program runs.

Tool categories:

| Tool/mechanism | Defects commonly targeted | Limitations |
| --- | --- | --- |
| **Address sanitizer** | Certain out-of-bounds, use-after-free, and memory access errors | Requires build/runtime support; overhead; does not catch all errors |
| **Memory sanitizer** | Certain uses of uninitialized values | Requires matching instrumentation and may be limited on uninstrumented libraries |
| **Undefined-behavior sanitizer** | Certain undefined behaviors such as signed overflow or bad alignment | Detects only instrumented defect classes |
| **Thread sanitizer** | Data races across threads | Has overhead and compatibility limits |
| **Valgrind-like memory tools** | Certain invalid accesses, leaks, and uninitialized uses | Can be significantly slower and platform-dependent |
| **Static analyzer** | Potentially buggy code paths prior to execution | Depends on model and analysis capability; has false positives/negatives |

Sanitizers are typically for testing and diagnostics. Do not assume an uninstrumented production binary has the same bug-detection capability. Also do not treat a single clean run as proof that the program is bug-free.

## 17. Alignment and Layout

Certain data types require addresses to be aligned to specific boundaries. Accessing an object via an unaligned address can:

- Fault on certain architectures.
- Run slower or require more operations.
- Violate compiler/ABI rules.
- Cause undefined behavior in some environments.

When reading binary data from files or the network, do not assume a byte buffer is properly aligned to be reinterpreted as an arbitrary struct.

Handling approaches:

- Use a parser reading fields by defined offsets and endianness.
- Copy data into an appropriately aligned object.
- Use platform-safe load/store APIs.
- Verify layout and alignment when required by the ABI.

### Padding and Struct Layout

Compilers may insert padding between fields. Two sides using different compilers, ABIs, or packing options may interpret struct layouts differently.

Do not serialize raw structs directly across the network or persistent files unless format and layout are explicitly standardized.

## 18. Null, Invalid Handles, and Object State

A null check only tests whether a pointer value equals null. It does not prove a non-null pointer is valid.

A handle can also be:

- Uninitialized.
- Already closed.
- Created for a different resource type.
- Expired in permissions or lease.
- Belonging to a destroyed context.
- Reused for a new resource.

Use state machines or typed/generation wrappers to manage complex handles:

~~~text
EMPTY -> OPEN -> CLOSING -> CLOSED
             \-> FAILED
~~~

APIs must define which operations are permitted in each state. A null check cannot replace state and lifetime checks.

## 19. TOCTOU: State Can Change After Checking

**TOCTOU (time-of-check to time-of-use)** is a bug occurring when a condition is checked at one moment but changes before it is used.

Example:

1. Thread A checks that a handle is OPEN.
2. Thread B closes the handle.
3. Thread A uses the handle.

The check in step 1 does not guarantee the handle remains OPEN in step 3.

Another example is checking permissions or status on a file and then opening it by path; the file can be replaced between check and open.

### How to Reduce TOCTOU

- Use atomic operations combining check and use if supported by APIs.
- Hold locks or leases across the entire span requiring the guarantee.
- Use an already-open handle rather than checking a path and reopening.
- Check generations/versions when state can change.
- Design a single owner coordinating close or mutation.
- Do not split an invariant across two unsynchronized operations.

Not every TOCTOU is solved by an in-process mutex; for files, databases, or remote services, atomic primitives of that system may be required.

## 20. Data Checking and Permission Checking Are Distinct

Data can be:

- Properly typed.
- Within bounds.
- Validly encoded.

Yet the sender may still lack permission to request that operation.

Conversely, an authorized user may still send malformed data.

Therefore, distinguish:

- **Input validation:** does the data have valid structure and value domain?
- **Memory/bounds safety:** is the access within valid regions and active lifetime?
- **Authorization:** does the caller have permission to perform the operation?
- **Business validation:** does business state allow the operation?

Never use one checking layer as a substitute for the rest.

## 21. Fail-Safe Handling When Checks Fail

When a bounds, memory, or type check fails, the program must halt the invalid operation and maintain consistent state.

Principles:

- Do not continue using unvalidated data.
- Do not access further into a buffer to "see if data is there."
- Return errors with clear types or codes.
- Do not treat partial output as a complete result.
- Clean up previously acquired resources.
- Record necessary diagnostic details without logging sensitive data.
- Do not continue with arbitrary default values if doing so could alter security semantics.

Example:

~~~text
if payload_length > MAX_PAYLOAD:
    return INPUT_TOO_LARGE

if payload_length > available_bytes:
    return TRUNCATED_INPUT

if message_type not in supported_types:
    return UNSUPPORTED_TYPE

parse_and_process(payload)
~~~

Rejecting invalid input must occur before the parser accesses the payload using an untrusted length.

## 22. FFI and the Native Code Boundary

FFI (foreign function interface) allows one runtime to call code written or compiled for another environment. This is where many guarantees of one runtime may cease to apply automatically.

Examples:

- A managed runtime passes a pointer to a native library.
- A native library receives a buffer and length.
- A driver returns a handle or pointer.
- A plugin uses a different ABI from the host.
- Shared memory is updated by another process.

Before calling across FFI, determine:

- Can the pointer be null?
- Is length measured in bytes or elements?
- Who owns the buffer?
- Does lifetime extend until the function returns or until a completion callback?
- Are data types and alignment compatible?
- Can concurrent mutation occur?
- Are errors/exceptions allowed to cross the boundary?

Do not assume a managed runtime will automatically bounds-check native memory it does not manage.

## 23. Memory Isolation Between Processes vs. Within the Same Process

Operating systems typically use virtual memory and page permissions to isolate address spaces between processes. A process generally cannot arbitrarily read/write private memory of another process without special privileges and APIs.

However, inside a single process:

- Threads typically share the same address space.
- Modules can access memory regions permitted to the process.
- A pointer bug can affect another module's data.
- A plugin does not get its own address space merely by being a dynamic library.

If strong trust boundaries are needed between components, process isolation, sandboxes, capabilities, or hardware/OS protection mechanisms may be required. Bounds checking within a process does not replace isolation between components at different trust levels.

## 24. Checking in Debug, Test, and Production

Appropriate check levels can differ across environments:

| Environment | Commonly used checks |
| --- | --- |
| Development | Assertions, sanitizers, static analysis, debug metadata, bounds/type checks |
| Test/CI | Fuzzing, property-based tests, sanitizer builds, malformed input, concurrency tests |
| Staging | Near-production instrumentation, representative workloads, resource-limit testing |
| Production | Contract runtime checks, input validation, crash/telemetry, OS memory protection, and error monitoring |

Do not remove a security check solely due to cost without measuring. If optimization is needed, identify redundant checks, already-proven invariants, and whether a more efficient safe mechanism can replace them.

Internal assertions may be disabled in release builds depending on compiler/configuration. Do not use assertions as the sole mechanism for validating untrusted input or checking permissions.

## 25. Testing Bounds and Type Checks

Cases that should be tested:

- Negative indices.
- Indices equal to length.
- Indices greater than length.
- Empty buffers.
- Offset equal to capacity with count equal to 0.
- Offset greater than capacity.
- Count exceeding remaining space.
- Integer overflow when computing offsets, lengths, or allocation sizes.
- Strings without a terminator inside the permitted region.
- Payloads declaring a length larger than actually received bytes.
- Unsupported type tags.
- Missing or wrongly typed fields.
- Failed casts/downcasts.
- Null, stale, closed, or wrong-kind handles.
- Objects freed concurrently with operations.
- Late callbacks arriving after context lifetime ends.

### Fuzzing

Fuzzing supplies varied inputs, including malformed or boundary inputs, to find parser crashes, out-of-bounds accesses, integer overflows, and state inconsistencies.

Fuzz targets should:

- Have memory and time limits.
- Perform no uncontrolled side effects.
- Initialize and clean up state reliably between runs.
- Record seeds/inputs reproducing failures.
- Run with sanitizers where supported by the platform.

Fuzzing does not replace logic and authorization testing; it primarily helps discover inputs driving the program into unusual execution paths.

## 26. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "A non-null pointer is a valid pointer." | A pointer can be dangling, stale, misaligned, or point to an object with an expired lifetime |
| "An array has a declared size, so every access is safe." | Indices and offset calculations still need to stay within bounds |
| "A successful cast means the object has the right type." | A cast may only change interpretation; runtime validation or a contract is needed |
| "Typed languages don't need input validation." | External data still needs parsing, schema checks, length checks, and value-domain checks |
| "Guard pages catch every buffer overflow." | They only detect certain accesses touching the protected region |
| "Stack canaries protect all kinds of memory." | They target certain classes of stack corruption |
| "No sanitizer errors means no bugs." | Tools only detect a subset of defects along observed execution paths |
| "Once bounds-checked, there is no race." | State or lifetime can change after the check |
| "The OS isolates processes, so modules inside a process are isolated too." | Threads and modules typically share an address space |
| "Input checking is enough for security." | Authorization, lifetime, concurrency, and business invariants also matter |

## 27. Practical Examples

### Example A — Packet with Invalid Length

A packet declares a 4 KB payload while actual received data is only 80 bytes. The parser must verify that length does not exceed actual available bytes before reading fields. Otherwise, it could read past the packet buffer.

### Example B — Index Computed from Input

A request supplies an offset and count. The program checks `offset + count <= capacity`, but the addition can overflow. Check `offset` first, then verify `count <= capacity - offset`.

### Example C — Expired Pointer Lifetime

A callback holds a pointer to a request context. The request finishes and the context is freed, yet the callback still runs. Bounds checks might see the offset fits the old size, yet the pointer is no longer valid. Manage lifetime and await callback completion.

### Example D — Casting Wrong Handle Kind

An API accepts a generic handle. The caller passes a file handle into a function expecting a socket. If code merely casts types without verifying handle kind, it may invoke wrong operations on the resource. Use typed wrappers, tags, or handle tables with types/generations.

### Example E — TOCTOU When Closing a Resource

Thread A checks that a socket is still open. Thread B closes the socket before A sends data. The initial check is no longer sufficient; the two operations must be synchronized or socket management delegated to a single owner.

### Example F — Native Extension

A managed runtime bounds-checks its own arrays, while a native extension receives a raw pointer and length. The extension must verify length, alignment, lifetime, and ownership per ABI; the runtime cannot automatically protect all native accesses.

## 28. Practical Principles

1. **Check at trust boundaries:** verify length, offset, type, schema, and value domain before use.
2. **Distinguish spatial and temporal safety:** valid bounds do not prove the object is still alive.
3. **Check arithmetic before access:** avoid overflow in offsets, counts, and allocation sizes.
4. **Do not treat casts as validation:** use type metadata, tags, or appropriate verification APIs.
5. **Distinguish length and capacity:** read only existing data, write only within available space.
6. **Preserve invariants across concurrency:** checks and uses must be synchronized if state can change.
7. **Manage pointer/handle lifetimes:** do not use after free, close, destroy, or lease expiry.
8. **Use runtime/OS mechanisms as supplemental layers:** bounds checks, guard pages, canaries, and memory protection have distinct scopes.
9. **Enable sanitizers and static analysis in development:** test many paths and boundary inputs.
10. **Handle errors fail-safely:** reject invalid operations and clean up already-acquired resources.
11. **Treat FFI as its own boundary:** specify ABI, layout, alignment, ownership, and lifetime.
12. **Do not misplace reliance on stack/process isolation:** modules in the same process typically share an address space.
13. **Test malformed input and races:** fuzzing, boundary tests, and concurrency tests.
14. **Measure before removing checks:** optimizations must not break published safety invariants.

## 29. Self-Check Exercises

**Question 1.** How do spatial safety and temporal safety differ?

**Suggested answer:** Spatial safety ensures access stays within a valid region; temporal safety ensures the object still exists and is valid at access time.

**Question 2.** Why can checking `offset + count <= capacity` be unsafe?

**Suggested answer:** Addition can integer-overflow before comparison; check `offset` first and then compare `count` against `capacity - offset`.

**Question 3.** Does a bounds check verify that data has the right type?

**Suggested answer:** No. It checks access range; type/schema validation is a separate layer.

**Question 4.** Why does casting a pointer not make the pointer valid?

**Suggested answer:** A cast may only alter interpretation; it does not prove the pointer points to an object of the right type, alignment, or lifetime.

**Question 5.** Do guard pages detect every out-of-bounds access?

**Suggested answer:** No. Invalid accesses can still stay inside a mapped, permitted page.

**Question 6.** Why does a silent sanitizer run not prove a program is completely bug-free?

**Suggested answer:** It only instruments and detects specific bug classes along tested execution paths.

**Question 7.** How can TOCTOU happen with handles?

**Suggested answer:** A handle is valid when checked, yet another thread closes or changes it before the using operation executes.

**Question 8.** Why does FFI require separate ownership and lifetime checks?

**Suggested answer:** Native code may operate outside the calling runtime's memory management; both sides must agree on pointers, lengths, layouts, and usage duration.

**Question 9.** Does type checking replace access permission checking?

**Suggested answer:** No. Well-typed data can still arrive from an unauthorized caller; authorization is a separate layer.

## 30. Key Takeaways

Memory, bounds, and type checks help programs verify access ranges, sizes, and data interpretation before use. **Bounds checking protects spatial safety; ownership and lifetime management protect temporal safety; type checking verifies value structure/kind.** These three layers are related, yet none replaces another.

Checks must be especially strict at network, file, IPC, plugin, and FFI boundaries. Check offset/length arithmetic before access, avoid integer overflow and TOCTOU, and keep resources alive throughout the operation. Guard pages, stack canaries, OS memory protection, and sanitizers are supporting layers with specific scopes, not absolute guarantees. When a check fails, reject the operation, keep state consistent, and clean up safely.
