# 32-Bit and 64-Bit Architectures: Data Widths and Address Spaces

## 1. Meaning of 32-Bit and 64-Bit Architectures

The terms **32-bit** and **64-bit** are commonly used to describe processor architectures, execution environments, or a program's data model. They relate to register widths, integer operations, pointers, and address representation capability. However, one should not assume that every component of a computer is strictly 32 or 64 bits wide.

When calling a system 64-bit, identify which layer is meant:

- **ISA (Instruction Set Architecture):** the instruction set and architectural state provided by the CPU, including registers, operand types, and execution modes.
- **CPU implementation:** how the microprocessor carries out instructions, organizes the ALU, pipeline, caches, and processing units.
- **Operating system:** the kernel, drivers, memory manager, and ABIs supported by the OS.
- **Application Binary Interface (ABI):** the binary contract among programs, compilers, libraries, and the OS, including data-type sizes, argument passing, alignment, and struct layout.
- **Process/application:** a program compiled and executed under a 32-bit or 64-bit ABI.

A 64-bit CPU can run 32-bit applications if the architecture, OS, and compatibility libraries support it. Conversely, a 32-bit OS generally cannot run 64-bit binaries directly because the kernel and execution environment do not provide the required ABI.

To understand the differences accurately, separate data width, virtual address width, physical address width, and the ABI data model.

## 2. Bits, Bytes, Words, and Register Width

### 2.1. Bits and Bytes

A bit is the basic unit of information, having value 0 or 1. A byte on modern computing platforms typically consists of 8 bits. Standard C represents the number of bits in a byte with the constant `CHAR_BIT`; on common platforms, this value is 8.

A 32-bit integer can represent \(2^{32}\) bit patterns; a 64-bit integer can represent \(2^{64}\) bit patterns. For unsigned types, corresponding values start at 0. For signed types, value ranges depend on representation and language standard; modern CPUs commonly use two's complement.

### 2.2. Word Size

**Word size** is the data width that an architecture or CPU documentation treats as a natural unit for certain operations. However, the term "word" has no single universal definition across all ISAs. Some manuals use word for general-purpose register width, while others use it for a specific architectural data unit.

Therefore, when reading hardware specifications, check specifically for:

- General-purpose register (GPR) width.
- Integer operand widths supported by the ISA.
- Address register or pointer width per the ABI.
- Data bus and address bus widths, when discussing hardware design.

These widths are related but not necessarily equal.

### 2.3. 32-Bit and 64-Bit Registers

Registers are very small, fast storage inside the CPU. General-purpose registers hold operands, addresses, intermediate results, or values needed by instructions.

A 32-bit register holds 32 bits of data. A 64-bit register holds 64 bits of data. For unsigned operations, the bit count determines the range representable in the register:

\[
0 \leq x \leq 2^n - 1
\]

Where \(n\) is the number of bits. For \(n=32\), the maximum value is 4,294,967,295; for \(n=64\), the maximum value is 18,446,744,073,709,551,615.

A 64-bit CPU can still perform 8-, 16-, or 32-bit operations. For example, x86-64 supports multiple 8/16/32/64-bit instruction forms. Thus, "64-bit CPU" does not mean every operation must process 64 bits.

### 2.4. ALU and Data

The ALU (Arithmetic Logic Unit) executes arithmetic and logic operations. A 64-bit architecture typically provides direct 64-bit integer operations in the ISA. However, physical ALU width, execution port counts, and how operations are split are microarchitectural implementation details.

A CPU can execute multiple operations in parallel across different units. Vector/SIMD registers can also be 128, 256, 512 bits wide or more, even though the CPU is called 64-bit. This is another reason not to equate word size with every data width in the chip.

## 3. Address Space: 32-Bit and 64-Bit

### 3.1. Byte Addressing

In a byte-addressable memory model, each address points to one byte. With \(n\) address bits and every bit pattern usable as a byte address, the theoretical address space is:

\[
2^n \text{ bytes}
\]

For 32 bits:

\[
2^{32} = 4,294,967,296 \text{ bytes} = 4 \text{ GiB}
\]

For 64 bits:

\[
2^{64} \text{ bytes} = 16 \text{ EiB}
\]

This is the mathematical limit of a byte-addressable space with that exact bit count. It does not mean the machine has that much RAM, or that the CPU and OS actually implement all those address bits.

