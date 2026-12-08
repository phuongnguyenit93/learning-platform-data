# Addressing Modes: Immediate, Register, Direct, and Indirect

A machine instruction does not only tell the CPU what operation to perform; it must also specify **where the operands are located**. A value may be encoded directly in the instruction, held in a register, stored at a known memory address, or accessed through an address retrieved from elsewhere. That rule for determining operand location is called an **addressing mode**.

This lesson belongs to the **Instruction Sets and Assembly** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. Understanding addressing helps you read assembly, explain how the CPU accesses registers and memory, understand how compilers emit instructions, and analyze performance and bugs in systems programs. The same addition or data load may require different instructions depending on the ISA (Instruction Set Architecture) and where the operands reside.

After this lesson, you will be able to:

- Distinguish **immediate values**, **register operands**, and **memory operands**.
- Explain direct and indirect addressing using the effective address.
- Trace memory reads when an instruction uses a pointer or a pointer to a pointer.
- Read generic assembly examples and recognize concrete RISC-V/x86 syntax.
- Distinguish base, indexed, PC-relative addressing, and common extensions.
- Avoid confusing loading an address constant with reading the data residing at that address.

## 1. Machine instructions must specify operands

An instruction typically has an **opcode** (operation code) and one or more pieces of information describing operands. For example, an add instruction can add two registers; a load instruction can read a value from memory; a compare instruction can compare a register with a constant.

Consider the concept:

```text
ADD R3, R1, R2
```

The CPU understands that it needs to add the value in R1 to the value in R2 and write the result to R3. Both source operands reside in registers.

Another instruction:

```text
LOAD R3, [0x1000]
```

According to the pseudocode notation in this lesson, the CPU reads data at memory address 0x1000 and places it into R3. Square brackets denote **accessing memory at the specified address** in this pseudocode syntax.

Addressing mode answers the question: *how does an instruction obtain an operand's value?* To answer accurately, three concepts must be distinguished:

- **Value:** the number or bit string used by the operation.
- **Address:** a specific location in the address space.
- **Effective address (EA):** the final memory address computed or retrieved to access the operand.

A register can hold an ordinary numeric value or an address. The CPU does not inherently know the meaning of bits in a register; instruction semantics decide whether they are used as data or as an address.

### 1.1. Distinguishing immediate operands and memory operands

The following two instructions have different meanings:

```text
MOV R1, #0x1000
LOAD R1, [0x1000]
```

In generic notation:

- The first instruction **places the value 0x1000 itself into R1**. There is no need to read the contents at address 0x1000.
- The second instruction **reads the data in memory at address 0x1000** and places that data into R1.

If MEM[0x1000] = 0x2A, evaluating each instruction independently from the same initial state: the first instruction leaves R1 containing 0x1000; the second leaves R1 containing 0x2A. Confusing these two operations is one of the most common mistakes when reading assembly and working with pointers.

### 1.2. Syntax depends on ISA and assembler

Names like *immediate*, *register*, *direct*, and *indirect* are conceptual classifications. Each architecture has its own instruction set and syntax:

- Some ISAs allow memory operands to appear directly in arithmetic instructions; other ISAs require loading data into registers first before computing.
- Some ISAs encode absolute addresses in a single instruction; other ISAs prefer PC-relative addressing or building addresses with instructions.
- An assembler may support **pseudo-instructions** that expand into multiple machine instructions.

Therefore, examples like LOAD R1, [R2] in this lesson are **generic assembly notation** used to explain mechanisms. When reading real code, you must identify the ISA, execution mode, assembler conventions, and operand sizes.

## 2. Immediate addressing

With **immediate addressing**, the operand value is encoded directly inside the instruction. The CPU extracts the value from the decoded instruction bits instead of reading it from a data register or a separate memory cell.

```text
LOAD R1, #25
ADD  R2, R1, #7
```

Interpretation:

1. LOAD R1, #25: loads constant 25 into R1.
2. ADD R2, R1, #7: adds R1 and constant 7 and writes the result to R2, if the ISA supports an add form with an immediate operand.

The `#` sign is a convention in some syntaxes, not a mandatory character in every assembler. Some assemblers write MOV EAX, 25, while RISC-V has the form ADDI t0, zero, 25.

