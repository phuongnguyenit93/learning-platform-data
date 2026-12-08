# Machine Instruction Structure, Opcodes, and Operands

## 1. Why understand machine instruction structure?

A CPU executes programs by processing instructions encoded as bits. Each instruction describes an operation the processor can perform, such as adding two values, reading data from memory, writing a result to memory, or redirecting the control flow. The bit sequence representing an instruction is **machine code**; a more human-readable symbolic notation is **assembly** language.

To explain how a program runs, we need to know what operation the CPU recognizes, where it gets its data, where it writes its results, and how it determines the next instruction. Those questions are answered by machine instruction structure, opcodes, and operands.

In Computer Science System Foundations, this topic connects binary representation and digital logic to the operation of the CPU, registers, and memory. It also helps us understand how a compiler turns source code into executable instructions, why two CPU architectures can use different instruction sets, and why instruction choices affect program performance.

## 2. Instruction Sets and Instruction Set Architecture

An **Instruction Set** is the set of machine operations defined by a processor architecture, along with their encoding and semantics. An instruction set is commonly referred to as an **ISA** (Instruction Set Architecture).

The ISA is the contract interface between software and the processor. It specifies what software can rely on, such as:

- Arithmetic, logic, bit-shift, data load and store, comparison, and branch instructions.
- The number, names, and roles of registers accessible to a program.
- Data sizes and how signed or unsigned data is interpreted.
- Addressing modes used to specify operands.
- How instructions are encoded into bits and how architectural state is updated.

One ISA can be implemented by many different microarchitecture designs. For example, two CPUs supporting the same ISA may have different numbers of pipeline stages, branch predictors, cache memories, and execution units. Software still sees the same instruction contract, even though performance and internal hardware organization differ.

Some common ISA families:

| ISA Family | General Characteristics | Example Environments |
|---|---|---|
| x86-64 | ISA family with a long history, many instruction forms, and variable-length encoding | Personal computers, servers |
| ARM/AArch64 | ISA family widely used in mobile devices and increasingly common in servers and personal computers | Phones, tablets, servers |
| RISC-V | Open ISA, modular design with a base instruction set and extensions | Microcontrollers, embedded systems, research, and computers |

The names RISC and CISC describe historical instruction set design philosophies. They are useful for recognizing trends, but are not enough to conclude whether a modern CPU is fast or slow. Performance also depends on microarchitecture, manufacturing technology, memory, compiler, and program characteristics.

## 3. What does a machine instruction contain?

Conceptually, a machine instruction typically specifies:

1. **Operation to perform**: add, subtract, AND, load, store, compare, jump...
2. **Source operands**: input data or where to obtain the data.
3. **Destination operand**: where to place the result, if the operation produces a result.
4. **Auxiliary information**: data size, execution condition, addressing mode, or opcode extensions.

Not every instruction has all of these components. An instruction may have no explicit operands, one operand, or multiple operands. Some architectures define implicit operands, such as a counter register or status flags.

RISC-V assembly example:

```asm
add x5, x6, x7
```

This instruction adds the contents of register `x6` and register `x7`, then writes the result into register `x5`. Its meaning can be expressed at an abstract level as:

```text
x5 ← x6 + x7
```

In this notation, `add` is the operation name; `x6` and `x7` are source operands; `x5` is the destination operand. The arrow represents updating the register state, not an assignment statement in a high-level programming language.

### 3.1. Operation code (opcode)

An **opcode** (operation code) is the bit field that helps the processor identify the operation group requested by the instruction. When the instruction decoder reads the opcode, it determines how to interpret the remaining fields and which actions need to be controlled.

Some common operation groups:

| Group | Example Mnemonics | Meaning |
|---|---|---|
| Arithmetic | `add`, `sub`, `mul` | Integer or floating-point arithmetic depending on the ISA and extensions |
| Logic and bitwise | `and`, `or`, `xor`, `sll` | Perform logical operations or bit shifts |
| Data transfer | `lw`, `sw`, `mov` | Read data from memory, write data to memory, or move data |
| Comparison and control | `beq`, `bne`, `jal` | Conditional branching or transferring control flow |
| System | `ecall`, privileged instructions | Request system services or manipulate privileged state, depending on the ISA |

