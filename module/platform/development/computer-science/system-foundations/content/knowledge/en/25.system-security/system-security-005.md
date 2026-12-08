# Memory Safety: Buffer Overflow, Use-After-Free, and Out-of-Bounds Access

## 1. What Is Memory Safety?

Programs operate on strings, arrays, structures, network buffers, and dynamically allocated objects. Each memory region has a size, a lifetime, and access rules. **Memory safety** ensures that a program accesses only valid memory, within proper bounds, at the right time, and consistent with the data type.

An incorrect read or write can corrupt other data, crash the process, leak information, or create conditions for an attacker to influence execution flow. These bugs are especially dangerous in C/C++ because the languages permit low-level pointer manipulation and many memory access bugs lead to undefined behavior.

Three central bug classes:

- **Buffer overflow:** writing beyond the capacity of a buffer; reading beyond bounds is more specifically called a buffer over-read.
- **Use-after-free (UAF):** continuing to use a pointer to a memory region after that region has been freed or the object's lifetime has ended.
- **Out-of-bounds (OOB) access:** reading or writing at a location outside the valid range of an array, buffer, or object.

These bug classes can interact. Overflowing the multiplication of element count by element size can cause a program to allocate too small a buffer; a subsequent copy then causes a buffer overflow. Similarly, one thread freeing an object while another thread is using it can create a UAF.

This lesson places these bugs in the context of computer systems: stack/heap layout, pointers and object lifetimes, C/C++ rules, compiler and OS protections, and detection and prevention in the development workflow.

## 2. Memory Regions, Objects, and Lifetimes

### 2.1. A Valid Address Is Not Just a Number

A pointer stores an address, yet the fact that an address is accessible at the hardware level does not mean the program is permitted to use it. For an operation to be valid, we must consider:

- The memory region has been allocated or mapped and still exists.
- The address lies within the bounds of the allowed object.
- The operation size does not cross boundaries.
- Access type, alignment, and aliasing rules are satisfied.
- The object has been initialized as required.
- No concurrent operation modifies or frees the region out of sync.

A pointer can still hold an old address after `free()`. The numeric value of the pointer might not change, yet the object it once pointed to has ended its lifetime. Dereferencing that pointer is invalid.

### 2.2. Stack, Heap, and Static Data Regions

A process address space typically includes these logical regions:

| Region | Common Purpose | Typical Lifetime |
|---|---|---|
| Text/code | Program instructions and libraries | Duration of process or mapping |
| Data/BSS | Global and static variables | From program load until termination |
| Stack | Local variables, parameters, return addresses, and call frames | Lifetime of function call / thread |
| Heap | Dynamically allocated objects | From allocation until deallocation |
| Memory mapping | Mapped files, shared memory, libraries | Lifetime of mapping and backing object |

Stack and heap are common organizations, not a mandatory identical layout across all architectures. Compilers can optimize variables into registers; runtimes can use custom allocators; operating systems manage mappings by pages.

### 2.3. Lifetime and Dangling Pointers

A **dangling pointer** is a pointer that still holds an address while its target object is no longer valid. Common situations:

- A pointer pointing to heap memory that has been `free()`'d or `delete`'d.
- Returning the address of a local variable from a function that has ended.
- Holding a pointer to a vector/container element after the container reallocates.
- Holding a pointer to a buffer that has been replaced or unmapped.
- One thread freeing an object while another thread still uses it.

Setting a pointer to `NULL` or `nullptr` after freeing can prevent reusing that specific pointer variable, but it does not fix other aliased copies. A better prevention is clearly defining object ownership and lifetime.

### 2.4. Array Access Rules in C

An array of `n` elements has valid indices from `0` to `n - 1`. A pointer may be computed to the one-past-the-end position for certain comparisons or loops, but that position must not be dereferenced.

~~~c
int values[4] = {10, 20, 30, 40};

int first = values[0];   /* valid */
int last = values[3];    /* valid */

/* values[4] is outside the array: must not be read or written. */
~~~

In C, forming or using a pointer outside the allowed bounds of the same array object is also restricted by pointer arithmetic rules. One must not rely on that address accidentally lying inside a readable RAM page.

## 3. Buffer Overflow

### 3.1. Bug Mechanism

A buffer overflow occurs when a program writes more bytes than the capacity allocated for a buffer. Excess bytes can overwrite adjacent memory such as other variables, allocator metadata, or control data. Which locations are affected depends on layout, compiler, allocator, architecture, and runtime execution.

