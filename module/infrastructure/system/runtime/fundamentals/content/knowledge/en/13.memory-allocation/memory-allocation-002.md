# Contract Between an Allocation Request and the Returned Memory Region

When a software component requests a memory allocation, it is asking the execution environment to provide a region usable for a specific purpose. The returned region must satisfy the conditions the caller relies on: sufficient capacity, appropriate alignment, a defined lifetime, and clear rules for ownership and deallocation.

Those conditions form the **memory allocation contract** between the requester and the allocator or memory-managing runtime. If the caller assumes more than the contract guarantees, the program may read or write out of bounds, free the wrong region, use uninitialized data, or access memory after its lifetime has ended.

This lesson belongs to the **Memory Allocation** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope refers to the runtime of **programs and software in general**, not tied to a single programming language. The examples describe guarantees commonly found in dynamic allocation systems; specific APIs may differ in error handling, alignment, data initialization, actual size, and reclamation mechanisms.

## 1. Memory Allocation Is a Conditional Request

**Memory allocation** is the process of requesting a memory region to store data or support a task for a defined period. The requester may be an application, library, runtime, allocator, or another system component.

An allocation request typically needs to describe at least:

- **Size:** how many bytes or elements are needed.
- **Alignment:** what boundary the starting address must satisfy.
- **Purpose and usage:** reading, writing, storing objects, I/O buffers, data structures, or shared data.
- **Expected lifetime:** used during a short operation, a session, or the entire process lifetime.
- **Initialization requirement:** whether the region must be zeroed, pattern-initialized, or merely writable.
- **Ownership rules:** which component is responsible for freeing or returning the region to a pool.

Not every API accepts all of this information as parameters. Some of it may be determined by the data type, allocator, pool, arena, or the calling component's contract.

Pseudocode example:

~~~text
request:
    size = 256 bytes
    alignment = 16 bytes
    initialization = uninitialized
    lifetime = until request processing completes

region = allocator.allocate(request)

if region is available:
    use region within its guaranteed capacity
    release region according to allocator contract
else:
    handle allocation failure
~~~

This is a conceptual model. A minimal API may accept only a size and return a pointer; the remaining requirements must be inferred from the API, data type, or memory-management conventions.

## 2. What Must the Returned Memory Region Satisfy?

The allocation contract can be broken down into several independent properties:

| Property | What the Caller Needs to Know |
| --- | --- |
| **Capacity / size** | How many bytes can be used without going out of bounds? |
| **Base address** | Where does the region begin? |
| **Alignment** | Does the address meet alignment requirements? |
| **Validity** | Was the region allocated successfully and is it still valid? |
| **Initial state** | Has the content been initialized or not? |
| **Access rights** | Under what contract can it be read/written? |
| **Lifetime** | Until what time or event does the region remain valid? |
| **Ownership** | Who has the right and responsibility to release it? |
| **Reclamation method** | Which API/allocator/pool must be used to return the region? |

One property must not be inferred from another. For example, having 256 bytes available does not prove that the data inside has been zeroed; having a properly aligned address does not prove that the region is still alive or that the caller owns the right to free it.

~~~mermaid
flowchart TD
    A["Caller describes request<br/>size, alignment, lifetime"] --> B["Allocator checks and processes request"]
    B --> C{"Allocation succeeded?"}
    C -- "No" --> D["Report failure per API"]
    C -- "Yes" --> E["Return memory region per contract"]
    E --> F["Caller checks result and initializes data"]
    F --> G["Use within valid bounds and lifetime"]
    G --> H["Release via matching allocator when usage rights end"]
~~~

The diagram illustrates the basic exchange cycle. Some APIs combine checking and initialization into one operation; some runtimes manage lifetimes automatically. Regardless of implementation, the caller still needs to understand success conditions, usage bounds, and reclamation responsibilities.

## 3. Requested Capacity vs. Permitted Usable Capacity

### 3.1. Requested Size Is the Minimum Usable Limit

If the caller requests N bytes and the allocation API succeeds with standard guarantees, the caller is permitted to use an N-byte range per the contract. This range is often described as a half-open interval:

~~~text
[base, base + requested_size)
~~~

The base address belongs to the region; the address immediately after the last byte does not. If 100 bytes are requested, offsets from 0 to 99 are within the requested bounds.

One should not read or write extra bytes simply because the allocator internally may have rounded the size up to a size class or allocated a larger block. **Capacity managed internally by the allocator** and **capacity guaranteed by the API for the caller to use** can differ.