A mnemonic such as `add` is a human-readable assembly symbol. The actual opcode is one or more bit fields in machine code. In some ISAs, the primary opcode only identifies an instruction group; other fields such as `funct3` and `funct7` further distinguish the specific operation. Therefore, one should not assume that every mnemonic always corresponds to an independent opcode with the same encoding across all architectures.

### 3.2. Operands

An **operand** is the data used by an instruction or the location from/to which the instruction reads/writes data. Depending on the ISA, an operand can be:

- **Register**: the name of a CPU register, for example `x6`.
- **Immediate constant** (immediate): a value encoded directly in the instruction, for example `12`.
- **Memory location**: an address or an address computed from a base register and an offset.
- **Implicit operand**: a location or value predefined by the ISA that the instruction does not need to write out in syntax.

Example:

```asm
addi x5, x6, 12
```

This instruction adds the immediate value `12` to the contents of `x6` and writes the result to `x5`. The number `12` is part of the instruction's own information; the CPU does not need to read it from a separate data cell in memory.

Compare with:

```asm
lw x5, 12(x6)
```

This instruction computes the effective address as the contents of `x6` plus offset `12`, reads a data word from memory at that address, and places the data into `x5`. Here `12` is still an immediate constant, but the expression `12(x6)` describes how to compute a memory address. The loaded value is the contents at the effective address, not the number `12` itself.

## 4. Encoding Fields and Instruction Formats

For the CPU to decode an instruction, the ISA specifies the positions and meanings of bit fields. A format may contain an opcode, register numbers, function fields, and immediate fields. The size and position of fields depend on the ISA as well as the instruction type.

In base RISC-V RV32I/RV64I, many instructions are 32 bits long and use several common formats:

| Format | Key Fields | Typically Used For |
|---|---|---|
| R-type | `opcode`, `rd`, `funct3`, `rs1`, `rs2`, `funct7` | Register-to-register operations |
| I-type | `opcode`, `rd`, `funct3`, `rs1`, `imm[11:0]` | Immediate constants, data loads, certain control instructions |
| S-type | `opcode`, `funct3`, `rs1`, `rs2`, parts of `imm` | Data stores |
| B-type | `opcode`, `funct3`, `rs1`, `rs2`, parts of `imm` | Conditional branches |
| U-type | `opcode`, `rd`, `imm[31:12]` | Loading wider immediate constants |
| J-type | `opcode`, `rd`, parts of `imm` | Program-counter-relative jumps |

The fields `rs1` and `rs2` typically indicate source registers; `rd` indicates the destination register. The field names and bit-packing layout are RISC-V conventions, not a universal format across all ISAs.

Example illustrating the RISC-V R-type format:

```text
31       25 24    20 19    15 14  12 11     7 6       0
+----------+--------+--------+------+--------+---------+
|  funct7  |  rs2   |  rs1   |funct3|   rd   | opcode  |
+----------+--------+--------+------+--------+---------+
```

For the instruction `add x5, x6, x7`, the fields have the values:

| Field | Binary Value | Meaning |
|---|---:|---|
| `funct7` | `0000000` | Selects operation variant |
| `rs2` | `00111` | Register `x7` |
| `rs1` | `00110` | Register `x6` |
| `funct3` | `000` | Sub-function code |
| `rd` | `00101` | Register `x5` |
| `opcode` | `0110011` | Register-operation instruction group |

Concatenating the fields in the order above forms the 32-bit machine code:

```text
0000000 00111 00110 000 00101 0110011
00000000011100110000001010110011
0x007302B3
```

This is a concrete example showing how assembly and machine code relate: assembly names the operation and operands, while the encoder maps them into bit fields according to ISA rules.

### 4.1. Instruction Length and Encoding

Not every ISA uses instructions of the same length. Base RISC-V typically uses 32-bit instructions, while also having a 16-bit compressed instruction extension. x86-64 uses variable-length encoding, so the decoder must determine instruction boundaries before fully interpreting the fields.

Instruction length affects code density, instruction boundary detection, decoder design, and how the CPU fetches instructions from memory. Shorter instructions can reduce code size; simple, regular formats can support efficient decoding. However, the actual impact depends on the CPU design and the program.

## 5. Operand Addressing Modes

An **addressing mode** specifies how an instruction identifies an operand. The same operation can use data taken from a register, from an immediate constant, or from memory, depending on the instruction set.