### 2.1. Advantages and limitations

**Advantages**

- Avoids a separate data read from memory to fetch the constant.
- Well suited for small constants, bitmasks, offsets, or control values.
- Makes the value used by the instruction explicit.

**Limitations**

- The immediate field has finite bit width, so not every constant can be represented directly in one instruction.
- Some ISAs only support a specific set of values or encoding schemes (e.g., signed immediates, shifted values, or multi-field assembly).
- To use large constants, the assembler/compiler may emit multiple instructions to construct the value or load it from a data section.

For example, if a 12-bit immediate field is interpreted as an unsigned integer, it represents 0 to 4095. If the same 12 bits are interpreted as two's complement signed, the range is -2048 to 2047. The bit width and sign/zero-extension rules are defined by the ISA.

### 2.2. An immediate is not a memory address

An immediate can *carry a number that looks like an address*, yet the addressing mode itself is still immediate:

```text
MOV R0, #4096       ; R0 receives the value 4096
LOAD R1, [R0]       ; reads data at the address currently in R0
```

After the first instruction, R0 holds the number 4096. Only the second instruction uses that number as a memory address. To determine whether an operand is an immediate or a memory operand, look at whether the instruction takes the **value** directly from an instruction field or performs a memory access.

## 3. Register addressing

With **register addressing**, the operand resides in a CPU register specified by the instruction. The instruction encodes the register number or name; the CPU reads the value from that register.

```text
MOV R1, R2
ADD R3, R1, R2
SUB R4, R4, R5
```

Example with R1 = 12, R2 = 8:

```text
ADD R3, R1, R2
=> R3 = 12 + 8 = 20
```

No source operand read from RAM is needed. The CPU can typically access general-purpose registers faster than main memory, though actual timing also depends on pipelining, data dependencies, register type, and microarchitecture.

### 3.1. What roles do registers serve?

Registers are small, high-speed storage locations inside the CPU or tightly coupled to the execution core. Depending on the ISA, you may encounter:

- **General-purpose registers (GPR):** store integers, addresses, intermediate results, and general data.
- **Program Counter (PC):** holds the address of the next instruction according to architectural conventions.
- **Stack Pointer (SP):** typically points to the top of the thread/program stack.
- **Status/flags register:** stores flags such as zero, carry, sign, or overflow on architectures that have these flags.
- **Floating-point/vector registers:** serve floating-point, SIMD, or vector data.

When an instruction uses a register as an operand, the register's contents are used as a value. If a load/store instruction uses a register as a base address, those contents are instead interpreted as an address. **The role depends on the instruction**, not solely on the register's name.

### 3.2. Register addressing and register indirect are different

The following two forms are not the same:

```text
ADD R0, R1, R2
LOAD R0, [R1]
```

- ADD R0, R1, R2: R1 and R2 hold **values** to be added; there is no memory access to fetch operands.
- LOAD R0, [R1]: R1 holds an **address**; the CPU uses that address to read data from memory.

The second instruction is typically classified as **register-indirect addressing**, not pure register addressing.

## 4. Direct addressing

With **direct addressing**, the instruction's address field directly specifies the operand's location in memory (or an offset directly interpreted by the architecture as an address). The CPU uses that address to read or write data.

Pseudocode notation:

```text
LOAD R1, [0x1000]
STORE [0x1004], R1
```

Suppose:

```text
MEM[0x1000] = 42
MEM[0x1004] = 0
```

After LOAD R1, [0x1000], R1 receives the value 42. After STORE [0x1004], R1, the contents at address 0x1004 are written as 42.

### 4.1. Why is it called "direct"?

The operand address is determined from the address field in the instruction without first reading a pointer from another location. The access flow can be visualized as:

```text
Address bits in instruction
          |
          v
Effective address (EA)
          |
          v
Read/write memory cell at EA
```

The address field does not necessarily contain the entire final physical address. Some architectures combine the address field with a segment, base, or mapping rule; some ISAs use PC-relative addressing or relocation. The exact use of the term "direct" in textbooks can vary slightly, so rely on the definition in the ISA being studied.

### 4.2. Advantages and limitations

