# Machine Instructions, Instruction Sets, and the Role of Assembly

When writing `total = a + b`, a programmer is describing a computation at the high-level language level. The processor does not directly "understand" Python, C, or Java syntax in the ordinary sense. For the program to run on hardware, there must be an **execution mechanism**: compilation to machine code, interpretation, just-in-time compilation, or a combination thereof. At the layer closest to the hardware interface, a program is described in **machine instructions** defined by a processor architecture.

For instance, an addition might require bringing operands into registers, performing the addition, and writing the result back to a storage location. However, **not every language compiles the same way**, and even the same program can produce different machine code depending on CPU architecture, optimization flags, ABI, and runtime.

This lesson belongs to the **Computers and Execution** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. We will connect algorithmic thinking, binary representation, data structures, and complexity with how a program passes through a compiler, assembler, linker, and OS loader to ultimately become behavior on the CPU, memory, and devices.

## Learning objectives

After this lesson, you will be able to:

1. Explain what a **machine instruction** is and why **machine code** differs from assembly text.
2. Distinguish **ISA (Instruction Set Architecture)** from **microarchitecture** and software using the ISA.
3. Identify conceptual components: **PC, registers, ALU, memory, condition flags, jump instructions, and control unit**.
4. Read load–store, arithmetic, comparison, branching, function call, and return instructions at a conceptual level.
5. Analyze a **hypothetical 16-bit ISA**: decode opcodes, operand fields, bytes, immediates, and trace execution.
6. Correctly state the roles of the **assembler, compiler, linker, loader, ABI**, and executable code.
7. Explain why the same algorithm can run on multiple ISAs yet **does not directly share the same machine-code bytes**.
8. State the limits of inferring performance from instruction count, instruction length, or "RISC/CISC" labels.
9. Connect machine instructions to **memory protection, syscalls, caches, pipelines, atomicity, and security**.
10. Self-test knowledge through reading instruction encodings, tracing programs, and identifying common pitfalls.

## 1. The big picture from problem to machine instructions

Implementation can span multiple layers:

~~~mermaid
flowchart TD
    A["Problem and specification"] --> B["Algorithms, data structures"]
    B --> C["High-level source code"]
    C --> D["Compiler / interpreter / JIT"]
    D --> E["Machine code and/or bytecode"]
    E --> F["Loader, runtime, and operating system"]
    F --> G["CPU executes per ISA"]
    G --> H["Registers, memory, I/O, and results"]
~~~

This is a **conceptual diagram**, not a mandatory path for all systems:

- C/C++ programs can typically be **compiled** into object files, **linked** into an executable or library, and run under OS coordination.
- Python in a common implementation like CPython typically processes source code into **bytecode and a virtual machine**. Those bytecodes are **not** CPU ISA machine code.
- Modern JavaScript runtimes can **interpret, emit machine code via JIT, and optimize at multiple tiers**.
- Programs running on virtual machines, embedded devices, or WebAssembly follow different execution paths.

**Common thread:** in CPU-based systems, the work actually executed by the CPU must ultimately follow the CPU's ISA; however, not every high-level program is translated upfront into a fixed sequence of native instructions before running.

### 1.1. Who is responsible for what?

| Layer | Primary role | What it does not guarantee on its own? |
| --- | --- | --- |
| Specification | Defines what result must be correct | Does not specify individual CPU instructions |
| Algorithm | Describes how to solve the problem | Lacks ISA bit encoding |
| High-level language | Expresses control, data, functions | Not one line per instruction |
| Compiler/interpreter/runtime | Maps or implements program semantics | Does not prove business logic is correct |
| ISA | Specifies operation set and architectural state | Does not dictate every internal hardware detail |
| Microarchitecture | Implements ISA via circuits, caches, pipelines, etc. | Does not replace the ISA contract |
| Operating system | Manages processes, memory, permissions, I/O | Not required on every microcontroller |

## 2. What is a machine instruction?

A **machine instruction** is an operation defined at the **ISA level**: the processor knows how to recognize the instruction's encoding and perform the specified architectural effect. Common groups of operations include:

- Moving data between registers and memory.
- Arithmetic or bitwise logic computations.
- Comparing values or evaluating conditions.
- Changing control flow: jumping, calling functions, returning.
- Performing synchronization or privileged operations when permitted.

**Machine code** is the bit/byte representation of those instructions, along with required data and metadata in a specific format.

**Assembly language** is a **more human-readable symbolic notation** for ISA operations, such as instruction names `ADD`, `LOAD`, register `R1`, label `loop`. An **assembler** converts assembly text into corresponding machine encodings and can generate information for the linker.

### 2.1. One instruction does not mean one high-level statement

~~~c
int add_two(int a, int b) {
    return a + b;
}
~~~

This C snippet has a single-line body, yet its actual implementation can vary depending on:

- Target ISA and parameter-passing conventions.
- Compiler optimization level.
- Whether data is already in registers or must be fetched from the stack/memory.
- Whether the function is called separately or **inlined** into the caller.
- Data types, overflow behavior, and language guarantees.

Thus there is no rule that "each line of C maps to exactly one machine instruction".

### 2.2. Binary does not mean you only see the characters 0 and 1

An executable file is a sequence of **bytes**, often displayed in **hexadecimal** for readability. For example, `0xA5` corresponds to `1010 0101` in binary. The byte `0xA5` only means "which instruction" once we know the **ISA, execution mode, and decoding context**.

The exact same byte sequence can be valid instructions in one ISA, yet data or invalid instructions in another ISA.

## 3. Architectural state of the CPU: what instructions affect

When describing an ISA, we care about the state visible to programs:

- **PC/IP (Program Counter / Instruction Pointer):** identifies the next instruction location per ISA rules.
- **General-purpose registers:** hold operands, addresses, or temporary results.
- **Special registers:** control status, flags, stack pointer, and other architectural values, depending on the ISA.
- **Addressable memory:** holds instructions or data; reads/writes have address, permission, and alignment constraints.
- **Privilege and system state:** user/kernel mode, memory protection configuration, certain control registers.

### 3.1. Registers differ from RAM

CPU registers are architectural state directly referenced by instructions; the number of registers is usually quite limited compared to memory capacity. RAM stores data and programs at a larger scale, usually accessed through caches and the memory subsystem.

In a load/store ISA, addition typically takes operands from **registers**, while operating on data in RAM requires a **load** instruction first. Do not assume all ISAs allow adding two RAM cells directly; operand rules differ across ISAs.

### 3.2. ALU and control unit

The **ALU (Arithmetic Logic Unit)** performs many arithmetic/logic operations. The **control unit** and related components orchestrate decoding, moving data, updating PC, accessing memory, and handling special conditions.

Minimal diagram:

~~~mermaid
flowchart LR
    PC["PC"] --> F["Fetch instruction"]
    F --> D["Decode"]
    D --> R["Register operands"]
    R --> ALU["ALU / execute"]
    ALU --> WB["Write result"]
    WB --> R
    D --> M["Load/store memory"]
    M --> WB
    D --> N["Next PC / branch"]
    N --> PC
~~~

Modern CPUs can decode multiple instructions simultaneously, speculate branch directions, execute micro-operations, and reorder internal execution. The diagram above only describes **logical meaning**, not the clock-by-clock operation of every CPU.

## 4. The fetch–decode–execute cycle at the model level

In a simple CPU model, one step might proceed as follows:

1. **Fetch:** read the instruction encoding at the PC location.
2. **Decode:** identify the opcode and operand fields.
3. **Read operands:** retrieve register values, immediates, or memory data.
4. **Execute:** perform the operation or evaluate the condition.
5. **Writeback/commit:** update permitted architectural state.
6. **Update PC:** advance to the next instruction or branch target.

Hypothetical example:

~~~text
PC = 10
Instruction = ADD R1, R2
R1 = 7, R2 = 5

Execution:
    R1 <- R1 + R2
    R1 becomes 12
    PC advances to next instruction location per ISA
~~~

This description does not tell us **how many nanoseconds** the instruction takes, or whether there was a cache miss or pipeline stall. Those are questions of microarchitecture and execution environment.

### 4.1. PC usually holds an address, though the unit must be stated clearly

