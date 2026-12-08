# Load, Store Instructions, and the Load-Store Architecture

The CPU performs operations on binary values, yet a program's data typically resides in main memory or cache levels. Therefore, a CPU's instruction set needs a way to bring data from memory into registers, keep results in registers, and write data back to memory. The two groups of instructions that do this work are **load instructions** (*load*) and **store instructions** (*store*).

In a **load-store** architecture, arithmetic and logic instructions primarily operate on operands located in registers. Only load and store instructions access ordinary data memory. This organization clarifies data flow between memory, registers, and the computation unit, while helping keep the datapath and pipeline design relatively regular.

This lesson focuses on how the CPU computes addresses, reads and writes data by size, how load/store instructions are used in RISC-V assembly, and the differences between a load-store architecture and an architecture that allows arithmetic instructions to operate directly on memory operands.

## 1. Why does the CPU need load and store instructions?

Programs typically have data in multiple places:

- **CPU registers:** very fast and located close to execution units, but limited in count.
- **Cache:** holds copies of memory regions accessed recently or likely to be reused.
- **RAM:** stores machine instructions and data currently used by the program.
- **Storage memory:** retains long-term data such as files on an SSD or HDD; data generally must be brought into RAM by the operating system and I/O subsystem before the CPU uses it in the usual way.

The CPU normally performs addition, comparison, or logical operations on values in registers. If an operand resides in RAM, the CPU must load that value into a register before computing. Once a result is produced, the CPU can keep the result in a register for further use or store it back to memory.

High-level data flow:

    Memory
       |
       | load
       v
    Source register
       |
       | ALU operation
       v
    Result register
       |
       | store
       v
    Memory

For example, to add two integers stored at two different addresses, the CPU can:

1. Load the first number into a register.
2. Load the second number into another register.
3. Use an add instruction to compute the sum.
4. Store the sum to a memory location if the program needs to keep the result there.

That is why load and store are fundamental operations in an instruction set.

## 2. Load instructions: reading data from memory into a register

A **load instruction** reads a number of bytes from a specified memory address and places the read value into a destination register. This address is usually computed from a base register plus an *offset*.

General model:

    effective_address = base_register + offset
    destination_register = Memory[effective_address]

Where:

- **Base register** holds the starting or reference address.
- **Offset** is the displacement added to the base address, typically encoded directly in the instruction.
- **Effective address** is the memory address the instruction actually accesses.
- **Destination register** receives the data after reading and sign-extending or zero-extending according to the instruction type.

Example in RISC-V:

    lw t0, 8(a0)

This instruction reads 4 bytes from the address equal to the value in a0 plus 8, and puts the 32-bit value into t0. In RISC-V assembly syntax, memory operands are written in the form offset(base).

### Common data sizes

Instruction sets usually provide variants to load a byte, halfword, or word of data. In RV32I, the basic load instructions include:

| Instruction | Bytes Read | How Placed in a 32-bit Register |
|---|---:|---|
| lb | 1 | Sign-extended from 8 to 32 bits |
| lbu | 1 | Zero-extended from 8 to 32 bits |
| lh | 2 | Sign-extended from 16 to 32 bits |
| lhu | 2 | Zero-extended from 16 to 32 bits |
| lw | 4 | Reads all 32 bits |

**Sign extension** copies the sign bit of the smaller value into the upper bits. **Zero extension** sets the upper bits to 0.

For example, consider a byte with the binary pattern 1111 1110:

- If `lb` is used, the byte is interpreted as the 8-bit signed integer -2. When extended to 32 bits, the result is 1111...1110, corresponding to -2 in two's complement representation.
- If `lbu` is used, the byte is interpreted as the unsigned number 254. When extended to 32 bits, the result is 0000...11111110.

The bits read from memory are the same; the difference lies in how the value is interpreted and extended into the register.

In RV64I, in addition to the variants above, there is `ld` to load 64 bits. The `lw` instruction in RV64I loads 32 bits and sign-extends to 64 bits; `lwu` loads 32 bits and zero-extends. Therefore, you must identify whether RV32 or RV64 is being used when reading assembly examples.

## 3. Store instructions: writing data from a register to memory

A **store instruction** writes the low bits of a register to a specified memory address. The address is typically computed as base register plus offset, similar to load instructions.

General model:

    effective_address = base_register + offset
    Memory[effective_address] = source_register

Example:

    sw t0, 8(a0)