### 3.2. Process Virtual Address Space

Each process typically has its own **virtual address space**. Programs use virtual addresses; the MMU and page tables map those addresses to physical frames or memory regions managed by other mechanisms.

A 32-bit virtual address space has at most \(2^{32}\) byte addresses in the simple model, equivalent to 4 GiB. On real operating systems, part of that space may be reserved for the kernel, guard regions, libraries, or mappings, so an application does not necessarily get to use the full 4 GiB.

For a 64-bit process, the virtual address space can be far larger. However, not every 64-bit system implements all 64 bits of virtual address.

### 3.3. 64-Bit Does Not Mean the CPU Uses All 64 Virtual Address Bits

An architecture can use 64-bit pointers in its ABI while allowing only a subset of bits as valid virtual addresses. Remaining bits may have to follow canonical address rules or be reserved for future expansion.

For example, common x86-64 generations implement 48-bit virtual addresses; some platforms support a 57-bit mode. AArch64 has multiple virtual address size configurations depending on CPU, page granule, and OS. Exact numbers depend on the platform and boot configuration.

Key takeaway: **ABI pointer width, CPU-implemented virtual address bits, and physical address bits are three distinct quantities**.

### 3.4. Physical Addresses and RAM Capacity

Physical addresses identify locations within the physical memory space managed by hardware. Physical address bit width is determined by the CPU, memory controller, chipset, and platform.

Installed RAM can be far smaller than the physical address limit. A CPU supporting wide physical addresses does not mean the motherboard, firmware, memory controller, or OS supports installing the corresponding maximum RAM.

Also distinguish:

- **Virtual address space:** address range seen by a process.
- **Physical address space:** address range hardware uses to locate physical resources.
- **Installed RAM:** amount of RAM physically installed.
- **Usable RAM:** portion of RAM the OS can use after reserving regions for firmware, devices, and other purposes.

## 4. Distinguishing Pointer Width, Virtual Address Width, and Physical Address Width

Three quantities frequently confused:

| Quantity | Meaning | Common examples |
|---|---|---|
| Pointer width | Number of bits in a pointer in the program's ABI | 32-bit or 64-bit |
| Virtual address width | Number of valid virtual address bits implemented by CPU/OS | Can be 48 or 57 bits on some x86-64 systems |
| Physical address width | Number of physical address bits supported by the platform | Varies by CPU and hardware generation |

A 64-bit program typically has 64-bit pointers, yet one cannot assume every bit in a pointer is a physical address bit. Pointers may also contain or obey architectural rules, ABI conventions, tagging, or capabilities on certain platforms.

Another example is PAE on some 32-bit x86 systems. PAE expands the system's physical memory addressing capability, allowing the kernel to manage RAM beyond 4 GiB on supported platforms. Still, a regular 32-bit process remains constrained by 32-bit pointers and how the OS partitions address space.

Thus, a machine can have more than 4 GiB of RAM installed while an individual 32-bit application still cannot map a contiguous region exceeding its address-space limit.

## 5. Paging and the Role of the MMU

### 5.1. Memory Pages

Operating systems typically divide virtual memory into fixed-size **pages**. Physical memory is divided into corresponding **frames**. Page tables map a process's virtual pages to physical frames or describe non-resident status, access permissions, and other attributes.

For example, if the page size is 4 KiB, the offset within a page needs 12 bits because:

\[
4 \text{ KiB} = 4096 = 2^{12} \text{ bytes}
\]

A virtual address is split into page index bits and offset bits. The number of page-table levels and index bits depends on the architecture, page size, and address configuration.

### 5.2. Multi-Level Page Tables

A large address space makes a flat page table very memory-intensive. Many architectures use multi-level page tables so structures are allocated only for actively used address regions.

High-level example:

    Virtual address
          |
          v
    Page table level 1
          |
          v
    Page table level 2
          |
          v
    Page table level N
          |
          v
    Physical frame + page offset

This is a conceptual diagram; level counts and level names differ across x86, ARM, and other architectures.

### 5.3. TLB

The Translation Lookaside Buffer (TLB) caches recent virtual-to-physical address translations. On a TLB hit, the CPU uses the cached translation quickly without walking the full page table. On a TLB miss, hardware or the OS must perform the corresponding page-table walk/translation procedure.