In real ISAs, PC typically represents an **instruction address** in the CPU's address space, with specific alignment rules and instruction sizes. In our lesson's toy model, we will use an **instruction index** for easy tracing; this is a choice of the model, **not a general rule of x86-64, AArch64, or RISC-V**.

### 4.2. Fetch does not always read directly from RAM

On modern CPUs, fetch typically interacts with the **instruction cache** and address translation mechanisms, while load/store instructions use a data path that may go through other cache levels. Main memory is not necessarily accessed directly for every instruction or every addition.

## 5. ISA: the contract between machine-level software and the processor

An **Instruction Set Architecture (ISA)** is the specification of the architectural interface on which machine code relies. Depending on the ISA and its extensions, it specifies things such as:

- The set of program-visible registers.
- Instructions and semantics of each opcode.
- Operand types and addressing modes.
- Instruction format, length, and encoding.
- Data sizes and arithmetic operations.
- Handling of exceptions, traps, and certain system state.
- Memory model rules and synchronization operations where applicable.
- Extensions or optional features.

It is a **behavioral contract**, not just a list of instruction names.

### 5.1. Machine code is tied to an ISA

A file containing x86-64 instructions will not run natively as AArch64 code on its own. To run properly, you need either:

- A CPU supporting that ISA and required extensions; **or**
- An **emulator/translator** layer implementing the target ISA semantics on another environment.

Even when the CPU supports the ISA, the program must still match the **operating system, executable format, ABI, libraries, and permissions**. "Same ISA" does not automatically mean "every executable runs on every machine".

### 5.2. ISA and microarchitecture differ

| ISA | Microarchitecture |
| --- | --- |
| Defines the **architectural output** of an instruction | Defines **how hardware implements** those instructions |
| Software-visible registers/instructions | Pipelines, caches, branch predictors, execution units |
| Functional compliance specification | Determines most performance/power characteristics |
| Example: RISC-V base ISA and extensions | Example: two different core designs running compatible RISC-V code |

Two CPUs can implement the exact same ISA yet have very different latencies, throughput, power draw, and cache sizes. Thus **one ISA does not correspond to a single CPU design**.

## 6. Opcodes, operands, and binary encoding

Machine instructions typically contain:

- **Opcode:** code identifying the operation type.
- **Register identifiers:** select source/destination registers.
- **Immediate:** a numeric value encoded right inside the instruction.
- **Addressing mode:** where the operand comes from or how the address is computed.
- **Condition/variant fields:** depending on the ISA.

Imaginary example:

~~~text
ADD R1, R2
 ^  ^   ^
 |  |   +-- Source register
 |  +------ Destination register, also an operand
 +--------- Operation name
~~~

The **assembler** knows the encoding rules, such as which opcode corresponds to `ADD` and which register code corresponds to `R1`. However, **assembly text is not machine-code bytes** until assembled by an assembler for the exact ISA.

### 6.1. Immediates differ from data in RAM

~~~text
LDI R0, 42       ; Load constant 42 encoded in the instruction
LOAD R0, [42]    ; Read byte at data address 42
~~~

These two lines are syntax from the **hypothetical ISA** defined below. They are **not equivalent**:

- `42` in `LDI` is a **value**.
- `[42]` in `LOAD` is the **address of the location holding a value**.

Confusing an immediate with an address is a major pitfall when reading assembly.

## 7. Building a hypothetical ISA small enough to decode by hand

To observe the relationship between symbols and bits clearly, we create **Tiny-16** — an ISA **used solely in this lesson**, not a real CPU instruction set.

**Tiny-16 rules:**

- **4 registers** `R0`, `R1`, `R2`, `R3`; each holds an **8-bit unsigned integer**, from 0 to 255.
- **256 bytes of data memory**, addressed 0 to 255.
- Each instruction encodes into **exactly 16 bits = 2 bytes**.
- Program code and data memory are **two separate spaces** in this model (a Harvard-style model).
- **PC is an instruction index**, starting at 0; normally increments by 1 after each instruction.
- Each instruction word is stored **high byte first, low byte second** in the code stream.
- Register addition/subtraction wraps **modulo 256**.
- There is no operating system, interrupts, stack, function calls, condition flags, or virtual addresses in this minimal model.

### 7.1. Instruction word format

~~~text
15          12 11     10 9       8 7                  0
+-------------+---------+---------+--------------------+
| opcode: 4   | rd: 2   | rs: 2   | immediate: 8       |
+-------------+---------+---------+--------------------+
~~~

Notation:

- `opcode`: 4-bit number selecting the operation.
- `rd`: 2-bit number selecting the destination or tested register.
- `rs`: 2-bit number selecting the source register.
- `immediate`: 8-bit number used as a constant, data address, or **target instruction index**.

The word value is computed as:

\[
\texttt{word}=(\texttt{opcode}\ll12)
\;|\;(\texttt{rd}\ll10)
\;|\;(\texttt{rs}\ll8)
\;|\;\texttt{immediate}.
\]

The symbol \(\ll\) denotes bit-shift left, and \(|\) denotes bitwise OR. Unused fields in an opcode are **ignored by the model**; in sample code, we set them to 0 for simplicity.

### 7.2. Tiny-16 instruction set

| Hex opcode | Assembly | Effect | Next PC |
| --- | --- | --- | --- |
| `0x0` | `NOP` | No change to registers or data | PC + 1 |
| `0x1` | `LDI Rd, k` | `Rd = k` | PC + 1 |
| `0x2` | `ADD Rd, Rs` | `Rd = (Rd + Rs) mod 256` | PC + 1 |
| `0x3` | `SUB Rd, Rs` | `Rd = (Rd - Rs) mod 256` | PC + 1 |
| `0x4` | `LOAD Rd, [a]` | `Rd = memory[a]` | PC + 1 |
| `0x5` | `STORE Rd, [a]` | `memory[a] = Rd` | PC + 1 |
| `0x6` | `JNZ Rd, p` | If `Rd != 0` then `PC = p` | p or PC + 1 |
| `0x7` | `JMP p` | `PC = p` | p |
| `0x8` | `HALT` | Stop execution | No next instruction fetched |

In the table, `k`, `a`, and `p` are the `immediate` field. `memory[a]` accesses **1 byte**. With programs of at most 256 instruction positions, an 8-bit jump target can point to any valid position; the executor must still check that jumps do not exceed **the loaded program length**.

### 7.3. Why choose an imaginary ISA?

The opcodes `0x1`, `0x2`, `0x8` here have meaning only within **Tiny-16**. They are **not standard encodings** for `LDI`, `ADD`, or `HALT` in x86-64, ARM/AArch64, or RISC-V.

Making this explicit helps learners understand that **readable mnemonic names** and **bit encodings** are linked only through a **specifically defined ISA**.

## 8. Encoding several Tiny-16 instructions

Example `LDI R0, 3`:

~~~text
opcode = 0x1   = 0001 (4 bits)
rd     = R0    = 00   (2 bits)
rs     = R0    = 00   (2 bits, unused field)
imm    = 3     = 00000011

word = 0001 00 00 00000011
     = 0001 0000 0000 0011
     = 0x1003
bytes = 0x10 0x03
~~~

Example `ADD R1, R0`:

~~~text
opcode = 0x2
rd = 1
rs = 0
imm = 0

word = (2 << 12) | (1 << 10) | (0 << 8) | 0
     = 0x2400
bytes = 0x24 0x00
~~~

Example `STORE R1, [20]`:

~~~text
opcode = 0x5
rd = 1
rs = 0 (unused)
imm = 20 = 0x14
word = 0x5414
bytes = 0x54 0x14
~~~

**Pay attention to number bases:** `20` in assembly is **decimal twenty**; `0x14` is that same number written in hexadecimal. Conversely, `0x20` is **thirty-two** in decimal.

## 9. Tiny-16 program: computing 3 + 2 + 1

Problem statement:

> Initialize R0 = 3, R1 = 0. While R0 is non-zero, add R0 to R1 and decrement R0 by 1. Finally write the sum R1 to data byte at address 20, then halt.

Tiny-16 assembly:

~~~asm
        LDI   R0, 3
        LDI   R1, 0
        LDI   R2, 1
loop:   ADD   R1, R0
        SUB   R0, R2
        JNZ   R0, loop
        STORE R1, [20]
        HALT
~~~

`loop` is an **assembler label**; the Tiny-16 CPU does not read the text "loop". The assembler must map that label to **instruction index 3**.