| Addressing Mode | How the Operand Is Determined | Illustrative Example |
|---|---|---|
| Register | Takes the value directly from a register | `add x5, x6, x7` |
| Immediate | The value resides in the instruction's immediate field | `addi x5, x6, 12` |
| Base + offset | Effective address = base register + offset | `lw x5, 12(x6)` |
| PC-relative | Target address is computed relative to PC per ISA rules | `beq x5, x6, label` |
| Implicit | The ISA itself defines the operand | Certain stack or flag operations in specific ISAs |

Some ISAs also have direct, indirect, indexed, or multi-register combined addressing. Syntax and support vary across architectures.

### 5.1. Effective Address

With a base + offset load instruction, the CPU computes the effective address before accessing memory:

```asm
lw x5, 12(x6)
```

If `x6` holds address `0x1000`, the effective address is `0x100C`. The CPU reads a 32-bit word at that address according to the semantics of `lw` in RISC-V, then writes the loaded value into `x5` (in RV64I, the value is sign-extended as specified by the instruction).

The offset in the instruction is an immediate value whose bit width is limited by the format. Therefore, compilers commonly combine a base register with an offset to access array elements, local variables, or fields of a data structure.

## 6. Selected Instruction Groups and How to Read Assembly

The examples below use RISC-V syntax. The goal is to identify the operation, data sources, and result destination.

### 6.1. Arithmetic and Logic

```asm
add  x5, x6, x7     # x5 = x6 + x7
sub  x8, x5, x7     # x8 = x5 - x7
and  x9, x6, x7     # bitwise AND
or   x10, x6, x7    # bitwise OR
xor  x11, x6, x7    # bitwise XOR
slli x12, x6, 2     # logical left shift x6 by 2 bits
```

Arithmetic and logic instructions typically read operands from registers and write results back to registers. A 2-bit left shift is equivalent to multiplying by four in some arithmetic cases, but data type, register width, and overflow must be considered before applying that interpretation.

### 6.2. Data Load and Store

```asm
lw x5, 0(x6)        # read a word from memory into x5
sw x5, 4(x6)        # write the word in x5 out to memory
```

A `load` instruction brings data from memory into a register. A `store` instruction writes data from a register out to memory. These are common operations when a program accesses variables, arrays, structures, and data regions on the stack.

In RISC-V, `lw` loads a 32-bit word and `sw` stores a 32-bit word. Instructions such as `lb`, `lh`, `ld`, `sb`, `sh`, or `sd` have size and data-extension rules corresponding to the ISA and XLEN mode. One should not infer access size solely from a variable name in source code; one must examine the machine instruction and data type chosen by the compiler.

### 6.3. Branching and Changing Control Flow

```asm
beq x5, x6, equal   # if x5 == x6, jump to equal
addi x7, x7, 1      # next instruction if not taken
equal:
    addi x8, x8, 1
```

The `beq` instruction compares two registers and updates the program counter (PC) according to the result. If the condition is true, the CPU continues at the target address; if false, the CPU continues sequentially. Labels such as `equal` are symbols for the assembler and are replaced with the appropriate offset or address when generating machine code.

In RISC-V, `beq` does not rely on a general comparison flags register; the condition is determined directly from the two operands. Other ISAs may use status flags updated by a preceding instruction.

## 7. From Source Code to Machine Instructions

A compiler transforms a high-level program into a sequence of operations suited to the target ISA. Depending on the toolchain, the process typically includes parsing source code, generating an intermediate representation, optimization, instruction selection, register allocation, and then emitting assembly or machine code. The assembler encodes assembly into machine code; the linker combines code units and resolves references between them to create a loadable program.

C code example:

```c
int sum(int a, int b) {
    return a + b;
}
```

A RISC-V assembly snippet can express the addition according to the parameter-passing convention of the compilation environment:

```asm
add a0, a0, a1
ret
```

In the common RISC-V calling convention, `a0` and `a1` receive the two parameters, and `a0` holds the return value. `ret` is a pseudo-instruction, typically expanded by the assembler into an indirect jump through the return address register. The exact generated code can vary by ABI, compiler flags, and optimization context.

One line of source code can produce multiple machine instructions; conversely, the compiler can merge, reorder, or eliminate operations while still preserving observable behavior under language rules. Consequently, there is no fixed one-to-one relationship between C statements and machine instructions.

## 8. How does the CPU use instruction structure?