A larger address space and more mappings can increase pressure on the TLB/page tables, though actual performance depends on locality, page size, process count, and CPU design. On a TLB miss, the MMU typically performs a page-table walk; if the mapping is absent or permissions fail, the CPU raises a page fault for the OS to handle. One cannot conclude every 64-bit program will be slower simply because pointers are wider.

## 6. ABI Data Models: ILP32, LP64, and LLP64

### 6.1. Why Are Data Models Needed?

The ISA defines what the CPU can execute; the ABI defines how the compiler represents data types and binary interfaces. Two 64-bit systems can have different sizes for `long`.

Three common models:

| Data model | `int` | `long` | `long long` | Pointer |
|---|---:|---:|---:|---:|
| ILP32 | 32-bit | 32-bit | At least 64-bit | 32-bit |
| LP64 | 32-bit | 64-bit | At least 64-bit | 64-bit |
| LLP64 | 32-bit | 32-bit | At least 64-bit | 64-bit |

The naming indicates which types match the model's width: I is `int`, L is `long`, P is pointer. The table summarizes common ABIs and does not replace platform-specific ABI documentation.

### 6.2. LP64

LP64 is common on 64-bit Unix-like systems such as Linux and macOS:

- `int` is typically 32-bit.
- `long` is 64-bit.
- Pointers are 64-bit.
- `long long` is at least 64-bit and typically 64-bit.

This means a program using `long` to store a fixed 32-bit value can change layout when moving from ILP32 to LP64.

### 6.3. LLP64

LLP64 is common on 64-bit Windows:

- `int` is 32-bit.
- `long` remains 32-bit.
- `long long` is 64-bit.
- Pointers are 64-bit.

Therefore, never assume `sizeof(long) == sizeof(void *)` just because a program runs on a 64-bit OS. This is a classic portability bug when porting code between Windows and Unix-like systems.

### 6.4. size_t, ptrdiff_t, and Fixed-Width Types

`size_t` is the unsigned type used for object sizes and `sizeof` results. `ptrdiff_t` is the signed type for the difference between pointers into the same array object per language rules. On common 64-bit ABIs, both types are typically 64-bit; on ILP32, typically 32-bit.

When fixed widths are needed for file formats, network protocols, or binary data, use types such as `uint32_t`, `int32_t`, and `uint64_t` from `<stdint.h>` when provided by the implementation. Never use `long` assuming it is always 64 bits.

## 7. How Does Pointer Width Affect Programs?

### 7.1. Pointer Size

On common 32-bit ABIs, a pointer occupies 4 bytes. On common 64-bit ABIs, a pointer occupies 8 bytes. Consequently:

- An array of one million pointers grows by about 3.8 MiB when each pointer grows from 4 to 8 bytes (an increase of 4,000,000 bytes).
- Structs containing many pointers can grow larger.
- Pointer-heavy data structures can consume more RAM and cache.
- Some struct layouts change due to alignment and padding.

For instance, linked lists, trees, hash tables, or object graphs with many pointers are affected more noticeably than a plain integer array.

### 7.2. Alignment and Padding

Compilers may insert padding between fields or at the end of a struct to satisfy alignment. When pointers grow in size, field offsets and total struct size can change.

~~~c
#include <stdint.h>

struct record {
    uint8_t kind;
    void *next;
    uint32_t length;
};
~~~

The size of `struct record` is not simply the sum of its field sizes. It also depends on pointer alignment, numeric-type alignment, and ABI rules. Never serialize raw bytes of a struct containing pointers or padding directly to a file or network expecting all architectures to read it identically.

### 7.3. CPU Caches

Cache line size depends on the CPU. When pointers and structs grow larger, fewer objects fit in a single cache line. This can increase cache misses in pointer-heavy workloads.

However, 64-bit also brings benefits: more registers on some ISAs, fewer multi-instruction operations for large integers, wider address spaces, and direct access to large memory. Measure your workload rather than drawing conclusions from pointer size alone.

## 8. Performance Impact

### 8.1. 64-Bit Is Not Automatically Twice as Fast

Moving from 32-bit to 64-bit does not double the speed of every program. Speed depends on:

- Proportion of 64-bit operations in the workload.
- Number and types of registers in the ISA.
- Compiler and optimizations.
- Caches, TLB, and memory bandwidth.
- Working set size.
- Libraries and ABI.
- Operating system, drivers, and devices.

A workload processing 64-bit integers or needing more registers can benefit. A workload with millions of pointers and small structs can increase memory footprint and pressure caches.

### 8.2. Register Count and ISA

x86-64 adds 64-bit general-purpose registers and increases the GPR count compared to 32-bit x86. This helps compilers keep more values in registers, reducing stack spills in some workloads.

AArch64 also has its own general-purpose register set and instruction set for 64-bit mode. Specific register counts and ABI rules differ from x86-64.

Benefits come not only from double-wide registers, but also from changes in the ISA, calling conventions, and compiler optimization opportunities.

### 8.3. Memory Footprint and Cache Pressure

For pointer-heavy applications, moving pointers from 4 to 8 bytes can increase:

- Pointer array sizes.
- Linked list/tree node sizes.
- Pointer-based hash table sizes.
- Number of pages needing mapping.
- Pressure on caches and TLBs.

If an application uses contiguous arrays, compact representations, or 32-bit offsets within a bounded arena, footprint can be reduced. However, pointer/offset compression techniques require bounds, alignment, overflow, and lifetime checks; never trade correctness for a few bytes.

### 8.4. When Is 32-Bit Still Useful?

A 32-bit environment can fit embedded devices, firmware, or applications with limited RAM that do not need a large address space and have a compatible library ecosystem. Some small devices use 32-bit CPUs for cost, power, or product requirements.

However, the decision also depends on security support, hardware lifecycle, toolchains, drivers, and software maintainability. Do not pick 32-bit merely for smaller binaries or pointers if the system needs large RAM or modern libraries have dropped support.

## 9. Compatibility Between 32-Bit and 64-Bit

### 9.1. 64-Bit CPUs Running 32-Bit Programs

Some architectures provide compatibility modes allowing a 64-bit CPU to execute 32-bit code. The operating system must also support the corresponding ABI and supply required 32-bit libraries.

On x86-64, the CPU has different execution modes, including long mode and compatibility mode for certain 32-bit code. On ARM, running AArch32 depends on CPU generation and OS support; not all AArch64 CPUs still support AArch32.

### 9.2. 64-Bit Kernel and 32-Bit Processes

A 64-bit OS can run 32-bit processes via a compatibility layer if configured and appropriate libraries are installed. A 32-bit process still has 32-bit pointers and a 32-bit ABI, so it does not automatically gain a 64-bit address space just because the kernel is 64-bit.

Conversely, a 64-bit process generally requires a kernel and runtime supporting 64-bit mode. A typical 32-bit OS does not provide that environment.

### 9.3. Data Between 32-Bit and 64-Bit Processes

When two processes with different ABIs exchange data via files, sockets, shared memory, or IPC, avoid sending raw structs containing pointers. Layouts, type sizes, and alignments can differ.

Use a protocol with fixed-width fields, explicit byte order, and versioning. If shared memory is shared between two ABIs, design an ABI-independent layout, typically using fixed-width integers and relative offsets instead of absolute pointers.

## 10. Programming Bugs When Porting from 32-Bit to 64-Bit

### 10.1. Pointer Truncation

Casting a 64-bit pointer into a 32-bit variable can lose the upper bits. Casting back to a pointer can produce an invalid address.

~~~c
#include <stdint.h>

void *object = (void *)0; /* pointer type illustration only */
uintptr_t raw = (uintptr_t)object;

/* Do not store a 64-bit pointer by casting down to uint32_t. */
uint32_t truncated = (uint32_t)raw;
~~~

This example illustrates truncation; real programs should not do this. If a handle is needed, use a well-defined ID or offset rather than truncating a pointer address.

### 10.2. Assuming long Equals Pointer

Legacy code sometimes uses `long` to hold pointers or addresses. This may work on LP64 yet fail on LLP64 because `long` remains 32-bit. Use types matching the intent and API, such as `uintptr_t` when provided by the implementation and when converting a pointer to an integer is genuinely required; better yet, avoid storing pointers as integers unless needed.

### 10.3. Wrong Format Strings

Changing type sizes can break old format specifiers. For example, `size_t` should be printed with `%zu`, pointers with `%p`, and fixed-width types with `<inttypes.h>` format macros such as `PRIu64`.