### 9.1. From labels to bytes

| PC | Assembly instruction | Hex word | Two bytes in defined order |
| ---: | --- | --- | --- |
| 0 | `LDI R0, 3` | `0x1003` | `10 03` |
| 1 | `LDI R1, 0` | `0x1400` | `14 00` |
| 2 | `LDI R2, 1` | `0x1801` | `18 01` |
| 3 | `ADD R1, R0` | `0x2400` | `24 00` |
| 4 | `SUB R0, R2` | `0x3200` | `32 00` |
| 5 | `JNZ R0, 3` | `0x6003` | `60 03` |
| 6 | `STORE R1, [20]` | `0x5414` | `54 14` |
| 7 | `HALT` | `0x8000` | `80 00` |

The 16-byte program sequence:

~~~text
10 03 14 00 18 01 24 00 32 00 60 03 54 14 80 00
~~~

The byte pair `60 03` is `JNZ R0, 3` **only under Tiny-16 rules**. If another decoder does not know this ISA, it cannot deduce the meaning of the byte pair on its own.

## 10. Tracing the program instruction by instruction

Before running: R0–R3 = 0, memory bytes = 0, PC = 0. The table records **state after each instruction executes**, with `HALT` not advancing PC.

| Step | Instruction PC | Operation | R0 after | R1 after | Next PC |
| ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 0 | `LDI R0, 3` | 3 | 0 | 1 |
| 2 | 1 | `LDI R1, 0` | 3 | 0 | 2 |
| 3 | 2 | `LDI R2, 1` | 3 | 0 | 3 |
| 4 | 3 | `ADD R1, R0` | 3 | 3 | 4 |
| 5 | 4 | `SUB R0, R2` | 2 | 3 | 5 |
| 6 | 5 | `JNZ R0, 3` | 2 | 3 | 3 |
| 7 | 3 | `ADD R1, R0` | 2 | 5 | 4 |
| 8 | 4 | `SUB R0, R2` | 1 | 5 | 5 |
| 9 | 5 | `JNZ R0, 3` | 1 | 5 | 3 |
| 10 | 3 | `ADD R1, R0` | 1 | 6 | 4 |
| 11 | 4 | `SUB R0, R2` | 0 | 6 | 5 |
| 12 | 5 | `JNZ R0, 3` | 0 | 6 | 6 |
| 13 | 6 | `STORE R1, [20]` | 0 | 6 | 7 |
| 14 | 7 | `HALT` | 0 | 6 | Halt |

Result:

\[
\texttt{memory}[20] = 3+2+1 = 6.
\]

Distinguish carefully:

- **PC = 5:** instruction index executing is `JNZ`.
- **Jump target = 3:** instruction index labeled `loop`.
- **Data address = 20:** byte location used by `STORE`.
- **R1 = 6:** result value, **not** an address.

The program has 8 **static instructions** yet executes **14 dynamic instructions** because of the loop. This will matter when analyzing performance.

## 11. Implementing a Tiny-16 decoder and executor in Python

A small simulation helps separate **instruction encoding format** from **how hardware implements it**. The Python code below is **an interpreter for a hypothetical ISA**, not an x86, ARM, or RISC-V emulator.

### 11.1. Instruction word encoder

~~~python
OP_NOP = 0x0
OP_LDI = 0x1
OP_ADD = 0x2
OP_SUB = 0x3
OP_LOAD = 0x4
OP_STORE = 0x5
OP_JNZ = 0x6
OP_JMP = 0x7
OP_HALT = 0x8


def encode(op: int, rd: int = 0, rs: int = 0, imm: int = 0) -> int:
    if type(op) is not int or not 0 <= op <= 8:
        raise ValueError("Opcode out of Tiny-16 instruction set")
    if type(rd) is not int or not 0 <= rd < 4:
        raise ValueError("rd must be in 0..3")
    if type(rs) is not int or not 0 <= rs < 4:
        raise ValueError("rs must be in 0..3")
    if type(imm) is not int or not 0 <= imm <= 255:
        raise ValueError("imm must be in 0..255")

    return (op << 12) | (rd << 10) | (rs << 8) | imm


assert encode(OP_LDI, rd=0, imm=3) == 0x1003
assert encode(OP_ADD, rd=1, rs=0) == 0x2400
assert encode(OP_STORE, rd=1, imm=20) == 0x5414
~~~

### 11.2. Executor with a step limit

~~~python
from dataclasses import dataclass


@dataclass
class MachineResult:
    registers: list[int]
    data_memory: bytearray
    pc: int
    executed: int


def run_tiny16(program: bytes, max_steps: int = 1000) -> MachineResult:
    if type(program) is not bytes:
        raise TypeError("program must be bytes")
    if not program or len(program) % 2 != 0:
        raise ValueError("program must have a non-empty even byte length")
    if len(program) // 2 > 256:
        raise ValueError("Tiny-16 allows at most 256 instruction slots")
    if type(max_steps) is not int or max_steps <= 0:
        raise ValueError("max_steps must be a positive integer")

    registers = [0, 0, 0, 0]
    data_memory = bytearray(256)
    pc = 0
    executed = 0
    instruction_count = len(program) // 2

    while executed < max_steps:
        if not 0 <= pc < instruction_count:
            raise RuntimeError(f"PC outside program: {pc}")

        # Tiny-16: PC counts instruction indices; each instruction takes 2 bytes.
        offset = 2 * pc
        word = int.from_bytes(program[offset:offset + 2], "big")
        op = (word >> 12) & 0xF
        rd = (word >> 10) & 0x3
        rs = (word >> 8) & 0x3
        imm = word & 0xFF

        executed += 1
        next_pc = pc + 1

        if op == OP_NOP:
            pass
        elif op == OP_LDI:
            registers[rd] = imm
        elif op == OP_ADD:
            registers[rd] = (registers[rd] + registers[rs]) & 0xFF
        elif op == OP_SUB:
            registers[rd] = (registers[rd] - registers[rs]) & 0xFF
        elif op == OP_LOAD:
            registers[rd] = data_memory[imm]
        elif op == OP_STORE:
            data_memory[imm] = registers[rd]
        elif op == OP_JNZ:
            if registers[rd] != 0:
                next_pc = imm
        elif op == OP_JMP:
            next_pc = imm
        elif op == OP_HALT:
            return MachineResult(
                registers, data_memory, pc, executed
            )
        else:
            raise RuntimeError(f"Undefined opcode: {op}")

        pc = next_pc

    raise TimeoutError("Exceeded maximum execution steps")
~~~

**Intentional design choices of the interpreter:**

- Uses `bytearray(256)` for **8-bit** data memory.
- Uses `& 0xFF` after ADD/SUB to enforce **modulo 256**.
- Includes `max_steps` limit to prevent examples from running forever on loop jumps.
- Checks PC before fetch, so jumping outside the code turns into an error.
- Does not place code and data in the same space; `STORE` cannot overwrite instruction words.
- Does not simulate caches, devices, pipelines, flags, or OS permissions.

### 11.3. Packing words into machine-code bytes and executing

~~~python
words = [
    encode(OP_LDI, rd=0, imm=3),    # PC 0
    encode(OP_LDI, rd=1, imm=0),    # PC 1
    encode(OP_LDI, rd=2, imm=1),    # PC 2
    encode(OP_ADD, rd=1, rs=0),    # PC 3
    encode(OP_SUB, rd=0, rs=2),    # PC 4
    encode(OP_JNZ, rd=0, imm=3),    # PC 5
    encode(OP_STORE, rd=1, imm=20), # PC 6
    encode(OP_HALT),               # PC 7
]

program = b"".join(
    word.to_bytes(2, "big") for word in words
)
assert program.hex() == "10031400180124003200600354148000"

state = run_tiny16(program, max_steps=100)
assert state.registers[0] == 0
assert state.registers[1] == 6
assert state.registers[2] == 1
assert state.data_memory[20] == 6
assert state.pc == 7
assert state.executed == 14
~~~

This is **sample code for learners to run themselves**, not a report of running on a real CPU or toolchain. Values in `assert` are deduced from the Tiny-16 specification and the trace table in section 10.

### 11.4. Testing intentional errors

~~~python
# JMP to itself, no HALT reachable.
infinite_loop = encode(OP_JMP, imm=0).to_bytes(2, "big")