Example:

~~~c
#include <string.h>

void copy_name(const char *input) {
    char name[8];
    strcpy(name, input); /* dangerous if input is longer than 7 bytes */
}
~~~

The `name` array holds at most 8 bytes, including the NUL byte if storing a C string. If the input has 8 or more characters, `strcpy()` must also write the string terminator byte outside the array. This is a buffer write overflow.

### 3.2. Stack-Based Buffer Overflow

If a buffer resides in a stack frame, writing past it can corrupt other local variables or control data stored on the stack. On some configurations, affected control data may include the return address or control-flow metadata.

One should not assume every stack frame has the same layout. Compilers can reorder variables, add padding, eliminate variables, or place them in registers. Stack protectors and other protections also alter layout. The core point is that writing past an object is a bug regardless of what data sits next to it.

### 3.3. Heap-Based Buffer Overflow

Heap buffers are typically allocated with `malloc()`, `calloc()`, `realloc()`, or `new`. Writing past them can corrupt other allocated objects, allocator metadata, or data the program will use later.

A heap overflow does not necessarily crash the program immediately. Corrupted data may only be consumed at a later time, making the bug hard to reproduce. If the affected object is a pointer, length, or permission state, consequences can be severe.

### 3.4. Buffer Over-Read

Reading past a buffer does not overwrite data, yet it can disclose contents outside the intended data region. For example, a program sends `sizeof(buffer)` bytes over the network while only the first `length` bytes were initialized. The remainder may contain stale data in memory.

Over-read bugs can expose sensitive data, such as data from a previous request, internal structures, or uninitialized contents. When sending a buffer, transmit the exact valid byte count, not merely the maximum allocated capacity.

### 3.5. Remediation: Checking Length Before Copying

A safer approach is using explicit lengths and rejecting oversized input:

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

bool copy_name(char *destination,
               size_t destination_size,
               const char *source,
               size_t source_length) {
    if (destination == NULL || source == NULL ||
        destination_size == 0) {
        return false;
    }

    /* Need space for source_length bytes plus the NUL byte. */
    if (source_length >= destination_size) {
        return false;
    }

    memcpy(destination, source, source_length);
    destination[source_length] = '\0';
    return true;
}
~~~

This function assumes `source` points to at least `source_length` valid bytes and the two regions do not overlap. If overlap is possible, use `memmove()` or redesign the API. In real code, agree consistently on whether length is measured in bytes or characters; for UTF-8, byte count and character count differ.

### 3.6. Why Are Certain String Functions Error-Prone?

- `gets()` takes no buffer size limit and has been removed from modern C standards.
- `strcpy()` does not check destination capacity.
- `strcat()` requires the destination to have room for the current string, the appended string, and the NUL byte.
- `sprintf()` does not limit bytes written; `snprintf()` takes a size parameter, yet the return value must still be checked to see if output was truncated.
- `strncpy()` does not always append NUL if the source is as long as or longer than the limit; the function name does not guarantee it always produces a valid C string.

No single function automatically replaces defining sizes, length units, and data contracts. Results and string termination rules must be checked along every path.

## 4. Out-of-Bounds (OOB) Access

### 4.1. OOB Read and OOB Write

An **out-of-bounds read** reads data outside an object; an **out-of-bounds write** writes data outside an object. A buffer overflow is typically a form of OOB write, though OOB also includes invalid indices, bad pointer arithmetic, and bad slice accesses.

Example of an off-by-one bug:

~~~c
#include <stddef.h>

void initialize(int *items, size_t count) {
    for (size_t i = 0; i <= count; ++i) {
        items[i] = 0; /* loop touches items[count] */
    }
}
~~~

The correct condition is `i < count`. When `i == count`, the index is already one-past-the-end.

### 4.2. Negative Indices and Type Conversions

If an index has a signed type, negative values can also cause OOB access. Converting a negative number to an unsigned type can turn it into a very large number under the target type's modulo rules.

~~~c
#include <stddef.h>

int index = -1;
size_t position = (size_t)index;

/* position may be a very large unsigned number; do not use to index an array. */
~~~

Check sign before converting types and check bounds before accessing. Length fields received from the network or files must not be trusted simply because they were cast to `size_t`.

### 4.3. OOB in Slices and Pointer Arithmetic

