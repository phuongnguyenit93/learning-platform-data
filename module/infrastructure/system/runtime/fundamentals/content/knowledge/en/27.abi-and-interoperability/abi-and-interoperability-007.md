# Representation Conversion, Copying, and Pinning Data

When data crosses the boundary between two software components, both sides must agree on the representation and ownership rules. One component may use UTF-8 strings while the other uses UTF-16; one may store 64-bit integers while the other only supports 32-bit; a native library may take a pointer to memory while a managed runtime can relocate objects when garbage collection runs. Simply passing an address or copying raw bytes without an agreed contract can lead to misread, truncated, overwritten, or dangling-pointer data.

Three common integration techniques are:

- **Representation conversion (marshalling):** transforming data from one component's representation into a format understood by the other.
- **Data copying:** creating an independent memory region or moving contents into a buffer managed under another authority.
- **Data pinning:** ensuring a memory region or object is not relocated for a period so a provided address stays valid.

These techniques carry different costs and contracts. Conversion aligns meaning; copying decouples ownership and lifetime; pinning keeps addresses stable for APIs requiring fixed pointers. None of these techniques alone solves synchronization, ownership, or consistency issues.

This lesson belongs to the **ABI and Interoperability** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to any specific programming language. These principles apply whenever data crosses an ABI, FFI, plugin, native library, operating system, device, shared memory, or inter-process protocol boundary.

## 1. Why Does Data Need a Representation Contract?

A value in a program is more than a sequence of bytes. To interpret it properly, the receiver must know:

- Data type and valid value range.
- Integer size and signedness.
- Byte order (endianness).
- Character encoding.
- Structure layout, alignment, and padding.
- Array length, stride, and boundary determination.
- Meaning of null, enums, booleans, and special values.
- Which address space an address/pointer belongs to.
- Who owns the memory and how long it remains valid.

For example, the same four bytes could represent an integer, a floating-point number, character code units, or part of a struct. If two sides disagree on type, byte order, and layout, the exact same byte sequence yields two different values.

### 1.1. ABI Boundary

An **ABI (Application Binary Interface)** specifies how compiled components interact at the binary level. Beyond function calling rules, an ABI may specify:

- How arguments are passed and results returned.
- Data type sizes, alignments, and layouts.
- How pointers, enums, booleans, and structs are represented.
- Symbol, linkage, and error handling rules.
- Ownership or resource deallocation rules per API.

Two components may use different languages or runtimes yet interoperate if they obey the same ABI. Conversely, two components in the same language can still be incompatible if architecture, compiler options, packing, calling convention, or ABI version differs.

## 2. What Is Representation Conversion?

Representation conversion is the process of transforming a value from one storage/exchange form into another while preserving its contractual meaning.

Examples:

- Converting native integers into protocol-defined byte order.
- Converting UTF-16 strings to UTF-8.
- Converting an internal struct into a message with field names and a version.
- Converting an internal enum into a stable API numeric code.
- Converting an internal timestamp into units and an epoch understood by another system.

Conversion is not reinterpretation. Reinterpretation merely reads the same bit pattern under a different type; it does not preserve semantic equivalence.

### 2.1. Byte Order Example

A 32-bit integer with hexadecimal value `0x12345678` can be stored as:

```text
Big-endian:     12 34 56 78
Little-endian:  78 56 34 12
```

If the sender writes bytes in little-endian while the receiver reads big-endian, the decoded value differs. Exchange protocols must define an explicit byte order instead of relying on the host machine's native endianness.

### 2.2. Width and Signedness

A 64-bit integer may exceed the representable range of a 32-bit integer. When converting types, decide whether to:

- Reject values out of range.
- Use a wider type on both sides.
- Clamp per business rules if permitted.
- Use a multi-part or decimal string representation in protocols.

Narrowing casts can drop bits or flip signs. Do not silently convert values representing money, sizes, offsets, or identifiers.

## 3. Strings and Encodings

Character strings require agreement on encoding, length determination, and termination representation.

Common forms:

- UTF-8: characters range from 1 to 4 bytes.
- UTF-16: typically uses 16-bit code units; some characters require surrogate pairs.
- UTF-32: uses 32-bit code units.
- NUL-terminated strings: require a zero byte/code unit to signal end of string.
- Length-prefixed strings: length is transmitted explicitly.

### 3.1. Character Length Does Not Equal Byte Length

In UTF-8, character count does not necessarily equal byte count. If an API expects buffer length in bytes while the caller supplies character count, truncation or out-of-bounds reads can happen.

Similarly, UTF-16 can use two code units for one Unicode scalar value. Do not treat every code unit as a complete displayable character.

### 3.2. NUL-Terminated vs. Length-Delimited

A NUL-terminated string uses a NUL character to mark termination. It cannot directly represent data containing embedded NUL bytes unless the API defines escaping rules.

A length-delimited string passes length explicitly and can carry NUL bytes in the payload. Still, both sides must agree on:

- Whether length is in bytes, code units, or characters.
- Which encoding is used.
- Whether the terminator is included in the length.
- Whether embedded NULs are permitted.
- What maximum length applies.

### 3.3. Handling Invalid Encodings

When converting encodings, a string may contain invalid byte sequences or characters unrepresentable in the target encoding. Policy must clearly specify whether to:

- Reject the entire value.
- Substitute a replacement character.
- Escape unrepresentable data.
- Preserve raw bytes if the protocol mandates binary data.

Do not silently replace characters in identifiers, file paths, or critical business data.

## 4. Structure Layout, Alignment, and Padding

An in-memory structure has fields, offsets, alignment, and potentially padding between fields or at the end of the structure.

Conceptual example:

```text
struct Record:
    uint8  kind
    uint32 length
    uint16 flags
```

One ABI may place padding after `kind` so `length` is properly aligned. Another ABI or different packing options may yield a different layout.

### 4.1. Why Should Raw Structs Not Be Serialized Arbitrarily?

Writing raw struct bytes to a file or sending them over a network risks:

- Different padding across compilers/architectures.
- Different byte orders.
- Different type widths.
- Padding containing uninitialized bytes.
- Pointers inside the struct being meaningful only in the current process.
- Field changes breaking older ABIs.

Raw structs can work between two components built against the same ABI under a strict contract, but they are not a durable or portable exchange format by default.

### 4.2. Alignment

Some architectures require data type addresses to be aligned to specific boundaries. Accessing unaligned data can:

- Be slower due to extra hardware handling.
- Be split into multiple memory operations.
- Trigger faults on certain architectures or instructions.

When receiving an external byte buffer, do not cast it directly to a struct pointer unless alignment and layout are guaranteed. Copy fields into aligned variables or use safe byte-decoding APIs.

### 4.3. Structure Versioning

A stable ABI generally requires extension rules:

- Include a version or size field.
- Preserve the meaning of existing fields.
- Add new fields compatibly.
- Reserve fields/flags if specified by the contract.
- Do not change the meaning of published enums or fields.
- Define handling for unsupported fields.

Appending a field to the end of a struct can still be incompatible if caller/callee assume a fixed size without version/size negotiation.

## 5. Arrays, Stride, and Buffers

When passing arrays across an ABI, both sides must agree on:

- Address of the first element.
- Number of elements.
- Size of each element.
- Stride between elements.
- Layout of each element.
- Buffer alignment.
- Who owns the buffer and who may mutate it.

Not all arrays are contiguous at exact element size. Some structures have padding or stride wider than payload; images/tensors may have row pitch or plane offsets.

### 5.1. Length in Elements or Bytes?

An API may accept:

```text
pointer + element_count
```

or:

```text
pointer + byte_length
```

Confusing the two units causes over-reads past buffer ends. Parameter names and documentation must specify units; check `element_count * element_size` for integer overflow before allocating.

### 5.2. Null Pointers and Empty Buffers

A null pointer does not necessarily mean an empty array. An API may specify:

- Null pointer with length 0 is valid.
- Null pointer is always invalid.
- Null pointer means "value not provided."
- An empty buffer must have a valid non-null address with length 0.