This instruction writes the low 4 bytes of t0 into memory starting at address a0 + 8.

In RV32I, the basic store instructions:

| Instruction | Bytes Written | Data Written |
|---|---:|---|
| sb | 1 | Low 8 bits of source register |
| sh | 2 | Low 16 bits of source register |
| sw | 4 | Low 32 bits of source register |

RV64I adds `sd` to store 64 bits. Store does not perform sign extension or zero extension because it writes a specified number of low bits out to memory. If fewer bytes than the register width are written, the upper bits of the register are not written.

For example, if t0 holds the value 0x12345678:

- `sb t0, 0(a0)` writes the byte 0x78.
- `sh t0, 0(a0)` writes the low two bytes 0x5678 according to the system's byte order.
- `sw t0, 0(a0)` writes all 4 bytes 0x12345678.

Byte order in memory depends on the system's endianness; a later section analyzes this in detail.

## 4. Using load and store in RISC-V

RISC-V is a clear example of a load-store architecture. Arithmetic instructions like `add` take operands from registers, while data in memory must be brought into registers using loads before computing.

For example, suppose a0 holds the address of one 32-bit integer, a1 holds the address of a second integer, and a2 holds the address for the result:

    lw   t0, 0(a0)      # Load first number
    lw   t1, 0(a1)      # Load second number
    add  t2, t0, t1     # Add the two values in registers
    sw   t2, 0(a2)      # Store result back to memory

These instructions illustrate three phases:

1. **Load:** read data from two memory addresses.
2. **Execute:** ALU adds the two values already in registers.
3. **Store:** write the result out to the destination memory region.

The `add` instruction does not read operands directly from a0 or a1. It only uses registers t0 and t1.

### Computing base address plus offset

Suppose a0 holds the starting address of an array of 32-bit integers. Each element occupies 4 bytes. To read the element at index i, the element address is:

    address = base + i * 4

A RISC-V snippet can be written as:

    slli t0, a1, 2      # t0 = i * 4
    add  t0, a0, t0     # t0 = base + i * 4
    lw   t1, 0(t0)      # Load array[i]

Here:

- a0 holds the array's starting address.
- a1 holds the element index.
- `slli` shifts left by 2 bits, equivalent to multiplying by 4 for integer values without overflow in the computation context.
- `add` computes the effective address.
- `lw` reads the 32-bit element at the computed address.

In many cases, the compiler may emit a different instruction sequence or leverage address computation within available instructions. The example above clearly shows the principle of computing an address before loading data.

### Load/store with local variables on the stack

The stack is a memory region used to store temporary data, local variables, return addresses, and information supporting function calls. Register `sp` usually holds the stack pointer address according to the architecture and ABI calling convention.

Illustrative example:

    sw   t0, 0(sp)      # Save t0 value onto stack
    lw   t1, 0(sp)      # Reload value from stack

This only illustrates memory operations. In a real program, variable locations on the stack must follow stack-frame allocation, alignment, and ABI calling conventions. You cannot arbitrarily write to 0(sp) if that area is being used for other data.

## 5. The load-store architecture

In a **load-store architecture**, ordinary arithmetic and logic operations receive operands from registers. Accessing data memory is separated into dedicated load and store instructions.

Adding two values in RAM typically requires:

    lw   t0, 0(a0)
    lw   t1, 0(a1)
    add  t2, t0, t1
    sw   t2, 0(a2)

Characteristics of the model:

- Computation instructions usually have a simple structure and consistent operand types.
- The data path between registers, ALU, and memory is clearly separated.
- Control logic and the pipeline can cleanly categorize computation operations versus memory-access operations.
- The compiler must allocate registers and insert load/store instructions when data is not already in registers.

RISC-V and ARM AArch64 are common examples of load-store architectures. Some other architectures also have separate register computation groups and memory access groups.

## 6. Comparison with register-memory architectures

Some instruction set architectures allow arithmetic instructions to directly use an operand in memory. This organization is commonly called **register-memory**. For example, in x86, a single instruction can add a value in a register with a value read from memory:

    add eax, DWORD PTR [rbx]

At a high level, the CPU reads a 32-bit value from the address in rbx, adds it to eax, and writes the result into eax. The syntax and valid operand forms depend on the active x86 mode and instruction set.

General comparison:

| Criterion | Load-store | Register-memory |
|---|---|---|
| Operands of arithmetic operations | Usually reside in registers | Can include an operand in memory |
| Data access | Through separate load/store instructions | Some compute instructions can read or write a memory operand |
| Instruction structure | Usually more regular | Can be more varied in operand types and locations |
| Compiler responsibility | Bring data into registers before computing | Has the additional option to use memory operands directly |
| Examples | RISC-V, ARM AArch64 | Certain x86 instruction forms |

One should not conclude that a register-memory architecture always needs fewer instructions or is always slower. Instruction count, latency, and performance depend on microarchitecture, decoder, pipeline, cache, how the compiler emits code, and program characteristics. Modern x86 CPUs also decode complex instructions into internal micro-operations, so an ISA-level view does not reflect the entire internal datapath.

## 7. Load/store and the CPU pipeline

Load/store instructions can create data dependencies between instructions. For example:

    lw   t0, 0(a0)
    add  t1, t0, t2

The `add` instruction needs the value of t0 that `lw` is loading. If the data is not yet ready, the pipeline may have to stall or use forwarding if the hardware supports it and the timing allows.

Some situations:

- **Load-use dependency:** an instruction immediately following a load needs the newly loaded result, which can create a delay in the pipeline.
- **Cache hit:** data is present in a cache near the CPU, usually reducing time significantly compared to accessing RAM.
- **Cache miss:** data not yet in cache must be fetched from a lower memory level, making the load instruction slower.
- **Store buffer:** some CPUs use a write buffer to reduce waiting when storing data; memory observation order must still obey the architecture's memory model.

Therefore, even though load/store instructions have a clear structure, execution time is not necessarily fixed. Address, cache state, data dependencies, memory contention, and pipeline policies all affect latency.

### Registers and spilling

Architectural registers are limited in number. When a program needs more live values than the registers the compiler can use, some values must be temporarily saved to the stack or another memory area. Moving a value from a register out to memory and loading it back later is typically called **spill** and **reload**.

For example, a compiler may emit:

    sw   t0, 12(sp)     # Spill t0 value to stack
    ...
    lw   t0, 12(sp)     # Reload value when needed again

Spilling increases the number of memory operations and can reduce performance. Therefore, register allocation is an important step in machine-code optimization.

## 8. Data alignment

**Alignment** is a requirement or recommendation to place data at an address matching its size or access characteristics. For example, a 32-bit word is typically aligned at an address divisible by 4; a 64-bit value is typically aligned at an address divisible by 8.

Aligned addresses can allow hardware to access memory more efficiently, simplify memory circuitry, and avoid cases where an access must be split into multiple transactions.

Example:

| Address | 32-bit Access | Remarks |
|---:|---|---|
| 0x1000 | Aligned | Divisible by 4 |
| 0x1004 | Aligned | Divisible by 4 |
| 0x1002 | Unaligned for 4 bytes | May require special handling |

The behavior of unaligned accesses depends on the architecture and execution environment. Some CPUs support them directly, some may handle them more slowly, and some cases can raise an exception. In RISC-V, unaligned access behavior depends on the Execution Environment Interface and implementation capabilities; portable software should follow the platform's alignment requirements rather than assuming every load/store supports every address.

## 9. Endianness: byte order in memory

A multi-byte value can be arranged into consecutive addresses according to two common conventions:

- **Little-endian:** the least significant byte resides at the lowest address.
- **Big-endian:** the most significant byte resides at the lowest address.

Suppose the 32-bit value 0x12345678 is stored starting at address 0x1000:

| Address | Little-endian | Big-endian |
|---|---|---|
| 0x1000 | 0x78 | 0x12 |
| 0x1001 | 0x56 | 0x34 |
| 0x1002 | 0x34 | 0x56 |
| 0x1003 | 0x12 | 0x78 |

Endianness does not change the logical value of an integer when read back under the same convention, but it affects how bytes are interpreted when exchanging data, reading binary files, or working with network protocols.

One should not infer byte order solely from the names of load/store instructions. The ISA and execution environment define the convention; many popular systems today use little-endian, while some formats or protocols mandate a specific byte order. When reading binary data, you must know the rules of the data source.

## 10. Memory protection and invalid addresses

Load/store instructions access a memory address, but the instruction itself does not check whether that address belongs to a valid array or program variable. Memory protection is enforced by mechanisms such as the MMU, page tables, and access permissions.

A load/store operation can fail if:

- The address is not mapped into the process's address space.
- The page lacks appropriate read or write permissions.
- The address violates alignment requirements of the architecture or execution environment.
- The address points to a device region or special memory region where the operation is invalid.

The operating system and hardware may raise an exception or fault, such as a page fault or access fault, for the kernel to handle. Not every page fault is a program bug: there are cases where a valid page has not yet been loaded into RAM and the kernel can load the page and let the instruction resume. If the address or permissions are truly invalid, the process may receive an error or be terminated according to operating system policy.

For example, if a program uses an out-of-bounds array index to compute an address, a load instruction may read data outside the intended region or trigger an access fault. ISAs generally do not inherently know array bounds; bounds checking must be performed by the program, compiler, runtime, or additional protection mechanisms.

## 11. Load/store and memory-mapped I/O

Some hardware devices are controlled through address regions mapped into the address space. This organization is called **memory-mapped I/O (MMIO)**. The CPU can use load/store operations to read status or write control commands to device registers.

However, MMIO regions are not like ordinary RAM:

- A read can cause the device to change state or clear flags.
- A write can trigger a hardware action.
- Access size and alignment may be restricted.
- Access ordering may require memory barriers or appropriate synchronization instructions.
- Cacheability and memory-region attributes must be configured according to platform requirements.

Consequently, device driver software must adhere to hardware documentation and operating system APIs. One should not use ordinary pointers to access device addresses if the platform requires specialized MMIO functions or primitives.

## 12. Combined Example: Adding Two Array Elements and Storing the Result

Suppose array A contains 32-bit integers, a0 holds the array's starting address, a1 is index i, and a2 is the address of the result variable. To compute A[i] + A[i+1], an illustrative instruction sequence:

    slli t0, a1, 2      # offset = i * 4
    add  t0, a0, t0     # address of A[i]
    lw   t1, 0(t0)      # t1 = A[i]
    lw   t2, 4(t0)      # t2 = A[i+1]
    add  t3, t1, t2     # t3 = A[i] + A[i+1]
    sw   t3, 0(a2)      # write result to address a2

Analysis:

1. Each element occupies 4 bytes, so the index is multiplied by 4 to convert it into a byte offset.
2. The address of A[i] is computed as base address plus offset.
3. Two `lw` instructions read the two elements into registers.
4. The `add` instruction operates solely on registers.
5. The `sw` instruction writes the result to memory.

The snippet assumes indices i and i+1 are within array bounds, addresses are properly aligned, and a0/a2 hold valid addresses. In real programs, the compiler may choose different registers and address calculation methods.

## 13. Common Misconceptions

- **Load does not mean reading data directly from an SSD into a register in all cases.** A load instruction accesses the address space visible to the CPU; data is usually served from cache or RAM, while reading files from storage is managed by the operating system and I/O subsystem.
- **Store does not mean data has been durably written to an SSD.** Store updates memory state according to the system's memory and cache model; durable persistence requires appropriate operating system, filesystem, and storage-device mechanisms.
- **Load and store do not necessarily differ only in data direction.** They also determine access size, value extension behavior, alignment, and memory region type.
- **In a load-store architecture, an add instruction does not directly read RAM operands.** Data must be loaded into registers first.
- **The address in a load/store instruction is usually an effective address.** You must compute base + offset correctly and know whether the offset is in bytes or another unit per the ISA.
- **Endianness differs from bit ordering within arithmetic operations.** It defines the byte order of a multi-byte value in memory.
- **Load/store instructions do not automatically check array bounds.** Software and memory protection mechanisms handle related checks.

## 14. Self-Check

1. Why does a CPU usually need to load data from memory into registers before performing operations?
2. From which address does `lw t0, 8(a0)` read data, and how many bits does it put into the register in RV32I?
3. How do `lb` and `lbu` differ in how they extend the value?
4. Why does a load-store architecture require a load instruction before an add instruction when operands reside in RAM?
5. For an array of 32-bit integers, why is element A[i] typically accessed at address base + i * 4?
6. What two different problems do alignment and endianness address?
7. Why does a successful store instruction not guarantee that data has been durably written to a storage device?
8. What can happen if a load instruction accesses an invalid address or lacks read permission?
9. What must a compiler do when the number of live values exceeds the number of available registers?

When learners can answer these questions, they can explain the role of load/store, compute effective addresses, distinguish signed and unsigned loads, read basic assembly snippets, and understand how the load-store architecture organizes data flow between memory, registers, and the ALU.