For a data region with a base and length, access checks must ensure the offset lies within the region and the operation size does not exceed the remaining space.

~~~c
#include <stdbool.h>
#include <stddef.h>

bool range_is_valid(size_t total,
                    size_t offset,
                    size_t length) {
    return offset <= total && length <= total - offset;
}
~~~

Checking `offset <= total` first and then computing `total - offset` avoids unsigned subtraction wraparound. Checking only `offset + length <= total` can allow the addition to overflow before comparison.

After checking, the program must still ensure the memory region is not concurrently freed, resized, or replaced before use. Bounds checking alone does not solve lifetime or race condition bugs.

### 4.4. Reading Across Object Boundaries

An address may lie within mapped memory yet still cross outside the logical object the program is permitted to access. For example, a 16-byte buffer sits inside a 4 KiB memory page; reading the 17th byte might not trigger a page fault, yet it still overruns the buffer.

Thus, page-level MMU checks do not replace object-level bounds checks. Many OOB bugs do not crash the process immediately because the address remains inside a mapped page.

## 5. Use-After-Free (UAF)

### 5.1. Bug Mechanism

Use-after-free occurs when a program continues to read or write through a pointer after the memory region has been freed:

~~~c
#include <stdlib.h>
#include <stdio.h>

int main(void) {
    int *value = malloc(sizeof *value);
    if (value == NULL) {
        return 1;
    }

    *value = 42;
    free(value);

    printf("%d\n", *value); /* use-after-free */
    return 0;
}
~~~

After `free(value)`, the program no longer has the right to use the old object. The allocator may reuse that memory for another allocation, write metadata into it, or leave the old bytes intact for a while. There is no guarantee that the value read will be 42 or any particular value.

### 5.2. Why Is UAF Dangerous?

UAF can lead to:

- Crashes when accessing reclaimed or protected memory.
- Reading data newly allocated to another object.
- Overwriting another object's data if the allocator reuses the region.
- Bypassing permission or state checks because the old pointer points to a new object.
- Undefined behavior, causing the compiler to optimize under the assumption that the program has no lifetime bugs.

In some situations, an attacker can influence memory reuse and increase control over the accessed data. This is why UAF is often classified among severe security bugs.

### 5.3. Aliasing: Setting One Pointer to NULL Is Not Enough

~~~c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int *first = malloc(sizeof *first);
    if (first == NULL) return 1;
    int *alias = first;

    free(first);
    first = NULL;

    /* alias is still a dangling pointer. */
    printf("%d\n", *alias); /* use-after-free */
    return 0;
}
~~~

Both `first` and `alias` hold the same address. Assigning `first = NULL` does not change `alias`. Therefore, ownership and borrowing rules must be managed rather than relying merely on clearing one pointer variable.

### 5.4. Returning the Address of a Local Variable

~~~c
int *make_value(void) {
    int local = 10;
    return &local; /* wrong: local's lifetime ends when the function returns */
}
~~~

When the function returns, `local` ceases to exist. The returned pointer is a dangling pointer. If a value needs to be returned, return by value; if longer-lived memory is needed, use memory with an appropriate lifetime and clearly define the owner.

### 5.5. Preventing UAF

- Define a single owner responsible for freeing each object.
- Explicitly define when references may no longer be used.
- Avoid storing pointers longer than the object's lifetime.
- Use RAII and smart pointers in C++ where suitable.
- In C, use clear ownership APIs and ownership-transfer conventions.
- With multiple threads, synchronize access and deallocation.
- Do not retain pointers/references to container elements across operations that can reallocate or erase.
- Test error, cancellation, and shutdown paths, not only happy paths.

Setting a pointer to `NULL` after `free()` is a useful secondary measure for the owning variable, though it does not replace managing aliases and lifetimes.

## 6. Related Lifetime Bugs: Double Free, Invalid Free, and Use-After-Return

### 6.1. Double Free

Double free occurs when the same memory region is freed more than once:

~~~c
#include <stdlib.h>

int main(void) {
    int *p = malloc(sizeof *p);
    if (p != NULL) {
        free(p);
        free(p); /* double free */
    }
    return 0;
}
~~~

Double free can corrupt allocator state or abort the program. A pointer should be freed exactly once according to the ownership contract. When ownership transfers to another function, the caller must not also free it if the contract transferred ownership.

### 6.2. Invalid Free