### 3.2. Actual Size May Be Larger Than Requested

Allocators often manage memory in blocks, size classes, or units suitable for alignment. Thus, a 100-byte request may be served using an internal block larger than 100 bytes.

The remainder may be used for metadata, padding, alignment, or retained for reuse. Unless the API explicitly exposes a larger usable capacity, the caller should rely only on the requested and guaranteed size.

### 3.3. Zero Size

A 0-byte allocation request is a case that requires checking the API documentation. Systems may:

- Return a special value or a failure result.
- Return a non-null value that does not represent a region where any byte can be written.
- Specify dedicated rules when freeing that result.

One must not assume that a region returned for a 0-byte request can hold at least one byte. If the application needs a region to operate on, define the policy for size 0 clearly before calling the allocator.

## 4. Address Alignment

### 4.1. What Is Alignment?

**Alignment** is the requirement that the starting address of data lie on a specific boundary. For example, 16-byte alignment typically means the starting address is divisible by 16 in the platform's address representation.

Certain data types, CPU instructions, or device interfaces have alignment requirements. Unaligned access may:

- Be supported by hardware but run slower.
- Be restricted for certain instructions or access types.
- Cause an exception or fault on certain platforms.
- Violate an ABI or API contract even if a specific CPU can execute it.

### 4.2. The Allocator Must Satisfy Requested Alignment

If an API allows requesting a specific alignment and returns success, the region's address must satisfy that condition. For example:

~~~text
requested alignment = 16 bytes
returned base address = 0x...A0

0x...A0 is divisible by 16
therefore the address satisfies this alignment
~~~

The example illustrates only the check. Valid alignment values, maximum limits, and how alignment is requested depend on the API and platform.

### 4.3. Alignment Differs from Size

Requesting 64 bytes with 16-byte alignment means needing at least 64 usable bytes and a starting address meeting 16-byte alignment. Alignment is not the number of allocated bytes; size likewise does not automatically guarantee alignment.

### 4.4. Padding and Memory Overhead

To satisfy alignment, an allocator may need to insert padding between blocks or allocate a larger internal block. This can increase the actual memory held compared to the total useful data size.

Padding is not always waste: it can help the CPU access data better or satisfy ABI requirements. However, when there are many small objects, alignment and metadata overhead can become significant.

## 5. Initialization State of the Memory Region

A successfully allocated memory region does not contain meaningful data by default.

### 5.1. Uninitialized Allocation

Some APIs return uninitialized memory. The bytes may contain leftover data from prior allocator usage or an unspecified state per contract.

Therefore, the caller must write the required data before reading. Reading uninitialized memory can lead to undefined results, information leakage, or invalid behavior under the execution model.

### 5.2. Zero-Initialized Allocation

Some APIs or allocation options guarantee the region is zeroed before the caller uses it. This is useful when data structures require zero initial state or when avoiding exposure of old data.

However, zero bytes are not necessarily equivalent to a valid state for every data type or object. The application must still initialize according to structure/type rules and business contracts.

### 5.3. Pattern-Based or Structural Initialization

A typical allocator manages only byte regions and does not necessarily know the logical structure of the data. A higher layer may construct objects, set default fields, establish invariants, or invoke initialization routines.

One should distinguish:

1. **Allocating the byte region:** obtaining storage space.
2. **Initializing data:** writing initial values.
3. **Constructing the object:** ensuring invariants and relationships between fields.
4. **Ready for use:** the object satisfies the contract for other components to access.

A memory region may already be allocated while the object inside it is not yet ready.

## 6. Lifetime: How Long Does the Memory Region Remain Valid?

The **lifetime** of a memory region is the duration during which the caller is permitted to use that region per contract. A lifetime may be tied to:

- A function call or stack frame.
- An object or data structure.
- A task or processing request.
- A session.
- A process.
- A pool/arena or system-managed memory region.

When the lifetime ends, the region may be returned to the allocator, reused, or reclaimed according to the environment's mechanism. The old address may still remain in a pointer variable, but that does not mean the memory still belongs to the original object.

### 6.1. Lifetime Differs from Physical Byte Existence

An allocator may keep a block in the heap after an object has been freed so it can be reused for another request. The memory page may still remain mapped with read/write permissions.

Yet by the caller's contract, the old object's lifetime has ended. Accessing via the old pointer may read the new object's data or corrupt the allocator.

### 6.2. Lifetime Must Match Where References Are Stored