Direct addressing is easy to understand because the address sits right inside the instruction, making it suitable for certain global variables, fixed data regions, or memory-mapped device registers. However:

- The address field in the instruction has limited size.
- Code can be difficult to relocate if it contains absolute addresses that must be patched when loaded at a different location.
- A fixed address is inconvenient for arrays, dynamic data structures, or multiple copies of data.
- Some modern ISAs do not support general absolute memory operands in all modes; they use PC-relative addressing or construct addresses in registers.

Conceptual illustration of direct addressing in a 32-bit x86 mode (syntax depends on assembler):

```asm
; Conceptual example in 32-bit mode
mov eax, dword [0x00401000]  ; read 4 bytes at a fixed address
```

Do not use this example as-is to infer all x86-64 encoding forms: absolute addresses have encoding limits, and position-independent code typically uses RIP-relative references or constructs addresses in another way.

## 5. Indirect addressing

With **indirect addressing**, the instruction does not point to the final data directly in its address field. Instead, it identifies a location that holds **the operand's address**. The CPU must fetch that address before accessing the data.

One way to visualize it:

```text
Instruction
 |
 v
Read pointer address
 |
 v
Effective address of data
 |
 v
Read/write data
```

This concept is very close to a **pointer** in programming languages: a pointer variable stores the address of another object. Indirect addressing helps handle dynamic data structures, arrays, linked lists, function tables, and buffers.

### 5.1. Register-indirect

The operand's address resides in a register:

```text
LOAD R1, [R2]
```

If R2 = 0x2000 and MEM[0x2000] = 99, the CPU reads the data 99 into R1. The effective address is:

```text
EA = R2 = 0x2000
R1 = MEM[EA] = 99
```

Register R2 holds an address, not the value 99. This is a common pattern when compilers access data through a pointer.

### 5.2. Memory-indirect

In some architectures or instruction notations, the address field points to a memory cell storing a pointer; the CPU reads the pointer and then accesses the pointed-to address. Generic form:

```text
LOAD R1, [[0x1000]]
```

If:

```text
MEM[0x1000] = 0x3000
MEM[0x3000] = 77
```

then the CPU reads pointer 0x3000 at 0x1000, and then reads data 77 at 0x3000. The result in R1 is 77.

The double-bracket notation is only an explanatory notation; it is not universal syntax across ISAs. Many architectures do not have a single instruction supporting general memory-indirect addressing; software performs it using two loads:

```text
LOAD R2, [0x1000]   ; R2 = MEM[0x1000] = 0x3000
LOAD R1, [R2]       ; R1 = MEM[0x3000] = 77
```

### 5.3. Multi-level indirection and pointers to pointers

In C, a pointer can point to another pointer:

```c
int value = 77;
int *p = &value;
int **pp = &p;

int a = *p;    // read value through p
int b = **pp;  // through pp to p, then to value
```

Conceptually, p holds the address of value; pp holds the address of pointer variable p. When reading **pp, the program must follow two levels of indirection. A compiler may use multiple load instructions, though the instruction count and temporary storage depend on the architecture and optimization.

### 5.4. Advantages and costs

Indirect addressing is flexible: the same instruction can access different elements when the pointer register changes. It is the foundation of arrays, linked lists, dynamically allocated objects, and many data structures.

In return, each level of indirection may require an additional memory read. If the pointer address is not yet in cache, the CPU may have to wait for data from a lower-level cache or RAM. Indirect accesses depend on prior data, so they are generally harder to parallelize than multiple independent accesses. However, one cannot conclude that an addressing mode always takes a fixed number of cycles: cache, prediction, pipelining, microarchitecture, and ISA all have an effect.

## 6. Combined Example: Same Data, Four Addressing Modes

Assume byte-addressed memory and the LOAD/STORE instructions in the pseudocode example load/store a 32-bit value. Initial state:

| Location | Contents |
| --- | --- |
| R1 | 0x1000 |
| R2 | 0x2000 |
| MEM[0x1000] | 42 |
| MEM[0x1004] | 0x2000 |
| MEM[0x2000] | 99 |

Instructions:

| Mode | Pseudocode Instruction | Result |
| --- | --- | --- |
| Immediate | MOV R0, #42 | R0 receives the constant 42 |
| Register | MOV R0, R1 | R0 receives the value currently in R1, i.e., 0x1000 |
| Direct | LOAD R0, [0x1000] | R0 receives MEM[0x1000], i.e., 42 |
| Register-indirect | LOAD R0, [R1] | R0 receives MEM[R1], i.e., 42 |
| Two-level memory-indirect | LOAD R0, [[0x1004]] | Reads pointer 0x2000, then reads MEM[0x2000], i.e., 99 |

Both MOV R0, #42 and LOAD R0, [0x1000] can yield the same result R0 equal to 42, but the data paths differ: one instruction takes a constant from the instruction itself, while the other accesses memory.

### 6.1. Comparison diagram of operand fetch flows

```mermaid
flowchart TD
    I["Immediate: value is inside the instruction"] --> V["Operand value"]
    R["Register: read value from Rn"] --> V
    D["Direct: address in instruction field"] --> M["Read/write MEM[EA]"]
    G["Indirect: get address from pointer"] --> EA["Effective address"]
    EA --> M
```

The diagram summarizes how operands are fetched. With multi-level indirection, the CPU may need to read one or more additional pointers before reaching the final data.

## 7. Common Related Addressing Forms

The four groups above are foundational. In ISA documentation, you will encounter many combined forms, especially when computing array addresses, local variables, stack slots, and branches.

### 7.1. Base + displacement

The CPU adds a displacement encoded in the instruction to the base register's value:

```text
EA = Rbase + displacement
LOAD R1, [R2 + 12]
```

If R2 equals 0x1000, the effective address is 0x100C. This form is very useful for accessing fields in a struct, local variables, or elements at a fixed position relative to a pointer.

### 7.2. Indexed addressing

The address is computed from a base address and an index:

```text
EA = base + index × element_size
```

Example of an array of 4-byte integers, element at index 3 (0-based):

```text
base = 0x4000
index = 3
element_size = 4
EA = 0x4000 + 3 × 4 = 0x400C
```

Some ISAs encode the scale factor directly in the instruction; others require shift or add instructions to compute the address. One must distinguish **element index** from **byte offset**: for 4-byte elements, index 3 yields a 12-byte offset.

### 7.3. Base + index + displacement

A common general form:

```text
EA = base + index × scale + displacement
```

In x86-64, a memory operand can use base, index, scale, and displacement in a single expression. Intel syntax example:

```asm
mov eax, DWORD PTR [rbx + rcx*4 + 8]
```

The instruction reads a 32-bit value at address RBX + RCX × 4 + 8. This is an example of base-indexed with displacement; the final address is still computed before accessing memory.

### 7.4. PC-relative

The target address is computed from PC and a displacement:

```text
EA or target = PC + displacement
```

The PC-relative form is commonly used for conditional branches, unconditional branches, or accessing data near the instruction's location. It supports position-independent code and reduces the need to encode full absolute addresses. Whether PC points to the current instruction, the next instruction, or another specific point depends on the ISA.

### 7.5. Stack addressing

The stack is typically accessed via the **Stack Pointer (SP)** and sometimes the **Frame Pointer (FP)**. For example, a local variable may sit at a negative offset relative to FP in a specific stack convention:

```text
LOAD R1, [FP - 8]
```

This is a base + displacement form, where FP serves as the base register. PUSH/POP instructions or dedicated stack instructions may update SP implicitly. The stack typically holds return addresses, saved registers, local variables, and temporary data; the exact layout is determined by the ABI, compiler, and ISA.

### 7.6. Auto-increment and auto-decrement

Some ISAs support updating the pointer simultaneously with the memory access:

- **Post-increment:** uses the current address and then increments the pointer.
- **Pre-decrement:** decrements the pointer first and then performs the access.

Model:

```text
LOAD R0, [R1]+     ; R0 = MEM[R1], then R1 = R1 + size
LOAD R0, -[R1]     ; R1 = R1 - size, then R0 = MEM[R1]
```

This is only illustrative notation; syntax and support depend on the ISA. `size` is the operand size in bytes in a byte-addressed model. These forms are useful when traversing arrays or stacks, but you must clearly understand the update order to avoid off-by-one element errors.

## 8. Examples on Concrete ISAs