`free()` may only be called with a pointer returned by the corresponding allocator and not yet freed, or `NULL`. Never pass a pointer to a stack variable, a pointer into the middle of an allocation, an already-freed pointer, or a pointer from an incompatible allocator.

~~~c
#include <stdlib.h>

int main(void) {
    int values[4];
    free(values); /* invalid free: values did not come from malloc/calloc/realloc */
    return 0;
}
~~~

### 6.3. Use-After-Return

Use-after-return occurs when a pointer or reference is retained after the stack frame containing the object has ended. It shares the same lifetime root cause as UAF, even though the memory was originally on the stack rather than the heap.

Some sanitizers can detect a subset of these cases, though detection depends on compiler and runtime configuration. The prevention rule remains never letting a reference outlive the object's lifetime.

## 7. Integer Overflow Can Lead to Memory Bugs

### 7.1. Allocating an Undersized Buffer

Suppose a program needs to allocate `count` elements, each `element_size` bytes:

\[
allocation\_size = count \times element\_size
\]

If unsigned multiplication overflows, the result can be smaller than required. A subsequent loop writing all `count` elements will overrun the allocated region.

Pattern for checking before multiplication:

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

void *allocate_array(size_t count, size_t element_size) {
    if (element_size != 0 && count > SIZE_MAX / element_size) {
        return NULL;
    }

    size_t bytes = count * element_size;
    return malloc(bytes);
}
~~~

This check prevents multiplication from exceeding `SIZE_MAX`. Applications still need business limits, handling for `malloc()` failure, and checks on extra size additions such as headers or terminators.

### 7.2. Checking After Computation May Be Too Late

The following pattern is unsafe:

~~~c
#include <stddef.h>

size_t count = 100;
size_t element_size = 16;
size_t bytes = count * element_size;
if (bytes / element_size != count) {
    /* overflow detected - but division may be insufficient to handle every case */
}
~~~

Aside from `element_size == 0`, the multiplication already occurred modulo type width before the check. The right approach is checking bounds before multiplication, or using appropriate checked-arithmetic APIs.

### 7.3. Adding Offset and Length

When parsing packets or files, the expression `offset + length` can overflow. Checking `offset <= total` and `length <= total - offset` is safer because it avoids addition prior to validation.

Integer overflow is therefore often a link leading to OOB, rather than a completely separate memory-access bug class in every case.

## 8. Memory Bugs in Multithreaded Environments

### 8.1. Race Between Access and Deallocation

One thread may fetch a pointer from a shared structure while another thread concurrently frees the object. Without lifetime synchronization, the first thread may dereference the pointer after the region has been reclaimed.

Conceptual example:

    Thread A                         Thread B
       |                                |
       | read pointer P                 |
       |                                | free(P)
       | read P->field                  |
       |                                |

Each individual read/write looking valid does not guarantee the entire sequence is safe. Locks, reference counting, hazard pointers, epoch-based reclamation, or a suitable lifetime mechanism are required.

### 8.2. Data Races and Memory Safety

A data race in C/C++ occurs when threads access the same memory location concurrently, at least one access is a write, and there is no proper synchronization under the memory model. A data race can be undefined behavior and corrupt shared state.

Not every data race directly produces an OOB or UAF, yet a race can corrupt pointers, lengths, ownership states, or deallocation order. Synchronization is thus an essential part of memory safety.

### 8.3. Reallocation and Invalidated Pointers

Dynamic containers like vectors can move their backing storage when increasing capacity. Pointers, references, or iterators to old elements can become invalid after reallocation.

In C, `realloc()` may return a new address and free the old allocation if moving succeeds. Do not keep using the old pointer after `realloc()` succeeds; store the result in a temporary variable so the original pointer is not lost if allocation fails.

~~~c
#include <stdlib.h>

void *memory = malloc(16);
size_t new_size = 32;
void *new_memory = realloc(memory, new_size);
if (new_memory == NULL) {
    /* old memory is still valid; handle error */
} else {
    memory = new_memory;
    /* pointers into the old allocation must be recomputed */
}
free(memory);
~~~

This is why storing pointers in another structure or sharing pointers across threads requires explicit invalidation rules.

## 9. Prevention at the Design and Language Levels

### 9.1. Bounds Checking

Check indices, offsets, and lengths before accessing. Pass buffers along with their sizes rather than passing bare pointers.

An API such as:

~~~c
bool parse_packet(const unsigned char *data, size_t length);
~~~

allows the parser to check whether enough bytes remain before reading the next field. If it receives only `data` without `length`, the function cannot reliably know buffer boundaries on its own.

### 9.2. Clear Ownership and Lifetime

Every allocation needs clear rules:

- Who creates it?
- Who owns it?
- When is ownership transferred?
- Who may borrow references?
- For how long?
- Who frees it?
- What happens if an operation fails or is canceled?

In C++, RAII ties resource lifetimes to object lifetimes. `std::unique_ptr` expresses sole ownership; `std::shared_ptr` uses reference counting for shared ownership; `std::weak_ptr` creates non-owning references to break certain cycles. However, `shared_ptr` does not automatically protect object data from data races and does not make arbitrary raw-pointer aliases safe.

### 9.3. Length-Carrying Slices and Spans

Types carrying both a pointer and a length, such as `std::span` in C++ or slices in Rust, help APIs express data bounds. They reduce passing bare pointers without sizes.

However, `std::span` does not own memory and does not extend buffer lifetime. If the backing memory is freed or reallocated, the span becomes invalid too. In Rust, the borrow checker verifies many lifetime and aliasing rules at compile time in safe code; `unsafe` can still violate those rules.

### 9.4. Choosing Appropriate Languages and APIs

Languages with automatic memory management or lifetime checking can eliminate entire classes of bugs in ordinary code:

- Java, C#, and managed runtimes typically check array bounds and manage object lifetimes via garbage collection.
- Safe Rust uses ownership/borrowing to prevent many cases of dangling references and unsafe aliasing.
- C/C++ allow low-level control and close hardware interaction, placing high responsibility on programmers for bounds, ownership, and lifetimes.

No language eliminates all security bugs on its own. Managed runtimes still suffer logic flaws, resource exhaustion, native extensions, and unsafe FFI. Rust can still have bugs in `unsafe`, access control logic, or data protocols.

## 10. Compiler, Runtime, and Operating System Mitigations

Defensive measures are typically layered. They make exploitation harder or detect bugs early, yet do not replace fixing the root bug.

| Mechanism | Goal | Limitations |
|---|---|---|
| Stack canary / stack protector | Detect certain stack overwrites before function return | Does not detect all heap overflows or OOB |
| ASLR | Randomize memory region locations | Does not fix bugs; effectiveness depends on entropy and address leaks |
| PIE | Allow executables to load at varying addresses, supporting ASLR | Not a bounds check |
| NX / DEP | Prevent code execution from non-executable data pages | Does not prevent bad writes or code-reuse attacks |
| RELRO | Protect certain dynamic-linking data areas from writes after relocation | Does not prevent all memory safety bugs |
| Control-Flow Integrity (CFI) | Restrict certain invalid control transfers | Coverage depends on CFI flavor and instrumented code |
| Shadow stack | Protect return addresses from certain overwrites | Does not protect all pointers and data |
| Guard pages | Place inaccessible regions beside certain allocations/stacks | Does not catch small OOB within a valid page |
| Memory tagging | Tag pointers/memory regions to detect certain invalid accesses | Capability and coverage depend on hardware/runtime |

### 10.1. Stack Canaries

Compilers can insert a canary value between stack buffers and certain control data. When the function is about to return, the program checks whether the canary was altered. If overwritten, the runtime can abort the process.

Canaries mainly detect certain stack overwrites. They do not guarantee every local variable is protected, do not prevent OOB reads, and do not solve use-after-free.

### 10.2. ASLR and PIE

ASLR randomizes the locations of regions such as stack, heap, libraries, and mappings. PIE allows the main executable to be loaded at varying positions. They make addresses harder to guess, though if the program leaks addresses or has low entropy, the benefit drops.

### 10.3. NX/DEP and CFI

NX/DEP marks certain memory pages non-executable, helping prevent executing code directly from data buffers. CFI constrains certain control-flow transfer edges to reduce arbitrary jump targets. Both are exploit mitigations, not bounds-checking mechanisms.

### 10.4. Memory Tagging

Some architectures support tagging pointers or memory granules. On access, the pointer tag is matched against the memory region tag. A tag mismatch can raise a fault to detect use-after-free or OOB within the mechanism's coverage.

Memory tagging often has probabilistic behavior or granularity limits; it should not be treated as absolute proof that every access is valid.

## 11. Detecting Bugs During Development