If a task holds a pointer to a buffer, the buffer must exist at least until the task no longer uses it. If a callback is registered to run later, the data referenced by the callback must still be valid when the callback is invoked.

Example:

~~~text
function handle_request():
    buffer = allocate(1024)
    schedule_async_task(process, buffer)
    release(buffer)
~~~

This pseudocode has a bug if the asynchronous task can run after the buffer is freed. The caller must transfer ownership to the task, keep the buffer alive until completion, or use an appropriate lifetime management mechanism.

## 7. Ownership: Who Is Responsible for Freeing?

**Ownership** describes which component is responsible for managing the lifetime and releasing the memory region. The contract must answer:

- Who receives initial usage rights?
- Can the region be shared across multiple components?
- May the recipient keep a reference after the function returns?
- Who is responsible for invoking the release operation?
- Can ownership be transferred to another component?
- After release, how must remaining references be handled?

### 7.1. Exclusive Ownership

One component owns the memory region and is responsible for releasing it when no longer needed. Other components may borrow access for a period, but must not release it on their own unless the contract grants that right.

### 7.2. Shared Access

Multiple components may read or operate on the same memory region concurrently. This requires lifetime, synchronization, and write-permission rules. Sharing a pointer does not mean sharing the right to free.

### 7.3. Ownership Transfer

A function may return a memory region to the caller and transfer management responsibility to the caller. From the moment ownership transfers, the creator must not continue freeing that region if the contract transferred ownership completely.

### 7.4. Borrowing Access

A component may borrow a memory region to read/write for a defined period without owning it. The owner must ensure the region stays alive throughout the borrow duration; the borrower must not retain references beyond the duration or free the region without authorization.

Ownership is a contract about responsibility and lifetime. An address or pointer alone does not encode that ownership completely.

~~~mermaid
sequenceDiagram
    participant A as Allocator
    participant O as Creating component
    participant C as Receiving component
    A-->>O: Return valid memory region
    O->>O: Initialize and validate data
    O->>C: Transfer ownership or lend access
    C->>C: Use within permitted lifetime
    C->>A: Release if ownership was transferred
    A-->>C: Reclaim / reuse per allocator mechanism
~~~

If the region is only borrowed, the recipient does not call release; the original owner must guarantee the region stays alive until the borrow ends. If ownership is transferred, the recipient is responsible for calling release per contract.

## 8. Release Must Match the Allocation Mechanism

Memory must be returned to the exact allocator or pool that allocated it, following the API's rules. One must not arbitrarily use a different release operation merely because the address values look similar.

Common errors:

- Freeing an address that is not a valid start of an allocation.
- Freeing the same region multiple times.
- Using allocator A to free a region allocated by allocator B.
- Freeing a region not owned by the caller.
- Continuing to use a pointer after release.
- Failing to free a region whose lifetime has ended, causing a memory leak.

Contract example:

~~~text
region = allocator_A.allocate(size)

if region is valid:
    use region
    allocator_A.release(region)
~~~

Using the matching allocator is critical because allocators can have different metadata, pools, and block-management schemes. An allocation API may require freeing via a matching function, handle, or manager object rather than a generic free function.

### 8.1. Double Free

If the same region is freed twice, the allocator may corrupt metadata, hand the block out to multiple allocations, or detect the error and terminate the program. Specific behavior depends on the allocator.

One safeguard is updating ownership state after release and avoiding keeping multiple copies of references that could be misused. However, setting one pointer variable to null does not automatically invalidate other copies of that pointer.

### 8.2. Use-After-Free

After a memory region is freed, the allocator may reuse the same address for another object. The old pointer still holds a numeric value, but no longer represents the original object.

Accessing through the old pointer is use-after-free. The bug may manifest as wrong data, crashes, allocator structure corruption, or security vulnerabilities; it does not necessarily appear on the very first access instruction.

## 9. Allocation Results Can Fail

No practical contract guarantees that every allocation request will succeed under all conditions. Requests can fail because:

- Insufficient memory or quota limits.
- Requested size exceeds API limits or cannot be represented.
- Requested alignment cannot be satisfied.
- The pool/arena has run out of capacity.
- The system cannot allocate additional resources or mappings.
- Security policy or environment denies the request.

The API may report failure via null, status code, exception, error object, or a dedicated mechanism. The caller must check according to the contract rather than assuming a valid region is always returned.

### 9.1. Handling Failure

When allocation fails, the application can:

- Report an error and terminate the current task.
- Reduce the requested size or process in chunks.
- Reclaim caches or unnecessary resources and retry within bounds.
- Use a reserve pool if the design allows.
- Reject incoming work to avoid exhausting resources.

Retrying indefinitely rarely resolves out-of-memory conditions and can make the system worse. Clear limits, observability, and policies are necessary.

### 9.2. Computing Size Before Allocation

A common bug is computing the byte count from element count and per-element size:

~~~text
bytes = element_count * element_size
region = allocate(bytes)
~~~

If the multiplication overflows an integer, `bytes` may be smaller than the actual requirement. The program then writes more elements than the allocated region can hold.

One should check before multiplying:

~~~text
if element_count > MAX_SIZE / element_size:
    reject_request
else:
    bytes = element_count * element_size
    region = allocate(bytes)
~~~

The example assumes `element_size` is positive and `MAX_SIZE` is the representation/API limit. The case where `element_size` is 0 must be handled separately if allowed by the system.

## 10. Reallocation

Some APIs allow requesting a resize of an already allocated region. Outcomes can be:

- Keeping the same address if the current block can grow/shrink in place.
- Allocating a new region, copying old data within the guaranteed bounds, and returning the old region per contract.
- Failing and leaving the old region intact or handling per specific API rules.

One must not assume the address always stays the same after reallocation. If the API may move the region, all pointers referring to the old location must be updated.

Structurally safe pseudocode:

~~~text
new_region = allocator.resize(old_region, new_size)

if resize succeeded:
    old_region_reference = new_region
else:
    handle failure according to API contract
~~~

For some APIs, failure leaves the old region intact; for others, semantics may differ. Read the specific contract before writing release logic or updating references.

## 11. Allocators and Virtual Memory Are Two Different Layers

Allocators typically manage memory regions requested by programs at the application or runtime level. The operating system and virtual memory subsystem manage page mappings, permissions, and physical/virtual resources at a lower layer.

An allocation may be served from:

- An existing block in the heap/pool.
- An arena or large region pre-managed by the allocator.
- A new region requested from the operating system.
- A mapped region or runtime-specific mechanism.

Therefore, a small allocation request does not necessarily trigger a system call; the allocator may subdivide a larger region received earlier. Conversely, a large request may cause the allocator to ask the operating system for more space.

**Memory returned by an allocator** is a caller-level contract. **Virtual pages / page frames** are system-level management mechanisms. The two layers interact, but their sizes, boundaries, and lifetimes do not necessarily coincide.

## 12. Common Allocation Strategies

| Strategy | General Operation | Suitable When |
| --- | --- | --- |
| **General-purpose heap allocator** | Manages blocks of varying sizes and lifetimes. | General applications with diverse dynamic requests. |
| **Pool allocator** | Pre-divides regions into blocks or size classes for fast reuse. | Many objects of the same size or type. |
| **Arena / region allocator** | Allocates many objects from one large region and reclaims the whole region at milestones. | Many objects with nearly identical lifetimes. |
| **Stack-like allocator** | Allocates sequentially and reclaims in reverse order or by resetting a mark. | Work with nested, short-lived lifetimes. |
| **Fixed-size allocator** | Hands out fixed-size blocks. | Embedded systems or tasks with strict bounds. |
| **Shared-memory allocator** | Manages regions mappable by multiple processes/contexts. | Inter-process communication or shared data processing. |

No strategy is best for every workload. Selection depends on size distribution, lifetime, concurrency level, memory limits, and predictability requirements.

### 12.1. Arenas and Group Lifetimes

Arenas fit when many objects are created in the same phase and can be reclaimed together. Instead of freeing objects one by one, the application resets or frees the entire arena when the work finishes.

The advantage is reducing per-allocation overhead and simplifying reclamation. The trade-off is that objects still needed cannot outlive the arena; keeping a reference after reset leads to accessing an expired region.

### 12.2. Pools and Block Reuse

Pools can hold pre-allocated blocks for fast allocation and release. When an object is returned, the block can be reused for another object of the same type.

Reuse means an old address can quickly hold new data. This reinforces that an old pointer value does not prove the old object still exists.

## 13. Memory Fragmentation and Allocator Overhead

### 13.1. External Fragmentation

**External fragmentation** occurs when total free capacity may suffice for a request, yet is split into many small scattered gaps with no gap meeting the allocation constraints.

For example, there are three free gaps of 32, 48, and 64 bytes. The total is 144 bytes, yet a request for a contiguous 100-byte region may fail if the allocator requires a single contiguous block and cannot relocate data.