Caller and callee must agree on these edge cases.

## 6. Pointers Are Not an Exchange Format

Pointers are normally virtual addresses within a single process's address space. A pointer value from process A cannot be used directly by process B as a valid address.

Do not:

- Write pointers to files expecting another process to reuse them after restart.
- Send pointer addresses over a network.
- Store pointers in shared memory assuming every process maps the region at the exact same address.
- Retain pointers after the owner frees or moves the object.

For shared memory, use relative offsets from the shared region's base address, handles, or indices instead of raw pointers. Each process computes local addresses from its own mapped base address.

### 6.1. Opaque Handles

An API can return an opaque handle instead of letting callers manipulate internal layouts directly. The handle represents a component-owned resource:

```text
resource = library_create(config)
library_execute(resource, input, output)
library_destroy(resource)
```

The caller does not need to know `resource`'s internal layout. This reduces ABI coupling to internal layout and lets the library change implementations without breaking caller field accesses.

## 7. Marshalling and Unmarshalling

**Marshalling** packages data into a representation suitable for crossing a boundary. **Unmarshalling** decodes that representation into structures used by the receiver.

A typical pipeline includes:

1. Identify schema and version.
2. Validate types, lengths, and value ranges.
3. Convert encodings/byte order/layout.
4. Allocate or populate buffer/message.
5. Transfer data across ABI/IPC/network.
6. Validate payload on the receiving side.
7. Decode and construct internal representation.
8. Attach ownership/lifetime to decoded data.

```mermaid
flowchart LR
    A["Internal data A"] --> B["Validate"]
    B --> C["Marshal / convert"]
    C --> D["Buffer or ABI representation"]
    D --> E["Component boundary"]
    E --> F["Unmarshal / convert"]
    F --> G["Validate on receiver"]
    G --> H["Internal data B"]
```

### 7.1. Validate Before Allocating

Externally supplied lengths and counts must be validated before allocating or computing offsets. Bound:

- Maximum total bytes.
- Maximum element count.
- Nested structure depth.
- Field count and string lengths.
- Overflow-free offset multiplications/additions.

Otherwise, a malformed payload can trigger huge allocations, integer overflows, or out-of-bounds accesses.

### 7.2. Conversion Can Be Lossy

Representation conversion may not be reversible:

- 64-bit to 32-bit integer overflows.
- Unicode to a narrow encoding drops characters.
- Floating-point to integer truncates fractional parts.
- Timestamp conversion from nanoseconds to milliseconds loses precision.

The API must specify whether to reject, round, clamp, or substitute.

## 8. Copying Data: Value, Shallow Copy, and Deep Copy

Copying creates another memory region holding contents from the source. Yet "copy" can mean different things:

- **Value copy:** copies the value of a scalar or simple struct.
- **Shallow copy:** copies direct fields, while embedded pointers/references still point to the old objects.
- **Deep copy:** recursively copies referenced objects per defined rules.
- **Copy-in/copy-out:** copies data into callee space before a call and/or copies results back afterward.

### 8.1. Shallow Copies Can Still Share Data

Example:

```text
original:
    name_pointer -> "alpha"
    count = 3

copy = shallow_copy(original)
```

After a shallow copy, both structures still point to the same string buffer. If one side mutates or frees the string, the other observes changed data or holds an invalid pointer.

### 8.2. Deep Copies Need Ownership Rules

A deep copy can allocate independent memory for strings, arrays, and nested objects. However, clarify:

- Should shared objects be duplicated or preserve aliasing?
- Are reference cycles possible?
- Who frees the copy?
- Is object identity preserved?
- Are non-copyable resources like socket/file handles copied?

Not every resource can be deep-copied. Handles usually require API-level retain/duplicate calls rather than copying handle struct bytes.

## 9. Copy-In/Copy-Out Across an ABI

Some ABIs or APIs use separate buffers to isolate caller and callee memory:

1. Caller prepares data.
2. Runtime copies data into a buffer suitable for the callee.
3. Callee processes the buffer.
4. Results are copied back or ownership is transferred.