try:
    run_tiny16(infinite_loop, max_steps=20)
except TimeoutError:
    pass
else:
    raise AssertionError("Should stop at step limit")

# Opcode 0xF is undefined in Tiny-16.
invalid_program = bytes.fromhex("F000")
try:
    run_tiny16(invalid_program)
except RuntimeError:
    pass
else:
    raise AssertionError("Should reject invalid opcode")
~~~

In a real CPU, behavior for invalid encodings is defined by the ISA and exception mechanisms; it is not necessarily represented as a **Python exception**. The interpreter here uses Python exceptions to make error conditions explicit.

## 12. Addressing modes: where are the operands?

**Addressing mode** answers how an instruction determines the source/destination of data. Common forms include:

| Mode | Symbolic illustration | Meaning |
| --- | --- | --- |
| Immediate | `LOADI R1, 7` | Value 7 encoded in the instruction |
| Register | `ADD R1, R2` | Operands live in registers |
| Direct/absolute | `LOAD R1, [100]` | Access the stated address |
| Register indirect | `LOAD R1, [R2]` | Address comes from register contents |
| Base + displacement | `LOAD R1, [R2 + 8]` | Address = base register + offset |
| PC-relative | `BRANCH +12` | Target relative to instruction location per ISA |
| Scaled index | `[base + index * scale]` | Suitable for indexing array elements by size |

These lines are **conceptual notation**, not syntax that assembles verbatim on every ISA.

### 12.1. Addresses and values are not synonymous

Suppose the data byte at address 100 is 7:

- `LDI R1, 100` puts **100** into R1.
- `LOAD R1, [100]` puts **7** into R1.
- `STORE R1, [100]` writes **the value of R1** into byte address 100.

What happens if an address is invalid, lacks access permission, or is unmapped? On a real system, an **exception/fault** may occur; load does not always return 0.

### 12.2. Array offsets

If an array consists of 4-byte elements, the i-th element usually lies at:

\[
\text{address}(a[i])=\text{base}+4i
\]

in a simple contiguous array representation. However, the compiler must also obey **type sizes, alignment, layout, and memory rules** of the environment.

### 12.3. Endianness is distinct from opcodes

For a **multi-byte value** `0x1234`:

- Big-endian typically stores the most significant byte first: `12 34`.
- Little-endian typically stores the least significant byte first: `34 12`.

This is how **bytes of multi-byte data are arranged in memory**. **Instruction encoding** has its own rules defined by the ISA. One cannot infer from "little-endian CPU" that every bit field and every instruction word is written backward like a character string.

## 13. Condition flags, comparisons, and branch instructions

Some ISAs use **status flags** such as zero/carry/negative/overflow for arithmetic and conditional branches. Other ISAs compare or test register values directly inside the branch instruction.

In Tiny-16, `JNZ R0, 3` directly checks **whether R0 is non-zero**; there is no separate Z flag.

### 13.1. Why do programs need branching?

If there were only arithmetic and load/store instructions with PC always advancing linearly, a program could only execute a straight sequence. To implement:

- `if`/`else`.
- `while`/`for` loops.
- Searching and stopping when found.
- Error handling or branching by user permissions.

there must be a mechanism to **alter control flow**, such as jumps/branches or conditional selection depending on ISA features.

### 13.2. Branches and number representation

With 8-bit unsigned integers in Tiny-16:

~~~text
R0 = 0
SUB R0, R2  (R2 = 1)
R0 = (0 - 1) mod 256 = 255
~~~

Because Tiny-16 **has no borrow flag or signed numbers**, `255` is just an 8-bit value. If you want to branch on **less than, greater than, negative, or overflow**, additional instructions and semantics must be defined.

In real ISAs, signed/unsigned comparisons and flags must be understood according to **number representation** and **instruction semantics**.

## 14. Assembly is not just for reading: labels, symbols, and pseudo-instructions

Assembly is a language with syntactic rules; an assembler does not merely "replace the word ADD with a number". It can handle:

- **Labels/symbols** representing code or data locations.
- **Directives** specifying how to emit bytes, align, or place sections.
- **Constant expressions** and assembler macros.
- **Pseudo-instructions** expanded into one or more real instructions.
- **Relocations** when addresses cannot yet be resolved at assembly time.

### 14.1. Labels defined once, used many times

~~~asm
loop:
    ; ... processing instructions ...
    ; ... jump back to loop ...
~~~

At the machine-code level, the CPU processes **encoded addresses or offsets**, not the text string `loop`. The assembler/linker is responsible for resolving symbol names according to the rules.

### 14.2. Directives do not necessarily generate CPU instructions

For example, in some assembler syntaxes:

~~~asm
.data
counter:
    .word 42

.text
entry:
    ; program code
~~~

`.data`, `.text`, and `.word` are **assembler directives** in ecosystems supporting them. `.word 42` emits **data** into a section, rather than making the CPU execute an opcode called "WORD".

Directive names and size details depend on the **assembler, ISA, and object format**; this syntax should not be treated as universal across all environments.

### 14.3. Pseudo-instructions are not necessarily single machine instructions

For example, in RISC-V, `ret` is commonly used as a **pseudo-instruction** for a form of `jalr` by register convention. Syntactic convenience in assembly does not mean the ISA must include a **dedicated opcode** named `ret`.

Similarly, a pseudo-instruction to "load a large constant" may require **multiple real instructions** because the immediate field of a single instruction does not have enough bits.

## 15. What does an assembler do and not do?

An **assembler** takes assembly text of a specific ecosystem and emits machine code (or an object file with relocations/symbols to be linked).

A conceptual pipeline:

~~~mermaid
flowchart LR
    S["Assembly source"] --> A["Assembler"]
    A --> O["Object: machine bytes + symbols + relocations"]
    O --> L["Linker"]
    L --> E["Executable/library"]
~~~

An assembler may need **two or more passes** to resolve labels referencing positions not yet seen on the first pass. Not every assembler must be written as a two-pass algorithm; this is simply a common illustrative implementation technique.

### 15.1. Is assembly "higher-level" than machine code?

Assembly is more convenient than hex bytes because it uses operation names and labels, yet it usually remains **close to the ISA**, requiring the author to manage registers, calling conventions, immediate limits, or addressing modes.

High-level languages express abstractions such as classes, iterators, coroutines, or generics without directly managing every CPU instruction.

### 15.2. Can an entire program be written in assembly?

Yes, in suitable environments and for suitable goals, though doing so is usually costly to maintain and makes the program **architecture-dependent**. Many modern systems use assembly only where needed:

- Low-level boot, CPU mode switching, special interrupt handling.
- Accessing instructions not fully exposed by high-level tools.
- Highly specialized optimizations after measuring and verifying.
- Reverse engineering, debugging, or teaching computer architecture.

**Writing assembly does not guarantee being faster than an optimizing compiler.** Modern compilers can apply optimizations that hand-written code fails to exploit completely.

## 16. Real ISAs: x86-64, AArch64, and RISC-V

Three commonly mentioned ISA families:

| ISA family | High-level characteristics | Caveats |
| --- | --- | --- |
| **x86-64** | Long heritage from x86, variable-length encodings; common on many PCs/servers | Encodings, privileges, extensions, and ABIs are quite rich |
| **AArch64** | 64-bit ISA of ARM architecture, many 32-bit encoded instructions; used on many devices/servers | Do not confuse AArch64 with 32-bit ARM modes |
| **RISC-V** | Modular ISA with a base set and many extensions; clearly illustrates load/store | Specific extensions and ABI determine available instructions |

Nothing in this table is a speed comparison. Two CPUs of the **same ISA** can differ in performance more than two CPUs of different ISAs on specific workloads.

### 16.1. An addition in RISC-V

Illustrating RISC-V syntax:

~~~asm
add a0, a0, a1
~~~

Meaning: place in `a0` the sum of the two values in `a0` and `a1`, according to the bit width and addition semantics of the ISA variant. In a **common RISC-V ABI**, `a0`/`a1` are also the register names used for arguments/return values.

That is **not** Tiny-16's 16-bit encoding; readers must not infer machine-code bytes merely because both share the mnemonic `ADD`.

### 16.2. RISC-V can use immediates

~~~asm
addi a0, zero, 5
~~~