### 13.2. Internal Fragmentation

**Internal fragmentation** is capacity allocated to a block yet unused by the caller, such as due to size rounding, alignment, or metadata/padding.

If the application requests 70 bytes yet the allocator serves a 96-byte class block, the difference may be internal overhead. Actual numbers depend on the allocator.

### 13.3. Metadata and Management Overhead

Allocators must store information to track blocks, sizes, status, free lists, or pool structures. Metadata aids management but also consumes memory and can affect performance.

Consequently, process RAM usage can exceed the total payload size requested by the application. When measuring memory, one must distinguish:

- Total useful bytes of objects.
- Block capacity managed by the allocator.
- Heap/arena regions retained from the operating system.
- Resident memory currently in RAM.
- Virtual memory mapped or reserved/committed per platform model.

## 14. Concurrent Allocation and Thread Safety

An allocator may be called from multiple threads. It must protect metadata and management structures so concurrent allocations/releases do not corrupt shared state.

However, **a thread-safe allocator does not automatically make allocated data thread-safe**. Two threads can allocate safely on their own yet still race when accessing the same object afterward.

Some allocators use a shared lock; some use per-thread caches, separate arenas, or partitioning mechanisms to reduce contention. Those techniques affect performance and how memory is reused.

When multiple threads allocate concurrently:

- Determine which regions belong to which thread or are shared.
- If transferring a region to another thread, obey the allocator's release contract.
- Do not free while another thread is still accessing it.
- Use synchronization or explicit ownership to coordinate lifetimes.

## 15. API Contract: Questions to Check in Documentation

Before using an allocator or allocation API, determine:

| Question | Why It Matters |
| --- | --- |
| What are the minimum and maximum sizes? | Avoid out-of-range requests or calculation overflows. |
| What are the default and optional alignments? | Ensure addresses suit data/instructions. |
| How are failure results represented? | Avoid using invalid results. |
| Is the region zero-initialized? | Avoid reading uninitialized data or relying on false assumptions. |
| Is usable size guaranteed beyond the request? | Do not read/write past guaranteed bounds. |
| Where do lifetimes start and end? | Avoid use-after-free or leaks. |
| Who owns the region after the call returns? | Determine who must release it. |
| Which API must be used to release? | Avoid allocator mismatch and invalid free. |
| How does reallocation handle failure? | Preserve references and the old region properly. |
| Is it thread-safe? | Understand the allocator's protection scope. |
| Can it be shared across processes? | Distinguish private heaps from shared memory. |

One should not infer undocumented guarantees. For example, a thread-safe allocator does not necessarily guarantee a pointer can be freed from any process or pool.

## 16. End-to-End Example: Allocating a Buffer to Receive Data

Suppose a network component needs a buffer to receive up to 4,096 bytes:

~~~text
MAX_PACKET_SIZE = 4096
alignment = required_alignment_for_io

buffer = allocator.allocate(
    size = MAX_PACKET_SIZE,
    alignment = alignment
)

if allocation_failed(buffer):
    report_resource_error()
    return FAILURE

bytes_received = receive_into(buffer, MAX_PACKET_SIZE)

if bytes_received < 0:
    allocator.release(buffer)
    return IO_ERROR

if bytes_received > MAX_PACKET_SIZE:
    allocator.release(buffer)
    return INVALID_LENGTH

process(buffer, bytes_received)
allocator.release(buffer)
return SUCCESS
~~~

This is pseudocode. The contract must ensure:

- The buffer has at least 4,096 usable bytes.
- The address meets the alignment required by the I/O API.
- The buffer is writable by the receive operation.
- Actual received bytes do not exceed capacity.
- The buffer stays alive for the entire duration of the I/O and processing.
- The current component owns the right to free it.
- Every exit path returns the buffer to the matching allocator.

If the receive operation is asynchronous, the buffer must not be released immediately after submitting the receive request; it must remain alive until the system confirms completion or cancellation per contract.

## 17. Example: Transferring Memory Region Ownership

A buffer-creating function can transfer ownership to the caller:

~~~text
function create_message():
    region = allocator.allocate(message_size)
    if allocation_failed(region):
        return error(OUT_OF_MEMORY)

    initialize_message(region)
    return success(owned_region(region))

result = create_message()

if result is success:
    message = result.value
    send_message(message)
    release_owned_region(message)
~~~