~~~c
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>

int main(void) {
    size_t count = 123;
    uint64_t total = 5000000000ULL;

    printf("count=%zu\n", count);
    printf("total=%" PRIu64 "\n", total);
    return 0;
}
~~~

Do not use `%lu` for every large integer type or `%x` to print pointers. Mismatches between format specifiers and argument types can cause undefined behavior.

### 10.4. Overflow in Size Calculations

When computing array allocation sizes, check multiplications before allocating. Moving to 64-bit raises limits, but does not eliminate integer overflow. A multiplication on `size_t` can still overflow if inputs are large enough.

~~~c
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>

void *allocate_items(size_t count, size_t item_size) {
    if (item_size != 0 && count > SIZE_MAX / item_size) {
        return NULL;
    }

    return malloc(count * item_size);
}
~~~

This check prevents multiplication from exceeding the range of `size_t`. Applications still need business-logic bounds and allocation error handling.

## 11. Fixed-Width Types and Portable Data Design

### 11.1. Use Fixed-Width Integers for Protocols

If a file format or protocol specifies a 32-bit field, use `uint32_t` or an explicit 4-byte encoding. Do not use `int`, `long`, or `size_t` for wire fields if their sizes are not fixed by the protocol standard.

For example, a 32-bit length field in a packet should be read in the specified byte order, bounds-checked, and converted to `size_t` after verifying the value fits the platform.

### 11.2. Do Not Serialize Raw Structs

A struct can contain:

- Uninitialized padding.
- Pointers meaningful only within the current process.
- `long` or `size_t` types that vary across ABIs.
- Alignment differences across compilers/architectures.
- Endian-dependent representations.

Therefore, writing raw struct bytes to disk or sending them over the network is generally non-portable and can leak padding contents. Serialize each field explicitly in a defined format.

### 11.3. Offsets Instead of Pointers in Shared Memory

If two processes map the same shared memory region at different virtual addresses, an absolute pointer from process A is not necessarily valid in process B. Store an offset relative to the start of the mapping:

~~~c
#include <stddef.h>
#include <stdint.h>

struct shared_header {
    uint64_t data_offset;
    uint64_t data_length;
};

unsigned char *get_shared_data(void *mapping_base,
                               size_t mapping_size,
                               const struct shared_header *header) {
    if (mapping_base == NULL || header == NULL ||
        header->data_offset > mapping_size ||
        header->data_length > mapping_size - (size_t)header->data_offset) {
        return NULL;
    }

    return (unsigned char *)mapping_base + (size_t)header->data_offset;
}
~~~

The example validates offset and length before computing the address; real systems must also verify that the offset satisfies alignment for the accessed data type. Offsets are relative data usable across processes; pointers are still computed locally inside each process.

## 12. 32-Bit and 64-Bit in System Security

### 12.1. Address Space and ASLR

A larger address space provides more randomized locations for ASLR (Address Space Layout Randomization), making mapping addresses harder to guess. However, effectiveness depends on the actual implemented address bits, entropy, module loading, and whether the program leaks addresses.

64-bit does not automatically make a program secure. Buffer overflows, use-after-free, integer overflows, and logic flaws can still occur.

### 12.2. Pointer Truncation and Integer Overflow

Truncating pointers or miscalculating offsets can lead to out-of-bounds memory accesses. A 64-bit program still needs bounds, lifetime, signedness, and size-calculation checks.

Do not assume widening from 32 to 64 bits automatically fixes integer bugs. Expressions may still be evaluated in 32-bit types before assignment to a 64-bit variable, depending on operand types and promotion rules.

### 12.3. Compatibility and Attack Surface

Supporting multiple ABIs can require multiple libraries, parsers, and code paths. Legacy 32-bit components may lack patches or depend on unmaintained libraries. When keeping a compatibility layer, monitor lifecycles, update sources, and security policies for each component.

## 13. Measuring Data-Type Sizes on a Real System

Never guess a data model solely from the OS name. You can write a small program to inspect the type sizes your current compiler uses:

~~~c
#include <stdio.h>
#include <stddef.h>
#include <stdint.h>
#include <limits.h>