### 11.1. AddressSanitizer (ASan)

AddressSanitizer instruments code to detect many bugs such as heap/stack/global out-of-bounds, use-after-free, and some use-after-return cases. Upon detection, the runtime typically aborts and reports the invalid access location with a stack trace.

Example build with Clang or GCC on a supported platform:

~~~sh
clang -g -O1 -fsanitize=address -fno-omit-frame-pointer app.c -o app_asan
~~~

ASan incurs memory and runtime overhead, so it is usually used in testing and staging environments. It detects bugs only along executed paths and within instrumented scope.

### 11.2. UndefinedBehaviorSanitizer (UBSan)

UBSan detects certain undefined behaviors such as signed integer overflow, some misalignment cases, invalid shifts, and other errors depending on configuration.

~~~sh
clang -g -O1 -fsanitize=undefined app.c -o app_ubsan
~~~

UBSan is not a detector for every OOB. ASan and UBSan can be combined for broader coverage, yet testing and review remain necessary.

### 11.3. MemorySanitizer and ThreadSanitizer

- **MemorySanitizer (MSan):** detects use of uninitialized values in supported instrumented builds and runtimes.
- **ThreadSanitizer (TSan):** detects many data races between threads.

TSan is not a general UAF checker, yet helps when investigating races that can lead to lifetime bugs. MSan requires an appropriate build environment and generally requires dependencies to be consistently instrumented.

### 11.4. Valgrind Memcheck

Memcheck tracks memory accesses and initialization state at runtime on supported platforms. It can detect invalid reads/writes, use-after-free, double free, and certain leaks. Runtime cost is typically high, yet useful when corresponding sanitizers cannot be used.

### 11.5. Static Analysis and Code Review

Static analyzers can find risky paths such as unchecked copies, dereference after free, integer overflow before allocation, or exit paths dropping ownership.

Code review should focus on:

- Buffer origin and size.
- Length units: bytes, elements, or characters.
- Pointer/reference lifetime and ownership.
- Error, timeout, cancellation, and shutdown branches.
- Reallocation or resize operations.
- Synchronization between access and deallocation.
- Signed/unsigned conversions and size arithmetic.

## 12. Fuzzing and Boundary Testing

### 12.1. Fuzz Testing

Fuzzing feeds diverse inputs into a parser or API to uncover crashes, sanitizer reports, timeouts, or anomalous outputs. Coverage-guided fuzzers use coverage feedback to generate new inputs that explore deeper program branches.

Consider a parser receiving packets with a header and payload. A fuzzer should generate:

- Headers shorter than minimum size.
- Lengths larger than the actual buffer.
- Zero length and maximum values.
- Repeated, duplicate, or out-of-order fields.
- Payloads truncated mid-field.
- Malformed encodings.
- Many elements whose total size exceeds limits.

When run alongside ASan/UBSan, fuzzing can uncover many OOB and integer overflow paths missed by ordinary tests.

### 12.2. Boundary Testing

For a buffer with capacity N, test values such as:

- 0 bytes.
- 1 byte.
- N - 1 bytes.
- N bytes.
- N + 1 bytes.
- Maximum size permitted by the protocol.
- Sizes exceeding the limit.

For indices, test 0, N - 1, N, and negative values if the type allows. For lifetimes, test single deallocation, surviving aliases, allocation failures, and concurrent shutdown.

### 12.3. Reproducibility and Triage

When a sanitizer or fuzzer finds a bug:

1. Save the failing input and build configuration.
2. Record the stack trace, sanitizer report, and binary version.
3. Minimize the input if possible.
4. Identify the accessed object, its valid range, and when its lifetime ended.
5. Fix the root cause rather than adding a condition that merely masks the symptom.
6. Add a regression test to ensure the bug does not reappear.

Do not ignore a sanitizer report merely because the bug did not manifest in production. Undefined behavior can vary by compiler, optimization level, allocator, and environment.

## 13. Secure Design Process for Buffers and Objects

A practical workflow when handling external data:

1. **Receive data with explicit length:** do not assume strings are NUL-terminated or packets are complete.
2. **Check limits:** verify length, element count, and maximum size before allocating.
3. **Check arithmetic:** avoid overflow in `count * size`, `offset + length`, and header additions.
4. **Allocate with error checking:** handle allocator failures; never use an unallocated buffer.
5. **Parse within bounds:** before reading each field, verify sufficient bytes remain.
6. **Define ownership:** state clearly who owns the buffer and who merely borrows references.
7. **Synchronize lifetimes:** do not free or reallocate while another thread still accesses it.
8. **Free exactly once:** clean up along both success and error paths.
9. **Instrument and test:** run sanitizers, static analysis, fuzzing, and boundary tests.
10. **Enable deployment mitigations:** use appropriate compiler flags and OS hardening.

A safe parser must treat input data as untrusted even when it arrives from an internal process. A bug in one process can corrupt shared memory or messages trusted by another process.

## 14. Comprehensive Example: Parsing a Packet with a Length Field

Suppose a packet has a 4-byte header containing an unsigned 32-bit payload length, followed by the payload. The parser takes a pointer and the packet size:

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

bool parse_packet(const uint8_t *packet,
                  size_t packet_size,
                  const uint8_t **payload,
                  size_t *payload_size) {
    const size_t header_size = 4;

    if (packet == NULL || payload == NULL || payload_size == NULL) {
        return false;
    }

    if (packet_size < header_size) {
        return false;
    }

    uint32_t wire_length =
        ((uint32_t)packet[0] << 24) |
        ((uint32_t)packet[1] << 16) |
        ((uint32_t)packet[2] << 8)  |
        (uint32_t)packet[3];

    size_t length = (size_t)wire_length;

    if (length > packet_size - header_size) {
        return false;
    }

    *payload = packet + header_size;
    *payload_size = length;
    return true;
}
~~~

This example checks that the header is long enough before reading 4 bytes and compares the payload length against the remaining bytes. It assumes `packet` resides in valid memory of at least `packet_size` bytes and the protocol uses big-endian for the length field. Production code also needs policy limits on payload size, type/version validation, and post-parse handling that does not outlive the packet.

If the parser allocates a copy of the payload, check the size before allocating. If it returns only a pointer into the original packet, the caller must ensure the packet remains alive throughout payload usage.

## 15. Common Misconceptions

**"If an address is in RAM, it is safe to access."** No. The address may lie in a mapped page yet outside the object, or the object's lifetime may have ended.

**"Appending NUL at the end makes it safe."** No. Space for the NUL byte must be guaranteed before writing; if the buffer is already full, appending NUL can itself overflow.

**"Setting a pointer to NULL after free eliminates UAF."** Only that pointer variable is updated. Other aliases can still dangle.

**"Every OOB bug causes a crash."** No. The address may still lie within a valid page; the program can read wrong data or silently corrupt state.

**"Stack canaries prevent all buffer overflows."** Canaries detect only certain stack overwrites at the check point. They do not protect all buffers or the heap.

**"ASLR and NX fix memory safety bugs."** These are exploit mitigations; the code remains buggy and can still crash, leak data, or be exploited via other techniques.

**"Smart pointers automatically prevent all use-after-free."** Smart pointers help manage ownership, yet raw pointer/reference aliases, data races, and external memory lifetimes must still be controlled.

**"Checking length once is enough."** Memory can be reallocated, unmapped, or freed after the check. Lifetime must remain stable throughout usage.

## 16. Connecting to Computer System Foundations

Memory safety connects directly to foundational layers:

- **Data representation:** integer widths, signedness, and integer overflow can corrupt buffer sizes or offsets.
- **CPU and ISA:** load/store, pointer arithmetic, alignment, and page permissions shape how bugs manifest.
- **Compiler:** optimizations rely on language rules; undefined behavior can make programs behave unexpectedly.
- **Virtual memory:** page tables, guard pages, stack/heap mappings, and ASLR affect accessibility and exploit mitigation.
- **Operating system:** allocators, memory protection, process isolation, and signals/exceptions handle certain access faults.
- **Concurrency:** race conditions between access, reallocation, and deallocation can create UAF or inconsistent data.
- **Networking and I/O:** parsers handling untrusted data must validate length, framing, and limits before reading/writing.
- **System security:** canaries, NX, CFI, sanitizers, fuzzing, and hardening provide multiple layers of detection or mitigation.

When investigating a memory bug, identify which object was accessed, its valid size and lifetime, which operation exceeded bounds or ended lifetime, and trace back to the input data and arithmetic that produced the invalid state. Fix the root cause, re-test with sanitizers and fuzzing, and maintain hardening layers to reduce impact if similar bugs arise.
