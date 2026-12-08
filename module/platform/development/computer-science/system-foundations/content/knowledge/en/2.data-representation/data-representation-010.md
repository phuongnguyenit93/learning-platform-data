# Addresses, Pointers, Alignment, and Padding in Data Layout

When a program reads or writes a variable, the CPU must know where the data resides in the address space and how to interpret the bytes at that location. The C language expresses references to objects via pointers; the compiler and ABI govern how data types are laid out, aligned, and padded in memory. These rules directly affect correctness, performance, binary compatibility, and memory safety.

Addresses, pointers, alignment, and padding are related but not synonymous. An address is a location within an address space; a pointer is a value used to reference an object or function under language rules; alignment is the requirement on where an object may begin; padding consists of filler bytes inserted into a layout to satisfy alignment or size requirements. Understanding each concept prevents invalid memory accesses, misread data, and false assumptions about struct sizes.

## 1. Memory Addresses and Process Address Space

A memory address identifies a location within an address space. On modern operating systems, ordinary programs work with **virtual addresses**. The CPU uses a memory management unit (MMU) and page tables configured by the OS to translate virtual addresses into physical addresses or an intermediate platform-managed address form.

Each process normally has its own virtual address space. Consequently, two processes may observe the exact same numeric virtual address, such as `0x7ff...`, while that address maps to completely different physical RAM frames. This mechanism isolates processes and allows flexible memory management by the OS.

```text
Process A                            Process B
Virtual address 0x400000             Virtual address 0x400000
       |                                    |
       v                                    v
Page table of A                      Page table of B
       |                                    |
       v                                    v
Physical RAM frame X                 Physical RAM frame Y
```

The OS can map multiple virtual addresses to the same physical region when memory needs to be shared, such as shared libraries or shared memory. Conversely, the same virtual address in two processes does not mean the two processes are accessing the same data.

Several components involved in address translation:

- **Page table:** describes how virtual pages map to physical page frames along with access permissions such as read, write, and execute.
- **TLB (Translation Lookaside Buffer):** an on-CPU cache storing recent address translations to reduce page-table lookups.
- **Page fault:** occurs when an access requires handling a mapping or page permission; the OS may load a page from secondary storage, allocate a new frame, or signal an error if the access is invalid.
- **ASLR:** randomizes certain memory region locations to make address prediction harder in attacks.

The virtual addresses a program observes are not physical RAM addresses. A pointer in a normal application cannot be treated as a raw RAM cell index to pass directly to a hardware device. DMA devices may use physical addresses or I/O virtual addresses (IOVA) via an IOMMU; that is a separate mechanism managed by the OS and drivers.

## 2. Pointers in C

A pointer is an object holding a value that references another object or a function. The pointer type tells the compiler the type of data being referenced, enabling it to read, write, and perform pointer arithmetic properly.

```c
#include <stdio.h>

int main(void) {
    int temperature = 27;
    int *p = &temperature;

    printf("Value: %d\n", temperature);
    printf("Via pointer: %d\n", *p);

    *p = 30;  // Write to the temperature object
    printf("After write: %d\n", temperature);
    return 0;
}
```

In this example:

- `&temperature` takes the address of variable `temperature`.
- `p` stores a pointer value of type `int *`.
- `*p` dereferences the pointer, accessing the `int` object referenced by `p`.
- The assignment `*p = 30` modifies the `temperature` variable itself.

### 2.1. Pointer Types and Sizes

The type `int *` indicates a pointer referencing an `int`; `char *` references a `char`; `struct Node *` references a `struct Node` object. The size of the pointer itself is determined by the ABI and platform, not by the size of the pointed-to object.

On many common 64-bit systems, object pointers are 8 bytes; on many common 32-bit systems, they are 4 bytes. These are common examples, not guarantees of the C language. Data models such as LP64 and LLP64 also differ in the sizes of `long` and pointers.

`void *` is the generic object pointer type in C. It can hold the address of many object types and convert back and forth with object pointers under C rules. You cannot dereference `void *` directly because the type provides no size or data interpretation. C also does not guarantee that all pointer kinds, such as function pointers and object pointers, share the same representation or size.

A null pointer references no object. In C11, use the `NULL` macro to represent a null pointer value; `nullptr` is a C++ keyword and is not part of C11:

```c
#include <stddef.h>
#include <stdio.h>

int main(void) {
    int *p = NULL;
    if (p != NULL) {
        printf("%d\n", *p);
    }
    return 0;
}
```

Never dereference a null pointer. An uninitialized pointer also has no valid value for use. A dangling pointer is a pointer still holding the address of an object whose lifetime has ended or whose memory has been freed.

### 2.2. Pointers and Arrays

An array name usually decays into a pointer to its first element in expressions, yet arrays and pointers remain two distinct kinds of objects.

```c
#include <stdio.h>

int main(void) {
    int values[] = { 10, 20, 30, 40 };
    int *p = values;

    printf("%d\n", p[2]);       // 30
    printf("%d\n", *(p + 1));   // 20
    printf("%zu\n", sizeof(values));
    printf("%zu\n", sizeof(p));
    return 0;
}
```

Within the scope where `values` is declared, `sizeof(values)` returns the size of the entire array. `sizeof(p)` returns the size of the pointer. When an array is passed to a function as an array-typed parameter, the parameter is adjusted to a pointer type; the function does not automatically know the element count, so passing the length separately is usually required.

### 2.3. Pointer Arithmetic

For `T *p`, `p + 1` produces a pointer to the next `T` element, meaning the address advances by `sizeof(T)` bytes in standard representations. The compiler scales by type size, so `p + 1` does not always mean adding one byte.

```c
#include <stdio.h>

int main(void) {
    int values[] = { 10, 20, 30 };
    int *p = &values[0];

    printf("%d\n", *(p + 2));  // 30
    return 0;
}
```

In C, pointer addition or subtraction is only defined within the same array (or one position past the last element). A one-past-the-end pointer may be formed and compared, but must never be dereferenced. Subtracting two pointers is valid only when both point into the same array or one past its end; the result has type `ptrdiff_t`.

Never use pointer arithmetic to arbitrarily step into memory outside the same array object. Out-of-bounds access can invoke undefined behavior, even if the numeric address appears to lie within mapped RAM.

To inspect bytes within an object region, C conventionally uses `unsigned char *` to view the object's byte representation. Do not perform arithmetic on `void *` in standard C because `void` has no size; some compilers allow it only as a non-standard extension.

## 3. Data Alignment

Alignment is a requirement on the starting memory location of an object. Each type has an implementation-defined alignment requirement. For example, a platform may require `int` to start at an address divisible by 4 and `double` at an address divisible by 8. These values are common, yet must not be treated as universal constants for every CPU or ABI.

If type `T` has alignment 8, the starting address of an object of type `T` must generally be a multiple of 8. This allows the CPU and compiler to access data under conditions supported by the architecture. Some CPUs handle unaligned accesses more slowly; certain instructions or architectures may raise a fault on misaligned accesses.

In C11, `_Alignof(T)` returns the alignment requirement of type `T`. The `<stdalign.h>` header provides the convenience `alignof` macro in C11. Example:

```c
#include <stdalign.h>
#include <stdio.h>

int main(void) {
    printf("alignof(char)  = %zu\n", alignof(char));
    printf("alignof(int)   = %zu\n", alignof(int));
    printf("alignof(double)= %zu\n", alignof(double));
    return 0;
}
```

Results depend on compiler, ABI, and architecture. `char` has alignment 1 in C; alignments of other types are implementation-defined.

### 3.1. Why Is Alignment Needed?

CPUs and memory controllers typically access memory in fixed units or along certain boundaries. Proper alignment can help:

- Reduce memory accesses when data would otherwise straddle word or cache-line boundaries.
- Allow the compiler to emit load/store instructions matching architectural requirements.
- Avoid faults when an architecture or instruction does not support unaligned access.
- Satisfy ABI rules so functions pass arguments, return values, and lay out variables consistently.

Do not assume every unaligned access faults or incurs the same penalty. Exact behavior depends on CPU, instruction kind, compiler, and language rules. Even when hardware supports unaligned accesses, C programs must still respect type alignment requirements to avoid undefined behavior.

### 3.2. Alignment Requirements and Extended Alignment

Some types or objects may require alignments stricter than fundamental alignment. C11 provides `_Alignas` to specify alignment on a declaration if supported by the implementation:

```c
#include <stdalign.h>

_Alignas(64) unsigned char cache_line[64];
```

Here, the program requests the array start at a 64-byte aligned address. This can be used to align data regions to cache lines on supporting platforms, though it does not automatically guarantee better performance. Cache-line size and optimal alignment must be verified for the target platform.