### 8.1. RISC-V: immediate, register, and base + offset

RISC-V is a load/store ISA: standard integer operations work on registers; separate load/store instructions access memory. RV32I example:

```asm
addi t0, zero, 25    # t0 = 25 (immediate)
addi t1, zero, 7     # t1 = 7
add  t2, t0, t1      # t2 = t0 + t1 (register)

lw   t3, 12(s0)      # t3 = word at address s0 + 12
sw   t3, 16(s0)      # write word from t3 to address s0 + 16
```

Explanation:

- ADDI uses a signed immediate in the instruction.
- ADD takes two operands from registers.
- LW computes the effective address from base register S0 plus a 12-byte offset, then loads one word.
- SW computes the address similarly and writes a word to memory.

Base RISC-V does not have a load instruction with an arbitrary direct absolute address like the pseudocode notation LOAD R1, [0x1000]. The assembler may provide a pseudo-instruction such as LA to build a symbol's address using an appropriate sequence of instructions, after which LW/SW accesses it via a register. Therefore, one should not call every base + offset form direct addressing: the effective address here depends on the value of the base register.

### 8.2. x86-64: register, immediate, RIP-relative, and indirect

Example in Intel syntax:

```asm
mov eax, 42                    ; immediate: EAX = 42
mov ebx, eax                   ; register: EBX = EAX
mov ecx, DWORD PTR [rbx]       ; register-indirect: read at address in RBX
mov edx, DWORD PTR [rbx+8]     ; base + displacement
mov esi, DWORD PTR [rip+value] ; RIP-relative data reference
```

In memory operands, square brackets denote memory access. DWORD PTR indicates a 4-byte size in Intel assembler syntax; it is not a separate addressing mode. RIP-relative computes the data address from the instruction's location according to x86-64 rules, commonly used for position-independent code.

### 8.3. A C example and how a compiler can use indirection

```c
int read_item(const int *array, unsigned index) {
    return array[index];
}
```

The expression array[index] is conceptually equivalent to *(array + index). The compiler needs to compute the element address from the base pointer and the index multiplied by the element size, then load the value. On one ISA, that computation may sit directly inside the addressing mode; on another ISA, the compiler constructs the address using one or more arithmetic instructions before the load.

The key when reading machine code is to trace:

1. Which register holds the base pointer?
2. How is the index multiplied by the element size?
3. Where is the offset added?
4. Which instruction actually reads memory?
5. Which register receives the result?

## 9. Comparing the Four Main Modes

| Addressing Mode | Where is the operand fetched from? | Does it access data memory? | Generic Notation Example |
| --- | --- | --- | --- |
| Immediate | Value field in the instruction | No RAM read needed to fetch the operand | ADD R1, R2, #5 |
| Register | Specified register | No RAM read needed for the operand | ADD R1, R2, R3 |
| Direct | Address stated directly in the instruction | Yes, reads/writes at that address | LOAD R1, [0x1000] |
| Indirect | A location holding the address of the data | Yes; may need a pointer read before reading the data | LOAD R1, [R2] |

### 9.1. Quick identification tips

- Seeing a constant placed as an operand without memory-access notation: usually **immediate**.
- Seeing a register name as an operand: usually **register**.
- Seeing a fixed memory address encoded directly in the instruction: may be **direct** per the textbook model.
- Seeing a register or memory cell holding an address and using that address to read/write data: **indirect**.
- Seeing a base/index/displacement expression: compute EA first, then see whether the instruction uses EA to access memory or as a branch target.

Syntax clues are only hints. You must consult the ISA documentation to know the exact meaning of `#`, brackets, symbol operands, and how the assembler encodes them.

## 10. Impact on Performance and Program Design

Addressing modes affect instruction size, number of memory accesses, and pipeline utilization:

- Small immediates often avoid a separate data load, whereas large constants may require multiple instructions or a load.
- Register operands generally avoid RAM accesses for source data and are favorable for arithmetic operations.
- Direct addressing can be simple when accessing fixed data regions, but absolute addresses can make code hard to relocate or share.
- Indirect addressing is flexible for dynamic data, but creates address dependencies and can add memory reads.
- Base/indexed addressing helps access arrays and structs efficiently; how the ISA encodes offsets/scales determines how many instructions are needed.