Advantages:

- Decouples lifetimes from internal buffers.
- Prevents the callee from holding pointers to relocatable memory.
- Provides a natural place to convert encoding/layout at the boundary.
- Creates a data validation checkpoint.

Trade-offs:

- Increases memory bandwidth and latency.
- Requires buffer allocation or pooling.
- May keep two copies of large payloads alive simultaneously.
- Requires error-handling rules if copy-in succeeds but copy-out fails.

For small payloads, copying is typically simpler and safer than zero-copy optimizations. For large payloads, measure costs before redesigning.

## 10. Zero-Copy and Buffer Sharing

**Zero-copy** typically means avoiding one or more data copies between layers. It does not necessarily mean zero copies anywhere along the entire path.

Approaches include:

- Passing slices/views referencing existing buffers.
- Using shared memory.
- Using scatter/gather I/O to send multiple buffer segments without coalescing into a new buffer.
- Using memory mapping.
- Using reusable buffer pools.
- Using APIs that transfer buffer ownership between components.

### 10.1. Conditions for Safe Zero-Copy

- Buffer lifetime is long enough.
- Producer does not mutate data while consumer is reading.
- Consumer clearly knows when it may release or return the buffer.
- Alignment, layout, and encoding match.
- Both sides share an ownership synchronization protocol.
- Buffer does not move if the API requires a fixed address.

Zero-copy reduces copying at the cost of ownership complexity. If the producer reuses a buffer too early, the consumer may read data from a subsequent request.

### 10.2. Copying Can Be Faster Than Zero-Copy

For small payloads, managing shared ownership, reference counts, synchronization, and cache contention can cost more than a single copy. Copying also creates a stable snapshot for the callee to process independently.

Optimize to zero-copy only when copying is a measured bottleneck and lifetimes/ownership can be proven safe.

## 11. Ownership and Lifetime Across Boundaries

Every API accepting pointers/buffers must state what rights caller and callee hold:

- **Borrow:** callee only borrows data during the call or specified scope.
- **Retain/share:** callee keeps a reference after returning; requires refcounting/retain-release or ownership handles.
- **Transfer:** caller transfers ownership; caller must not use or free afterward.
- **Copy:** callee makes an independent copy; caller may free the source per contract.

Example contracts:

```text
library_process_borrowed(data, length)
    // callee uses data only before returning

library_submit_owned(buffer)
    // ownership transfers to library when submit succeeds

library_get_copy(out_buffer)
    // caller receives a copy and must free it per API
```

Function names are illustrative, not a specific API. The contract must state what happens if submit fails: does ownership transfer or remain with the caller?

### 11.1. Allocator Must Match Deallocator

Do not assume a caller can use its own allocator to free memory allocated by another library. Two components may use different allocators, heaps, or runtimes.

Safe patterns:

- The allocating component provides a matching destroy/free function.
- Caller allocates the buffer and passes capacity; callee writes within bounds.
- Use opaque handles with release functions.
- Use an allocator callback agreed upon in the ABI.

Freeing memory with an incompatible allocator can corrupt the heap or cause hard-to-reproduce crashes.

## 12. Pinning: Keeping Addresses Stable

In runtimes with moving garbage collectors, object addresses can change when the collector compacts the heap. A native library receiving a pointer requires a stable address throughout its access duration.

**Pinning** is a mechanism holding an object/memory region at a non-movable location for a defined period or scope.

Example:

```text
object = allocate_managed_buffer()

pin_handle = pin(object)
try:
    native_library_use(pointer_of(object), length)
finally:
    unpin(pin_handle)
```

After unpinning, the runtime may move the object per its memory management policy. Native pointers must not be retained after the pin scope ends.

### 12.1. Why Does Native Code Need Pinning?

A native API may:

- Hold the pointer during a synchronous operation.
- Use the pointer for asynchronous I/O.
- Pass the address to a device or DMA subsystem.
- Register the buffer with the kernel or a driver.

If the object moves while native code holds the old address, the pointer becomes stale and points to memory no longer holding the original object.

### 12.2. Pinning Is Not Copying