`zero` in the RISC-V integer register set always reads as 0. The instruction above computes `a0 = 0 + 5` per `addi` semantics. This is an example of **constructing a small constant** via an immediate, not accessing RAM at address 5.

### 16.3. Identical instruction names do not guarantee identical encodings or detailed semantics

`add` is an intuitive name, yet ISAs can differ in:

- Number of operands written in the instruction.
- Where the result is stored.
- 32/64-bit width.
- How flags are set and updated.
- Handling of signed vs. unsigned operations.
- Bit fields and instruction representation.

When reading technical documentation or debugging a binary, **identify the exact ISA and execution mode first**.

## 17. "RISC" and "CISC" are not enough to conclude whether a CPU is fast or slow

Two common historical labels:

- **RISC (Reduced Instruction Set Computer):** emphasizes ideas like relatively regular instruction sets, many register-to-register operations, dedicated load/store instructions, and efficient pipelining.
- **CISC (Complex Instruction Set Computer):** associated with ISAs having many operation/encoding forms, historically allowing a single instruction to perform more complex work.

These are directional classifications, **not two absolute boxes**. Many modern x86 CPUs decode instructions into internal **micro-operations (µops)**; a RISC CPU can also contain highly complex decoders, branch predictors, caches, and execution engines.

### 17.1. One architectural instruction is not necessarily one simple hardware step

In Tiny-16, we treat `ADD` as one logical step. On a real CPU, **execution cycle count** and micro-operation count can depend on:

- Whether operands are ready in registers or waiting on memory.
- Whether the pipeline is busy.
- Whether a preceding instruction has a data dependency on this result.
- Microarchitecture, execution width, frequency, and power state.

Therefore, "ISA A requires fewer instructions than ISA B" **does not prove** A executes faster.

### 17.2. RISC-V also has extensions

A RISC-V implementation may support extensions for multiply/divide, floating-point, vector, atomic, or compressed instructions depending on configuration. Thus, saying "the CPU supports RISC-V" also requires knowing **which extension set** is compatible with the binary; for example, a program using vector instructions will not run natively on a CPU lacking that extension.

**Rule:** specify the **exact instruction set and implemented features**, rather than using an ISA family name as an all-encompassing promise.

## 18. From compiler to assembler: how is a high-level program lowered?

Compilers generally consist of several conceptual phases:

~~~mermaid
flowchart TD
    A["High-level source code"] --> B["Parse and semantic/type checks"]
    B --> C["IR: Intermediate Representation"]
    C --> D["Optimize IR algorithms/structure as permitted"]
    D --> E["Instruction selection, register allocation, stack layout"]
    E --> F["Assembly or object code"]
    F --> G["Assembler / machine encoding"]
~~~

**IR (Intermediate Representation)** is an internal representation enabling the compiler to analyze, transform, and lower a program. IR is not necessarily real machine code, and different compilers have different IRs.

### 18.1. High-level addition viewed from the ISA

C snippet:

~~~c
int add_two(int a, int b) {
    return a + b;
}
~~~

In a **hypothetical example following a RISC-V ABI**, once a and b are in argument registers, the code idea might resemble:

~~~asm
addw a0, a0, a1
ret
~~~

`addw` is the 32-bit width addition on **RV64** returning a sign-extended result; `ret` is the return pseudo-instruction per calling convention. This example only illustrates **intent**, not an assertion that a particular compiler version will definitely emit those exact two lines.

If the architecture is RV32, the code, instructions, and value rules can differ; if the compiler inlines the function, **the call can disappear completely**.

### 18.2. Compilers can do more than translate line by line

Example:

~~~c
int calculate(void) {
    int x = 7;
    int y = 3;
    return x + y;
}
~~~

Without special observability constraints, the compiler can precompute `7+3` at compile time (*constant folding*) and emit code returning the constant 10, instead of emitting two loads and an add at runtime.

Consequently:

- You cannot infer a one-to-one mapping between **source variables** and **CPU registers**.
- You cannot assume an expression appearing in source code remains intact in machine code.
- A debugger in optimized builds may report variables as optimized away or located differently than expected.

### 18.3. Compilers may not arbitrarily alter program meaning

Optimizations must preserve **observable semantics** allowed by the language and compilation mode. However, for code with **undefined behavior** according to the language, the compiler need not preserve the programmer's imagined behavior in that case.

This is why C/C++ code accessing out-of-bounds array elements or containing a data race cannot be deemed "fine because it didn't fail once".

## 19. Assembly files, object files, and executables differ

A common build chain:

~~~text
source.c
   |
   v
compiler
   |
   v
source.s (assembly depending on configuration)
   |
   v
assembler
   |
   v
source.o (object file)
   |
   v
linker + other objects/libraries
   |
   v
program (executable or library)
~~~

In practice, compilers can emit **object files directly**, without necessarily writing an intermediate `.s` file. File extensions are also conventions, not technical essence.

### 19.1. Object files contain more than instruction bytes

An object file can contain:

- **`.text` section:** code or contents designated for the code region.
- **`.data` section:** initialized data.
- **`.bss` section:** metadata for allocating data regions without stored initial bytes, depending on format.
- **Symbol table:** names of functions and linked objects.
- **Relocation entries:** places requiring address adjustment once final layout is known.
- Debug information, metadata, and other sections.

Names like `.text`, `.data`, `.bss` are common in the ELF ecosystem, yet one should not assume every binary on every OS has the exact same layout.

### 19.2. What is relocation?

Suppose file A calls function `compute` defined in file B. When the assembler processes A, the final location of `compute` in the executable may not yet be known.

Relocations indicate **the offset in code/data needing patching** and **the symbol and address calculation type** to apply when linking or loading.

Not every relocation simply "writes an absolute address verbatim"; many architectures use **PC-relative addressing** or other address-resolution mechanisms.

### 19.3. Static linking and dynamic linking

- **Static linking** generally pulls needed library code/components into the artifact at link time according to the model.
- **Dynamic linking** leaves some symbols or libraries to be connected during loading/execution.

This affects package size, library updates, address placement, security, and deployment. A **dynamically linked executable** still contains plenty of machine-code bytes in its file; it is not true that "machine code only appears at runtime".

## 20. Loader: from bytes on disk to a running process

An executable is a file stored on disk. For the CPU to run it under an operating system, a **loader** and process-creation mechanism are required.

Model:

~~~mermaid
flowchart LR
    A["Executable on disk"] --> B["OS loader"]
    B --> C["Map code/data to virtual addresses"]
    B --> D["Set up stack, arguments, environment"]
    C --> E["Entry point / runtime startup"]
    D --> E
    E --> F["Execute instructions per ISA"]
~~~

The loader may:

1. Verify file format and supported architecture.
2. Set up the virtual address space and read/write/execute permissions.
3. Map appropriate segments.
4. Set up the initial stack and process metadata.
5. Support dynamic linking or start related runtime setup.
6. Transfer control to the **entry point** specified by the system.

### 20.1. The entry point is not always `main`

In many C/C++ OS environments, runtime startup code performs setup steps before calling `main`; afterward it handles program termination. The CPU begins at the **entry point in the binary/loader contract**, not necessarily the first line of `main`.

On embedded devices, other OSes, firmware, or runtimes, startup can look very different.

### 20.2. File offsets and runtime addresses differ

A file offset is a byte position inside the file; a runtime virtual address is a location used by the process. They are **mapped** according to segments/sections and loader policy, not always the same numeric value.

**ASLR (Address Space Layout Randomization)** can vary the locations of multiple regions across runs. Forms of **position-independent** code support loading at different addresses without rewriting every instruction with absolute addresses.

## 21. ABI and calling conventions: how the machine understands function calls

The ISA defines **operations**; the **ABI (Application Binary Interface)** additionally defines conventions so compiled components can interoperate:

- Which registers pass arguments and return results.
- Which registers the **caller** or **callee** must preserve.
- Stack layout, alignment, and frame setup/teardown rules.
- Representation of data types across ABI boundaries.
- Name mangling, exception handling, and dynamic linking rules depending on environment.

### 21.1. The same ISA can have multiple ABIs

Two operating systems can run on the same x86-64 CPU yet use different calling conventions, executable formats, or syscall rules. Hence merely "both are x86-64" **is not enough to guarantee** an executable built for environment A runs directly on B.

### 21.2. What is the call stack used for?

A function call may need to store:

- Return address after the called function finishes.
- Certain registers that must be preserved.
- Variables/data blocks that cannot all remain in registers.
- Information for stack unwinding or exception handling.

~~~text
Function main
    calls foo
        calls bar
            bar returns to foo
        foo returns to main
    main continues
~~~

The LIFO behavior of nested calls fits the **stack** concept, yet **not every language, compiler, and call needs a physical stack frame for every call**. Tail-call optimization, inlining, and coroutines can alter actual layout.

### 21.3. Returning and jumping are not wholly equivalent

A simple jump changes the execution address. A function call must also **preserve where to return** and obey the ABI. An ISA may use a dedicated call instruction, a link register, or an instruction sequence to set up the return address.

In RISC-V, `jal ra, target` is an example of **jump and link**: it jumps and writes the return address into `ra` per the ISA; `ret` by convention jumps back to that location.

### 21.4. Do not modify registers carelessly in inline assembly

If using inline assembly or writing pure assembly functions called from C, the author must follow the **ABI** and declare clobbered registers/memory accurately to the toolchain. Code can be syntactically valid assembly yet fail mysteriously when called from a high-level language because it corrupts callee-saved registers or breaks stack alignment.

## 22. Machine code and the OS: user mode, kernel mode, syscalls

Modern CPUs typically have multiple **privilege levels**. User programs cannot arbitrarily:

- Read/write another process's memory.
- Directly configure every CPU control register.
- Freely access every physical device.
- Modify system memory mappings.

To request services from the OS, a program uses **system calls** or library APIs that go through OS mechanisms.

### 22.1. A syscall is not just an ordinary C function

A library call like `read`/`write` can trigger a **controlled transfer of control** to the kernel via an instruction/trap supported by the ISA and OS.

~~~mermaid
flowchart TD
    U["User code: request file read"] --> L["Library/runtime"]
    L --> T["Syscall/trap instruction"]
    T --> K["Kernel verifies and serves"]
    K --> R["Return result or error"]
    R --> U
~~~

Syscall numbers, argument-passing registers, and error-return conventions are **specific OS/ABI interfaces**, not uniform traits of every CPU sharing an ISA.

### 22.2. Exceptions, interrupts, and syscalls must be distinguished

- **Synchronous exception/fault:** usually caused by the current instruction, such as an illegal memory permission access.
- **Interrupt:** usually tied to a device or system event, handled by hardware/OS under the corresponding model.
- **Intentional syscall/trap:** the program requests a privileged service via a permitted entry point.

Exact terms and mechanisms depend on the ISA, yet none should be described as "the CPU jumping randomly".

### 22.3. Why can't every instruction run in user mode?

If every application could modify page mappings or devices unchecked, one process could corrupt another's state. **Privilege separation and memory protection** form the foundation allowing the OS to isolate programs and enforce permissions.

## 23. Memory, caches, alignment, and endianness during instruction execution

A load instruction may need data at virtual address X. On a modern system, the CPU may use:

- **MMU** and TLB to translate virtual to physical addresses or check permissions.
- **L1/L2/L3 caches** to speed up data/code accesses.
- Main memory when caches do not hold the needed data.
- Mechanisms detecting page faults, permission faults, or alignment faults per the ISA.

### 23.1. Cache miss differs from an invalid address

- **Cache miss:** data is absent from the checked cache level; hardware can fetch from lower levels, usually not a program bug.
- **Page fault:** virtual memory detects a condition requiring handling, which can be valid (loading a page) or result in an error if permissions/mappings are lacking.
- **Out-of-bounds in C/C++:** can cause undefined behavior **even if the physical address happens to fall inside a mapped page**.

### 23.2. Alignment

Some ISAs or instruction forms require multi-byte addresses to be **aligned** to specific boundaries; other ISAs support unaligned accesses with different costs or rules.

For example, 4-byte data at an address divisible by 4 satisfies 4-byte alignment naturally. However, **do not assume** every 4-byte access at an address not divisible by 4 faults on every CPU.

### 23.3. Integer data and byte order

Suppose we have a 32-bit integer:

\[
x=\texttt{0x12345678}.
\]

Byte order of the value in memory:

| Byte order | Bytes at increasing addresses |
| --- | --- |
| Big-endian | `12 34 56 78` |
| Little-endian | `78 56 34 12` |

Byte order must be **specified in binary protocols** when data crosses networks or files. If one service reads a 4-byte blob under a different endianness than the writer used, the value changes meaning.

### 23.4. Instruction cache and data cache

CPUs may have separate cache paths for **instruction fetch** and **data load/store**. This is particularly relevant to code generated or modified at runtime (e.g., JIT): the system must ensure **instruction/data coherence per architectural and OS rules**, rather than writing bytes and assuming every CPU immediately fetches the new version.

## 24. Pipelining and out-of-order execution: real-machine concepts

A simple CPU might finish one instruction before starting the next. Modern CPUs typically use **pipelining** to overlap stages, and may execute out of order while maintaining required architectural guarantees.

A classic 5-stage teaching pipeline:

~~~text
IF : Instruction fetch
ID : Instruction decode / register read
EX : Execute / address calculate
MEM: Data memory access
WB : Write back
~~~

Imaginary schedule example:

~~~text
Cycle:    1   2   3   4   5   6   7
Instr A: IF  ID  EX MEM  WB
Instr B:     IF  ID  EX MEM  WB
Instr C:         IF  ID  EX MEM  WB
~~~

This is an example of **an idealized pipeline**, not an exact chart for every instruction or all modern CPUs.

### 24.1. Pipeline hazards

- **Data hazard:** a later instruction needs a result from a previous one not yet ready.
- **Control hazard:** branch direction unknown, so subsequent fetches may be wrong.
- **Structural hazard:** multiple operations need the same hardware resource simultaneously.

Techniques such as forwarding/bypassing, stalls, branch prediction, or out-of-order execution mitigate impact, at the cost of design complexity and power.

### 24.2. Instructions decoded out of order vs. architectural result?

A microarchitecture may run micro-operations in a different order to optimize, yet must obey **ISA semantics** and exception/memory-model guarantees. For a normal instruction stream, software observes architectural state under permitted rules; internal reordering is not a new programming language.

### 24.3. Speculative execution

**Speculative execution** attempts work before knowing for sure whether a branch or condition holds. On misprediction, architectural results must be squashed/repaired per the rules.

However, some **microarchitectural effects** such as cache state can affect timing measurements. This underlies many **side-channel** studies, so modern security analysis cannot consider correctness solely at the register-state level.

Do not interpret "speculative results are discarded" as meaning all physical traces vanish.

## 25. Bit and integer semantics: why the same ADD can cause bugs

An ISA must define how operations affect bit strings. High-level languages have their own **numeric and overflow rules**.

### 25.1. Tiny-16 modulo 256

\[
(250+10)\bmod 256=4.
\]

Because we defined `ADD` on 8-bit registers modulo 256, after:

~~~text
R0 = 250
R1 = 10
ADD R0, R1
R0 = 4
~~~

the result `4` is **correct according to the hypothetical ISA**, yet **violates requirements** if the business task needed the untruncated mathematical sum `260`.

### 25.2. Signed and unsigned

The same byte `11111111` can be interpreted as:

- **255** if treated as an 8-bit unsigned integer.
- **-1** if treated as an 8-bit signed two's complement integer.

The ISA and instruction determine how comparison, sign extension, overflow, or carry are handled. Seeing `ADD` alone is not enough to conclude whether a program handles money, lengths, offsets, or negative numbers properly.

### 25.3. Do not equate ISA overflow with C/C++ language rules

In C/C++, **signed integer** overflow rules differ from **unsigned** modulo arithmetic. The compiler optimizes under **source-language semantics**, so one cannot assume "the CPU ADD always wraps, therefore every signed `int` expression in C must wrap".

A program aiming for accurate arithmetic must:

- Choose data types with sufficient range.
- Check for overflow risks beforehand.
- Understand saturation, wrapping, or error-reporting policies.
- Test boundary values.

### 25.4. Distinguishing correctness from termination conditions

The Tiny-16 program in section 9 uses a **loop checking R0 after subtracting**, so it works properly for initial value 3. If changed to `LDI R0, 0`, it still **enters the loop body once** and `SUB` wraps R0 to 255. Then the program fails the specification "sum from 1 to n with n=0 equals 0".