int main(void) {
    printf("CHAR_BIT       = %d\n", CHAR_BIT);
    printf("sizeof(char)   = %zu\n", sizeof(char));
    printf("sizeof(short)  = %zu\n", sizeof(short));
    printf("sizeof(int)    = %zu\n", sizeof(int));
    printf("sizeof(long)   = %zu\n", sizeof(long));
    printf("sizeof(llong)  = %zu\n", sizeof(long long));
    printf("sizeof(void*)  = %zu\n", sizeof(void *));
    printf("sizeof(size_t) = %zu\n", sizeof(size_t));
    printf("sizeof(ptrdiff_t) = %zu\n", sizeof(ptrdiff_t));

#if defined(UINTPTR_MAX)
    printf("sizeof(uintptr_t) = %zu\n", sizeof(uintptr_t));
#endif

    return 0;
}
~~~

`sizeof` returns the byte size of each type in the ABI being compiled for. The output does not tell you how many physical address bits the CPU has, nor how much RAM is installed.

If your toolchain supports cross-compilation, you can compile the same source for 32-bit and 64-bit targets and compare outputs. Ensure target headers, runtime, and libraries are installed; passing a single compiler flag does not guarantee a complete 32-bit environment.

## 14. Practical Example: Choosing Data Types for an Application

Suppose an application manages large files with the following fields:

- File size: may exceed 4 GiB.
- File offset: may exceed the 32-bit limit.
- File type code: only needs a small integer.
- Element count in an array: use `size_t` to match in-process object sizes.

A clean design:

~~~c
#include <stdint.h>
#include <stddef.h>

struct file_record {
    uint32_t format_version;
    uint32_t file_type;
    uint64_t file_size_bytes;
    uint64_t file_offset_bytes;
};

struct in_memory_index {
    size_t entry_count;
    void *entries;
};
~~~

`file_record` can be part of a data format if encoding and byte order are explicitly serialized; raw struct bytes should not be written directly due to padding and endianness. `in_memory_index` is strictly for the current process, as it contains ABI-dependent `size_t` and pointer fields.

This separation gives persistent/interchanged data a fixed format, while runtime structures use types suited to the running process.

## 15. Common Misconceptions

**"A 64-bit CPU means every register is 64 bits."** No. CPUs have multiple register kinds with varying widths, including vector registers wider than 64 bits.

**"64-bit means 16 EiB of RAM is usable."** No. That is the theoretical limit of 64-bit byte addressing; actual virtual addresses, physical addresses, hardware, and OS impose much lower limits.

**"A 64-bit pointer means 64 valid virtual address bits."** Not necessarily. Some bits may be unimplemented or must follow architectural rules.

**"If a machine has over 4 GiB of RAM, every 32-bit app can use all of it."** No. PAE can expand physical addressing on supported systems, yet each 32-bit process still has its own address-space limit.

**"A 64-bit OS turns 32-bit apps into 64-bit apps."** No. A process still runs under the 32-bit ABI if its binary is 32-bit.

**"long is always the same size as a pointer."** No. LP64 and LLP64 have different rules; 64-bit Windows typically uses LLP64.

**"Switching to 64-bit is always faster."** No. Gains depend on workload, ISA, compiler, caches, and memory footprint.

**"Structs can be sent as raw bytes over a network."** Avoid doing so. Padding, endianness, pointers, and type sizes can differ. Use explicitly defined serialization.

## 16. Connecting to Computer System Foundations

32-bit and 64-bit architectures connect hardware and software layers:

- **Data representation:** bit counts determine value ranges, arithmetic, and overflow risks.
- **CPU and ISA:** registers, ALU, execution modes, and instruction sets define how programs process data.
- **Virtual memory:** pointer width, virtual address width, page tables, and TLBs determine how processes see memory.
- **Operating system:** kernel, drivers, PAE, paging, and compatibility layers manage resources and binaries.
- **Compiler and ABI:** ILP32/LP64/LLP64 data models, calling conventions, alignment, and struct layouts affect compatibility.
- **Storage and networking:** file formats/protocols require fixed-width types, explicit endianness, and serialization.
- **Security:** ASLR, pointer truncation, integer overflow, and library compatibility affect program safety.

When evaluating a 32-bit or 64-bit system, identify the ISA, ABI, pointer size, virtual and physical address bits, actual RAM, and application workload. Those details tell you how much data the system can handle, how it uses memory, and what software adjustments are needed.