| Technique | What Changes | Advantages | Cost/Risks |
| --- | --- | --- | --- |
| Copy | Creates a new data region | Independent ownership and lifetime | CPU, memory bandwidth, and allocation |
| Share/borrow | Shares existing data region | Avoids copying | Requires managing lifetime, mutation, and synchronization |
| Pin | Keeps current region's address stable | Native code can hold pointer within pin scope | Limits compaction/movement, increases GC or memory pressure |

Pinning does not create a snapshot and does not stop another party from mutating contents. It solves only location stability per contract.

## 13. Costs and Limits of Pinning

Long-lived pinning can degrade moving collectors:

- Pinned regions create holes in a compacted heap.
- Movable objects may be difficult to compact into contiguous space.
- Large or long-lived allocations can cause fragmentation.
- The collector may have to track extra metadata or pinned regions.
- Excessive pinning can increase pauses or reduce throughput depending on the runtime.

### 13.1. Pin Briefly

Best practices:

- Pin right before calling the API requiring a pointer.
- Keep pins as short-lived as possible.
- Unpin immediately once the operation stops using the address.
- Avoid waiting on network or user input inside a pin scope.
- Avoid holding pinned objects unnecessarily across layers.

### 13.2. Pinned Buffer Pools

For repetitive I/O workloads, a runtime can maintain a pool of pre-pinned buffers. Workers borrow a buffer, use it for an operation, and return it to the pool.

Pooling reduces pin/unpin churn and allocations, though capacity limits, backpressure, and ensuring a buffer is never handed to two concurrent operations are required.

### 13.3. Pinning Does Not Guarantee Thread Safety

A pinned object can still be modified concurrently by multiple threads. A stable address does not imply immutability, absence of data races, or memory visibility. Mutexes, atomics, ownership transfers, or proper synchronization protocols are still required.

## 14. Object Pinning and Page Pinning Are Different

The term pinning is also used at the OS and device layers:

- **Object pinning:** the runtime prevents an object from moving in the managed heap.
- **Page pinning/registration:** the OS or driver keeps memory pages resident and mapped properly for I/O or device access, such as DMA or registered memory.

Both can occur together without replacing each other. An immovable object can still sit on pages a device is not yet permitted to access. Conversely, kernel-level page pinning does not automatically stop a managed runtime from moving an object or freeing a buffer.

When integrating with devices, follow both runtime contracts and driver/OS contracts regarding addresses, page registration, alignment, cache coherency, and deregistration timing.

## 15. Asynchronous I/O and Buffer Lifetime

In asynchronous I/O, the submit call may return before the kernel, device, or worker finishes. If the API retains the pointer, the buffer must stay valid until final completion or confirmed cancellation per contract.

Conceptual workflow:

1. Allocate or obtain a buffer from a pool.
2. Pin or register the buffer if required by the API.
3. Submit the operation.
4. Transfer ownership/lifetime to the operation context.
5. Receive completion or cancellation confirmation.
6. Read results and handle actual byte counts.
7. Deregister/unpin if needed.
8. Return the buffer to the pool or free it.

Do not unpin merely because submit returned. Nor free a buffer merely because the caller timed out while the operation might still touch it.

### 15.1. Submit Failures vs. Completion Failures

If submit fails immediately, ownership may remain with the caller per API contract and the caller must clean up. If submit succeeds but completion reports an error, the operation owner must handle completion before releasing the buffer.

Both error paths must be designed explicitly to avoid leaks or double-frees.

## 16. Choosing Copy, Share, or Pin?

No single choice fits every case:

| Scenario | Typically Appropriate Choice | Reason |
| --- | --- | --- |
| Small payload, synchronous native call | Copy or short-term borrow | Simple, easy to control lifetime |
| Callee reads only during call | Borrow | Avoids copying if pointer/layout match |
| Callee keeps data after returning | Copy or explicit retain/transfer | Avoids pointers into expired lifetimes |
| Moving GC runtime, native keeps pointer | Pin for needed duration or copy to native buffer | Ensures stable address |
| Async I/O keeps buffer until completion | Buffer with clear ownership, pin/register if needed | Lifetime extends past submit |
| Large payload, high throughput | Buffer pool, shared memory, or measured zero-copy | Reduces copies and allocations |
| Cross-process / cross-machine communication | Serialize or shared-memory protocol | Raw pointers cannot cross address spaces |
| Data needs an immutable snapshot | Copy or immutable buffer | Isolates producer mutations from consumer |