`malloc()` returns memory suitably aligned for types with fundamental alignment. If extended alignment (over-aligned allocation) is needed, use platform-appropriate allocation APIs such as C11's `aligned_alloc()` or POSIX `posix_memalign()`, following matching deallocation rules. For C11 `aligned_alloc(alignment, size)`, `size` must be a multiple of `alignment`.

## 4. Padding: Filler Bytes in Memory

Padding consists of bytes not belonging to member data, placed between members or at the end of a struct. The compiler inserts padding so the next member satisfies its alignment and the total struct size matches its own alignment.

Example:

```c
struct Record {
    char kind;
    int count;
    double value;
    char active;
};
```

Assuming a common ABI aligning `char` to 1 byte, `int` to 4 bytes, and `double` to 8 bytes, a typical layout is:

```text
Offset  Component
0       kind (1 byte)
1-3     padding (3 bytes)
4-7     count (4 bytes)
8-15    value (8 bytes)
16      active (1 byte)
17-23   tail padding (7 bytes)

sizeof(struct Record) is typically 24 bytes on the assumed ABI
```

After `kind`, the compiler inserts 3 bytes so `count` starts at an offset divisible by 4. `value` starts at offset 8, matching 8-byte alignment. At the end of the struct, tail padding makes `sizeof(struct Record)` a multiple of the largest member alignment, which is 8 here. This ensures every subsequent element in an array of `struct Record` is also properly aligned.

The offsets and sizes above are common results for a specific ABI, not universal guarantees. To inspect actual layout, measure with `sizeof`, `_Alignof`, and `offsetof` using your exact compiler and build options.

## 5. Measuring Size, Alignment, and Offset in C

The `<stddef.h>` header provides `offsetof(type, member)` to obtain a member's byte offset within a struct. Combined with `sizeof` and `_Alignof`, you can inspect compiler-generated layouts.

```c
#include <stddef.h>
#include <stdio.h>

struct Record {
    char kind;
    int count;
    double value;
    char active;
};

struct RecordReordered {
    double value;
    int count;
    char kind;
    char active;
};

int main(void) {
    printf("Record: size=%zu align=%zu\n",
           sizeof(struct Record), _Alignof(struct Record));
    printf("  kind=%zu count=%zu value=%zu active=%zu\n",
           offsetof(struct Record, kind),
           offsetof(struct Record, count),
           offsetof(struct Record, value),
           offsetof(struct Record, active));

    printf("RecordReordered: size=%zu align=%zu\n",
           sizeof(struct RecordReordered),
           _Alignof(struct RecordReordered));
    printf("  value=%zu count=%zu kind=%zu active=%zu\n",
           offsetof(struct RecordReordered, value),
           offsetof(struct RecordReordered, count),
           offsetof(struct RecordReordered, kind),
           offsetof(struct RecordReordered, active));
    return 0;
}
```

On common ABIs where `int` has alignment 4 and `double` has alignment 8, `struct Record` is typically 24 bytes, while `struct RecordReordered` is typically 16 bytes. Placing members with larger alignments first can reduce padding in this example. However, do not arbitrarily reorder members if the struct is part of a public binary interface, ABI, on-disk format, or shared across software components. Layout must remain stable per the data contract.

### 5.1. Padding in Struct Arrays

For `struct Record records[10]`, elements sit contiguously. The address `&records[i + 1]` is `sizeof(struct Record)` bytes after `&records[i]`, including tail padding. Padding therefore affects total memory footprint and element spacing in caches.

If a struct is instantiated millions of times, shrinking its size from 24 to 16 bytes can save substantial memory and fit more elements per cache line. Yet reordering members can also change ABI or data compatibility. Measure performance under realistic workloads and evaluate compatibility requirements before optimizing.

## 6. Struct Layout, Unions, and ABI

### Struct Members

In C, non-bit-field members of a `struct` appear in declaration order in memory layout, though the compiler may insert padding between members and at the end. Exact offsets, alignment, and padding depend on the implementation and ABI. Two compilers or two build configurations can produce different layouts unless sharing a common ABI convention.

### Unions

Members of a `union` share storage starting at the same address. The union's size is large enough to hold its largest member, and its alignment must satisfy the member with the strictest alignment requirement. Example:

```c
union Value {
    int integer;
    double real;
    unsigned char bytes[8];
};
```

`sizeof(union Value)` is at least large enough for the largest member, and may be larger to satisfy alignment. At any given time, a program typically interprets the value according to the most recently written member; reading another member must follow C rules and implementation specifications.

### ABI

An Application Binary Interface (ABI) is the binary-level contract between compiled components. An ABI specifies details such as:

- Sizes and alignments of data types.
- Struct member layout and bit-field handling.
- How arguments and return values are passed via registers or stack.
- Calling conventions, symbol naming, exception handling, and binary linkage details.

When two libraries or programs exchange pointers to a `struct`, they must agree on its definition and ABI. If one side compiles with `#pragma pack` or different alignment flags, the other side may read wrong offsets, access wrong fields, or corrupt memory.

C bit-fields introduce additional implementation-defined details such as bit allocation order within storage units, storage unit size, and whether a field can straddle unit boundaries. Never use bit-fields as a portable wire or file format without an explicit binary specification.

## 7. Padding, Memory Comparisons, and Serialization

Padding bytes are not data members of a struct. Their contents may be uninitialized in ways a program does not expect and can differ between two objects even when all their members hold equal values.

Therefore, never use `memcmp()` to test whether two structs have equal member values:

```c
struct Pair {
    char tag;
    int number;
};

struct Pair a = { 'A', 10 };
struct Pair b = { 'A', 10 };

// Do not rely on this to compare logical values:
// int same = memcmp(&a, &b, sizeof a) == 0;
```

Two structs can have identical member values yet differing padding bytes. Compare members individually or write a semantic comparison function.

Similarly, never send a raw struct's memory directly over a network or write it straight to a file as a portable data format. Layout can differ across ABIs, endianness, compiler versions, or architectures; padding can also expose uninitialized bytes. Serialize field by field using a defined format such as Protocol Buffers, CBOR, or a binary format with explicit sizes, byte order, and versioning.

## 8. Misalignment and Unsafe Data Access

A common bug is casting a byte pointer to a pointer of a stricter-aligned type and dereferencing it immediately:

```c
unsigned char buffer[sizeof(int) + 1];
unsigned char *raw = buffer + 1;

// No guarantee that raw is suitably aligned for int.
// int value = *(int *)raw;  // Can cause undefined behavior.
```

Even if a particular CPU permits unaligned loads, dereferencing an `int *` pointer that violates `int` alignment still violates C rules. Beyond alignment, interpreting arbitrary bytes as an `int` object also involves effective type, strict aliasing, and byte order.

To extract a value from a byte buffer, the safer and clearer approach is copying into a properly aligned object:

```c
#include <stdint.h>
#include <string.h>

int main(void) {
    unsigned char buffer[4] = { 0x78, 0x56, 0x34, 0x12 };
    uint32_t value;
    memcpy(&value, buffer, sizeof value);
    return 0;
}
```

`memcpy()` avoids dereferencing a misaligned pointer or violating aliasing rules. Still, the resulting numeric value depends on the machine's byte order. If the data has a specific little-endian or big-endian format, decode the bytes per that convention rather than assuming host byte order.

For network protocols, read fields according to validated lengths, specify endianness explicitly, and verify bounds before accessing. Never cast an unvalidated packet to `struct *` and read fields as though it is guaranteed to match the program's memory layout.

## 9. Object Lifetime and Pointer Validity

A pointer can be used safely only while the referenced object remains alive, its address satisfies alignment, and the operation stays within permitted bounds.

```c
int *make_pointer(void) {
    int local = 42;
    return &local;  // Wrong: local's lifetime ends when the function returns.
}
```

The returned pointer becomes a dangling pointer because the local variable has automatic storage duration ending when the function returns. Never dereference it. To return data, return by value, have the caller pass in a buffer, or dynamically allocate and document ownership/deallocation responsibilities clearly.

Other common pointer errors:

- **Null dereference:** dereferencing a null pointer.
- **Use-after-free:** continuing to use a pointer after `free()`.
- **Out-of-bounds:** accessing elements outside an array or allocated region.
- **Double free:** freeing the same memory block multiple times.
- **Misaligned access:** using a pointer whose alignment does not satisfy the target type.
- **Uninitialized pointer:** using a pointer variable not yet assigned a valid value.