In this model, the creator allocates and initializes; upon returning success, the caller receives ownership and is responsible for releasing it. If the creator fails after partially allocating resources, it must clean up the partial allocations itself before returning an error.

Another contract might return only a **borrowed view**: the caller may read the data for a bounded duration but must not release it. Thus interface documentation must state clearly whether ownership is transferred or only lent.

## 18. Diagnosing Allocation Contract Violations

| Symptom | Potentially Violated Contract | Investigation Direction |
| --- | --- | --- |
| Writing past buffer | Usable capacity assumed larger than requested | Cross-check requested size against all offsets/lengths. |
| Misaligned address | Alignment not requested or not satisfied | Check API alignment and data type requirements. |
| Garbage data on first read | Region was uninitialized | Determine if API zero-initializes; initialize before reading. |
| Crash after release | Lifetime ended while reference still used | Locate where pointers/handles are held and release order. |
| Allocator corruption | Double free, invalid free, or allocator mismatch | Track allocation sites, release sites, and ownership. |
| Continuous RAM growth | Expired regions not reclaimed | Check ownership, caches, pools, and error paths. |
| Failure on large sizes | Size calculation overflow or resource exhaustion | Check size multiplications/additions and API limits. |
| Bug only under multi-threading | Released while accessed or data race | Check lifetimes, synchronization, and ownership transfer. |
| Reallocation causes crash | Old address used after region moved | Update all references from the resize result. |

During investigation, log allocation ID, size, allocator/pool, allocation site, release site, and current owner if the system permits. Do not rely solely on address values because allocators can reuse the same address for multiple allocations over time.

## 19. Common Misconceptions

**"Requesting 100 bytes means the allocator holds exactly 100 bytes."** Not necessarily. An allocator may manage a larger block due to alignment, size class, or metadata; the caller may use only the range guaranteed by the API.

**"A successfully allocated region always contains zeros."** No. Only an API or option that guarantees zero-initialization allows that assumption.

**"A non-null pointer proves the memory region is usable."** No. One must verify the API result, size, lifetime, permissions, and ownership contract.

**"If the page is still mapped, the object is still alive."** No. An allocator can retain pages after the object has been released.

**"Anyone holding a pointer has the right to free it."** No. Ownership and the matching allocator determine release responsibility.

**"A thread-safe allocator makes shared data safe."** No. Allocator thread safety protects only the allocation/reclamation mechanism; application data still requires synchronization.

**"If allocation fails, retrying continuously will work."** No. Retry limits, out-of-resource handling, and avoiding further overload are required.

**"Reallocation always keeps the same address."** No. The region may move to a different address; all references must be updated per the API contract.

## 20. Self-Check Questions

**Scenario 1.** A program requests 80 bytes and the allocator internally keeps a 96-byte block. May the caller write 90 bytes?

No, unless the API explicitly states that 96 bytes are usable. If the contract guarantees only 80 bytes, the caller must restrict accesses to within 80 bytes.

**Scenario 2.** An allocation API returns an uninitialized memory region. Can it be read immediately to inspect old values?

No. The content is not guaranteed; data must be written/initialized before reading per contract.

**Scenario 3.** Function A allocates a buffer, passes the pointer to an asynchronous task, and frees it immediately. Where is the bug?

The buffer's lifetime is shorter than the time the task may use it. Ownership must be transferred, the region kept alive until task completion, or an appropriate lifetime mechanism used.

**Scenario 4.** Two different allocators both return valid addresses. Can the first allocator be used to free a region allocated by the second?

No, unless their contracts explicitly specify compatibility. Normally one must release via the exact allocator/pool that allocated it.

**Scenario 5.** A byte-count calculation overflows, causing the allocator to receive a smaller size than intended. Why can this lead to an out-of-bounds write?

Because the application may still write according to the original element count, while the actual region only holds the overflowed size. Overflow must be checked before size multiplication/addition.

## Summary

The allocation contract defines **what memory region is returned and what the caller is allowed to do with it**. Core terms include usable capacity, starting address, alignment, initialization state, access permissions, lifetime, ownership, and release method. Allocations can fail; reallocations can change addresses; allocators can keep blocks larger than requested or reuse regions after an old object's lifetime ends.

To use memory properly, the caller must rely on API-documented guarantees, check sizes and overflows, initialize before reading, keep regions alive throughout usage, and free via the right mechanism when ownership permits. **A returned address is not an unconditional guarantee that every operation on that region is valid**; validity always depends on bounds, permissions, lifetime, and the specific allocation contract.