A pragmatic rule: start with an explicit copy/ownership contract; move to sharing, zero-copy, or pinning only when justified by measurement and provable lifetimes.

## 17. End-to-End Example: Managed Runtime Calling a Native Library

Suppose an application receives image data in a managed buffer and calls a native library to compress it.

### 17.1. Representation Conversion

Application and library must agree on:

- Pixel format.
- Width/height.
- Row stride.
- Bytes per pixel.
- Byte order if channels span multiple bytes.
- Buffer alignment.
- Error reporting and output size.

Do not pass only a pointer and width/height while omitting stride, format, and capacity.

### 17.2. Choosing Buffer Passing

If the library only touches the buffer synchronously, borrow or copy depending on layout and lifetime. If the runtime can move objects, pin within the call scope or copy into a native buffer.

If the library submits compression asynchronously and retains the pointer, the buffer must be pinned/retained or ownership transferred to the operation context until completion.

### 17.3. Handling Results

The caller checks actual output byte count, errors, and capacity. If the library allocated the output, the caller must free it using the ABI-supplied library function—never a different allocator.

```mermaid
sequenceDiagram
    participant R as Managed runtime
    participant A as ABI adapter
    participant N as Native library
    R->>A: Buffer + format + dimensions
    A->>A: Validate layout / length / alignment
    A->>R: Pin or create native copy
    A->>N: Call native function with valid pointer
    N-->>A: Output length / status
    A->>A: Validate result and ownership
    A->>R: Unpin or release buffer at the right time
    A-->>R: Normalized result
```

## 18. Measurement and Diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Bytes converted | Bytes requiring representation conversion |
| Conversion latency | Time spent marshalling/unmarshalling |
| Copy bytes/count | Volume and frequency of copies |
| Allocation count/bytes | Allocations and volume at boundaries |
| Zero-copy ratio | Fraction of payloads avoiding one or more specific copies |
| Pinned bytes/count | Volume and count of pinned objects/regions |
| Pin duration | How long pins are held |
| GC pause/compaction metrics | Impact of pinning on the collector |
| Buffer pool utilization | Pool occupancy |
| ABI validation failures | Layout, version, length, or alignment errors |
| Ownership/lifetime violations | Use-after-free, double-free, or retain leaks |
| Boundary latency | Total time spent at ABI/FFI boundaries |

### 18.1. Symptoms and Possible Causes

| Symptom | Possible Cause | Inspection Approach |
| --- | --- | --- |
| Wrong numbers received on another machine | Endianness, width, or signedness mismatch | Inspect schema and byte order |
| Truncated or garbled strings | Wrong encoding/length/NUL contract | Check byte length and encoding |
| Native code reads wrong fields | Struct layout, packing, or alignment differs | Check ABI, offsets, and sizes |
| Crash after native call | Pointer expired or object moved | Check ownership and pin scopes |
| Data changes unexpectedly | Shallow copy or mutated shared buffer | Check aliasing and synchronization |
| Heap corruption on free | Allocator/deallocator contract mismatch | Use allocating component's release API |
| Poor GC pauses or throughput | Too many or too-long pinned objects | Measure pinned bytes and pin duration |
| Async I/O corrupts data | Buffer unpinned/reused before completion | Check operation lifetimes |
| Zero-copy slower than copy | Sync/refcount/cache contention overhead | Measure per boundary and test buffer pools |

### 18.2. Investigation Workflow