Performance should not be judged solely by the name of an addressing mode. On modern CPUs, data may reside in L1/L2/L3 cache; a load from cache can be much faster than RAM, and multiple instructions can execute out of order. Conversely, dependent pointer chains can force the CPU to wait on each load. You must inspect actual assembly, data, cache behavior, and measurements on the target platform.

### 10.1. Correctness, size, and alignment

When reading/writing memory operands, in addition to EA, you must check:

- **Access size:** byte, halfword, word, doubleword, or vector.
- **Alignment:** some ISAs or access types require addresses to be divisible by specific boundaries; other ISAs support unaligned accesses with specific costs or restrictions.
- **Valid range:** EA must lie within mapped memory and the process must have access permissions.
- **Data type and signedness:** the same bit string may be interpreted as signed/unsigned or as another type.
- **Memory ordering:** in multithreaded/I/O programs, load/store ordering is also governed by the memory model and synchronization mechanisms.

An invalid pointer can cause an indirect instruction to read an invalid memory region, triggering an exception/page fault or a security bug. Addressing itself does not verify that the object a pointer points to is still alive or has the right type.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "MOV R1, #0x1000 reads memory cell 0x1000." | Immediate loads the value 0x1000 into R1; a memory-access instruction is required to read the contents at that address. |
| "Registers always hold addresses." | Registers simply hold bits; the instruction determines whether they are data, addresses, masks, or control values. |
| "Register and register-indirect are the same." | Register uses the register's contents as a value; register-indirect uses the register's contents as an address to access memory. |
| "Direct addressing always contains the full physical address in the instruction." | The address field may be combined with segments, relocations, or architectural rules; naming depends on the ISA definition. |
| "Every ISA has the syntax LOAD R1, [R2]." | That is generic notation; actual syntax and instructions vary by ISA/assembler. |
| "Indirect addressing is always slower by a fixed number of cycles." | Cost depends on cache, pipeline, microarchitecture, data dependencies, and access type. |
| "Base + offset is direct addressing." | EA is computed from a base register and displacement; this is usually a combined/base-indirect form, depending on textbook classification. |
| "A single dereference is always safe." | A pointer can be null, invalid, past its lifetime, or point to an unpermitted region. |

## 12. Self-Check Questions

**Question 1.** If R2 holds 0x2000 and MEM[0x2000] = 55, what value does the pseudocode instruction LOAD R1, [R2] put into R1?

**Answer:** 55. R2 provides the effective address 0x2000; the instruction reads the data at that address.

**Question 2.** Does MOV R1, #0x2000 read RAM at 0x2000?

**Answer:** No. It loads the constant 0x2000 into R1. To read RAM, there must be a load operation with the corresponding address.

**Question 3.** A pointer variable p holds address 0x3000. What is the difference between using p as a numeric value and using *p in C?

**Answer:** p is the address value 0x3000; *p accesses the object stored at that address (provided the pointer is valid and of the right type).

**Question 4.** An array consists of 4-byte elements with base 0x4000. What is the address of the element at index 5?

**Answer:** 0x4000 + 5 × 4 = 0x4014.

**Question 5.** Why can we not say that every instruction using an immediate can load any 32/64-bit constant in a single instruction?

**Answer:** The immediate field has finite bit width and encoding defined by the ISA. Large constants may require multiple instructions, field assembly, or loading from memory.

**Question 6.** In a chain of two dereferences, if the first pointer load is wrong, what can happen?

**Answer:** The effective address in the subsequent load may be wrong or invalid, leading to an exception/page fault, reading wrong data, or a memory-safety vulnerability.

## Key Takeaways

**Immediate** takes the value from the instruction itself; **register** takes the value from a register; **direct** uses the address stated in the instruction to access memory; **indirect** obtains the operand address from a pointer or intermediate location. The core distinction is whether the CPU is fetching a **value** or fetching an **address to continue accessing**.

When reading an assembly instruction, identify the opcode, the location of each operand, how the effective address is computed, the data size, and the number of memory accesses. Then cross-check the syntax against the specific ISA. This approach connects the instruction set with registers, memory, pointers, compilers, and systems program performance.