Therefore, understanding exact instruction behavior is necessary for **proving algorithms**, not merely reading hex bytes.

## 26. Atomic instructions and multi-threaded memory models

If two cores access the same memory cell, the outcome also depends on:

- **Atomicity** rules of the operation.
- **Memory ordering** defined by the ISA and programming language.
- Write queues / cache coherence and synchronization mechanisms.
- Compiler rules when optimizing multi-threaded code.

### 26.1. Load then ADD then STORE is not automatically atomic

~~~text
Core A: LOAD counter -> 10
Core B: LOAD counter -> 10
Core A: ADD 1       -> 11
Core B: ADD 1       -> 11
Core A: STORE 11
Core B: STORE 11
~~~

The result can be 11 even though both requests intended to add 1. This is a **lost update** when proper synchronization is missing.

### 26.2. An atomic instruction can solve part of the problem

Some ISAs support **atomic read-modify-write** instructions or instruction sequences, such as atomic increment, compare-and-swap, load-reserved/store-conditional, or other variants. However:

- Not all data types, sizes, or alignments are supported uniformly.
- Using an atomic instruction does not automatically preserve **multi-variable invariants**.
- Compilers and languages have their own **memory models**; use properly provided atomic primitives rather than inserting arbitrary instructions.

### 26.3. Memory fence/barrier

Certain synchronization instructions constrain how the system orders/observes memory operations. Not all ISAs have the same **default memory ordering**. Hence concurrent code that "works on one CPU" is not guaranteed to be correct on another CPU if proper synchronization constraints are missing.

**Rule:** specify concurrent algorithms under the **language's memory model** using corresponding primitives, then check ISA and runtime compatibility. Do not rely on "I see the instruction order in assembly" to conclude two cores observe data in the same order.

## 27. Security where machine code and data meet

Computers execute machine-code bytes, so systems must distinguish **data** from **executable regions**.

### 27.1. R/W/X permissions

Operating systems and MMUs typically support read (**R**), write (**W**), and execute (**X**) permissions on memory regions. A policy such as **W^X** avoids making a region simultaneously writable and executable in suitable deployment models.

This can reduce certain risks of data being overwritten and then executed as instructions, though it **does not prevent all attacks**.

### 27.2. ASLR, NX, and control-flow integrity

Common protection layers:

- **NX/XD:** mark pages non-executable.
- **ASLR:** randomize locations of certain address regions across runs.
- **Stack canaries:** detect some forms of stack overwrites.
- **CFI/CET/PAC** or equivalent mechanisms: aim to restrict unauthorized control-flow transfers, depending on platform.

These measures depend on the OS, compiler, hardware, and configuration and have **protection limits**. Preventing memory bugs and designing proper permissions remain essential.

### 27.3. Valid machine code does not mean safe

A byte sequence can decode into completely valid instructions and still:

- Access unauthorized data.
- Invoke disallowed syscalls.
- Hang the program.
- Leak information via outputs or side channels.

Thus **encoding validity** differs from **program correctness and safety**. When running untrusted code (such as a grading system), isolate the execution environment, limit resources, and restrict permissions.

## 28. Instruction-level performance: counting instructions is only the start

For a program, one can observe:

- **Instruction count:** total architectural instructions executed.
- **CPI (cycles per instruction):** average cycles per instruction under the measurement definition.
- **Clock frequency:** clock cycles per second.
- **Cache misses, branch mispredictions, stalls**, and other events.

Simple performance model:

\[
T \approx \frac{I\cdot CPI}{f},
\]

where:

- \(I\) is dynamic instructions executed.
- \(CPI\) is average cycles per instruction.
- \(f\) is frequency in cycles/second.

This model is useful for explaining **why** runtime varies, yet is not an exact predictor for every CPU: frequency can vary, and there are async execution, sleep, I/O, contention, and background workloads.

### 28.1. Static vs. dynamic instructions

The Tiny-16 program has:

- **8 static instructions** in code.
- **14 dynamic instructions** executed starting with R0 = 3.

A loop with just 3 instructions in its body can generate millions of dynamic instructions. Hence small binary size does not imply small CPU work.

### 28.2. CPI is not a fixed property of an ISA

CPI depends on workload, data, caches, pipelines, and microarchitecture. A RAM read on a cache miss can take very different time from the same instruction hitting L1.

Measuring CPI also requires clarifying whether the tool counts **retired instructions** or another event type.

### 28.3. Algorithmic optimization can matter more than individual instructions

Switching search from an O(n) scan to an expected O(1) hash table at large scale can cut work far more than saving one instruction inside a poorly designed loop.

When optimizing, evaluate in order:

1. Business correctness.
2. Algorithms and data structures.
3. Data/cache access and I/O.
4. Compiler output.
5. Instructions/microarchitecture after profiling.

Do not reflexively write assembly to solve a bottleneck caused by a database or network.

## 29. Disassemblers and debuggers help inspect what the machine can execute

A **disassembler** parses machine-code bytes according to a chosen ISA and reconstructs an assembly representation. It helps to:

- Inspect which instructions the compiler emitted.
- Trace control flow of a binary.
- Analyze bugs and crash dumps.
- Understand calling conventions, stack, and data layout.

A **debugger** can set breakpoints, step by source line or instruction, and inspect registers, PC, and memory as supported by the tool.

### 29.1. Questions to ask when reading real assembly

- Which ISA and 32/64-bit mode is this?
- Do these bytes belong to **code** or **data**?
- Is the address shown a **file offset** or a **virtual address**?
- Are symbols/relocations or debug information present?
- Which ABI do the registers follow?
- Did the compiler optimize, inline, or eliminate variables?
- Is the instruction privileged or requiring an extension?

### 29.2. Disassembly does not restore source code verbatim

From machine code, much behavior can be inferred, yet one usually **cannot reliably recover**:

- Original variable names and comments.
- Original high-level function structure.
- Business intent.
- High-level types optimized away.

Decompilation infers a high-level representation **consistent with available evidence**, rather than being an exact inverse of the compiler.

### 29.3. Debugger addresses are not immutable

Due to ASLR, dynamic linking, binary updates, and memory layout, a function's address in one run can differ from another run. Always tie addresses to **the specific binary version, process, and memory map** under investigation.

## 30. Misconceptions to avoid

| Misconception | Why is it wrong? | Accurate understanding |
| --- | --- | --- |
| "CPU executes Python files directly" | Usually involves runtime/bytecode/JIT or another layer | Examine the specific implementation's execution path |
| "A machine instruction is the keyword ADD" | Mnemonic is just assembly notation | Machine instructions have bit/byte encodings per the ISA |
| "Each C line becomes one machine instruction" | Compilers optimize, inline, emit many or zero instructions | Inspect actual build output |
| "An ISA is just a list of opcodes" | Also registers, state, semantics, memory model | Read the ISA specification |
| "ISA equals microarchitecture" | One ISA can have many different CPUs | Separate contract and implementation |
| "Same ISA means any executable runs" | ABI/OS/format/extensions differ | Check the full environment |
| "Immediate 20 means address 20" | Value and address can differ | Read the addressing mode |
| "PC always increments by one byte" | Depends on ISA and PC representation | State the exact PC unit |
| "RISC has fewer instructions so it is always faster" | Instruction count, CPI, and workload all matter | Benchmark fairly on the workload |
| "x86-64 always decodes one byte per instruction" | Variable-length instruction encoding | Follow decoder rules |
| "AArch64, ARM 32, and RISC-V are the same" | Distinct ISAs/modes | Identify the exact target |
| "Pseudo-instructions are real opcodes" | Can expand to other instructions | Inspect assembler output |
| "`.data` is a CPU instruction" | It is an assembler directive | Distinguish directives from instructions |
| "Object file = executable" | Object files may require linking/relocation | Distinguish compile/assemble/link |
| "Entry point is always main" | Runtime/loader performs startup steps | Check the ABI and entry point |
| "Same address number means same RAM cell across processes" | Virtual spaces map differently | Check OS/MMU |
| "An 8-bit ADD always equals mathematical integer addition" | Fixed width and overflow/wrapping apply | Check numeric semantics |
| "Using atomics makes everything multi-thread safe" | Memory ordering and multi-variable invariants still apply | Design synchronization per contract |
| "Valid opcodes mean a safe program" | Can violate permissions, leak data, hang | Combine protection and testing |
| "Fewer instructions is always faster" | CPI, caches, branches, and clocks differ | Profile/benchmark |
| "Disassembler restores original source code" | Names, comments, structure may be lost | Treat as inferred representation |