At a high level, the CPU repeats the fetch, decode, and execute cycle. The CPU fetches instruction bytes at the address specified by PC, decodes the opcode and operand fields, reads the required operands, performs the operation, and then updates registers, memory, or PC according to the instruction's semantics.

```mermaid
flowchart TD
    A["PC specifies instruction address"] --> B["Fetch instruction from memory"]
    B --> C["Decode opcode and fields"]
    C --> D["Read operands"]
    D --> E["Perform operation or compute address"]
    E --> F["Write result and update PC"]
    F --> A
```

This is a conceptual model. Modern CPUs typically overlap multiple stages of multiple instructions using pipelining; they can also execute out of order and perform branch prediction. Those techniques change internal organization but must preserve the architectural behavior specified by the ISA.

For example, when the CPU executes `lw x5, 12(x6)`, the decoder identifies it as a load instruction and determines the base register `x6`, offset field `12`, and destination register `x5`. The hardware computes the effective address, requests the data from the memory system, and updates `x5` when the data is ready. If the data is not in cache, the CPU may have to wait for an access to a slower memory level. Thus, instruction structure is the meeting point between the ISA and the memory hierarchy.

## 9. Why does instruction structure affect performance?

A program can perform the same work using different instruction sequences. Instruction count, degree of data dependency, branch predictability, number of memory accesses, and ability to exploit parallelism all affect execution time.

Some factors to consider:

- **Instruction count and code size**: more instructions can increase decoding and instruction-fetch work; longer code can also put pressure on the instruction cache.
- **Memory accesses**: loading/storing data usually has different latency than register-only operations. Cache misses can force instructions to wait for a long time.
- **Data dependencies**: if a subsequent instruction needs the result of a preceding instruction, the CPU may have to stall or use data forwarding mechanisms.
- **Branching**: hard-to-predict branches can force the pipeline to discard speculatively executed work.
- **Parallelism**: independent instructions can execute concurrently if the CPU has sufficient resources and no dependencies are violated.

Performance cannot be evaluated simply by counting assembly lines or looking at a single opcode. One must consider CPU architecture, input data, memory system, compiler, and measurements on real workloads.

## 10. Distinguishing Easily Confused Concepts

| Concept | Meaning | Example |
|---|---|---|
| ISA | Specification of the instruction set and architectural state visible to software | RV64I, AArch64, x86-64 |
| Microarchitecture | How a specific CPU implements an ISA | Pipeline, cache, branch predictor |
| Machine code | Sequence of bits/bytes encoding instructions per the ISA | `0x007302B3` |
| Assembly | Way of writing instructions using mnemonics and operands | `add x5, x6, x7` |
| Opcode | Code field identifying the operation or operation group | `0110011` in the R-type example |
| Operand | Data or location used by an instruction | `x6`, `x7`, `12` |
| Immediate | Constant value encoded directly inside the instruction | `12` in `addi x5, x6, 12` |
| Effective address | Memory address computed from addressing components | `x6 + 12` in `lw x5, 12(x6)` |

An opcode is not the entire instruction. A complete instruction also requires other fields to specify registers, immediate constants, conditions, or interpretation rules. Likewise, an immediate operand is not necessarily a memory address; it may be a number to add, a bitmask, an offset, or another parameter depending on the instruction.

## 11. Self-Check

1. In `add x5, x6, x7`, which operands does the instruction read and where does it write the result?
2. In `addi x5, x6, 12`, why is `12` called an immediate constant?
3. Given `lw x5, 12(x6)` and `x6 = 0x1000`, what is the effective address? What data is written into `x5`?
4. How do the opcode and auxiliary function fields work together to specify an operation?
5. Why can two CPUs supporting the same ISA still have different performance?

**Answer hints:** The `add` instruction reads `x6`, `x7` and writes the sum to `x5`; `12` is embedded directly in the `addi` instruction encoding; the effective address in the load example is `0x100C`, and `x5` receives the memory contents at that address; the opcode can identify the instruction group while auxiliary fields select the specific variant; performance also depends on microarchitecture, cache, pipeline, branch prediction, and workload characteristics.

## 12. Conclusion

Machine instruction structure describes how an operation is represented as bit fields for the CPU to decode and execute. The opcode identifies the operation or operation group; operands specify the data and locations used by the instruction; the instruction format specifies how this information is encoded. When you can read assembly and relate it to machine code, you can trace data flowing through registers and memory, understand control flow, and explain how the compiler and CPU cooperate to run a program.