After freeing memory, assigning the owning pointer to `NULL` reduces the risk of accidentally reusing that variable. This does not fix other copies of the pointer pointing to the freed block; manage ownership and lifetimes explicitly.

## 10. Padding and Data Layout Optimization

If a struct is large and instantiated many times, padding can consume significant memory. A common optimization heuristic is grouping members with larger alignments first, followed by smaller members. However, this is only a heuristic; balance space against access patterns, cache locality, and ABI compatibility.

For example, with `double`, `int`, and two `char` members, ordering as `double`, `int`, `char`, `char` typically produces less padding than `char`, `int`, `double`, `char` on common ABIs. If a program frequently accesses a subset of fields together, organizing data as an array of structures (AoS) or structure of arrays (SoA) can also impact cache behavior and vectorization.

### Packed Structures

Some compilers support attributes or pragmas to reduce or disable padding, commonly called packed structures. This is not a portable feature of standard C. When packing, members may no longer sit at addresses satisfying natural alignment. The compiler may emit special instructions, yet taking the address of a packed member and passing it to a function expecting a properly aligned pointer can cause crashes or warnings.

Packed structures are occasionally helpful when interfacing with a rigidly specified binary format, provided compiler, ABI, endianness, and access patterns are strictly controlled. For network or file data, field-by-field decoding is usually safer and more portable.

## 11. Diagnostic and Inspection Tools

When suspecting layout or memory access bugs, use these tools:

- `sizeof`, `_Alignof`, and `offsetof` to measure size, alignment, and offsets directly in code.
- Compiler warnings such as `-Wall -Wextra -Wcast-align` and packed-member warnings to catch dangerous casts.
- AddressSanitizer (`-fsanitize=address`) to detect out-of-bounds and use-after-free errors at runtime.
- UndefinedBehaviorSanitizer (`-fsanitize=undefined`) to detect certain classes of undefined behavior, including alignment violations on supported platforms.
- Debuggers to inspect addresses, pointer values, memory contents, and stack frames at the point of failure.

Example compiling a C11 program with GCC or Clang:

```sh
cc -std=c11 -Wall -Wextra -Wcast-align \
   -fsanitize=address,undefined -g layout.c -o layout
./layout
```

Sanitizers can catch many bugs along exercised paths, though they cannot prove a program bug-free. Combine them with boundary tests, invalid inputs, and testing across target ABIs.

## 12. Practical Scenario: Reading a Binary Header

Suppose a program receives four bytes from a file or network and needs to interpret them as a 32-bit little-endian integer. Never cast `buffer` directly to `uint32_t *`, because the buffer may be unaligned and the machine's byte order may differ from the data format.

Decode explicitly instead:

```c
#include <stdint.h>

uint32_t read_u32_le(const unsigned char bytes[4]) {
    return (uint32_t)bytes[0]
         | ((uint32_t)bytes[1] << 8)
         | ((uint32_t)bytes[2] << 16)
         | ((uint32_t)bytes[3] << 24);
}
```

This function expresses little-endian decoding explicitly and does not depend on input address alignment. Before calling it, the program must still guarantee the buffer holds at least four valid bytes. For complex headers, validate field lengths, valid ranges, and format versions.

## 13. Principles to Remember

- Application pointer addresses are typically process virtual addresses, not physical RAM addresses.
- Pointer type determines how the compiler performs dereferencing and pointer arithmetic; pointer size does not equal the size of the pointed-to object.
- Perform pointer arithmetic only within a single array object per C rules; one-past-the-end pointers must never be dereferenced.
- Every type has an alignment requirement; use `_Alignof` and appropriate allocation APIs rather than assuming every address works for every type.
- Padding is part of memory layout determined by compiler/ABI. `sizeof(struct)` can exceed the sum of member sizes.
- Never compare structs with `memcmp()` without accounting for padding, and never use raw structs as a portable file or protocol format.
- Never cast an arbitrary byte buffer to a stricter-aligned pointer and dereference it; use `memcpy()` or byte-by-byte decoding as appropriate.
- Manage pointer lifetimes and ownership to prevent null dereferences, use-after-free, and out-of-bounds accesses.

Addresses locate positions in an address space, pointers allow programs to reference objects, alignment defines valid starting locations, and padding ensures layouts satisfy those requirements. Understanding the interplay of these four concepts enables programmers to read compiler-generated layouts, design efficient structures, and exchange binary data more safely.