1. Identify the ABI boundary and which component owns each data region.
2. Document types, widths, signedness, encoding, endianness, size, and alignment.
3. Check length, capacity, stride, and offset math.
4. Identify whether data is copied, borrowed, retained, or transferred.
5. Verify which allocator allocated and which API frees.
6. If pinning, record pin/unpin timing and operations retaining pointers.
7. For async I/O, match buffer lifetime against final completion/cancellation.
8. Measure conversion/copy/pin costs before optimizing.
9. Test on the exact target architecture, ABI version, and deployment runtime.

## 19. Safe Design Principles

- **Define representations explicitly:** types, widths, signedness, encoding, byte order, layout, and version.
- **Never serialize raw pointers:** use offsets, handles, or portable schemas.
- **Validate before allocating/reading:** check lengths, capacities, strides, alignments, and overflow.
- **State ownership clearly:** borrow, copy, retain, or transfer; who frees and when.
- **Match allocators:** free using the same API/allocator that allocated.
- **Scope pins tightly:** pin only when a stable address is needed and unpin once the operation stops using the pointer.
- **Keep buffers until completion:** async submission does not end buffer lifetime.
- **Do not confuse pinning with locking:** pinning prevents neither mutation nor data races.
- **Do not assume zero-copy is always better:** measure costs and ownership complexity.
- **Version ABIs:** keep published fields, sizes, and semantics compatible.
- **Test across platforms:** architectures, compilers, runtimes, and filesystems/devices may differ.

## 20. Common Misconceptions

**"The same byte sequence always means the same thing."** False. Type, encoding, byte order, and layout must be known.

**"Whole structs can be written to files for long-term exchange."** Unsafe if ABI, padding, pointers, or byte order change.

**"Pointers are data identifiers usable in any process."** False. Pointers normally make sense only in the owning process's address space.

**"Shallow copy produces completely independent data."** False. Embedded pointers/references can still be shared.

**"Zero-copy means zero copies anywhere."** Not necessarily. It usually avoids one or more specific copies.

**"Pinning copies data to a fixed region."** False. Pinning keeps the address/location stable; copying creates another data region.

**"Nobody can modify a pinned object."** False. Pinning provides neither mutual exclusion nor immutability.

**"Unpinning right after async submit is safe."** False if the kernel/device/native library still retains the pointer to the buffer.

**"Memory can be freed with any allocator."** False. Allocator and deallocator must follow the same contract.

## 21. Self-Check

**Question 1.** Why can two components read the same byte sequence as two different numbers?

**Answer:** They may use different byte orders, widths, signedness, or data types.

**Question 2.** Why are raw structs not a portable exchange format?

**Answer:** Layout, padding, alignment, field sizes, and pointers can depend on ABI/compiler/architecture.

**Question 3.** How does shallow copy differ from deep copy?

**Answer:** Shallow copy copies direct fields yet may keep shared pointers/references; deep copy creates copies of referenced data per defined rules.

**Question 4.** When is pinning useful?

**Answer:** When a native component or device requires a stable address while the runtime might move objects, such as a managed heap with a compacting GC.

**Question 5.** Does pinning protect data from being modified by another thread?

**Answer:** No. It only keeps location stable; ownership, immutability, or synchronization mechanisms are still needed.

**Question 6.** Why must buffers used for async I/O stay alive until completion?

**Answer:** Because the kernel, device, or library may continue accessing the buffer after the submit function returns.

**Question 7.** Why can zero-copy be slower than copying?

**Answer:** Ownership management, synchronization, reference counting, and cache contention can outweigh copying cost, especially for small payloads.

**Question 8.** Who should free memory allocated by a native library?

**Answer:** Per the ABI contract, typically the library itself via a matching release/destroy function or an agreed allocator callback.

**Takeaway:** Data crossing an ABI boundary requires a clear contract covering representation, layout, encoding, alignment, length, and ownership. Marshalling converts data to a receiver-understood representation; copying creates independent regions; sharing/zero-copy reduces copies yet demands strict lifetime and synchronization; pinning keeps addresses stable when native code or devices need pointers longer than a single call. Pinning does not replace locks, does not prevent mutation, and must be held until final operation completion. Choose data-passing strategies based on the ABI, ownership, and measured data, in the runtime of programs and software in general, independent of programming language.