## 31. Self-study exercises

### Exercise 1 — Three different layers

Explain the difference between:

1. C/Python source code.
2. Assembly text.
3. Machine-code byte sequence.

Given only a file `program.bin` without knowing the ISA, can we reliably determine that every byte is an opcode?

### Exercise 2 — ISA and microarchitecture

Two processors both run a compatible RISC-V binary, yet one is twice as fast as the other on a benchmark. Does that contradict supporting the same ISA? Name three hardware characteristics that can create the gap.

### Exercise 3 — Decoding Tiny-16

Given word `0x1807`, extract `opcode`, `rd`, `rs`, `immediate` and express its meaning in Tiny-16.

*Check:* `opcode=1` (LDI), `rd=2` (R2), `rs=0` (unused), `immediate=7`. Meaning: `LDI R2, 7`.

### Exercise 4 — Encoding by hand

Write the hex word and two bytes for:

1. `LDI R3, 255`.
2. `ADD R0, R3`.
3. `STORE R2, [32]`.
4. `JMP 7`.

*Check:* `0x1CFF`, `0x2300`, `0x5820`, `0x7007`. Each word stores high byte first.

### Exercise 5 — Immediate or address?

Why are `LDI R0, 20` and `LOAD R0, [20]` not equivalent? If `memory[20] = 6`, what value does R0 receive in each case?

### Exercise 6 — Trace table

In the program summing 3 + 2 + 1, how many times does `JNZ R0, 3` execute? On which executions does it jump to index 3? Why are there 8 static instructions yet 14 dynamic instructions?

*Check:* JNZ runs three times; the first two jump, and on the last when R0 = 0 it falls through.

### Exercise 7 — Loop boundary

If the first instruction is changed to `LDI R0, 0`, will the Tiny-16 program compute the empty sum 0 per specification? Use the modulo-256 `SUB` rule to explain and propose how to fix the algorithm at the loop-control level.

### Exercise 8 — Tracing overflow

Suppose Tiny-16 has R0 = 250, R1 = 10 and executes `ADD R0, R1`. What does R0 become? Is that the mathematical result 260? If the problem requires the exact sum, what must change?

### Exercise 9 — Extending the interpreter

Extend Tiny-16 with opcode `0x9` as `XOR Rd, Rs`. Describe its encoding, 8-bit semantics, and where to update `run_tiny16`. Provide one deterministic two-value test case.

### Exercise 10 — Invalid jump target

A program has only 4 instructions yet contains `JMP 200`. How will the Tiny-16 interpreter in the lesson behave when PC = 200? Why must PC be checked before fetch?

### Exercise 11 — Reading a RISC-V snippet

Explain:

~~~asm
addi a0, zero, 5
add  a0, a0, a1
~~~

If previously `a1=7`, what is `a0` after the second instruction under the corresponding addition model? Does the first line read RAM at address 5?

### Exercise 12 — Pseudo-instructions

Why is `ret` on RISC-V a good example to distinguish **convenient assembly** from **ISA opcodes**? Describe the role of `ra` per calling convention.

### Exercise 13 — Objects and linkers

File A has a call to `compute`, while `compute` is defined in file B. Who resolves the symbol and relocation? Why can the assembler not always know the function's final address?

### Exercise 14 — Loader and runtime

When running an executable compiled from C, does the CPU necessarily jump straight into the first line of `main`? State the roles of the loader, entry point, and runtime startup.

### Exercise 15 — ABI

An assembly function modifies a register that the ABI requires to be preserved across calls. Can the code still assemble cleanly? Why can calling it from C/C++ cause hard-to-spot bugs?

### Exercise 16 — OS permissions

Why can't a user process read any kernel address or edit page tables simply by writing a valid opcode? Distinguish an ISA supporting privileged instructions from an application having permission to run them.

### Exercise 17 — Cache and addresses

Distinguish cache miss, page fault, and out-of-bounds. Which case is definitely a C/C++ algorithm bug even if hardware happens to have a RAM page mapped there?

### Exercise 18 — Endianness

How is `0x12345678` stored in big-endian and little-endian across four bytes? Why must network protocols specify byte order?

### Exercise 19 — Performance

Two CPUs have different dynamic instruction counts and clock frequencies. Explain why one cannot conclude the CPU with fewer instructions is definitely faster. Use the model \(T \approx I\cdot CPI/f\) with hypothetical numbers to illustrate.

### Exercise 20 — Concurrency

Two threads both execute LOAD–ADD–STORE to increment a counter. Give an interleaving causing a lost update and suggest appropriate synchronization. Do atomic instructions automatically enforce all invariants across multi-table DB transactions?

### Exercise 21 — Security

Explain the difference between "bytes encoding valid instructions" and "a safe program". What are the roles of memory permissions, syscalls, ASLR, and isolation when running untrusted code?

### Exercise 22 — From algorithm to instructions

A search algorithm uses O(n²) comparisons at large scale. Will rewriting that exact algorithm in assembly change its complexity order to O(n)? Suggest what to optimize first.

## 32. Procedure for inspecting a program at the machine level

When studying, debugging, or evaluating an assembly/binary snippet, follow this order:

1. **Identify the origin:** source code, assembly, object, or executable?
2. **Identify the ISA and mode:** x86-64, AArch64, RISC-V, which extensions?
3. **Identify the ABI/OS:** function calls, syscalls, executable format, endianness.
4. **Identify data and code:** `.text`, `.data`, symbols, relocations?
5. **Read PC and relevant registers:** which are operands, which is the result?
6. **Interpret opcodes per the ISA:** do not guess from similar mnemonics across ISAs.
7. **Trace branches:** conditions, target addresses, loops, call/return.
8. **Check load/store:** address, width, alignment, access permissions.
9. **Check overflow and signed/unsigned comparisons.**
10. **Verify functionality against the spec:** running does not mean returning right answers.
11. **Check resources:** caches, memory, stack, loops, OS I/O.
12. **Check concurrency and security:** atomics, memory ordering, X/W permissions.
13. **Use debugger/disassembler with right config:** watch out for compiler optimizations and ASLR.
14. **Measure dynamic instructions, time, and caches when needed:** do not infer performance from machine-code bytes alone.
15. **State limits of evidence:** simulation, ISA reasoning, benchmark, or real-hardware run?

## Key takeaways

- **Machine instructions** are operations with semantics and encodings defined by an ISA. **Assembly** is a more readable representation with mnemonics/labels; an assembler turns it into machine bytes and corresponding metadata.
- The **ISA** defines the architectural contract; **microarchitecture** is how the CPU implements that contract using pipelines, caches, execution units, and optimizations.
- The CPU uses state such as **PC, registers, and memory** to fetch, decode, and execute. PC units, instruction sizes, and addressing modes **depend on the ISA**.
- An **immediate** value differs from **data at an address**. Load/store instructions must use the right address type, size, and permissions.
- The hypothetical **Tiny-16** ISA demonstrates encoding bits into bytes, using labels, and branching. It **is not the machine code of x86-64, AArch64, or RISC-V**.
- **Compiler, assembler, linker, loader, runtime, and ABI** have distinct responsibilities; an executable is the product of the whole chain, not merely replacing mnemonics with opcodes.
- **Static instructions** differ from **dynamic instructions**. Instruction count, CPI, caches, branches, and frequency jointly shape performance; fewer instructions or lower-level code **do not guarantee faster execution**.
- **Overflow, concurrency, virtual memory, privileges, and security** are integral to understanding machine execution; valid encoding does not prove an algorithm or system is correct.
- **When analyzing machine code, always state the ISA, ABI, OS, format, execution mode, and source of evidence** rather than guessing from an uncontextualized hex string.

**Self-check question:** Given a file containing only the byte sequence `10 03 14 00 18 01 24 00 32 00 60 03 54 14 80 00`, what information do you need to know whether it is instructions or data? If it is Tiny-16, decode it, trace PC and the registers, prove data byte 20 equals 6, and explain why that conclusion cannot be applied directly to an x86-64 or RISC-V CPU.
